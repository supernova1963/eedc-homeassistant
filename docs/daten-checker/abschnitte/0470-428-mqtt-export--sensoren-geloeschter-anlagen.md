<!-- anker: 428-mqtt-export--sensoren-geloeschter-anlagen -->
### 4.28 MQTT-Export – Sensoren gelöschter Anlagen <a name="428-mqtt-export--sensoren-geloeschter-anlagen"></a>

**Was wird geprüft:** Stehen in Home Assistant noch MQTT-Sensoren von Anlagen, die es in eedc nicht mehr gibt? eedc fragt
dafür einmal in der Nacht und einmal kurz nach dem Start den Broker; der Daten-Checker selbst liest nur das Ergebnis und wartet nie auf den Broker. Ohne
eingerichteten MQTT-Export und bei nicht erreichbarem Broker gibt es keine Zeile.

**Warum das zählt:** Solche Sensoren zeigen ihren letzten Wert, als gehörten sie noch zu einer Anlage, und lassen sich bei
keiner Anlage mehr mit „Sensoren entfernen“ wegräumen.

---
