"""E-Mobilitäts-Aggregate — Ø Verbrauch (kWh/100 km).

Single Source of Truth für die „Ø Verbrauch (kWh/100 km)"-KPI des E-Autos.
Dieselbe Kennzahl erscheint im E-Auto-Dashboard, im Monatsbericht und in der
Komponenten-Auswertung — alle drei MÜSSEN diesen Helper nutzen, sonst driften
die Karten auseinander (Anlass 2026-06-05: Cockpit→E-Auto zeigte 0,0 kWh/100 km,
weil es nur den gemessenen `verbrauch_kwh` durch km teilte, während Monatsbericht
und Komponenten aus der Ladung rechneten — derselbe Wert, zwei Formeln).

Quellen-Vorrang:
  1. **Gemessener Fahrverbrauch** (`verbrauch_kwh`) — exakt, wenn ein
     Verbrauchs-/Trip-Zähler gepflegt ist.
  2. **Sonst Näherung aus der Ladung** (`ladung_kwh ÷ km`) — funktioniert ohne
     Verbrauchssensor, ÜBERSCHÄTZT aber den echten Fahrverbrauch: die an der
     Wallbox gemessene (AC-)Ladung enthält Ladeverluste (~10–15 % AC→Akku),
     blendet SoC-Drift (Akkustand Monatsanfang ≠ -ende) und nicht erfasste
     Fremdladung aus. Für reine Heim-Lader ein guter Proxy, sonst verzerrt —
     deshalb wird die Quelle mitgegeben und in der UI ehrlich gelabelt.
  3. **Keine Basis** (kein Verbrauch, keine Ladung oder km = 0) → ``None``
     („—", NICHT 0,0 — eine erfundene Null ist irreführend).

Hintergrund `verbrauch_kwh`-Überladung: docs/BERECHNUNGEN.md «Heimladung und Fahrverbrauch — zwei
verschiedene Mengen (ab N-555)», docs/EMOBILITAET.md §3 und §4.8.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional

# Quellen-Marker für die UI (ehrliches Label je nach Berechnungsbasis). ``gemessen`` meint hier den
# Fahrverbrauch («Verbrauch» am E-Auto) als Basis — nicht die Heimladung (docs/EMOBILITAET.md §8).
QUELLE_GEMESSEN = "gemessen"
QUELLE_LADUNG = "ladung"
QUELLE_KEINE = "keine"


@dataclass
class EffizienzWert:
    """Ø Verbrauch (kWh/100 km) plus Herkunft der Berechnungsbasis."""

    wert: Optional[float]   # kWh/100 km — None, wenn keine Basis vorliegt
    quelle: str             # QUELLE_GEMESSEN | QUELLE_LADUNG | QUELLE_KEINE
    #: N-557: die **Menge**, aus der ``wert`` gebildet ist (gemessener
    #: Fahrverbrauch bzw. Heim + Extern) — ``None`` ohne Basis. Ein Zeitraum
    #: summiert diese Mengen und ihre km, statt Quoten zu mitteln oder die
    #: Ladung neu zu teilen (``eauto_effizienz_zeitraum``).
    basis_kwh: Optional[float] = None
    #: Die km, die zu ``basis_kwh`` gehören (0 ohne Basis).
    km: float = 0.0


def eauto_effizienz_100km(
    verbrauch_kwh: float,
    ladung_kwh: float,
    km: float,
) -> EffizienzWert:
    """Ø Verbrauch in kWh/100 km mit Quellen-Vorrang (gemessen vor Ladung).

    Args:
        verbrauch_kwh: Summe gemessener Fahrverbrauch im Zeitraum.
        ladung_kwh: Summe geladener Energie im Zeitraum (Heim + Extern).
        km: Gefahrene Kilometer im Zeitraum.

    Returns:
        EffizienzWert mit ``wert`` (kWh/100 km, ``None`` wenn keine Basis) und
        ``quelle``. Vorrang: gemessener Verbrauch > Ladungs-Näherung > keine.
        Klemmt bewusst NICHT (Diagnose statt stillem Cap).
    """
    if km <= 0:
        return EffizienzWert(None, QUELLE_KEINE)
    if verbrauch_kwh and verbrauch_kwh > 0:
        return EffizienzWert(
            verbrauch_kwh / km * 100.0, QUELLE_GEMESSEN, float(verbrauch_kwh), float(km),
        )
    if ladung_kwh and ladung_kwh > 0:
        return EffizienzWert(
            ladung_kwh / km * 100.0, QUELLE_LADUNG, float(ladung_kwh), float(km),
        )
    # km ohne jede Energiemenge: keine Basis, aber die km bleiben sichtbar — der
    # Zeitraum braucht sie für „gemessen nur, wenn JEDER Monat mit km gemessen ist".
    return EffizienzWert(None, QUELLE_KEINE, None, float(km))


def eauto_effizienz_zeitraum(monate: Iterable[EffizienzWert]) -> EffizienzWert:
    """Ø Verbrauch über einen Zeitraum: **Σ Monatswerte ÷ Σ km** (N-557, Konzept Regel 10).

    Jeder Monat entscheidet für sich (``eauto_effizienz_100km``: gemessener
    Fahrverbrauch vor Heim + Extern); der Zeitraum summiert die **Mengen** und die
    km dieser Monate. So bleibt ein Jahr, dessen Verbrauchssensor erst im Juli
    kam, richtig: Januar–Juni tragen ihre Ladungs-Näherung bei, Juli–Dezember
    ihren gemessenen Fahrverbrauch.

    ⛔ **Warum nicht mehr ``eauto_effizienz_100km(Σ Fahrverbrauch, Σ Ladung, Σ km)``.**
    So rechneten Übersicht, Auswertungen und Hub bis 25.09.2026: sobald irgendein
    Monat einen Fahrverbrauch trug, wurde **nur** dieser durch die km **aller**
    Monate geteilt — im Beispiel oben die halbe Jahresmenge durch die ganzen
    Jahres-km, also rund die Hälfte des echten Werts, beschriftet „gemessen".

    Monate ohne Basis (keine km, oder km ohne jede Energiemenge) zählen weder im
    Zähler noch im Nenner; ein Monat mit km, aber ohne Energiemenge, verdünnte die
    Quote sonst. **„gemessen"** steht nur, wenn **jeder** Monat mit km gemessen ist
    — sonst „ladung" (Näherung über die Ladung). Beides ist die Auslegung des
    Konzeptsatzes „Summe der Monatswerte geteilt durch die Summe der Kilometer"
    (Bericht N-555, offene Frage F-2).
    """
    monate = list(monate)
    beitraege = [m for m in monate if m.basis_kwh is not None and m.km > 0]
    km = sum(m.km for m in beitraege)
    if km <= 0:
        return EffizienzWert(None, QUELLE_KEINE)
    basis = sum(m.basis_kwh for m in beitraege)
    alle_gemessen = all(m.quelle == QUELLE_GEMESSEN for m in monate if m.km > 0)
    return EffizienzWert(
        basis / km * 100.0,
        QUELLE_GEMESSEN if alle_gemessen else QUELLE_LADUNG,
        basis,
        km,
    )


def eauto_effizienz_anlage(
    autos: Iterable[EffizienzWert], extern_ohne_auto_kwh: float = 0.0,
) -> EffizienzWert:
    """Ø Verbrauch der **Anlage** in einem Monat aus den Werten **je Auto** (N-873, Entscheid Gernot 13.12.2026).

    Dieselbe Regel wie ``eauto_effizienz_zeitraum`` eine Ebene tiefer (N-557 über Monate, hier über Autos): jedes
    Auto entscheidet für sich (``eauto_effizienz_100km`` mit SEINEM Fahrverbrauch, SEINER Heim- + Extern-Ladung und
    SEINEN km — so rechnen Hub und HA-Sensor je Auto). Die Anlage summiert **Basis-Menge und km nur der Autos mit
    Basis** (km > 0 und eine Energiemenge); ein Auto ohne Basis fällt aus Zähler **und** Nenner.

    ⛔ **Warum nicht ``eauto_effizienz_100km(Σ Fahrverbrauch, Σ Ladung, Σ km)``** (so bis 13.12.2026, Issue #453): die
    Ladung eines Autos ohne km stand im Zähler ohne seinen Nenner (37,5 statt 35,7), und ein gemessener Fahrverbrauch
    eines Autos wurde durch die km aller Autos geteilt (26,6 «gemessen» statt 28,2).

    **„gemessen"** nur, wenn jedes Auto mit Basis gemessen ist, sonst „ladung". ``extern_ohne_auto_kwh`` — die externe
    Ladung an der Wallbox-Zeile (Altbestand, gehört zu keinem Auto) — zählt in den Zähler, solange mindestens ein
    Auto mit Basis über die Ladung rechnet; rechnen alle über gemessenen Fahrverbrauch, bleibt sie draußen
    (Fahrverbrauch vor Ladung). Ohne Auto mit Basis: ``None`` mit den km aller Autos (der Zeitraum braucht sie für
    „gemessen nur, wenn jeder Monat mit km gemessen ist").
    """
    autos = list(autos)
    beitraege = [a for a in autos if a.basis_kwh is not None and a.km > 0]
    km = sum(a.km for a in beitraege)
    if km <= 0:
        return EffizienzWert(None, QUELLE_KEINE, None, float(sum(a.km for a in autos)))
    basis = sum(a.basis_kwh for a in beitraege)
    alle_gemessen = all(a.quelle == QUELLE_GEMESSEN for a in beitraege)
    if not alle_gemessen and extern_ohne_auto_kwh and extern_ohne_auto_kwh > 0:
        basis += extern_ohne_auto_kwh
    return EffizienzWert(
        basis / km * 100.0,
        QUELLE_GEMESSEN if alle_gemessen else QUELLE_LADUNG,
        basis,
        km,
    )


def eauto_effizienz_monat(
    *,
    fahrverbrauch_je_auto: Mapping[int, float],
    heimladung_je_auto: Mapping[int, float],
    extern_je_auto: Mapping[int, float],
    km_je_auto: Mapping[int, float],
    extern_ohne_auto_kwh: float = 0.0,
) -> EffizienzWert:
    """Ø Verbrauch der Anlage in einem Monat aus den Mengen je Auto (``inv_id →``) — N-873.

    Je Auto ``eauto_effizienz_100km(Fahrverbrauch, Heim + Extern, km)``, darüber ``eauto_effizienz_anlage``. Die Autos
    sind die Vereinigung der Schlüssel (aufsteigend nach ``inv_id``, damit die Summe in fester Reihenfolge entsteht).
    """
    ids = sorted(set(fahrverbrauch_je_auto) | set(heimladung_je_auto) | set(extern_je_auto) | set(km_je_auto))
    return eauto_effizienz_anlage(
        (
            eauto_effizienz_100km(
                fahrverbrauch_je_auto.get(i) or 0.0,
                (heimladung_je_auto.get(i) or 0.0) + (extern_je_auto.get(i) or 0.0),
                km_je_auto.get(i) or 0.0,
            )
            for i in ids
        ),
        extern_ohne_auto_kwh,
    )
