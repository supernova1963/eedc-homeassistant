"""Abgeleitete Karten: Labels, Einheiten, Zustandsfelder, Zaehler-/Stand-/Snapshot-Ableitungen — zur Importzeit aus der
Registry gebildet.
"""
# Reiner Umzug aus `core/field_definitions.py` (18.09.2026, Vorlage 3 des Refactorings grosser
# Dateien): Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py` exportiert
# alle Namen weiter, die Aufrufer und Tests bisher aus dem Modul importierten.

from typing import Final, Optional
from backend.core.field_definitions.keys import basis_feld_key
from backend.core.field_definitions.registry import BASIS_FELDER, BASIS_LIVE_FELDER, BEDINGTE_BASIS_FELDER, INVESTITION_FELDER, LIVE_FELDER_INV, _BETRIEBSART_NUTZENERGIE_FELDNAMEN, _BETRIEBSART_STROM_FELDNAMEN


# Typen mit SoC-Live-Sensor (aus LIVE_FELDER_INV abgeleitet)
SOC_TYPEN: frozenset[str] = frozenset(
    typ for typ, felder in LIVE_FELDER_INV.items()
    if any(f["key"] == "soc" for f in felder)
)

# Live-Felder, deren Wert ein ZUSTAND ist statt einer Zahl (#263 K-2).
#
# **Warum diese Menge existiert und nicht drei verstreute Ausnahmen.** Der
# gesamte Live-Pfad ist numerisch, und zwar an drei Stellen unabhängig
# voneinander:
#
#   1. `live_power_service._states_zu_w` → `normalize_to_w(float(state))` — läuft
#      über JEDE Live-Zuordnung, alle 5 Sekunden. Ein `climate`-State ergibt dort
#      garantiert `None`; es wäre ein Dauerabruf ohne Ergebnis.
#   2. `mqtt_inbound_service` war `float(payload)`. Seit HA-Bauform §9
#      (Standalone-Gleichstand S1, 25.10.2026) hat der Inbound einen
#      Zustands-Zweig: ein Zustandsfeld landet als roher String im Cache, wird
#      als Topic angeboten (`…/live/inv/<id>/betriebsmodus`) und erst im Kanon
#      gedeutet. Das Gateway reicht seit P-433-2b K2b an ein Zustandsfeld den
#      Text unverändert weiter (`mqtt_gateway_service._als_text`), außer am
#      Betriebsmodus (D3) — die Fläche liest dafür `zustand`.
#   3. `daten_checker/sensoren.py` prüft Einheiten (kW≠kWh) — ein Feld ohne
#      Einheit hat dort nichts zu suchen.
#
# Statt an jeder dieser Stellen `if key == "betriebsmodus"` zu schreiben, steht
# die Eigenschaft **am Feld** und wird von hier gelesen. Ein zweites
# Zustandsfeld erbt damit alle Weichen, ohne dass jemand sie sucht (seit §9
# auch die des Inbound und des Gateway-Knopfs).
#
# ⚠ Die Umkehrung gilt ausdrücklich: was hier NICHT steht, ist eine Zahl. Wer
# ein Feld ohne `einheit` einträgt, hat damit noch kein Zustandsfeld gebaut.
ZUSTAND_LIVE_FELDER: frozenset[tuple[str, str]] = frozenset(
    (typ, f["key"])
    for typ, felder in LIVE_FELDER_INV.items()
    for f in felder
    if f.get("zustand")
)

# Nur die Feld-Keys — für die Pfade, die ihren Investitionstyp nicht kennen
# (der Live-Poller sieht `{inv_id: {key: entity}}` ohne Typ-Kontext).
ZUSTAND_FELD_KEYS: frozenset[str] = frozenset(key for _, key in ZUSTAND_LIVE_FELDER)

# P-433-2b K2a (Bauplan K2 §1 K2-3, Gegenprüfung G1): die Feldart **Text** — ein Zustandsfeld (`zustand: True`, es
# erbt alle Weichen oben) ohne Kanon, das einen freien Text trägt (`text: True`): heute der Fahrzeugname, den die
# Steuerung am Ladepunkt meldet. Dieselbe Bauform wie `ZUSTAND_LIVE_FELDER` — Eigenschaft am Feld, abgeleitete Menge,
# ein Leser (`ist_text_feld`) —, **keine getippte Liste daneben**. Ein Text ist nie ohne `zustand`: sonst liefe er in
# den 5-s-Poller (`float(state)`) und der Inbound verwürfe ihn als ungültige Zahl (Wächter in
# `test_p433_2b_k2a_fahrzeug.py`). Was ein Textfeld anders macht als ein Kanon-Zustand: kein Kanon, keine
# Werte-Tabelle, kein Checker «fremder Wert», und **leer ist ein Wert** (Inbound-Weiche `_wert_aus_payload`).
TEXT_LIVE_FELDER: frozenset[tuple[str, str]] = frozenset(
    (typ, f["key"])
    for typ, felder in LIVE_FELDER_INV.items()
    for f in felder
    if f.get("zustand") and f.get("text")
)

#: Nur die Feld-Keys der Textfelder — für die Pfade ohne Typ-Kontext (MQTT-Inbound).
TEXT_FELD_KEYS: frozenset[str] = frozenset(key for _, key in TEXT_LIVE_FELDER)

