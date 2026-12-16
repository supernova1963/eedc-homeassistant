# Gastfahrzeug mit Kosten

## Was eedc sieht
Ein E-Auto mit der Fahrzeugart «Gastfahrzeug» trägt Kosten — «Anschaffungskosten (€)», «Alternative Kosten (€)» oder
«Betriebskosten/Jahr (€)»; die Meldung nennt die Felder. Ein Gastfahrzeug gehört nicht zum Haushalt und trägt keine
Kosten: das Formular zeigt beim Gast keine Kostenfelder, und das Speichern mit Kosten weist eedc ab. So ein Stand entsteht
nur über einen Import. Bis die Kosten geleert sind, zählen sie in Amortisation und Kapitaleinsatz mit.

## Lösungsweg
1. Am Befund **«Gerät bearbeiten»** klicken — das Formular des Fahrzeugs öffnet sich bei «Fahrzeugart».
2. Ist es ein Gastfahrzeug: **«Speichern»** — eedc leert die Kosten dabei. Gehört das Fahrzeug doch zum Haushalt: die
   Fahrzeugart **«Elektroauto»** oder **«Plug-in-Hybrid»** wählen und speichern; die Kosten bleiben.
3. Erneut prüfen: im Daten-Checker **«Aktualisieren»** — die Zeile ist verschwunden.

## Was ohne Handlung gilt
Die Kosten des Gastfahrzeugs zählen in Amortisation und Kapitaleinsatz mit; eine Ersparnis rechnet eedc ihm nicht zu.
