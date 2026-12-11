"""Nachführung «Rest heute» aus dem gemessenen Vormittag — Faktor und SOLL bis zur IST-Grenze (Päckchen CC, 9.11.2026).

**Regel (Konzept `konzept-prognose-nachfuehrung-rest-heute-2026-11-09.md` §3, Variante K):**

    r = IST_bisher ÷ SOLL_bisher       (wie gut trifft der Tag bisher)
    w = SOLL_bisher ÷ SOLL_Tag          (welcher Anteil des Tages-SOLL ist schon vorbei)
    f = clip(1 + (r − 1) · √w, 0,4, 1,6)

Der Rest des Tages wird mit ``f`` skaliert; am Morgen (kleines ``w``) wirkt die Abweichung gedämpft, am Nachmittag fast voll.

**Herkunft:** gemessen Winterborn 1.9.–8.11.2026 (69 Tage), Backtest gegen die HA-Langzeitstatistik der Sensoren «PV-Prognose
heute»/«Rest heute» und das IST je Stunde (Werkzeug ``refactoring-werkzeug/nachfuehrung-backtest-2026-11-09/backtest.py``):
MAE des Tagesendwerts im Okt/Nov um 10–14 Uhr 28,6/24,7/19,7/14,6/10,6 % ⇒ 24,4/19,6/17,5/12,6/9,4 %, Nebeltage halbiert,
September ≤ 1,5 Punkte schlechter um 10 Uhr. Die volle Nachführung (``f = r``) verschlechterte den September deutlich.

**Annahmen** (benannt, nicht gemessen optimiert): die Klemme 0,4…1,6 (ein Vormittag sagt nicht mehr als «Faktor 2,5 daneben»),
die Schwellen ``SOLL_bisher ≥ 1 kWh`` und ``w ≥ 10 %`` (Morgen-Rauschen: zwei Zehntel kWh entscheiden sonst über den Tag).

**SOLL bis zur IST-Grenze** (:func:`soll_bisher_kwh`): Σ der Prognose-Slots bis **einschließlich** dem höchsten Slot, der einen
IST-Wert beigesteuert hat (N-544, ``prognose_kanon.KanonPrognose.ist_bisher_bis_slot``) — dieselbe Grenze wie das IST, nicht die
Uhr. Die Funktion ist die eine Stelle dieser Summe; die Abweichungs-Ampel des HA-Exports (``anlage_steuerung._abweichungs_ampel``)
liest sie ebenso.

**«heute (nachgeführt)» an der Grenze** (:func:`heute_nachgefuehrt_kwh`, N-835, Entscheid Gernot 5.12.2026): IST bis zur
Messgrenze + Prognose-Slots **nach** der Messgrenze × Faktor — nicht «+ Rest ab der Uhr». Eine Formel für den Kanon, die
Live-Sicht mit fremder Quelle und *Auswertungen → Prognose* («Verbleibend», ``routes/prognosen._tagesprojektion``).
"""

from __future__ import annotations

import math
from typing import Iterable, Optional, Sequence

#: Annahme: so weit darf der Vormittag den Rest höchstens verschieben (Faktor 0,4 … 1,6).
NACHFUEHR_KLEMME: tuple[float, float] = (0.4, 1.6)
#: Annahme: unter 1 kWh SOLL bisher ist das Verhältnis IST/SOLL Rauschen — kein Faktor.
NACHFUEHR_MIN_SOLL_KWH: float = 1.0
#: Annahme: unter 10 % des Tages-SOLL (früher Morgen) bleibt der Rest das Modell.
NACHFUEHR_MIN_ANTEIL: float = 0.10
#: Annahme: ab ±5 % Verschiebung nennt die Live-Sicht die Nachführung in einem Satz — darunter ist es Rauschen
#: (dieselbe Schwelle wie der Abweichungs-Hinweis daneben).
NACHFUEHR_HINWEIS_AB: float = 0.05


