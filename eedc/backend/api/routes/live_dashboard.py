"""
Live Dashboard API - Echtzeit-Leistungsdaten.

GET /api/live/{anlage_id} — Aktuelle Leistungswerte für eine Anlage.
GET /api/live/{anlage_id}/tagesverlauf — Stündlicher Leistungsverlauf.
"""

import logging
import random
import re
from datetime import date, datetime, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core import zustands_kanon
from backend.core.betriebsmodus import BETRIEBSMODUS_LABEL, HEIZEN
from backend.core.zustands_kanon import LAEDT, VERBUNDEN, WARTET
from backend.core.berechnungen.temperatur import spreizung_k
from backend.core.exceptions import not_found
from backend.api.deps import get_db
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.tages_energie_profil import TagesEnergieProfil
from backend.utils.investition_filter import aktiv_jetzt
from backend.services.live_power_service import LivePowerService, get_live_power_service

logger = logging.getLogger(__name__)


router = APIRouter()


# ── Response Models ──────────────────────────────────────────────────────────

class LiveFahrzeug(BaseModel):
    """Ein E-Auto in der Wallbox-Kachel (#341/#348, Plan 1.4a).

    Auch Autos OHNE eigenen Knoten stehen hier — die nur einen Ladestand melden
    und die, deren Leistungssensor mit der Wallbox geteilt ist. Jeder Wert ist
    einzeln optional: fehlt er, steht dort nichts statt einer 0 (ADR-002/P4).
    """
    investition_id: int
    label: str
    soc: Optional[float] = None
    #: Momentanleistung des Autos in kW, **vorzeichenbehaftet**: positiv lädt
    #: es, negativ gibt es ab (V2H). `None`, wenn sie nicht getrennt gemessen ist.
    kw: Optional[float] = None
    v2h: bool = False
    # ── P-433-2b K1 (Blatt §2/§5a): was das Fahrzeug selbst meldet — reine Anzeige, nichts gespeichert ──
    # Builder `_fahrzeug_emob`; jeder Wert einzeln optional (P4).
    #: Restreichweite in km.
    reichweite_km: Optional[float] = None
    #: Ladezustand des **Fahrzeugs** (Kanon `core/zustands_kanon.py`, Feld `ladezustand_fahrzeug`) und sein Klartext.
    ladezustand: Optional[str] = None
    ladezustand_label: Optional[str] = None
    #: Ladeziel des Fahrzeugs in % (Zielmarke der Ladestand-Leiste).
    ziel_prozent: Optional[float] = None
    #: Restzeit laut Fahrzeug in Minuten.
    restzeit_min: Optional[float] = None
    #: Zone des Fahrzeugs: `True` zu Hause, `False` unterwegs, `None` ohne Zuordnung — nie eine Position.
    zu_hause: Optional[bool] = None
    #: Stammdatum `ist_dienstlich` (P3-a) — Chip «Dienstwagen» an der Auto-Karte.
    dienstwagen: bool = False
    #: P-433-2b K4 (K4-1): Kilometerstand des zugeordneten km-Zählers (`km_gefahren`), Rohwert gerundet auf ganze km —
    #: nur mit Wert, nie aus der Handeingabe `km_stand` (`betriebsmodus_live.lade_staende_live`).
    km_stand: Optional[float] = None


class LiveSitzung(BaseModel):
    """Die laufende (oder letzte) Ladesitzung am Ladepunkt (P-433-2b K1) — reine Anzeige, Werte der Steuerung."""
    kwh: Optional[float] = None
    dauer_s: Optional[float] = None


class LiveKomponente(BaseModel):
    """Eine Zeile in der Energiebilanz-Tabelle."""
    key: str
    label: str
    icon: str
    erzeugung_kw: Optional[float] = None
    verbrauch_kw: Optional[float] = None
    parent_key: Optional[str] = None
    leistung_kwp: Optional[float] = None  # PV-Strings: installierte Leistung für Auslastungs-Anzeige
    # #398: der aktuelle Betriebsmodus einer Wärmepumpe/Klimaanlage. `None`
    # heißt „keine Zuordnung, kein HA, kein verwertbarer Zustand" — NICHT „aus"
    # (ADR-002/P4). Der Klartext kommt aus dem Kanon mit, damit der Client keine
    # zweite Übersetzungstabelle führt.
    betriebsmodus: Optional[str] = None
    betriebsmodus_label: Optional[str] = None
    #: P-433-1 (Konzept #433 E6): die gemessene Aktion NEBEN dem Kanon-Wert —
    #: heute nur ``leerlauf`` aus ``hvac_action: idle``. Der Kanon-Wert bleibt
    #: (`heizen` bleibt `heizen`, #399); `None` heißt «keine Aktion gemeldet».
    #: Der Klartext kommt wie beim Modus vom Kanon (`BETRIEBSMODUS_AKTION_LABEL`).
    betriebsmodus_aktion: Optional[Literal["leerlauf"]] = None
    betriebsmodus_aktion_label: Optional[str] = None
    # ── #341/#348: Merkmale für die Gruppierung im Energiefluss ─────────────
    # Reine Anreicherung (keine Summe, kein Residual liest sie); alle optional,
    # damit ein neuer Client mit einem alten Backend definiert auf die letzte
    # Kaskadenstufe fällt. ⛔ Jedes Feld, das der Builder setzt und der Client
    # lesen soll, MUSS hier stehen — FastAPI verwirft Undeklariertes still.
    # (`abgabe` bleibt bewusst draußen: der Buchungszweig kommt aus `kategorie`.)
    #: Investitionstyp — an jedem Investitions-Knoten, nie an netz/haushalt/pv_gesamt.
    typ: Optional[str] = None
    #: Nur `typ == "sonstiges"`: die gepflegte Kategorie (erzeuger · abgabe ·
    #: speicher · verbraucher · zaehler …), roh; `None` ohne Pflege.
    kategorie: Optional[str] = None
    #: Nur `pv_*`, nur bei gepflegter Ausrichtung (`pv_orientation.ausrichtung_label`,
    #: ohne Süd-Default); „Ost-West" ist EIN Label.
    ausrichtung_label: Optional[str] = None
    #: Nur `pv_*`: ID des Trägers (Wechselrichter oder Balkonkraftwerk); der
    #: Rest-Knoten eines abtretenden Balkonkraftwerks trägt seine eigene ID.
    traeger_id: Optional[int] = None
    #: Nur `pv_*`, genau dann gesetzt, wenn `traeger_id` es ist: die Bezeichnung
    #: des Trägers (bzw. des BKW-Rests selbst) — die Gruppe heißt im Client
    #: „<traeger_label> (n)" (#341/#348 A1b).
    traeger_label: Optional[str] = None
    #: Nur `batterie_*`: nutzbare Kapazität (SoT `get_speicher_nutzbare_kapazitaet_kwh`).
    kapazitaet_kwh: Optional[float] = None
    #: Nur `wallbox_*`: die zugeordneten Autos (dieselbe Zuordnung wie `parent_key`).
    fahrzeuge: Optional[list[LiveFahrzeug]] = None
    #: Nur `wallbox_*`: „eindeutig" bei genau einer live liefernden Wallbox, sonst „geschaetzt".
    #: Seit P-433-2b K2a auch „eindeutig", wenn die Steuerung am Ladepunkt etwas über das Fahrzeug sagt
    #: (`fahrzeuge_quelle`), und an der einzigen Wallbox ohne solche Aussage (D1). Kein drittes Wort (K2-6).
    fahrzeuge_zuordnung: Optional[Literal["eindeutig", "geschaetzt"]] = None
    # ── P-433-2b K2a (Bauplan K2 E3): was die Steuerung über das Fahrzeug am Ladepunkt sagt ──
    # Builder `_fahrzeug_anzeige_zuordnung`; reine Anzeige, `parent_key` und Summen bleiben unberührt (K2-5).
    #: „steuerung", wenn `fahrzeuge` (oder Gast/unbekannt) aus dem Textfeld `fahrzeug_am_ladepunkt` kommt.
    fahrzeuge_quelle: Optional[Literal["steuerung"]] = None
    #: Die Steuerung kennt kein Fahrzeug (leerer Text), aber eines hängt dran — «Gastfahrzeug» (K2-2).
    gast: bool = False
    #: Die Steuerung nennt ein Fahrzeug, das kein E-Auto als Kennung trägt — «Fahrzeug der Steuerung unbekannt»
    #: (K2-10, D2: der Name selbst steht im Daten-Checker, nicht hier).
    fahrzeug_unbekannt: bool = False
    # ── P-433-3 S1 (#432, Konzept #433 Stufe 3): Gerätewerte einer Wärmepumpe ──
    # Reine Anzeige für den Hub-Überblick (Builder `_wp_geraete_werte`): keine Summe, kein Residual liest sie.
    # Nur `waermepumpe_*`; `None` ohne Zuordnung (P4). Das anlagenweite `warmwasser_temperatur_c` der Antwort
    # bleibt daneben (erste WP mit Wert, E-P3-7).
    #: Vorlauftemperatur in °C.
    vorlauf_c: Optional[float] = None
    #: Rücklauftemperatur in °C.
    ruecklauf_c: Optional[float] = None
    #: Spreizung Vorlauf − Rücklauf in K (Layer `core/berechnungen/temperatur.spreizung_k`); `None` ohne beide.
    spreizung_k: Optional[float] = None
    #: Warmwasser-Temperatur DIESES Geräts in °C.
    warmwasser_c: Optional[float] = None
    #: Momentane Leistung der Zusatzheizung (Heizstab) in W — ein Teil von `verbrauch_kw`, nie dazu addiert.
    heizstab_w: Optional[float] = None
    # ── P-433-2b K1 (Konzept #433, Blatt §1/§5a): Zustand und Sitzung am Ladepunkt ──
    # Reine Anzeige (Builder `_wallbox_emob_werte`), nur `wallbox_*`, `None` ohne Zuordnung (P4). Der Zustand ist
    # gemessen, nie aus der Leistung abgeleitet (K-2). Klartexte aus dem Kanon `core/zustands_kanon.py`.
    ladezustand: Optional[str] = None
    ladezustand_label: Optional[str] = None
    lademodus: Optional[str] = None
    lademodus_label: Optional[str] = None
    sitzung: Optional[LiveSitzung] = None
    #: Ladestrom in A.
    ladestrom_a: Optional[float] = None
    #: Anzahl aktiver Phasen.
    phasen_aktiv: Optional[float] = None
    #: Ladeziel der Steuerung in %.
    ziel_prozent: Optional[float] = None
    #: Restzeit der Steuerung in Minuten.
    restzeit_min: Optional[float] = None


