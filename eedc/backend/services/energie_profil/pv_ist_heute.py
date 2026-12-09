"""Das PV-Ist von heute für die Nachführung — PV-Module und Balkonkraftwerke, ohne sonstige Erzeuger (Fund N-852).

**Warum eine eigene Stelle.** ``pv_kw`` der Stundenzeile (Bestandstag) und der Mischzeile (Kanal-Tag) ist die Bilanzgröße
«PV + Erzeuger hinter dem Zähler» (Kategorie ``erzeugung_sonstiges``: BHKW, Wind …; ``core/berechnungen/bilanz_zeitraum.py``,
``services/snapshot/tages_tabelle.py`` — für die Bilanz gewollt, Entscheid «PV gesamt = alle Quellen»). Die Prognose kennt
nur PV-Module und Balkonkraftwerk. «Heute bisher erzeugt» der Nachführung (``prognose_kanon._prognose_mit_heute``) und das
Ist heute in *Prognosen → Vergleich* (``api/routes/prognosen.py``) lesen es deshalb hier — **eine Stelle für beide Leser**.

**Die Regel (Entscheid Gernot 9.12.2026; sie gilt der Kategorie, nicht einem Gerät):**

* **Kanal-Tag** (die Zeilen tragen das Beginn-Raster): je Stunde, in deren Bilanz-Komposition ein sonstiger Erzeuger
  einen Wert ≠ 0 trägt, ist das PV-Ist die Summe der PV-Komponenten derselben Stunde (``kat_summe["pv"]`` — Module und
  Balkonkraftwerke, Rundung wie die Mischzeile); fehlt der Stunde jede PV-Zeile, ist sie eine Lücke (``None``).
* **Bestandstag**: die Stundenzeile trägt den Anteil je Stunde nicht. Hat ein sonstiger Erzeuger heute geliefert
  (Schlüssel der Kategorie in ``komponenten_kwh`` der Tageszeile ≠ 0), ist die Tagessumme die der PV-Zähler —
  Σ ``pv_…``/``bkw_…`` der Tageskomponenten (``summe_pv_bkw_kwh``), dieselbe Größe wie das Ist der Prognosegüte
  (``pv_ist_je_tag``). Die Stunden (Kurve, Messgrenze) bleiben die Stundenzeilen: die Tageszeile entsteht im selben
  Lauf aus denselben Stunden (R5b), Summe und Grenze reichen gleich weit. **Benannte Grenze:** die Stundenkurve in *Prognosen → Vergleich* zeigt an einem Bestandstag weiter PV und
  sonstige Erzeuger zusammen.
* Ohne sonstigen Erzeuger, mit einem ohne Zähler oder ohne Erzeugung bleibt alles, wie es ``stunden_der_tage`` liefert.

``pv_kw`` selbst, die Bilanz und die Performance Ratio bleiben unberührt; gespeichert wird nichts.

Schwesterdateien: ``kanal_stunden.py`` (``stunden_der_tage``, ``pv_ist_je_tag``, ``pv_ertrag_der_kanal_stunden``),
``services/prognose_adapter.py`` (``ist_profil``).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from datetime import date
from types import SimpleNamespace
from typing import Any, Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

#: Die Kategorie der Erzeuger hinter dem Zähler, die ``pv_kw`` mitträgt (``snapshot/keys.py``).
KATEGORIE_SONSTIGE_ERZEUGUNG = "erzeugung_sonstiges"


@dataclass(frozen=True)
class PvIstHeute:
    """Die IST-Stunden von heute und — an einem Bestandstag mit lieferndem sonstigem Erzeuger — die Tagessumme der
    PV-Zähler, die an die Stelle der Stundensumme tritt."""

    datum: date
    zeilen: list = field(default_factory=list)
    summe_kwh: Optional[float] = None

    def profil(self, *, verworfen: Optional[dict] = None):
        """Das IST-Profil (``prognose_adapter.ist_profil``) — mit der Tagessumme der PV-Zähler, wo sie gilt."""
        from backend.services.prognose_adapter import ist_profil

        p = ist_profil(self.zeilen, datum=self.datum, verworfen=verworfen)
        return p if self.summe_kwh is None else dataclasses.replace(p, tageswert_kwh=self.summe_kwh)


async def pv_ist_heute(db: AsyncSession, anlage_id: int, heute: date) -> PvIstHeute:
    """**Das PV-Ist von heute** (Regel im Modulkopf). Im Lade-Kontext einer Anfrage einmal je Anlage und Tag."""
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.kanal.lade_kontext import gemerkt

    return await gemerkt(db, ("pv_ist_heute", anlage_id, heute, uhr()), lambda: _pv_ist_heute(db, anlage_id, heute))


async def _pv_ist_heute(db: AsyncSession, anlage_id: int, heute: date) -> PvIstHeute:
    from backend.core.berechnungen.slot_konvention import ist_beginn_raster
    from backend.services.energie_profil import kanal_stunden as ks   # Modul-Attribut: Proben stellen den Leser dort

    zeilen = list(await ks.stunden_der_tage(db, anlage_id, heute, heute, felder=("pv_kw",)))
    ziele = await _ziele_sonstiger_erzeuger(db, anlage_id, heute)
    if not ziele:
        return PvIstHeute(heute, zeilen)
    if any(ist_beginn_raster(z) for z in zeilen):
        return PvIstHeute(heute, await _kanal_tag_ohne_sonstige(db, anlage_id, heute, zeilen))
    return PvIstHeute(heute, zeilen, await _bestandstag_summe(db, anlage_id, heute, ziele))


async def _ziele_sonstiger_erzeuger(db: AsyncSession, anlage_id: int, heute: date) -> frozenset[str]:
    """Die ``komponenten_kwh``-Schlüssel der Bilanz-Zähler der Kategorie ``erzeugung_sonstiges`` heute — dieselbe
    Zuordnung wie die Bilanz (``bilanz_leser.bilanz_stamm``). Ohne Gerät vom Typ «Sonstiges» nicht gefragt."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.kanal.bilanz_leser import bilanz_stamm

    sonstige = (await db.execute(select(Investition.id).where(
        Investition.anlage_id == anlage_id, Investition.typ == "sonstiges").limit(1))).first()
    if sonstige is None:
        return frozenset()
    stamm = await bilanz_stamm(db, anlage_id)
    eintraege = await stamm.eintraege(db, lambda i: i.ist_aktiv_an(heute), heute)
    return frozenset(e.target_key for e in eintraege if e.kategorie == KATEGORIE_SONSTIGE_ERZEUGUNG)


