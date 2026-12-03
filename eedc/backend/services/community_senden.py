"""Die EINE Stelle, an der eedc einen Datensatz an den Community-Server schickt (N-833).

**Anlass (Fund N-833, 3.12.2026).** Bis 4.3.4 schickte eedc keine Kennung mit; der
Server bildete sie je Sendung aus kWp, Installationsjahr und Region, sodass jede
Stammdaten-Änderung einen zweiten Eintrag erzeugte. Die drei Sendewege übernahmen
die Antwort dazu unterschiedlich: der Knopf «Teilen» jede, der Monatsabschluss nur
die erste, der Nachsende-Lauf keine.

**Regel (Entscheid Gernot 3.12.2026):**

- Jede Sendung trägt eine Kennung (``anlage_hash``, 64 Zeichen ``0-9a-f``): die
  gespeicherte ``Anlage.community_hash``; ist keine gespeichert, vergibt eedc vor
  dem ersten Senden selbst eine zufällige und speichert sie als
  ``community_hash_ausstehend``.
- Nach einer angenommenen Sendung (HTTP 200) gilt **immer** die Kennung der
  Antwort — sie kann von der gesendeten abweichen, wenn der Server die Anlage an
  ihren Monaten wiedererkennt. Sie wird ``community_hash``; die ausstehende wird
  geleert.
- **Fehlversuch:** die selbst vergebene Kennung bleibt als ausstehend gespeichert;
  der nächste Versuch sendet dieselbe. Grund: hat der Server die Sendung trotz
  Zeitüberschreitung angenommen, findet der nächste Versuch genau diesen Eintrag
  wieder — eine zweite Kennung je Versuch wäre ein zweiter Eintrag, sobald die
  Monate dazwischen berichtigt wurden.
- **«Geteilt» heißt weiter ``community_hash`` gesetzt** — eine nur ausstehende
  Kennung ist kein Teilen. Deshalb liegt sie in einer eigenen Spalte: alle Leser
  (Vorschau «bereits geteilt», Vergleich, Löschen, Nachsende-Lauf und -Hinweis,
  Community-Sicht) bleiben unverändert richtig.
- **Die Demo-Anlage wird nie gesendet** (:func:`ist_demo_anlage`).
"""

from __future__ import annotations

import logging
import re
import secrets

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import Anlage, Monatsdaten
from backend.services.community_client import community_client
from backend.services.community_service import COMMUNITY_SERVER_URL

logger = logging.getLogger(__name__)

#: Form der Kennung, die der Server annimmt (``eedc-community/backend/schemas.py``).
KENNUNG_MUSTER = re.compile(r"^[0-9a-f]{64}$")

#: ``Monatsdaten.datenquelle`` der Demo-Anlage — geschrieben nur von
#: ``api/routes/import_export/demo_data.py::_demo_monatsdaten``.
DEMO_DATENQUELLE = "demo"

#: Der eine Satz, mit dem Oberfläche und Route die Ablehnung begründen.
DEMO_GRUND = (
    "Die Demo-Anlage wird nicht geteilt: ihre Beispielwerte würden den "
    "Community-Vergleich mit echten Anlagen verfälschen."
)


async def ist_demo_anlage(db: AsyncSession, anlage_id: int) -> bool:
    """Trägt die Anlage Monatsdaten der Demo (``datenquelle = "demo"``)?

    Merkmal statt Name: den Namen «Demo-Anlage» kann der Anwender ändern und eine
    echte Anlage so nennen; ``datenquelle = "demo"`` schreibt allein der Demo-Lader,
    für jeden der 31 Demo-Monate. Die CSV-Datei ``docs/testdata/HA_eedc_DemoDaten.csv``
    importiert in eine echte Anlage und wird hier bewusst nicht erkannt.
    """
    treffer = await db.execute(
        select(Monatsdaten.id)
        .where(Monatsdaten.anlage_id == anlage_id, Monatsdaten.datenquelle == DEMO_DATENQUELLE)
        .limit(1)
    )
    return treffer.first() is not None


def _gueltig(kennung: str | None) -> bool:
    return bool(kennung) and KENNUNG_MUSTER.fullmatch(kennung) is not None


async def kennung_zum_senden(db: AsyncSession, anlage: Anlage) -> str:
    """Gespeicherte Kennung, sonst die ausstehende, sonst eine neue (gespeichert vor dem Senden)."""
    if _gueltig(anlage.community_hash):
        return anlage.community_hash
    if _gueltig(anlage.community_hash_ausstehend):
        return anlage.community_hash_ausstehend
    neu = secrets.token_hex(32)
    anlage.community_hash_ausstehend = neu
    await db.commit()
    return neu


async def _uebernimm_kennung(db: AsyncSession, anlage: Anlage, antwort: httpx.Response) -> None:
    """Die Kennung der Antwort wird die gespeicherte; die ausstehende entfällt."""
    try:
        kennung = antwort.json().get("anlage_hash")
    except ValueError:
        kennung = None
    if isinstance(kennung, str) and kennung:
        anlage.community_hash = kennung
        anlage.community_hash_ausstehend = None
        await db.commit()


async def sende_datensatz(
    db: AsyncSession, anlage_id: int, daten: dict, *, timeout: float
) -> httpx.Response | None:
    """Sendet ``daten`` (aus ``prepare_community_data``) mit Kennung an ``/api/submit``.

    Returns:
        Die Antwort des Servers — Statusbehandlung bleibt beim Aufrufer —, oder
        ``None``, wenn nichts gesendet wurde (Anlage fehlt oder Demo-Anlage).
        Netzfehler (``httpx.RequestError``) reicht die Funktion durch.
    """
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one_or_none()
    if anlage is None or await ist_demo_anlage(db, anlage_id):
        return None
    kennung = await kennung_zum_senden(db, anlage)
    async with community_client(timeout=timeout) as client:
        antwort = await client.post(
            f"{COMMUNITY_SERVER_URL}/api/submit", json={**daten, "anlage_hash": kennung}
        )
    if antwort.status_code == 200:
        await _uebernimm_kennung(db, anlage, antwort)
    return antwort
