"""Monatstext und Monatskarte zum Teilen (*Cockpit → Monat* → «Teilen»; Bauplan 6.12.2026).

Eine Regel-Quelle für Text und Bild: ``inhalt.baue_inhalt`` macht aus der Monats-Antwort ein ``MonatsInhalt``-Objekt,
``text.als_text`` (und die Karte) lesen nur dieses. Route: ``api/routes/monat_teilen.py``.
"""

from backend.services.monat_teilen.community import CommunityWert, community_ertrag
from backend.services.monat_teilen.inhalt import (
    Angebote,
    GeraeteZeile,
    Kennzahl,
    MonatsInhalt,
    Schalter,
    angebote,
    baue_inhalt,
    verfuegbar_grund,
)
from backend.services.monat_teilen.text import als_text

__all__ = [
    "Angebote", "CommunityWert", "GeraeteZeile", "Kennzahl", "MonatsInhalt", "Schalter",
    "als_text", "angebote", "baue_inhalt", "community_ertrag", "verfuegbar_grund",
]
