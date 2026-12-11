"""
Daten-Checker — die gewählte PV-Prognose-Quelle liefert nicht (`PrognosequelleChecks`).

Liefert die an der Anlage gewählte fremde Quelle (SFML, NoxCast, Solcast über Home Assistant) für heute keinen
Tageswert, rechnet eedc still mit der eigenen Prognose (Rückfall der Live-Sicht, ``live_wetter_antwort._pq_nach_abruf``:
«… liefert aktuell keine Daten, eedc-Prognose aktiv.»). Der Befund ``prognosequelle_liefert_nicht`` (INFO, Sprung «Anlage
bearbeiten» an das Feld «PV-Prognose-Quelle für diese Anlage») sagt es mit dem Weg zur Quelle; der Rückfall bleibt.
Grundregel: ein Fehler der Quelle ist ein Befund mit Lösungsweg an der Quelle.

**Dieselbe Bedingung wie der Rückfall der Live-Sicht**, gelesen über dieselben Leser: SFML und NoxCast über die Erkennung
(``prognose_discovery.discover_prognose_sensoren``, Rolle ``heute_kwh``; «nicht erkannt» schließt bei NoxCast mehrere
Systeme und eine ``schema_version`` ≠ 1 ein), Solcast über ``solcast_service.get_solcast_forecast`` (``daily_kwh``).

**Ohne erreichbares Home Assistant kein Befund** (die Quelle ist dann unbekannt, nicht kaputt): die Prüfung steht im Kopf
des Daten-Checkers als «nicht ausführbar (Home Assistant nicht erreichbar)» (E5 V4, ``_nicht_ausfuehrbar_merken``). Welcher
Befund «Home Assistant nicht erreichbar» heute trägt: keiner für die Verbindung zu den Zuständen — ``betriebsart_standalone``
nennt nur das Fehlen der Langzeitstatistik. **Solcast mit eigenem API-Schlüssel** (``solcast_weg == "api"``) prüft der
Daten-Checker nicht: jeder Abruf zählt gegen das Tageskontingent des Schlüssels.

«App: Prognose-Seiten», Stufe C3, Regelblatt K3-8.
"""

from __future__ import annotations

from typing import Optional

from backend.models.anlage import Anlage

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_anlage

#: Die Quellen, für die der Befund gilt, mit dem Namen der Oberfläche.
NAMEN: dict[str, str] = {"sfml": "Solar Forecast ML", "noxcast": "NoxCast", "solcast": "Solcast"}

#: Warum eine vorhandene NoxCast-Integration «nicht erkannt» ist (``prognose_discovery.GRUND_*``) — in Anwender-Sprache.
_NOXCAST_GRUND: dict[str, str] = {
    "mehrere Systeme": "Home Assistant führt mehr als ein NoxCast-System, eedc kann keines dieser Anlage zuordnen",
    "andere Form (schema_version)": "NoxCast liefert seine Werte in einer Form, die eedc nicht lesen kann",
    "Registry nicht lesbar": "eedc kann die Zuordnung der NoxCast-Sensoren in Home Assistant nicht lesen",
}


async def _grund_ha_integration(quelle: str) -> Optional[str]:
    """SFML und NoxCast: warum die Quelle für heute keinen Tageswert liefert — ``None``, wenn sie einen liefert."""
    from backend.services.prognose_discovery import ROLLEN_LABELS, discover_prognose_sensoren

    disc = await discover_prognose_sensoren(quelle)
    if not disc.gefunden:
        if disc.grund is not None:
            return _NOXCAST_GRUND.get(disc.grund, disc.grund)
        return f"eedc findet in Home Assistant keine Sensoren von {NAMEN[quelle]}"
    if disc.wert("heute_kwh") is None:
        return f"der Sensor «{ROLLEN_LABELS['heute_kwh']}» hat keinen Wert"
    return None


async def _grund_solcast(anlage: Anlage) -> Optional[str]:
    """Solcast über Home Assistant: warum für heute kein Tageswert vorliegt — ``None``, wenn einer vorliegt."""
    from backend.services.solcast_service import get_solcast_forecast

    vorhersage = await get_solcast_forecast(anlage)
    if vorhersage is None or vorhersage.daily_kwh is None:
        return "eedc findet in Home Assistant keinen Solcast-Wert für heute"
    return None


class PrognosequelleChecks:
    async def _check_prognosequelle_liefert(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.services.ha_state_service import get_ha_state_service
        from backend.services.solcast_service import solcast_weg

        quelle = getattr(anlage, "prognose_quelle", None) or "eedc"
        if quelle not in NAMEN or (quelle == "solcast" and solcast_weg(anlage) == "api"):
            return []
        if not get_ha_state_service().is_available:
            self._nicht_ausfuehrbar_merken("Gewählte Prognosequelle", "Home Assistant nicht erreichbar")
            return []
        grund = await (_grund_solcast(anlage) if quelle == "solcast" else _grund_ha_integration(quelle))
        if grund is None:
            return []
        name = NAMEN[quelle]
        return [CheckErgebnis(
            kategorie=CheckKategorie.STAMMDATEN, schwere=CheckSeverity.INFO.value, code="prognosequelle_liefert_nicht",
            meldung=f"Die gewählte Prognosequelle {name} liefert keine Werte",
            details=(f"An dieser Anlage ist {name} als PV-Prognose-Quelle gewählt, für heute liegt von dort aber kein Wert "
                     f"vor: {grund}. eedc rechnet solange mit der eigenen Prognose. Prüfe in Home Assistant, ob die "
                     "Integration läuft und ihre Sensoren Werte zeigen, oder wähle an der Anlage eine andere Quelle."),
            ziel=ziel_anlage("prognose_quelle"),
            werte={"quelle": quelle, "grund": grund},
        )]
