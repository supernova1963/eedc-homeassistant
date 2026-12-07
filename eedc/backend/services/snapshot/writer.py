"""
Snapshot-Schreiber.

Atomare Single-Snapshot-Operationen (`_upsert_snapshot`, `_delete_snapshot_if_exists`)
und die Job-Schicht (`snapshot_anlage`, `snapshot_anlage_5min`,
`cleanup_5min_snapshots`).

Beide Job-Funktionen lesen aus HA Long-Term Statistics (Add-on-Modus) und
ergänzen MQTT-Energy-Snapshots als Standalone-Fallback. Das Self-Healing-Read
über die zeitliche Kaskade liegt in `reader.get_snapshot()`.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.sensor_snapshot import SensorSnapshot
from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot
from backend.services.ha_statistics_service import get_ha_statistics_service

from backend.services.snapshot.keys import (
    BASIS_ZAEHLER_FELDER,
    QUELLE_HA_ENERGY,
    QUELLE_KEINE_ENERGY,
    _is_kumulativ_feld,
    _mqtt_key_to_sensor_key,
    extract_quellen_energy,
    ist_stand_sensor_key,
)
from backend.services.snapshot.source import (
    SnapshotSource,
    assert_valid_source,
)

logger = logging.getLogger(__name__)


async def _stillgelegte_inv_ids(db: AsyncSession, anlage_id: int) -> set[str]:
    """IDs der Investitionen, deren Stilllegung **vorbei** ist (#377).

    Ein stillgelegtes Gerät ist ausgebaut — sein Sensor liefert nichts mehr
    oder, schlimmer, den eingefrorenen letzten Stand. Der Snapshot-Job
    iterierte bisher ausschließlich über das `sensor_mapping` und fragte ihn
    weiter ab: **Last gegen Home Assistant ohne jeden Nutzen**, stündlich, für
    immer.

    Praktisch geworden ist das mit dem Zählerwechsel (#377 §4): Der kanonische
    Weg ist *stilllegen + neu anlegen*, und danach stehen zwangsläufig zwei
    Zuordnungen im Mapping — die alte gehört einem Gerät, das es nicht mehr
    gibt.

    **Der Stilllegungstag zählt noch mit** (`< heute`, nicht `<=`): an ihm lief
    das Gerät. Dieselbe Grenze wie in `Investition.ist_aktiv_im_zeitraum`.

    ⚠ Bewusst **nur** die Stilllegung, nicht `aktiv=False`: Deaktivieren ist
    laut Modell „wie gelöscht, bis reaktiviert" — wer reaktiviert, will die
    Lücke nicht geschenkt bekommen. Wer stilllegt, bekommt kein Gerät zurück.
    """
    from datetime import date as _date

    from backend.models.investition import Investition

    heute = _date.today()
    rows = (await db.execute(
        select(Investition.id, Investition.stilllegungsdatum)
        .where(Investition.anlage_id == anlage_id)
        .where(Investition.stilllegungsdatum.isnot(None))
    )).all()
    return {str(inv_id) for inv_id, still in rows if still and still < heute}


def _build_counter_map(
    anlage, stillgelegte_inv_ids: Optional[set[str]] = None, *,
    zeitpunkt: Optional[datetime] = None, wechsel: Optional[dict] = None,
) -> dict[str, str]:
    """
    Sammelt alle gemappten kumulativen kWh-Zähler einer Anlage.

    Returns:
        dict {sensor_key: entity_id}, z.B.:
        {
          "basis:einspeisung": "sensor.sma_total_yield",
          "basis:netzbezug":   "sensor.sma_total_absorbed",
          "inv:4:pv_erzeugung_kwh": "sensor.sma_pv_gen_meter",
          "inv:5:ladung_kwh":  "sensor.sma_battery_charge_total",
          "inv:5:entladung_kwh": "sensor.sma_battery_discharge_total",
        }

    Nur Felder mit strategie="sensor" und einer sensor_id werden aufgenommen.
    Strategien "manuell", "keine" etc. bleiben außen vor.

    Args:
        stillgelegte_inv_ids: IDs, deren Gerät nicht mehr existiert — ihre
            Zuordnungen werden übersprungen (s. `_stillgelegte_inv_ids`).
            `None` heißt „nicht gefiltert" und ist das Verhalten bis v4.0.22;
            die Bestandsproben rufen weiterhin ohne dieses Argument auf.
        zeitpunkt, wechsel: Sensorwechsel mit Grund, B-0 «Zuordnung zum
            Zeitpunkt» — mit beiden gilt je Schlüssel die Quelle **um
            ``zeitpunkt``** (``zuordnung_wechsel.lade_wechsel``): eine frühere
            HA-Entität ersetzt die heutige, eine MQTT-, «keine»- oder unbekannte
            Quelle nimmt den Schlüssel heraus. Ohne beide (oder ohne Wechsel):
            die heutige Zuordnung, bitgleich wie vorher.
    """
    sensor_mapping = anlage.sensor_mapping or {}
    result: dict[str, str] = {}
    stillgelegt = stillgelegte_inv_ids or set()

    # Basis (Einspeisung/Netzbezug — die kumulativen kWh-Zähler, nicht leistung_w)
    basis = sensor_mapping.get("basis", {}) or {}
    for feld in BASIS_ZAEHLER_FELDER:
        config = basis.get(feld)
        if isinstance(config, dict) and config.get("strategie") == "sensor":
            eid = config.get("sensor_id")
            if eid:
                result[f"basis:{feld}"] = eid

    # Investitionen
    investitionen_map = sensor_mapping.get("investitionen", {}) or {}
    for inv_id_str, inv_data in investitionen_map.items():
        if not isinstance(inv_data, dict):
            continue
        if str(inv_id_str) in stillgelegt:
            continue
        felder = inv_data.get("felder", {}) or {}
        for feld, config in felder.items():
            if not isinstance(config, dict) or config.get("strategie") != "sensor":
                continue
            eid = config.get("sensor_id")
            if not eid:
                continue
            # Nur kumulative kWh-Felder (anhand Namens-Whitelist)
            # Whitelist-basiert statt per Typ, weil wir inv.typ hier nicht haben
            if _is_kumulativ_feld(feld):
                result[f"inv:{inv_id_str}:{feld}"] = eid

    # Datenquellen-V4 C2b: feld-zentrische `quellen`-Zuordnung honorieren
    # (Read-Through). Ohne Eintrag bleibt der oben aus sensor_mapping gebaute
    # HA-Zähler unverändert (Regressionsschutz). Mit Eintrag:
    #   HA   → zugeordnete Entity schreiben (Swap; bzw. Feld ERGÄNZEN, wenn im
    #          alten sensor_mapping gar kein Sensor stand — neue Fläche-Zuordnung)
    #   MQTT → aus der HA-Schreib-Map ENTFERNEN (MQTT-Step 2 deckt es)
    #   keine → aus der HA-Schreib-Map ENTFERNEN (kein Snapshot → Monatsabschluss
    #          manuell/Durchschnitt/Vorjahr, §2d)
    quellen_energy = extract_quellen_energy(anlage)
    for sensor_key, (quelle, entity_id) in quellen_energy.items():
        # Der Read-Through darf ein stillgelegtes Gerät nicht wieder
        # hereinholen — sonst wirkte der Filter oben nur für Zuordnungen aus
        # der klassischen Struktur, und ausgerechnet die neue Datenquellen-
        # Fläche liefe daran vorbei.
        if sensor_key.startswith("inv:") and sensor_key.split(":")[1] in stillgelegt:
            result.pop(sensor_key, None)
            continue
        if quelle in QUELLE_HA_ENERGY:
            if entity_id:
                result[sensor_key] = entity_id
            else:
                result.pop(sensor_key, None)
        else:  # MQTT-Quellen oder keine → HA-Schreib-Map lässt das Feld aus
            result.pop(sensor_key, None)

    if zeitpunkt is not None and wechsel:
        from backend.services.zuordnung_wechsel.anwenden import counter_map_zum_zeitpunkt
        counter_map_zum_zeitpunkt(result, wechsel, zeitpunkt, stillgelegt)
    return result


async def _delete_snapshot_if_exists(
    db: AsyncSession,
    anlage_id: int,
    sensor_key: str,
    zeitpunkt: datetime,
) -> bool:
    """Löscht einen vorhandenen SensorSnapshot-Eintrag (für resnap-Pfad).

    Wird verwendet, wenn HA-Statistics für einen Slot `None` liefert (z.B.
    `sum=NULL` direkt nach HA-Restart vor `recompile_statistics`) und der
    alte Eintrag in der DB sonst als korrupte Lifetime-Differenz weiter-
    propagieren würde. Ohne dieses Löschen bleibt der prä-#184-Spike
    persistent — `reaggregate-tag` heilt ihn nicht (Befund Rainer 2026-05-03).
    Gerufen nur, wo HA die Stunde bzw. Kurzzeit-Stunde führt (N-842).

    Returns:
        True wenn ein Eintrag gelöscht wurde, False wenn keiner existierte.
    """
    result = await db.execute(
        delete(SensorSnapshot).where(
            and_(
                SensorSnapshot.anlage_id == anlage_id,
                SensorSnapshot.sensor_key == sensor_key,
                SensorSnapshot.zeitpunkt == zeitpunkt,
            )
        )
    )
    return (result.rowcount or 0) > 0


async def _snapshot_vorhanden(db: AsyncSession, anlage_id: int, sensor_key: str, zeitpunkt: datetime) -> bool:
    """Gibt es für (Schlüssel, Zeitpunkt) schon eine Zeile? (B-0: vor einem verzeichneten Wechsel wird nur gefüllt.)"""
    return (await db.execute(select(SensorSnapshot.id).where(and_(
        SensorSnapshot.anlage_id == anlage_id,
        SensorSnapshot.sensor_key == sensor_key,
        SensorSnapshot.zeitpunkt == zeitpunkt,
    )))).scalar_one_or_none() is not None


async def _upsert_snapshot(
    db: AsyncSession,
    anlage_id: int,
    sensor_key: str,
    zeitpunkt: datetime,
    wert_kwh: float,
    *,
    quelle: str,
) -> None:
    """Upsert (insert or update) eines Snapshot-Eintrags.

    `quelle` ist Pflicht-Parameter (Etappe 3c P1) und muss aus
    `SnapshotSource`-Konstanten kommen. Bei UPDATE wird die Quelle ebenfalls
    überschrieben — wer zuletzt schreibt, prägt den Marker (für `sensor_snapshots`
    bewusst Last-Writer-Wins, weil pro Zeile nur ein Wert + Zeitpunkt existiert
    und der jüngste Schreiber den aktuellen Stand repräsentiert).
    """
    assert_valid_source(quelle)
    existing = await db.execute(
        select(SensorSnapshot).where(
            and_(
                SensorSnapshot.anlage_id == anlage_id,
                SensorSnapshot.sensor_key == sensor_key,
                SensorSnapshot.zeitpunkt == zeitpunkt,
            )
        )
    )
    row = existing.scalar_one_or_none()
    if row is not None:
        row.wert_kwh = wert_kwh
        row.quelle = quelle
    else:
        db.add(SensorSnapshot(
            anlage_id=anlage_id,
            sensor_key=sensor_key,
            zeitpunkt=zeitpunkt,
            wert_kwh=wert_kwh,
            quelle=quelle,
        ))
    await db.flush()


async def snapshot_anlage(
    db: AsyncSession,
    anlage,
    zeitpunkt: Optional[datetime] = None,
    force_resnap: bool = False,
    *,
    nur_schluessel: Optional[frozenset] = None,
    ha_svc=None,
) -> int:
    """
    Schreibt Snapshots aller verfügbaren kumulativen Zähler einer Anlage.

    Reihenfolge der Quellen:
      1. HA Statistics (für HA-gemappte sensor_id, Add-on-Modus)
      2. MQTT-Energy-Snapshot (Standalone/Docker-Modus, Fallback auf
         mqtt_energy_snapshots-Tabelle für Keys ohne HA-Sensor-ID)

    Wird vom Scheduler stündlich :05 aufgerufen, damit HA die Stunde
    bereits finalisiert hat (Latenz ~5 min).

    Args:
        db: Async Session
        anlage: Anlage-Objekt
        zeitpunkt: Zielzeitpunkt. Default: aktuelle Stunde (round down).
        force_resnap: Wenn True und HA-Statistics für einen Slot `None`
            liefert (z.B. `sum=NULL` aus prä-#184-Phase), wird der vor-
            handene Snapshot **gelöscht** statt belassen — nur, wenn HA die
            Stunde führt (N-842, ``_ha_fuehrt_stunde``). Nur im Recovery-
            Pfad (`resnap_anlage_range`) aktiv — der reguläre :05-hourly-
            Job behält das alte Verhalten (skip), damit ein temporäres
            HA-Hänger keinen frisch geschriebenen Slot wegnimmt.
        nur_schluessel: Nur diese Zählerschlüssel (``None`` = alle). Der Lauf nach dem Ansetzen eines Wechsels «bleiben»
            liest damit die Stände der gefüllten Zeit neu (Sensorwechsel 4b-1-K2, ``zuordnung_wechsel.korrektur.
            fuelle_staende``) — die übrigen Schlüssel der Stunde bleiben unberührt.
        ha_svc: Der HA-Dienst des Laufs (``None`` = der des Prozesses).

    Returns:
        Anzahl geschriebener Snapshots.
    """
    # Lokal-Import, weil reader.py von writer.py importiert (Self-Healing in
    # get_snapshot) — wir wollen keinen zirkulären Top-Level-Import.
    from backend.services.snapshot.reader import _get_mqtt_snapshot_at
    from backend.services.zuordnung_wechsel.anwenden import mqtt_zum_zeitpunkt
    from backend.services.zuordnung_wechsel.zeitpunkt import HEUTE, lade_wechsel, quelle_am

    if zeitpunkt is None:
        now = datetime.now()
        zeitpunkt = now.replace(minute=0, second=0, microsecond=0)

    count = 0

    # 1. HA-gemappte Zähler (wenn sensor_mapping konfiguriert + HA verfügbar)
    # Toleranz 10 Min konsistent zu get_snapshot (Issue #145, #146): HA hourly-
    # Statistics sitzen exakt auf der Stundengrenze. Eine Abweichung > 10 min
    # bedeutet, dass HA die Zielstunde noch gar nicht finalisiert hat — dann
    # nichts schreiben (None bleibt), statt den Nachbar-Eintrag (z.B. h-1)
    # fälschlich als h zu speichern. Falscher Nachbarwert würde Slot-h = 0
    # erzeugen und Slot h+1 = 2-Stunden-Delta als Spike (Forum-Beobachtung
    # Rainer #146, gleicher Mechanismus wie #145 nur in der Job-Schicht).
    # B-0 (Sensorwechsel mit Grund, Bauplan §8 Nr. 16): die Quelle UM `zeitpunkt` — vor jedem Schreiben, ein Upsert überschreibt
    # immer. Gilt dort NICHT die heutige Quelle (vor einem verzeichneten Wechsel), füllt der Lauf nur
    # eine FEHLENDE Zeile aus der Quelle zum Zeitpunkt; eine vorhandene wird weder überschrieben noch gelöscht (sie kann auf
    # einem anderen HA-Summenstand derselben Entität stehen oder ein fremder Abschnitt sein, §7 Nr. 5). Gelöscht (force_resnap,
    # HA None, Spike-Regel #184) wird nur, wo die heutige Quelle gilt (§7 Nr. 3).
    wechsel = await lade_wechsel(db, anlage.id)
    counter_map = _build_counter_map(
        anlage, await _stillgelegte_inv_ids(db, anlage.id), zeitpunkt=zeitpunkt, wechsel=wechsel)
    if nur_schluessel is not None:
        counter_map = {k: e for k, e in counter_map.items() if k in nur_schluessel}
    ha_svc = ha_svc or get_ha_statistics_service()
    if counter_map and ha_svc.is_available:
        for sensor_key, entity_id in counter_map.items():
            heute = quelle_am(wechsel.get(sensor_key), zeitpunkt) is HEUTE
            if not heute and await _snapshot_vorhanden(db, anlage.id, sensor_key, zeitpunkt):
                continue   # B-0: vor dem Wechsel nur füllen
            # `get_value_at` ist synchrones SQLAlchemy gegen die Recorder-DB.
            # Direkt im `async def` aufgerufen hielt es den Event-Loop von eedc
            # an — je Zähler, je Lauf. Bei einer Anlage mit zwanzig Zählern
            # stand die Oberfläche für die Dauer aller zwanzig Abfragen. Der
            # Job darf langsam sein, er darf nur nichts blockieren.
            # F-58: Ein Stand-Feld (Gas-/Wasser-/Ölzähler) liest `state`, jede
            # Menge liest `sum`. Entschieden wird am Feld, nicht hier.
            wert = await asyncio.to_thread(
                ha_svc.get_value_at, entity_id, zeitpunkt, 10, False,
                ist_stand_sensor_key(sensor_key),
            )
            if wert is None:
                # Recovery-Pfad: existierenden Eintrag löschen, damit ein
                # prä-#184-Spike (sum=NULL→state-Fallback) nicht persistent
                # bleibt (Befund Rainer 2026-05-03) — N-842: nur, wo HA die
                # Stunde führt. Führt HA sie nicht (Sensor gelöscht oder
                # umbenannt, Statistik bereinigt, neues HA), bleibt der Stand:
                # eedc löscht keine Werte, die die Quelle nicht mehr führt.
                if force_resnap and heute and await _ha_fuehrt_stunde(ha_svc, entity_id, zeitpunkt):
                    await _delete_snapshot_if_exists(
                        db, anlage.id, sensor_key, zeitpunkt
                    )
                continue
            await _upsert_snapshot(
                db, anlage.id, sensor_key, zeitpunkt, wert,
                quelle=SnapshotSource.HA_STATISTICS,
            )
            count += 1

    # 2. MQTT-Energy-Snapshots (Standalone-Modus, ergänzt/deckt HA-Gap ab)
    # Liest alle in den letzten 60 Min für diese Anlage gesehenen MQTT-Keys
    # und schreibt deren nächstgelegenen Wert um zeitpunkt.
    seit = zeitpunkt - timedelta(minutes=60)
    bis = zeitpunkt + timedelta(minutes=60)
    mqtt_keys_result = await db.execute(
        select(MqttEnergySnapshot.energy_key).where(
            and_(
                MqttEnergySnapshot.anlage_id == anlage.id,
                MqttEnergySnapshot.timestamp >= seit,
                MqttEnergySnapshot.timestamp <= bis,
            )
        ).distinct()
    )
    # C2b: Felder, die per `quellen` explizit HA oder „keine" zugeordnet sind,
    # dürfen NICHT aus dem MQTT-Backup geschrieben werden — strikt eine Quelle
    # (§2d). MQTT-zugeordnete Felder (und Felder ganz ohne Eintrag) laufen wie
    # bisher durch. Verhalten für nicht-zugeordnete Felder bleibt unverändert.
    quellen_energy = extract_quellen_energy(anlage)
    for (mqtt_key,) in mqtt_keys_result.all():
        sensor_key = _mqtt_key_to_sensor_key(mqtt_key)
        if not sensor_key or (nur_schluessel is not None and sensor_key not in nur_schluessel):
            continue
        # C2b: HA- oder keine-zugeordnetes Feld → MQTT-Backup schreibt es nicht.
        # B-0: galt um `zeitpunkt` eine andere Quelle, entscheidet sie (MQTT ⇒ schreiben, sonst nicht).
        erlaubt = mqtt_zum_zeitpunkt(quelle_am(wechsel.get(sensor_key), zeitpunkt))
        if erlaubt is False:
            continue
        zuord = quellen_energy.get(sensor_key)
        if erlaubt is None and zuord and (zuord[0] in QUELLE_HA_ENERGY or zuord[0] == QUELLE_KEINE_ENERGY):
            continue
        # Sensor-Snapshot existiert schon aus HA-Pfad? Dann überspringen
        existing = await db.execute(
            select(SensorSnapshot.id).where(
                and_(
                    SensorSnapshot.anlage_id == anlage.id,
                    SensorSnapshot.sensor_key == sensor_key,
                    SensorSnapshot.zeitpunkt == zeitpunkt,
                )
            )
        )
        if existing.scalar_one_or_none() is not None:
            continue
        wert = await _get_mqtt_snapshot_at(db, anlage.id, mqtt_key, zeitpunkt, toleranz_minuten=10)
        if wert is None:
            continue
        await _upsert_snapshot(
            db, anlage.id, sensor_key, zeitpunkt, wert,
            quelle=SnapshotSource.MQTT_INBOUND,
        )
        count += 1

    return count


async def snapshot_anlage_5min(
    db: AsyncSession,
    anlage,
    zeitpunkt: datetime,
    force: bool = False,
    force_resnap: bool = False,
    kurzzeit_merk: Optional[dict] = None,
) -> int:
    """
    Schreibt 5-Min-Counter-Snapshots aus HA short_term_statistics für eine
    Anlage (Phase 1, Live-Snapshot-5-Min).

    Im Gegensatz zu snapshot_anlage() (hourly aus statistics):
      - liest aus statistics_short_term (5-Min-Slots, Retention ~10–14 Tage)
      - überspringt Slots wo bereits ein Snapshot existiert (idempotent,
        kein Überschreiben des hourly :05-Werts), außer `force=True`
      - kein MQTT-Pfad (Standalone-Anlagen profitieren erst, wenn
        mqtt_energy_history_service ähnliche 5-Min-Granularität liefert —
        eigener Refactor, siehe Konzept §1 Abgrenzung)

    Args:
        db: Async Session
        anlage: Anlage-Objekt
        zeitpunkt: Ziel-Slot, typisch floor(now, 5min)
        force: Wenn True, bestehende Slots überschreiben (für Resnap nach
            Service-Bugfixes, siehe resnap_anlage_range).
        kurzzeit_merk: Merkliste eines Laufs für die Reichweiten-Probe
            (``_kurzzeit_reicht``, je Entität und Stunde einmal; Bauplan §8 Nr. 20).

    Returns:
        Anzahl geschriebener Snapshots.
    """
    from backend.services.zuordnung_wechsel.zeitpunkt import HEUTE, lade_wechsel, quelle_am

    # B-0: die Quelle um `zeitpunkt` (wie `snapshot_anlage`; vor dem Wechsel nur füllen, nie löschen, §8 Nr. 16).
    wechsel = await lade_wechsel(db, anlage.id)
    counter_map = _build_counter_map(
        anlage, await _stillgelegte_inv_ids(db, anlage.id), zeitpunkt=zeitpunkt, wechsel=wechsel)
    if not counter_map:
        return 0

    ha_svc = get_ha_statistics_service()
    if not ha_svc.is_available:
        return 0

    count = 0
    for sensor_key, entity_id in counter_map.items():
        heute = quelle_am(wechsel.get(sensor_key), zeitpunkt) is HEUTE
        if not force or not heute:
            # Idempotenz: nicht überschreiben wenn Slot schon belegt ist
            # (z.B. der :05-hourly-Snapshot, oder vorheriger 5-Min-Lauf).
            # B-0: vor einem verzeichneten Wechsel auch nicht mit `force`.
            existing = await db.execute(
                select(SensorSnapshot.id).where(
                    and_(
                        SensorSnapshot.anlage_id == anlage.id,
                        SensorSnapshot.sensor_key == sensor_key,
                        SensorSnapshot.zeitpunkt == zeitpunkt,
                    )
                )
            )
            if existing.scalar_one_or_none() is not None:
                continue
        # Toleranz 3 Min: HA short_term schreibt exakt auf :00, :05, :10, ...
        # 3 Min ist eng genug um keinen Nachbar-Slot zu treffen, weit genug
        # für Latenz-Jitter.
        # Wie im hourly-Pfad: synchrone DB-Abfrage gehört nicht in den
        # Event-Loop. Dieser Job läuft alle fünf Minuten.
        wert = await asyncio.to_thread(
            ha_svc.get_value_at,
            entity_id, zeitpunkt, 3, True, ist_stand_sensor_key(sensor_key),
        )
        if wert is None:
            # §7 Nr. 3: eine Fünf-Minuten-Zeile, die älter ist, als HAs Kurzzeitstatistik reicht, lässt sich nicht neu
            # holen — gelöscht wird nur, wenn HA für diese Entität in der Stunde des Slots Kurzzeit-Zeilen führt.
            if force_resnap and heute and await _kurzzeit_reicht(ha_svc, entity_id, zeitpunkt, kurzzeit_merk):
                await _delete_snapshot_if_exists(
                    db, anlage.id, sensor_key, zeitpunkt
                )
            continue
        await _upsert_snapshot(
            db, anlage.id, sensor_key, zeitpunkt, wert,
            quelle=SnapshotSource.HA_STATISTICS,
        )
        count += 1

    return count


async def _ha_fuehrt_stunde(ha_svc, entity_id: str, zeitpunkt: datetime) -> bool:
    """Führt HA für ``entity_id`` die Stunde ``zeitpunkt`` (eine Zeile in ``statistics``)? Probe über ``state`` wie
    ``_kurzzeit_reicht``: eine Zeile mit ``sum = NULL`` (der #184-Fall) zählt; ohne Zeile oder ohne Sensor in HA nicht (N-842)."""
    return await asyncio.to_thread(ha_svc.get_value_at, entity_id, zeitpunkt, 10, False, True) is not None


async def _kurzzeit_reicht(ha_svc, entity_id: str, zeitpunkt: datetime, merk: Optional[dict]) -> bool:
    """Führt HA für ``entity_id`` in der Stunde von ``zeitpunkt`` Kurzzeit-Zeilen? Einmal je Entität und Stunde (``merk``
    eines Laufs, Bauplan §8 Nr. 20). Probe über ``state`` (``als_stand``): auch eine Zeile mit ``sum = NULL``, der #184-Fall,
    zeigt, dass HA so weit reicht."""
    stunde = zeitpunkt.replace(minute=0, second=0, microsecond=0)
    merk = {} if merk is None else merk
    if (entity_id, stunde) not in merk:
        merk[(entity_id, stunde)] = await asyncio.to_thread(
            ha_svc.get_value_at, entity_id, stunde + timedelta(minutes=30), 30, True, True,
        ) is not None
    return merk[(entity_id, stunde)]


async def cleanup_5min_snapshots(
    db: AsyncSession,
    keep_hours: int = 24,
) -> int:
    """
    Löscht Sub-Hour-Snapshots (zeitpunkt.minute != 0) älter als keep_hours.

    Variante A aus dem Konzept: hourly-Snapshots (:00) bleiben dauerhaft,
    Sub-Hour-Slots werden nach 24h gelöscht. Damit wächst sensor_snapshots
    pro Anlage nur um ~288 transiente Rows (1 Tag à 5-Min).

    Args:
        db: Async Session
        keep_hours: Sub-Hour-Slots jünger als das werden behalten (default 24h).

    Returns:
        Anzahl gelöschter Rows.
    """
    from sqlalchemy import delete, func
    cutoff = datetime.now() - timedelta(hours=keep_hours)
    # SQLite-Pfad (eedc.db ist immer SQLite, siehe core/config.py).
    # strftime('%M', zeitpunkt) liefert "00".."59" als String.
    result = await db.execute(
        delete(SensorSnapshot).where(
            and_(
                SensorSnapshot.zeitpunkt < cutoff,
                func.strftime("%M", SensorSnapshot.zeitpunkt) != "00",
            )
        )
    )
    await db.commit()
    return result.rowcount or 0
