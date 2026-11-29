# Gerät auf «Keine», die Anlage zählt weiter

## Was eedc sieht
Ein Feld steht unter *Einstellungen → Datenquellen* seit dem genannten Zeitpunkt auf «Keine» — die Werte davor sind geblieben,
seitdem zählt das Feld 0. Das Gerät ist aber nicht stillgelegt, und die Anlage zählt weiter: bei einem PV-Modul, einem
Balkonkraftwerk, einem Sonstiges-Erzeuger oder dem PV-Zähler der Anlage hat sie seither eingespeist oder den Speicher geladen;
bei der Ladung oder Entladung eines Speichers zählt die andere Richtung desselben Speichers weiter. Erzeugt das Gerät weiter,
fehlt seine Menge in PV-Erzeugung, Eigenverbrauch und Autarkie (an Tagen ohne andere Erzeugung zeigt eedc mehr Einspeisung als
Erzeugung); beim Speicher stimmen Wirkungsgrad und Speicher-Bilanz nicht. Die Meldung nennt das Feld und den Zeitpunkt.

## Lösungsweg
Zwei Wege — je nachdem, ob das Gerät noch läuft: Weg 1 sind die Schritte 1 und 2, Weg 2 die Schritte 3 und 4.

1. **Weg 1, das Gerät läuft weiter:** am Befund **«Sensor zuordnen»** klicken — [Datenquellen](eedc:/einstellungen/datenquellen)
   (*Einstellungen → Datenquellen*) öffnet sich beim genannten Feld.
2. Am Feld **«HA-Sensor»** (bzw. **«Inbound»** oder **«Gateway»**) wählen und den Sensor bzw. die Quelle zuordnen; was danach
   geschieht, steht im Dialog unter «Was danach geschieht». Weiter mit Schritt 5.
3. **Weg 2, das Gerät ist abgebaut:** unter [Komponenten](eedc:/einstellungen/komponenten) (*Einstellungen → Komponenten*) das
   Gerät öffnen.
4. Ein «Stilllegungsdatum (optional)» setzen — den Tag, an dem das Feld auf «Keine» gestellt wurde, oder früher — und speichern.
5. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — nach Weg 1 oder Weg 2 ist die Warnung verschwunden.

## Was ohne Handlung gilt
Das Feld zählt weiter 0, und eedc rechnet mit dieser 0: was das Gerät seither erzeugt bzw. geladen oder entladen hat, fehlt in
allen Auswertungen. eedc schätzt die fehlende Menge nicht.
