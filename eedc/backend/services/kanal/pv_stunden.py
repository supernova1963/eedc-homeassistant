"""Die PV-Stunden eines Kanal-Tags ohne sonstige Erzeuger — Menge und Spanne der PV-Zähler je Stunde (Fund N-853, Regel
N-852; Entscheid Gernot 9.12.2026 «Fund P2, Regel wie N-852»).

**Warum eine eigene Stelle.** ``pv_kw`` und die Spanne der PV-Achse (``spannen["pv"]``) einer Mischzeile sind
Bilanzgrößen: PV-Module, Balkonkraftwerke **und** Erzeuger hinter dem Zähler (Kategorie ``erzeugung_sonstiges`` — BHKW,
Wind …; ``stunden_adapter.bilanz_felder``, ``spannen.achse_der_kategorie`` → ``pv``). Wer nur die PV braucht — das
Korrekturprofil (Lernen, Stratifizierung) und die Nachführung (``energie_profil/pv_ist_heute.py``, der eine Leser) —, liest
je Stunde eines Kanal-Tags hier:

* ``pv_kwh`` — die Summe der PV-Komponenten der Stunde (``kat_summe["pv"]`` der Komposition W2, ungerundet);
* ``sonstige_kwh`` — die der sonstigen Erzeuger (``kat_summe["erzeugung_sonstiges"]``; ``None`` oder 0: keiner lieferte);
* ``pv_spanne`` — die größte Spanne der **PV-Zähler** (Kategorie ``pv``) mit Zeile in der Stunde, in Stunden (1 ohne),
  wie ``stunden_adapter._spannen_der_stunde`` für die Achse ``pv``, nur ohne die Zähler der sonstigen Erzeuger.

Die Marke eines Erfassungs-Stillstands kommt nicht von hier: ``stillstand.fenster_im_bereich(ohne_kategorien=…)``, gesetzt
vom Leser. Gespeichert wird nichts.

Schwesterdateien: ``stunden_adapter.py`` (die Felder der Mischzeile), ``stunden_leser.py`` (der Kanal-Stundentag),
``stillstand.py`` (die Fenster), ``energie_profil/pv_ist_heute.py`` (der Leser).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.kanal.stunden_leser import GRUPPE_BILANZ, KanalStundentag, kanal_stundentage

#: Die Kategorie der PV-Zähler (PV-Module, Balkonkraftwerke) und die der Erzeuger hinter dem Zähler (``snapshot/keys.py``).
KATEGORIE_PV = "pv"
KATEGORIE_SONSTIGE_ERZEUGUNG = "erzeugung_sonstiges"

_STUNDE = 3600


@dataclass(frozen=True)
class PvStunde:
    """Eine Stunde (Beginn-Raster) eines Kanal-Tags: PV-Menge, Menge der sonstigen Erzeuger, Spanne der PV-Zähler."""

    pv_kwh: Optional[float]
    sonstige_kwh: Optional[float]
    pv_spanne: int


def pv_stunden_des_tags(tag: KanalStundentag) -> Optional[tuple[PvStunde, ...]]:
    """Die 24 Stunden eines Kanal-Stundentags (``None`` ohne Bilanz-Gruppe mit Wahl ``kanal``)."""
    if tag.bilanz is None:
        return None
    gs = tag.gruppen.get(GRUPPE_BILANZ)
    pv = [gs.spannen[e.schluessel] for e in (gs.eintraege if gs is not None else ())
          if e.kategorie == KATEGORIE_PV and e.schluessel in gs.spannen]
    out = []
    for h, kp in enumerate(tag.bilanz.kompositionen):
        kat = kp.kat_summe if kp is not None else {}
        out.append(PvStunde(kat.get(KATEGORIE_PV), kat.get(KATEGORIE_SONSTIGE_ERZEUGUNG), _spanne(pv, h)))
    return tuple(out)


def _spanne(spannen: Sequence[Sequence[Optional[int]]], h: int) -> int:
    """Die größte Spanne (in Stunden) der Zähler mit Zeile in der Stunde ``h`` — 1 ohne Zeile oder ohne Lücke."""
    n = 1
    for s in spannen:
        if h < len(s) and s[h] is not None:
            n = max(n, round(s[h] / _STUNDE))
    return n


async def pv_stunden_der_kanal_tage(db: AsyncSession, anlage_id: int,
                                    tage: Sequence[date]) -> dict[date, tuple[PvStunde, ...]]:
    """Je Kanal-Tag aus ``tage`` mit Bilanz-Gruppe die 24 Stunden — EIN Bereichs-Lesen (``kanal_stundentage``, nur die
    Bilanz-Gruppe) von ``min(tage)`` bis ``max(tage)``."""
    if not tage:
        return {}
    tage = sorted(tage)
    alle = await kanal_stundentage(db, anlage_id, tage[0], tage[-1], gruppen=(GRUPPE_BILANZ,))
    out: dict[date, tuple[PvStunde, ...]] = {}
    for d in tage:
        t = alle.get(d)
        p = pv_stunden_des_tags(t) if t is not None else None
        if p is not None:
            out[d] = p
    return out


__all__ = ["KATEGORIE_PV", "KATEGORIE_SONSTIGE_ERZEUGUNG", "PvStunde", "pv_stunden_der_kanal_tage", "pv_stunden_des_tags"]