def nachfuehr_faktor(
    ist_bisher_kwh: Optional[float],
    soll_bisher_kwh: Optional[float],
    soll_tag_kwh: Optional[float],
    *,
    klemme: tuple[float, float] = NACHFUEHR_KLEMME,
    min_soll_kwh: float = NACHFUEHR_MIN_SOLL_KWH,
    min_anteil: float = NACHFUEHR_MIN_ANTEIL,
) -> float:
    """Der Nachführ-Faktor ``f = clip(1 + (r − 1)·√w, klemme)`` — ``1.0``, wo der Vormittag nichts sagt.

    ``1.0`` ohne IST-Messung (``ist_bisher_kwh is None``), ohne SOLL, bei ``soll_bisher_kwh < min_soll_kwh``,
    ``soll_tag_kwh <= 0`` oder ``w < min_anteil``. Eine gemessene 0 kWh ist ein Wert (ADR-002/P4) und ergibt die untere Klemme.
    """
    if ist_bisher_kwh is None or soll_bisher_kwh is None or soll_tag_kwh is None:
        return 1.0
    if soll_tag_kwh <= 0 or soll_bisher_kwh < min_soll_kwh:
        return 1.0
    w = soll_bisher_kwh / soll_tag_kwh
    if w < min_anteil:
        return 1.0
    r = ist_bisher_kwh / soll_bisher_kwh
    f = 1.0 + (r - 1.0) * math.sqrt(min(w, 1.0))
    unten, oben = klemme
    return max(unten, min(oben, f))


def soll_bisher_kwh(slots: Optional[Sequence[Optional[float]]], bis_slot: Optional[int]) -> Optional[float]:
    """Σ ``slots[:bis_slot + 1]`` — das SOLL bis zur IST-Grenze (N-544-Regel, inklusive). ``None`` ohne Grenze oder Slots.

    ``None``-Slots zählen als 0 (wie die Ampel bisher). Ein negativer ``bis_slot`` (Uhr-Rückfall vor 01:00) ergibt 0.
    """
    if bis_slot is None or not slots:
        return None
    return sum(float(v or 0.0) for v in slots[: max(0, int(bis_slot) + 1)])


def messgrenze_slot(
    slots_kw: Sequence[Optional[float]], buendel_stunden: Iterable[int] = (),
) -> Optional[int]:
    """Die Messgrenze (N-544): der höchste Slot, der einen IST-Wert beigesteuert hat — ``None`` ohne Messung.

    Ein Slot mit Wert (auch eine gemessene 0) zählt; ein gebündelter Slot (Zählerlücke wie HA) trägt Energie in der
    Summe, also reicht die Summe bis zu ihm. Die Grenze ist ein Backward-Index (Slot h = [h−1, h)), nicht die Uhr.
    """
    return max([h for h, v in enumerate(slots_kw) if v is not None] + list(buendel_stunden), default=None)


def heute_nachgefuehrt_kwh(
    ist_bis_grenze_kwh: Optional[float],
    slots: Optional[Sequence[Optional[float]]],
    bis_slot: Optional[int],
    faktor: float = 1.0,
) -> Optional[float]:
    """«heute (nachgeführt)» = IST bis zur Messgrenze + ``faktor`` × Σ Prognose-Slots **nach** der Messgrenze (N-835).

    Die Grenze, nicht die Uhr: die Stunde(n) zwischen der letzten Messstunde und jetzt sind noch nicht gemessen und
    tragen deshalb die (nachgeführte) Prognose — vorher fielen sie zwischen «IST bis Grenze» und «Rest ab Uhr» heraus,
    und die Zahl lag tagsüber um ein bis zwei Stunden Erzeugung zu niedrig. Ohne Messgrenze (``bis_slot is None``,
    noch keine Messung) zählen alle Slots. ``None``-Slots zählen als 0; ``None`` ohne Profil (eine Quelle ohne
    Stundenwerte bekommt keinen Tageswert). ``faktor`` ist der Nachführ-Faktor des eedc-Rests, 1,0 für fremde Quellen
    und die Spalten von «Verbleibend» in *Auswertungen → Prognose*. «Rest heute» bleibt an der Uhr (``prognose_kanon.rest_aus_slots``).
    """
    if not slots:
        return None
    ab = 0 if bis_slot is None else max(0, int(bis_slot) + 1)
    nach_grenze = sum(float(v) for v in slots[ab:] if v is not None)
    return round((ist_bis_grenze_kwh or 0.0) + nach_grenze * faktor, 1)


def rest_nachgefuehrt_kwh(rest_modell_kwh: Optional[float], faktor: float) -> Optional[float]:
    """Der nachgeführte Rest ``round(rest × f, 1)`` — ``None`` bleibt ``None`` (kein Profil, kein Rest)."""
    if rest_modell_kwh is None:
        return None
    return round(rest_modell_kwh * faktor, 1)