class LiveGauge(BaseModel):
    """Ein Gauge-Chart (SoC, Netz-Richtung, Autarkie)."""
    key: str
    label: str
    wert: float
    min_wert: float = 0
    max_wert: float = 100
    einheit: str = "%"


class LiveInnengeraet(BaseModel):
    """Ein Innengerät einer Split-Klimaanlage im Live-Bild (#263).

    Alle drei Werte sind optional und einzeln — ein Innengerät kann einen
    Temperatur-Sensor haben und keinen Leistungs-Sensor. Fehlt einer, steht
    dort nichts statt einer 0 (ADR-002/P4).
    """
    investition_id: int
    innengeraet_id: int
    bezeichnung: str
    leistung_w: Optional[float] = None
    soll_temperatur_c: Optional[float] = None
    ist_temperatur_c: Optional[float] = None


class LiveThemaEintrag(BaseModel):
    """Ein Themen-Eintrag mit Wert (Themen-Kacheln 4.2.0) — der Wert **wie geliefert**, formatiert nur im Client."""
    id: str
    label: str
    wert: str
    einheit: str = ""
    #: ``last_changed`` des HA-States bzw. Empfang über MQTT (ISO); ``None`` ohne Angabe.
    zeitpunkt: Optional[str] = None
    device_class: Optional[str] = None
    #: ``"ha"`` oder ``"mqtt"``.
    quelle: str
    #: TH-E2: ``entity_id`` (HA) bzw. das volle Inbound-Topic (MQTT) — für den Tooltip der Karte «Themen».
    kennung: Optional[str] = None


class LiveThema(BaseModel):
    """Ein Thema eines Geräts mit mindestens einem Eintrag mit Wert — Store-Reihenfolge, Einträge ohne Wert fehlen."""
    investition_id: int
    id: str
    name: str
    eintraege: list[LiveThemaEintrag]


class LiveDashboardResponse(BaseModel):
    anlage_id: int
    anlage_name: str
    zeitpunkt: str
    verfuegbar: bool

    komponenten: list[LiveKomponente]
    summe_erzeugung_kw: float
    summe_verbrauch_kw: float
    summe_pv_kw: float = 0
    #: P-433-1 (Konzept #433 E7 a): was das Haus jetzt verbraucht —
    #: Σ Quellen − Einspeisung − Σ Speicherladung − Abgabe (Builder
    #: `_verbrauch_gesamt`). `None`, solange kein Netzwert vorliegt.
    verbrauch_gesamt_kw: Optional[float] = None

    gauges: list[LiveGauge]

    heute_pv_kwh: Optional[float] = None
    heute_einspeisung_kwh: Optional[float] = None
    heute_netzbezug_kwh: Optional[float] = None
    heute_eigenverbrauch_kwh: Optional[float] = None
    #: Teil 2u «Netzstrom über den Speicher» (Gernot 26.11.2026): Autarkie und Eigenverbrauchsquote des Tages aus dem
    #: Layer (`LivePowerService._tages_kennzahlen`) — der Client rechnet sie nicht mehr. Mit Netzlade-Zähler der
    #: Netz-Anteil der Entladung (kein Eigenverbrauch); sonst `None`.
    heute_autarkie_prozent: Optional[float] = None
    heute_eigenverbrauch_quote_prozent: Optional[float] = None
    heute_netzstrom_ueber_speicher_kwh: Optional[float] = None

    gestern_pv_kwh: Optional[float] = None
    gestern_einspeisung_kwh: Optional[float] = None
    gestern_netzbezug_kwh: Optional[float] = None
    gestern_eigenverbrauch_kwh: Optional[float] = None

    heute_kwh_pro_komponente: Optional[dict[str, float]] = None

    warmwasser_temperatur_c: Optional[float] = None

    #: #263 — Live-Werte je Innengerät einer Split-Klimaanlage. **Reine
    #: Anzeige**: sie gehen in keine Summe und keine Bilanz — die Leistung
    #: eines Innengeräts ist eine Teilmenge der Geräteleistung, die als
    #: Komponente schon zählt. `None`, solange kein einziger Wert ankommt.
    innengeraete: Optional[list[LiveInnengeraet]] = None

    #: P-433-2b K1 (Blatt §4): die Autos, die an **keiner** live liefernden Wallbox stehen (keine Wallbox liefert,
    #: oder die Anlage hat keine) — Träger der Hub-Karte E-Auto. Autos an einer Wallbox stehen in deren `fahrzeuge`.
    #: Seit P-433-2b K2a auch die Autos, die an keiner Wallbox zugeordnet sind, weil jede live liefernde Wallbox eine
    #: Steuerungs-Aussage trägt (Treffer eines anderen Autos, Gast, unbekanntes Fahrzeug).
    fahrzeuge_ohne_wallbox: Optional[list[LiveFahrzeug]] = None

    #: Themen-Kacheln (4.2.0, Bauplan TH-E1 §1.4): je Gerät mit Block «Überblick» die Themen mit Wert — **reine
    #: Anzeige**, in keiner Summe. `None`, solange kein einziger Eintrag einen Wert hat (Muster `innengeraete`, G5).
    themen: Optional[list[LiveThema]] = None


class TagesverlaufSerie(BaseModel):
    """Beschreibung einer Kurve im Tagesverlauf-Chart."""
    key: str              # z.B. "pv_3", "batterie_5", "wallbox_6", "netz", "haushalt"
    label: str            # z.B. "PV Süd", "BYD HVS 10.2"
    kategorie: str        # "pv", "batterie", "wallbox", "waermepumpe", "sonstige", "netz", "haushalt"
    farbe: str            # Hex-Farbe, z.B. "#f59e0b" (Kanon, s. lib/colors.ts)
    seite: str            # "quelle" (positiv) oder "senke" (negativ), oder "overlay" (sekundäre Y-Achse)
    bidirektional: bool = False  # Speicher/Netz: wechselt dynamisch die Seite
    einheit: Optional[str] = None  # Nur für Overlay-Serien, z.B. "ct/kWh"
    max_w: Optional[float] = None  # Optional: Plausibilitäts-Obergrenze für Leistungswerte


