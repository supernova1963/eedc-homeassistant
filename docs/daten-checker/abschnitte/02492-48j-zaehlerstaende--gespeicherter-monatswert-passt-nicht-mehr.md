<!-- anker: 48j-zaehlerstaende--gespeicherter-monatswert-passt-nicht-mehr -->
### 4.8j Zählerstände – Gespeicherter Monatswert passt nicht mehr <a name="48j-zaehlerstaende--gespeicherter-monatswert-passt-nicht-mehr"></a>

Ein Wechsel der Quelle mit «Bisherige Werte bleiben», ein eingetragener Zählertausch, die Übernahme der Werte des
zugeordneten Sensors oder das Nachholen früherer Werte aus Home Assistant ändert, was eedc für einen Monat aus der Quelle
bildet. Ein Monatswert, den du vorher gespeichert hast (Monatsabschluss, «Aus HA laden», Import),
bleibt dabei, wie er ist — und alles, was eedc für diesen Monat zeigt, rechnet mit ihm. Diese Kategorie nennt einen solchen
Monat, wenn der gespeicherte Wert und der Wert, den die Quelle heute für den ganzen Monat ergibt, um mindestens 1 kWh
auseinanderliegen (dieselbe Schwelle wie die Vorschau von «Monatsdaten aus HA-Statistik laden»).

**Was kein Befund ist.** Ein Monat, den kein solcher Anlass berührt; ein Monat nach dem Monat des Anlasses
(diesen Wert hast du schon danach gespeichert); ein Monat ohne gespeicherten Wert; ein Monat, für den eedc heute
keinen vollen Wert hat (fehlt Home Assistant am Monatsende die Statistik des Sensors, vergleicht eedc diesen Monat nicht);
der laufende Monat. Ein Wert, den du im Monatsabschluss mit «gespeicherten behalten» bestätigt hast, bleibt ein Befund:
die Warnung bleibt stehen und nennt beide Werte. Nicht geprüft werden der
Anlagen-PV-Zähler (sein Monatswert ist die Summe je Modul) und Felder, deren Werte eedc nicht stündlich mitschreibt.

---
