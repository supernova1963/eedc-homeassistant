## 5. E-Auto

> **Die Heimladung kommt von der Ladeseite (E-14, Gernot 15.12.2026).** Am privaten E-Auto bleibt `ladung_kwh` („Heim: gesamt“): die Zahl, die Wallbox oder evcc diesem Auto zuordnen (Zähler je Ladekarte, Fahrzeug-Zähler). Die Wallbox trägt den Rest; geteilt wird mit dem PV-Anteil der Wallbox, ohne Wallbox mit dem PV-Anteil des Tages ([Berechnungen, Heimladung je Auto](BERECHNUNGEN.md)). `ladung_pv_kwh` („Heim: PV“) und `ladung_netz_kwh` („Heim: Netz“) sind am privaten E-Auto **kein Eingabefeld** mehr: kein Sensor, kein MQTT-Topic, nicht in der Monatserfassung und nicht in der CSV-Vorlage — den PV-Teil führt die Wallbox („Ladung PV“). Eine schon bestehende Zuordnung zählt weiter, bis „Keine“ gewählt ist; der Daten-Checker nennt sie. Gespeicherte Monatswerte bleiben. Am **Dienstwagen** bleiben alle drei Felder, außer neben einer dienstlichen Wallbox: dort ist die dienstliche Wallbox die dienstliche Ladung. Km-, Verbrauchs-, Extern- und V2H-Felder bleiben in jedem Fall am E-Auto. Ist die Summe der Autos größer als die Wallbox, meldet der Daten-Checker es.

### Monatserfassung

<!-- erzeugt: eingabefelder typ=e-auto liste=monat -->

### Live-Dashboard

<!-- erzeugt: eingabefelder typ=e-auto liste=live -->

> Die fünf Zustands- und Sitzungsfelder (und die neun an der Wallbox, darunter das Textfeld „Fahrzeug am Ladepunkt") sind
> **reine Anzeige**: eedc liest sie live, speichert sie nicht und rechnet nicht mit ihnen (kein Kanal, keine Monatsmenge).
> Keine Einheiten-Umrechnung. Das Gegenstück zum Textfeld der Wallbox ist kein Sensor, sondern das Stammdatum
> **„Kennung in der Steuerung"** am E-Auto (Einstellungen → Investitionen).

### MQTT Energy Topics

Welche MQTT-Topics eedc für dieses Gerät erwartet — Energie- und Live-Topics je Feld —, steht in [MQTT-Inbound](MQTT_INBOUND.md#topic-struktur).

---

