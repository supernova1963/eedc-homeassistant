"""
Erwartungsliste der MQTT-Inbound-Topics pro Anlage.

Zentrale Quelle für die Topic-Liste, die EEDC erwartet — basiert auf der
dynamischen Felder-Registry (`field_definitions.py`) und den konkreten
Anlage- und Investitions-IDs.

Nutzer:
- API-Endpoint `/api/live/mqtt/topics` (Anzeige im Wizard)
- Daten-Checker (Issue #134, MQTT_TOPIC_ABDECKUNG)
"""

import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.utils.investition_filter import aktiv_jetzt
from backend.core.field_definitions import (
    BASIS_LIVE_FELDER,
    BEDARF_GRUPPEN_ALTERNATIV,
    basis_feld_key,
    bedingung_anlage_fuer,
    einheit_fuer,
    get_alle_felder_fuer_investition,
    get_feld_bedarf,
    get_live_felder_fuer_investition,
    pflicht_felder_am_geraet,
    pv_netz_ohne_eingabe,
)


# Wechselrichter erzeugen keine eigenen MQTT-Topics — sie liefern Daten,
# die anderen Investitionen (PV-Strings, Speicher) zugeordnet werden.
SKIP_TYPEN = {"wechselrichter"}

# Drei hartkodierte Basis-Energy-Topics (anlagenweite Aggregate).
# (key, label, beschreibung). Das frühere Label „… Monat (kWh)" war
# irreführend — es sind kumulierte Zählerstände, aus denen EEDC das
# Tagesdelta für die „Heute"-Kacheln bildet (Dirk-PN 2026-06-01).
_HEUTE_HINWEIS = (
    "Kumulierter kWh-Zählerstand. Speist die „Heute\"-Kachel — EEDC bildet "
    "das Tagesdelta gegen den Mitternachtswert (täglich resettende oder "
    "fortlaufende Zähler funktionieren beide)."
)
# (key, feld_label, einheit, beschreibung). feld_label +
# einheit getrennt, damit die Datenquellen-Fläche nach Einheit gruppieren kann
# (Energie-Sensoren kWh) — das Anzeige-`label` setzt die Einheit wieder in
# Klammern (rückwärtskompatibel).
BASIS_ENERGY_TOPICS = [
    # N-752 (Konzept Gernot 16.10.2026, «PV gesamt = alle Quellen»): der Name bleibt (Frontend-Proben, Hilfe-Anker),
    # die Beschreibung sagt, was eedc mit dem Zähler tut — in Tag, Monat und Live dieselbe Regel (pv_verteilung, W2).
    ("pv_gesamt_kwh", "PV-Erzeugung Zählerstand", "kWh",
     "Zählerstand der gesamten PV-Erzeugung — aller Erzeuger, auch des Balkonkraftwerks. Haben alle PV-Module "
     "und Balkonkraftwerke einen eigenen Zähler, dient er dem Vergleich (Wandlungsverluste); fehlt einem der "
     "eigene Zähler, verteilt eedc den Rest nach kWp auf ihn — in Tag, Monat und Live gleich. Misst dein Zähler "
     "nur den Wechselrichter, ordne ihn dem PV-Modul als Erzeugungszähler zu. " + _HEUTE_HINWEIS),
    ("einspeisung_kwh", "Einspeisung Zählerstand", "kWh",
     "Zählerstand der ins Netz eingespeisten Energie. Kernwert: ohne ihn lassen sich "
     "Eigenverbrauch und Autarkie nicht berechnen. Ohne Sensor im Monatsabschluss "
     "manuell erfassbar. " + _HEUTE_HINWEIS),
    ("netzbezug_kwh", "Netzbezug Zählerstand", "kWh",
     "Zählerstand der aus dem Netz bezogenen Energie. Kernwert: ohne ihn lassen sich "
     "Gesamtverbrauch und Stromkosten nicht berechnen. Ohne Sensor im Monatsabschluss "
     "manuell erfassbar. " + _HEUTE_HINWEIS),
]