class TagesverlaufPunkt(BaseModel):
    """Ein Stunden-Datenpunkt im Tagesverlauf."""
    zeit: str  # "14:00"
    werte: dict[str, float] = {}  # {serie_key: kW-Wert mit Vorzeichen}


class TagesverlaufResponse(BaseModel):
    anlage_id: int
    datum: str  # "2026-03-14"
    serien: list[TagesverlaufSerie] = []
    punkte: list[TagesverlaufPunkt] = []
    #: Investitionen ohne HA-Leistungssensor — der Chart nennt sie («Nicht dargestellt …», #109/N-447). Ohne das Feld
    #: streicht FastAPI die Liste, die der Dienst liefert (T1, seit `b7a225fa` nur im TS-Typ ergänzt).
    uebersprungen: list[str] = []


class BoersenpreisStunde(BaseModel):
    """Eine bewertete Stunde der Day-Ahead-Kurve."""
    stunde: int              # 0–23, lokale Stunde der Gebotszone
    preis_cent: float        # ct/kWh, netto (ohne Steuern/Netzentgelte) — kann negativ sein
    rang: int                # 1–5 = eine der günstigsten des Fensters, 99 = Rest
    unter_schwelle: bool     # UNGEKAPPT — anders als der Rang nicht auf 5 begrenzt
    # ct/kWh unter (negativ) bzw. über dem optimierten Ø DIESES Tages (N-173).
    # Gegen einen festen Preisaufschlag invariant, anders als jede Prozentzahl.
    abstand_cent: Optional[float] = None


class BoersenpreisTag(BaseModel):
    datum: str                                        # "2026-08-06"
    stunden: list[BoersenpreisStunde] = []
    schwelle_cent: Optional[float] = None             # Günstig-Schwelle DIESES Tages
    optimierter_durchschnitt_cent: Optional[float] = None  # Ø ohne die 3 Peaks
    tages_durchschnitt_cent: Optional[float] = None   # schlichter Ø ALLER Stunden (rapahl-PN 23.08.)


class BoersenpreisResponse(BaseModel):
    """Day-Ahead-Börsenpreise für heute und (ab ~13 Uhr) morgen.

    ``tage`` enthält **nur** Tage mit Preisen. Fehlt morgen, sagt ``hinweis``
    warum — ein stilles Weglassen wäre eine unvollständige Antwort, die sich als
    vollständige ausgibt (ADR-002/P4).
    """
    anlage_id: int
    markt: str                                   # "DE" | "AT"
    tage: list[BoersenpreisTag] = []
    #: Ø Börsenpreis des laufenden Kalendermonats aus der eigenen stündlichen
    #: Mitschrift (Zusage an Rainer). `None`, solange nichts vorliegt — dann
    #: fehlt die Kachel, statt ein halber Tag als „Monatsmittel" zu gelten.
    monats_durchschnitt_cent: Optional[float] = None
    aktuelle_stunde: Optional[int] = None        # lokale Stunde in der Gebotszone
    heute: Optional[str] = None                  # Datum von „heute" in derselben Zone
    hinweis: Optional[str] = None                # gesetzt, wenn ein Tag fehlt
    #: Endpreis der laufenden Stunde in ct/kWh — das, was der Anwender
    #: tatsächlich zahlt (Börsenanteil **plus** Netzentgelte, Steuern, Abgaben).
    #: Quelle ist ausschließlich der zugeordnete Strompreis-Sensor
    #: (``TagesEnergieProfil.strompreis_cent``, Tibber/aWATTar/EPEX-Endpreis).
    #:
    #: ⚠ **Bewusst KEIN Rückfall auf den Tarif-Arbeitspreis** (N-173/R2, rapahl):
    #: Wer einen dynamischen Tarif fährt, hat dort einen gemittelten oder
    #: geschätzten Wert stehen — ihn als „Endpreis der laufenden Stunde"
    #: auszugeben wäre eine erfundene Genauigkeit. Ohne Sensor bleibt das Feld
    #: ``None`` und die Kachel fehlt, wie bei allen anderen Kennzahlen dieses
    #: Blocks auch.
    endpreis_jetzt_cent: Optional[float] = None


# ── Demo-Daten ───────────────────────────────────────────────────────────────
#
# EINE Demo-Anlage für Energiefluss, Tagesverlauf und Heute-Kacheln — sonst
# widerspricht sich die Demo-Box beim Durchklicken. Der Bestand ist so gewählt,
# dass die Gruppierung des Energieflusses (#341/#348) sichtbar wird: sechs
# PV-Strings an zwei Wechselrichtern in drei Ausrichtungen, zwei Wallboxen,
# zwei E-Autos (eines meldet nur seinen Ladestand und hat deshalb keinen
# eigenen Knoten), zwei Sonstige Verbraucher. Die Merkmale je Knoten (`typ`,
# `kategorie`, `ausrichtung_label`, `traeger_id`, `traeger_label`,
# `kapazitaet_kwh`, `fahrzeuge`) stehen hier so, wie der Live-Builder sie für
# diesen Bestand liefern würde.

#: Die zwei Demo-Wechselrichter: Träger-ID → Bezeichnung (`traeger_label`).
_DEMO_WECHSELRICHTER: dict[int, str] = {20: "WR Hausdach", 21: "WR Garage"}

#: (Investitions-ID, Bezeichnung, Ausrichtung, Träger-ID (Wechselrichter),
#:  kWp, kW jetzt, Spitzenstunde, kWh heute)
_DEMO_PV_STRINGS: tuple[tuple, ...] = (
    (1, "PV Süd (String A)", "Süd", 20, 4.0, 2.8, 13.0, 12.1),
    (2, "PV Ost (String B)", "Ost", 20, 2.0, 1.4, 10.5, 6.2),
    (7, "PV Süd (String C)", "Süd", 20, 2.5, 1.9, 13.0, 7.4),
    (8, "PV Ost (String D)", "Ost", 21, 2.0, 1.0, 10.5, 5.1),
    (9, "PV West (String E)", "West", 21, 2.0, 1.3, 15.5, 5.6),
    (10, "PV West (String F)", "West", 21, 1.5, 0.9, 15.5, 4.3),
)
_DEMO_KWP_GESAMT = sum(s[4] for s in _DEMO_PV_STRINGS)

#: Zwei Sonstige Verbraucher: (Investitions-ID, Bezeichnung).
_DEMO_POOL = (13, "Poolpumpe")
_DEMO_SAUNA = (14, "Sauna")


#: P-433-2 (H2, Master 24.10.2026): die festen Demo-IDs je Investitionstyp, in Knoten-Reihenfolge.
#: Der Hub ordnet Live-Knoten über `<typ>_<investition.id>` zu — mit festen IDs fand die Demo dort
#: kein Gerät (gemessen: `create_demo_data` legt die WP als ID 4 an, die Demo nannte sie 5).
_DEMO_SLOTS: dict[str, tuple[int, ...]] = {
    "pv-module": tuple(s[0] for s in _DEMO_PV_STRINGS),
    "speicher": (3,),
    "e-auto": (4, 12),
    "waermepumpe": (5,),
    "wallbox": (6, 11),
    "sonstiges": (_DEMO_POOL[0], _DEMO_SAUNA[0]),
    "wechselrichter": tuple(_DEMO_WECHSELRICHTER),
}

#: Knoten-, Gauge- und Heute-Schlüssel der Demo, die eine Investitions-ID tragen.
_DEMO_KEY = re.compile(r"^(pv|batterie|eauto|wallbox|waermepumpe|sonstige|soc)_(\d+)(.*)$")


def _demo_id_karte(ids_je_typ: dict[str, list[int]]) -> dict[int, int]:
    """Feste Demo-ID → ID der Anlage: der n-te Demo-Knoten eines Typs nimmt die n-te aktive Investition
    dieses Typs. Ohne passende Investition bleibt die feste ID (Rückfall auf die bisherigen Keys); nur
    wenn sie schon eine echte Investition trägt, bekommt der Knoten eine freie ID, damit kein Key doppelt
    vorkommt (`soc_<id>` teilen sich Speicher und E-Auto)."""
    karte = {
        slot: inv_id
        for typ, slots in _DEMO_SLOTS.items()
        for slot, inv_id in zip(slots, ids_je_typ.get(typ, []))
    }
    belegt = set(karte.values())
    frei = max([*belegt, *(s for slots in _DEMO_SLOTS.values() for s in slots)]) + 1
    for slot in (s for slots in _DEMO_SLOTS.values() for s in slots if s not in karte):
        if slot in belegt:
            karte[slot], frei = frei, frei + 1
        else:
            karte[slot] = slot
        belegt.add(karte[slot])
    return karte


