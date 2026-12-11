"""
EEDC - Energie Effizienz Data Center
FastAPI Backend Application

Standalone PV-Analyse mit optionaler Home Assistant Integration.
HA-spezifische Features (MQTT, Sensor-Mapping, HA-Statistik) werden
nur geladen wenn SUPERVISOR_TOKEN gesetzt ist.
"""

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)


class HealthCheckFilter(logging.Filter):
    """Unterdrückt Health-Check-Logeinträge (HA Supervisor pollt alle paar Sekunden)."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        return "/api/health" not in message


logging.getLogger("uvicorn.access").addFilter(HealthCheckFilter())

# Root-Logger konfigurieren damit application-level Logging sichtbar ist.
# Uvicorn konfiguriert nur seine eigenen Logger; ohne basicConfig gehen
# alle logger.info/debug() Aufrufe der App ins Leere.
from backend.core.config import settings as _boot_settings

_log_level = getattr(logging, _boot_settings.log_level.upper(), logging.INFO)
logging.basicConfig(
    level=_log_level,
    format="%(levelname)s:     %(name)s - %(message)s",
    force=True,
)

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from sqlalchemy import select, func
from backend.core.config import (
    settings,
    APP_VERSION,
    APP_NAME,
    APP_FULL_NAME,
    HA_INTEGRATION_AVAILABLE,
)
from backend.core.database import init_db, get_session
from backend.api.routes import (
    anlagen,
    monatsdaten,
    investitionen,
    strompreise,
    import_export,
    pvgis,
    cockpit,
    wetter,
    aussichten,
    prognosen,
    aussicht_heute,
    solar_prognose,
    monatsabschluss,
    community,
    data_import,
    connector,
    cloud_import,
    custom_import,
    system_logs,
    daten_checker,
    diagnostics,
    aktueller_monat,
    monat_teilen,
    live_dashboard,
    live_mqtt_inbound,
    live_wetter,
    energie_profil,
    mqtt_gateway,
    mqtt_presets,
    infothek,
    dokumentation,
    korrekturprofil,
    repair,
    zaehlerstaende,
    ha_remote,
    datenquellen,
    datenquellen_themen,
    sensorwechsel,
    sperre,
)
from backend.core.log_buffer import setup_log_buffer
from backend.core.laufzeit import merke_start
from backend.core.schwere_abrufe import SchwereAbrufeNacheinander
from backend.core.vorhalten import Vorhalten, anmelden as _vorhalten_anmelden, automatischer_kontext
from backend.services.diagnose_paket.ablage import raeume_beim_start as raeume_diagnose_ablage
from backend.services.vollbackup.ablage import raeume_beim_start as raeume_vollbackup_ablage
from backend.models.anlage import Anlage
from backend.models.monatsdaten import Monatsdaten
from backend.core.berechnungen import PV_ERZEUGER_TYPEN
from backend.models.investition import Investition, InvestitionMonatsdaten
from backend.models.strompreis import Strompreis
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.services.scheduler import start_scheduler, stop_scheduler, get_scheduler

# MQTT-Export: B7-5 — kein HA/Supervisor nötig (gemeinsamer DB-Broker), darum
# unbedingt importieren; der Router wird auch im Standalone gemountet.
from backend.api.routes import ha_export

# HA-Langzeitstatistik: N-237 — braucht **kein** Supervisor-Token. Der Dienst
# darunter liest per Recorder-DB **oder** WebSocket und prüft seine
# Erreichbarkeit an jedem Endpunkt selbst; jeder Endpunkt antwortet ohne
# Verbindung mit einer klaren Meldung statt mit einem Fehler. Bis 2026-08-11
# hing der Router am Supervisor — der Statistik-Import war damit für jeden
# Token-Betrieb unerreichbar, obwohl Cockpit und Monatsabschluss dieselben
# Werte lesen.
from backend.api.routes import ha_statistics
# Die Energy-Dashboard-Vorschläge (#197) hängen ebenso an der VERBINDUNG
# (Paeckchen Triage 3.11.2026, Bauform wie N-237): `/suggest` liest im Add-on die
# Supervisor-Datei und im Standalone mit Remote-HA die Prefs per WebSocket (D2),
# ohne Verbindung antwortet es `available=False`. Bis dahin hing der Router am
# Supervisor — der Setup-Wizard bekam im Standalone den SPA-Fallback (HTML) und
# blieb bei «Vorschläge werden geladen …» stehen.
from backend.api.routes import sensor_mapping

# Supervisor-gebundene Imports (Add-on-API — ohne Supervisor gibt es sie nicht)
if HA_INTEGRATION_AVAILABLE:
    from backend.api.routes import ha_integration


async def _load_mqtt_config() -> dict | None:
    """Lädt die MQTT-Inbound-Config, falls die **Import-Richtung** aktiv ist.

    B7-5c: Vorher entschied hier eine eigene Kopie der DB→ENV-Logik, ob der
    Subscriber startet. Das driftete gegen die Datenquellen-Fläche, sobald die
    Default-Regel greift (HA vorhanden → Import aus): die Fläche hätte MQTT-
    Quellen ausgeblendet, während der Subscriber weiterlief — „Import aus" wäre
    eine Lüge gewesen. Jetzt entscheiden beide über `import_aktiviert`, und die
    Zugangsdaten kommen aus `resolve_broker_config` (Override → DB → ENV).
    """
    try:
        from backend.services.mqtt_broker_settings import (
            import_aktiviert,
            resolve_broker_config,
        )

        async with get_session() as session:
            if not await import_aktiviert(session):
                return None
            cfg = await resolve_broker_config(session)
    except Exception:
        return None

    if not cfg.host:
        return None
    return {
        "enabled": True,
        "host": cfg.host,
        "port": cfg.port,
        "username": cfg.username or "",
        "password": cfg.password or "",
    }


async def _start_pin_ruecksetzung() -> None:
    """Start-Phase 1 (nach der Datenbank): Rückweg für eine vergessene Einstellungs-PIN."""
    # Rückweg für eine vergessene Einstellungs-PIN — verlangt Zugriff auf die Maschine
    # (Add-on-Option bzw. Umgebungsvariable), nicht auf eine öffentliche Adresse.
    try:
        from backend.core.database import async_session_maker
        from backend.core.sperre import pruefe_ruecksetzung

        async with async_session_maker() as _session:
            await pruefe_ruecksetzung(_session)
    except Exception as e:
        logger.debug(f"PIN-Rücksetzung nicht prüfbar: {e}")


async def _start_ha_verbindung() -> None:
    """Start-Phase 2: HA-Verbindung für die Langzeitstatistik übernehmen."""
    # Die HA-Langzeitstatistik liest ohne Recorder-Zugang über die WebSocket-API.
    # Der Service ist synchron und kann die Verbindung nicht selbst nachschlagen
    # — ohne diesen Aufruf bliebe der Weg bis zum ersten Speichern der
    # HA-Verbindung ungenutzt.
    try:
        from backend.core.database import async_session_maker
        from backend.services.ha_connection import aktualisiere_ha_verbindung

        async with async_session_maker() as _session:
            if await aktualisiere_ha_verbindung(_session):
                print("HA-Verbindung für die Langzeitstatistik übernommen.")
    except Exception as e:
        logger.debug(f"HA-Verbindung für Statistik nicht ermittelbar: {e}")


async def _start_cache_warmup() -> bool:
    """Start-Phase 3: Wetter-Cache L2 → L1. Gibt zurück, ob der Cache kalt geblieben ist."""
    # L2-Cache → L1-Cache Warmup (sofort, bevor irgendein Request kommt)
    _cache_cold = True
    try:
        from backend.services.wetter.cache import warmup_l1_from_l2
        import backend.services.wetter.cache as _wc

        _wc._loop_running = True
        count = await warmup_l1_from_l2()
        if count > 0:
            print(f"Cache-Warmup: {count} Einträge aus L2 geladen.")
            _cache_cold = False
    except Exception as e:
        logger.debug(f"Cache-Warmup fehlgeschlagen: {e}")
    return _cache_cold


def _start_scheduler_und_prefetch(_cache_cold: bool, _disable_scheduler: bool) -> bool:
    """Start-Phase 4: Sofort-Prefetch, Scheduler und die Startläufe, die nicht am Scheduler hängen. Gibt zurück, ob der
    Scheduler läuft (Start-Phase 7, Vorhalten)."""
    _scheduler_laeuft = False
    # Kein L2-Inhalt → Prefetch sofort im Hintergrund starten
    # Damit ist der Cache warm bevor der erste User die Seite lädt.
    if _cache_cold and not _disable_scheduler:
        try:
            from backend.services.prefetch_service import prefetch_all_prognosen

            asyncio.create_task(prefetch_all_prognosen(skip_jitter=True), context=automatischer_kontext())
            print("Cache kalt — Sofort-Prefetch gestartet.")
        except Exception as e:
            logger.debug(f"Sofort-Prefetch fehlgeschlagen: {e}")

    # Scheduler starten (im statischen Demo-Modus bewusst übersprungen)
    if _disable_scheduler:
        print("Scheduler deaktiviert (EEDC_DISABLE_SCHEDULER=true) — statische Demo.")
    elif start_scheduler():
        _scheduler_laeuft = True
        print("Scheduler gestartet.")
        # Snapshot-Recovery für Restart-Edge-Case (verpasste :05/:55-Jobs)
        try:
            from backend.services.scheduler import sensor_snapshot_startup_recovery

            asyncio.create_task(sensor_snapshot_startup_recovery(), context=automatischer_kontext())
        except Exception as e:
            logger.debug(f"Snapshot-Recovery konnte nicht gestartet werden: {e}")
    else:
        print(
            "Scheduler konnte nicht gestartet werden (APScheduler nicht installiert?)."
        )

    # #387 Schritt 3: einmaliges Nachsenden des Gemeinschaftsdatensatzes.
    # Mit v4.0.22 gehen der PVGIS-Maßstab, die CO₂-Zahl und der gemessene
    # Eigenverbrauch erstmals mit; der Community-Server stellt seine Rangliste
    # am 01.09.2026 darauf um. Ohne diesen Lauf käme der Maßstab erst mit dem
    # jeweils nächsten Monatsabschluss an — bei wem der Mitte September liegt,
    # zu spät. Nur Anlagen mit `community_auto_share`, nur einmal je
    # Schema-Stand, Fehler sind folgenlos (der nächste Start versucht es erneut).
    #
    # ⚠ **Bewusst NICHT im Scheduler-Zweig.** Der erste Entwurf hing im
    # `elif start_scheduler()`-Block — dann hätte eine Installation ohne
    # APScheduler nie nachgesendet, obwohl das Nachsenden mit dem Scheduler
    # nichts zu tun hat. Der Demo-Modus ist die einzige Ausnahme: dort wird
    # bewusst gar nichts nach außen geschickt.
    if not _disable_scheduler:
        try:
            from backend.services.community_nachsenden import (
                fuehre_nachsende_lauf_aus,
            )
            from backend.core.database import async_session_maker as _sm

            async def _nachsenden() -> None:
                await asyncio.sleep(60)  # dem Start nicht in die Quere kommen
                async with _sm() as _s:
                    ergebnis = await fuehre_nachsende_lauf_aus(_s)
                if ergebnis.get("gesendet"):
                    print(
                        f"Community: {ergebnis['gesendet']} Datensatz/Datensätze "
                        "mit dem neuen Maßstab nachgesendet."
                    )

            asyncio.create_task(_nachsenden(), context=automatischer_kontext())
        except Exception as e:
            logger.debug(f"Community-Nachsendung nicht gestartet: {e}")

    # Kraftstoffpreis-Startlauf (Discussion #394): holt einen verpassten
    # 06:00-Lauf nach. Aus demselben Grund wie das Nachsenden darüber NICHT im
    # `elif start_scheduler()`-Zweig — ohne APScheduler gibt es gar keinen
    # Cron, dann ist dieser Lauf der einzige Weg, wie ein importierter oder
    # frisch angelegter Monat je seinen Marktpreis bekommt.
    if not _disable_scheduler:
        try:
            from backend.services.scheduler import kraftstoffpreis_startup_recovery

            asyncio.create_task(kraftstoffpreis_startup_recovery(), context=automatischer_kontext())
        except Exception as e:
            logger.debug(f"Kraftstoffpreis-Startlauf nicht gestartet: {e}")

    # HA-Bauform E2: Kanalstatistik aus HAs Langzeitstatistik nachfüllen — einmal je Anlage (Marke
    # `kanal_nachfuellung`), als Hintergrund-Aufgabe: blockiert weder den Start noch den Stundenlauf
    # (kurze Schreib-Transaktionen je Block, HA-Abrufe außerhalb). Nicht im Scheduler-Zweig, aus
    # demselben Grund wie der Kraftstoffpreis-Startlauf darüber; im Demo-Modus nicht.
    if not _disable_scheduler:
        try:
            from backend.services.kanal.nachfuellen import nachfuellen_nach_dem_start

            asyncio.create_task(nachfuellen_nach_dem_start(), context=automatischer_kontext())
        except Exception as e:
            logger.debug(f"Kanal-Nachfüllen nicht gestartet: {e}")
        # Sensorwechsel S3: ein unterbrochener Korrektur-Lauf (Tage neu bilden) setzt beim nächsten Tag fort.
        try:
            from backend.services.zuordnung_wechsel.korrektur_lauf import fortsetzen_nach_dem_start

            # Bewusst ohne `automatischer_kontext`: der Lauf hat der Anwender gestartet (Vorhalten A3 — verwirft).
            asyncio.create_task(fortsetzen_nach_dem_start())
        except Exception as e:
            logger.debug(f"Korrektur-Läufe nicht fortgesetzt: {e}")
        # MQTT-Sensoren gelöschter Anlagen: einmal 180 s nach dem Start erkennen (sonst erst nachts um 06:33).
        try:
            from backend.services.mqtt_export_reste import mqtt_reste_nach_dem_start

            asyncio.create_task(mqtt_reste_nach_dem_start(), context=automatischer_kontext())
        except Exception as e:
            logger.debug(f"MQTT-Reste-Startlauf nicht gestartet: {e}")
    return _scheduler_laeuft


async def _start_mqtt_gateway(host, port, mqtt_cfg: dict) -> None:
    """Teil von Start-Phase 5: MQTT-Gateway (gleicher Broker wie der Inbound)."""
    # MQTT-Gateway starten (nutzt gleichen Broker)
    try:
        from backend.services.mqtt_gateway_service import (
            init_mqtt_gateway_service,
            GatewayMapping,
        )
        from backend.models.mqtt_gateway_mapping import MqttGatewayMapping

        gateway = init_mqtt_gateway_service(
            host=host,
            port=port,
            username=mqtt_cfg.get("username") or None,
            password=mqtt_cfg.get("password") or None,
        )
        # Aktive Mappings aus DB laden
        async with get_session() as session:
            result = await session.execute(
                select(MqttGatewayMapping).where(
                    MqttGatewayMapping.aktiv == True
                )
            )
            db_mappings = result.scalars().all()
            if db_mappings:
                gw_mappings = [
                    GatewayMapping(
                        id=m.id,
                        anlage_id=m.anlage_id,
                        quell_topic=m.quell_topic,
                        ziel_key=m.ziel_key,
                        payload_typ=m.payload_typ or "plain",
                        json_pfad=m.json_pfad,
                        array_index=m.array_index,
                        faktor=m.faktor if m.faktor is not None else 1.0,
                        offset=m.offset if m.offset is not None else 0.0,
                        invertieren=bool(m.invertieren),
                    )
                    for m in db_mappings
                ]
                gateway.load_mappings(gw_mappings)
                if await gateway.start():
                    print(
                        f"  MQTT-Gateway: aktiv ({len(gw_mappings)} Mappings)"
                    )
                else:
                    print("  MQTT-Gateway: konnte nicht gestartet werden")
            else:
                print("  MQTT-Gateway: keine Mappings konfiguriert")
    except Exception as e:
        logger.warning("MQTT-Gateway: Fehler beim Starten: %s", e)


async def _start_connector_bridge(host, port, mqtt_cfg: dict) -> None:
    """Teil von Start-Phase 5: Connector → MQTT Bridge."""
    # Connector → MQTT Bridge starten (pollt Geräte-Connectoren, publisht auf MQTT)
    try:
        from backend.services.connector_mqtt_bridge import (
            init_connector_mqtt_bridge,
            build_targets_from_db,
        )

        bridge = init_connector_mqtt_bridge(
            mqtt_host=host,
            mqtt_port=port,
            mqtt_username=mqtt_cfg.get("username") or None,
            mqtt_password=mqtt_cfg.get("password") or None,
        )
        # Anlagen mit Connector-Config aus DB laden (inkl. field_inv_map)
        async with get_session() as session:
            targets = await build_targets_from_db(session)
        if targets:
            bridge.load_targets(targets)
            if await bridge.start():
                print(f"  Connector-Bridge: aktiv ({len(targets)} Geräte)")
            else:
                print("  Connector-Bridge: konnte nicht gestartet werden")
        else:
            print("  Connector-Bridge: keine Connectors konfiguriert")
    except Exception as e:
        logger.warning("Connector-Bridge: Fehler beim Starten: %s", e)


def _start_mqtt_snapshots() -> None:
    """Teil von Start-Phase 5: Snapshot-Jobs und der initiale Energy-Snapshot (nur bei laufendem Inbound)."""
    # Snapshot-Jobs erst jetzt registrieren — ohne MQTT würden sie alle
    # 5 Min leer laufen und die System-Logs zumüllen (#322). Erfasst auch
    # Gateway/Connector-Bridge, die unten in diesem Block hängen.
    try:
        from backend.services.scheduler import enable_mqtt_snapshot_jobs

        enable_mqtt_snapshot_jobs()
    except Exception as e:
        logger.debug(f"MQTT-Snapshot-Jobs konnten nicht aktiviert werden: {e}")

    # Initialer Energy-Snapshot nach kurzem Delay (Cache braucht erste Nachrichten)
    async def _initial_snapshot():
        import asyncio

        await asyncio.sleep(10)
        try:
            from backend.services.mqtt_energy_history_service import (
                snapshot_energy_cache,
            )

            count = await snapshot_energy_cache()
            if count > 0:
                logger.info(
                    f"MQTT Energy: Initialer Snapshot ({count} Einträge)"
                )
        except Exception as e:
            logger.debug(f"Initialer MQTT Energy Snapshot fehlgeschlagen: {e}")

    asyncio.create_task(_initial_snapshot(), context=automatischer_kontext())


async def _start_mqtt():
    """Start-Phase 5: MQTT-Inbound, danach Gateway und Connector-Bridge. Gibt den Inbound-Dienst zurück (oder None)."""
    # MQTT-Inbound starten (DB-Settings haben Vorrang vor Env-Vars)
    mqtt_inbound = None
    mqtt_cfg = await _load_mqtt_config()
    if not (mqtt_cfg and mqtt_cfg.get("enabled")):
        return mqtt_inbound
    from backend.services.mqtt_inbound_service import init_mqtt_inbound_service

    host = mqtt_cfg["host"]
    port = mqtt_cfg["port"]
    mqtt_inbound = init_mqtt_inbound_service(
        host=host,
        port=port,
        username=mqtt_cfg.get("username") or None,
        password=mqtt_cfg.get("password") or None,
    )
    if await mqtt_inbound.start():
        print(f"  MQTT-Inbound: aktiv ({host}:{port})")
        _start_mqtt_snapshots()
        await _start_mqtt_gateway(host, port, mqtt_cfg)
        await _start_connector_bridge(host, port, mqtt_cfg)
    else:
        print("  MQTT-Inbound: konnte nicht gestartet werden")
    return mqtt_inbound


def _start_initial_prefetch(_disable_scheduler: bool) -> None:
    """Start-Phase 6 (nach MQTT): der verzögerte Prognose-Prefetch."""
    # Initialer Prognose-Prefetch nach kurzem Delay (DB + Scheduler müssen bereit
    # sein). Im statischen Demo-Modus übersprungen — der Prefetch holt externe
    # Wetterdaten UND persistiert eine HEUTE-Tageszeile (Default-Monat-Drift).
    async def _initial_prefetch():
        await asyncio.sleep(30)
        try:
            from backend.services.prefetch_service import prefetch_all_prognosen

            results = await prefetch_all_prognosen()
            ok = sum(1 for r in results.values() if r.get("status") == "ok")
            if ok > 0:
                logger.info(f"Initialer Prognose-Prefetch: {ok}/{len(results)} Anlagen")
        except Exception as e:
            logger.debug(f"Initialer Prognose-Prefetch fehlgeschlagen: {e}")

    if not _disable_scheduler:
        asyncio.create_task(_initial_prefetch(), context=automatischer_kontext())


def _start_vorhalten(_scheduler_laeuft: bool) -> None:
    """Start-Phase 7 (Ladezeiten Stufe 2): mit Scheduler füllt ein Lauf die vorgehaltenen Antworten (Reihenfolge Monat,
    Jahr, übrige Sichten, Daten-Checker); ohne Scheduler legen nur Besuche ab (``core/vorhalten.py``)."""
    try:
        from backend.services.vorhalten_fuellen import starte, vorhalten_start_lauf

        if starte(app, _scheduler_laeuft):
            asyncio.create_task(vorhalten_start_lauf())
    except Exception as e:
        logger.debug(f"Vorhalten nicht gestartet: {e}")


async def _shutdown(mqtt_inbound) -> None:
    """Stop-Phase: MQTT-Inbound, Gateway, Bridge — erst danach der Scheduler (Reihenfolge ist Vertrag)."""
    if mqtt_inbound:
        await mqtt_inbound.stop()
    # Gateway + Bridge stoppen
    try:
        from backend.services.mqtt_gateway_service import get_mqtt_gateway_service

        gw = get_mqtt_gateway_service()
        if gw:
            await gw.stop()
    except Exception:
        pass
    try:
        from backend.services.connector_mqtt_bridge import get_connector_mqtt_bridge

        br = get_connector_mqtt_bridge()
        if br:
            await br.stop()
    except Exception:
        pass
    stop_scheduler()
    print("EEDC Backend wird beendet...")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifecycle Management für die FastAPI App.

    Beim Start:
    - Datenbank initialisieren (Tabellen erstellen falls nicht vorhanden)
    - Scheduler starten (Cron-Jobs für Monatswechsel etc.)

    Beim Shutdown:
    - Scheduler stoppen
    - Ressourcen freigeben

    Form (RF-41, 3.11.2026): eine Aufrufliste der Start-Phasen `_start_*` und der Stop-Phase `_shutdown`
    in der Reihenfolge des früheren Rumpfs — **Reihenfolge ist Vertrag** (Scheduler erst nach der Datenbank;
    MQTT-Snapshot-Jobs erst nach dem Scheduler; MQTT-Dienste stoppen vor dem Scheduler). Jede Phase behält ihr
    eigenes `try/except` und ihre Ausgabezeilen wortgleich; Gate `tests/test_lifespan_start_stop.py`.
    """
    # Startup
    print("EEDC Backend startet...")
    setup_log_buffer()
    merke_start()
    raeume_diagnose_ablage()
    raeume_vollbackup_ablage()     # auch ohne Schalter: Reste eines Laufs mit Schalter (Vollbackup, Nachmessung S1 Nr. 4)
    await init_db()
    print("Datenbank initialisiert.")

    await _start_pin_ruecksetzung()
    await _start_ha_verbindung()
    _cache_cold = await _start_cache_warmup()

    # Statische Demo-/Showcase-Deployments (z. B. Tester-Server) brauchen weder
    # Scheduler noch externe Prefetches: keine Hintergrund-Snapshots (→ kein
    # Default-Monat-Drift bei festen Daten), keine Wetter/Preis-API-Calls.
    _disable_scheduler = os.environ.get("EEDC_DISABLE_SCHEDULER", "").lower() == "true"

    _scheduler_laeuft = _start_scheduler_und_prefetch(_cache_cold, _disable_scheduler)
    mqtt_inbound = await _start_mqtt()
    _start_initial_prefetch(_disable_scheduler)
    _start_vorhalten(_scheduler_laeuft)

    yield

    # Shutdown
    await _shutdown(mqtt_inbound)