def energie_topic_ohne_leser(inv_id, feld: str) -> bool:
    """Liest eedc den Wert des Energie-Topics ``energy/inv/<id>/<feld>``? ``True`` ⇒ kein Leser (N-780).

    Der Inbound-Cache nimmt jeden Schlüssel ``inv/<id>/<feld>`` an; verarbeitet wird ein Energie-Wert nur über die
    Zählerreihe (``snapshot/keys.py::_mqtt_key_to_sensor_key`` — Snapshot-Schreiber, Monatsabschluss-Vorschlag,
    aktueller Monat, Kanal). Die «Heute»-Abbildung und der Kilometerstand lesen nur Felder, die auch dort stehen
    (gemessen 8.11.2026). Bewusst ohne Leser sind die Verfeinerungen und Anteile aus
    ``core/field_definitions/karten.py::_SNAPSHOT_AUSNAHMEN`` (BKW-/Sonstiges-Eigenverbrauch, Sonstiges-Einspeisung und
    -Bezugsaufteilung, externe Ladung) und die €-Abschlussfelder — sie gehen über den Monatsabschluss (Hand oder
    HA-Sensor), nicht über MQTT. Die eine Wahrheit ist ``_mqtt_key_to_sensor_key``; hier steht keine zweite Liste.
    """
    from backend.services.snapshot.keys import _mqtt_key_to_sensor_key

    return _mqtt_key_to_sensor_key(f"inv/{inv_id}/{feld}") is None


def _mqtt_slug(name: str) -> str:
    slug = name.strip().replace(" ", "_")
    slug = re.sub(r"[^\w.\-]", "", slug)
    return slug or "unnamed"


