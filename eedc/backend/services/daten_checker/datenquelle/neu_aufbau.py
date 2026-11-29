"""Daten-Checker — die Tagesliste eines Knopfs «Tage neu aufbauen» («Ein Sensor je Feld», Abschnitt 4b, C2).

**Eine Stelle** für jede Sammelzeile mit «Tage neu aufbauen» (``reaggregate_range``): «Tage ohne Werte trotz zugeordnetem
Zähler», «Batterie-Vorzeichen», «Ladestand mehrerer Speicher», «Ladung doppelt gezählt», «vor dem Umbau gerechnet»,
«Einspeisung über Erzeugung», «Aggregate aus älterer Quelle». Der Knopf bekommt die **Tagesliste** des Befunds
(``params.tage``, höchstens ``REAGGREGATE_RANGE_MAX_DAYS`` je Lauf, die jüngsten zuerst gewählt) statt ``von``/``bis`` — er
fasst keinen Tag dazwischen an (Gegenprüfung Ü7) — und nennt nur Tage, an denen er wirkt (M1):

* nur Tage vor heute (der laufende Tag lässt sich erst morgen neu aufbauen);
* **nicht** die Tage, die der Tagesweg wegen behaltener Werte stehen lässt (Vermerk ``snapshot/gehaltene_tage``, je Tag gegen
  den heutigen Stand geprüft wie die Auskunft ``tage_mit_behaltenen_werten`` — ``behalten._haelt_noch``). Ein Neu-Aufbau
  ließe sie, wie sie sind.

Ob ein Tag aus der Tageszeile kommt (und ein Neu-Aufbau dort überhaupt etwas schreibt), fragt der Aufrufer die Weiche des
Schreibers (``energie_profil/mengen_weiche_bereich``).
"""

from __future__ import annotations

from datetime import date
from typing import Iterable, Optional

from backend.services.daten_checker.kategorien import Aktion


async def gehaltene_tage(db, anlage, tage: Iterable[date]) -> set[date]:
    """Die Tage aus ``tage``, die der Tagesweg heute noch wegen behaltener Werte hält (kein Neu-Aufbau möglich)."""
    from sqlalchemy.exc import OperationalError

    tage = set(tage)
    if not tage or not isinstance(getattr(db, "info", None), dict):
        return set()
    from backend.services.daten_checker.datenquelle.behalten import _haelt_noch
    from backend.services.daten_checker.datenquelle.ha_vergleich import _gehaltene_tage
    from backend.services.snapshot.eingefroren import schluessel_mit_zeile

    try:
        vermerk = await _gehaltene_tage(db, anlage.id, await schluessel_mit_zeile(db, anlage.id))
    except OperationalError as e:  # Teil-Schema einer Probe
        if "no such table" not in str(e):
            raise
        return set()
    out: set[date] = set()
    for d in tage & set(vermerk):
        for key, grund, wert in vermerk[d]:
            if await _haelt_noch(db, anlage, key, d, grund, wert):
                out.add(d)
                break
    return out


async def tagesliste(db, anlage, tage: Iterable[date]) -> tuple[list[date], int, int]:
    """``(liste, weitere, gehalten)``: die Tage, über die «Tage neu aufbauen» läuft (vor heute, nicht gehalten; die jüngsten
    ``REAGGREGATE_RANGE_MAX_DAYS``, aufsteigend), die Zahl der übrigen wirksamen Tage (der nächste Lauf) und die Zahl der
    gehaltenen Tage, über die kein Knopf läuft."""
    from datetime import date as _date   # beim Aufruf (Proben stellen «heute» über ``sys.modules``)

    from backend.services.repair_orchestrator import REAGGREGATE_RANGE_MAX_DAYS

    vor_heute = sorted({d for d in tage if d < _date.today()})
    gehalten = await gehaltene_tage(db, anlage, vor_heute)
    wirksam = [d for d in vor_heute if d not in gehalten]
    liste = wirksam[-REAGGREGATE_RANGE_MAX_DAYS:]
    return liste, len(wirksam) - len(liste), len(gehalten)


def aktion_tage(liste: list[date]) -> Optional[Aktion]:
    """«Tage neu aufbauen» über genau diese Tage (``reaggregate_range`` mit ``params.tage``) — ohne Tag kein Knopf."""
    if not liste:
        return None
    return Aktion("reaggregate_range", {"tage": [d.isoformat() for d in liste]})


def liste_text(liste: list[date], weitere: int, gehalten: int) -> str:
    """Der Satz zur Tagesliste: welche Tage der Knopf neu aufbaut, was danach bleibt — in Anwender-Sprache."""
    if not liste:
        satz = ""
    elif len(liste) == 1:
        satz = f"„Tage neu aufbauen“ baut den {liste[0]:%d.%m.%Y} neu auf."
    else:
        satz = (f"„Tage neu aufbauen“ baut diese {len(liste)} Tage neu auf: "
                + ", ".join(f"{d:%d.%m.}" for d in liste[:-1]) + f" und {liste[-1]:%d.%m.%Y}.")
    if weitere:
        satz += f" Die übrigen {weitere} Tag(e) nennt diese Zeile nach dem Lauf (höchstens 31 je Lauf)."
    if gehalten:
        satz += (f" {gehalten} Tag(e) bildet eedc wegen behaltener Werte nicht neu — dort hilft der Knopf nicht; welche, nennt "
                 "die Zeile „… werden nicht neu gebildet“.")
    return satz.strip()


__all__ = ["aktion_tage", "gehaltene_tage", "liste_text", "tagesliste"]