# FastAPI App erstellen
# docs_url=None und eigene Route für Swagger UI, da Standard-URLs im HA Ingress-Modus
# nicht funktionieren (absolute Pfade werden falsch aufgelöst)
app = FastAPI(
    title=f"{APP_NAME.upper()} API",
    description=f"{APP_FULL_NAME} - API für PV-Anlagen Auswertung",
    version=APP_VERSION,
    lifespan=lifespan,
    docs_url=None,  # Deaktiviert - eigene Route unten
    redoc_url=None,  # Deaktiviert - eigene Route unten
    openapi_url="/api/openapi.json",
    root_path_in_servers=False,
)

# CORS: alle Origins, ohne Credentials. Keine Oberfläche von eedc braucht das (gemessen
# 14.10.2026): im HA-Add-on erreicht der Browser eedc nur über Ingress (gleiche Origin wie HA,
# eedc-card ebenso), im Standalone-Betrieb liefert das Backend das Frontend selbst, und der
# Vite-Dev-Server proxyt /api nach 8099. Die Freigabe erlaubt einer fremden Seite im Browser
# eines Anwenders, Antworten der API zu LESEN — ohne Cookies und Auth-Header
# (allow_credentials=False); Anfragen senden kann sie ohnehin. Bleibt, weil Dritt-Werkzeuge
# (eigene Dashboards gegen den freigegebenen Port 8099) darauf aufsetzen können; wer das im
# Standalone-Betrieb nicht will, stellt eedc hinter einen Reverse-Proxy mit Login (SECURITY.md).
#: Eine Stelle für die CORS-Einstellung — die Ablage der vorgehaltenen Antworten (``core/vorhalten.py``) setzt mit ihr die
#: CORS-Köpfe einer Antwort aus der Ablage genau wie für eine frisch gerechnete.
CORS_EINSTELLUNG = dict(allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(CORSMiddleware, **CORS_EINSTELLUNG)


# =============================================================================
# Einstellungs-Sperre (optional, standardmäßig aus)
# =============================================================================

# Die Sperre greift über die **Methode**, nicht über eine Liste von Routen. Das ist
# Absicht: Eine gepflegte Liste veraltet in dem Moment, in dem jemand eine Route
# hinzufügt und sie nicht einträgt — und eine Sperre mit einem Loch ist schlechter als
# keine. Über die Methode ist jede neue schreibende Route automatisch erfasst.
#
# Ausgenommen sind genau zwei Pfade: das Entsperren selbst (sonst käme niemand mehr
# herein) und das Sperren. Das Setzen/Ändern/Entfernen der PIN läuft bewusst durch die
# Sperre — siehe ``api/routes/sperre.py``.
#
# Ausdrücklich NICHT erfasst, und das ist eine Entscheidung, kein Übersehen:
# MQTT-Inbound, Scheduler-Jobs und Connector-Abrufe schreiben ohne HTTP-Anfrage. Sie
# sind Datenquellen, keine Menschen, die Einstellungen verstellen; sie zu sperren würde
# die Datenerfassung anhalten, ohne irgendjemanden zu schützen. Der REST-Export auf
# Port 8099 ist lesend und damit ohnehin unberührt.
SPERRE_METHODEN = frozenset({"POST", "PUT", "PATCH", "DELETE"})
SPERRE_AUSNAHMEN = frozenset({"/api/sperre/entsperren", "/api/sperre/sperren"})
# Lesend gesperrt nur, was eine Datei mit Zugangsdaten herausgibt (Vollbackup) — die Liste steht in ``core/sperre.py``.
from backend.core.sperre import LESEND_GESPERRT as SPERRE_LESEND  # noqa: E402


@app.middleware("http")
async def einstellungs_sperre(request: Request, call_next):
    """Weist schreibende Aufrufe ab, solange die Sitzung nicht entsperrt ist."""
    if (
        (request.method not in SPERRE_METHODEN and request.url.path not in SPERRE_LESEND)
        or not request.url.path.startswith("/api/")
        or request.url.path in SPERRE_AUSNAHMEN
    ):
        return await call_next(request)

    from backend.core import sperre as sperre_core
    from backend.core.database import async_session_maker

    async with async_session_maker() as db:
        if not await sperre_core.ist_gesetzt(db):
            return await call_next(request)
        if await sperre_core.nachweis_gueltig(
            db, request.headers.get(sperre_core.HEADER)
        ):
            return await call_next(request)

    # 423 statt 403: Ein 403 hat in dieser Anwendung andere Ursachen (fremde Anlage,
    # nicht verfügbare Integration). Der Client soll den Entsperr-Dialog nur bei
    # genau diesem Fall öffnen und nicht bei jedem verweigerten Aufruf.
    return JSONResponse(
        status_code=status.HTTP_423_LOCKED,
        content={
            "detail": "Einstellungen sind gesperrt. Bitte mit der PIN entsperren.",
            "sperre": True,
        },
    )


# =============================================================================
# Lade-Kontext der Kanal-Leser je lesender Anfrage (HA-Bauform E4f)
# =============================================================================


@app.middleware("http")
async def kanal_lade_kontext(request: Request, call_next):
    """Jede GET-Anfrage bekommt EINEN Lade-Kontext der Kanal-Leser (``services/kanal/lade_kontext.py``): Randstände,
    Stammdaten und Quellenwahl je Gruppe werden in ihr einmal gelesen, nicht je Fakten-Aufruf. Schreibende Methoden
    bekommen ihn nicht; er überdauert die Anfrage nie."""
    if request.method != "GET":
        return await call_next(request)
    from backend.services.kanal.lade_kontext import lese_anfrage

    with lese_anfrage():
        return await call_next(request)


# Schwere Lese-Abrufe nacheinander (Ladezeiten Stufe 1, L3): gleichzeitig kosten sie das 1,2- bis 3,6-Fache an CPU.
# Liste und Begründung in ``core/schwere_abrufe.py``; leichte und schreibende Abrufe laufen unverändert sofort.
app.add_middleware(SchwereAbrufeNacheinander)

# Schwere Antworten vorhalten (Ladezeiten Stufe 2): äußerste Schicht, vor der Reihe — ein Treffer wartet nie in ihr. Ablage,
# Klassen, Verwerfen und Sitzungs-Haken in ``core/vorhalten.py``, Füll-Lauf in ``services/vorhalten_fuellen.py``.
app.add_middleware(Vorhalten, cors=CORS_EINSTELLUNG)
_vorhalten_anmelden()


# =============================================================================
# API Routes - Core (immer verfügbar)
# =============================================================================

app.include_router(anlagen.router, prefix="/api/anlagen", tags=["Anlagen"])
app.include_router(monatsdaten.router, prefix="/api/monatsdaten", tags=["Monatsdaten"])
app.include_router(
    investitionen.router, prefix="/api/investitionen", tags=["Investitionen"]
)
app.include_router(strompreise.router, prefix="/api/strompreise", tags=["Strompreise"])
app.include_router(import_export.router, prefix="/api/import", tags=["Import/Export"])
app.include_router(pvgis.router, prefix="/api/pvgis", tags=["PVGIS"])
app.include_router(cockpit.router, prefix="/api/cockpit", tags=["Cockpit"])
app.include_router(wetter.router, prefix="/api/wetter", tags=["Wetter"])
app.include_router(aussichten.router, prefix="/api/aussichten", tags=["Aussichten"])
app.include_router(prognosen.router, prefix="/api/aussichten", tags=["Prognosen"])
# «App: Prognose-Seiten» C3 (K3-9): die Lese-Routen «heute» und «heute/steuern» — ohne Aufrufer bis C4.
app.include_router(aussicht_heute.router, prefix="/api/aussichten", tags=["Prognosen"])
app.include_router(
    solar_prognose.router, prefix="/api/solar-prognose", tags=["Solar-Prognose"]
)
app.include_router(monatsabschluss.router, prefix="/api", tags=["Monatsabschluss"])
app.include_router(community.router, prefix="/api", tags=["Community"])
app.include_router(
    data_import.router, prefix="/api/portal-import", tags=["Portal-Import"]
)
app.include_router(connector.router, prefix="/api/connectors", tags=["Connectors"])
app.include_router(
    cloud_import.router, prefix="/api/cloud-import", tags=["Cloud-Import"]
)
app.include_router(
    custom_import.router, prefix="/api/custom-import", tags=["Custom-Import"]
)
app.include_router(system_logs.router, prefix="/api/system", tags=["System"])
app.include_router(sperre.router, prefix="/api/sperre", tags=["Sperre"])
app.include_router(daten_checker.router, prefix="/api/system", tags=["System"])
app.include_router(diagnostics.router, prefix="/api/diagnostics", tags=["Diagnostics"])
app.include_router(
    aktueller_monat.router, prefix="/api/aktueller-monat", tags=["Aktueller Monat"]
)
app.include_router(monat_teilen.router, prefix="/api/monat-teilen", tags=["Monat teilen"])
app.include_router(live_mqtt_inbound.router, prefix="/api/live", tags=["MQTT Inbound"])
app.include_router(live_wetter.router, prefix="/api/live", tags=["Live Wetter"])
app.include_router(live_dashboard.router, prefix="/api/live", tags=["Live Dashboard"])
app.include_router(mqtt_gateway.router, prefix="/api/live", tags=["MQTT Gateway"])
# HA-Remote-Verbindung — IMMER gemountet (Standalone-Pfad), unabhängig vom
# HA-Supervisor-Gate. Datenquellen-V4 / B4a (§2a). Die Nutzbarmachung ist mit
# P3 gebaut (abgeschlossen 2026-08-28) — hier stand bis dahin „= P3".
app.include_router(ha_remote.router, prefix="/api/ha", tags=["HA Remote"])
# Datenquellen-Zuordnung (feld-zentrische Fläche) — Datenquellen-V4 / B2.
app.include_router(datenquellen.router, prefix="/api/datenquellen", tags=["Datenquellen"])
# Themen-Kacheln (4.2.0, TH-E1): die sechs Themen-Routen am selben Präfix (eigenes Modul).
app.include_router(datenquellen_themen.router, prefix="/api/datenquellen", tags=["Datenquellen"])
# Sensorwechsel mit Grund (Sitzung 3b): «Zähler getauscht» und Fortschritt eines Korrektur-Laufs, am selben Präfix.
app.include_router(sensorwechsel.router, prefix="/api/datenquellen", tags=["Datenquellen"])
app.include_router(
    mqtt_presets.router, prefix="/api/live", tags=["MQTT Gateway Presets"]
)
app.include_router(
    energie_profil.router, prefix="/api/energie-profil", tags=["Energie-Profil"]
)
app.include_router(infothek.router, prefix="/api/infothek", tags=["Infothek"])
app.include_router(
    dokumentation.router, prefix="/api/dokumentation", tags=["Dokumentation"]
)
app.include_router(
    korrekturprofil.router, prefix="/api/korrekturprofil", tags=["Korrekturprofil"]
)
app.include_router(repair.router, prefix="/api/repair", tags=["Reparatur-Werkbank"])
# #377 — Verbrauchszähler (Gas/Wasser/Heizöl): eine Route für alle vier Anzeigen.
app.include_router(
    zaehlerstaende.router, prefix="/api/zaehlerstaende", tags=["Zählerstände"]
)
# Vollbackup (Bauplan 7.12.2026; seit S6 mit Oberfläche immer eingehängt — der Schalter B-8 ist entfallen).
from backend.api.routes import vollbackup as _vollbackup  # noqa: E402
app.include_router(_vollbackup.router, prefix="/api/vollbackup", tags=["Vollbackup"])

# =============================================================================
# API Routes - MQTT-Export (IMMER — auch Standalone)
# =============================================================================
# B7-5 (Datenquellen-V4 §2g): der Export war nur deshalb HA-gegated, weil er seinen
# Broker aus den HA-Add-on-ENV-Variablen zog. Seit er den gemeinsamen Broker aus dem
# DB-Broker-Block nutzt (`services/mqtt_broker_settings`, ENV nur noch Fallback),
# braucht er weder Supervisor noch HA — er publiziert auf einen beliebigen Broker
# (MQTT-Discovery ist HA-Konvention, aber kein HA-Zwang). Verifiziert: das Modul hat
# keinerlei Supervisor-/HA-Client-Abhängigkeit. Ohne diesen Mount wäre das entfernte
# `haOnly` im Frontend eine Lüge — der Block würde rendern, aber jeder Call liefe in
# den SPA-Fallback („Unexpected token '<'").
app.include_router(ha_export.router, prefix="/api", tags=["HA Export"])

# =============================================================================
# API Routes - Home Assistant (nur mit SUPERVISOR_TOKEN)
# =============================================================================

# N-237: die Langzeitstatistik hängt an der VERBINDUNG, nicht am Add-on — der
# Router wird deshalb immer gemountet (s. Import oben).
app.include_router(
    ha_statistics.router, prefix="/api/ha-statistics", tags=["HA Statistics"]
)

# Energy-Dashboard-Vorschläge: immer gemountet, die Route prüft die Verbindung selbst (s. Import oben).
app.include_router(
    sensor_mapping.router, prefix="/api/sensor-mapping", tags=["Sensor Mapping"]
)

if HA_INTEGRATION_AVAILABLE:
    app.include_router(ha_integration.router, prefix="/api/ha", tags=["Home Assistant"])
    print("  HA-Integration: aktiv (SUPERVISOR_TOKEN gesetzt)")
else:
    print("  HA-Integration: nicht verfügbar (Standalone-Modus)")


# =============================================================================
# API Dokumentation (Custom für HA Ingress-Kompatibilität)
# =============================================================================


@app.get("/api/docs", include_in_schema=False)
async def custom_swagger_ui(request: Request):
    """
    Custom Swagger UI mit dynamischer Base-URL.

    Standard FastAPI docs verwenden absolute Pfade für openapi.json,
    was im HA Ingress-Modus nicht funktioniert.
    Diese Version ermittelt die Base-URL dynamisch aus der aktuellen Request-URL,
    sodass "Try it out" auch im HA Ingress korrekt funktioniert.
    """
    return HTMLResponse(f"""
<!DOCTYPE html>
<html>
<head>
    <title>{APP_NAME.upper()} API - Swagger UI</title>
    <link rel="stylesheet" type="text/css" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css">
    <style>
        html {{ box-sizing: border-box; overflow: -moz-scrollbars-vertical; overflow-y: scroll; }}
        *, *:before, *:after {{ box-sizing: inherit; }}
        body {{ margin:0; background: #fafafa; }}
    </style>
</head>
<body>
    <div id="swagger-ui"></div>
    <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
    <script>
        window.onload = async function() {{
            // Relative URL zur openapi.json
            const openApiUrl = './openapi.json';

            // OpenAPI-Spec laden und Base-URL dynamisch setzen
            const response = await fetch(openApiUrl);
            const spec = await response.json();

            // Base-URL aus aktueller URL berechnen (entfernt /api/docs)
            const currentUrl = window.location.href;
            const baseUrl = currentUrl.replace(/\\/api\\/docs.*$/, '');

            // Server in der Spec setzen, damit "Try it out" funktioniert
            spec.servers = [{{ url: baseUrl }}];

            window.ui = SwaggerUIBundle({{
                spec: spec,
                dom_id: '#swagger-ui',
                presets: [
                    SwaggerUIBundle.presets.apis,
                    SwaggerUIBundle.SwaggerUIStandalonePreset
                ],
                layout: "BaseLayout",
                deepLinking: true
            }});
        }};
    </script>
</body>
</html>
""")


@app.get("/api/redoc", include_in_schema=False)
async def custom_redoc():
    """
    Custom ReDoc mit relativen URLs.
    """
    return HTMLResponse(f"""
<!DOCTYPE html>
<html>
<head>
    <title>{APP_NAME.upper()} API - ReDoc</title>
    <link href="https://fonts.googleapis.com/css?family=Montserrat:300,400,700|Roboto:300,400,700" rel="stylesheet">
    <style>
        body {{ margin: 0; padding: 0; }}
    </style>
</head>
<body>
    <redoc spec-url='./openapi.json'></redoc>
    <script src="https://cdn.redoc.ly/redoc/latest/bundles/redoc.standalone.js"></script>
</body>
</html>
""")


# =============================================================================
# Health Check
# =============================================================================


@app.get("/api/health", tags=["System"])
async def health_check():
    """
    Health Check Endpoint für Docker/HA.

    Returns:
        dict: Status und Version
    """
    return {"status": "healthy", "version": APP_VERSION, "database": "connected"}


@app.get("/api/settings", tags=["System"])
async def get_settings():
    """
    Gibt aktuelle Einstellungen zurück (ohne sensible Daten).

    Returns:
        dict: Öffentliche Konfiguration
    """
    # N-237: zwei verschiedene Fragen, zwei Felder.
    #   `ha_integration_available` = läuft eedc als **Add-on** (Supervisor-API
    #     erreichbar)? Daran hängt, was ohne Supervisor gar nicht existiert:
    #     Add-on-Protokolle, HA-Import, die Legacy-Sensor-Zuordnung.
    #   `ha_verbunden`            = ist **irgendeine** HA-Instanz erreichbar
    #     (Supervisor **oder** Long-Lived-Token)? Daran hängt alles, was nur
    #     lesen will — z. B. der Statistik-Import.
    # Vorher gab es nur die erste Frage, und die zweite wurde mit ihr
    # beantwortet: ein Container mit Token galt als „kein HA".
    from backend.services.ha_state_service import get_ha_state_service

    result = {
        "version": APP_VERSION,
        "database_path": str(settings.database_path),
        "ha_integration_available": HA_INTEGRATION_AVAILABLE,
        "ha_integration_enabled": bool(settings.supervisor_token),
        "ha_verbunden": get_ha_state_service().is_available,
    }
    # HA-spezifische Details nur wenn verfügbar
    if HA_INTEGRATION_AVAILABLE:
        result["ha_sensors_configured"] = {
            "pv_erzeugung": bool(settings.ha_sensor_pv),
            "einspeisung": bool(settings.ha_sensor_einspeisung),
            "netzbezug": bool(settings.ha_sensor_netzbezug),
            "batterie_ladung": bool(settings.ha_sensor_batterie_ladung),
            "batterie_entladung": bool(settings.ha_sensor_batterie_entladung),
        }
        result["ha_sensors"] = {
            "pv_erzeugung": settings.ha_sensor_pv,
            "einspeisung": settings.ha_sensor_einspeisung,
            "netzbezug": settings.ha_sensor_netzbezug,
            "batterie_ladung": settings.ha_sensor_batterie_ladung,
            "batterie_entladung": settings.ha_sensor_batterie_entladung,
        }
    return result


@app.get("/api/scheduler", tags=["System"])
async def get_scheduler_status():
    """
    Gibt Scheduler-Status zurück.

    Returns:
        dict: Scheduler-Informationen und geplante Jobs
    """
    scheduler = get_scheduler()
    return scheduler.get_status()


@app.post("/api/scheduler/monthly-snapshot", tags=["System"])
async def trigger_monthly_snapshot(anlage_id: int = None):
    """
    Triggert Monatswechsel-Snapshot manuell.

    Args:
        anlage_id: Optional - nur für eine bestimmte Anlage

    Returns:
        dict: Ergebnis des Snapshot-Jobs
    """
    scheduler = get_scheduler()
    return await scheduler.trigger_monthly_snapshot(anlage_id=anlage_id)


# Update-Check Cache (6 Stunden)
_update_cache: dict = {"result": None, "timestamp": 0}
_UPDATE_CACHE_TTL = 6 * 3600  # 6 Stunden

GITHUB_RELEASES_URL = "https://api.github.com/repos/supernova1963/eedc/releases/latest"


@app.get("/api/updates/check", tags=["System"])
async def check_for_updates():
    """
    Prüft ob eine neuere Version auf GitHub verfügbar ist.

    Nutzt einen In-Memory-Cache (6h) um die GitHub API nicht zu überlasten.
    Bei Fehlern (kein Internet, Rate Limit) wird kein Fehler zum User
    durchgereicht, sondern update_verfuegbar=False zurückgegeben.
    """
    now = time.time()

    # Cache prüfen
    if (
        _update_cache["result"]
        and (now - _update_cache["timestamp"]) < _UPDATE_CACHE_TTL
    ):
        return _update_cache["result"]

    result = {
        "update_verfuegbar": False,
        "aktuelle_version": APP_VERSION,
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                GITHUB_RELEASES_URL,
                headers={"Accept": "application/vnd.github.v3+json"},
            )
            if resp.status_code == 200:
                data = resp.json()
                latest = data.get("tag_name", "").lstrip("v")
                if latest and latest != APP_VERSION:
                    # Einfacher Versionsvergleich über Tupel
                    try:
                        current_parts = tuple(int(x) for x in APP_VERSION.split("."))
                        latest_parts = tuple(int(x) for x in latest.split("."))
                        if latest_parts > current_parts:
                            result["update_verfuegbar"] = True
                            result["neueste_version"] = latest
                            result["release_url"] = data.get("html_url", "")
                            result["veroeffentlicht_am"] = (
                                data.get("published_at") or ""
                            )[:10]
                    except (ValueError, TypeError):
                        pass
    except Exception:
        # Kein Internet, Timeout, etc. — still fail
        pass

    _update_cache["result"] = result
    _update_cache["timestamp"] = now
    return result


@app.get("/api/stats", tags=["System"])
async def get_database_stats():
    """
    Gibt Datenbank-Statistiken zurück.

    Returns:
        dict: Anzahl der Datensätze pro Tabelle
    """
    async with get_session() as session:
        # Anlagen zählen
        anlagen_result = await session.execute(select(func.count()).select_from(Anlage))
        anlagen_count = anlagen_result.scalar() or 0

        # Monatsdaten zählen
        monatsdaten_result = await session.execute(
            select(func.count()).select_from(Monatsdaten)
        )
        monatsdaten_count = monatsdaten_result.scalar() or 0

        # Investitionen zählen
        investitionen_result = await session.execute(
            select(func.count()).select_from(Investition)
        )
        investitionen_count = investitionen_result.scalar() or 0

        # Strompreise zählen
        strompreise_result = await session.execute(
            select(func.count()).select_from(Strompreis)
        )
        strompreise_count = strompreise_result.scalar() or 0

        # Zusätzliche Infos: gesamte PV-Erzeugung aus den InvestitionMonatsdaten,
        # je PV-Erzeuger. `balkonkraftwerk` fehlte hier bis 2026-08-07 (F-10,
        # Klasse C) — eine reine BKW-Anlage meldete in dieser Diagnose 0 kWh.
        #
        # Bewusst eine ROHE IMD-Summe und KEIN Weg über die Monats-Fakten: das
        # ist eine Zähl-Statistik über den Datenbestand („was steht in den
        # Zeilen"), keine Energie-Aussage über die Anlage. Wer sie als solche
        # liest, bekommt bei Aggregat-Pflege zu wenig — dafür ist
        # `services/monats_fakten/` da (ADR-002/P10).
        #
        # ⚠ Der Kommentar an dieser Stelle nannte `Monatsdaten.pv_erzeugung_kwh`
        # bis heute ein „LEGACY"-Feld, „das nicht mehr gepflegt wird". Das ist
        # seit P7 widerlegt (CLAUDE.md Prinzip 4): es ist der einzige Wert bei
        # manueller Pflege und beim Import mit einem Gesamt-PV-Sensor. Derselbe
        # Satz stand bis 2026-07-31 in `investitionen/crud.py` und wurde dort
        # korrigiert — hier war er stehen geblieben.
        pv_ids_result = await session.execute(
            select(Investition.id).where(Investition.typ.in_(PV_ERZEUGER_TYPEN))
        )
        pv_ids = [row[0] for row in pv_ids_result.all()]

        gesamt_erzeugung = 0.0
        if pv_ids:
            imd_result = await session.execute(
                select(InvestitionMonatsdaten).where(
                    InvestitionMonatsdaten.investition_id.in_(pv_ids)
                )
            )
            for imd in imd_result.scalars().all():
                data = imd.verbrauch_daten or {}
                gesamt_erzeugung += data.get("pv_erzeugung_kwh", 0) or 0

        # Zeitraum der Daten
        zeitraum_result = await session.execute(
            select(func.min(Monatsdaten.jahr), func.max(Monatsdaten.jahr))
        )
        zeitraum = zeitraum_result.one()
        min_jahr = zeitraum[0]
        max_jahr = zeitraum[1]

        # ── Profildaten-Statistiken ──────────────────────────────────────
        profil_count_result = await session.execute(
            select(func.count()).select_from(TagesEnergieProfil)
        )
        profil_count = profil_count_result.scalar() or 0

        zusammenfassung_count_result = await session.execute(
            select(func.count()).select_from(TagesZusammenfassung)
        )
        zusammenfassung_count = zusammenfassung_count_result.scalar() or 0

        # Zeitraum und Tage-Abdeckung der Profildaten
        profil_zeitraum = None
        if zusammenfassung_count > 0:
            tz_range_result = await session.execute(
                select(
                    func.min(TagesZusammenfassung.datum),
                    func.max(TagesZusammenfassung.datum),
                    func.count(func.distinct(TagesZusammenfassung.datum)),
                )
            )
            tz_range = tz_range_result.one()
            if tz_range[0]:
                von_datum = tz_range[0]
                bis_datum = tz_range[1]
                tage_mit_daten = tz_range[2]
                tage_gesamt = (bis_datum - von_datum).days + 1
                profil_zeitraum = {
                    "von": von_datum.isoformat(),
                    "bis": bis_datum.isoformat(),
                    "tage_mit_daten": tage_mit_daten,
                    "tage_gesamt": tage_gesamt,
                    "abdeckung_prozent": round(tage_mit_daten / tage_gesamt * 100, 1)
                    if tage_gesamt > 0
                    else 0,
                }

        # Wachstumsprognose: Zeilen pro Monat pro Anlage
        # 24 Stundenwerte + 1 Zusammenfassung = 25 Zeilen/Tag × 30 Tage = 750/Monat
        wachstum_pro_monat = anlagen_count * 750 if anlagen_count > 0 else 0

    return {
        "anlagen": anlagen_count,
        "monatsdaten": monatsdaten_count,
        "investitionen": investitionen_count,
        "strompreise": strompreise_count,
        "gesamt_erzeugung_kwh": round(gesamt_erzeugung, 0) if gesamt_erzeugung else 0,
        "daten_zeitraum": {"von": min_jahr, "bis": max_jahr} if min_jahr else None,
        "database_path": str(settings.database_path),
        "profildaten": {
            "stundenwerte": profil_count,
            "tageszusammenfassungen": zusammenfassung_count,
            "zeitraum": profil_zeitraum,
            "wachstum_pro_monat": wachstum_pro_monat,
        },
    }


# =============================================================================
# Frontend Serving (SPA)
# =============================================================================

# Statische Dateien (JS, CSS, Assets)
frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"

if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """
        Serve React SPA.

        Alle Routen die nicht mit /api beginnen werden an das Frontend weitergeleitet.
        """
        # Versuche zuerst die Datei direkt zu finden
        # Path-Traversal-Schutz: resolved path muss innerhalb frontend_dist liegen
        resolved = (frontend_dist / full_path).resolve()
        if not str(resolved).startswith(str(frontend_dist.resolve())):
            raise HTTPException(status_code=404)
        if resolved.is_file():
            return FileResponse(resolved)

        # Sonst index.html für SPA Routing — kein Cache damit Browser nach Updates neue Bundle-Hashes lädt
        return FileResponse(
            frontend_dist / "index.html",
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )
else:

    @app.get("/")
    async def no_frontend():
        """Fallback wenn Frontend nicht gebaut wurde."""
        return {
            "message": "eedc API läuft. Frontend nicht gefunden.",
            "hint": "Bitte 'npm run build' im frontend/ Verzeichnis ausführen.",
            "api_docs": "/api/docs",
        }