# P-433-2b K3 (Bauplan K3 §1 K3-1): **die eine Regel der Zustands-Mitschrift** — jedes Zustandsfeld mit Kanon, das die
# Registry als `mitschrift: True` ausweist, bekommt die Betriebsart-Mitschrift («Anteil der Stunde je Kanon-Wert»,
# Kanal `zustand:inv:<id>:<feld>:<wert>`). Dieselbe Bauform wie `TEXT_LIVE_FELDER` — Eigenschaft am Feld, abgeleitete
# Menge, **keine getippte Liste daneben**. Der Betriebsmodus trägt die Mitschrift implizit über seinen eigenen,
# byte-gleichen Pfad (`modus:inv:<id>:<betriebsart>`) und steht deshalb nicht hier. Ein `mitschrift`-Feld ohne
# `zustand` oder ohne `kanon` fällt heraus (und der Wächter in `test_p433_2b_k3_mitschrift.py` meldet es): ohne Kanon
# gibt es keine Werte, deren Anteil man zählen könnte (das Textfeld bleibt deshalb `nur_live`).
def mitschrift_live_felder(live_felder_inv) -> frozenset[tuple[str, str]]:
    """Die Ableitung selbst — eine Funktion, damit der Wächter sie auf einer Registry-Kopie mit Probefeld fährt."""
    return frozenset(
        (typ, f["key"])
        for typ, felder in live_felder_inv.items()
        for f in felder
        if f.get("mitschrift") and f.get("zustand") and f.get("kanon")
    )


MITSCHRIFT_LIVE_FELDER: frozenset[tuple[str, str]] = mitschrift_live_felder(LIVE_FELDER_INV)

#: Nur die Feld-Keys der Mitschrift-Felder — für die Pfade ohne Typ-Kontext (MQTT-Inbound, 5-Minuten-Snapshot).
MITSCHRIFT_FELD_KEYS: frozenset[str] = frozenset(key for _, key in MITSCHRIFT_LIVE_FELDER)

def einheit_fuer(feld: str, investition=None) -> str:
    """Die Einheit, die neben diesem Wert stehen soll — **der eine Leser** (#377).

    Für fast jedes Feld steht sie fest in der Registry (`FELD_EINHEITEN`). Für
    den **Zählerstand** nicht: Er ist einheitenlos gespeichert, und was daneben
    steht (m³, l, kg, t, kWh), hängt am **Gerät** — ein Haushalt kann einen
    Gaszähler in m³ und einen Wasserzähler in m³ und einen Öltank in Litern
    führen.

    **Warum die Eigenschaft am Feld steht und nicht als `if feld ==`:**
    dieselbe Bauform wie `ZUSTAND_LIVE_FELDER`/`ist_zustand_feld` (#263 K-2) —
    *Eigenschaft am Feld, abgeleitete Menge, ein Leser*. Ein zweites Feld mit
    geräteabhängiger Einheit kostet damit einen Registry-Eintrag
    (`einheit_je_geraet: "<param>"`) und keine neue Verzweigung.

    ⚠ **Die Einheit ist Anzeige, nie Rechnung.** eedc rechnet Zählerstände
    grundsätzlich nicht um. Wer sein Gerät von m³ auf kWh umstellt, ändert das
    Wort neben der Zahl — die Zahl bleibt, wie der Zähler sie meldet.
    """
    # #263 — je-Innengerät-Keys tragen die Einheit ihres Basis-Felds.
    feld = basis_feld_key(feld)
    param_key = FELD_EINHEIT_JE_GERAET.get(feld)
    if param_key:
        if investition is not None:
            wert = (getattr(investition, "parameter", None) or {}).get(param_key)
            if wert:
                return str(wert)
        # Gerät ohne gepflegte Einheit: der Registry-Default gilt. Lokaler
        # Import, weil `investition_parameter` die Defaults führt und ein
        # Top-Level-Import dieses Basis-Modul an es binden würde.
        from backend.core.investition_parameter import PARAM_SONSTIGES_DEFAULTS

        standard = PARAM_SONSTIGES_DEFAULTS.get(param_key)
        if standard:
            return str(standard)
    return FELD_EINHEITEN.get(feld, "")

def ist_zustand_feld(feld: str, typ: Optional[str] = None) -> bool:
    """Ist dieses Live-Feld ein Zustand statt einer Zahl? — siehe {@link ZUSTAND_LIVE_FELDER}.

    `typ` schärft die Antwort, wo der Aufrufer ihn hat; ohne ihn gilt der
    Feld-Key allein. Beides ist gewollt: die Zuordnungs-Fläche kennt den Typ,
    der Live-Poller nicht.
    """
    # #263: Der Key kann eine Innengeräte-Adresse tragen
    # (`betriebsmodus-3`). Die Zustands-Eigenschaft hängt am Feld, nicht am
    # Innengerät — ohne Auflösung liefe eine `climate`-Entität in den
    # 5-Sekunden-Poller, und der MQTT-Inbound (HA-Bauform §9) verwürfe den
    # Modus-String eines Suffix-Topics als ungültige Zahl.
    basis = basis_feld_key(feld)
    if typ is not None:
        return (typ, basis) in ZUSTAND_LIVE_FELDER
    return basis in ZUSTAND_FELD_KEYS

def ist_mitschrift_feld(feld: str, typ: Optional[str] = None) -> bool:
    """Wird dieses Zustandsfeld mitgeschrieben (P-433-2b K3)? — siehe `MITSCHRIFT_LIVE_FELDER`; Bauform `ist_text_feld`."""
    basis = basis_feld_key(feld)
    if typ is not None:
        return (typ, basis) in MITSCHRIFT_LIVE_FELDER
    return basis in MITSCHRIFT_FELD_KEYS

def ist_text_feld(feld: str, typ: Optional[str] = None) -> bool:
    """Ist dieses Live-Feld ein **Text** (Zustandsfeld ohne Kanon)? — siehe `TEXT_LIVE_FELDER`.

    Bauform `ist_zustand_feld`: der Innengeräte-Suffix wird aufgelöst, `typ` schärft die Antwort, wo der Aufrufer ihn
    hat (der MQTT-Inbound kennt nur den Feld-Key).
    """
    basis = basis_feld_key(feld)
    if typ is not None:
        return (typ, basis) in TEXT_LIVE_FELDER
    return basis in TEXT_FELD_KEYS

