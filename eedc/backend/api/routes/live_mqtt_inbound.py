"""
MQTT-Inbound Endpoints — Status, Values, Settings, Topics, Test.

Ausgelagert aus live_dashboard.py (Router-Split).
Registriert unter /api/live (wie zuvor).
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_db
from backend.core.config import settings
from backend.models.anlage import Anlage

logger = logging.getLogger(__name__)

router = APIRouter()

MQTT_SETTINGS_KEY = "mqtt_inbound"


@router.get("/mqtt/status")
async def get_mqtt_inbound_status():
    """Status des MQTT-Inbound-Subscribers."""
    from backend.services.mqtt_inbound_service import get_mqtt_inbound_service
    svc = get_mqtt_inbound_service()
    if not svc:
        return {
            "verfuegbar": False,
            "subscriber_aktiv": False,
            "verbunden": False,
            "grund": "MQTT nicht aktiviert",
        }
    return svc.get_status()


@router.get("/mqtt/values")
async def get_mqtt_inbound_values():
    """Gibt alle aktuell im Cache befindlichen MQTT-Werte zurück (für Monitor-Anzeige)."""
    from backend.services.mqtt_inbound_service import get_mqtt_inbound_service
    svc = get_mqtt_inbound_service()
    if not svc:
        return {"werte": []}

    cache = svc.cache
    werte = []

    # Live-Werte
    for anlage_id, data in cache._live.items():
        for key, (val, ts) in data.get("basis", {}).items():
            werte.append({
                "topic": f"eedc/{anlage_id}/live/{key}",
                "wert": val,
                "zeitpunkt": ts.isoformat(),
                "kategorie": "live",
            })
        for inv_id, inv_data in data.get("inv", {}).items():
            for key, (val, ts) in inv_data.items():
                werte.append({
                    "topic": f"eedc/{anlage_id}/live/inv/{inv_id}/{key}",
                    "wert": val,
                    "zeitpunkt": ts.isoformat(),
                    "kategorie": "live",
                })

    # Energy-Werte
    for anlage_id, energy_data in cache._energy.items():
        for key, (val, ts) in energy_data.items():
            werte.append({
                "topic": f"eedc/{anlage_id}/energy/{key}",
                "wert": val,
                "zeitpunkt": ts.isoformat(),
                "kategorie": "energy",
            })

    werte.sort(key=lambda w: w["zeitpunkt"], reverse=True)
    return {"werte": werte}


@router.delete("/mqtt/cache")
async def delete_mqtt_cache(
    anlage_id: Optional[int] = Query(None, description="Nur Cache einer Anlage löschen"),
    clear_retained: bool = Query(False, description="Auch Retained Messages am Broker löschen"),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Löscht den MQTT-Inbound-Cache und optional Retained Messages am Broker."""
    from backend.services.mqtt_inbound_service import get_mqtt_inbound_service
    svc = get_mqtt_inbound_service()
    if not svc:
        return {"geloescht": 0, "hinweis": "MQTT-Inbound nicht aktiv"}

    count = svc.cache.clear_cache(anlage_id)
    retained_cleared = 0

    if clear_retained:
        topics_resp = await get_mqtt_topics(db=db, anlage_id=anlage_id)
        topic_list = [t["topic"] for t in topics_resp.get("topics", [])]
        if topic_list:
            retained_cleared = await _clear_retained_messages(
                svc.host, svc.port, svc.username, svc.password, topic_list,
            )

    return {
        "geloescht": count,
        "retained_geloescht": retained_cleared,
        "anlage_id": anlage_id,
    }


@router.get("/mqtt/settings")
async def get_mqtt_settings(db: AsyncSession = Depends(get_db)):
    """Gibt Broker-Zugangsdaten + Import-Richtung zurück.

    B7-5c: `enabled` ist die **Import-Richtung** („Daten über MQTT empfangen"),
    nicht mehr ein vermengter Verbindungs-Schalter — und kommt aus `import_aktiviert`,
    damit die Default-Regel (HA vorhanden → Import aus) hier genauso gilt wie in
    Engine und Fläche. Die Zugangsdaten sind richtungs-neutral: der Export nutzt
    sie auch, wenn der Import aus ist.
    """
    from backend.services.mqtt_broker_settings import import_aktiviert

    from backend.models.settings import Settings as SettingsModel
    result = await db.execute(
        select(SettingsModel).where(SettingsModel.key == MQTT_SETTINGS_KEY)
    )
    setting = result.scalar_one_or_none()
    enabled = await import_aktiviert(db)
    if not setting or not setting.value:
        return {
            "enabled": enabled,
            "host": settings.mqtt_host,
            "port": settings.mqtt_port,
            "username": settings.mqtt_username,
            "password": "***" if settings.mqtt_password else "",
            "quelle": "env",
        }
    val = setting.value
    # N-577: Ein Leerstring im DB-Block heißt „nicht gesetzt" — Start und Export
    # nehmen dann das ENV-Passwort (`resolve_broker_config`). Der Platzhalter
    # folgt derselben Kaskade, sonst zeigt das Formular ein leeres Feld, obwohl
    # ein Passwort wirkt, und „Verbindung testen" schickt keins.
    from backend.services.mqtt_broker_settings import resolve_broker_config
    passwort_wirkt = bool((await resolve_broker_config(db)).password)
    return {
        "enabled": enabled,
        "host": val.get("host", "localhost"),
        "port": val.get("port", 1883),
        "username": val.get("username", ""),
        "password": "***" if passwort_wirkt else "",
        "quelle": "db",
    }


