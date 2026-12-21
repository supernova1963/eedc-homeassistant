"""
MQTT Energy History Service.

Periodische Snapshots der MQTT Energy-Cache-Werte in SQLite,
um Tagesberechnungen (heute/gestern kWh) im Standalone-MQTT-Modus
zu ermöglichen.

Snapshots: alle 5 Minuten via Scheduler.
Retention: 31 Tage.
"""

import logging
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen import PV_KOMPONENTEN_PREFIXE, kuerze_bkw_in_werte_map, summe_pv_bkw_kwh
from backend.core.database import get_session
from backend.models.anlage import Anlage
from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot
from backend.services.mqtt_inbound_service import get_mqtt_inbound_service

if TYPE_CHECKING:  # pragma: no cover — nur für die Signatur, kein Laufzeit-Import
    from backend.services.snapshot.reader import MengeSeit

logger = logging.getLogger(__name__)

# Mapping MQTT Energy Keys → Tages-Kategorien (wie HA-Pfad)
_KEY_TO_CATEGORY = {
    "pv_gesamt_kwh": "pv",
    "einspeisung_kwh": "einspeisung",
    "netzbezug_kwh": "netzbezug",
}

# Mapping MQTT Energy inv-field → Live-Key-Format (wie HA-Pfad in _get_tages_kwh)
# HA-Pfad liefert z.B. "pv_14", "batterie_15_ladung", "wallbox_12"
# MQTT-Pfad liefert "inv/14/pv_erzeugung_kwh", "inv/15/ladung_kwh", "inv/12/ladung_kwh"
# Diese Tabelle übersetzt MQTT → HA-Format, damit das Frontend identische Keys bekommt.
#
# `eigenverbrauch_kwh` stand hier bis 2026-07-31 mit dem Ziel `pv` — also auf
# DEMSELBEN Key wie die BKW-Erzeugung. Ein Balkonkraftwerk, das beide Topics
# publiziert, überschrieb damit seine eigene Erzeugung: gemessen wurden aus
# 10 kWh PV-Zuwachs und 4 kWh Eigenverbrauch die Werte `pv_7 = 4.0` und
# `pv = 4.0` — die „Heute"-Kachel zeigte den Eigenverbrauch statt der Erzeugung.
# Der Eintrag ist ersatzlos entfallen: Eigenverbrauch ist keine Erzeugung, und
# das Feld ist beim BKW ohnehin die manuell/per Import gepflegte Verfeinerung
# (SoT-Begründung im Modul-Docstring von `core/berechnungen/bkw_finanz.py`).
# Ohne Eintrag läuft der Key unverändert durch und wird von keinem Konsumenten
# aufgesammelt — still, aber nicht mehr schädlich.
#
# Die BKW-eigenen `speicher_ladung_kwh`/`speicher_entladung_kwh` stehen hier
# bewusst NICHT: der Kanon für einen BKW-Akku ist die eigene Speicher-Investition
# mit Parent Balkonkraftwerk, die über `ladung_kwh`/`entladung_kwh` (Typ
# `speicher`) läuft. Sie standen kurzzeitig hier (Paket D) und sind mit dem
# Kanon-Entscheid am selben Tag zurückgenommen worden.
_MQTT_FIELD_TO_LIVE_KEY: dict[str, dict[str, str]] = {
    # field → {typ → key_pattern}  (Pattern: {prefix}_{inv_id} wird im Code gebaut)
    "pv_erzeugung_kwh": {"pv-module": "pv", "balkonkraftwerk": "pv", "wechselrichter": "pv"},
    "ladung_kwh": {"speicher": "batterie:ladung", "wallbox": "wallbox", "e-auto": "eauto"},
    "entladung_kwh": {"speicher": "batterie:entladung"},
    "stromverbrauch_kwh": {"waermepumpe": "waermepumpe"},
    "erzeugung_kwh": {"sonstiges": "sonstige"},
    "verbrauch_sonstig_kwh": {"sonstiges": "sonstige"},
}


