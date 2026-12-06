"""Monatstext und Monatskarte — Ertrag je kWp der Community (Bauplan 6.12.2026, Abschnitt 7; Entscheid 8, M7).

Derselbe Server und dieselbe Adresse wie die Proxy-Route ``api/routes/community.py::get_monatsbenchmark``
(``/api/benchmark/monat/{jahr}/{monat}``), aber mit kurzem Zeitlimit und ohne Fehler nach außen: fehlt die Antwort, fehlt
die Zeile still in Text und Bild. Der Abruf trägt nur Jahr und Monat, keine Kennung der Anlage; der Aufrufer fragt nur für
teilnehmende Anlagen (``anlage.community_hash``). Über den einen Client ``community_client`` (User-Agent-Wächter
``test_community_user_agent.py``).

**Eine Zahl für Text und Bild:** das Ergebnis je Monat gilt ``GUELTIG_S`` (auch «keine Antwort»); ein Lock um Nachsehen
und Abruf, damit Text und Bild beim Öffnen nicht zweimal fragen.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Optional

import httpx

from backend.services.community_client import community_client
from backend.services.community_service import COMMUNITY_SERVER_URL

logger = logging.getLogger(__name__)

ZEITLIMIT_S = 5.0
GUELTIG_S = 15 * 60


@dataclass(frozen=True)
class CommunityWert:
    """``spez_ertrag.durchschnitt`` und ``spez_ertrag.anzahl_anlagen`` der Server-Antwort ``MonatsVergleich``."""

    durchschnitt: float
    anlagen: int


_ablage: dict[tuple[int, int], tuple[float, Optional[CommunityWert]]] = {}
#: Ein Lock je Ereignisschleife (ein Lock ist an die Schleife gebunden, in der er zuerst wartet).
_sperren: dict[int, asyncio.Lock] = {}


def zwischenspeicher_leeren() -> None:
    """Für Tests: Ablage und Locks vergessen."""
    _ablage.clear()
    _sperren.clear()


def _sperre() -> asyncio.Lock:
    schleife = id(asyncio.get_running_loop())
    if schleife not in _sperren:
        _sperren.clear()
        _sperren[schleife] = asyncio.Lock()
    return _sperren[schleife]


def _aus_antwort(daten: object) -> Optional[CommunityWert]:
    kpi = daten.get("spez_ertrag") if isinstance(daten, dict) else None
    if not isinstance(kpi, dict):
        return None
    durchschnitt, anlagen = kpi.get("durchschnitt"), kpi.get("anzahl_anlagen")
    if isinstance(durchschnitt, bool) or not isinstance(durchschnitt, (int, float)):
        return None
    if isinstance(anlagen, bool) or not isinstance(anlagen, int) or anlagen < 1:
        return None
    return CommunityWert(durchschnitt=float(durchschnitt), anlagen=anlagen)


async def _abrufen(jahr: int, monat: int) -> Optional[CommunityWert]:
    try:
        async with community_client(timeout=ZEITLIMIT_S) as client:
            antwort = await client.get(f"{COMMUNITY_SERVER_URL}/api/benchmark/monat/{jahr}/{monat}")
    except httpx.HTTPError as e:
        logger.info("Monatstext: Community-Wert %02d/%s nicht abrufbar (%s)", monat, jahr, type(e).__name__)
        return None
    if antwort.status_code != 200:
        logger.info("Monatstext: Community-Wert %02d/%s — Status %s", monat, jahr, antwort.status_code)
        return None
    try:
        wert = _aus_antwort(antwort.json())
    except ValueError:
        wert = None
    if wert is None:
        logger.info("Monatstext: Community-Antwort %02d/%s ohne spez_ertrag", monat, jahr)
    return wert


async def community_ertrag(jahr: int, monat: int) -> Optional[CommunityWert]:
    """Ø Ertrag je kWp aller Anlagen des Monats und ihre Zahl; ``None`` ohne verwertbare Antwort."""
    async with _sperre():
        eintrag = _ablage.get((jahr, monat))
        if eintrag is not None and time.monotonic() - eintrag[0] < GUELTIG_S:
            return eintrag[1]
        wert = await _abrufen(jahr, monat)
        _ablage[(jahr, monat)] = (time.monotonic(), wert)
        return wert
