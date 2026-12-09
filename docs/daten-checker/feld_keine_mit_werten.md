# Feld auf «Keine» mit gespeicherten Werten

## Was eedc sieht
Ein Feld steht unter *Einstellungen → Datenquellen* auf «Keine», und eedc hat aus der Zeit, als es noch eine Quelle hatte,
Werte gespeichert — Stundenwerte, Zählerstände oder beides. Das Feld wurde auf «Keine» gestellt, bevor eedc beim Wechsel
auf «Keine» fragte, ob die bisherigen Werte bleiben oder gelöscht werden; eedc kennt den Zeitpunkt des Wechsels deshalb nicht
und lässt die Werte, wie sie sind. Die Auswertungen zeigen sie nicht, und eedc schreibt für das Feld nichts mehr dazu. Die
Meldung nennt das Feld, die Details die Zahl der gespeicherten Werte und ihren Zeitraum.

## Lösungsweg
Zwei Wege — je nachdem, ob das Feld wieder eine Quelle haben soll: Weg 1 sind die Schritte 1 und 2, Weg 2 die Schritte 3 bis 5.

1. **Weg 1, den Sensor wieder zuordnen:** [Datenquellen](eedc:/einstellungen/datenquellen) öffnen
   (*Einstellungen → Datenquellen*) und das genannte Feld suchen.
2. Am Feld **«HA-Sensor»** (bzw. **«Inbound»** oder **«Gateway»**) wählen und den Sensor bzw. die Quelle zuordnen. Hat das
   Feld eigene Werte, fragt eedc «Bisherige Werte bleiben» oder «Daten vor der Änderung löschen»; was danach geschieht,
   steht im Dialog unter «Was danach geschieht». Weiter mit Schritt 6.
3. **Weg 2, die Werte löschen:** am Befund **«Werte löschen»** klicken — die Reparatur-Werkbank öffnet sich mit der
   Operation «Werte eines Felds vor einem Zeitpunkt verwerfen», dem genannten Feld unter „Feld“ und der vollen Stunde der
   Prüfung unter „Verwerfen vor (Tag)“ und „Uhrzeit“.
4. **«Plan erstellen»** und die Vorschau lesen: sie nennt, wie viele Stundenwerte und Zählerstände gelöscht werden, und die
   Tage, die eedc danach neu bildet. Gelöscht wird nur, was allein dieses Feld schreibt: teilt es sich einen Tageswert mit
   einem anderen Feld desselben Geräts (etwa Netz- und PV-Ladung eines E-Autos), bleibt der Wert des anderen Felds stehen,
   und eedc bildet solche Tage danach neu, wenn sich dabei kein anderer Wert ändert.
5. **«Operation ausführen»**. Das lässt sich nicht rückgängig machen — außer aus einem Vollbackup von vorher (**«Vorher Vollbackup herunterladen»** steht daneben).
6. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — nach Weg 1 oder Weg 2 ist der Befund aus der Liste verschwunden.

## Was ohne Handlung gilt
Die gespeicherten Werte bleiben, wie sie sind: eedc zeigt sie nicht, rechnet nicht mit ihnen und schreibt für das Feld
nichts dazu. Im Monatsabschluss schlägt eedc für dieses Feld keine Summe aus ihnen vor.
