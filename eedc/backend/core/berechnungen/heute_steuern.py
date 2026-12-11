"""Formeln der Seite «Heute steuern» («App: Prognose-Seiten», Stufe C3, Regelblätter K3-6 und K3-11).

**Überschuss vor dem Auto** (K3-6): der erwartete Überschuss, wenn das Auto heute nicht lädt. Je Stunde
``Verbrauch ohne Auto = max(0; Verbrauch − Wallbox-Anteil)`` und ``Überschuss vor dem Auto = Σ max(0; PV − Verbrauch ohne
Auto)``, eine Nachkommastelle. ``Verbrauch`` ist die Verbrauchsprognose der Stunde (dieselbe Reihe wie «Überschuss-Prognose
heute»), ``Wallbox-Anteil`` der gelernte Anteil «Wallbox und E-Auto-Heimladung» (``services/live_verbrauchsprofil_service.py``,
Lücken-Regel dort). *Grund:* das Verbrauchsprofil enthält das Laden der letzten Tage; an Tagen ohne Ladung steht der
Überschuss damit zu niedrig. Mit einem Anteil von 0 in jeder Stunde ist der Wert der Überschuss selbst.

**«Heute gibt es nichts zu verschieben»** (K3-11): ``nichts_zu_verschieben = (kein Fenster mit Ersparnis > 0) UND (erwarteter
Überschuss < NICHTS_ZU_VERSCHIEBEN_SCHWELLE_KWH)``. «Erwarteter Überschuss» ist der Überschuss vor dem Auto, wo es ihn gibt,
sonst die Überschuss-Prognose heute (die Wahl trifft der Aufrufer); ohne ihn (kein Verbrauchsprofil) ``None`` — dann zeigt die
Seite den Satz zur fehlenden Grundlage, nicht «nichts zu verschieben». «Ersparnis» je Fenster: ``ersparnis_cent_vs_jetzt``
der Fenster mit Dauer bzw. ``ersparnis_cent_vs_profil`` des Heizfensters aus demselben Sensor-Lauf; ``None`` zählt nicht.

Leser: ``services/verbrauchsprognose_heute.ueberschuss_vor_dem_auto`` (K3-6), ab Stufe C3 Sitzung 6 die Route «Heute steuern»
(K3-9). Kein Sensor. Schwester: ``fenster.py`` (Überschuss-Blöcke, Fenster).
"""

from __future__ import annotations

from typing import Iterable, Optional, Sequence

#: Unter diesem erwarteten Überschuss des Tages (kWh) und ohne günstigeres Fenster zeigt die Seite «Heute gibt es nichts zu
#: verschieben» (K3-11 Punkt 2; gezählt an der Größe «vor dem Auto», Gegenprüfung GP-13, Frage F-18).
NICHTS_ZU_VERSCHIEBEN_SCHWELLE_KWH: float = 3.0


def verbrauch_ohne_auto_kwh(verbrauch: Sequence[float], wallbox_anteil: Sequence[float]) -> list[float]:
    """Je Stunde ``max(0; Verbrauch − Wallbox-Anteil)`` über die gemeinsame Länge der zwei Reihen."""
    n = min(len(verbrauch), len(wallbox_anteil))
    return [max(0.0, float(verbrauch[i]) - float(wallbox_anteil[i])) for i in range(n)]


def ueberschuss_vor_dem_auto_kwh(pv: Sequence[float], verbrauch: Sequence[float],
                                 wallbox_anteil: Sequence[float]) -> float:
    """``Σ max(0; PV − Verbrauch ohne Auto)`` je Stunde über die gemeinsame Länge der drei Reihen, eine Nachkommastelle."""
    ohne_auto = verbrauch_ohne_auto_kwh(verbrauch, wallbox_anteil)
    n = min(len(pv), len(ohne_auto))
    return round(sum(max(0.0, float(pv[i]) - ohne_auto[i]) for i in range(n)), 1)


def nichts_zu_verschieben(ersparnisse_cent: Iterable[Optional[float]],
                          erwarteter_ueberschuss_kwh: Optional[float]) -> Optional[bool]:
    """K3-11: ``True``, wenn kein Fenster eine Ersparnis über 0 hat und der erwartete Überschuss unter der Schwelle liegt;
    ``None`` ohne erwarteten Überschuss (keine Grundlage)."""
    if erwarteter_ueberschuss_kwh is None:
        return None
    kein_guenstigeres_fenster = not any(e is not None and e > 0 for e in ersparnisse_cent)
    return kein_guenstigeres_fenster and erwarteter_ueberschuss_kwh < NICHTS_ZU_VERSCHIEBEN_SCHWELLE_KWH
