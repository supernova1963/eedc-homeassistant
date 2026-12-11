"""Spanne der Prognose aus den eigenen Vortagsfehlern («App: Prognose-Seiten» C3, Regelblatt K3-5).

**Regel.** Eine eigene Spanne der eedc-Prognose zeigt eedc erst, wenn genug gemessene Tage vorliegen: je Tag mit
Tagesvergleich, gemessenem Ist ``I`` und Vorhersage ``V > 0`` das Verhältnis ``r = I ÷ V``; über die jüngsten
:data:`SPANNE_MAX_TAGE` solchen Tage (mindestens :data:`SPANNE_MIN_TAGE`, sonst keine Spanne) ``u`` = 10. Perzentil und
``o`` = 90. Perzentil von ``r`` (lineare Interpolation zwischen den Rängen). Spanne des Tages ``[V_T × u; V_T × o]`` mit dem
Modell-Tageswert ``V_T``, eine Nachkommastelle, die untere Grenze nicht unter 0; Band je Stunde ``Slot × u`` und
``Slot × o``. *Grund:* eine Spanne ist eine Aussage über die Treffsicherheit an dieser Anlage — sie braucht eigene,
gemessene Tage und keine Wetterklasse, die nirgends gespeichert ist.

**Kappung je Stunde** (Stufen-Blatt C3, Gesetzt 2): wo das Profil der Prognose an einer Wechselrichter-Grenze gekappt ist,
wird das Band derselben Stunde an derselben Grenze gekappt (:func:`band_je_stunde`, ``grenzen``); die Spanne des Tages
bleibt ungekappt (sie ist aus gemessenen Tagessummen gebildet, die Kappung steckt im Ist).

Was die Tage sind (welcher Stand ``V`` ist, welches Ist, welche Tage keinen Tagesvergleich haben), sammelt der Service
``services/prognose_spanne_lage.py``; hier stehen nur die Formeln. Schwester: ``prognose_genauigkeit.py`` (Güte, K3-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

#: Unter so vielen Tagen zeigt eedc keine eigene Spanne (K3-5 Punkt 2).
SPANNE_MIN_TAGE: int = 60
#: Die jüngsten so vielen Tage bilden die Spanne.
SPANNE_MAX_TAGE: int = 90
#: Die Perzentile der unteren und der oberen Grenze (K3-5 Punkt 2).
SPANNE_UNTEN_PERZENTIL: float = 10.0
SPANNE_OBEN_PERZENTIL: float = 90.0


@dataclass(frozen=True)
class SpanneFaktoren:
    """Die zwei Faktoren der Spanne (``u``, ``o``) und die Zahl der Tage, aus denen sie gebildet sind."""

    unten: float
    oben: float
    tage: int


def perzentil(werte: Sequence[float], p: float) -> float:
    """Das ``p``-te Perzentil (0 … 100) mit linearer Interpolation zwischen den Rängen: Rang ``(n − 1) · p ÷ 100`` der
    aufsteigend sortierten Werte (die übliche Lesart, wie ``numpy.percentile`` mit ``linear``). Leere Folge ⇒ ``ValueError``."""
    if not werte:
        raise ValueError("perzentil: keine Werte")
    s = sorted(float(w) for w in werte)
    rang = (len(s) - 1) * p / 100.0
    unten = int(rang)
    oben = min(unten + 1, len(s) - 1)
    return s[unten] + (s[oben] - s[unten]) * (rang - unten)


def spanne_faktoren(paare: Sequence[tuple[Optional[float], Optional[float]]]) -> Optional[SpanneFaktoren]:
    """``u`` und ``o`` aus ``(Ist, Vorhersage)`` je Tag, **ältester Tag zuerst**. Ein Paar zählt mit Ist (auch 0) und
    Vorhersage über 0; davon die jüngsten :data:`SPANNE_MAX_TAGE`. Weniger als :data:`SPANNE_MIN_TAGE` ⇒ ``None``."""
    r = [float(i) / float(v) for i, v in paare if i is not None and v is not None and v > 0 and i >= 0]
    r = r[-SPANNE_MAX_TAGE:]
    if len(r) < SPANNE_MIN_TAGE:
        return None
    return SpanneFaktoren(unten=perzentil(r, SPANNE_UNTEN_PERZENTIL), oben=perzentil(r, SPANNE_OBEN_PERZENTIL), tage=len(r))


def spanne_kwh(vorhersage_kwh: Optional[float], f: Optional[SpanneFaktoren]) -> Optional[tuple[float, float]]:
    """Die Spanne eines Tages ``(unten, oben)`` in kWh: ``V × u`` und ``V × o``, eine Nachkommastelle, unten nicht unter
    0. ``None`` ohne Vorhersage oder ohne Faktoren."""
    if vorhersage_kwh is None or f is None:
        return None
    return round(max(0.0, vorhersage_kwh * f.unten), 1), round(max(0.0, vorhersage_kwh * f.oben), 1)


def band_je_stunde(
    slots: Sequence[Optional[float]], f: SpanneFaktoren, grenzen: Optional[Sequence[Optional[float]]] = None,
) -> tuple[list[Optional[float]], list[Optional[float]]]:
    """Das Band je Stunde ``(unten, oben)``: Slot × ``u`` und × ``o`` (kWh, zwei Nachkommastellen; ``None``-Slot ⇒
    ``None``). ``grenzen`` (Gesetzt 2): je Slot die Grenze, an der das Profil gekappt ist, sonst ``None`` — dort steht das
    Band höchstens auf der Grenze (beide Ränder, damit unten nie über oben liegt)."""
    unten: list[Optional[float]] = []
    oben: list[Optional[float]] = []
    for h, s in enumerate(slots):
        if s is None:
            unten.append(None)
            oben.append(None)
            continue
        g = grenzen[h] if grenzen is not None and h < len(grenzen) else None
        u, o = max(0.0, s * f.unten), max(0.0, s * f.oben)
        if g is not None:
            u, o = min(u, g), min(o, g)
        unten.append(round(u, 2))
        oben.append(round(o, 2))
    return unten, oben
