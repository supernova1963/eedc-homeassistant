"""Die Mengen-Weiche des Schreibers über einen Bereich von Tagen — die Bereichsform für den Daten-Checker («Ein Sensor je
Feld», Abschnitt 4b, C1; Konzept `konzept-knoepfe-und-quellen-geschichte-2026-11-24.md` §3 B2).

**Wozu.** Ob ein ``komponenten_kwh``-Schlüssel an einem Tag aus den bei eedc gespeicherten Stundenwerten (dem Kanal) kommt
oder aus der Tageszeile, entscheidet beim Schreiben ``mengen_weiche`` (``Weiche.leerer_schluessel``): an einem Kanal-Tag der
Bilanz lässt ``aggregate_day`` genau diese Schlüssel leer, die Sichten lesen sie aus dem Kanal. Der Daten-Checker stellt je
Schlüssel und Tag die Frage, die sein Knopf beantwortet — für Kanal-Schlüssel «gespeicherte Stundenwerte = Home
Assistant?», für Schlüssel aus der Tageszeile «Tageszeile = Neu-Aufbau?». Damit beide Seiten dieselbe Antwort geben, baut
diese Datei die Weiche jedes Tages mit **derselben Funktion** wie der Schreiber (``mengen_weiche.weiche_des_tages``) — aus
EINEM Bereichs-Leser der Wahl je Tag und Gruppe (``kanal_stunden.kanal_gruppen_der_tage``, über den benannten Tages-Leser, nie
die Lese-Schicht selbst) und EINER Abfrage der Bilanz-Ziele.

Keine zweite Gruppen- oder Schlüsselwahl im Checker: wer «Kanal oder Tageszeile?» fragt, fragt ``WeichenBereich``.

Schwesterdatei: ``mengen_weiche.py`` (die Weiche eines Tages, der Schreiber).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from types import SimpleNamespace
from typing import Iterable

from backend.services.energie_profil.mengen_weiche import KEINE_WEICHE, Weiche


@dataclass
class WeichenBereich:
    """Die Weiche je Tag eines Bereichs — ein Tag ohne Kanal-Tag der Bilanz trägt ``KEINE_WEICHE`` (Bestandstag)."""

    je_tag: dict[date, Weiche] = field(default_factory=dict)

    def weiche(self, datum: date) -> Weiche:
        return self.je_tag.get(datum, KEINE_WEICHE)

    def aus_kanal(self, datum: date, schluessel: str) -> bool:
        """Kommt ``schluessel`` am ``datum`` aus den gespeicherten Stundenwerten (und bleibt in der Tageszeile leer)?"""
        return self.weiche(datum).leerer_schluessel(schluessel)

    def bilanz_aus_kanal(self, datum: date) -> bool:
        """Ist ``datum`` ein Kanal-Tag der Bilanz (PV, Netz, Speicher aus den gespeicherten Stundenwerten)?"""
        return bool(self.weiche(datum).gruppen)

    def bestandstage(self, tage: Iterable[date]) -> list[date]:
        """Die Tage aus ``tage``, deren Bilanz aus der Tageszeile kommt (aufsteigend)."""
        return sorted(d for d in set(tage) if not self.bilanz_aus_kanal(d))


async def weichen_der_tage(db, anlage_id: int, von: date, bis: date) -> WeichenBereich:
    """Die Weiche jedes Tages ``von`` … ``bis`` — je Tag dieselbe Antwort wie ``mengen_weiche`` (ohne Stillstand und
    Kanal-Stunden: der Checker fragt nur nach den Schlüsseln). Die Wahl je Tag und Gruppe aus EINEM Bereichs-Leser
    (``kanal_stunden.kanal_gruppen_der_tage``); den Kanal-Stundentag selbst liest sie nur an Tagen, an denen Wärmepumpe oder
    Sonstiges aus dem Kanal kommen (ihre Schlüssel hängen an den Zählern des Tages). Ohne Kanal-Tabellen (Proben mit
    Teil-Schema) leer."""
    from sqlalchemy.exc import OperationalError

    from backend.services.energie_profil.kanal_stunden import (
        GRUPPE_BILANZ, GRUPPE_SONSTIGES, GRUPPE_WP, kanal_gruppen_der_tage, kanal_stunden,
    )
    from backend.services.energie_profil.mengen_weiche import weiche_des_tages
    from backend.services.kanal.bilanz_leser import bilanz_ziele

    if von > bis or not isinstance(getattr(db, "info", None), dict):
        return WeichenBereich()
    try:
        gruppen = await kanal_gruppen_der_tage(db, anlage_id, von, bis)
    except OperationalError as e:  # Teil-Schema einer Probe ohne Kanal-Tabellen
        if "no such table" not in str(e):
            raise
        return WeichenBereich()
    kanal = sorted(d for d, gs in gruppen.items() if GRUPPE_BILANZ in gs)
    if not kanal:
        return WeichenBereich()
    ziele = await bilanz_ziele(db, anlage_id, kanal)
    je_tag: dict[date, Weiche] = {}
    for d in kanal:
        if GRUPPE_WP in gruppen[d] or GRUPPE_SONSTIGES in gruppen[d]:
            tag = (await kanal_stunden(db, anlage_id, d))[0]
        else:       # nur Bilanz und E-Mobilität: die Wahl genügt (Bilanz-Ziele, Präfix)
            tag = SimpleNamespace(datum=d, gruppen=dict.fromkeys(gruppen[d]))
        je_tag[d] = weiche_des_tages(tag, ziele.get(d, ()))
    return WeichenBereich(je_tag)


__all__ = ["WeichenBereich", "weichen_der_tage"]