async def build_expected_topics(
    db: AsyncSession,
    anlage: Anlage,
    investitionen: Optional[list[Investition]] = None,
) -> list[dict]:
    """
    Liefert die erwartete Liste von MQTT-Topics für die gegebene Anlage.

    Args:
        db: Async-Session, wird genutzt um aktive Investitionen zu laden,
            wenn `investitionen` nicht durchgereicht wird.
        anlage: Die Anlage. Erwartet `id` und `anlagenname`.
        investitionen: Optional vorab geladene Investitionsliste. Wird kein
            Wert übergeben, lädt der Helfer die aktuell aktiven Investitionen
            via `aktiv_jetzt()` selbst.

    Rückgabe-Schema je Eintrag:
        {
          "topic": "eedc/1_Foo/live/inv/3_Bar/leistung_w",
          "label": "Bar – Leistung (W)",
          "kategorie": "live" | "energy",
          "typ": "basis" | <inv-typ>,
          "match_key": (cache_kind, *args),
        }

    `match_key` adressiert den Eintrag im `MqttInboundCache`:
        ("basis_live", key)                  → cache._live[aid]["basis"][key]
        ("basis_energy", key)                → cache._energy[aid][key]
        ("inv_live", inv_id, key)            → cache._live[aid]["inv"][inv_id][key]
        ("inv_energy", inv_id, feld)         → cache._energy[aid][f"inv/{inv_id}/{feld}"]
    """
    aid = anlage.id
    aname = anlage.anlagenname or f"Anlage {aid}"
    aslug = _mqtt_slug(aname)
    live_prefix = f"eedc/{aid}_{aslug}/live"
    energy_prefix = f"eedc/{aid}_{aslug}/energy"

    topics: list[dict] = []

    # Basis-Live aus Registry.
    # Die zusätzlichen Keys `feld`/`feld_label`/`einheit`/`gruppe_*` speisen die
    # feld-zentrische Datenquellen-Zuordnung (Datenquellen-V4 B2) — rückwärts-
    # kompatibel (bestehende Konsumenten lesen topic/label/kategorie/typ/match_key).
    for feld in BASIS_LIVE_FELDER:
        einheit_str = f" ({feld['einheit']})" if feld.get("einheit") else ""
        topics.append({
            "topic": f"{live_prefix}/{feld['key']}",
            "label": f"{feld['label']}{einheit_str}",
            "kategorie": "live",
            "typ": "basis",
            "match_key": ("basis_live", feld["key"]),
            "feld": feld["key"],
            "feld_label": feld["label"],
            "einheit": feld.get("einheit", ""),
            "hinweis": feld.get("hinweis", ""),
            "bedarf": get_feld_bedarf("basis", feld["key"])[0],
            "bedarf_gruppe": get_feld_bedarf("basis", feld["key"])[1],
            "gruppe_id": "basis",
            "gruppe_titel": "Anlage (Basis)",
        })

    # Basis-Energy
    for key, feld_label, einheit, beschreibung in BASIS_ENERGY_TOPICS:
        # Wie oben und wie unten: die Klammer haengt an der Einheit, nicht am
        # Label. Heute traegt jedes dieser drei Felder eine Einheit — die Zeile
        # steht hier trotzdem, weil sie sonst die eine Stelle waere, an der ein
        # neues einheitenloses Feld wieder „Name ()" schriebe (N-299).
        einheit_str = f" ({einheit})" if einheit else ""
        topics.append({
            "topic": f"{energy_prefix}/{key}",
            "label": f"{feld_label}{einheit_str}",
            "beschreibung": beschreibung,
            "kategorie": "energy",
            "typ": "basis",
            "match_key": ("basis_energy", key),
            "feld": key,
            "feld_label": feld_label,
            "einheit": einheit,
            "hinweis": beschreibung,
            "bedarf": get_feld_bedarf("basis", key)[0],
            "bedarf_gruppe": get_feld_bedarf("basis", key)[1],
            "gruppe_id": "basis",
            "gruppe_titel": "Anlage (Basis)",
        })

    # Investitionen
    if investitionen is None:
        result = await db.execute(
            select(Investition).where(
                Investition.anlage_id == aid,
                aktiv_jetzt(),
            )
        )
        investitionen = list(result.scalars().all())

    for inv in investitionen:
        if inv.typ in SKIP_TYPEN:
            continue
        islug = _mqtt_slug(inv.bezeichnung)
        inv_live_prefix = f"{live_prefix}/inv/{inv.id}_{islug}"
        inv_energy_prefix = f"{energy_prefix}/inv/{inv.id}_{islug}"
        gruppe_id = f"inv:{inv.id}"
        # Nur der Gerätename; das lesbare Typ-Label (TYP_LABELS-SoT) setzt das
        # Frontend voran — kein Roh-Enum in der UI ([[feedback_typ_labels_pattern]]).
        gruppe_titel = inv.bezeichnung

        for live_feld in get_live_felder_fuer_investition(inv.typ, inv.parameter):
            # #263 K-2 → HA-Bauform §9 (Standalone-Gleichstand S1, 25.10.2026): Ein
            # Zustandsfeld bekommt sein Standard-Topic wie jedes Live-Feld. Bis dahin
            # blieb `topic` leer, weil der Inbound-Parser `float(payload)` war; seit
            # dem Zustands-Zweig (`mqtt_inbound_service._wert_aus_payload`) hält der
            # Cache den rohen String, und `normalisiere_betriebsmodus` versteht
            # Kanon-Wort und Zahlencode. `zustand` bleibt die Weiche für die Leser:
            # die Fläche blendet am Betriebsmodus das Gateway aus (D3; an den übrigen
            # Zustandsfeldern reicht es seit P-433-2b K2b den Text weiter), der Abdeckungs-Check
            # (#134, `daten_checker/sensoren.py`) überwacht das Topic weiter nicht
            # (ein on-change-Modus wäre nach 2 min dauernd «veraltet»).
            ist_zustand = bool(live_feld.get("zustand"))
            # N-299: Ein Zustandsfeld hat KEINE Einheit, und das ist Absicht
            # (`betriebsmodus`: Heizen/Kuehlen/Aus ist kein Messwert). Die
            # Klammer unbedingt zu setzen schrieb „Betriebsmodus ()" — sichtbar
            # im (bis Sensorwechsel S3b gefuehrten) Historie-Vermerk der Datenquellen-
            # Flaeche; Protokoll und Abfrage lesen dieses Label weiter ueber `_feld_label`.
            # Dieselbe Bildung wie 20 Zeilen tiefer.
            einheit_str = (
                f" ({live_feld['einheit']})" if live_feld.get("einheit") else ""
            )
            topics.append({
                "topic": f"{inv_live_prefix}/{live_feld['key']}",
                "zustand": ist_zustand,
                "label": f"{inv.bezeichnung} – {live_feld['label']}{einheit_str}",
                "kategorie": "live",
                "typ": inv.typ,
                "match_key": ("inv_live", str(inv.id), live_feld["key"]),
                "feld": live_feld["key"],
                "feld_label": live_feld["label"],
                "einheit": live_feld.get("einheit", ""),
                "hinweis": live_feld.get("hinweis", ""),
                "bedarf": get_feld_bedarf(inv.typ, live_feld["key"], inv.parameter)[0],
                "bedarf_gruppe": get_feld_bedarf(inv.typ, live_feld["key"], inv.parameter)[1],
                "erweitert": bool(live_feld.get("erweitert")),
                # P-433-2b K1: Datenquellen-Abschnitt aus der Registry («zustand» ⇒ «Zustand & Sitzung»).
                "abschnitt": live_feld.get("abschnitt"),
                "gruppe_id": gruppe_id,
                "gruppe_titel": gruppe_titel,
            })

        # Themen-Kacheln (4.2.0, TH-E1 §1.3): je Themen-Eintrag ein Live-Topic `…/thema_<e>` (Text, retained).
        topics.extend(_themen_topics(anlage, inv, inv_live_prefix, gruppe_id, gruppe_titel))

        # N-456: Welche Felder muss GENAU DIESES Gerät liefern? Die Antwort
        # steht in der Registry, und `pflicht_felder_am_geraet` ist ihr einziger
        # Leser — die Zuordnungs-Fläche fragt sie über dieses Kennzeichen,
        # `_check_energieprofil_abdeckung` fragt sie direkt. Zwei Leser, eine
        # Wahrheit: vorher sagte die eine Fläche „hier ist nichts einzutragen",
        # während die andere für dasselbe Feld eine fehlende Abdeckung meldete.
        _pflicht_am_geraet = set(pflicht_felder_am_geraet(inv.typ, inv.parameter))
        for feld in get_alle_felder_fuer_investition(inv.typ, inv.parameter):
            # #377: Die Einheit kann am GERÄT hängen (Zählerstand: m³ / l / …)
            # statt am Feld. `einheit_fuer` ist der eine Leser dafür — ohne ihn
            # bliebe `einheit_str` beim Zählerstand leer, und das Topic hieße
            # „Gaszähler – Zählerstand" ohne jeden Hinweis darauf, was der
            # Absender schicken soll.
            feld_einheit = einheit_fuer(feld["feld"], inv)
            einheit_str = f" ({feld_einheit})" if feld_einheit else ""
            topics.append({
                "topic": f"{inv_energy_prefix}/{feld['feld']}",
                "label": f"{inv.bezeichnung} – {feld['label']}{einheit_str}",
                "kategorie": "energy",
                "typ": inv.typ,
                "match_key": ("inv_energy", str(inv.id), feld["feld"]),
                "feld": feld["feld"],
                "feld_label": feld["label"],
                "einheit": feld_einheit,
                "hinweis": feld.get("hinweis", ""),
                # Mit `inv.parameter`, weil (typ, feld) allein die Wärmemengen-
                # Erwartung einer Split-Klimaanlage nicht auflösen kann (N-86).
                "bedarf": get_feld_bedarf(inv.typ, feld["feld"], inv.parameter)[0],
                "bedarf_gruppe": get_feld_bedarf(inv.typ, feld["feld"], inv.parameter)[1],
                # N-456: Pflicht UND am Gerät geltend — `bedarf` allein reicht
                # nicht: `strom_heizen_kwh` trägt „pflicht" auch an einem Gerät
                # ohne getrennte Strommessung, wo es die Größe gar nicht gibt.
                # ⛔ **Nicht für ALTERNATIV-Gruppen** (N-391): Dort ist die
                # Gruppe Pflicht, nicht das einzelne Feld — ein belegtes
                # Geschwisterfeld DARF das leere verdrängen. Genau umgekehrt zu
                # `wp_strom`, wo zwei gleichzeitig gültige Pflichtfelder
                # **Summanden** sind (N-456). Die Unterscheidung steht einmal,
                # an der Gruppe (`BEDARF_GRUPPEN_ALTERNATIV`).
                "pflicht_am_geraet": (
                    basis_feld_key(feld["feld"]) in _pflicht_am_geraet
                    and get_feld_bedarf(
                        inv.typ, feld["feld"], inv.parameter,
                    )[1] not in BEDARF_GRUPPEN_ALTERNATIV
                ),
                # R1: an dieser Bauart untypisch, aber möglich (`weich`). Roh
                # durchgereicht wie `bedingung`/`nur_manuell` — die Fläche
                # entscheidet, ob das Feld in der ersten Reihe steht oder hinter
                # „Weitere Größen erfassen".
                "erweitert": bool(feld.get("erweitert")),
                # N-770/N-771 (F1): ohne eigenen Tarif dieser Verwendung stellt die Fläche das Feld hinter „Weitere
                # Größen erfassen" (`routes/datenquellen.py::_nach_eigenem_tarif`). Roh durchgereicht wie `bedingung`.
                "tarif_verwendung": feld.get("tarif_verwendung"),
                # Geräteklassen-Verletzung: die Größe gibt es an dieser Bauart
                # NICHT. Die Fläche nimmt sie heraus, solange keine Quelle
                # zugeordnet ist — mit Quelle bleibt sie sichtbar und damit
                # löschbar (N-304).
                "nicht_an_dieser_bauart": bool(feld.get("nicht_an_dieser_bauart")),
                # Roh durchgereicht — die Zuordnungs-Fläche wertet selbst aus
                # (markieren statt filtern, s. get_felder_fuer_investition).
                # Auch `nur_manuell` wird hier NICHT gefiltert: die Registry ist
                # die SoT „welche Felder gibt es", und ein bereits zugeordnetes
                # Feld muss sichtbar bleiben, sonst lässt sich die Zuordnung
                # nicht mehr entfernen. Die Fläche entscheidet (routes/datenquellen.py).
                "bedingung": feld.get("bedingung"),
                # N-555 Stufe 2: an DIESEM Gerät aufgelöst — `keine_dienstliche_wallbox`
                # gilt nur an einem Dienstwagen (`bedingung_anlage_fuer`).
                "bedingung_anlage": bedingung_anlage_fuer(
                    feld.get("bedingung_anlage"), inv.parameter,
                ),
                # E-14 (Gernot 15.12.2026): «Heim: PV/Netz» am privaten E-Auto sind keine Eingabefelder — markiert wie
                # `nur_manuell` (kein Topic in der Liste, keine Erwartung im Daten-Checker, nicht zuordenbar).
                "nur_manuell": bool(feld.get("nur_manuell"))
                or pv_netz_ohne_eingabe(inv.typ, inv.parameter, feld["feld"], investitionen),
                # N-780 (Päckchen U, 8.11.2026): eedc nimmt das Topic an, aber kein Leser verarbeitet den Wert
                # (`energie_topic_ohne_leser`). Markiert statt gefiltert wie `nur_manuell` — `topic`/`match_key` bleiben
                # (Verträge der Konsumenten): die Route `/api/live/mqtt/topics` nennt es nicht, die Fläche bietet nur
                # HA-Sensor und Hand an (`nur_ha`), der Daten-Checker erwartet es nie. Ein `nur_manuell`-Feld trägt
                # das Flag nicht — es hat schon seinen eigenen Grund.
                "ohne_leser": not feld.get("nur_manuell")
                and not pv_netz_ohne_eingabe(inv.typ, inv.parameter, feld["feld"], investitionen)
                and energie_topic_ohne_leser(inv.id, feld["feld"]),
                "gruppe_id": gruppe_id,
                "gruppe_titel": gruppe_titel,
            })

    return topics