async def snapshot_energy_cache() -> int:
    """
    Snapshots die gültigen MQTT-Zählerstände in die DB (alle 5 Minuten).

    Harte Regel «Zähler und HA-Parität» Nr. 1–3 (Etappe 1 Lauf 4) — dieselbe Logik wie die Statistik von Home
    Assistant: ohne gültigen Stand keine Zeile.

    * Ist der Broker getrennt (``cache.verbunden`` falsch), schreibt der Snapshot nichts — wie eine Stunde ohne Zustand.
    * Ein Eintrag, dessen letzte Nachricht keine Zahl war, bekommt keinen Stand (``energie_staende_fuer_snapshot``);
      ein gültiger Stand, der seit dem letzten Schreiben einging, wird einmal zum Zeitpunkt seines Eingangs geschrieben.
    * Ein stummer Sender bleibt gültig: sein letzter Stand wird weiter geschrieben (keine Altersgrenze).
    * Rückkehr: der nächste gültige Stand trägt die ganze Menge seit dem letzten — sie steht in der ersten Stunde mit
      Stand (``ha_summe_der_periode``), der Monat bleibt unverändert.

    Returns:
        Anzahl geschriebener Snapshot-Einträge.
    """
    mqtt_svc = get_mqtt_inbound_service()
    if not mqtt_svc or not mqtt_svc.cache.verbunden:
        return 0

    all_energy = mqtt_svc.cache.energie_staende_fuer_snapshot()
    if not all_energy:
        return 0

    # Gültige Anlage-IDs aus DB holen (verhindert FK-Fehler bei gelöschten/fremden Anlagen)
    async with get_session() as session:
        result = await session.execute(select(Anlage.id))
        valid_ids = {row[0] for row in result.all()}

    now = datetime.now()
    count = 0

    geschrieben: dict[int, list] = {}
    async with get_session() as session:
        for anlage_id, staende in all_energy.items():
            if anlage_id not in valid_ids:
                logger.debug("MQTT Energy Snapshot: anlage_id=%d unbekannt, übersprungen", anlage_id)
                continue
            for key, value, eingang, nachgeholt in staende:
                session.add(MqttEnergySnapshot(
                    anlage_id=anlage_id,
                    timestamp=eingang if nachgeholt else now,
                    energy_key=key,
                    value_kwh=value,
                ))
                count += 1
            geschrieben[anlage_id] = staende
        await session.commit()
    for anlage_id, staende in geschrieben.items():
        mqtt_svc.cache.energie_staende_geschrieben(anlage_id, staende)

    if count > 0:
        logger.debug("MQTT Energy Snapshot: %d Einträge geschrieben", count)
    return count


async def cleanup_old_snapshots(retention_days: int = 31) -> int:
    """
    Löscht Snapshots älter als retention_days.

    Returns:
        Anzahl gelöschter Einträge.
    """
    cutoff = datetime.now() - timedelta(days=retention_days)

    async with get_session() as session:
        result = await session.execute(
            delete(MqttEnergySnapshot).where(
                MqttEnergySnapshot.timestamp < cutoff
            )
        )
        await session.commit()
        deleted = result.rowcount
        if deleted > 0:
            logger.info("MQTT Energy Cleanup: %d alte Snapshots gelöscht", deleted)
        return deleted