def _demo_key(key: str, karte: dict[int, int]) -> str:
    m = _DEMO_KEY.match(key)
    return f"{m[1]}_{karte.get(int(m[2]), int(m[2]))}{m[3]}" if m else key


def _demo_auf_anlage(daten: dict, karte: dict[int, int]) -> dict:
    """Schreibt die IDs einer Demo-Antwort (Live oder Tagesverlauf) auf die Investitionen der Anlage um."""
    for k in daten.get("komponenten", []):
        k["key"] = _demo_key(k["key"], karte)
        if k.get("parent_key"):
            k["parent_key"] = _demo_key(k["parent_key"], karte)
        if k.get("traeger_id") is not None:
            k["traeger_id"] = karte.get(k["traeger_id"], k["traeger_id"])
        for f in k.get("fahrzeuge") or []:
            f["investition_id"] = karte.get(f["investition_id"], f["investition_id"])
    for f in daten.get("fahrzeuge_ohne_wallbox") or []:
        f["investition_id"] = karte.get(f["investition_id"], f["investition_id"])
    for t in daten.get("themen") or []:
        t["investition_id"] = karte.get(t["investition_id"], t["investition_id"])
    for gruppe in ("gauges", "serien"):
        for g in daten.get(gruppe, []):
            g["key"] = _demo_key(g["key"], karte)
    if daten.get("heute_kwh_pro_komponente"):
        daten["heute_kwh_pro_komponente"] = {
            _demo_key(k, karte): v for k, v in daten["heute_kwh_pro_komponente"].items()
        }
    for punkt in daten.get("punkte", []):
        punkt["werte"] = {_demo_key(k, karte): v for k, v in punkt["werte"].items()}
    return daten


async def _demo_karte_der_anlage(db: AsyncSession, anlage_id: int) -> dict[int, int]:
    """Die ID-Karte der Demo für diese Anlage — aktive Investitionen je Typ, nach ID sortiert."""
    invs = (await db.execute(
        select(Investition.typ, Investition.id)
        .where(Investition.anlage_id == anlage_id, aktiv_jetzt())
        .order_by(Investition.id)
    )).all()
    ids_je_typ: dict[str, list[int]] = {}
    for typ, inv_id in invs:
        ids_je_typ.setdefault(typ, []).append(inv_id)
    return _demo_id_karte(ids_je_typ)


def _demo_ladepunkt(ladezustand: str, lademodus: Optional[str]) -> dict:
    """Zustand und Lademodus eines Demo-Ladepunkts mit Klartext aus dem Kanon — die Form von `_wallbox_zustand`."""
    out = {"ladezustand": ladezustand, "ladezustand_label": zustands_kanon.label("ladezustand", ladezustand)}
    if lademodus is not None:
        out.update(lademodus=lademodus, lademodus_label=zustands_kanon.label("lademodus", lademodus))
    return out


#: Demo-Themen (Galerie 4.2.0, Entscheid Master 1.11.2026): fest je Gerätetyp, unabhängig von der Konfiguration der
#: Anlage — (Demo-Slot des Geräts, Thema, ((Label, Rohwert, Einheit, device_class), …)). Der Slot ist die feste Demo-ID
#: des ersten Knotens seines Typs (`_DEMO_SLOTS`); `_demo_auf_anlage` schreibt sie auf die Investition der Anlage um.
#: Rohwerte wie der HA-State (`"259.5"`, `"locked"`), formatiert nur im Client (`themenKacheln.ts`). Der Rohwert
#: `None` steht für «Zeitstempel in 40 Tagen» (`device_class: timestamp`, `_demo_themen`).
_DEMO_THEMEN: tuple[tuple[int, str, tuple[tuple[str, Optional[str], str, Optional[str]], ...]], ...] = (
    (5, "Anlagenstatus", (("Verdichter", "an", "", None), ("Störung", "keine", "", None),
                          ("Betriebsstunden", "4812", "h", "duration"))),
    (5, "Service", (("Nächste Wartung", None, "", "timestamp"),)),
    (6, "Ladepunkt", (("Phasen", "3", "", None), ("Stromstärke", "16", "A", "current"), ("Freigabe", "on", "", None))),
    (4, "Fahrzeugzustand", (("Türen", "locked", "", None), ("Reifen vorne links", "259.5", "kPa", "pressure"),
                            ("Fenster", "closed", "", None))),
    (4, "Klima", (("Innentemperatur", "21.5", "°C", "temperature"), ("Vorklimatisierung", "off", "", None))),
)


def _demo_themen() -> list[dict]:
    """Die Demo-Themen in der Form von `LiveThema` (Themen-Kacheln 4.2.0) — Quelle «ha», Kennung `sensor.demo_…`.

    Reine Anzeige wie im echten Pfad (`_themen_live`): keine Summe liest sie. IDs `t<n>`/`e<n>` je Gerät fortlaufend
    wie im Store (`services/themen_store.py`).
    """
    jetzt = datetime.now().astimezone()
    wartung = (jetzt.replace(hour=9, minute=0, second=0, microsecond=0) + timedelta(days=40)).isoformat()
    zaehler: dict[int, int] = {}
    out: list[dict] = []
    for slot, name, eintraege in _DEMO_THEMEN:
        n = zaehler.get(slot, 0)
        zaehler[slot] = n + len(eintraege) + 1
        out.append({"investition_id": slot, "id": f"t{n + 1}", "name": name, "eintraege": [
            {"id": f"e{n + 2 + i}", "label": label, "wert": wert if wert is not None else wartung, "einheit": einheit,
             "zeitpunkt": jetzt.isoformat(timespec="seconds"), "device_class": dc, "quelle": "ha",
             "kennung": f"sensor.demo_{slot}_{n + 2 + i}"}
            for i, (label, wert, einheit, dc) in enumerate(eintraege)
        ]})
    return out