def nachfuehr_prozent(faktor: Optional[float], *, ab: float = NACHFUEHR_HINWEIS_AB) -> Optional[int]:
    """Die Verschiebung des Rests in ganzen Prozent ``round((f − 1) · 100)`` — ``None`` ohne Faktor oder unter ``ab``.

    Für den Satz der Live-Sicht («Rest nach dem bisherigen Tag um 18 % gesenkt»); der Client zeigt, er rechnet nicht.
    """
    if faktor is None or abs(faktor - 1.0) < ab:
        return None
    return round((faktor - 1.0) * 100)


def slots_nachgefuehrt(
    slots: Optional[Sequence[Optional[float]]], faktor: Optional[float], ab_slot: Optional[int],
) -> Optional[list[Optional[float]]]:
    """Die Prognose-Slots ab ``ab_slot`` × ``faktor``, davor unverändert — die Eingangsreihe der Speicher-Simulation
    («Speicher voll um», Entscheid Master H-N2: sie folgt dem nachgeführten Rest wie «Rest heute»).

    ``None``-Slots bleiben ``None``; ohne Faktor, ohne Startslot oder bei ``faktor == 1.0`` dieselbe Reihe (bitgleich).
    """
    if slots is None:
        return None
    if faktor is None or ab_slot is None or faktor == 1.0:
        return list(slots)
    return [v if (v is None or h < ab_slot) else v * faktor for h, v in enumerate(slots)]


# ── Lage-Satz («App: Prognose-Seiten» C3, Regelblatt K3-7) ─────────────────────────────────────────────────────────────
#
# «Heller als vorhergesagt», «Wie vorhergesagt» oder «Trüber als vorhergesagt»: das gemessene Ist bis zur Messgrenze
# gegen das, was der Stand «Morgen» der Seiten-Quelle für dieselben Stunden vorhergesagt hat (Soll = Σ der Slots des
# Morgen-Profils bis einschließlich Messgrenze, :func:`soll_bisher_kwh`). Welche Lage keinen Satz bekommt, weil Stand,
# Profil oder Messgrenze fehlen oder das Ist an diesem Tag nicht die PV meint, entscheidet der Sammler
# (``services/prognose_spanne_lage.py``); hier nur die Schwellen.

#: Ab so viel Abweichung (±20 %) heißt der Satz «heller» bzw. «trüber» (F-10, Gernot 10.12.2026: wie empfohlen).
LAGE_SCHWELLE: float = 0.20
#: Unter 1 kWh Soll bis zur Messgrenze ist das Verhältnis Rauschen — kein Satz.
LAGE_MIN_SOLL_KWH: float = 1.0
#: Kein Satz, solange das Soll bis zur Messgrenze unter 20 % des Tageswerts des Morgen-Stands liegt (F-10: am frühen
#: Vormittag liegt die Prognose an der gemessenen Anlage systematisch zu hoch — der Satz hieße sonst «trüber» wegen des
#: Modells, nicht wegen des Himmels).
LAGE_MIN_ANTEIL: float = 0.20
LAGE_HELLER, LAGE_WIE_VORHERGESAGT, LAGE_TRUEBER = "heller", "wie_vorhergesagt", "trueber"


def lage_satz(ist_kwh: Optional[float], soll_kwh: Optional[float], tag_kwh: Optional[float]) -> Optional[str]:
    """Der Lage-Satz (K3-7): ``v = Ist ÷ Soll``; ``v ≥ 1 + s`` ⇒ :data:`LAGE_HELLER`, ``v ≤ 1 − s`` ⇒ :data:`LAGE_TRUEBER`,
    sonst :data:`LAGE_WIE_VORHERGESAGT`. ``None`` (kein Satz) ohne Ist, Soll oder Tageswert, bei ``Soll <``
    :data:`LAGE_MIN_SOLL_KWH` und solange ``Soll <`` :data:`LAGE_MIN_ANTEIL` × Tageswert des Morgen-Stands."""
    if ist_kwh is None or soll_kwh is None or tag_kwh is None:
        return None
    if soll_kwh < LAGE_MIN_SOLL_KWH or soll_kwh < LAGE_MIN_ANTEIL * tag_kwh:
        return None
    v = ist_kwh / soll_kwh
    if v >= 1.0 + LAGE_SCHWELLE:
        return LAGE_HELLER
    if v <= 1.0 - LAGE_SCHWELLE:
        return LAGE_TRUEBER
    return LAGE_WIE_VORHERGESAGT