#: Themen-Kacheln (4.2.0, Bauplan TH-E1 §1.3): der Live-Key eines **Themen-Eintrags** — ``thema_<e>`` (``thema_e3``).
#: ⛔ **Kein Registry-Feld** (Bauplan §0): ein Thema ist eine frei gewählte HA-Entität bzw. ein MQTT-Topic zur reinen
#: Anzeige — kein Kanal, keine Mitschrift, kein Checker. Der Key steht nur hier, weil der MQTT-Inbound, das Gateway und
#: der Live-Leistungspfad ihn ohne Typ-Kontext erkennen müssen (Bauform `ist_text_feld`). Die Schreibform der Kennung
#: (``e<n>``) und die Feld-ID ``inv_thema_<inv>_<e>`` führt `services/themen_store.py`.
THEMA_KEY_PRAEFIX: Final = "thema_"


def ist_thema_key(feld: str) -> bool:
    """Ist dieser Live-Key ein Themen-Eintrag (``thema_e<n>``)? — dann trägt der Inbound-Cache einen rohen Text.

    Wie ein Textfeld: «leer ist ein Wert», kein Kanon, keine Mittelwert-Fortschreibung, kein Zustands-Fenster.
    """
    if not isinstance(feld, str) or not feld.startswith(THEMA_KEY_PRAEFIX):
        return False
    rest = feld[len(THEMA_KEY_PRAEFIX):]
    return len(rest) > 1 and rest[0] == "e" and rest[1:].isdigit()


def build_feld_labels() -> dict[str, str]:
    """
    Baut ein vollständiges Label-Dict aus der Registry auf.

    Kombiniert:
    - BASIS_FELDER (mapping_key → label)
    - INVESTITION_FELDER (feld → label, alle Typen/Kategorien)
    - LIVE_FELDER_INV (key → label)
    - Basis-Level-Extras (pv_gesamt, etc.)

    Returns:
        dict: {feldname_oder_key: anzeigelabel}
    """
    labels: dict[str, str] = {}

    # Basis-Felder (mapping_key-Form: "einspeisung", "netzbezug", ...)
    for f in BASIS_FELDER:
        labels[f["mapping_key"]] = f["label"]
        labels[f["feld"]] = f["label"]  # auch DB-Feldname → Label

    # Bedingte Basis-Felder
    for f in BEDINGTE_BASIS_FELDER:
        labels[f["feld"]] = f["label"]
        if "mapping_key" in f:
            labels[f["mapping_key"]] = f["label"]

    # Basis-Live-Felder
    for f in BASIS_LIVE_FELDER:
        labels[f["key"]] = f["label"]

    # Investitions-Felder (alle Typen)
    for typ, felder in INVESTITION_FELDER.items():
        if isinstance(felder, dict):
            # Sonstiges — Kategorien
            for kat_felder in felder.values():
                for f in kat_felder:
                    labels[f["feld"]] = f["label"]
        else:
            for f in felder:
                labels[f["feld"]] = f["label"]

    # Live-Felder (Investitions-Ebene)
    for felder in LIVE_FELDER_INV.values():
        for f in felder:
            labels[f["key"]] = f["label"]

    # Extras die nicht in oben definierter Struktur stecken
    labels["pv_gesamt"] = "PV Erzeugung Gesamt"
    # Counter-Felder (TagesEnergieProfil), erscheinen im Statistik-Import wenn
    # im Sensor-Mapping einer WP-Investition gemappt — detLAN #187/1 + #238.
    labels["wp_starts_anzahl"] = "Kompressor-Starts"
    labels["wp_betriebsstunden"] = "Betriebsstunden"

    return labels

# Vorgefertigtes Label-Dict (einmalig berechnet)
FELD_LABELS: dict[str, str] = build_feld_labels()

def build_feld_einheiten() -> dict[str, str]:
    """Baut {feldname_oder_key_oder_mapping_key: einheit} aus der Registry.

    Single Source of Truth für Einheiten-Plausibilität (Daten-Checker
    `_check_sensor_mapping_einheit`): erlaubt, zu jedem gemappten Slot die
    erwartete Einheit nachzuschlagen, statt sie aus Namenskonventionen zu raten.
    Deckt Basis-Zähler (mapping_key + feld), Basis-Live-Keys, alle
    Investitions-Felder (inkl. Sonstiges-Kategorien) und Investitions-Live-Keys
    ab. Strings kollidieren nicht über Kontexte (z. B. `einspeisung` vs.
    `einspeisung_kwh` vs. `einspeisung_w`); gleiche Strings tragen dieselbe
    Einheit.
    """
    einheiten: dict[str, str] = {}

    for f in BASIS_FELDER + BEDINGTE_BASIS_FELDER:
        if "mapping_key" in f:
            einheiten[f["mapping_key"]] = f.get("einheit", "")
        einheiten[f["feld"]] = f.get("einheit", "")

    for f in BASIS_LIVE_FELDER:
        einheiten[f["key"]] = f.get("einheit", "")

    for felder in INVESTITION_FELDER.values():
        if isinstance(felder, dict):  # sonstiges → nach Kategorie
            for kat_felder in felder.values():
                for f in kat_felder:
                    einheiten[f["feld"]] = f.get("einheit", "")
        else:
            for f in felder:
                einheiten[f["feld"]] = f.get("einheit", "")

    for felder in LIVE_FELDER_INV.values():
        for f in felder:
            einheiten[f["key"]] = f.get("einheit", "")

    return einheiten

# Vorgefertigtes Einheiten-Dict (einmalig berechnet)
FELD_EINHEITEN: dict[str, str] = build_feld_einheiten()