def _generate_demo_data(anlage_id: int, anlage_name: str) -> dict:
    """Simulierte Live-Daten der Demo-Anlage (Bestand s. `_DEMO_PV_STRINGS`).

    Die Netzleistung ist der Rest der Bilanz — Σ Quellen = Σ Senken, wie im
    echten Builder; Autarkie und Eigenverbrauchsquote rechnen nach derselben
    Formel. Die Auto-Zuordnung folgt `_fahrzeug_zuordnung` (Wallboxen 6, 11 ·
    Autos 4, 12 nach ID reihum ⇒ ID.4 → go-eCharger, Zoe → Carport), und bei
    zwei Wallboxen heißt sie „geschaetzt".

    P-433-2b K2a (Bauplan K2 E3, D1): die Steuerung des go-eCharger meldet das Fahrzeug «id4» — die Kennung des
    ID.4 —, also steht der ID.4 dort «eindeutig» mit Quelle Steuerung (`_fahrzeug_anzeige_zuordnung`); der Carport
    ist die einzige Wallbox ohne Steuerungs-Aussage und trägt die Zoe ebenfalls «eindeutig». Die Kennung selbst steht
    nicht in der Antwort (P8), sie ist ein Stammdatum.
    """
    def jitter(base: float, pct: float = 0.1) -> float:
        return round(base * (1 + random.uniform(-pct, pct)), 2)

    pv_kw_je = {sid: jitter(kw) for sid, _l, _a, _t, _kwp, kw, _p, _e in _DEMO_PV_STRINGS}
    pv_kw = round(sum(pv_kw_je.values()), 2)

    batt_kw = jitter(0.5)
    ist_ladung = random.random() > 0.4
    batt_ladung = batt_kw if ist_ladung else 0.0
    batt_entladung = 0.0 if ist_ladung else batt_kw
    wallbox_kw = jitter(7.4) if random.random() > 0.25 else 0
    eauto_kw = round(wallbox_kw * random.uniform(0.85, 0.95), 2) if wallbox_kw > 0 else 0
    wallbox2_kw = jitter(3.7) if random.random() > 0.7 else 0
    wp_kw = jitter(1.8)
    # P-433-3 S1: Gerätewerte der Demo-Wärmepumpe (Spreizung um 5 K, Warmwasser wie bisher um 48 °C).
    vorlauf_c = round(34.2 + random.uniform(-0.8, 0.8), 1)
    ruecklauf_c = round(vorlauf_c - 5.0 + random.uniform(-0.3, 0.3), 1)
    warmwasser_c = round(48.0 + random.uniform(-1.5, 1.5), 1)
    pool_kw = jitter(0.8)
    sauna_kw = jitter(6.0) if random.random() > 0.8 else 0
    haushalt_kw = jitter(0.6)
    batt_soc = min(100, max(0, 72 + random.randint(-5, 5)))
    eauto_soc = min(100, max(0, 45 + random.randint(-3, 3)))
    zoe_soc = min(100, max(0, 68 + random.randint(-3, 3)))

    # Energiebilanz: das Netz schließt sie (das E-Auto hinter der Wallbox ist
    # ein Kind und zählt nicht ein zweites Mal).
    senken_ohne_netz = (haushalt_kw + wallbox_kw + wallbox2_kw + wp_kw
                        + pool_kw + sauna_kw + batt_ladung)
    netto = pv_kw + batt_entladung - senken_ohne_netz
    einsp_kw = round(max(0.0, netto), 2)
    bezug_kw = round(max(0.0, -netto), 2)
    summe_erz = pv_kw + bezug_kw + batt_entladung
    summe_vrb = einsp_kw + senken_ohne_netz

    # Autarkie/EV wie `live_komponenten_builder` (Netzpunkt-Bilanz).
    direkt = max(0.0, pv_kw - einsp_kw - batt_ladung)
    eigenverbrauch = direkt + batt_entladung
    gesamt_verbrauch = eigenverbrauch + bezug_kw
    autarkie = round(eigenverbrauch / gesamt_verbrauch * 100, 0) if gesamt_verbrauch > 0 else 0
    ev_quote = round(eigenverbrauch / pv_kw * 100, 0) if pv_kw > 0 else 0

    netto_w = round((bezug_kw - einsp_kw) * 1000, 0)
    max_netz = max(einsp_kw * 1000, bezug_kw * 1000, 1)

    # Batterie heute: Ladung + Entladung getrennt (wie der echte Pfad in
    # live_history_service: `batterie_<id>_ladung`/`_entladung` + Summe `batterie_<id>`).
    # Ohne die getrennten Keys rendert LiveHeuteKacheln keine Batterie-Kachel → Lücke.
    batt_ladung_kwh = round(6.0 + random.uniform(-0.5, 0.5), 1)
    batt_entladung_kwh = round(4.5 + random.uniform(-0.5, 0.5), 1)
    pv_kwh_je = {sid: round(kwh * (1 + random.uniform(-0.05, 0.05)), 1)
                 for sid, _l, _a, _t, _kwp, _kw, _p, kwh in _DEMO_PV_STRINGS}
    pv_kwh = round(sum(pv_kwh_je.values()), 1)
    bezug_kwh = round(3.1 + random.uniform(-0.3, 0.3), 1)
    wallbox_kwh = round(14.7 + random.uniform(-1, 1), 1)
    wallbox2_kwh = round(4.2 + random.uniform(-0.4, 0.4), 1)
    wp_kwh = round(5.2 + random.uniform(-0.3, 0.3), 1)
    pool_kwh = round(3.1 + random.uniform(-0.2, 0.2), 1)
    sauna_kwh = round(2.0 + random.uniform(-0.2, 0.2), 1)
    haushalt_kwh = round(6.8 + random.uniform(-0.5, 0.5), 1)
    # Tagesbilanz wie im Moment: die Einspeisung ist der Rest.
    einsp_kwh = round(max(0.0, pv_kwh + bezug_kwh + batt_entladung_kwh - (
        batt_ladung_kwh + wallbox_kwh + wallbox2_kwh + wp_kwh
        + pool_kwh + sauna_kwh + haushalt_kwh)), 1)

    komponenten: list[dict] = [
        {"key": f"pv_{sid}", "label": label, "icon": "sun",
         "erzeugung_kw": pv_kw_je[sid], "verbrauch_kw": None,
         "leistung_kwp": kwp, "typ": "pv-module",
         "ausrichtung_label": ausr, "traeger_id": traeger,
         "traeger_label": _DEMO_WECHSELRICHTER[traeger]}
        for sid, label, ausr, traeger, kwp, _kw, _p, _e in _DEMO_PV_STRINGS
    ]
    komponenten += [
        {"key": "netz", "label": "Stromnetz", "icon": "zap",
         "erzeugung_kw": bezug_kw if bezug_kw > 0 else None,
         "verbrauch_kw": einsp_kw if einsp_kw > 0 else None},
        {"key": "batterie_3", "label": "BYD HVS 10.2", "icon": "battery",
         "erzeugung_kw": batt_kw if not ist_ladung else None,
         "verbrauch_kw": batt_kw if ist_ladung else None,
         "typ": "speicher", "kapazitaet_kwh": 10.2},
        # P-433-2b K1 (Bauplan E3): Zustand und Sitzung wie vom Builder (`_wallbox_emob_werte`), Fahrzeugwerte wie
        # `_fahrzeug_emob`. Der Demo-Zustand folgt der Demo-Leistung (lädt nur mit Leistung) — das ist Demo-Synthese,
        # keine Regel: der echte Pfad leitet keinen Zustand aus kW ab (K-2).
        {"key": "wallbox_6", "label": "go-eCharger", "icon": "plug",
         "erzeugung_kw": None, "verbrauch_kw": wallbox_kw, "typ": "wallbox",
         **_demo_ladepunkt(LAEDT if wallbox_kw > 0 else WARTET, "pv"),
         "sitzung": {"kwh": 9.8, "dauer_s": 7800.0}, "ladestrom_a": 16.0, "phasen_aktiv": 3.0,
         "fahrzeuge": [{"investition_id": 4, "label": "VW ID.4", "soc": eauto_soc,
                        "kw": eauto_kw, "v2h": False, "reichweite_km": 312.0, "ziel_prozent": 80.0,
                        "km_stand": 23037.0, "zu_hause": True}],
         "fahrzeuge_zuordnung": "eindeutig", "fahrzeuge_quelle": "steuerung"},
        {"key": "eauto_4", "label": "VW ID.4", "icon": "car",
         "erzeugung_kw": None, "verbrauch_kw": eauto_kw,
         "parent_key": "wallbox_6", "typ": "e-auto"},
        # Die Zoe meldet nur ihren Ladestand: kein eigener Knoten (wie im
        # Builder), sie steht allein in `fahrzeuge` der Carport-Wallbox.
        {"key": "wallbox_11", "label": "Wallbox Carport", "icon": "plug",
         "erzeugung_kw": None, "verbrauch_kw": wallbox2_kw, "typ": "wallbox",
         **_demo_ladepunkt(LAEDT if wallbox2_kw > 0 else VERBUNDEN, None),
         "fahrzeuge": [{"investition_id": 12, "label": "Renault Zoe", "soc": zoe_soc,
                        "kw": None, "v2h": False, "reichweite_km": 140.0, "km_stand": 61420.0,
                        "zu_hause": True}],
         "fahrzeuge_zuordnung": "eindeutig"},
        # P-433-2 (E-P2-9): Modus wie vom Builder (Kanon-Wert + Klartext), damit Galerie und Lab den
        # Hub-Überblick im Zielzustand zeigen (Modus-Chip, Kachel-Zeile «Heizen»).
        # P-433-3 S1: Gerätewerte wie vom Builder (`_wp_geraete_werte`) — Vorlauf/Rücklauf, dieselbe
        # Warmwasser-Temperatur wie anlagenweit, die Zusatzheizung steht (0 W).
        {"key": "waermepumpe_5", "label": "Viessmann Vitocal", "icon": "flame",
         "erzeugung_kw": None, "verbrauch_kw": wp_kw, "typ": "waermepumpe",
         "betriebsmodus": HEIZEN, "betriebsmodus_label": BETRIEBSMODUS_LABEL[HEIZEN],
         "vorlauf_c": vorlauf_c, "ruecklauf_c": ruecklauf_c,
         "spreizung_k": round(spreizung_k(vorlauf_c, ruecklauf_c), 1),
         "warmwasser_c": warmwasser_c, "heizstab_w": 0.0},
        {"key": f"sonstige_{_DEMO_POOL[0]}", "label": _DEMO_POOL[1], "icon": "wrench",
         "erzeugung_kw": None, "verbrauch_kw": pool_kw,
         "typ": "sonstiges", "kategorie": "verbraucher"},
        {"key": f"sonstige_{_DEMO_SAUNA[0]}", "label": _DEMO_SAUNA[1], "icon": "wrench",
         "erzeugung_kw": None, "verbrauch_kw": sauna_kw,
         "typ": "sonstiges", "kategorie": "verbraucher"},
        {"key": "haushalt", "label": "Restverbrauch", "icon": "home",
         "erzeugung_kw": None, "verbrauch_kw": haushalt_kw},
    ]

    heute_pro_komp: dict[str, float] = {f"pv_{sid}": kwh for sid, kwh in pv_kwh_je.items()}
    heute_pro_komp.update({
        "netz_bezug": bezug_kwh,
        "netz_einspeisung": einsp_kwh,
        "batterie_3_ladung": batt_ladung_kwh,
        "batterie_3_entladung": batt_entladung_kwh,
        "batterie_3": round(batt_ladung_kwh + batt_entladung_kwh, 1),
        "wallbox_6": wallbox_kwh,
        "eauto_4": round(8.3 + random.uniform(-0.5, 0.5), 1),
        "wallbox_11": wallbox2_kwh,
        "waermepumpe_5": wp_kwh,
        f"sonstige_{_DEMO_POOL[0]}": pool_kwh,
        f"sonstige_{_DEMO_SAUNA[0]}": sauna_kwh,
        "haushalt": haushalt_kwh,
    })

    return {
        "anlage_id": anlage_id,
        "anlage_name": anlage_name,
        "zeitpunkt": datetime.now().isoformat(),
        "verfuegbar": True,
        "komponenten": komponenten,
        "summe_erzeugung_kw": round(summe_erz, 2),
        "summe_verbrauch_kw": round(summe_vrb, 2),
        # P-433-1: wie im Builder — Quellen − Einspeisung − Speicherladung (keine Abgabe in der Demo).
        "verbrauch_gesamt_kw": round(summe_erz - einsp_kw - batt_ladung, 2),
        "summe_pv_kw": round(pv_kw, 2),
        "gauges": [
            {"key": "netz", "label": "Netz", "wert": netto_w,
             "min_wert": -max_netz, "max_wert": max_netz, "einheit": "W"},
            {"key": "soc_3", "label": "BYD HVS 10.2", "wert": batt_soc,
             "min_wert": 0, "max_wert": 100, "einheit": "%"},
            {"key": "soc_4", "label": "VW ID.4", "wert": eauto_soc,
             "min_wert": 0, "max_wert": 100, "einheit": "%"},
            {"key": "soc_12", "label": "Renault Zoe", "wert": zoe_soc,
             "min_wert": 0, "max_wert": 100, "einheit": "%"},
            {"key": "autarkie", "label": "Autarkie", "wert": min(autarkie, 100),
             "min_wert": 0, "max_wert": 100, "einheit": "%"},
            {"key": "eigenverbrauch", "label": "Eigenverbr.", "wert": min(ev_quote, 100),
             "min_wert": 0, "max_wert": 100, "einheit": "%"},
            {"key": "pv_leistung", "label": "PV-Leistung",
             "wert": min(round(pv_kw / _DEMO_KWP_GESAMT * 100, 0), 120),
             "min_wert": 0, "max_wert": 120, "einheit": "% kWp"},
        ],
        "heute_pv_kwh": pv_kwh,
        "heute_einspeisung_kwh": einsp_kwh,
        "heute_netzbezug_kwh": bezug_kwh,
        "heute_eigenverbrauch_kwh": round(pv_kwh - einsp_kwh, 1),
        # Teil 2u: dieselbe Stelle wie der Live-Dienst (ohne Speicher-Mengen: Eigenverbrauch = PV − Einspeisung).
        **{f"heute_{k}": v for k, v in LivePowerService._tages_kennzahlen(
            {"pv": pv_kwh, "einspeisung": einsp_kwh, "netzbezug": bezug_kwh}).items()
           if k in ("autarkie_prozent", "eigenverbrauch_quote_prozent")},
        "gestern_pv_kwh": round(44.5 + random.uniform(-2, 2), 1),
        "gestern_einspeisung_kwh": round(12.1 + random.uniform(-1, 1), 1),
        "gestern_netzbezug_kwh": round(4.2 + random.uniform(-0.5, 0.5), 1),
        "gestern_eigenverbrauch_kwh": round(32.4 + random.uniform(-1, 1), 1),
        "heute_kwh_pro_komponente": heute_pro_komp,
        # P-433-2 (E-P2-9): anlagenweit wie im Builder (erste WP mit Zuordnung).
        "warmwasser_temperatur_c": warmwasser_c,
        # Themen-Kacheln 4.2.0 (Galerie): feste Demo-Themen je Gerätetyp, Form `LiveThema`.
        "themen": _demo_themen(),
    }


