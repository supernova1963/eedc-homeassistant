"""Eine Quelle für das HA-Statistics-Schema in den `test_ha_lts_*`-Proben.

**Warum es diese Datei gibt.** Die vier Dateien der `ha_lts`-Familie
(`test_ha_lts_hourly_reader.py` · `test_ha_lts_mean_reader.py` ·
`test_ha_lts_minmax_reader.py` · `test_ha_lts_monatswerte_lookup.py`) bauten
sich ihre In-Memory-Datenbank **je selbst**: vier Fassungen desselben
Service-Konstruktors zu 28–33 Zeilen, jede mit einer eigenen handgeschriebenen
`CREATE TABLE`-Folge, dazu vier Varianten von `_seed_sensor`. Rund 120 Zeilen
DDL in vier Kopien.

**Das Schema gehört nicht uns.** Es ist Home Assistants Recorder-Schema
(`statistics_meta` · `statistics` · `statistics_short_term`) — es ändert sich
ohne unser Zutun. Vier Kopien einer fremden Struktur driften nicht *vielleicht*,
sondern sobald HA eine Spalte anfasst; und eine Probe, die gegen ein veraltetes
Schema grün meldet, behauptet mehr als sie weiß. Dieselbe Begründung wie bei
`quellbaum.py` (neun Kopien der Frage „was ist der Produktivbaum", zwei davon
falsch, beide grün) — **eine Definition kann nicht auseinanderlaufen.**

**Warum die Bestandsdateien ihre lokalen Namen behalten.** Jede der vier Dateien
behält `_make_service…` / `_seed_sensor` / ihren Zeilen-Seeder als
**einzeilige Delegation** hierher. Das ist bewusst und folgt dem Hausstil, den
E4 gesetzt hat: **30 Testdateien** tragen heute einen solchen dünnen Alias auf
`factories`. So bleiben alle **55** Aufrufstellen unangetastet — eine
Konsolidierung, die 55 Zeilen umschreibt, kann Fälle verlieren; eine, die nur
die Definition ersetzt, kann es nicht.

⚠ **Kein Export darf mit `test` beginnen.** `python_functions = test*` greift auf
jeden Namen im Modul-Namensraum des **Importeurs** — pytest sammelte am 24.08.
schon einmal eine importierte Quell-Funktion (`quellbaum.testbaum`) als
Testfunktion ein und zählte sie grün.

**Das Schema hier ist die Vereinigung aller vier Fassungen** — beide Tabellen mit
`min`/`max`, dazu `statistics_short_term`. Am Bestand geprüft: keine der vier
Proben behauptet die *Abwesenheit* einer Tabelle oder Spalte, und alle
`INSERT`s nennen ihre Spalten ausdrücklich. Mehr Spalten heißt hier also näher
an der echten HA-Datenbank, nicht lockerer.
"""

from __future__ import annotations

import time as _zeit_modul
from datetime import datetime

from sqlalchemy import create_engine, text

from backend.services.ha_statistics_service import HAStatisticsService

#: Home Assistant führt in ``statistics`` den Zählerstand (``state``) und die laufende Summe (``sum``) getrennt — am Lab-HA
#: unterscheiden sie sich bei 325 von 403 Zählern (Messung Test-Index Stufe 1, 30.11.2026). Die Testwelten schreiben deshalb
#: ``state = sum + STAND_VERSATZ`` statt ``state = sum`` (Test-Index Stufe 2, Teil B, 1.12.2026). Lücken und Rückläufe sind
#: kein Grundzustand, sondern eigene Fälle.
STAND_VERSATZ = 5000.0

#: Die beiden Werte-Tabellen des Recorders — gleiche Struktur, andere Auflösung.
_WERTE_TABELLEN = ("statistics", "statistics_short_term")