async def get_tages_kwh(
    anlage_id: int, db: AsyncSession, tage_zurueck: int = 0,
    inv_types: dict[str, str] | None = None,
    erzeuger: list | None = None,
) -> dict[str, Optional[float]]:
    """
    Berechnet Tages-kWh aus MQTT Energy Snapshots.

    Logik:
      heute (0):   current_cache_value - snapshot_midnight_today
      gestern (1): snapshot_midnight_today - snapshot_midnight_yesterday

    ⛔ **`db` ist Pflicht — dieser Weg liegt auf dem Anfragepfad** (N-400, 13.09.2026).
    Bis dahin öffneten diese Funktion und ihre zwei Snapshot-Helfer je eine eigene
    Sitzung über ``get_session()``, obwohl der einzige Aufrufer
    (``live_history_service.safe_get_tages_kwh``) seine Sitzung von ``Depends(get_db)``
    bis hierher durchreicht — Cockpit → Live, zweimal je Abruf (heute + gestern).
    Das ist Wort für Wort die Lage, die nach v4.0.40 den Tests-Workflow rot gemacht
    hat (**N-399**, ``cb216e8a``): eine zweite Verbindung auf die *App*-Datenbank,
    lokal grün, weil ``data/eedc.db`` die Tabelle hat, und auf dem CI-Runner
    ``no such table: mqtt_energy_snapshots``.

    ⚠ **Kein optionales ``db=None`` mit stillem Rückfall auf ``get_session()``** —
    genau dieser Rückfall wäre die Drift-Quelle, die N-399 benennt: er sieht an jeder
    Aufrufstelle richtig aus und öffnet doch wieder die zweite Verbindung, sobald
    jemand das Argument vergisst. Wer keine Sitzung hat, hat hier nichts zu suchen.

    ⚠ ``snapshot_energy_cache`` und ``cleanup_old_snapshots`` in derselben Datei
    öffnen weiterhin ihre eigene Sitzung — **richtig so**: sie laufen als
    Scheduler-Jobs ohne Sitzung von außen (die 26 von 29 Stellen aus der
    N-399-Erhebung).

    Args:
        db: Async-Session (der Aufrufer hält sie bereits).
        inv_types: {inv_id: typ} für Key-Translation (inv/14/... → pv_14 etc.)

    Returns:
        {"pv": X, "einspeisung": Y, "netzbezug": Z, "pv_14": ..., "batterie_15_ladung": ...}
        — gleiche Keys wie HA-Pfad.
    """
    now = datetime.now()
    today_midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)

    if tage_zurueck == 0:
        # Heute: current - midnight_today (oder frühester Snapshot des Tages)
        mqtt_svc = get_mqtt_inbound_service()
        if not mqtt_svc:
            return {}
        current = mqtt_svc.cache.get_energy_data(anlage_id)
        if not current:
            return {}
        midnight_snap = await _get_closest_snapshot(anlage_id, db, today_midnight)
        if not midnight_snap:
            # Fallback: frühester Snapshot von heute (erster Tag nach Einrichtung)
            midnight_snap = await _get_earliest_snapshot_after(anlage_id, db, today_midnight)
        if not midnight_snap:
            return {}
        return _compute_deltas(current, midnight_snap, inv_types, erzeuger)

    else:
        # Gestern (oder weiter zurück)
        target_midnight = today_midnight - timedelta(days=tage_zurueck - 1)
        prev_midnight = target_midnight - timedelta(days=1)
        end_snap = await _get_closest_snapshot(anlage_id, db, target_midnight)
        start_snap = await _get_closest_snapshot(anlage_id, db, prev_midnight)
        if not end_snap or not start_snap:
            return {}
        return _compute_deltas(end_snap, start_snap, inv_types, erzeuger)


async def _get_closest_snapshot(
    anlage_id: int, db: AsyncSession, target: datetime, window_minutes: int = 10
) -> Optional[dict[str, float]]:
    """
    Findet den Snapshot am nächsten zum Zielzeitpunkt.

    Sucht in einem ±window_minutes Fenster um target.
    Liest über die **übergebene** Sitzung — Begründung im Docstring von
    ``get_tages_kwh`` (N-400).
    Returns: {energy_key: value_kwh} oder None.
    """
    window_start = target - timedelta(minutes=window_minutes)
    window_end = target + timedelta(minutes=window_minutes)

    # Finde den Timestamp am nächsten zum Ziel
    ts_result = await db.execute(
        select(MqttEnergySnapshot.timestamp)
        .where(
            MqttEnergySnapshot.anlage_id == anlage_id,
            MqttEnergySnapshot.timestamp >= window_start,
            MqttEnergySnapshot.timestamp <= window_end,
        )
        .order_by(
            func.abs(
                func.julianday(MqttEnergySnapshot.timestamp)
                - func.julianday(target)
            )
        )
        .limit(1)
    )
    closest_ts = ts_result.scalar_one_or_none()
    if closest_ts is None:
        return None

    # Alle Keys für diesen Timestamp holen
    rows = await db.execute(
        select(
            MqttEnergySnapshot.energy_key,
            MqttEnergySnapshot.value_kwh,
        ).where(
            MqttEnergySnapshot.anlage_id == anlage_id,
            MqttEnergySnapshot.timestamp == closest_ts,
        )
    )
    return {row[0]: row[1] for row in rows.all()}


