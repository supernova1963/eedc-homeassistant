"""Welche Tage taugen für einen **Tag-gegen-Tag**-Vergleich? (Zählerlücken wie HA, §2)

Vorlage `plans/vorlage-zaehlerluecken-ha-weg.md` Fassung 7. Seit eedc je Stunde
ablegt, was HA zeigt, landet die Energie einer Lücke über Mitternacht im
**Folgetag**: D ist um genau die Energie zu niedrig, um die D+1 zu hoch ist.
Für jede Summe ist das richtig (wie im HA-Dashboard) — für einen Vergleich
eines **einzelnen Tages** gegen eine Prognose, einen Sollwert oder eine
Schwelle nicht. Solche Leser (Lernfaktor, Genauigkeit, Prognose-vs-IST je Tag,
PV-Über-Erfassung/PR im Daten-Checker) lassen deshalb **beide** Tage aus (Ü2),
dazu jeden Tag mit einer verworfenen Menge auf der Achse (R4).

Ein 0-Bündel (nachts, mameier) lässt beide Tage drin; ein Bündel innerhalb des
Tages lässt den Tag drin (seine Energie gehört zu ihm). **PR-2 (Gernot 21.12.2026), PV-Achse:** liegt in der Lücke vor
der Zeile keine Stunde mit Sonne des Vortags am Ort der Anlage (ein Zähler, der nachts keine Zeilen schreibt), gehört
die Menge zum Tag der Rückkehr — beide Tage bleiben drin; ohne Koordinaten der Anlage wie vorher.

DB-Zugriff hier, die Regel im Layer (`core/berechnungen/spannen.py`, ADR-001).

**HA-Bauform S5 (E-S5-1b, Bauplan §10b H-3/H-4): «trägt der Tag Energie» ist eine Tagesfrage.** Ein Bestandstag liest
die dünne Stundenzeile (``datum``, ``stunde``, ``spannen`` und die Spalte der Achse, Zeilen mit Spanne) wie vor S5. An
einem Kanal-Tag der Bilanz (``bilanz_leser.kanal_tage``, dieselbe Wahl wie ``tage-werte``) gilt dieselbe Regel wie seit
E-S5-1 — die Stunden sind dort die Mischzeilen, ob eine Stunde Energie über Mitternacht trägt, sagen ihre Kanal-Stunden
(HAs ``change`` und Spanne; der Tageswert des Kanal-Tags trägt die Energie einer Spiegel-Lücke über Mitternacht wie in
HA mit), ``verworfen`` gilt ohne die Bilanz-Achsen (``verworfen_der_tage``, der Kanal verwirft nichts). **Gerechnet
werden die Mischzeilen nur an den Tagen, an denen sie etwas entscheiden können:** ein Kanal-Tag mit einer Spiegel-Lücke
über Mitternacht in einem Kanal der Achse (``kanal_stunden.tage_mit_kanal_luecke_ueber_mitternacht``, eine Anweisung an
die Stände), mit einer Stundenzeile mit Spanne an D oder D+1 oder mit einer Regelmarke; an jedem anderen Kanal-Tag kann
keine Mischzeile ein Bündel tragen. Ergebnis gleich der Fassung über alle Mischzeilen (E-S5-1), ohne deren Laufzeit.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.spannen import Sonnenfenster, tage_um_mitternachtsbuendel
from backend.models.anlage import Anlage
from backend.models.tages_energie_profil import TagesEnergieProfil

#: Achse → Spalte, deren Wert „trägt Energie" beantwortet (wie im Layer).
_SPALTE = {
    "pv": TagesEnergieProfil.pv_kw,
    "einspeisung": TagesEnergieProfil.einspeisung_kw,
    "netzbezug": TagesEnergieProfil.netzbezug_kw,
    "batterie": TagesEnergieProfil.batterie_kw,
    "waermepumpe": TagesEnergieProfil.waermepumpe_kw,
    "wallbox": TagesEnergieProfil.wallbox_kw,
}


async def _bereich(
    db: AsyncSession, anlage_id: int, von: Optional[date], bis: Optional[date],
) -> Optional[tuple[date, date]]:
    """Der Bereich der Kanal-Tage wie ``stunden_der_tage`` ihn bildet: ein offenes Ende ist die erste bzw. letzte
    Stundenzeile der Anlage; ``None`` ohne Stundenzeile bzw. bei leerem Bereich."""
    if von is None or bis is None:
        erste, letzte = (await db.execute(
            select(func.min(TagesEnergieProfil.datum), func.max(TagesEnergieProfil.datum))
            .where(TagesEnergieProfil.anlage_id == anlage_id))).one()
        if erste is None:
            return None
        von = erste if von is None else von
        bis = letzte if bis is None else bis
    return (von, bis) if von <= bis else None


async def _kanal_tage_unter(db: AsyncSession, anlage_id: int, von: date, bis: date, fraglich: set[date]) -> set[date]:
    """Welche der Tage ``fraglich`` (im Bereich ``von`` … ``bis``) sind Kanal-Tage der Bilanz (``bilanz_leser.kanal_tage``)?
    Gefragt wird nur für diese Tage, je Lauf aufeinanderfolgender Tage ein Aufruf."""
    from backend.services.energie_profil.kanal_stunden import _kanal_tage_ab_erstem_stand

    tage = sorted(t for t in fraglich if von <= t <= bis)
    out: set[date] = set()
    i = 0
    while i < len(tage):
        j = i
        while j + 1 < len(tage) and tage[j + 1] == tage[j] + timedelta(days=1):
            j += 1
        out |= set(await _kanal_tage_ab_erstem_stand(db, anlage_id, tage[i], tage[j]))
        i = j + 1
    return out


async def _stunden_der_kanal_tage(
    db: AsyncSession, anlage_id: int, kanal: set[date], spalte, rows_je_tag: dict[date, list], *,
    ohne_sonstige: bool = False,
) -> set[date]:
    """Die Stunden je Kanal-Tag aus ``kanal_stunden.stunden_der_tage`` des einen Tags (Mischzeilen, Lade-Hinweis wie
    E-S5-1) in ``rows_je_tag`` — nur Zeilen mit Spanne. Rückgabe: die Tage mit Mischzeilen (dort mischt ``verworfen``).

    ``ohne_sonstige`` (Fund N-861, PV-Achse): die PV-Stunden ohne sonstige Erzeuger (``pv_ist_heute.pv_stunden_der_tage``)
    — an einem Tag mit lieferndem Erzeuger Wert und Spanne der PV-Zähler und die Marke eines Stillstands, den der
    weiterliefernde Erzeuger in den Mischzeilen verdeckt; sonst dieselben Mischzeilen."""
    from backend.core.berechnungen.slot_konvention import ist_beginn_raster
    from backend.services.energie_profil.kanal_stunden import stunden_der_tage
    from backend.services.energie_profil.pv_ist_heute import pv_stunden_der_tage

    gemischt: set[date] = set()
    felder = (spalte.key,) if spalte is not None else ()
    for d in sorted(kanal):
        zeilen = ((await pv_stunden_der_tage(db, anlage_id, d, d, felder=felder, randluecke=False)).zeilen if ohne_sonstige
                  else await stunden_der_tage(db, anlage_id, d, d, felder=felder))
        for z in zeilen:
            if z.datum != d:
                continue
            if ist_beginn_raster(z):
                gemischt.add(d)
            if z.spannen is not None:
                rows_je_tag[d].append(z)
    return gemischt


async def sonnenfenster_der_anlage_lesen(db: AsyncSession, anlage_id: int) -> Optional[Sonnenfenster]:
    """Sonnenfenster am Ort der Anlage (PR-2) aus ihren Koordinaten; ``None`` ohne Koordinaten."""
    from backend.services.solar_forecast_service import sonnenfenster_der_anlage

    ort = (await db.execute(select(Anlage.latitude, Anlage.longitude).where(Anlage.id == anlage_id))).first()
    return sonnenfenster_der_anlage(*ort) if ort is not None else None


async def tage_ohne_tagesvergleich(
    db: AsyncSession,
    anlage_id: int,
    achse: str = "pv",
    *,
    von: Optional[date] = None,
    bis: Optional[date] = None,
) -> set[date]:
    """Die Tage, die ein Tag-gegen-Tag-Leser auf ``achse`` auslässt.

    ``{D, D+1}`` um jedes Mitternachtsbündel mit Energie (Ü2) und jeder Tag
    mit ``verworfen[achse]`` (R4). ``von``/``bis`` grenzen das Ergebnis ein
    (beide inklusive); für ``bis`` wird der Folgetag mitgelesen, damit D = bis
    erkannt wird. HA-Bauform S5: an einem Kanal-Tag der Bilanz die
    Mischzeilen und ``verworfen`` ohne die Bilanz-Achsen, gerechnet nur an
    Kandidaten-Tagen (Modul-Docstring). PV-Achse: ein Bündel, vor dem nur
    Nachtstunden des Vortags liegen, lässt beide Tage drin (PR-2).
    """
    from backend.services.energie_profil.kanal_stunden import (
        tage_mit_kanal_luecke_ueber_mitternacht,
        verworfen_der_tage,
    )
    from backend.services.energie_profil.pv_ist_heute import KATEGORIE_SONSTIGE_ERZEUGUNG
    from backend.services.kanal.bilanz_leser import mische_verworfen
    from backend.services.kanal.stillstand import erster_tag_der_fenster_ueber_mitternacht

    # Fund N-861 (Gernot 10.12.2026): die PV-Achse ohne die Zähler sonstiger Erzeuger (BHKW, Windrad) — das Ist der Leser
    # zählt sie nicht (``pv_ist_je_tag``); dieselbe Abgrenzung wie Lernen und Nachführung (``pv_ist_heute``, N-853).
    ohne = frozenset({KATEGORIE_SONSTIGE_ERZEUGUNG}) if achse == "pv" else frozenset()
    folgetag = bis + timedelta(days=1) if bis is not None else None
    spalte = _SPALTE.get(achse)
    q = select(
        TagesEnergieProfil.datum, TagesEnergieProfil.stunde, TagesEnergieProfil.spannen,
        *([spalte] if spalte is not None else []),
    ).where(
        TagesEnergieProfil.anlage_id == anlage_id,
        TagesEnergieProfil.spannen.isnot(None),
    )
    if von is not None:
        q = q.where(TagesEnergieProfil.datum >= von)
    if folgetag is not None:
        q = q.where(TagesEnergieProfil.datum <= folgetag)
    zeilen = (await db.execute(q)).all()
    marken = await verworfen_der_tage(db, anlage_id, von, bis, kanal=())     # ungemischt; gemischt wird unten
    kanal: set[date] = set()
    stillstand: dict[date, date] = {}
    bereich = await _bereich(db, anlage_id, von, folgetag)
    if bereich is not None:
        luecken = (await tage_mit_kanal_luecke_ueber_mitternacht(db, anlage_id, *bereich, achse, ohne_kategorien=ohne)
                   if spalte is not None else set())
        # N-799 (E-8): dazu die Tage, an denen ein vor 00:00 begonnener Erfassungs-Stillstand endet — ihre Nachtragszeile
        # trägt die Marke n = k + 1 erst beim Mischen, die Stundenzeile kennt sie nicht.
        # N-799 S3: auch ein Fenster, das erst nach dem Bereich endet (Bereich endet mitten im Fenster) — sein Nachtragstag
        # wird dafür mitgelesen, die Ausschlüsse unten schneiden auf den Bereich.
        stillstand = await erster_tag_der_fenster_ueber_mitternacht(db, anlage_id, *bereich, ueber_bis=True,
                                                                    ohne_kategorien=ohne)
        fraglich = ({t for z in zeilen for t in (z.datum, z.datum - timedelta(days=1))} | set(marken) | luecken
                    | set(stillstand))
        kanal = await _kanal_tage_unter(db, anlage_id, bereich[0], max([bereich[1], *stillstand]), fraglich)
    rows_je_tag: dict[date, list] = defaultdict(list)
    for row in zeilen:
        if row.datum not in kanal:
            rows_je_tag[row.datum].append(row)
    gemischt = await _stunden_der_kanal_tage(db, anlage_id, kanal, spalte, rows_je_tag, ohne_sonstige=bool(ohne))
    sonne = await sonnenfenster_der_anlage_lesen(db, anlage_id) if achse == "pv" else None
    tage = tage_um_mitternachtsbuendel(rows_je_tag, achse, sonnenfenster=sonne)
    # N-799 S2: fällt der Nachtragstag eines Stillstands über Mitternacht heraus (Energie auf der Achse), dann jeder Tag,
    # den das Fenster berührt — ein Drei-Tage-Lauf hat zwei Nulltage, die D − 1 allein nicht nennt.
    for nachtrag_tag, erster in stillstand.items():
        if nachtrag_tag in tage:
            tage |= {erster + timedelta(days=i) for i in range((nachtrag_tag - erster).days + 1)}

    for datum, verworfen in marken.items():
        if achse in (mische_verworfen(verworfen) if datum in gemischt else verworfen):
            tage.add(datum)

    if von is not None:
        tage = {t for t in tage if t >= von}
    if bis is not None:
        tage = {t for t in tage if t <= bis}
    return tage