def mach_service(*, thread_sicher: bool = False) -> HAStatisticsService:
    """`HAStatisticsService` auf einer frischen In-Memory-SQLite mit HA-Schema.

    Der reguläre Konstruktor setzt alle Felder (u. a. den Metadaten-Cache) und
    macht kein I/O — `_init_engine` wird erst beim ersten Zugriff gerufen und
    hier durch `_initialized` übersprungen. `_initialized = True` ist nötig,
    damit `is_available` liefert, ohne `_init_engine` erneut anzustoßen.
    """
    svc = HAStatisticsService()
    if thread_sicher:
        # Eine In-Memory-DB je Thread wäre für `asyncio.to_thread`-Aufrufer
        # (der LTS-Aggregator liest den Recorder im Thread, Wächter
        # `test_ha_last_und_index`) eine LEERE Datenbank — StaticPool teilt
        # die eine Verbindung.
        from sqlalchemy.pool import StaticPool
        svc._engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False},
        )
    else:
        svc._engine = create_engine("sqlite:///:memory:")
    svc._is_mysql = False
    svc._initialized = True
    with svc._engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE statistics_meta (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                statistic_id TEXT,
                unit_of_measurement TEXT,
                has_sum INTEGER,
                has_mean INTEGER
            )
        """))
        for tabelle in _WERTE_TABELLEN:
            conn.execute(text(f"""
                CREATE TABLE {tabelle} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    metadata_id INTEGER,
                    start_ts REAL,
                    state REAL,
                    sum REAL,
                    mean REAL,
                    min REAL,
                    max REAL
                )
            """))
    return svc


def sensor(
    svc: HAStatisticsService,
    entity_id: str,
    unit: str,
    *,
    has_sum: bool = True,
    has_mean: bool | None = None,
) -> int:
    """Eine Zeile in `statistics_meta`; liefert die `metadata_id`.

    `has_mean` folgt standardmäßig aus `has_sum` — ein Zähler (`has_sum`) trägt
    keinen Mittelwert, ein Messwert umgekehrt. Das deckt alle vier
    Bestandsfassungen deckungsgleich ab: die drei Reader-Proben legten
    ausschließlich das eine oder das andere an, und
    `test_ha_lts_monatswerte_lookup.py` rechnete `has_mean` wörtlich so aus.
    Wer beides oder keines braucht, setzt `has_mean` ausdrücklich.
    """
    if has_mean is None:
        has_mean = not has_sum
    with svc._engine.begin() as conn:
        ergebnis = conn.execute(
            text(
                "INSERT INTO statistics_meta "
                "(statistic_id, unit_of_measurement, has_sum, has_mean) "
                "VALUES (:sid, :unit, :hs, :hm)"
            ),
            {"sid": entity_id, "unit": unit,
             "hs": 1 if has_sum else 0, "hm": 1 if has_mean else 0},
        )
        return ergebnis.lastrowid


def zeile(
    svc: HAStatisticsService,
    metadata_id: int,
    wann: datetime,
    *,
    state: float | None = None,
    sum_wert: float | None = None,
    mean: float | None = None,
    min_wert: float | None = None,
    max_wert: float | None = None,
    tabelle: str = "statistics",
) -> None:
    """Eine Werte-Zeile schreiben.

    `wann` ist `start_ts`. HA-Konvention: der Wert gehört ans **Ende** der
    Periode, ein Stundenwert mit `start_ts = 12:00` beschreibt also 12:00–13:00.
    Die Umrechnung geht bewusst über `time.mktime` und damit über die **lokale**
    Zone — genau so schreibt der Recorder, und genau so lesen die Prüflinge.
    """
    ts = _zeit_modul.mktime(wann.timetuple())
    with svc._engine.begin() as conn:
        conn.execute(
            text(
                f"INSERT INTO {tabelle} "
                "(metadata_id, start_ts, state, sum, mean, min, max) "
                "VALUES (:mid, :ts, :state, :sum, :mean, :min, :max)"
            ),
            {"mid": metadata_id, "ts": ts, "state": state, "sum": sum_wert,
             "mean": mean, "min": min_wert, "max": max_wert},
        )


# ── Zustands-Verlauf (nicht-numerische Sensoren): Betriebsart einer Wärmepumpe ──


class ZustandsVerlauf:
    """Ein erreichbarer ``HAStateService`` mit festem Zustands-Verlauf (zweite Abnahme-Matrix, 05.10.2026).

    **Warum es diese Attrappe gibt.** Ein ``climate``-Zustand hat in Home Assistant **keine**
    Langzeitstatistik (keine ``state_class``); eedc liest das Betriebsart-Etikett einer Wärmepumpe aus
    dem Zustands-Verlauf (``get_zustand_history`` über ``/api/history/period``,
    ``energie_profil/_helpers.py::_get_betriebsmodus_history``). Das Recorder-Schema oben trägt ihn
    nicht — der Verlauf kommt also aus dieser Attrappe, mit der Semantik, die HA liefert: Punkte im
    Zeitraum, davor der letzte Zustand **vor** dem Start als erster Punkt (HAs ``history/period``
    beginnt mit dem Zustand zum Startzeitpunkt).

    Daneben steht sie für „HA ist erreichbar" (``is_available``), was ``_get_strompreis_stunden``
    abfragt, bevor es einen Preissensor aus der Statistik liest. Alle übrigen Abfragen antworten leer
    — das ist „HA kennt den Sensor nicht", nicht erfunden.

    ``zustaende``: ``{entity_id: [(zeitpunkt, roher_zustand), …]}`` nach Zeit sortiert.
    """

    is_available = True

    def __init__(self, zustaende: dict | None = None):
        self.zustaende = dict(zustaende or {})

    async def get_zustand_history(self, entity_ids, start, end=None):
        out = {}
        for eid in entity_ids:
            pts = [(ts, roh, None) for ts, roh in self.zustaende.get(eid, [])]
            davor = [p for p in pts if p[0] < start]
            im = [p for p in pts if start <= p[0] < (end or datetime.max)]
            if davor:
                im = [(start, davor[-1][1], None), *im]
            out[eid] = im
        return out

    async def get_sensor_history(self, entity_ids, start, end=None):
        return {}

    async def get_sensor_units(self, entity_ids):
        return {}

    async def get_sensor_state(self, entity_id):
        return None

    async def get_sensor_state_with_unit(self, entity_id):
        return None

    async def get_sensor_states_batch(self, entity_ids):
        return {}

    async def get_zustand_states_batch(self, entity_ids):
        return {}


# ── Zählerlücken wie HA (Schnitt 4): Slot-Tabelle aus Stunden-Deltas ─────────


def slot_reihen_aus_deltas(deltas_je_sensor: dict) -> dict:
    """``{eid: {h: kwh|None}}`` → ``{eid: SensorSlotReihe}`` mit ``n = 1`` je Slot.

    **Warum es diese Brücke gibt.** Seit „Zählerlücken wie HA" liest der
    LTS-Aggregator die Slot-Tabelle (`get_hourly_slots_for_day`) statt der
    Stunden-Deltas. Die Proben, die den Transport mit einem `MagicMock`
    ersetzen, lieferten ihre Stundenwerte als Delta-Dict; diese Funktion
    übersetzt es 1:1 in die Slot-Form (jeder Wert eine reale Stunde, ``None``
    = leerer Slot) — **ohne** Bündel, damit die Probe genau das prüft, was sie
    vorher geprüft hat. Bündel prüfen die `test_zaehlerluecken_*`-Proben.
    """
    from backend.services.ha_statistics_service import SensorSlotReihe, StundenSlot

    return {
        eid: SensorSlotReihe(
            slots={h: StundenSlot(round(v, 3), 1) for h, v in (slots or {}).items() if v is not None},
            anker_start_ts=0.0,
        )
        for eid, slots in deltas_je_sensor.items()
    }


def slots_side_effect(deltas_fn):
    """`side_effect` für `svc.get_hourly_slots_for_day` aus einer Delta-Funktion
    ``(sensor_ids, datum) -> {eid: {h: kwh}}`` — dieselbe Funktion, die die
    Probe für `get_hourly_kwh_deltas_for_day` schon hat."""
    return lambda sensor_ids, datum: slot_reihen_aus_deltas(deltas_fn(sensor_ids, datum))


def lts_tabelle(stunden: dict, komponenten: dict | None = None,
                marken: dict | None = None, verworfen: dict | None = None):
    """Eine `LtsTagesTabelle` für Proben, die `aggregate_day` mit festen
    Stunden- und Tageswerten füttern — oder ``None`` für „HA liefert nichts".

    **Warum es diese Brücke gibt.** Bis „Zählerlücken wie HA" las
    `aggregate_day` den HA-Pfad über zwei Funktionen
    (`get_hourly_kwh_by_category_lts` für die Stunden,
    `get_komponenten_tageskwh_lts` für den Tag), und die Proben ersetzten beide
    getrennt. Seit R5 kommt beides aus EINEM Lesezugriff
    (`lts_aggregator.lts_tagestabelle`); die Proben ersetzen jetzt diese eine
    Funktion mit denselben Werten wie vorher. Leere Stunden hießen vorher
    „LTS-Pfad liefert nichts ⇒ Snapshot-Fallback" — das ist hier ``None``.
    """
    from backend.services.snapshot.lts_aggregator import LtsTagesTabelle

    if not stunden:
        return None
    return LtsTagesTabelle(
        stunden=stunden,
        komponenten_kwh=dict(komponenten or {}),
        pv_marken=dict(marken or {}),
        verworfen=dict(verworfen or {}),
    )


def tages_tabelle(stunden: dict | None = None, komponenten: dict | None = None,
                  marken: dict | None = None, verworfen: dict | None = None):
    """Eine `TagesTabelle` **immer** (auch ohne Stunden) — für Proben, die dem
    Snapshot-Pfad einen Tageswert vorgeben (`snapshot_tagestabelle`).

    Bis „Zählerlücken wie HA" kam der Snapshot-Tageswert aus einer eigenen
    Funktion (`get_komponenten_tageskwh`, Kalendertag); seit E5 kommt er aus
    derselben Tagestabelle wie die Stunden. Proben, die ihn vorgaben, geben
    jetzt diese Tabelle vor — mit denselben Werten.
    """
    from backend.services.snapshot.tages_tabelle import TagesTabelle

    return TagesTabelle(
        stunden=dict(stunden or {}),
        komponenten_kwh=dict(komponenten or {}),
        pv_marken=dict(marken or {}),
        verworfen=dict(verworfen or {}),
    )
