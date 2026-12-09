"""
System Logs & Activity Log API Routes.

Endpoints für den Log-Viewer und das Aktivitätsprotokoll.
"""

import asyncio
import logging
import os
from typing import Optional, Literal

import httpx
from fastapi import APIRouter, Query
from pydantic import BaseModel

from backend.core.log_buffer import get_log_buffer
from backend.core.config import HA_INTEGRATION_AVAILABLE, settings
from backend.services.activity_service import get_activities, cleanup_old_activities

logger = logging.getLogger(__name__)

router = APIRouter()


# =============================================================================
# Schemas
# =============================================================================

class LogEntryResponse(BaseModel):
    timestamp: str
    level: str
    logger_name: str
    message: str
    module: str


class ActivityEntryResponse(BaseModel):
    id: int
    timestamp: Optional[str] = None
    kategorie: str
    aktion: str
    erfolg: bool
    details: Optional[str] = None
    details_json: Optional[dict] = None
    anlage_id: Optional[int] = None


class ActivityListResponse(BaseModel):
    items: list[ActivityEntryResponse]
    total: int


# =============================================================================
# System Logs (Ring Buffer)
# =============================================================================

@router.get("/logs", response_model=list[LogEntryResponse])
async def get_system_logs(
    level: Optional[str] = Query(None, description="Minimum Log-Level: DEBUG, INFO, WARNING, ERROR"),
    module: Optional[str] = Query(None, description="Filter nach Modul/Logger-Name"),
    search: Optional[str] = Query(None, description="Suche in Log-Nachrichten"),
    limit: int = Query(200, ge=1, le=500, description="Max. Einträge"),
):
    """Aktuelle Log-Einträge aus dem In-Memory Ring Buffer (neueste zuerst, max. 500)."""
    buffer = get_log_buffer()
    return buffer.get_entries(level=level, module=module, search=search, limit=limit)


# =============================================================================
# Activity Log (Persistent)
# =============================================================================