# ── Endpoint ─────────────────────────────────────────────────────────────────

@router.get("/{anlage_id}", response_model=LiveDashboardResponse)
async def get_live_data(
    anlage_id: int,
    demo: bool = Query(False, description="Demo-Modus mit simulierten Daten"),
    db: AsyncSession = Depends(get_db),
):
    """Aktuelle Leistungsdaten für eine Anlage."""
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    if demo:
        # P-433-2 (H2): Knoten-Keys auf die Investitionen der Anlage, damit der Hub sie zuordnet.
        return _demo_auf_anlage(
            _generate_demo_data(anlage.id, anlage.anlagenname), await _demo_karte_der_anlage(db, anlage.id),
        )

    service = get_live_power_service()
    daten = await service.get_live_data(anlage, db)
    # Themen-Kacheln (4.2.0): neben dem Leistungspfad, nicht in ihm — Builder und Energiefluss bleiben unberührt.
    daten["themen"] = await _themen_live(db, anlage)
    return daten


async def _themen_live(db: AsyncSession, anlage: Anlage) -> Optional[list[dict]]:
    """Die Themen mit Wert (`betriebsmodus_live.lade_themen_live`, 60-s-Takt) in Geräte- und Store-Reihenfolge.

    Ein Thema ohne einen einzigen Wert fehlt; ohne jeden Wert ``None`` (⇒ ``null``, G5).
    """
    from backend.services.betriebsmodus_live import lade_themen_live
    from backend.services.themen_store import lade_themen
    from backend.utils.investition_filter import sort_investitionen_nach_typ

    werte = await lade_themen_live(db, anlage)
    if not werte:
        return None
    invs = sort_investitionen_nach_typ((await db.execute(
        select(Investition).where(Investition.id.in_(sorted({inv_id for inv_id, _e in werte})))
    )).scalars().all())
    out: list[dict] = []
    for inv in invs:
        for thema in lade_themen(anlage.sensor_mapping, inv.id)["liste"]:
            eintraege = [
                {"id": e["id"], "label": e["label"], **vars(werte[(inv.id, e["id"])])}
                for e in thema["eintraege"] if (inv.id, e["id"]) in werte
            ]
            if eintraege:
                out.append({"investition_id": inv.id, "id": thema["id"], "name": thema["name"], "eintraege": eintraege})
    return out or None


# ── Tagesverlauf Demo-Daten ──────────────────────────────────────────────────

