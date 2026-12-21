"""Die PV-Stunden ohne sonstige Erzeuger — PV-Module und Balkonkraftwerke (Funde N-852, N-853): das Ist von heute für die
Nachführung und die Lernstunden des Korrekturprofils.

**Warum eine eigene Stelle.** ``pv_kw`` der Stundenzeile (Bestandstag) und der Mischzeile (Kanal-Tag) ist die Bilanzgröße
«PV + Erzeuger hinter dem Zähler» (Kategorie ``erzeugung_sonstiges``: BHKW, Wind …; ``core/berechnungen/bilanz_zeitraum.py``,
``services/snapshot/tages_tabelle.py`` — für die Bilanz gewollt, Entscheid «PV gesamt = alle Quellen»); dasselbe gilt für
die Spanne der PV-Achse (``spannen["pv"]``) und die Marke eines Erfassungs-Stillstands. Die Prognose kennt nur PV-Module und
Balkonkraftwerk. Deshalb lesen hier — **eine Stelle, eine Regel** (``pv_stunden_der_tage``):

* «Heute bisher erzeugt» der Nachführung (``prognose_kanon._prognose_mit_heute``) und das Ist heute in *Prognosen →
  Vergleich* (``api/routes/prognosen.py``) über ``pv_ist_heute`` (N-852);
* die Lernstunden und das Tages-IST des Skalars des Korrekturprofils und seine Stratifizierung
  (``korrekturprofil_aggregator.lade_ist_wetter_stunden``, ``_lade_tagesist_skalar``; N-853).

**Die Regel (Entscheide Gernot 9.12.2026; sie gilt der Kategorie, nicht einem Gerät).** Sie greift nur an Tagen, an denen
ein sonstiger Erzeuger **mit Zähler** geliefert hat (sein ``komponenten_kwh``-Schlüssel des Tages ≠ 0, aus derselben
Mischung wie ``tage-werte``, ``komponenten_der_tage``):

* **Kanal-Tag** (die Zeilen tragen das Beginn-Raster): je Stunde, in deren Bilanz-Komposition ein sonstiger Erzeuger
  einen Wert ≠ 0 trägt, ist ``pv_kw`` die Summe der PV-Komponenten derselben Stunde (``kat_summe["pv"]`` — Module und
  Balkonkraftwerke, Rundung wie die Mischzeile); fehlt der Stunde jede PV-Zeile, ist sie eine Lücke (``None``). **Die
  Spanne der PV-Achse** jeder Stunde des Tages ist die der PV-Zähler (``services/kanal/pv_stunden.py``), und die Marke
  eines Erfassungs-Stillstands kommt aus den Fenstern **ohne** die Zähler der sonstigen Erzeuger
  (``stillstand.fenster_im_bereich(ohne_kategorien=…)``) — ein Erzeuger, der durch eine Lücke der übrigen Zähler weiter
  liefert, verdeckt sie sonst, und die gebündelte PV-Stunde stünde als eine Stunde da (N-853, gemessen: 4.10. 19 Uhr,
  29,327 kWh aus fünf Stunden). Wie eine gebündelte Stunde zählt, regeln die Leser wie bisher (``zeile_gebuendelt``).
* **Bestandstag**: die Stundenzeile trägt den Anteil je Stunde nicht — es gibt keine PV-Stundenmenge. Der Tag steht in
  ``ohne_pv_stunden``, seine Tagessumme ist die der PV-Zähler (``summe_pv_bkw_kwh`` der Tageskomponenten, dieselbe Größe
  wie das Ist der Prognosegüte ``pv_ist_je_tag``) — nichts wird geschätzt oder verteilt. Die Nachführung behält die
  Stundenzeilen (Kurve, Messgrenze; die Tageszeile entsteht im selben Lauf aus denselben Stunden, R5b) und nimmt die
  Tagessumme; das Korrekturprofil lässt den Tag aus den Stunden-Pools und nimmt die Tagessumme in den Skalar.
  **Benannte Grenze:** die Stundenkurve in *Prognosen → Vergleich* zeigt an einem Bestandstag weiter PV und sonstige
  Erzeuger zusammen.
* Ohne sonstigen Erzeuger, mit einem ohne Zähler oder ohne Erzeugung bleibt alles, wie es ``stunden_der_tage`` liefert.
  **Benannte Grenze:** ein Erfassungs-Stillstand über Mitternacht, in dem der Erzeuger nur am Vortag lieferte — die
  Nachtragsstunde am Folgetag (ohne Lieferung) trägt die Marke dann nicht.

``pv_kw`` selbst, die Bilanz und die Performance Ratio bleiben unberührt; gespeichert wird nichts.

**Das PV-Ist je Tag der neuen Prognosegüte und der Spanne** («App: Prognose-Seiten» C3, Sitzung 4, Punkt 0 —
``pv_ist_gemessen_je_tag``): dieselbe Tagessumme wie ``kanal_stunden.pv_ist_je_tag`` (derselbe Rumpf, dieselbe Mischung),
aber ein Tag, dessen Komponenten keinen PV-Schlüssel tragen, ist **kein Ist** (``None``) statt 0,0 — ein fehlender Wert
der Quelle ist keine 0 (``core/berechnungen/energie.py::pv_ist_gemessen_kwh``). Ein Tag mit PV-Schlüssel und Wert 0 bleibt
ein Ist von 0. Leser: die Felder ``guete`` und ``korrektur_nutzen_je_monat`` der Route ``/genauigkeit`` und die Spanne
(``services/prognose_spanne_lage.py``). Lernfaktor, alte Güte-Felder, Prognosen-Vergleich, Daten-Checker und Reparatur
lesen weiter ``pv_ist_je_tag`` — für sie bewegt sich nichts.

Schwesterdateien: ``kanal_stunden.py`` (``stunden_der_tage``, ``pv_ist_je_tag``, ``komponenten_der_tage``),
``services/kanal/pv_stunden.py`` (die PV-Stunden eines Kanal-Tags), ``services/prognose_adapter.py`` (``ist_profil``),
``services/korrekturprofil_aggregator.py`` (der Lerner).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from datetime import date
from types import SimpleNamespace
from typing import Any, Iterable, Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

#: Die Kategorie der Erzeuger hinter dem Zähler, die ``pv_kw`` mitträgt (``snapshot/keys.py``).
KATEGORIE_SONSTIGE_ERZEUGUNG = "erzeugung_sonstiges"
#: Die Achse der PV in ``spannen`` (``core/berechnungen/spannen.py``).
_ACHSE_PV = "pv"


@dataclass(frozen=True)
class PvIstHeute:
    """Die IST-Stunden von heute und — an einem Bestandstag mit lieferndem sonstigem Erzeuger — die Tagessumme der
    PV-Zähler, die an die Stelle der Stundensumme tritt."""

    datum: date
    zeilen: list = field(default_factory=list)
    summe_kwh: Optional[float] = None

    def profil(self, *, verworfen: Optional[dict] = None, sonnenfenster=None):
        """Das IST-Profil (``prognose_adapter.ist_profil``) — mit der Tagessumme der PV-Zähler, wo sie gilt.
        ``sonnenfenster``: Ort der Anlage für die Regel PR-2 (``core.berechnungen.spannen``)."""
        from backend.services.prognose_adapter import ist_profil

        p = ist_profil(self.zeilen, datum=self.datum, verworfen=verworfen, sonnenfenster=sonnenfenster)
        return p if self.summe_kwh is None else dataclasses.replace(p, tageswert_kwh=self.summe_kwh)


@dataclass(frozen=True)
class PvStunden:
    """Die PV-Stunden ``von`` … ``bis`` ohne sonstige Erzeuger (``pv_stunden_der_tage``)."""

    zeilen: list
    #: Bestandstage, an denen ein sonstiger Erzeuger geliefert hat — ihre Stunden tragen ihn, eine PV-Stundenmenge gibt es nicht.
    ohne_pv_stunden: frozenset = frozenset()
    #: Dieselben Tage: die Tagessumme der PV-Zähler (``summe_pv_bkw_kwh``, wie ``pv_ist_je_tag``).
    tagessumme: dict = field(default_factory=dict)
    #: Abgeschlossene Kanal-Tage, an denen ein PV-Zähler nicht den ganzen Tag gedeckt ist (Lücke am Rand des Tages: Teilwert
    #: bei andauerndem Ausfall, erster Tag eines Ausfalls, Tag der Rückkehr) — die Stunden zeigen den Wert wie HA, für die
    #: Prognose ist der Tag kein Vergleichstag (HP-3; ``pv_randluecke_tage``, dieselbe Marke wie
    #: ``pv_ist_je_tag``).
    randluecke_tage: frozenset = frozenset()


async def pv_ist_heute(db: AsyncSession, anlage_id: int, heute: date) -> PvIstHeute:
    """**Das PV-Ist von heute** (Regel im Modulkopf). Im Lade-Kontext einer Anfrage einmal je Anlage und Tag."""
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.kanal.lade_kontext import gemerkt

    return await gemerkt(db, ("pv_ist_heute", anlage_id, heute, uhr()), lambda: _pv_ist_heute(db, anlage_id, heute))


async def _pv_ist_heute(db: AsyncSession, anlage_id: int, heute: date) -> PvIstHeute:
    # Der laufende Tag trägt die Marke nicht (Regel (b) der Lese-Schicht: der laufende Zeitraum bleibt) — keine Abfrage.
    p = await pv_stunden_der_tage(db, anlage_id, heute, heute, felder=("pv_kw",), randluecke=False)
    return PvIstHeute(heute, p.zeilen, p.tagessumme.get(heute))


async def pv_ist_gemessen_je_tag(db: AsyncSession, anlage_id: int, tageszeilen: Sequence[Any]) -> dict[date, Optional[float]]:
    """**PV-Ist je Tag, soweit gemessen** (Modulkopf): ``kanal_stunden.pv_ist_je_tag`` mit ``pv_ist_gemessen_kwh`` — ein Tag
    ohne PV-Schlüssel ist ``None`` wie ein Tag ohne Komponenten."""
    from backend.core.berechnungen.energie import pv_ist_gemessen_kwh
    from backend.services.energie_profil import kanal_stunden as ks   # Modul-Attribut: Proben stellen den Leser dort

    return await ks.pv_ist_je_tag(db, anlage_id, tageszeilen, summe=pv_ist_gemessen_kwh)


async def pv_randluecke_tage(db: AsyncSession, anlage_id: int, von: date, bis: date, *,
                             mit_wert: bool = False) -> frozenset[date]:
    """Die abgeschlossenen Kanal-Tage ``von`` … ``bis``, an denen ein PV-Zähler den Tag nicht ganz deckt (Lücke am Rand,
    ``KanalTag.randluecke_kategorien``) — für die Prognose kein Vergleichstag (HP-3, docs/HA-PARITAET.md; Leser: das
    Korrekturprofil über ``pv_stunden_der_tage``; ``kanal_stunden.pv_ist_je_tag`` trägt dieselbe Marke).
    ``mit_wert``: nur die Tage, an denen der PV-Zähler eine Zeile führt (``pv_ist_gemessen_kwh`` nicht ``None``, dieselbe
    Frage wie ``kanal_stunden._MitZielen.pv_mit_wert``) — der Grund «PV-Zähler deckt den Tag nicht ganz» der Tage neben der
    Prognosegüte (``prognose_genauigkeit_service.tage_der_tabelle``); ein Tag ganz ohne Zeile bleibt «kein PV-Messwert»."""
    from backend.core.berechnungen.energie import pv_ist_gemessen_kwh
    from backend.services.energie_profil.kanal_stunden import _kanal_tage_ab_erstem_stand
    from backend.services.kanal.pv_stunden import KATEGORIE_PV

    if von > bis:
        return frozenset()
    kanal = await _kanal_tage_ab_erstem_stand(db, anlage_id, von, bis)
    return frozenset(d for d, k in kanal.items() if KATEGORIE_PV in k.randluecke_kategorien
                     and (not mit_wert or pv_ist_gemessen_kwh(k.komponenten_kwh) is not None))


async def pv_stunden_der_tage(db: AsyncSession, anlage_id: int, von: date, bis: date, *,
                              felder: Sequence[str] = ("pv_kw",), randluecke: bool = True) -> PvStunden:
    """**Die PV-Stunden ``von`` … ``bis`` ohne sonstige Erzeuger** (Regel im Modulkopf) — die Zeilen von
    ``stunden_der_tage`` (Lade-Hinweis ``felder``), an Tagen mit lieferndem sonstigem Erzeuger wie im Modulkopf.
    ``randluecke=False``: ohne ``PvStunden.randluecke_tage`` (HP-3) und ohne deren Abfrage — für den laufenden Tag, der die
    Marke nicht trägt, und für Leser, die nur die Zeilen lesen (``vergleichstage``, Ausreißer-Prüfung des Daten-Checkers)."""
    from backend.services.energie_profil import kanal_stunden as ks   # Modul-Attribut: Proben stellen den Leser dort

    zeilen = list(await ks.stunden_der_tage(db, anlage_id, von, bis, felder=tuple(felder)))
    from backend.core.berechnungen.slot_konvention import ist_beginn_raster

    # Ein Tag mit der Marke ist ein Kanal-Tag — ohne Mischzeile (Raster «beginn») gibt es keinen.
    rand = (await pv_randluecke_tage(db, anlage_id, von, bis)
            if randluecke and any(ist_beginn_raster(z) for z in zeilen) else frozenset())
    ziele = await _ziele_sonstiger_erzeuger(db, anlage_id, bis)
    if not ziele or not zeilen:
        return PvStunden(zeilen, randluecke_tage=rand)
    liefernd = await _liefernde_tage(db, anlage_id, von, bis, ziele)
    if not liefernd:
        return PvStunden(zeilen, randluecke_tage=rand)
    from backend.core.berechnungen import summe_pv_bkw_kwh

    kanal = sorted({z.datum for z in zeilen if z.datum in liefernd and ist_beginn_raster(z)})
    bestand = frozenset(d for d in liefernd if d not in kanal)
    if kanal:
        zeilen = await _kanal_tage_ohne_sonstige(db, anlage_id, zeilen, kanal, felder)
    return PvStunden(zeilen, bestand, {d: summe_pv_bkw_kwh(liefernd[d]) for d in bestand}, rand)


async def _ziele_sonstiger_erzeuger(db: AsyncSession, anlage_id: int, stichtag: date) -> frozenset[str]:
    """Die ``komponenten_kwh``-Schlüssel der Bilanz-Zähler der Kategorie ``erzeugung_sonstiges`` — dieselbe Zuordnung wie
    die Bilanz (``bilanz_leser.bilanz_stamm``), über alle Geräte (ein Gerät ohne Lieferung ändert nichts). Ohne Gerät vom
    Typ «Sonstiges» nicht gefragt."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.kanal.bilanz_leser import bilanz_stamm

    sonstige = (await db.execute(select(Investition.id).where(
        Investition.anlage_id == anlage_id, Investition.typ == "sonstiges").limit(1))).first()
    if sonstige is None:
        return frozenset()
    stamm = await bilanz_stamm(db, anlage_id)
    eintraege = await stamm.eintraege(db, lambda _i: True, stichtag)
    return frozenset(e.target_key for e in eintraege if e.kategorie == KATEGORIE_SONSTIGE_ERZEUGUNG)