async def _kanal_tag_ohne_sonstige(db: AsyncSession, anlage_id: int, heute: date, zeilen: Sequence[Any]) -> list:
    """Die Mischzeilen von heute; jede Stunde mit sonstigem Erzeuger als Kopie mit ``pv_kw`` = Summe der PV-Komponenten
    der Stunde. Die Mischzeilen selbst bleiben unverändert (der Lade-Kontext hält sie für andere Leser)."""
    from backend.services.energie_profil.aggregator import rund
    from backend.services.energie_profil.kanal_stunden import kanal_stunden

    k = await kanal_stunden(db, anlage_id, heute)
    if k is None or k[0].bilanz is None:
        return list(zeilen)
    je_stunde = {z.stunde: kp for z, kp in zip(k[1].zeilen, k[0].bilanz.kompositionen)}
    out = []
    for z in zeilen:
        kp = je_stunde.get(z.stunde) if z.datum == heute else None
        sonst = kp.kat_summe.get(KATEGORIE_SONSTIGE_ERZEUGUNG) if kp is not None else None
        if z.pv_kw is None or sonst is None or sonst == 0:
            out.append(z)
            continue
        out.append(SimpleNamespace(datum=z.datum, stunde=z.stunde, raster=z.raster, spannen=z.spannen,
                                   pv_kw=rund(kp.kat_summe.get("pv"), 3)))
    return out


async def _bestandstag_summe(db: AsyncSession, anlage_id: int, heute: date, ziele: frozenset[str]) -> Optional[float]:
    """Die Tagessumme der PV-Zähler, wenn ein sonstiger Erzeuger heute geliefert hat; sonst ``None``. Die Komponenten
    des Tages aus der einen Mischung (``komponenten_der_tage`` — an einem Bestandstag die Tageszeile samt Naht), die Summe
    ``summe_pv_bkw_kwh`` wie ``pv_ist_je_tag`` (Güte-Ist)."""
    from backend.core.berechnungen import summe_pv_bkw_kwh
    from backend.services.energie_profil.kanal_stunden import komponenten_der_tage

    komp = (await komponenten_der_tage(db, anlage_id, heute, heute)).get(heute) or {}
    if not any(komp.get(k) is not None and komp.get(k) != 0 for k in ziele):
        return None
    return summe_pv_bkw_kwh(komp)