def _build_einheit_je_geraet() -> dict[str, str]:
    """`{feld: parameter-schlüssel}` für Felder mit **geräteabhängiger** Einheit.

    **Abgeleitet aus der Registry, nicht danebengeschrieben** — dieselbe
    Begründung wie bei `ZUSTAND_LIVE_FELDER` (#263 K-2) und `_sonstiges_felder_
    ungepflegt` (N-259): eine handgepflegte zweite Liste ist die Wette darauf,
    dass jemand sie beim nächsten Feld mitzieht.
    """
    out: dict[str, str] = {}
    for felder in INVESTITION_FELDER.values():
        listen = list(felder.values()) if isinstance(felder, dict) else [felder]
        for liste in listen:
            for f in liste:
                if f.get("einheit_je_geraet"):
                    out[f["feld"]] = f["einheit_je_geraet"]
    return out

#: Felder, deren Einheit erst am Gerät feststeht (#377). Leser: `einheit_fuer`.
FELD_EINHEIT_JE_GERAET: dict[str, str] = _build_einheit_je_geraet()

# ─── Einheiten-Dimension (SoT für Leistung↔Energie-Verwechslung) ────────────
# Gemeinsam genutzt vom Daten-Checker (`SENSOR_MAPPING_EINHEIT`) UND der
# Datenquellen-V4-Zuordnungs-Validierung (§2i, kWh-Sensor in W-Feld = #200).
# Bewusst NUR Leistung/Energie: SoC (%)/Temperatur (°C)/Preis/km sind legitime
# Einheiten-Varianten → kein Fehlalarm.
_POWER_EINHEITEN = {"W", "kW", "MW"}

_ENERGY_EINHEITEN = {"kWh", "Wh", "MWh"}

def einheit_klasse(unit: Optional[str]) -> Optional[str]:
    """Dimensions-Klasse einer Einheit: 'leistung' | 'energie' | None (egal)."""
    if unit in _POWER_EINHEITEN:
        return "leistung"
    if unit in _ENERGY_EINHEITEN:
        return "energie"
    return None

# ─── Zählerdifferenz-Felder (SoT für „darf aus HA-LTS gelesen werden?") ─────
# Zähler ohne Energie-Einheit: monoton steigend, der Monatswert ist die
# Differenz zweier Zählerstände. Energie-Felder erkennt `einheit_klasse`.
_ZAEHLER_FELDER_OHNE_ENERGIE_EINHEIT: frozenset[str] = frozenset({
    "km_gefahren",        # km-Zähler (Auto-Integration/OBD)
    "ladevorgaenge",      # Anzahl-Zähler der Wallbox
    "wp_starts_anzahl",   # #136
    "wp_betriebsstunden",  # #238
    # Basis-Mapping-Schlüssel des PV-Sammelzählers. kWh wie „einspeisung"/
    # „netzbezug", steht aber in KEINER Feld-Registry: es ist ein reiner
    # Mapping-Key, kein IMD-Feld — `FELD_EINHEITEN` kennt ihn deshalb nicht.
    # Ohne diesen Eintrag fiele der Sammelzähler still aus dem Statistik-Import
    # (gewächtert in test_zaehler_differenz_feld.py).
    "pv_gesamt",
})

def ist_zaehler_differenz_feld(feld: str) -> bool:
    """Darf der Monatswert dieses Feldes als Zählerdifferenz gelesen werden?

    Die Monatswert-Pfade aus HA (`monatsabschluss`-Vorschläge,
    HA-Statistik-Import) rechnen ausnahmslos `MAX(sum) − MIN(sum)` mit
    Fallback `MAX(state) − MIN(state)`. Das ist für einen Zählerstand richtig
    und für alles andere Unsinn: bei einem Preis-Sensor käme die **Preis-Spanne
    des Monats** heraus, bei einer Temperatur die Spreizung.

    Vorher iterierten beide Pfade ungefiltert über alles, was im Mapping stand.
    Praktisch blieb das meist folgenlos, weil ein `measurement`-Sensor weder
    `state` noch `sum` führt und still `None` liefert — aber eine Preis-Entität
    mit gefüllter `state`-Spalte schrieb ihre Monats-Spreizung als Ø Ladepreis
    in die Datenbank (Forum simon42 #89667/54, Anlass war die Sensor-Zuordnung
    an einem ct/kWh-Feld).

    Kein Gegenstück in `snapshot/keys.py`: dort geht es um den stündlichen
    Snapshot-Job, hier um den Monatswert aus HA-Langzeitstatistik. Die Mengen
    überschneiden sich, sind aber nicht dieselbe Frage — `ladung_extern_kwh`
    etwa ist ein Monatswert ohne Snapshot-Erfassung.
    """
    if einheit_klasse(FELD_EINHEITEN.get(feld)) == "energie":
        return True
    return feld in _ZAEHLER_FELDER_OHNE_ENERGIE_EINHEIT

# ─── Snapshot-Zählerfelder: die Ableitung für `services/snapshot/keys.py` ────
#
# **Warum es das gibt (N-259, Melder rapahl, 16.08.2026).** `snapshot/keys.py`
# führte `KUMULATIVE_ZAEHLER_FELDER` als **zweite, handgepflegte Liste**
# derselben Feldnamen, die hier oben in `INVESTITION_FELDER` stehen. Die beiden
# sind auseinandergelaufen, und niemand konnte es sehen:
#
# * Ein *Sonstiges*-Verbraucher heißt hier **`verbrauch_sonstig_kwh`** — die
#   Zuordnungsfläche schreibt diesen Key ins `sensor_mapping`, und
#   `mqtt_topic_registry` baut daraus das Topic
#   `…/inv/<id>_<name>/verbrauch_sonstig_kwh`. Die Snapshot-Liste kannte
#   stattdessen **`verbrauch_kwh`**, einen Namen, den es für diesen Typ gar
#   nicht gibt. Folge: `_mqtt_key_to_sensor_key` verwarf das **selbst
#   publizierte** Topic, `_add("verbrauch_kwh")` fand nie ein Mapping ⇒ ein
#   Heizstab mit eigenem Zähler existierte auf Stunden- und Tagesebene nicht.
#   Der Monat kam an, weil `get_sonstiges_verbrauch_kwh` **beide** Namen liest.
# * Der *Sonstiges*-**Erzeuger** war nie betroffen: er heißt in beiden Welten
#   `erzeugung_kwh`. Genau deshalb fiel es so lange nicht auf.
#
# **Die Ableitung ändert das heutige Verhalten NICHT** (außer dem belegten
# Fehler). Jede Abweichung zwischen Feld-Registry und Snapshot-Liste steht
# unten mit Grund — „bewusst nicht" ist von „noch nicht bewertet" unterscheidbar
# geworden, und genau das fehlte. Gewächtert in
# `test_snapshot_felder_sot_konformitaet.py`.

