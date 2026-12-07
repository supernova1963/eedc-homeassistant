"""Vollbackup — bereitstellen und herunterladen (Bauplan «Vollbackup» 7.12.2026, Stufe S1).

**Bis S6 hinter dem Schalter (B-8):** ``main.py`` hängt diesen Router nur ein, wenn ``EEDC_VOLLBACKUP_BAU=1`` gesetzt ist (im
Add-on nicht setzbar); die Routen-Tafel ``tests/routen_baseline.txt`` kennt ihn deshalb nicht. Beide Routen sind GET wie beim
Diagnose-Paket (die Einstellungs-Sperre greift nach Methode); die Datei enthält nie Zugangsdaten (V-3).
"""

import logging
from typing import Union

from fastapi import APIRouter, HTTPException, Query

logger = logging.getLogger(__name__)

router = APIRouter()


def _umfang(anlage: str) -> Union[int, str]:
    from backend.services.vollbackup.ablage import ALLE

    if anlage == ALLE:
        return ALLE
    if anlage.isascii() and anlage.isdigit():         # «²» ist für isdigit eine Ziffer, für int nicht (Nachmessung S1 Nr. 10)
        return int(anlage)
    raise HTTPException(status_code=422, detail="anlage: Nummer der Anlage oder «alle»")


@router.get("/bereitstellen")
async def vollbackup_bereitstellen(anlage: str = Query(..., description="Nummer der Anlage oder `alle`")):
    """
    Vollbackup einer Anlage oder aller Anlagen bereitstellen — nur lesend. Baut die ZIP-Datei in die Ablage und antwortet
    mit Marke, Dateiname, Größe, `gueltig_s`, Zeilen, Dateien, `zugang_entfernt` (Orte, nie Werte) und
    `sicherungen_ausgelassen`; heruntergeladen wird mit `GET /herunterladen?anlage=…&marke=…`. Scheitert ein Teil, gibt es
    keine Datei (500 mit Grund).
    """
    from backend.services.diagnose_paket.bereinigung import bereinige_log
    from backend.services.vollbackup.sichern import bereitstellen

    umfang = _umfang(anlage)
    try:
        return await bereitstellen(umfang)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:  # noqa: BLE001 — V-5: keine Datei, Grund im Fehlertext
        logger.warning("Vollbackup %s: %s", anlage, type(e).__name__, exc_info=True)
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {bereinige_log(str(e))}")


@router.get("/herunterladen")
async def vollbackup_herunterladen(
    anlage: str = Query(..., description="Nummer der Anlage oder `alle` — wie beim Bereitstellen"),
    marke: str = Query("", description="Marke aus `…/bereitstellen`"),
    pruefen: bool = Query(False, description="nur prüfen: 200 `{ausgeliefert}` gültig, 404 sonst"),
):
    """
    Das bereitgestellte Vollbackup herunterladen (`application/zip`, Anhang). Marke falsch, abgelaufen (15 Minuten) oder
    ersetzt ⇒ 404. Wie das Diagnose-Paket: die Marke gilt mehrfach bis zum Ablauf, die Datei bleibt beim Herunterladen
    stehen, `pruefen=1` nennt die Zahl der vollständigen Auslieferungen.
    """
    from backend.api.routes.daten_checker import _DateiMitAbschluss
    from backend.services.vollbackup import ablage

    schluessel = _umfang(anlage)
    eintrag = ablage.gueltig(schluessel, marke)
    if eintrag is None:
        raise HTTPException(status_code=404, detail="Vollbackup nicht (mehr) bereit")
    if pruefen:
        return {"ausgeliefert": eintrag.ausgeliefert}
    return _DateiMitAbschluss(
        eintrag.pfad, media_type="application/zip", filename=eintrag.dateiname,
        bei_abschluss=lambda: ablage.zaehle_auslieferung(schluessel, eintrag.marke),
    )
