# Der Speicher lädt aus dem Netz, ein Netzlade-Zähler ist nicht zugeordnet

## Was eedc sieht
An mehreren der letzten 60 Tage hat der Speicher in Stunden geladen, deren PV die Ladung nicht gedeckt hat — zusammen
mindestens 1 kWh je Tag (Ladung + Einspeisung − PV der Stunde). Der Strom dafür kam aus dem Netz. Einem Speicher der Anlage
ist aber kein Zähler „Netzladung“ zugeordnet: eedc kennt deshalb nicht, wie viel der späteren Entladung Netzstrom war, und
schätzt es nicht. Die Meldung nennt die Zahl der Tage, die Details die jüngsten mit ihrer Mindestmenge.

## Lösungsweg
1. Am Befund **«Sensor zuordnen»** klicken — [Datenquellen](eedc:/einstellungen/datenquellen) öffnet sich
   (*Einstellungen → Datenquellen*) beim Speicher mit dem Feld **«Netzladung»**.
2. Am Feld **«Netzladung»** **«HA-Sensor»** (bzw. **«Inbound»** oder **«Gateway»**) wählen und den Zähler zuordnen, der die
   aus dem Netz in den Speicher geladene Energie zählt (kWh, stetig steigend). Hat dein Wechselrichter keinen solchen Zähler,
   lässt sich in Home Assistant einer bilden, der die Ladeleistung nur in Stunden mit Netzbezug aufsummiert — eedc nimmt ihn
   wie jeden anderen Zähler. eedc übernimmt die Zuordnung sofort.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — der Befund ist aus der Liste verschwunden.

Ab dann zählt Netzstrom aus dem Speicher nicht mehr als Eigenverbrauch und nicht zur Autarkie — auch nicht am Folgetag, wenn
nachts geladen und morgens entladen wird. Die Energie-Bilanz des Tages weist ihn als „Netzstrom über den Speicher“ aus.

## Was ohne Handlung gilt
eedc rechnet wie Home Assistant: der Gesamtverbrauch ist PV + Netzbezug + Entladung − Einspeisung − Ladung, die Autarkie
(Gesamtverbrauch − Netzbezug) ÷ Gesamtverbrauch und an Tagen mit Netzladung nicht unter 0 %. Der Eigenverbrauch zählt die
ganze Entladung des Speichers — auch den Teil, der aus dem Netz kam.