# (typ, feld) → Grund, warum das kWh-Feld NICHT stündlich gesnapshottet wird.
_SNAPSHOT_AUSNAHMEN: dict[tuple[str, str], str] = {
    # — Balkonkraftwerk: Kanon-Entscheid 2026-07-31 (Weg A) —
    ("balkonkraftwerk", "speicher_ladung_kwh"):
        "nur_manuell: BKW-Akku ist Kanon-Weg A eine eigene speicher-Investition "
        "mit Parent BKW; ein zweiter Zählerpfad wäre Doppelerfassung",
    ("balkonkraftwerk", "speicher_entladung_kwh"):
        "nur_manuell: siehe speicher_ladung_kwh",
    ("balkonkraftwerk", "eigenverbrauch_kwh"):
        "kein Zähler, sondern optionale Verfeinerung aus manueller Pflege/Import "
        "(Begründung: core/berechnungen/bkw_finanz.py)",
    # — Sonstiges-Erzeuger: dieselbe Klasse wie beim BKW —
    ("sonstiges", "eigenverbrauch_kwh"):
        "wie balkonkraftwerk/eigenverbrauch_kwh — Verfeinerung, kein Zähler",
    ("sonstiges", "einspeisung_kwh"):
        "Anteil der Erzeugung, optional gepflegt; die Bilanz führt der "
        "Anlagen-Einspeisezähler (basis:einspeisung)",
    # — Teilmengen des Sonstiges-Verbrauchs —
    # Bewertet (Entscheid Master 8.11.2026, Päckchen U, N-780) — vorher «⚠ UNBEWERTET».
    ("sonstiges", "bezug_pv_kwh"):
        "wie eigenverbrauch_kwh — optional gepflegte Aufteilung von "
        "verbrauch_sonstig_kwh, kein Zähler; den Verbrauch führt verbrauch_sonstig_kwh. "
        "Eine Erfassung wie Wallbox ladung_pv_kwh erst bei Bedarf (Melder)",
    ("sonstiges", "bezug_netz_kwh"):
        "wie bezug_pv_kwh — optional gepflegte Aufteilung, kein Zähler",
    # — E-Auto —
    ("e-auto", "ladung_extern_kwh"):
        "Monatswert ohne Snapshot-Erfassung — auswärts geladene Energie fließt "
        "nicht durch den Hauszähler (so auch im Docstring von "
        "ist_zaehler_differenz_feld festgehalten)",
    # ⚑ `("e-auto", "v2h_entladung_kwh")` stand hier bis 13.10.2026 als „⚠ UNBEWERTET". Bewertet mit #110
    # (V2H-Tageswert, `docs/archive/KONZEPT-110-RESTPUNKTE.md` §2): der Zähler wird gesnapshottet und trägt über die
    # Beitragsschicht den Tagesschlüssel `v2h_<id>`. Einen Kanal bekommt er NICHT — das entscheidet der
    # Kanal-Katalog (`services/kanal/katalog.py`, Klasse „Tagesgröße ohne Kanal"), damit Kanal, E-Mob-Kanalgruppe
    # und Monat bleiben, wie sie sind (§2.6).
    # — Wechselrichter —
    ("wechselrichter", "pv_erzeugung_kwh"):
        "⚠ UNBEWERTET: Der Typ hat keinen Komponenten-Präfix "
        "(snapshot/komponenten_beitraege._TYP_KEY_PREFIX) und damit keinen "
        "Ziel-Key; die MQTT-Seite kennt ihn dagegen "
        "(mqtt_energy_history_service._MQTT_FIELD_TO_LIVE_KEY). Beim nächsten "
        "Eingriff am Wechselrichter-Pfad bewerten",
}

# Namen, die die Snapshot-Liste führt, obwohl es sie für diesen Typ in der
# Feld-Registry NICHT gibt. Sie bleiben stehen, weil sie in Altbeständen im
# `sensor_mapping` liegen können und ein Entfernen dort Zuordnungen unsichtbar
# machen würde — dieselbe Falle, die `nur_manuell` schon einmal gestellt hat.
# Wirkungslos sind sie nicht automatisch: `sonstiges/verbrauch_kwh` stand an der
# Stelle, an der `verbrauch_sonstig_kwh` fehlte, und täuschte Abdeckung vor.
_SNAPSHOT_KOMPATIBILITAET: dict[str, tuple[str, ...]] = {
    "wallbox": ("ladung_netz_kwh",),   # Wallbox-Registry kennt nur ladung_kwh/ladung_pv_kwh
    # ⚑ N-555 Stufe 2 (26.09.2026): `e-auto/ladung_kwh` stand hier als Alias — seitdem ist
    # es das Registry-Feld „Heim: gesamt" (E5) und damit kein Kompatibilitäts-Name mehr.
    "sonstiges": ("verbrauch_kwh",),   # Legacy-Zwilling von verbrauch_sonstig_kwh (s. get_sonstiges_verbrauch_kwh)
}

