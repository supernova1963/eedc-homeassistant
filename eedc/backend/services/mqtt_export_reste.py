"""
MQTT-Sensoren gelöschter Anlagen — Erkennung im Hintergrund, Ablage, Entfernen (4.12.2026, Entscheid Master).

**Anlass.** War der Broker beim Löschen einer Anlage nicht erreichbar, oder wurde sie gelöscht, bevor «Anlage löschen» die
Sensoren mitnahm, bleiben ihre Entitäten (``eedc_<nummer>_*``) und retained Topics (``eedc/anlage/<nummer>/…``) stehen; der
Knopf «Sensoren entfernen» geht nicht mehr, weil die Anlage fehlt (Lab: 64 Entitäten einer früheren Anlage 2).

**Warum im Hintergrund.** Die Erkennung lauscht am Broker (Sammelfenster 1,5 s; gemessen 4.12.2026 an einem lokalen Broker:
1,50 s erreichbar, 5,0 s an einem stummen Host). Der Daten-Checker darf dadurch nicht langsamer werden und ohne Broker weder
warten noch melden. Deshalb erkennt ein Nacht-Job (``erkennen``) und legt das Ergebnis in ``Settings`` unter ``SETTINGS_KEY``
ab; der Checker liest nur diese Zeile (``lesen``). Direkt nach einem Löschen, bei dem der Broker nicht erreichbar war, ist
das Ergebnis schon bekannt — ``ablegen_nach_loeschen`` legt die Nummer ohne erneutes Lauschen ab (Zahl der Sensoren
unbekannt, bis die nächste Nacht sie zählt). Dazu läuft die Erkennung einmal kurz nach dem Start (``mqtt_reste_nach_dem_start``,
180 s): nach einem Update erfährt der Anwender nicht erst am nächsten Morgen von Resten.

**Ablage** (``value``)::

    {"stand": "<iso>", "pruefbar": true|false,
     "anlagen": [{"nummer": 2, "sensoren": 64 | null, "topics": 130 | null, "geraete": ["eedc - …"], "stand": "<iso>"}]}

``geraete`` (N-837, 5.12.2026): die Gerätenamen aus der Discovery dieser Nummer. Hängen mehrere eedc-Installationen am
selben Broker, meldet jede die Nummern der anderen — die Nummer allein sagt nicht, ob sie zu einer gelöschten Anlage oder zu
einer anderen Installation gehört; der Gerätename zeigt es dem Anwender, der entscheidet (die Erkennung zeigt, sie
entscheidet nicht). Nach einem Löschen ohne Broker (``ablegen_nach_loeschen``) und in Ablagen von vor N-837 fehlt er.

Nicht eingerichteter Export ⇒ die Zeile wird gelöscht; nicht erreichbarer Broker ⇒ ``pruefbar: false`` ohne Nummern (ein
altes Ergebnis bleibt nicht stehen). Gelesen werden nur Nummern, zu denen es heute keine Anlage gibt (bis N-883 vergab
SQLite die höchste Nummer nach dem Löschen erneut, und die neue Anlage publizierte dann über die Reste; seither sperrt
``core/nummernvergabe.py`` sie).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

logger = logging.getLogger(__name__)

SETTINGS_KEY = "mqtt_export_reste"


async def _zeile(db: AsyncSession):
    from backend.models.settings import Settings

    return (await db.execute(select(Settings).where(Settings.key == SETTINGS_KEY))).scalar_one_or_none()


async def _schreiben(db: AsyncSession, wert: Optional[dict]) -> None:
    """Ersetzt die Ablage (``None`` löscht sie). Kein commit — das macht der Aufrufer."""
    from backend.models.settings import Settings

    zeile = await _zeile(db)
    if wert is None:
        if zeile is not None:
            await db.delete(zeile)
    elif zeile is None:
        db.add(Settings(key=SETTINGS_KEY, value=wert))
    else:
        zeile.value = wert
        flag_modified(zeile, "value")
    await db.flush()


async def _bestehende_nummern(db: AsyncSession) -> set[int]:
    from backend.models.anlage import Anlage

    return set((await db.execute(select(Anlage.id))).scalars().all())


async def erkennen(db: AsyncSession) -> Optional[dict]:
    """Nacht-Lauf: fragt den Broker einmal ab und legt die Nummern ohne Anlage ab. Gibt die Ablage zurück."""
    from backend.services.ha_mqtt_sync import _broker_eingerichtet
    from backend.services.mqtt_broker_settings import resolve_broker_config
    from backend.services.mqtt_client import MQTTClient

    if not await _broker_eingerichtet(db):
        await _schreiben(db, None)
        return None
    jetzt = datetime.now().isoformat(timespec="seconds")
    bestand = await MQTTClient(await resolve_broker_config(db)).eedc_bestand_je_nummer()
    if bestand is None:
        wert: dict[str, Any] = {"stand": jetzt, "pruefbar": False, "anlagen": []}
    else:
        bestehend = await _bestehende_nummern(db)
        wert = {"stand": jetzt, "pruefbar": True, "anlagen": [
            {"nummer": n, "sensoren": z["sensoren"], "topics": z["topics"], "geraete": z.get("geraete") or [],
             "stand": jetzt}
            for n, z in sorted(bestand.items()) if n not in bestehend
        ]}
    await _schreiben(db, wert)
    return wert


async def ablegen_nach_loeschen(db: AsyncSession, nummer: int) -> None:
    """«Anlage löschen» bzw. «Ersetzen» mit nicht erreichbarem Broker: die Nummer ist bekannt, die Zahl nicht."""
    zeile = await _zeile(db)
    wert = dict(zeile.value) if zeile is not None and isinstance(zeile.value, dict) else {}
    jetzt = datetime.now().isoformat(timespec="seconds")
    anlagen = [a for a in wert.get("anlagen") or [] if a.get("nummer") != nummer]
    anlagen.append({"nummer": nummer, "sensoren": None, "topics": None, "stand": jetzt})
    await _schreiben(db, {"stand": jetzt, "pruefbar": True, "anlagen": sorted(anlagen, key=lambda a: a["nummer"])})


async def lesen(db: AsyncSession) -> list[dict]:
    """Für den Daten-Checker: die abgelegten Nummern, zu denen es heute keine Anlage gibt — ohne Broker, zwei Abfragen.
    Leer, wenn der Export nicht eingerichtet ist, die Ablage fehlt oder der Broker zuletzt nicht prüfbar war."""
    from backend.services.ha_mqtt_sync import _broker_eingerichtet

    zeile = await _zeile(db)
    if zeile is None or not isinstance(zeile.value, dict) or not zeile.value.get("pruefbar"):
        return []
    if not await _broker_eingerichtet(db):
        return []
    bestehend = await _bestehende_nummern(db)
    return [a for a in zeile.value.get("anlagen") or [] if a.get("nummer") not in bestehend]


async def entfernen(db: AsyncSession) -> dict[str, Any]:
    """Aktion «MQTT-Sensoren gelöschter Anlagen entfernen»: je Nummer ``entferne_sensoren_nach_anlagen_nummer``; was
    geräumt ist, verlässt die Ablage. Ein Fehler des Brokers wird ein Satz (``meldung``, ``fehler``), keine Ausnahme;
    nach dem ersten Fehler wird nicht weiter gewartet."""
    from backend.services.ha_mqtt_sync import LOESCHEN_FRIST_S, entferne_sensoren_nach_anlagen_nummer
    from backend.services.mqtt_broker_settings import resolve_broker_config

    offen = await lesen(db)
    config = await resolve_broker_config(db)
    entfernt: list[int] = []
    benannt: list[str] = []      # N-837: «Nummer 2 (eedc - …)» je geräumter Nummer — keine Behauptung «gelöschte Anlage»
    topics = 0
    fehler: Optional[str] = None
    for eintrag in offen:
        ergebnis = await entferne_sensoren_nach_anlagen_nummer(eintrag["nummer"], config, frist_s=LOESCHEN_FRIST_S)
        fehler = "MQTT-Bibliothek fehlt" if ergebnis is None else ergebnis["fehler"]
        if fehler:
            break
        entfernt.append(eintrag["nummer"])
        benannt.append(nummer_mit_geraet(eintrag))
        topics += ergebnis["topics"]
    zeile = await _zeile(db)
    if zeile is not None and isinstance(zeile.value, dict):
        rest = [a for a in zeile.value.get("anlagen") or [] if a.get("nummer") not in entfernt]
        await _schreiben(db, {**zeile.value, "anlagen": rest} if rest else None)
    nummern = ", ".join(benannt)
    if fehler:
        meldung = (f"Der Broker war nicht erreichbar ({fehler}) — die Sensoren stehen noch in Home Assistant."
                   + (f" Entfernt wurden vorher die Sensoren unter {nummern}." if entfernt else ""))
    else:
        meldung = f"Die Sensoren unter {nummern} sind aus Home Assistant entfernt."
    return {"anlagen_entfernt": len(entfernt), "topics_entfernt": topics, "nummern": entfernt,
            "fehler": fehler, "meldung": meldung}


def _kern(wert: Any) -> Any:
    """Was der Daten-Checker aus der Ablage liest — ohne die Uhrzeiten (``None``: keine Ablage)."""
    if not isinstance(wert, dict):
        return None
    return (bool(wert.get("pruefbar")),
            tuple((a.get("nummer"), a.get("sensoren"), a.get("topics"), tuple(a.get("geraete") or ()))
                  for a in wert.get("anlagen") or []))


def _checker_nachziehen(vorher: Any, nachher: Any) -> None:
    """Hat sich geändert, was der Daten-Checker liest, gelten seine vorgehaltenen Antworten als «veraltet» und der Füll-Lauf
    rechnet sie gleich nach — sonst erschiene der Befund erst mit dem nächsten Takt (bis 15 min). Die Ablage liegt in
    ``settings``, die der Sitzungs-Haken des Vorhaltens nicht kennt."""
    if _kern(vorher) != _kern(nachher):
        from backend.core import vorhalten

        vorhalten.pfade_veraltet("/api/system/daten-check/")


async def mqtt_export_reste_job() -> None:
    """Scheduler (06:33, vor dem Nacht-Lauf der vorgehaltenen Antworten um 06:37) und Start (``nach_dem_start``):
    ``erkennen`` in eigener Sitzung."""
    from backend.core.database import get_session

    try:
        async with get_session() as db:
            zeile = await _zeile(db)
            vorher = dict(zeile.value) if zeile is not None and isinstance(zeile.value, dict) else None
            wert = await erkennen(db)
            await db.commit()
        _checker_nachziehen(vorher, wert)
        if wert is not None:
            logger.info("MQTT-Reste: %s Nummer(n) ohne Anlage (prüfbar: %s)", len(wert["anlagen"]), wert["pruefbar"])
    except Exception as e:      # ein Nacht-Job darf den Scheduler nicht stören
        logger.warning("MQTT-Reste: Erkennung fehlgeschlagen: %s: %s", type(e).__name__, e)


#: Verzug des Laufs nach dem Start (Gernot/Master 4.12.2026: nach einem Update nicht erst am nächsten Morgen). 180 s: dann
#: sind die Start-Aufgaben durch — Start-Lauf des Vorhaltens fertig nach ≈ 23–32 s (Nachbau D1/D2, 4.12.2026), Community-
#: Nachsenden bei 60 s, Kraftstoff-Startlauf bei 90 s, Nachfüllen der vergangenen Monate D1 bis ≈ 85 s —, und der MQTT-Eingang
#: hat seine Start-Frist von höchstens 300 s meist hinter sich (die retained Nachrichten kommen in den ersten Sekunden).
START_VERZUG_S = 180.0


async def mqtt_reste_nach_dem_start() -> None:
    """Start-Aufgabe (``main.py``, im automatischen Kontext des Vorhaltens): einmal ``START_VERZUG_S`` nach dem Start
    erkennen — dieselben Regeln wie nachts (ohne eingerichteten Export kein Broker-Ruf, nicht erreichbar ⇒ «nicht prüfbar»)."""
    await asyncio.sleep(START_VERZUG_S)
    await mqtt_export_reste_job()


def beim_scheduler_anmelden(scheduler) -> None:
    """Job ``mqtt_export_reste`` (06:33) am APScheduler — bedingungslos registriert; ohne eingerichteten Export nimmt sich
    der Lauf selbst zurück (keine Verbindung, die Ablage wird gelöscht)."""
    from apscheduler.triggers.cron import CronTrigger

    scheduler.add_job(mqtt_export_reste_job, CronTrigger(hour=6, minute=33), id="mqtt_export_reste",
                      name="MQTT-Sensoren gelöschter Anlagen erkennen (06:33)", replace_existing=True)


def nummer_mit_geraet(eintrag: dict) -> str:
    """«Nummer 2 (eedc - Prüfstand Wärme/Klima)» — die Nummer mit den Gerätenamen der Discovery (N-837); ohne bekannten
    Namen «Nummer 2». Der eine Wortlaut für Befund und Vorschau."""
    geraete = [g for g in eintrag.get("geraete") or [] if g]
    return f"Nummer {eintrag['nummer']}" + (f" ({', '.join(geraete)})" if geraete else "")
