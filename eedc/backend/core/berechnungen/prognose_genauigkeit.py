"""Prognose-Genauigkeit — der relative Tagesfehler und sein Mittel (MAE/MBE).

**Warum das seit dem 21.09.2026 im Layer steht.** Die Rechnung lebte bis dahin
ausschließlich als lokale Closure in
``api/routes/prognosen.py::get_prognosen_genauigkeit`` — einer 170-Zeilen-Route,
die daneben Wettersymbole, Ausreißerzählung und drei Quellen aufbereitet. Die
Abweichungs-Ampel des HA-Exports (S3/P6) braucht dieselbe Zahl als **Schwelle**.
Sie dort nachzubauen hieße: die Auswertung *Prognose-Genauigkeit* und der Sensor
*Prognose-Abweichung auffällig* nennen denselben mittleren Fehler mit zwei
Formeln. Das ist die Klasse, gegen die ADR-001 geschrieben ist.

**Was hier NICHT steht:** das Laden der Tage. Welche Tage gelten, welche Quelle
gemeint ist und ob Ausreißer ausgeschlossen werden, entscheidet der Aufrufer —
der Layer rechnet.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from typing import Optional, Sequence

#: Unterhalb dieser Tagesmenge sagt ein relativer Fehler nichts mehr aus: bei
#: 0,2 kWh IST wird aus 0,3 kWh Prognose ein Fehler von 150 %, ohne dass an der
#: Prognose etwas falsch wäre. Übernommen aus der Route (``ist_kwh > 0.5``,
#: dort seit der Einführung des Trackings) — hier benannt statt eingestreut.
IST_MINDESTMENGE_KWH: float = 0.5


def relativer_tagesfehler_prozent(
    prognose_kwh: Optional[float], ist_kwh: Optional[float]
) -> Optional[float]:
    """``(Prognose − IST) ÷ IST × 100`` — **vorzeichenbehaftet**.

    Positiv = zu viel vorhergesagt. ``None``, wenn der Tag keine brauchbare
    Grundlage hat: kein IST, ein IST unter :data:`IST_MINDESTMENGE_KWH`, oder
    keine Prognose > 0. **Kein 0** — ein Tag ohne Messung ist kein Tag mit
    perfekter Prognose (ADR-002/P4).

    ⚠ **Das Vorzeichen bleibt erhalten, und zwar bis zum Schluss.** Erst
    :func:`mae_prozent` nimmt den Betrag; :func:`mbe_prozent` braucht das
    Vorzeichen. Wer hier schon absolut rechnete, könnte den systematischen
    Versatz (rechnet eedc grundsätzlich zu hoch?) nicht mehr von der Streuung
    trennen — genau die Unterscheidung, für die #151 die beiden Zahlen
    nebeneinander gestellt hat.
    """
    if ist_kwh is None or ist_kwh <= IST_MINDESTMENGE_KWH:
        return None
    if not prognose_kwh or prognose_kwh <= 0:
        return None
    return (float(prognose_kwh) - float(ist_kwh)) / float(ist_kwh) * 100


def mae_prozent(fehler: Sequence[float]) -> Optional[float]:
    """Mittlerer **absoluter** relativer Fehler, auf eine Nachkommastelle.

    ``None`` bei leerer Reihe — eine 0 hieße „perfekt getroffen".
    """
    werte = list(fehler)
    return round(sum(abs(x) for x in werte) / len(werte), 1) if werte else None


def mbe_prozent(fehler: Sequence[float]) -> Optional[float]:
    """Mittlerer **vorzeichenbehafteter** Fehler (Bias), auf eine Nachkommastelle."""
    werte = list(fehler)
    return round(sum(werte) / len(werte), 1) if werte else None


#: Päckchen CC (Quellen-Empfehlung): so viele Tage mit Tagesfehler braucht eine Quelle, bevor sie verglichen wird.
BESTE_QUELLE_MIN_TAGE: int = 14


def beste_quelle(
    fehler_je_quelle: dict[str, Sequence[float]], *, min_tage: int = BESTE_QUELLE_MIN_TAGE,
) -> Optional[tuple[str, float]]:
    """``(Quelle, MAE)`` der Quelle mit der kleinsten MAE unter denen mit mindestens ``min_tage`` Tagesfehlern.

    ``None``, wenn keine Quelle genug Tage hat. Gleichstand: die erste in der Reihenfolge des Dicts (der Aufrufer legt
    eedc zuerst — bei gleicher MAE empfiehlt eedc keinen Wechsel).
    """
    beste: Optional[tuple[str, float]] = None
    for quelle, fehler in fehler_je_quelle.items():
        werte = list(fehler)
        if len(werte) < min_tage:
            continue
        mae = mae_prozent(werte)
        if mae is not None and (beste is None or mae < beste[1]):
            beste = (quelle, mae)
    return beste


# ── «App: Prognose-Seiten» C3, Regelblätter K3-3 und K3-4: Güte in kWh gegen das gemessene Ist ─────────────────────────
#
# Warum kWh statt Prozent (K3-3 Punkt 1): das Mittel der Tagesprozente oben wächst mit jedem trüben Tag (kleines Ist im
# Nenner) und ist zwischen Quellen mit verschiedenen Tagen nicht vergleichbar. Die Funktionen hier rechnen über Paare
# ``(Prognose, Ist)`` eines Tages; welche Tage gelten (gemeinsame Tage, Tagesvergleich, Stand) entscheidet der Aufrufer.

#: K3-3: unter so vielen gemeinsamen Tagen trägt eine Tabelle «noch nicht belastbar» — die Zahlen stehen trotzdem da.
GUETE_BELASTBAR_AB_TAGEN: int = 20
#: K3-3 «Treffer»: höchstens dieser Anteil des Ist daneben …
TREFFER_ANTEIL: float = 0.25
#: … mindestens aber diese Menge — an einem trüben Tag mit 2 kWh Ist wären 25 % nur 0,5 kWh.
TREFFER_UNTERGRENZE_KWH: float = 1.0


@dataclass(frozen=True)
class GueteKennzahlen:
    """Die vier Kennzahlen einer Zeile der Güte-Tabelle (K3-3 Punkt 2) über ``tage`` Tage."""

    tage: int
    #: Mittel von ``|P − I|`` (kWh, eine Stelle).
    tagesfehler_kwh: float
    #: Mittel von ``P − I`` (kWh, eine Stelle; + = die Prognose lag im Mittel zu hoch).
    schieflage_kwh: float
    #: ``Σ|P − I| ÷ ΣI × 100`` (ganze Prozent); ``None`` bei ``ΣI = 0``.
    fehler_je_ertrag_prozent: Optional[int]
    #: Tage mit ``|P − I| ≤ max(0,25 × I; 1,0 kWh)`` und ihr Anteil (ganze Prozent).
    treffer_tage: int
    treffer_prozent: int


def treffer_toleranz_kwh(ist_kwh: float) -> float:
    """K3-3 «Treffer»: wie weit eine Prognose neben dem Ist liegen darf — ``max(0,25 × I; 1,0 kWh)``. Die eine Stelle der
    Grenze; :func:`ist_treffer` und :func:`treffer_bereich_kwh` lesen sie."""
    return max(TREFFER_ANTEIL * ist_kwh, TREFFER_UNTERGRENZE_KWH)


def ist_treffer(prognose_kwh: float, ist_kwh: float) -> bool:
    """K3-3 «Treffer»: ``|P − I| ≤ max(0,25 × I; 1,0 kWh)``."""
    return abs(prognose_kwh - ist_kwh) <= treffer_toleranz_kwh(ist_kwh)


def treffer_bereich_kwh(ist_kwh: float) -> tuple[float, float]:
    """O-8 «Stände eines Tages» (Treffer-Band im Diagramm, C5): ``(I − Toleranz, I + Toleranz)`` — die Prognosen, die nach
    :func:`ist_treffer` als Treffer zählen, liegen genau in diesem Bereich (Grenzen eingeschlossen). Die untere Grenze kann
    unter 0 liegen (Ist unter 1 kWh); der Aufrufer gibt sie so aus, wie die Regel sie bestimmt."""
    toleranz = treffer_toleranz_kwh(ist_kwh)
    return ist_kwh - toleranz, ist_kwh + toleranz


def guete_kennzahlen(paare: Sequence[tuple[float, float]]) -> Optional[GueteKennzahlen]:
    """Tagesfehler, Schieflage, Fehler ÷ Ertrag und Treffer über die Paare ``(Prognose, Ist)`` je Tag (K3-3 Punkt 2).

    ``None`` ohne Paar — kein Tag ist keine Güte von 0. Gerundet wird erst hier, gerechnet mit den ungerundeten Werten.
    """
    werte = [(float(p), float(i)) for p, i in paare]
    if not werte:
        return None
    n = len(werte)
    summe_betrag = sum(abs(p - i) for p, i in werte)
    summe_ist = sum(i for _, i in werte)
    treffer = sum(1 for p, i in werte if ist_treffer(p, i))
    return GueteKennzahlen(
        tage=n,
        tagesfehler_kwh=round(summe_betrag / n, 1),
        schieflage_kwh=_ohne_minus_null(round(sum(p - i for p, i in werte) / n, 1)),
        fehler_je_ertrag_prozent=round(summe_betrag / summe_ist * 100) if summe_ist > 0 else None,
        treffer_tage=treffer,
        treffer_prozent=round(treffer / n * 100),
    )


#: O-7 «Fehlerkalender» (Route ``guete/kalender``, K3-9): die Stufen eines Tages — «treffer» nach der Treffer-Regel der
#: Güte (:func:`ist_treffer`, Grenzen :data:`TREFFER_ANTEIL` und :data:`TREFFER_UNTERGRENZE_KWH`), sonst «zu_hoch» oder
#: «zu_niedrig» nach dem Vorzeichen von ``P − I``.
KALENDER_STUFEN: tuple[str, ...] = ("treffer", "zu_hoch", "zu_niedrig")


def kalender_tag(prognose_kwh: float, ist_kwh: float) -> tuple[float, str]:
    """O-7: ``(P − I in kWh, eine Stelle; Stufe)`` eines Tages — dieselbe Treffer-Regel wie die Kennzahl «Treffer» der
    Güte-Tabelle, damit Kalender und Tabelle einen Tag gleich einordnen."""
    p, i = float(prognose_kwh), float(ist_kwh)
    if ist_treffer(p, i):
        stufe = "treffer"
    else:
        stufe = "zu_hoch" if p > i else "zu_niedrig"
    return _ohne_minus_null(round(p - i, 1)), stufe


def monatsmittel_je_tag_kwh(monat_kwh: float, jahr: int, monat: int) -> float:
    """K3-3 Vergleichsgröße «langjähriges Monatsmittel»: PVGIS-Monatsertrag ÷ Tage des Monats (A-25, ungerundet)."""
    return float(monat_kwh) / calendar.monthrange(jahr, monat)[1]


def korrektur_nutzen_tag_kwh(
    roh_kwh: Optional[float], korrigiert_kwh: Optional[float], ist_kwh: Optional[float],
) -> Optional[float]:
    """K3-4: ``|roh − I| − |korrigiert − I|`` eines Tages (kWh; + = die gelernte Korrektur brachte die Prognose näher ans
    Ist). ``None``, wenn eine der drei Größen fehlt — dann zählt der Tag nicht."""
    if roh_kwh is None or korrigiert_kwh is None or ist_kwh is None:
        return None
    return abs(float(roh_kwh) - float(ist_kwh)) - abs(float(korrigiert_kwh) - float(ist_kwh))


def mittel_je_tag_kwh(werte: Sequence[float]) -> Optional[float]:
    """Mittel einer Tagesreihe in kWh je Tag, eine Stelle (K3-4 «je Monat»); ``None`` ohne Tag."""
    reihe = list(werte)
    return _ohne_minus_null(round(sum(reihe) / len(reihe), 1)) if reihe else None


def _ohne_minus_null(wert: float) -> float:
    """Eine auf 0 gerundete kleine Minuszahl ist 0,0, nicht «−0,0» (``-0.0 + 0.0 == 0.0``)."""
    return wert + 0.0
