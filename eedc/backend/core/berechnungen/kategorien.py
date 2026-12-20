"""*Cockpit → Monat*, Block «Erzeugung/Verbrauch nach Kategorie» — der Restverbrauch und die Anteile der Balken.

Etappe 1 der Harten Regel «Zähler und HA-Parität», Lauf 10 (docs/HA-PARITAET.md §5): die Mengen der Balken kommen aus den
Monats-Fakten des Monats (Route ``api/routes/energie_profil/monat_kategorien.py``); hier stehen die zwei Formeln, die die
Route daraus bildet — eine Differenz und eine Quote (Rechenstellen-Regel: beides gehört in den Layer).
"""

from __future__ import annotations

from typing import Iterable, Optional

from backend.core.berechnungen.ergebnis import quote


def restverbrauch_kwh(gesamtverbrauch_kwh: Optional[float], getrennt_kwh: Iterable[Optional[float]]) -> Optional[float]:
    """Restverbrauch = Gesamtverbrauch − Σ der getrennt ausgewiesenen Verbraucher (Wärmepumpe, Wallbox, sonstige
    Verbraucher). Fehlt ein Eingang (``None``), gibt es keinen Rest (Harte Regel Nr. 6: ein fehlender Wert geht nie als 0
    in eine Rechnung). Ungerundet; ein negativer Rest wird zurückgegeben — der Aufrufer zeigt ihn nicht als Balken."""
    if gesamtverbrauch_kwh is None:
        return None
    teile = list(getrennt_kwh)
    if any(t is None for t in teile):
        return None
    return gesamtverbrauch_kwh - sum(teile)


def kategorie_anteil_prozent(kwh: Optional[float], bezug_kwh: Optional[float]) -> Optional[float]:
    """Anteil eines Balkens in % (eine Nachkommastelle) an seinem Bezug — Erzeugung: Σ der gezeigten Erzeugungs-Balken,
    Verbrauch: der Gesamtverbrauch der Monats-Fakten. ``None`` ohne Bezug oder bei Bezug ≤ 0."""
    q = quote(kwh, bezug_kwh, nur_positiver_nenner=True)
    return round(q, 1) if q is not None else None