async def _get_earliest_snapshot_after(
    anlage_id: int, db: AsyncSession, after: datetime
) -> Optional[dict[str, float]]:
    """
    Findet den frühesten Snapshot nach einem Zeitpunkt.

    Fallback für den ersten Tag nach Einrichtung, wenn kein
    Mitternacht-Snapshot existiert. Liest über die **übergebene** Sitzung —
    Begründung im Docstring von ``get_tages_kwh`` (N-400).
    """
    ts_result = await db.execute(
        select(MqttEnergySnapshot.timestamp)
        .where(
            MqttEnergySnapshot.anlage_id == anlage_id,
            MqttEnergySnapshot.timestamp >= after,
        )
        .order_by(MqttEnergySnapshot.timestamp.asc())
        .limit(1)
    )
    earliest_ts = ts_result.scalar_one_or_none()
    if earliest_ts is None:
        return None

    rows = await db.execute(
        select(
            MqttEnergySnapshot.energy_key,
            MqttEnergySnapshot.value_kwh,
        ).where(
            MqttEnergySnapshot.anlage_id == anlage_id,
            MqttEnergySnapshot.timestamp == earliest_ts,
        )
    )
    return {row[0]: row[1] for row in rows.all()}


def _compute_deltas(
    end: dict[str, float], start: dict[str, float],
    inv_types: dict[str, str] | None = None,
    erzeuger: list | None = None,
) -> dict[str, Optional[float]]:
    """
    Berechnet Deltas zwischen zwei Snapshot-Zuständen.

    Mapped MQTT Energy Keys auf die Kategorien die live_power_service erwartet.
    Behandelt Monatswechsel (negative Deltas → Counter-Reset).
    Investitions-Keys (inv/...) werden in das HA-kompatible Format übersetzt
    (z.B. inv/14/pv_erzeugung_kwh → pv_14).
    """
    result: dict[str, Optional[float]] = {}

    # Basis-Keys (pv_gesamt_kwh → pv, etc.)
    for key, category in _KEY_TO_CATEGORY.items():
        end_val = end.get(key)
        start_val = start.get(key)
        if end_val is None or start_val is None:
            continue

        delta = end_val - start_val
        # Monatswechsel: Counter wurde zurückgesetzt → end_val ist schon der Tageswert
        if delta < 0:
            delta = end_val

        result[category] = round(delta, 1)

    # Investitions-Keys (inv/{id}/{field}) → HA-kompatible Keys
    for key in end:
        if not key.startswith("inv/"):
            continue
        end_val = end.get(key)
        start_val = start.get(key)
        if end_val is None or start_val is None:
            continue

        delta = end_val - start_val
        if delta < 0:
            delta = end_val

        # Key-Translation: inv/{inv_id}/{field} → {typ_prefix}_{inv_id}
        parts = key.split("/", 2)  # ["inv", "14", "pv_erzeugung_kwh"]
        # N-883: ein Schlüssel eines Geräts, das die Anlage heute nicht aktiv führt (gelöscht — Altbestand vor dem Räumen
        # beim Löschen — oder stillgelegt), geht nicht unübersetzt weiter — weder in die Liste je Komponente noch in eine Summe.
        if inv_types is not None and len(parts) == 3 and parts[1] not in inv_types:
            continue
        if len(parts) == 3 and inv_types:
            inv_id, field = parts[1], parts[2]
            typ = inv_types.get(inv_id)
            field_map = _MQTT_FIELD_TO_LIVE_KEY.get(field)
            if field_map and typ and typ in field_map:
                pattern = field_map[typ]
                if ":" in pattern:
                    # "batterie:ladung" → "batterie_{inv_id}_ladung"
                    prefix, suffix = pattern.split(":", 1)
                    target_key = f"{prefix}_{inv_id}_{suffix}"
                else:
                    target_key = f"{pattern}_{inv_id}"
            else:
                target_key = key  # Unbekanntes Feld: unverändert durchreichen
        else:
            target_key = key

        result[target_key] = round(delta, 2)

    # Pro-Wechselrichter-PV (pv_<id>/bkw_<id>) auf die Kategorie `pv` aggregieren.
    # Im MQTT-Modus liefert mancher Nutzer PV nur pro Wechselrichter
    # (inv/<id>/pv_erzeugung_kwh); ohne diese Summierung blieb die „Heute"-PV-
    # Kachel 0,0 kWh und der daraus abgeleitete Eigen-/Hausverbrauch leer
    # (Dirk-PN 2026-05-31). Whitelist via core/berechnungen statt Inline-Summe
    # (ADR-001).
    #
    # ⛔ **Die Reihenfolge** (N-172, 01.09.2026; seit N-752 präzisiert): Einzelwerte vor dem Anlagen-Topic, nie beides
    # addiert — bis N-172 gewann das Anlagen-Topic und die gemessenen Einzelwerte zählten nur, wenn es fehlte. Der
    # Handbuchsatz, den diese Stelle bis N-752 zitierte („Sobald EIN Erzeuger einen eigenen kWh-Zähler bekommt, zählt
    # für Tag und Stunde nur noch, was je Erzeuger gemessen ist"), steht seit #406 nirgends mehr; der Tag verteilt seither
    # den Rest des Anlagenzählers auf die Erzeuger ohne Zähler. ⭐ N-752 (16.10.2026): dasselbe hier — der Block oben
    # (`_pv_verteilung_mqtt`) ruft die Layer-Verteilung des Tages, sobald Anlagen-Topic UND Einzelwerte da sind; die
    # Kaskade hier unten bleibt für die Fälle ohne Anlagen-Topic oder ohne Einzelwert. Der HA-Zwilling
    # (`live_history_service`) baut genau dasselbe. Doppelzählung bleibt ausgeschlossen.
    # N-536: Ein Balkonkraftwerk mit `pv-module`-Kindern trägt nur noch, was
    # seine Kinder nicht messen — sonst stünde sein Gesamtzähler neben ihren in
    # derselben Whitelist-Summe. Die Kürzung läuft VOR `summe_pv_bkw_kwh`,
    # damit Komponenten-Werte und Kategorie-Summe dieselbe Aussage tragen.
    # ⭐ N-752 (16.10.2026): mit Anlagenzähler-Topic die Layer-Verteilung des Tages — dieselbe Funktion wie der HA-Pfad
    # (`live_history_service.live_pv_verteilung`, W2): Einzelwerte bleiben, der Rest des Anlagen-Topics geht kWp-gewichtet
    # auf die Erzeuger ohne eigenes Topic. Die Kaskade unten (Einzelwerte, sonst Anlagen-Topic) gilt weiter, wenn es
    # keinen Anlagenzähler, keinen Einzelwert oder keinen Erzeuger ohne eigenes Topic gibt (dann rechnet W2 dasselbe).
    z = _pv_verteilung_mqtt(result, erzeuger)
    if z is not None and z.bilanz_kwh is not None:
        for inv_id, kwh in z.werte.items():
            result[f"pv_{inv_id}"] = round(kwh, 2)
        result["pv"] = round(z.bilanz_kwh, 1)
        return result

    result = kuerze_bkw_in_werte_map(result, erzeuger)

    # Harte Regel «Zähler und HA-Parität» Nr. 2 c (Etappe 1 Lauf 4): trägt die Karte einen PV- oder BKW-Einzelwert,
    # steht `pv` auch mit Summe 0 — wie der HA-Zwilling (`live_history_service._pv_zaehler_kwh`: mit Einzelzähler die
    # Summe, auch 0); ohne Einzelwert bleibt es beim Anlagen-Topic bzw. bei keinem Wert.
    pv_summe = summe_pv_bkw_kwh(result)
    if pv_summe > 0 or any(str(k).startswith(PV_KOMPONENTEN_PREFIXE) and v is not None for k, v in result.items()):
        result["pv"] = round(pv_summe, 1)

    return result