# (typ, feld) → Grund, warum das Feld zwar als **Zähler** mitgeschnitten wird,
# aber KEINEN Beitrag zu `komponenten_kwh` liefert.
#
# ⚑ **Diese Unterscheidung fehlte, und sie ist die eigentliche N-259-Lehre.**
# „Wird gesnapshottet" und „zählt in die Bilanz" sind zwei Fragen; bis hierher
# beantwortete sie eine Liste plus eine Reihe von `if typ ==`-Zweigen, zwischen
# denen niemand einen Abgleich ziehen konnte. `verbrauch_sonstig_kwh` fehlte in
# **beiden** — und weil es keine Deckungsprüfung gab, sah das aus wie Absicht.
_SNAPSHOT_OHNE_KOMPONENTEN_BEITRAG: dict[tuple[str, str], str] = {
    ("wallbox", "ladung_pv_kwh"):
        "Teilmenge von ladung_kwh — zusätzlich addiert wäre es die "
        "Doppelzählung aus #298 (14 + 9,24 = 23,24 statt 14)",
    ("wallbox", "ladung_netz_kwh"): "Teilmenge von ladung_kwh, s. ladung_pv_kwh",
    ("e-auto", "ladung_pv_kwh"): "Teilmenge der Ladung, s. wallbox/ladung_pv_kwh",
    ("e-auto", "ladung_netz_kwh"): "Teilmenge der Ladung, s. wallbox/ladung_pv_kwh",
    ("speicher", "ladung_netz_kwh"):
        "Teilmenge von ladung_kwh — sonst Doppelzählung für Arbitrage-Anwender",
    ("waermepumpe", "heizenergie_kwh"):
        "THERMISCH (~ Strom × Arbeitszahl), nicht elektrisch — gehört nicht in die "
        "Energiebilanz, nur in die Arbeitszahl",
    ("waermepumpe", "warmwasser_kwh"): "thermisch, s. heizenergie_kwh",
    # N-391: der gemeinsame Wärmemengenzähler — thermisch wie seine beiden
    # Achsen. Er ist zusätzlich der Gesamtwert ÜBER ihnen (D1); stünde er in der
    # Energiebilanz, zählte dieselbe Wärme zweimal.
    ("waermepumpe", "waerme_kwh"): "thermisch, s. heizenergie_kwh",
    # P-433-3 S2 (Konvention H-B): der Heizstab hängt hinter dem WP-Zähler — sein Strom steckt in
    # `stromverbrauch_kwh` bzw. den Summanden. Als eigener Beitrag stünde er in Tages- und Stundenbilanz doppelt.
    # ⚠ Wortlaut ohne „thermisch": `wp_menge` liest ihn als Strom-Menge.
    ("waermepumpe", "heizstab_strom_kwh"):
        "Teilmenge des Gerätestroms (Heizstab hinter dem WP-Zähler, H-B) — als eigener Beitrag "
        "stünde derselbe Strom in der Tagesbilanz doppelt",
    # N-770/N-771: der Netzbezug zum Komponenten-Tarif ist eine Teilmenge des Gerätestroms bzw. der Ladung (der Anteil,
    # den der Versorger zum WP-/Wallbox-Tarif abrechnet) — als eigener Beitrag stünde er in der Tagesbilanz doppelt.
    # ⚠ Wortlaut ohne „thermisch" (wie der Heizstab): die Mengenart nimmt ihn über `WP_TEILMENGE_OHNE_MENGENART` heraus.
    ("waermepumpe", "netzbezug_eigener_tarif_kwh"):
        "Teilmenge des Gerätestroms (Netzanteil zum WP-Tarif, N-770) — als eigener Beitrag "
        "stünde derselbe Strom in der Tagesbilanz doppelt",
    ("wallbox", "netzbezug_eigener_tarif_kwh"):
        "Teilmenge von ladung_kwh (Netzanteil zum Wallbox-Tarif, N-771), s. ladung_pv_kwh",
}

# #263 — die gemessenen Betriebsart-Zähler, aus zwei verschiedenen Gründen:
#
# * **Strom je Betriebsart ist eine Teilmenge** von `stromverbrauch_kwh` —
#   dieselbe Klasse wie `wallbox/ladung_pv_kwh` darüber. Als eigener
#   Komponenten-Beitrag stünde der Verbrauch der Wärmepumpe in der Tages- und
#   Stundenbilanz doppelt (einmal gesamt, einmal je Betriebsart).
#   ⭐ **Seit dem 15.09.2026 gilt dieser Satz mit einer Bedingung (R-1/K3 Regel
#   4, N-486): „Teilmenge von" setzt voraus, dass es die Menge gibt.** Ist weder
#   ein Gesamtzähler noch eine feine Achse zugeordnet, tragen die
#   Betriebsart-Zähler die Menge selbst und liefern dann sehr wohl einen
#   Beitrag (`komponenten_beitraege.investition_beitraege`). Der Eintrag bleibt
#   hier stehen, weil er den **Regelfall** beschreibt — und weil ihn der
#   Wächter `test_snapshot_felder_sot_konformitaet.py` in der Lage ohne
#   Gesamtzähler ohnehin als „gedeckt" sieht.
# * **Nutzenergie je Betriebsart ist thermisch**, nicht elektrisch — dieselbe
#   Klasse wie `heizenergie_kwh`.
#
# ⚠ Der Monatswert entsteht davon unberührt: er kommt über die Vorschläge des
# Monatsabschlusses (HA-Statistik · MQTT · Connector) in die IMD-Zeile, nicht
# über den Komponenten-Beitrag. Gesnapshottet werden die Zähler weiterhin —
# nur eben ohne eigenen Eintrag in der Energiebilanz.
_SNAPSHOT_OHNE_KOMPONENTEN_BEITRAG.update({
    **{
        ("waermepumpe", _feld):
            "Teilmenge von stromverbrauch_kwh (#263) — als eigener Beitrag "
            "stünde der WP-Verbrauch in der Tagesbilanz doppelt"
        for _feld in _BETRIEBSART_STROM_FELDNAMEN
    },
    **{
        ("waermepumpe", _feld):
            "THERMISCH, nicht elektrisch (#263) — s. heizenergie_kwh"
        for _feld in _BETRIEBSART_NUTZENERGIE_FELDNAMEN
    },
})

