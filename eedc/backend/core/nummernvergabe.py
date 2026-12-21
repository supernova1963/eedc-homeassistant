"""Nummernvergabe für Anlagen und Geräte — eine einmal vergebene Nummer kommt nie wieder (N-883).

**Anlass.** Die Tabellen ``anlagen`` und ``investitionen`` tragen kein ``AUTOINCREMENT``; SQLite vergibt deshalb
``max(id) + 1``. Wer das Gerät (oder die Anlage) mit der höchsten Nummer löscht und ein neues anlegt, bekommt die alte
Nummer zurück — und das neue Gerät erbt alles, was unter dieser Nummer liegen geblieben ist (Tageswerte in den
Tages-JSON, PVGIS-Modulwerte, MQTT-Schlüssel, Protokolle, Vermerke in ``settings``). Gemessen an Arbeitskopien
(Messung «Reste nach dem Löschen», 21.12.2026).

**Bauform (Entscheid Master 21.12.2026): der Riegel liegt in der Anwendung, nicht im Schema.** Ein Neubau der Tabellen
mit ``AUTOINCREMENT`` hätte einen größeren Schadensradius; hier ist der schlimmste Fall das heutige Verhalten oder ein
sichtbarer Fehler beim Anlegen. Die Ablage ``settings[NUMMERN_KEY]`` hält je Tabelle die höchste je vergebene Nummer.

- :func:`naechste_nummer` — die nächste Nummer = max(Ablage, höchste Nummer der Tabelle) + 1; schreibt die Ablage in
  **derselben Transaktion** fort (ein UPSERT, der den Schreib-Riegel von SQLite nimmt: zwei gleichzeitige Anleger
  warten aufeinander; trifft dennoch eine Nummer doppelt, schlägt der Primärschlüssel mit einem Fehler an — nie still).
- :func:`mit_nummer` — die Anleger setzen die Nummer ausdrücklich (``crud.py::create_investition``,
  ``anlagen.py::create_anlage``, ``demo_data.py``).
- :func:`stand_merken` — vor dem Löschen: hebt die Ablage auf die höchste Nummer der Tabelle (ohne +1). So kommt auch
  eine Nummer nicht wieder, die ein Weg ohne :func:`naechste_nummer` geschrieben hat (Voll-Rückspiel, Bestand vor N-883).
- :func:`ablage_heben` — Startschritt bei jedem Start (``init_db``), idempotent, ohne DDL: Ablage = max(Ablage, höchste
  Nummer der Tabelle, höchste Nummer in den Rest-Ablagen, Nummern der Protokolleinträge). Er sinkt nie.

**Grenze (benannt):** Reste an einer Nummer, die vor N-883 schon wiederverwendet wurde, sind nicht sicher von den
Werten des heutigen Geräts zu trennen und bleiben stehen (Konzept N-883 §4).
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.settings import Settings  # noqa: F401 — Register-Wächter W-7b: der Schlüssel unten gehört ins Register

logger = logging.getLogger(__name__)

#: ``settings``-Schlüssel der Ablage; Wert ``{"anlagen": n, "investitionen": m}`` (höchste je vergebene Nummer).
NUMMERN_KEY = "nummern_vergeben"

TABELLEN = ("anlagen", "investitionen")

# Der gespeicherte Wert als JSON-Objekt — oder NULL, wenn er kaputt oder kein Objekt ist (dann zählt nur die Tabelle).
_OBJ = (
    "CASE WHEN json_valid(settings.value) AND json_type(settings.value) = 'object' "
    "THEN settings.value END"
)


def _jetzt() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")


def _upsert_sql(tabelle: str, plus: int) -> str:
    """UPSERT der Ablage: max(Ablage, max(id) der Tabelle) + ``plus``. ``tabelle`` stammt nur aus :data:`TABELLEN`."""
    if tabelle not in TABELLEN:
        raise ValueError(f"Nummernvergabe kennt die Tabelle {tabelle!r} nicht")
    hoechste = f"(SELECT COALESCE(MAX(id), 0) FROM {tabelle})"
    return (
        "INSERT INTO settings (key, value, updated_at) "
        f"VALUES (:k, json_object(:t, {hoechste} + {plus}), :jetzt) "
        "ON CONFLICT(key) DO UPDATE SET "
        f"value = json_set(COALESCE({_OBJ}, '{{}}'), '$.' || :t, "
        f"MAX(COALESCE(CAST(json_extract({_OBJ}, '$.' || :t) AS INTEGER), 0), {hoechste}) + {plus}), "
        "updated_at = :jetzt"
    )


async def _lies(db: AsyncSession, tabelle: str) -> int:
    wert = (await db.execute(
        text("SELECT CAST(json_extract(value, '$.' || :t) AS INTEGER) FROM settings WHERE key = :k"),
        {"k": NUMMERN_KEY, "t": tabelle},
    )).scalar_one()
    return int(wert)


async def naechste_nummer(db: AsyncSession, tabelle: str) -> int:
    """Die nächste freie, nie vergebene Nummer für ``tabelle`` — und die Ablage steht in derselben Transaktion darauf."""
    await db.execute(text(_upsert_sql(tabelle, 1)), {"k": NUMMERN_KEY, "t": tabelle, "jetzt": _jetzt()})
    return await _lies(db, tabelle)


async def mit_nummer(db: AsyncSession, obj: Any) -> Any:
    """Gibt ``obj`` (Anlage oder Investition) die nächste Nummer, wenn es keine trägt, und fügt es der Sitzung hinzu."""
    if getattr(obj, "id", None) is None:
        obj.id = await naechste_nummer(db, obj.__tablename__)
    db.add(obj)
    return obj


async def stand_merken(db: AsyncSession) -> None:
    """Vor dem Löschen: die Ablage beider Tabellen auf die höchste heutige Nummer heben (ohne +1; sinkt nie)."""
    for tabelle in TABELLEN:
        await db.execute(text(_upsert_sql(tabelle, 0)), {"k": NUMMERN_KEY, "t": tabelle, "jetzt": _jetzt()})


# ── Startschritt ──────────────────────────────────────────────────────────────────────────────────────────────────

#: Geräte-Nummer in einem Text-Schlüssel: ``inv/<id>/…`` (MQTT-Energie), ``inv:<id>:…`` (Live, Snapshots, Kanal, Wechsel).
_INV_TEXT = re.compile(r"(?:^|[:/])inv[:/](\d+)(?:[:/]|$)")
#: Anlagen-Nummer im settings-Schlüssel ``gehaltene_tage:<id>`` und in ``mqtt_export.zuletzt_publiziert`` (``a<id>``/``i<id>``).
_PRAEFIX_ID = re.compile(r"^gehaltene_tage:(\d+)$")
_AI_ID = re.compile(r"^([ai])(\d+)\b")

#: Text-Spalten mit Geräte-Nummer (Tabelle, Spalte). Nur DISTINCT gelesen.
_TEXT_SPALTEN = (
    ("mqtt_energy_snapshots", "energy_key"),
    ("mqtt_live_snapshots", "component_key"),
    ("sensor_snapshots", "sensor_key"),
    ("kanal", "key"),
    ("zuordnung_wechsel", "sensor_key"),
)
#: JSON-Spalten, deren Schlüssel ``<kat>_<id>`` oder ``<id>`` sind — je Tabelle in EINEM Lauf über den Rohtext gelesen
#: (die Stundentabelle ist die größte; ``json_each`` je Spalte kostete an der Lab-Kopie das Doppelte, Schritt 0 N-883).
_JSON_SPALTEN = {
    "tages_zusammenfassung": ("komponenten_kwh", "komponenten_starts"),
    "tages_energie_profil": ("komponenten", "soc_je_speicher", "betriebsmodus_je_wp"),
    "pvgis_prognosen": ("module_monatswerte",),
}
#: Ein JSON-Schlüssel mit Ziffern-Glied im Rohtext: ``"pv_2":``, ``"3":``, ``"batterie_3_ladung":`` (auch verschachtelt).
_JSON_SCHLUESSEL = re.compile(r'"(?:[^"]*_)?(\d+)(?:_[^"]*)?"\s*:')


def _tabellen(conn) -> set[str]:
    return {r[0] for r in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type = 'table'")}


def _spalten(conn, tabelle: str) -> set[str]:
    return {r[1] for r in conn.exec_driver_sql(f"PRAGMA table_info('{tabelle}')")}


def _zahl(wert: Any) -> Optional[int]:
    try:
        n = int(wert)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _hoechste(werte: Iterable[Optional[int]]) -> int:
    return max((w for w in werte if w is not None), default=0)


def _aus_json_text(conn, tabelle: str, spalten: tuple[str, ...]) -> int:
    """Höchste Nummer in den JSON-Schlüsseln der Spalten (ein Lauf über die Tabelle)."""
    hoechste = 0
    for zeile in conn.exec_driver_sql(f"SELECT {', '.join(spalten)} FROM {tabelle}"):
        for wert in zeile:
            if isinstance(wert, str) and wert:
                for ziffern in _JSON_SCHLUESSEL.findall(wert):
                    n = int(ziffern)
                    if n > hoechste:
                        hoechste = n
    return hoechste


def _aus_text(conn, tabelle: str, spalte: str) -> int:
    rows = conn.exec_driver_sql(f"SELECT DISTINCT {spalte} FROM {tabelle} WHERE {spalte} LIKE '%inv%'")
    hoechste = 0
    for (k,) in rows:
        m = _INV_TEXT.search(str(k or ""))
        if m:
            hoechste = max(hoechste, int(m.group(1)))
    return hoechste


def _aus_json_feldern(conn, tabelle: str, spalte: str) -> tuple[int, int]:
    """(höchste ``anlage_id``, höchste ``investition_id``) in einer JSON-Spalte — ein Lauf über die Tabelle."""
    obj = f"CASE WHEN json_valid({spalte}) THEN {spalte} END"
    anl, inv = conn.exec_driver_sql(
        f"SELECT MAX(CAST(json_extract({obj}, '$.anlage_id') AS INTEGER)), "
        f"MAX(CAST(json_extract({obj}, '$.investition_id') AS INTEGER)) FROM {tabelle}"
    ).one()
    return _zahl(anl) or 0, _zahl(inv) or 0


def _settings_werte(conn) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in conn.exec_driver_sql("SELECT key, value FROM settings"):
        try:
            out[str(key)] = json.loads(value) if isinstance(value, str) else value
        except (TypeError, ValueError):
            out[str(key)] = None
    return out


def _aus_settings(werte: dict[str, Any]) -> tuple[int, int]:
    """(höchste Anlagen-, höchste Geräte-Nummer) aus den Vermerken in ``settings`` (Konzept N-883 §1)."""
    anl: list[Optional[int]] = []
    inv: list[Optional[int]] = []
    for key, wert in werte.items():
        m = _PRAEFIX_ID.match(key)
        if m:
            anl.append(_zahl(m.group(1)))
        if key.startswith("korrektur_lauf:") and isinstance(wert, dict):
            anl.append(_zahl(wert.get("anlage_id")))
            m = _INV_TEXT.search(str(wert.get("sensor_key") or ""))
            if m:
                inv.append(_zahl(m.group(1)))
    nachzug = werte.get("wetter_altbestand_nachzug")
    if isinstance(nachzug, dict):
        anl.extend(_zahl(k) for k in nachzug)
    lauf = werte.get("community_nachsende_lauf")
    if isinstance(lauf, dict) and isinstance(lauf.get("anlagen"), list):
        anl.extend(_zahl(a) for a in lauf["anlagen"])
    reste = werte.get("mqtt_export_reste")
    if isinstance(reste, dict) and isinstance(reste.get("anlagen"), list):
        anl.extend(_zahl(e.get("nummer")) for e in reste["anlagen"] if isinstance(e, dict))
    export = werte.get("mqtt_export")
    publiziert = export.get("zuletzt_publiziert") if isinstance(export, dict) else None
    if isinstance(publiziert, dict):
        for k in publiziert:
            m = _AI_ID.match(str(k))
            if m:
                (anl if m.group(1) == "a" else inv).append(_zahl(m.group(2)))
    return _hoechste(anl), _hoechste(inv)


def _hoechste_reste(conn) -> tuple[int, int]:
    """(höchste Anlagen-, höchste Geräte-Nummer) über alle Rest-Ablagen, die es in dieser Datenbank gibt."""
    da = _tabellen(conn)
    anl: list[int] = []
    inv: list[int] = []
    for tabelle, spalte in _TEXT_SPALTEN:
        if tabelle in da and spalte in _spalten(conn, tabelle):
            inv.append(_aus_text(conn, tabelle, spalte))
    for tabelle, spalten in _JSON_SPALTEN.items():
        vorhanden = tuple(sp for sp in spalten if tabelle in da and sp in _spalten(conn, tabelle))
        if vorhanden:
            inv.append(_aus_json_text(conn, tabelle, vorhanden))
    for tabelle, spalte in (("data_provenance_log", "row_pk_json"), ("activity_log", "details_json")):
        if tabelle in da and spalte in _spalten(conn, tabelle):
            a, i = _aus_json_feldern(conn, tabelle, spalte)
            anl.append(a)
            inv.append(i)
    if "activity_log" in da and "anlage_id" in _spalten(conn, "activity_log"):
        anl.append(_zahl(conn.exec_driver_sql("SELECT MAX(anlage_id) FROM activity_log").scalar()) or 0)
    if "settings" in da:
        s_anl, s_inv = _aus_settings(_settings_werte(conn))
        anl.append(s_anl)
        inv.append(s_inv)
    return max(anl, default=0), max(inv, default=0)


def ablage_heben(conn) -> dict[str, int]:
    """Startschritt (sync, in ``init_db`` über ``run_sync``): Ablage = max(Ablage, max(id), höchste Nummer der Reste).

    Idempotent, ohne DDL; die Ablage sinkt nie. Rückgabe: der neue Stand je Tabelle.
    """
    da = _tabellen(conn)
    if not {"settings", *TABELLEN} <= da:
        return {}
    rest_anl, rest_inv = _hoechste_reste(conn)
    reste = {"anlagen": rest_anl, "investitionen": rest_inv}
    roh = conn.exec_driver_sql("SELECT value FROM settings WHERE key = ?", (NUMMERN_KEY,)).scalar()
    try:
        alt = json.loads(roh) if isinstance(roh, str) else None
    except ValueError:
        alt = None
    alt = alt if isinstance(alt, dict) else {}
    neu: dict[str, int] = {}
    for tabelle in TABELLEN:
        hoechste_id = _zahl(conn.exec_driver_sql(f"SELECT MAX(id) FROM {tabelle}").scalar()) or 0
        neu[tabelle] = max(_zahl(alt.get(tabelle)) or 0, hoechste_id, reste[tabelle])
    if neu != {t: _zahl(alt.get(t)) or 0 for t in TABELLEN}:
        wert = json.dumps({**alt, **neu})
        conn.exec_driver_sql(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (NUMMERN_KEY, wert, _jetzt()),
        )
    return neu
