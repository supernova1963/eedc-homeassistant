## Hinweise

- **Payload-Format:** Zahlen (z.B. `4200`, `72.5`), kein JSON. Ausnahmen: die Zustands- und Textfelder (Spalte „Payload" unter [Topics je Gerätetyp](#topics-je-gerätetyp), darunter `betriebsmodus` mit Wort oder Code) und die [Themen](#themen-je-gerät).
- **Einheiten:** Leistung in **Watt** (nicht kW), Energie in **kWh** — die Einheit jedes Topics steht in der Spalte „Einheit" unter [Topics je Gerätetyp](#topics-je-gerätetyp).
- **Batterie:** Positive Werte = Ladung, negative = Entladung
- **Retained Messages:** EEDC publisht beim Speichern Initialwerte (0) als Retained, damit Topics am Broker sichtbar sind — nicht auf `betriebsmodus`: dort hiesse `0` „Aus".
- **Reconnect:** Bei Verbindungsverlust verbindet sich der Subscriber automatisch nach 10 Sekunden neu.
- **Zaehlerstand ohne Zahl** (`unknown`, `unavailable`, leer, Text) an einem `energy/`-Topic: eedc schreibt fuer diese Zeit keinen Stand mit — wie Home Assistant fuer eine Stunde ohne gueltigen Zustand keine Statistik-Zeile fuehrt. Den letzten gueltigen Stand davor schreibt eedc noch einmal mit; der naechste gueltige Stand beendet die Luecke, und die ganze Menge der Luecke steht an der ersten Stunde danach. Der Monat mit Ausfall und Rueckkehr bleibt unveraendert. Liefert der Zaehler wieder, zeigt ein Tag ganz ohne Stand fuer ihn «—», keine 0; der Daten-Checker nennt ihn («Zaehler hat an N Tagen keine Werte geliefert»).
- **Broker getrennt:** solange eedc nicht verbunden ist, schreibt es keinen Stand mit. **Ein Sender, der schweigt** (kein neuer Wert, aber keine Fehlermeldung), gilt weiter mit seinem letzten Stand — die Stunden bekommen dann die Menge 0.
- **Monatsabschluss:** Energy-Topics erscheinen automatisch als Vorschlaege im Monatsabschluss-Wizard (Konfidenz 91%). Kein zusaetzliches Mapping noetig.