def _generate_demo_tagesverlauf(anlage_id: int) -> dict:
    """Simulierter Tagesverlauf für Demo-Modus (Butterfly-Chart).

    Dieselbe Demo-Anlage wie `_generate_demo_data` — dieselben Schlüssel, damit
    Energiefluss, Tagesverlauf und Heute-Kacheln einander nicht widersprechen.
    Wie im echten Pfad keine E-Auto-Serie: existiert eine Wallbox-Serie, entfällt
    jede E-Auto-Serie (BERECHNUNGEN «Heimladung und Fahrverbrauch», Absatz «Tag und
    Stunde»; docs/EMOBILITAET.md §4.3).
    """
    import math

    now = datetime.now()

    # Farben = Kanon (`lib/colors.ts`, Wächter test_live_tagesverlauf_farben_kanon).
    serien = [
        {"key": f"pv_{sid}", "label": label, "kategorie": "pv",
         "farbe": "#f59e0b", "seite": "quelle", "bidirektional": False}
        for sid, label, *_rest in _DEMO_PV_STRINGS
    ]
    serien += [
        {"key": "batterie_3", "label": "BYD HVS 10.2", "kategorie": "batterie",
         "farbe": "#3b82f6", "seite": "quelle", "bidirektional": True},
        {"key": "wallbox_6", "label": "go-eCharger", "kategorie": "wallbox",
         "farbe": "#06b6d4", "seite": "senke", "bidirektional": False},
        {"key": "wallbox_11", "label": "Wallbox Carport", "kategorie": "wallbox",
         "farbe": "#06b6d4", "seite": "senke", "bidirektional": False},
        {"key": "waermepumpe_5", "label": "Viessmann Vitocal", "kategorie": "waermepumpe",
         "farbe": "#ef4444", "seite": "senke", "bidirektional": False},
        {"key": f"sonstige_{_DEMO_POOL[0]}", "label": _DEMO_POOL[1], "kategorie": "sonstige",
         "farbe": "#6b7280", "seite": "senke", "bidirektional": False},
        {"key": f"sonstige_{_DEMO_SAUNA[0]}", "label": _DEMO_SAUNA[1], "kategorie": "sonstige",
         "farbe": "#6b7280", "seite": "senke", "bidirektional": False},
        {"key": "netz", "label": "Stromnetz", "kategorie": "netz",
         "farbe": "#b91c1c", "seite": "quelle", "bidirektional": True},
        {"key": "haushalt", "label": "Restverbrauch", "kategorie": "haushalt",
         "farbe": "#64748b", "seite": "senke", "bidirektional": False},
    ]

    punkte = []
    lastprofil = {
        0: 0.2, 1: 0.18, 2: 0.15, 3: 0.15, 4: 0.15, 5: 0.2,
        6: 0.25, 7: 0.45, 8: 0.55, 9: 0.40, 10: 0.35,
        11: 0.38, 12: 0.50, 13: 0.45, 14: 0.35, 15: 0.33,
        16: 0.35, 17: 0.50, 18: 0.65, 19: 0.70, 20: 0.55,
        21: 0.40, 22: 0.30, 23: 0.22,
    }

    for m in range(144):
        h_int = m * 10 // 60
        min_int = m * 10 % 60
        if h_int > now.hour or (h_int == now.hour and min_int > now.minute):
            break

        h_float = m / 6.0
        werte: dict[str, float] = {}

        # PV: je String eine Glockenkurve um die Spitzenstunde seiner
        # Ausrichtung (Ost früh, Süd mittags, West nachmittags), Höhe nach kWp.
        pv_total = 0.0
        for sid, _label, _ausr, _tr, kwp, _kw, spitze, _kwh in _DEMO_PV_STRINGS:
            basis = max(0, 0.8 * kwp * math.exp(-((h_float - spitze) ** 2) / 14))
            wert = round(basis * (0.85 + random.uniform(0, 0.3)), 2) if basis > 0.05 else 0
            if wert > 0:
                werte[f"pv_{sid}"] = wert  # Quelle → positiv
                pv_total += wert

        # Haushalt (BDEW H0)
        haushalt = round(lastprofil.get(h_int, 0.3) * (0.8 + random.uniform(0, 0.4)), 2)

        # Wallboxen: go-eCharger nachmittags, Carport morgens
        wallbox = round(random.uniform(3, 7), 2) if (15 <= h_float <= 17 and random.random() > 0.4) else 0
        wallbox2 = round(random.uniform(3, 3.7), 2) if (7 <= h_float <= 8.5 and random.random() > 0.5) else 0

        # WP: Morgens und abends stärker
        wp = round(random.uniform(1.2, 2.5), 2) if h_int in (6, 7, 8, 17, 18, 19) else round(0.3 * random.uniform(0.5, 1.5), 2)

        # Poolpumpe tagsüber, Sauna am frühen Abend
        pool = round(random.uniform(0.7, 0.9), 2) if 10 <= h_float <= 16 else 0
        sauna = round(random.uniform(5.5, 6.5), 2) if (18 <= h_float <= 19.5 and random.random() > 0.3) else 0

        verbrauch_gesamt = haushalt + wallbox + wallbox2 + wp + pool + sauna

        # Batterie: Laden bei PV-Überschuss, Entladen abends
        batt = 0.0
        if 10 <= h_float <= 15 and pv_total > verbrauch_gesamt + 0.5:
            batt = round(min(pv_total - verbrauch_gesamt, 3.0) * random.uniform(0.4, 0.8), 2)
            # Ladung → negativ (Senke)
            werte["batterie_3"] = round(-batt, 2)
        elif 18 <= h_float <= 22 and pv_total < verbrauch_gesamt:
            batt = round(min(verbrauch_gesamt - pv_total, 2.5) * random.uniform(0.3, 0.7), 2)
            # Entladung → positiv (Quelle)
            werte["batterie_3"] = round(batt, 2)

        # Netz: Residual aus PV + Batterie-Entladung - Verbrauch - Batterie-Ladung
        quellen = pv_total + (batt if werte.get("batterie_3", 0) > 0 else 0)
        senken = verbrauch_gesamt + (batt if werte.get("batterie_3", 0) < 0 else 0)
        netto = quellen - senken
        # Positiv = Einspeisung (Senke), Negativ = Bezug (Quelle)
        if abs(netto) > 0.01:
            # Netz: Bezug positiv (Quelle), Einspeisung negativ (Senke)
            werte["netz"] = round(-netto, 2)

        # Senken als negative Werte
        if wallbox > 0.01:
            werte["wallbox_6"] = round(-wallbox, 2)
        if wallbox2 > 0.01:
            werte["wallbox_11"] = round(-wallbox2, 2)
        if wp > 0.05:
            werte["waermepumpe_5"] = round(-wp, 2)
        if pool > 0.01:
            werte[f"sonstige_{_DEMO_POOL[0]}"] = round(-pool, 2)
        if sauna > 0.01:
            werte[f"sonstige_{_DEMO_SAUNA[0]}"] = round(-sauna, 2)
        werte["haushalt"] = round(-haushalt, 2)

        punkte.append({"zeit": f"{h_int:02d}:{min_int:02d}", "werte": werte})

    return {
        "anlage_id": anlage_id,
        "datum": now.strftime("%Y-%m-%d"),
        "serien": serien,
        "punkte": punkte,
    }


# ── Tagesverlauf Endpoint ────────────────────────────────────────────────────