def _pv_verteilung_mqtt(result: dict, erzeuger: list | None):
    """N-752: das Anlagen-Topic (``result["pv"]`` aus ``pv_gesamt_kwh``) und die Einzelwerte ``pv_<id>`` → die
    gemeinsame Live-Verteilung. Zu diesem Zeitpunkt trägt ``result["pv"]`` nur das Anlagen-Topic (die Summe der
    Einzelwerte wird erst danach eingesetzt)."""
    from backend.services.live_history_service import live_pv_verteilung

    eigen = {int(k[3:]): v for k, v in result.items()
             if k.startswith("pv_") and k[3:].isdigit() and v is not None}
    return live_pv_verteilung(erzeuger or [], eigen, result.get("pv"))


# ─── Monatswerte aus den mitgeschriebenen Ständen (F-66) ────────────────────
#
# ⛔ **Ein MQTT-Energy-Topic trägt einen ZÄHLERSTAND, keine Monatsmenge.** Das
# steht so in der Topic-Registry (`mqtt_topic_registry.BASIS_ENERGY_TOPICS`:
# „Zählerstand der ins Netz eingespeisten Energie", „Kumulierter kWh-Zähler-
# stand") und war schon einmal Gegenstand einer Korrektur: das Label hieß bis
# zur Dirk-PN vom 2026-06-01 „… Monat (kWh)" und wurde als irreführend
# berichtigt. **Berichtigt wurde damals der Wortlaut, nicht die Leser.**
#
# Die Folge, gemeldet von **gruaGit** (Discussion #396, 27.08.): Der Monats-
# abschluss stellte den Lebenszählerstand neben den Monatswert und meldete elf
# Felder als „weicht ab" — 6675,3 gegen 552,75 kWh —, und daneben stand
# „Sensorwert übernehmen". Ein Klick hätte den Lebensstand als Monatsmenge
# gespeichert. In `aktueller_monat.py` war es kein Vorschlag, sondern ein
# `update`: im laufenden Monat gewann der Stand gegen den gespeicherten Wert.
#
# ⭐ **Der Stand wird deshalb hier zur Menge gemacht — an EINER Stelle, für
# beide Leser.** Die Reihe dafür gibt es längst: `snapshot/writer.py` schreibt
# die MQTT-Werte stündlich in `sensor_snapshots`, und deren Aufräumjob löscht
# nur Sub-Stunden-Slots — die vollen Stunden bleiben dauerhaft. `reader.delta`
# beantwortet damit „wie viel lief zwischen zwei Zeitpunkten", inklusive der
# beiden Fälle, in denen es keine Antwort gibt (fehlender Stand, Zählerreset).
#
# ⚠ **Was hier bewusst NICHT herauskommt:** Keys ohne kumulative Zählerreihe —
# Preisfelder, Temperaturen, SoC. `_mqtt_key_to_sensor_key` gibt für sie `None`,
# es existiert kein Snapshot und damit keine Differenz. Sie fallen heraus statt
# roh durchgereicht zu werden: Genau ein solcher Rohwert war gruaGits Tachostand
# (13272 km gegen 1001 km im Monat). **Ein Feld ohne Vorschlag ist ehrlich; ein
# Feld mit einem Stand darin ist ein Datenverlust, der wie eine Messung
# aussieht.**
#
# ⭐ **`km_gefahren` und `ladevorgaenge` standen bis zum 28.08.2026 in dieser
# Aufzählung — sie sind seither KEINE Ausnahme mehr, sondern haben ihre Reihe**
# (`MQTT_STAND_ZAEHLER_FELDER` in `snapshot/keys.py`). Der Satz darüber bleibt
# richtig und war nie das Argument gegen sie: Verboten ist das **rohe
# Durchreichen** eines Standes, nicht die Reihe. Derselbe Melder hat in #396
# nachgefragt, warum eedc den km-Zähler nicht mitschreibt, obwohl der
# Feld-Hinweis ihn als Quelle anbietet — und er hatte recht. Seither ist der
# Vorschlag die **Differenz** (1001 km), nie der Stand (13272 km).