# P-433-2 (Datenquellen Variante C, #431, 24.10.2026) — Betriebsart und Mengenart je Wärmepumpen-Feld.
#
# **Betriebsart** ist das Registry-Attribut `betriebsart` (s. `registry.WP_BETRIEBSARTEN`), hier nur zur
# Karte gefaltet. **Mengenart** trennt die zwei Sorten kWh einer Wärmepumpe — Strom, den sie verbraucht,
# und Wärme/Kälte, die sie abgibt — und wird NICHT neu getippt: thermisch ist ein Feld genau dann, wenn
# `_SNAPSHOT_OHNE_KOMPONENTEN_BEITRAG` es mit diesem Grund führt (dieselbe Lesart wie
# `test_thermische_felder_benennen_ihre_groesse.py`). Beides liest die Zuordnungs-Fläche für den Status
# im Blockkopf («vollständig» · «fehlt: Strom, Wärme»); der Client hält keine eigene Feldtabelle.
_WP_TYP = "waermepumpe"

WP_BETRIEBSART_JE_FELD: dict[str, Optional[str]] = {
    **{f["feld"]: f.get("betriebsart") for f in INVESTITION_FELDER[_WP_TYP]},
    **{f["key"]: f.get("betriebsart") for f in LIVE_FELDER_INV[_WP_TYP]},
}

WP_MENGE_STROM: Final[str] = "strom"
WP_MENGE_WAERME: Final[str] = "waerme"


def wp_betriebsart(feld: str) -> Optional[str]:
    """Betriebsart eines Wärmepumpen-Felds (auch mit Innengeräte-Suffix), sonst ``None``."""
    return WP_BETRIEBSART_JE_FELD.get(basis_feld_key(feld or ""))


#: P-433-3 S2: kWh-Felder, die eine **Teilmenge des Gerätestroms** messen, ohne ihn zu decken — der Heizstab-Zähler
#: (H-B). Sie tragen keine Mengenart: der Status im Datenquellen-Block «Gerät gesamt» fragt «ist der Strom des Geräts
#: gedeckt?», und ein zugeordneter Heizstab-Zähler deckt ihn nicht (gemessen 25.10.: ohne diese Ausnahme sagte der
#: Block einer Wärmepumpe mit getrennter Strommessung «fehlt: Strom» statt «vollständig»).
#: N-770: dazu der Netzbezug zum WP-Tarif — eine Teilmenge, die den Gerätestrom nicht deckt (sonst sagte der Block
#: «Gerät gesamt» mit diesem Zähler allein «vollständig»).
WP_TEILMENGE_OHNE_MENGENART: frozenset[str] = frozenset({"heizstab_strom_kwh", "netzbezug_eigener_tarif_kwh"})


def wp_menge(feld: str) -> Optional[str]:
    """``strom`` oder ``waerme`` für ein kWh-Feld der Wärmepumpe; ``None`` für Leistung, Temperatur, Zustand —
    und für eine Teilmenge ohne Deckung ({@link WP_TEILMENGE_OHNE_MENGENART})."""
    basis = basis_feld_key(feld or "")
    if not any(f["feld"] == basis for f in INVESTITION_FELDER[_WP_TYP]) or basis in WP_TEILMENGE_OHNE_MENGENART:
        return None
    grund = _SNAPSHOT_OHNE_KOMPONENTEN_BEITRAG.get((_WP_TYP, basis), "")
    return WP_MENGE_WAERME if "thermisch" in grund.lower() else WP_MENGE_STROM


def kumulative_zaehler_felder_je_typ() -> dict[str, tuple[str, ...]]:
    """Je Investitionstyp die kWh-Felder, die als **kumulativer Zähler**
    stündlich gesnapshottet werden — abgeleitet aus `INVESTITION_FELDER`.

    Regel: jedes Feld mit Energie-Einheit, außer es steht in
    `_SNAPSHOT_AUSNAHMEN`. Dazu die Kompatibilitäts-Namen aus
    `_SNAPSHOT_KOMPATIBILITAET`. Bei `sonstiges` werden die Kategorien
    (erzeuger/verbraucher/speicher) vereinigt — welche Felder ein konkretes
    Gerät führt, entscheidet erst `get_felder_fuer_sonstiges`.

    Die Reihenfolge ist stabil (Registry-Reihenfolge, dann Kompatibilität),
    damit Proben sie vergleichen können.
    """
    out: dict[str, tuple[str, ...]] = {}
    for typ, felder in INVESTITION_FELDER.items():
        listen = (list(felder.values()) if isinstance(felder, dict) else [felder])
        namen: list[str] = []
        for liste in listen:
            for f in liste:
                feld = f["feld"]
                if einheit_klasse(FELD_EINHEITEN.get(feld)) != "energie":
                    continue
                if (typ, feld) in _SNAPSHOT_AUSNAHMEN:
                    continue
                if feld not in namen:
                    namen.append(feld)
        for feld in _SNAPSHOT_KOMPATIBILITAET.get(typ, ()):
            if feld not in namen:
                namen.append(feld)
        if namen:
            out[typ] = tuple(namen)
    return out

