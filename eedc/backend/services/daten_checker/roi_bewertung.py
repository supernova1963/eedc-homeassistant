"""Daten-Checker — welche Komponente in der ROI-Auswertung keine Bewertung hat, und warum.

An einer nicht bewerteten Zeile zeigt *Auswertungen → ROI* «—» und das Symbol «siehe Daten-Checker»; den Grund nennt der
Befund. Bedingung und Text kommen aus ``services/roi_bewertung.py::nicht_bewertet`` — dieselbe Funktion, nach der die
Seite die Zeile zeigt. Meldet ein anderer Befund den Grund schon an einem Pflichtfeld des Geräts (Kapazität, Wärmebedarf,
Fahrleistung), führt das Symbol dorthin, und ``roi_nicht_bewertet`` schweigt: eine Ursache, ein Befund.

Gemeldet wird für dieselben Geräte, die auf der Seite eine eigene Zeile haben — auch stillgelegte.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from backend.core.berechnungen.speicher_wirtschaftlichkeit import aggregiere_speicher_ist
from backend.models.anlage import Anlage
from backend.services.roi_bewertung import CODE, NichtBewertet, nicht_bewertet
from backend.utils.investition_filter import sort_investitionen_nach_typ

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_komponente

#: Befund-Code → Schwere des Befunds und die eine Zeile am Symbol.
_VERWEIS: dict[str, tuple[CheckSeverity, str]] = {
    CODE: (CheckSeverity.INFO, "In der ROI-Auswertung nicht bewertet — siehe Daten-Checker."),
    "speicher_kapazitaet_fehlt": (CheckSeverity.WARNING, "Die Kapazität des Speichers fehlt — siehe Daten-Checker."),
    "eauto_fahrleistung_fehlt": (CheckSeverity.INFO, "Die Jahresfahrleistung fehlt — siehe Daten-Checker."),
    "wp_heizwaermebedarf_fehlt": (CheckSeverity.INFO, "Der Heizwärmebedarf fehlt — siehe Daten-Checker."),
    "wp_warmwasserbedarf_fehlt": (CheckSeverity.INFO, "Der Warmwasserbedarf fehlt — siehe Daten-Checker."),
}


def roi_verweise(unbewertet: Optional[NichtBewertet]) -> list:
    """Das Symbol «siehe Daten-Checker» einer ROI-Zeile — leer, wenn sie bewertet ist."""
    if unbewertet is None:
        return []
    from .verweis import _verweis

    schwere, zeile = _VERWEIS[unbewertet.code]
    return [_verweis(unbewertet.code, schwere, zeile)]


def _speicher_ist(inv):
    """Das IST-Aggregat wie in ``investitionen/roi_pv.py``: nur Monate, in denen der Speicher in Betrieb war."""
    if inv.typ != "speicher":
        return None
    return aggregiere_speicher_ist(
        [(m.verbrauch_daten or {}) for m in inv.monatsdaten if inv.ist_aktiv_im_monat(m.jahr, m.monat)]
    )


class RoiBewertungChecks:
    async def _check_roi_nicht_bewertet(self, anlage: Anlage, heute: "date | None" = None) -> list[CheckErgebnis]:
        """Je Komponente mit eigener ROI-Zeile, die nicht bewertet ist und deren Grund kein anderer Befund nennt."""
        # Lazy-Import: die Gruppierung liegt bei der Route (Zyklus routes ↔ Service).
        from backend.api.routes.investitionen.roi import _gruppiere_investitionen

        _, eigenstaendig, _ = _gruppiere_investitionen(sort_investitionen_nach_typ(anlage.investitionen))
        if not eigenstaendig:
            return []
        fakten = await self._monats_fakten(anlage)
        ergebnisse: list[CheckErgebnis] = []
        for inv in eigenstaendig:
            unbewertet = nicht_bewertet(inv, fakten=fakten, speicher_ist=_speicher_ist(inv), heute=heute)
            if unbewertet is None or unbewertet.code != CODE:
                continue
            ergebnisse.append(CheckErgebnis(
                kategorie=CheckKategorie.INVESTITIONEN, schwere=CheckSeverity.INFO, code="roi_nicht_bewertet",
                meldung=f"{inv.bezeichnung} ({inv.typ}): in der ROI-Auswertung nicht bewertet",
                details=unbewertet.grund,
                ziel=ziel_komponente(inv.id),
                investition_id=inv.id,
            ))
        return ergebnisse


__all__ = ["RoiBewertungChecks", "roi_verweise"]