async def _clear_retained_messages(
    host: str, port: int,
    username: Optional[str], password: Optional[str],
    topics: list[str],
) -> int:
    """Löscht Retained Messages am Broker (leere Payload mit Retain-Flag)."""
    try:
        import aiomqtt
    except ImportError:
        return 0

    try:
        async with aiomqtt.Client(
            hostname=host, port=port,
            username=username, password=password,
        ) as client:
            for topic in topics:
                await client.publish(topic, payload=b"", retain=True)
            return len(topics)
    except Exception as e:
        logger.warning("MQTT-Inbound: Retained Messages löschen fehlgeschlagen: %s", e)
        return 0


async def _publish_initial_values(
    host: str, port: int,
    username: Optional[str], password: Optional[str],
    topics: list[str],
) -> int:
    """Publisht Initialwert 0 auf alle Topics (retained), damit sie am Broker sichtbar sind."""
    try:
        import aiomqtt
    except ImportError:
        return 0

    try:
        async with aiomqtt.Client(
            hostname=host, port=port,
            username=username, password=password,
        ) as client:
            for topic in topics:
                await client.publish(topic, payload="0", retain=True)
            return len(topics)
    except Exception as e:
        logger.warning("MQTT-Inbound: Initialwerte publish fehlgeschlagen: %s", e)
        return 0