def stand_felder() -> frozenset[str]:
    """Die Felder, deren Wert ein **Stand** ist und keine Menge — abgeleitet
    aus `INVESTITION_FELDER` über den Marker ``stand: True``.

    **Warum es diese Unterscheidung gibt (F-58, 21.08.2026).** Die
    Snapshot-Schiene holt jeden gemappten Zähler über
    `ha_statistics_service.get_value_at`, und das nimmt bei einem Sensor mit
    `has_sum` **ausschließlich HAs `sum`** — die reset-bereinigte
    Verbrauchssumme seit Aufzeichnungsbeginn. Das ist für eine **Flussgröße**
    richtig und bewusst so entschieden (v3.25.18, Issue #184): ein
    utility_meter mit Tagesreset hat in `state` den Tageswert, nur `sum` ist
    die Lebensdauer-Zahl.

    Für eine **Bestandsgröße** ist dieselbe Wahl falsch. Der Zählerstand eines
    Gas-, Wasser- oder Ölzählers ist die Zahl, die auf dem Zähler steht; sie
    steht in `state`. Ein Melder sah 90 m³, wo sein Sensor 47,360 m³ meldete —
    und wir haben ihm zunächst geantwortet, eedc zeige „genau die Zahl, die
    dein Sensor meldet".

    ⚠ **Der zweite Zweig war genauso falsch:** ohne `has_sum` verlangt
    `_value_at_wert` eine Energie-Einheit und liefert sonst `None`. Ein
    Wasserzähler in m³ bekam damit **gar keinen** Snapshot. Ein Stand-Feld
    braucht beides nicht — es liest `state` und rechnet nichts um.

    ⛔ **Was hier bewusst NICHT steht: `wp_starts_anzahl` und
    `wp_betriebsstunden`.** Sie sind zwar ebenfalls Bestandsgrößen, aber ihr
    Snapshot wird **nur differenziert** (`aggregate_day`), und der
    Lebensdauer-Stand kommt aus einem eigenen Leser
    (`snapshot/reader.get_counter_lifetime`, HA-Live-State zuerst). Sie
    umzustellen hieße, eine bestehende Reihe von `sum` auf `state` zu
    verschieben — bei einer WP, deren Gerätezähler weit über HAs
    Aufzeichnungssumme liegt, ergäbe das an genau einem Tag einen Sprung in
    der Größe des Lebensdauer-Zählers. `_get_counter_deltas_for_day` kappt
    **negative** Deltas, positive nicht. Das ist als Nebenfund geführt, nicht
    als Auslassung.
    """
    namen: set[str] = set()
    for felder in INVESTITION_FELDER.values():
        listen = (list(felder.values()) if isinstance(felder, dict) else [felder])
        for liste in listen:
            for f in liste:
                if f.get("stand"):
                    namen.add(f["feld"])
    return frozenset(namen)

#: Die Stand-Felder als Konstante — einmal abgeleitet, überall dieselbe Antwort.
STAND_FELDER: Final[frozenset[str]] = stand_felder()

def wetter_felder() -> frozenset[str]:
    """Die Monatsfelder, deren Wert das **Wetter** beschreibt — abgeleitet aus
    `BASIS_FELDER` über ``gruppe == "wetter"``.

    **Warum es diese Unterscheidung gibt (Paket „Die Wetterreihe geradeziehen",
    #395 Punkt 1, 29.09.2026).** Ein Wetterwert ist die Messung EINES Monats.
    Der Vormonat, das Vorjahr und der Zwölf-Monats-Schnitt beschreiben andere
    Monate — sie sind für ein Wetterfeld keine Schätzung, sondern eine fremde
    Messung. Dieselbe Begründung wie beim Stand darüber, nur aus der anderen
    Richtung: dort ist der Vormonat der ANFANG des Werts, hier ist er ein
    ANDERER Wert.

    ⛔ **Und es blieb nicht bei einem Vorschlag.** Das Monatsformular belegte
    damit jedes leere Wetterfeld vor, und beide Speicherwege stempeln jedes
    gesendete Feld als ``manual:form`` = ``SourcePriority.MANUAL`` mit dem
    Vermerk „Niemals von Maschine überschreiben". Ein Wert, den niemand getippt
    hat, war damit gegen jede externe Quelle verriegelt. Gemessen an einer
    echten Anlage: 4 von 38 Monatspaaren in **beiden** Wetterfeldern identisch;
    der Dienst hätte für 2026-02 70,8 h gesagt statt der übernommenen 44,0
    (38 % zu niedrig).

    **Die Quelle ist einen Klick entfernt** — deshalb kostet das Weglassen
    nichts: das Feld bleibt leer, der Wetter-Knopf sieht wieder eine LÜCKE und
    füllt sie (er füllt seit N-426 nur noch Lücken, und ein vorbelegtes Feld
    ist keine). Was ohne Klick passiert, erledigt der nächtliche
    Lückenschluss.
    """
    namen: set[str] = set()
    for f in BASIS_FELDER:
        if f.get("gruppe") == "wetter":
            namen.add(f["feld"])
    return frozenset(namen)

#: Die Wetterfelder als Konstante — einmal abgeleitet, überall dieselbe Antwort.
WETTER_FELDER: Final[frozenset[str]] = wetter_felder()

def ist_wetter_feld(feld: str) -> bool:
    """Beschreibt dieses Feld das **Wetter** des Monats?

    Mit Innengeräte-Auflösung wie `ist_stand_feld` — ein Feld-Key kann das
    Suffix ``-<id>`` tragen (`basis_feld_key`). Für die drei Wetterfelder
    kommt das heute nicht vor; die Funktion verhält sich damit wie ihre
    Schwester und nicht wie eine Ausnahme.
    """
    if not feld:
        return False
    return basis_feld_key(feld) in WETTER_FELDER

def ist_stand_feld(feld: str) -> bool:
    """Ist der Wert dieses Feldes ein **Stand** (Bestandsgröße)?

    Mit Innengeräte-Auflösung wie jede andere Namens-Whitelist — ein Feld-Key
    kann das Suffix `-<id>` tragen (`basis_feld_key`).
    """
    if not feld:
        return False
    return basis_feld_key(feld) in STAND_FELDER