async def _liefernde_tage(db: AsyncSession, anlage_id: int, von: date, bis: date,
                          ziele: frozenset[str]) -> dict[date, dict]:
    """Die Tage, an denen ein sonstiger Erzeuger mit Zähler geliefert hat, mit ihren Tageskomponenten (die eine Mischung
    ``komponenten_der_tage`` — an einem Bestandstag die Tageszeile samt Naht, an einem Kanal-Tag die Bilanz-Komposition)."""
    from backend.services.energie_profil.kanal_stunden import GRUPPE_BILANZ, komponenten_der_tage

    komp = await komponenten_der_tage(db, anlage_id, von, bis, gruppen=(GRUPPE_BILANZ,))
    return {d: k for d, k in komp.items() if k and _liefert(k, ziele)}


def _liefert(komp: dict, ziele: Iterable[str]) -> bool:
    return any(komp.get(k) is not None and komp.get(k) != 0 for k in ziele)


async def _kanal_tage_ohne_sonstige(db: AsyncSession, anlage_id: int, zeilen: Sequence[Any], tage: Sequence[date],
                                    felder: Sequence[str]) -> list:
    """Die Zeilen; an den Kanal-Tagen ``tage`` (mit Lieferung) jede Stunde mit PV der PV-Zähler und Spanne der PV-Zähler
    als Kopie. Die Mischzeilen selbst bleiben unverändert (der Lade-Kontext hält sie für andere Leser)."""
    from backend.core.berechnungen.slot_konvention import ist_beginn_raster
    from backend.services.kanal.pv_stunden import pv_stunden_der_kanal_tage
    from backend.services.kanal.stillstand import fenster_im_bereich

    je_tag = await pv_stunden_der_kanal_tage(db, anlage_id, tage)
    if not je_tag:
        return list(zeilen)
    fenster = await fenster_im_bereich(db, anlage_id, min(je_tag), max(je_tag),
                                       ohne_kategorien=frozenset({KATEGORIE_SONSTIGE_ERZEUGUNG}))
    out = []
    for z in zeilen:
        p = je_tag.get(z.datum)
        neu = p is not None and ist_beginn_raster(z) and 0 <= z.stunde < len(p)
        out.append(_zeile_ohne_sonstige(z, p[z.stunde], fenster, felder) if neu else z)
    return out