@router.post("/mqtt/settings")
async def save_mqtt_settings(
    config: dict,
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Speichert MQTT-Inbound-Einstellungen in der DB und (re)startet den Subscriber."""
    from backend.models.settings import Settings as SettingsModel
    from sqlalchemy.orm.attributes import flag_modified

    host = config.get("host", "").strip()
    try:
        port = int(config.get("port", 1883))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Port muss eine Zahl sein")
    username = config.get("username", "").strip()
    password = config.get("password", "").strip()
    enabled = bool(config.get("enabled", False))

    if enabled and not host:
        raise HTTPException(status_code=400, detail="Host ist erforderlich")
    if port < 1 or port > 65535:
        raise HTTPException(status_code=400, detail="Port muss zwischen 1 und 65535 liegen")

    result = await db.execute(
        select(SettingsModel).where(SettingsModel.key == MQTT_SETTINGS_KEY)
    )
    setting = result.scalar_one_or_none()
    old_password = ""
    if setting and setting.value:
        old_password = setting.value.get("password", "")

    platzhalter = password == "***"
    if platzhalter:
        password = old_password

    new_value = {
        "enabled": enabled,
        "host": host,
        "port": port,
        "username": username,
        "password": password,
    }

    if setting:
        setting.value = new_value
        flag_modified(setting, "value")
    else:
        setting = SettingsModel(key=MQTT_SETTINGS_KEY, value=new_value)
        db.add(setting)

    await db.commit()

    # N-577: In die DB geht nur, was dort schon stand (oben) — ein ENV-Passwort
    # (Add-on-Optionen) wird NICHT in den Block kopiert, sonst wirkten die
    # Add-on-Optionen danach nicht mehr. Für den Sofort-Start löst der
    # Platzhalter aber über dieselbe Kaskade auf wie der Start in
    # `main.py::_load_mqtt_config` (DB → ENV); bis hierher lief der Subscriber
    # in diesem Fall bis zum nächsten Neustart ohne Passwort.
    live_password = password or None
    if platzhalter:
        from backend.services.mqtt_broker_settings import resolve_broker_config
        live_password = (await resolve_broker_config(db)).password

    from backend.services.mqtt_inbound_service import (
        get_mqtt_inbound_service, init_mqtt_inbound_service
    )
    svc = get_mqtt_inbound_service()

    if enabled:
        if svc:
            await svc.stop()
        svc = init_mqtt_inbound_service(
            host=host, port=port,
            username=username or None,
            password=live_password,
        )
        started = await svc.start()

        if started:
            topics_resp = await get_mqtt_topics(db=db, anlage_id=None)
            # ⛔ Ohne Zustandsfelder (HA-Bauform §9, S1-3): ein retained «0» auf dem Modus-Topic hieße
            # «Aus» (Zahlencode 0) — eedc erfände dann für jede Wärmepumpe ohne Publisher einen
            # Betriebsmodus, den Chip, Mitschrift und HA-Export weitertrügen. Bei Zahlen ist «0» ein
            # neutraler Startwert, bei einem Zustand eine Aussage.
            topic_list = [t["topic"] for t in topics_resp.get("topics", []) if not t.get("zustand")]
            if topic_list:
                published = await _publish_initial_values(
                    host, port, username or None, live_password, topic_list,
                )
                logger.info("MQTT-Inbound: %d Topics mit Initialwert published", published)

        return {
            "gespeichert": True,
            "subscriber_gestartet": started,
            "broker": f"{host}:{port}",
        }
    else:
        if svc:
            await svc.stop()
        return {"gespeichert": True, "subscriber_gestartet": False}


@router.get("/mqtt/topics")
async def get_mqtt_topics(
    db: AsyncSession = Depends(get_db),
    anlage_id: Optional[int] = Query(None, description="Filter auf eine Anlage"),
):
    """Generiert die vollständige Topic-Liste mit konkreten Anlage- und Investitions-IDs."""
    from backend.services.mqtt_topic_registry import build_expected_topics

    if anlage_id is not None:
        anlagen = (await db.execute(
            select(Anlage).where(Anlage.id == anlage_id)
        )).scalars().all()
    else:
        anlagen = (await db.execute(select(Anlage))).scalars().all()
    if not anlagen:
        return {"topics": []}

    topics = []
    for anlage in anlagen:
        aname = anlage.anlagenname or f"Anlage {anlage.id}"
        for entry in await build_expected_topics(db, anlage):
            if entry.get("nur_manuell"):
                # Nicht zuordenbar ⇒ auch kein Topic, auf das jemand publizieren
                # soll: der Wert würde von keinem Konsumenten aufgesammelt.
                # (Zustandsfelder standen bis HA-Bauform §9 ebenfalls hier — der
                # Inbound-Parser war `float(payload)`; seit S1-3 hält er ihren
                # rohen String, und das Modus-Topic gehört in die Liste.)
                continue
            if entry.get("ohne_leser"):
                # N-780: angenommen, aber von keinem Leser verarbeitet — kein Topic, auf das jemand publizieren soll.
                continue
            # Endpoint-Konvention: energy-Topics führen typ="energy",
            # live-Topics behalten "basis" oder den Investitions-Typ.
            api_typ = "energy" if entry["kategorie"] == "energy" else entry["typ"]
            topics.append({
                "topic": entry["topic"],
                "label": entry["label"],
                "beschreibung": entry.get("beschreibung"),
                "anlage": aname,
                "typ": api_typ,
                # HA-Bauform §9 (S1-3): Zustand statt Zahl — der Initialwert «0» beim Speichern
                # der Einstellungen gilt nur Zahlen-Topics (s. `save_mqtt_settings`).
                "zustand": bool(entry.get("zustand")),
            })

    return {"topics": topics}


@router.post("/mqtt/test")
async def test_mqtt_connection(
    config: dict,
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Testet die MQTT-Verbindung ohne zu speichern."""
    try:
        import aiomqtt
    except ImportError:
        return {"connected": False, "error": "aiomqtt nicht installiert"}

    host = config.get("host", "").strip()
    try:
        port = int(config.get("port", 1883))
    except (ValueError, TypeError):
        return {"connected": False, "error": "Ungültiger Port"}
    username = config.get("username", "").strip() or None
    password = config.get("password", "").strip() or None

    if password == "***":
        # N-577: „***" ist der Platzhalter aus GET /mqtt/settings für ein
        # GESPEICHERTES Passwort (DB-Broker-Block, ohne Eintrag ENV). Aufgelöst
        # wird es über dieselbe Kaskade, mit der `main.py::_load_mqtt_config` den
        # Import beim Start verbindet — der Test prüft damit genau das, was
        # später läuft. Bis hierher kam es aus der laufenden Inbound-Instanz:
        # bei ausgeschaltetem Import gibt es keine, und „***" ging als echtes
        # Passwort an den Broker („Not authorized", #415).
        from backend.services.mqtt_broker_settings import resolve_broker_config
        password = (await resolve_broker_config(db)).password

    if not host:
        return {"connected": False, "error": "Host ist erforderlich"}

    try:
        async with aiomqtt.Client(
            hostname=host, port=port,
            username=username, password=password,
        ) as client:
            return {
                "connected": True,
                "broker": f"{host}:{port}",
                "message": "Verbindung erfolgreich",
            }
    except Exception as e:
        return {
            "connected": False,
            "broker": f"{host}:{port}",
            "error": str(e),
        }