@router.get("/activities", response_model=ActivityListResponse)
async def get_activity_log(
    kategorie: Optional[str] = Query(None, description="Filter nach Kategorie"),
    erfolg: Optional[bool] = Query(None, description="Filter nach Erfolg/Fehler"),
    anlage_id: Optional[int] = Query(None, description="Filter nach Anlage"),
    search: Optional[str] = Query(None, description="Suche in Aktion und Details"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Persistente Aktivitätsprotokoll-Einträge mit Filtern."""
    return await get_activities(
        kategorie=kategorie,
        erfolg=erfolg,
        anlage_id=anlage_id,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/activities/kategorien")
async def get_activity_kategorien():
    """Verfügbare Aktivitäts-Kategorien für Filter-Dropdown."""
    return [
        {"id": "connector_test", "label": "Connector-Test"},
        {"id": "connector_setup", "label": "Connector-Einrichtung"},
        {"id": "connector_fetch", "label": "Connector-Abruf"},
        {"id": "portal_import", "label": "Portal-Import"},
        {"id": "cloud_import", "label": "Cloud-Import"},
        {"id": "cloud_fetch", "label": "Cloud-Fetch"},
        {"id": "custom_import", "label": "Custom-Import"},
        {"id": "backup_export", "label": "Backup-Export"},
        {"id": "backup_import", "label": "Backup-Import"},
        {"id": "monatsabschluss", "label": "Monatsabschluss"},
        {"id": "ha_statistics", "label": "HA-Statistiken"},
        {"id": "scheduler", "label": "Scheduler-Jobs"},
        {"id": "mqtt", "label": "MQTT"},
        {"id": "community", "label": "Community"},
        # N-556: die id bleibt (Bestandszeilen), das Label nennt die heutige Fläche.
        {"id": "sensor_mapping", "label": "Datenquellen-Zuordnung"},
        {"id": "ha_export", "label": "HA-Export"},
        # N-560: Anlegen, Löschen und Ändern (Typ · Aktiv · Anschaffung · Stilllegung) einer Komponente.
        {"id": "investitionen", "label": "Komponenten"},
        # N-793: Läufe der Reparatur-Werkbank und ihrer Knöpfe im Daten-Checker (je Lauf eine Zeile).
        {"id": "repair", "label": "Reparatur"},
    ]


@router.post("/activities/cleanup")
async def trigger_activity_cleanup():
    """Alte Aktivitätsprotokoll-Einträge manuell bereinigen."""
    await cleanup_old_activities()
    return {"erfolg": True, "message": "Alte Einträge bereinigt"}


# =============================================================================
# Debug-Modus & Restart
# =============================================================================

@router.get("/log-level")
async def get_log_level():
    """Aktuelles Log-Level des Root-Loggers abfragen."""
    root = logging.getLogger()
    current = logging.getLevelName(root.level)
    return {"level": current}


@router.put("/log-level")
async def set_log_level(level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Query(...)):
    """
    Log-Level zur Laufzeit ändern (kein Restart nötig).

    DEBUG zeigt alle Detail-Meldungen, INFO ist der Standard.
    """
    root = logging.getLogger()
    root.setLevel(getattr(logging, level))
    logger.info(f"Log-Level auf {level} geändert")
    return {"erfolg": True, "level": level}


#: Umgebungsvariable des Supervisors mit dem Pfad des Unix-Sockets dieser App (Supervisor-PR #7463, «Listen for apps on per-app
#: Supervisor Unix sockets»: ``/run/supervisor/api/supervisor.sock``). Auf dem Socket erkennt der Supervisor die App am Socket und
#: liest kein Token; der Weg über TCP mit Token meldet er seit #7476 als «deprecated_tcp_api_request» (Ende des TCP-Wegs laut
#: home-assistant.io «Supervisor API token deprecation»: 2027.6). Ältere Supervisor setzen die Variable nicht ⇒ TCP wie bisher.
SUPERVISOR_SOCKET_VAR = "SUPERVISOR_SOCKET"
NEUSTART_PFAD = "/addons/self/restart"


async def _supervisor_post(pfad: str, zeitgrenze_s: float) -> httpx.Response:
    """Ein POST an den Supervisor — über den Socket der App, wenn er da ist, sonst über TCP mit Token (L2 9.12.2026, Punkt 8).

    Rückfall auf TCP nur, wenn der Socket **beim Verbindungsaufbau** scheitert (Entscheid Master 9.12.2026: der Neustart trägt das
    Zurückspielen): httpcore bildet beim Verbinden auf den Unix-Socket jeden ``OSError`` (kein Socket, «connection refused»,
    fehlende Berechtigung) auf ``httpx.ConnectError`` ab und einen Zeitablauf beim Verbinden auf ``httpx.ConnectTimeout``
    (``httpcore/_backends/anyio.py::connect_unix_socket``) — dann ist die Bitte nie abgeschickt. Kein Rückfall bei Zeitablauf
    oder abgerissener Verbindung nach dem Absenden und bei Status ≠ 200: dort ist die Bitte angekommen."""
    sock = os.environ.get(SUPERVISOR_SOCKET_VAR)
    if sock and os.path.exists(sock):
        logger.info("Supervisor-Aufruf %s über den Unix-Socket %s", pfad, sock)
        try:
            async with httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(uds=sock), timeout=zeitgrenze_s) as client:
                return await client.post(f"http://localhost{pfad}")
        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            logger.warning("Socket %s nicht erreichbar (%s) — Rückfall auf TCP", sock, type(e).__name__)
    grund = f" (Socket {sock} fehlt)" if sock and not os.path.exists(sock) else ""
    logger.info("Supervisor-Aufruf %s über TCP%s", pfad, grund)
    async with httpx.AsyncClient(timeout=zeitgrenze_s) as client:
        return await client.post(f"http://supervisor{pfad}", headers={"Authorization": f"Bearer {settings.supervisor_token}"})


async def neustart_aufrufen(zeitgrenze_s: float = 10.0) -> dict:
    """Den Neustart auslösen und auf die Antwort warten (höchstens ``zeitgrenze_s``). Antwort ``{erfolg, abgelehnt, message}``;
    ``abgelehnt`` nur, wenn der Supervisor mit einem Status ≠ 200 antwortet — Zeitablauf oder abgerissene Verbindung sind keine
    Ablehnung (der Supervisor antwortet erst nach dem Neustart, beendet aber vorher diesen Prozess; L2 9.12.2026, Punkt 7).

    Im HA-Modus: Supervisor API. Standalone: Prozess beenden (Container-Runtime startet neu).
    """
    if HA_INTEGRATION_AVAILABLE and settings.supervisor_token:
        try:
            response = await _supervisor_post(NEUSTART_PFAD, zeitgrenze_s)
            if response.status_code == 200:
                return {"erfolg": True, "abgelehnt": False, "message": "Add-on wird neu gestartet..."}
            return {"erfolg": False, "abgelehnt": True, "message": f"Supervisor-Fehler: {response.status_code}"}
        except Exception as e:
            return {"erfolg": False, "abgelehnt": False, "message": f"{type(e).__name__}: {e}"}
    # Standalone: Prozess beenden, Container/Systemd startet neu
    import asyncio
    asyncio.get_event_loop().call_later(1.0, lambda: os._exit(0))
    return {"erfolg": True, "abgelehnt": False, "message": "eedc wird neu gestartet..."}


#: Z-A1 (Lab-Abnahme rc66, 9.12.2026): so lange wartet der Knopf «Neustart» auf eine erkennbare Antwort des Supervisors. Der
#: Supervisor antwortet erst nach dem Neustart; wartete die Anfrage länger, hielte sie das Herunterfahren auf («Waiting for
#: connections to close»), und der Supervisor beendete eedc nach 10 s hart (Exit-Code 137).
NEUSTART_ROUTE_FRIST_S = 2.0
#: Laufende Neustart-Aufrufe der Route (Verweis hält sie am Leben, nachdem die Anfrage beantwortet ist).
_NEUSTART_ROUTE_LAEUFT: set = set()


def _neustart_spaet(aufgabe: "asyncio.Task") -> None:
    _NEUSTART_ROUTE_LAEUFT.discard(aufgabe)
    if not aufgabe.cancelled() and aufgabe.exception() is None and aufgabe.result().get("abgelehnt"):
        logger.warning("Neustart nach der Antwort an die Oberfläche abgelehnt: %s", aufgabe.result().get("message"))


@router.post("/restart")
async def restart_addon():
    """
    EEDC Add-on neu starten (Knopf *Einstellungen → System → Protokolle → Neustart*; Antwort wie bisher ``{erfolg, message}``).

    Im HA-Modus: Supervisor API. Standalone: Prozess beenden (Container-Runtime startet neu). Die Route wartet höchstens
    ``NEUSTART_ROUTE_FRIST_S`` auf den Aufruf: eine erkennbare Ablehnung (Status ≠ 200) oder ein Fehler davor kommt wie bisher als
    ``erfolg: False`` zurück; ohne Antwort in dieser Zeit ``erfolg: True`` — der Aufruf läuft weiter, die Anfrage ist frei
    (Z-A1, 9.12.2026). Der Weg beim Zurückspielen (``vollbackup.auftrag.neustart_absetzen``) ist ein eigener.
    """
    aufgabe = asyncio.create_task(neustart_aufrufen())
    _NEUSTART_ROUTE_LAEUFT.add(aufgabe)
    aufgabe.add_done_callback(_neustart_spaet)
    try:
        r = await asyncio.wait_for(asyncio.shield(aufgabe), NEUSTART_ROUTE_FRIST_S)
    except asyncio.TimeoutError:
        return {"erfolg": True, "message": "Add-on wird neu gestartet..."}
    return {"erfolg": r["erfolg"], "message": r["message"]}
