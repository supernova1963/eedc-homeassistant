<!-- anker: 422a-speicher--netzladung-ohne-zaehler -->
### 4.22a Speicher – Netzladung ohne Zähler <a name="422a-speicher--netzladung-ohne-zaehler"></a>

**Was wird geprüft:** Lädt ein Speicher erkennbar aus dem Netz — in Stunden, deren PV die Ladung nicht deckte —, ohne dass
einem Speicher der Anlage ein Zähler „Netzladung“ zugeordnet ist?

**Warum das zählt:** Netzstrom aus dem Speicher ist kein Eigenverbrauch und kein Beitrag zur Autarkie. Mit Netzlade-Zähler
rechnet eedc die Entladung nach Herkunft und weist den Netz-Anteil als „Netzstrom über den Speicher“ aus. Ohne Zähler kennt
eedc die Herkunft nicht und schätzt nichts: Gesamtverbrauch und Autarkie stehen wie in Home Assistant (Autarkie nicht unter
0 %), der Eigenverbrauch zählt die ganze Entladung.

---