async def mqtt_monats_deltas(
    db,
    anlage_id: int,
    jahr: int,
    monat: int,
    energy_keys: list[str],
    quellen_energy: Optional[dict] = None,
    bis: Optional[datetime] = None,
) -> dict[str, float]:
    """Monatsmengen je MQTT-Energy-Key aus den mitgeschriebenen Ständen.

    **Nur die Menge, ohne Rückfall** — die schmale Tür für jeden Leser, der
    einen echten *Monatswert* braucht (Monatsabschluss-Vorschlag). Wer den
    gemessenen Zeitraum mitbekommen und einen Teilmonat zeigen will, ruft
    {@link mqtt_monats_mengen}.

    Args:
        db: Async-Session (der Aufrufer hält sie bereits).
        anlage_id: Anlage.
        jahr, monat: der Monat, dessen Menge gefragt ist.
        energy_keys: Roh-Keys des Caches (``einspeisung_kwh``,
            ``inv/7/ladung_kwh`` …).
        quellen_energy: C2b-Read-Through (`extract_quellen_energy(anlage)`) —
            durchgereicht, damit ein auf „HA" oder „keine" gestelltes Feld
            nicht doch aus dem MQTT-Backup beantwortet wird (§2d).
        bis: Endzeitpunkt; Standard ist der Monatsanfang des Folgemonats. Der
            laufende Monat reicht ``datetime.now()`` durch — sonst stünde die
            Frage nach einem Stand in der Zukunft.

    Returns:
        ``{energy_key: menge_kwh}`` — **nur** für Keys mit Zählerreihe UND
        beidseitig vorhandenem Stand. Alles andere fehlt im Ergebnis; ein
        fehlender Eintrag heißt „keine Aussage", nicht „null".

        ⛔ **Ein im Monat zurückgesetzter Zähler fällt seit N-341 heraus, statt
        eine falsche Zahl zu liefern.** Vorher kam bei einem „…heute"-Zähler
        die Differenz zweier unzusammenhängender Zählerläufe heraus — positiv,
        plausibel und still falsch (gemessen: 5,6 statt 140 kWh). Dass er auch
        keine *hochgerechnete* Menge bekommt, ist ein eigener Entscheid über
        Datenqualität; er steht bei `reader.delta`.
    """
    mengen = await mqtt_monats_mengen(
        db, anlage_id, jahr, monat, energy_keys,
        quellen_energy=quellen_energy, bis=bis,
    )
    return {k: v.menge_kwh for k, v in mengen.items()}