@router.get("/{anlage_id}/tagesverlauf", response_model=TagesverlaufResponse)
async def get_tagesverlauf(
    anlage_id: int,
    demo: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    """Stündlicher Leistungsverlauf für heute (Butterfly-Chart: Quellen +, Senken -)."""
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    if demo:
        # P-433-2 (H2): dieselben Schlüssel wie die Live-Demo derselben Anlage.
        return _demo_auf_anlage(_generate_demo_tagesverlauf(anlage.id), await _demo_karte_der_anlage(db, anlage.id))

    service = get_live_power_service()
    tv_data = await service.get_tagesverlauf(anlage, db)

    return {
        "anlage_id": anlage.id,
        "datum": datetime.now().strftime("%Y-%m-%d"),
        "serien": tv_data.get("serien", []),
        "punkte": tv_data.get("punkte", []),
        "uebersprungen": tv_data.get("uebersprungen", []),
    }


# ── Börsenpreis-Endpoint (#335) ──────────────────────────────────────────────

# Die Veröffentlichungsstunde der Day-Ahead-Auktion steht im SoT der Preis-Schicht
# (`services/preis_tag.py`) — der HA-Export braucht sie seit N-104 ebenso, und eine
# Konstante in zwei Modulen ist genau die Drift, gegen die diese Schicht gebaut ist.
from backend.services.preis_tag import (  # noqa: E402
    DAY_AHEAD_VEROEFFENTLICHUNG_STUNDE,
)


@router.get("/{anlage_id}/boersenpreise", response_model=BoersenpreisResponse)
async def get_boersenpreise(
    anlage_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Bewertete Day-Ahead-Börsenpreise für heute und — sobald veröffentlicht — morgen.

    Bewertet wird über ``services/preis_tag.py``, also über **dieselbe** Schicht,
    aus der auch die HA-Preis-Sensoren ihre Zahlen ziehen. Der Chart zeigt damit
    genau die Stunden als günstig, die ``eedc_preis_rang`` meldet.

    **Je Tag eine eigene Schwelle:** Day-Ahead ist ein Tagesprodukt, und der
    optimierte Ø (ohne die 3 Peaks) wird je Kalendertag gebildet. Ein gemeinsamer
    Ø über 48 Stunden würde an einem teuren Tag keine einzige günstige Stunde
    ausweisen und am billigen fast alle — und stünde damit im Widerspruch zu den
    Sensoren derselben Anlage.

    **Kein Demo-Zweig:** Börsenpreise sind öffentliche Marktdaten, keine
    Anlagendaten. Der Endpunkt liefert im Demo-Modus dieselbe echte Kurve —
    simuliert würde hier nichts glaubwürdiger, nur falsch.
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    from datetime import timedelta

    from backend.services.preis_tag import (
        jetzt_im_markt, lade_preistag, markt_der_anlage,
    )

    markt = markt_der_anlage(anlage)
    now = jetzt_im_markt(markt)
    heute = now.date()
    morgen = heute + timedelta(days=1)

    tage: list[dict] = []
    for datum in (heute, morgen):
        try:
            tag = await lade_preistag(db, anlage, datum, now.hour)
        except Exception as e:
            # Ein Tag, der nicht geladen werden kann, darf den anderen nicht
            # mitreißen — und er wird unten als fehlend ausgewiesen, nicht
            # stillschweigend als „gibt es nicht" behandelt.
            logger.warning(
                "Börsenpreise %s (Anlage %s): %s: %s",
                datum, anlage_id, type(e).__name__, e,
            )
            continue
        if tag is None or not tag.stunden:
            continue
        tage.append({
            "datum": tag.datum.isoformat(),
            "stunden": [
                {
                    "stunde": s.stunde,
                    "preis_cent": s.preis_cent,
                    "rang": s.rang,
                    "unter_schwelle": s.unter_schwelle,
                    "abstand_cent": s.abstand_cent,
                }
                for s in tag.stunden
            ],
            "schwelle_cent": tag.schwelle_cent,
            "optimierter_durchschnitt_cent": tag.optimierter_durchschnitt_cent,
            "tages_durchschnitt_cent": tag.tages_durchschnitt_cent,
        })

    geladene = {t["datum"] for t in tage}
    hinweis: Optional[str] = None
    if heute.isoformat() not in geladene and morgen.isoformat() not in geladene:
        hinweis = (
            "Börsenpreise sind derzeit nicht abrufbar. Ohne Koordinaten der Anlage "
            "lassen sich Tag- und Nachtfenster nicht bestimmen; ansonsten antwortet "
            "die Marktdaten-Quelle gerade nicht."
        )
    elif morgen.isoformat() not in geladene:
        hinweis = (
            f"Für morgen liegen noch keine Börsenpreise vor — die Day-Ahead-Auktion "
            f"veröffentlicht sie gegen {DAY_AHEAD_VEROEFFENTLICHUNG_STUNDE}:00 Uhr."
            if now.hour < DAY_AHEAD_VEROEFFENTLICHUNG_STUNDE
            else "Für morgen liegen noch keine Börsenpreise vor."
        )
    elif heute.isoformat() not in geladene:
        hinweis = "Für heute liegen keine Börsenpreise vor, nur für morgen."

    return {
        "anlage_id": anlage.id,
        "markt": markt,
        "tage": tage,
        "monats_durchschnitt_cent": await _monats_durchschnitt_cent(
            db, anlage_id, heute,
        ),
        "aktuelle_stunde": now.hour,
        "heute": heute.isoformat(),
        "hinweis": hinweis,
        "endpreis_jetzt_cent": await _endpreis_jetzt_cent(
            db, anlage_id, heute, now.hour,
        ),
    }


async def _endpreis_jetzt_cent(
    db, anlage_id: int, heute: date, stunde: int,
) -> Optional[float]:
    """Endpreis der laufenden Stunde — was der Anwender wirklich zahlt.

    **Wunsch von rapahl** (N-173/R2): Der Block zeigte bisher ausschließlich den
    **Börsenpreis**. Der ist die Steuergröße für „wann laden", aber er ist nicht
    der Preis auf der Rechnung — dazwischen liegen Netzentgelte, Steuern und
    Abgaben. Wer prüfen will, was eine Stunde kostet, brauchte bisher einen
    zweiten Blick in Home Assistant.

    Quelle ist ``TagesEnergieProfil.strompreis_cent``, also der **zugeordnete
    Strompreis-Sensor** (Tibber/aWATTar/EPEX). Damit ist es kein zweiter
    Preis-Kanal, sondern dieselbe stündliche Mitschrift, aus der auch die
    Monats- und Tagesauswertungen lesen — Muster wie
    {@link _monats_durchschnitt_cent}.

    ⚠ **Kein Rückfall auf ``Strompreis.netzbezug_arbeitspreis_cent_kwh``.** Das
    Tarif-Feld ist ein **Endpreis inklusive Börsenanteil** und bei dynamischem
    Tarif ein Mittel- oder Schätzwert; ihn als „Preis dieser Stunde" auszugeben
    wäre erfundene Genauigkeit — dieselbe Vokabular-Drift, die schon bei N-173
    gegen dieses Feld entschieden hat. Ohne Sensor bleibt es ``None``, und die
    Kachel fehlt (ADR-002/P4: lieber keine Zahl als eine, die etwas anderes
    behauptet).

    ⚠ **Stundenkonvention:** ``strompreis_cent`` wird je Stunde als Mittel über
    ``[h:00, h+1:00)`` geschrieben (HA-LTS-Hourly bzw. History-Fallback), also
    **forward** — dieselbe Richtung wie der Börsenpreis, der aus dem
    ``start_timestamp`` der Marktdaten kommt. ``stunde`` ist damit direkt die
    laufende Stunde und braucht keinen Versatz. Das ist **nicht** die
    Backward-Konvention der Energiewerte (#144, Slot N = ``[N-1, N)``) — in
    dieser Tabelle stehen beide nebeneinander, jede in ihrer sachlich richtigen
    Richtung.
    """
    res = await db.execute(
        select(TagesEnergieProfil.strompreis_cent).where(
            TagesEnergieProfil.anlage_id == anlage_id,
            TagesEnergieProfil.datum == heute,
            TagesEnergieProfil.stunde == stunde,
            TagesEnergieProfil.strompreis_cent.isnot(None),
        )
    )
    wert = res.scalar_one_or_none()
    return round(wert, 2) if wert is not None else None


async def _monats_durchschnitt_cent(db, anlage_id: int, heute: date) -> Optional[float]:
    """Ø Börsenpreis des laufenden Kalendermonats — aus der eigenen Mitschrift.

    **Zusage an Rainer** (PN 2026-08-20): Der Börsenpreis-Block sagte, wie teuer
    diese Stunde gegen *heute* ist, aber nicht, wie teuer heute gegen den Monat
    ist — und genau das entscheidet, ob sich Warten lohnt.

    Quelle ist ``TagesEnergieProfil.boersenpreis_cent``, dieselbe stündliche
    Mitschrift, aus der auch der Fallback in ``preis_tag.persistierte_preise``
    liest. Damit ist es **kein zweiter Preis-Kanal**: es steht dort, was eedc
    an dieser Anlage tatsächlich gesehen hat.

    ⚠ **Der Monat, soweit er da ist.** Am Zweiten des Monats sind es zwei Tage;
    Stunden ohne Mitschrift fehlen im Nenner wie im Zähler. ``None``, wenn
    nichts vorliegt — dann fehlt die Kachel, statt eine Zahl aus einem halben
    Tag als „Monatsmittel" auszugeben (ADR-002/P4).
    """
    from sqlalchemy import func

    monatsbeginn = heute.replace(day=1)
    res = await db.execute(
        select(func.avg(TagesEnergieProfil.boersenpreis_cent)).where(
            TagesEnergieProfil.anlage_id == anlage_id,
            TagesEnergieProfil.datum >= monatsbeginn,
            TagesEnergieProfil.datum <= heute,
            TagesEnergieProfil.boersenpreis_cent.isnot(None),
        )
    )
    wert = res.scalar()
    return round(float(wert), 2) if wert is not None else None



