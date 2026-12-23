"""Ø-Bezugspreis eines Monats mit Tarifwechsel, nach Tagen gewichtet (N-887, #455).

Der Tarif eines Monats gilt mit dem Stichtag Monatserster (ADR-002/P8); ein Wechsel zur Monatsmitte wirkt deshalb erst im
Folgemonat. Diese Formel ändert daran nichts — sie liefert nur den **Vorschlag** für das Feld «Ø Strompreis», den der
Anwender bewusst übernimmt: je Tag Netzbezug × Arbeitspreis dieses Tages, geteilt durch den Netzbezug des Monats.
"""

from __future__ import annotations

from typing import Iterable, Optional


def tagesgewichteter_arbeitspreis_cent(tage: Iterable[tuple[float, float]]) -> Optional[float]:
    """``Σ(Netzbezug × Arbeitspreis) ÷ Σ Netzbezug`` in ct/kWh über ``(kWh, ct/kWh)`` je Tag; ohne Netzbezug ``None``."""
    menge = kosten = 0.0
    for kwh, cent in tage:
        menge += kwh
        kosten += kwh * cent
    return kosten / menge if menge > 0 else None