def _themen_topics(anlage: Anlage, inv: Investition, inv_live_prefix: str, gruppe_id: str, gruppe_titel: str) -> list[dict]:
    """Die Topics der Themen-Einträge eines Geräts mit Block «Überblick» (Themen-Kacheln 4.2.0, Bauplan TH-E1 §1.3).

    ⛔ **Kein Registry-Feld** (Bauplan §0): die Einträge kommen aus dem Store (`services/themen_store.py`), nicht aus
    `field_definitions`. Sie stehen hier nur, damit Topic-Liste, Gateway-Ziel (`_standard_topic_suffix`) und Label
    (`_feld_label`) eine Quelle haben. ``zustand: True`` nimmt sie aus der Abdeckungsprüfung des Daten-Checkers
    (`daten_checker/sensoren.py` filtert ``not e.get("zustand")``) und aus dem Initialwert «0» beim Speichern der
    MQTT-Einstellungen; ``abschnitt: "themen"`` nimmt sie aus der Feldliste der Datenquellen-Fläche (dort baut
    `_themen_gruppe` den eigenen Block). ``match_key`` adressiert den Inbound-Cache (``inv_live``/``<id>``/``thema_<e>``).
    """
    from backend.services.themen_store import eintrag_topic_key, lade_themen
    from backend.utils.investition_filter import UEBERBLICK_TYPEN

    if inv.typ not in UEBERBLICK_TYPEN:
        return []
    out: list[dict] = []
    for thema in lade_themen(anlage.sensor_mapping, inv.id)["liste"]:
        for eintrag in thema["eintraege"]:
            key = eintrag_topic_key(eintrag["id"])
            label = f"{thema['name']} · {eintrag['label']}"
            out.append({
                "topic": f"{inv_live_prefix}/{key}",
                "zustand": True,
                "text": True,
                "label": f"{inv.bezeichnung} – {label}",
                "kategorie": "live",
                "typ": inv.typ,
                "match_key": ("inv_live", str(inv.id), key),
                "feld": key,
                "feld_label": label,
                "einheit": "",
                "hinweis": "",
                "bedarf": "optional",
                "bedarf_gruppe": None,
                "erweitert": False,
                "abschnitt": "themen",
                "gruppe_id": gruppe_id,
                "gruppe_titel": gruppe_titel,
            })
    return out