async def mqtt_monats_mengen(
    db,
    anlage_id: int,
    jahr: int,
    monat: int,
    energy_keys: list[str],
    quellen_energy: Optional[dict] = None,
    bis: Optional[datetime] = None,
    rueckfall_erster_stand: bool = False,
) -> dict[str, "MengeSeit"]:
    """Dieselben Monatsmengen — **mit** dem Zeitraum, den sie wirklich messen.

    ⭐ **Der Rückfall (N-472).** Mit ``rueckfall_erster_stand=True`` gilt: fehlt
    der Stand am Monatsersten, ist der linke Rand der **erste Stand des
    Monats**. Die Menge ist dann die seit *diesem* Zeitpunkt, und
    ``MengeSeit.ab_fenster_beginn`` ist ``False`` — der Aufrufer **muss** das
    ausweisen, sonst steht eine Teilmonatsmenge unbeschriftet da (P4).

    Gemessener Anlass: Wer eedc am 14. einrichtet, hat am Monatsersten keinen
    Stand. Bis dahin lieferte diese Tür für **jeden** seiner Zähler nichts, und
    *Cockpit → Monat* blieb bis zum 1. des Folgemonats leer — ohne einen Grund
    daneben (F-4 aus WK-15, Befund 1).

    ⛔ **Ohne den Schalter ändert sich nichts.** Der Default ist ``False``, und
    ``mqtt_monats_deltas`` ruft ohne ihn — der Monatsabschluss-Vorschlag darf
    keinen Teilmonat als Monatsmenge anbieten (F-66).

    Returns:
        ``{energy_key: MengeSeit}``. Keys ohne Zählerreihe, ohne beidseitigen
        Rand (auch nach dem Rückfall) oder mit Zählerrücksprung fehlen — wie
        oben heißt Abwesenheit „keine Aussage", nicht „null".
    """
    from backend.services.snapshot.keys import _mqtt_key_to_sensor_key
    from backend.services.snapshot.reader import delta_mit_rand

    von = datetime(jahr, monat, 1)
    if bis is None:
        bis = datetime(jahr + 1, 1, 1) if monat == 12 else datetime(jahr, monat + 1, 1)
    # ⛔ Auf die volle Stunde abrunden — **die Reihe liegt auf Stundengrenzen**
    # (`snapshot/writer.py` schreibt stündlich; der Aufräumjob behält genau die
    # Slots mit `%M == "00"`). `get_snapshot` sucht in einem ±5-Minuten-Fenster.
    # Ein Aufrufer, der `datetime.now()` durchreicht, träfe damit nur in fünf von
    # sechzig Minuten einen Stand — der Vorschlag wäre zeitabhängig da oder weg.
    # ⭐ Beim Bau selbst hineingelaufen und von der Probe gefangen (27.08.): der
    # laufende Monat lieferte gar nichts, weil 09:26 keinen 09:00-Slot sieht.
    bis = bis.replace(minute=0, second=0, microsecond=0)
    if bis <= von:
        # Monatsanfang, noch keine volle Stunde vergangen — es gibt nichts zu
        # messen, und eine Null wäre eine Aussage.
        return {}

    ergebnis: dict[str, "MengeSeit"] = {}
    for mqtt_key in energy_keys:
        sensor_key = _mqtt_key_to_sensor_key(mqtt_key)
        if not sensor_key:
            # Kein kumulativer Zähler (Preise, Temperaturen, SoC) — hier gibt
            # es nichts zu differenzieren und deshalb auch nichts zu behaupten.
            continue
        try:
            menge = await delta_mit_rand(
                db, anlage_id, sensor_key,
                # MQTT-only: es gibt keine HA-Entity, und `get_snapshot`
                # verlangt das ausdrücklich nicht („None bei MQTT-only").
                None, von, bis,
                quellen_energy=quellen_energy,
                rueckfall_erster_stand=rueckfall_erster_stand,
            )
        except Exception:  # pragma: no cover — ein Vorschlag kippt nie die Seite
            logger.exception(
                "MQTT-Monatsdelta nicht berechenbar (anlage=%s key=%s)",
                anlage_id, mqtt_key,
            )
            continue
        # N-721: eine 0 mit beiden Rändern ist gemessen („Daten da, kein Zuwachs") und kommt an — bis 12.10.2026
        # stand hier `> 0`, und die N-555-Ausnahme „Heimlade-0 wird vorgeschlagen" war auf dem MQTT-Weg toter Code.
        # Seit N-881 (17.12.2026, Grundregel Quellentreue) ist sie an jedem Zählerfeld ein Wert: Vorschlag im
        # Monatsabschluss (`views.lade_mqtt_monatsmengen`), Wert in Cockpit → Monat (`aktueller_monat._mqtt_menge_zaehlt`).
        if menge is not None:
            ergebnis[mqtt_key] = replace(menge, menge_kwh=round(menge.menge_kwh, 1))
    return ergebnis
