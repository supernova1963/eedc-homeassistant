"""Monat teilen — Monatstext (P1) und Monatskarte (P2) aus *Cockpit → Monat* (Bauplan 6.12.2026, Abschnitte 1.4, 2.4, 3, 6.6).

Text und Bild entstehen aus **derselben Monats-Antwort** wie die Kacheln: zuerst die vorgehaltene Antwort der Adresse, die
*Cockpit → Monat* stellt (``core/vorhalten.py`` — dieselben Bytes, Schalter-Klicks kosten nur den Textbau), sonst frisch
über ``get_aktueller_monat`` (Entscheid M-a). Text- und Bild-Route stehen nicht in ``SCHWERE_ROUTEN``, solange die warme
Messung unter 0,3 s bleibt (gemessen in den Bau-Berichten P1 und P2). Regeln: ``services/monat_teilen``.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_db
from backend.api.routes.aktueller_monat import get_aktueller_monat
from backend.api.routes.aktueller_monat.schemas import AktuellerMonatResponse
from backend.api.routes.monatsabschluss.views import lade_monatsdaten
from backend.core import vorhalten
from backend.core.exceptions import not_found
from backend.core.regionen import region_name
from backend.models.anlage import Anlage
from backend.services.community_service import get_region_from_plz
from backend.services.monat_teilen import (
    Angebote,
    MonatsInhalt,
    Schalter,
    als_text,
    angebote,
    baue_inhalt,
    community_ertrag,
    verfuegbar_grund,
)
from backend.services.monat_teilen.inhalt import KEINE_ANGEBOTE
from backend.services.monat_teilen.karte import SchriftFehlt, zeichne_karte

router = APIRouter()


class MonatTeilenText(BaseModel):
    """Antwort der Text-Route — die Oberfläche zeigt sie, sie rechnet und formatiert nichts."""

    verfuegbar: bool
    #: Warum es keinen Text gibt (Zeilen mit ``\\n``) — nur bei ``verfuegbar=False``.
    grund: Optional[str] = None
    #: Der fertige Monatstext — nur bei ``verfuegbar=True``.
    text: Optional[str] = None
    #: Welche Schalter wirken (alle ``False`` bei ``verfuegbar=False``).
    bundesland_angeboten: bool = False
    community_angeboten: bool = False
    euro_angeboten: bool = False
    #: «eedc-monatskarte-2026-10.png»; die Endung des Themas hängt die Oberfläche bzw. die Bild-Route an.
    bild_dateiname: str


def _dateiname(jahr: int, monat: int, thema: Optional[str] = None) -> str:
    """«eedc-monatskarte-2026-10.png» (Text-Antwort) bzw. «eedc-monatskarte-2026-10-hell.png» (Bild)."""
    endung = f"-{thema}" if thema else ""
    return f"eedc-monatskarte-{jahr}-{monat:02d}{endung}.png"


def _heute() -> date:
    """Der Kalendertag für «vergangen» — wie ``_kopf_des_monats`` (``datetime.now()``); Tests tauschen diese Funktion."""
    return datetime.now().date()


async def _monats_antwort(db: AsyncSession, anlage_id: int, jahr: int, monat: int) -> AktuellerMonatResponse:
    """Die vorgehaltene Antwort von ``/api/aktueller-monat/{id}?jahr&monat`` (nur frisch), sonst frisch gerechnet."""
    k = vorhalten.schluessel(f"/api/aktueller-monat/{anlage_id}", f"jahr={jahr}&monat={monat}")
    e = vorhalten.gueltig(k, nur_frisch=True)
    if e is not None and e.status == 200:
        return AktuellerMonatResponse.model_validate_json(e.body)
    return await get_aktueller_monat(anlage_id, jahr, monat, db)


async def _abgeschlossen(db: AsyncSession, anlage_id: int, jahr: int, monat: int) -> bool:
    """Hat der Monat einen Monatsabschluss? Dieselbe Bestimmung wie ``GET /api/monatsabschluss/{id}/{jahr}/{monat}``
    (``ist_abgeschlossen`` = die gespeicherte Monatszeile aus ``lade_monatsdaten``), die Status-Fußzeile
    («Monatsabschluss offen», ``core/monats_luecken``) und die Monatsdaten-Tabelle — eine Zeile aus einem Import zählt dort
    wie hier (Entscheid Gernot 7.12.2026: Monatstext und Monatskarte nur mit Monatsabschluss)."""
    return await lade_monatsdaten(db, anlage_id, jahr, monat) is not None


async def _inhalt_und_grund(
    db: AsyncSession, anlage_id: int, jahr: int, monat: int, schalter: Schalter,
) -> tuple[Optional[MonatsInhalt], Optional[str], Angebote]:
    """Gemeinsam für Text und Bild: (Inhalt, ``None``, Angebote) oder (``None``, Grund, keine Angebote)."""
    anlage = await db.get(Anlage, anlage_id)
    if anlage is None:
        raise not_found("Anlage")
    antwort = await _monats_antwort(db, anlage_id, jahr, monat)
    grund = verfuegbar_grund(antwort, _heute(), abgeschlossen=await _abgeschlossen(db, anlage_id, jahr, monat))
    if grund is not None:
        return None, grund, KEINE_ANGEBOTE
    region = region_name(get_region_from_plz(anlage.standort_plz, anlage.standort_land))
    teilnehmer = bool(anlage.community_hash)
    community = await community_ertrag(jahr, monat) if schalter.community and teilnehmer else None
    inhalt = baue_inhalt(antwort, region=region, community=community, schalter=schalter)
    return inhalt, None, angebote(antwort, region=region, teilnehmer=teilnehmer)


@router.get("/{anlage_id}/text", response_model=MonatTeilenText)
async def get_monatstext(
    anlage_id: int,
    jahr: int = Query(..., ge=2000, le=2100),
    monat: int = Query(..., ge=1, le=12),
    bundesland: bool = True,
    community: bool = True,
    hinweis: bool = True,
    euro: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """Der Monatstext eines abgeschlossenen Monats — oder der Grund, warum es keinen gibt."""
    schalter = Schalter(bundesland=bundesland, community=community, hinweis=hinweis, euro=euro)
    inhalt, grund, wirkt = await _inhalt_und_grund(db, anlage_id, jahr, monat, schalter)
    return MonatTeilenText(
        verfuegbar=inhalt is not None,
        grund=grund,
        text=als_text(inhalt) if inhalt is not None else None,
        bundesland_angeboten=wirkt.bundesland,
        community_angeboten=wirkt.community,
        euro_angeboten=wirkt.euro,
        bild_dateiname=_dateiname(jahr, monat),
    )


@router.get("/{anlage_id}/bild", response_class=Response, responses={200: {"content": {"image/png": {}}}})
async def get_monatskarte(
    anlage_id: int,
    jahr: int = Query(..., ge=2000, le=2100),
    monat: int = Query(..., ge=1, le=12),
    bundesland: bool = True,
    community: bool = True,
    hinweis: bool = True,
    euro: bool = False,
    thema: Literal["hell", "dunkel"] = "hell",
    db: AsyncSession = Depends(get_db),
):
    """Die Monatskarte als PNG (1080 × 1350) aus demselben Inhalt wie der Text.

    404 ohne Anlage · 409 mit dem Grund, wenn es keinen Monatstext gibt · 503, wenn die Schrift DejaVu Sans fehlt
    (der Text hängt nicht an ihr). Gezeichnet wird neben der Ereignisschleife (``asyncio.to_thread``)."""
    schalter = Schalter(bundesland=bundesland, community=community, hinweis=hinweis, euro=euro)
    inhalt, grund, _ = await _inhalt_und_grund(db, anlage_id, jahr, monat, schalter)
    if inhalt is None:
        raise HTTPException(status_code=409, detail=grund)
    try:
        png = await asyncio.to_thread(zeichne_karte, inhalt, thema)
    except SchriftFehlt as fehler:
        raise HTTPException(status_code=503, detail=str(fehler)) from fehler
    return Response(content=png, media_type="image/png", headers={
        "Content-Disposition": f'attachment; filename="{_dateiname(jahr, monat, thema)}"',
        "Cache-Control": "no-store",
    })