def _zeile_ohne_sonstige(z: Any, ps, fenster, felder: Sequence[str]) -> Any:
    """Eine Mischzeile mit PV und PV-Spanne ohne sonstige Erzeuger — dieselbe Zeile, wenn sich nichts ändert."""
    from backend.services.energie_profil.aggregator import rund

    pv = z.pv_kw
    if pv is not None and ps.sonstige_kwh is not None and ps.sonstige_kwh != 0:
        pv = rund(ps.pv_kwh, 3)
    spannen = _mit_pv_spanne(z.spannen, _pv_marke(fenster, z), ps.pv_spanne)
    if pv == z.pv_kw and spannen == z.spannen:
        return z
    weitere = {f: getattr(z, f, None) for f in felder if f not in ("pv_kw", "spannen")}
    return SimpleNamespace(datum=z.datum, stunde=z.stunde, raster=z.raster, spannen=spannen, pv_kw=pv, **weitere)


def _pv_marke(fenster, z: Any) -> Optional[int]:
    """Die Marke der PV-Achse eines Erfassungs-Stillstands ohne sonstige Erzeuger (``n`` bzw. 0) — ``None`` ohne."""
    from backend.core.berechnungen.spannen import marke_der_stunde
    from backend.services.energie_profil.stillstand_marke import stunden_der_zeile

    m = marke_der_stunde(fenster, stunden_der_zeile(z.datum, z.stunde))
    return m[0] if m is not None and _ACHSE_PV in m[1] else None


def _mit_pv_spanne(spannen: Optional[dict], marke: Optional[int], pv_spanne: int) -> Optional[dict]:
    """``spannen`` mit der PV-Achse der PV-Zähler: die Marke eines Stillstands, sonst die Spanne der Zeilen (1 = kein
    Eintrag, wie die Spalte); die übrigen Achsen bleiben."""
    n = marke if marke is not None else pv_spanne
    out = {a: v for a, v in (spannen or {}).items() if a != _ACHSE_PV}
    if n != 1:
        out[_ACHSE_PV] = n
    return out or None
