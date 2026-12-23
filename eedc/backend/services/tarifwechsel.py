"""«Tarifwechsel im Monat» — die eine Definition (N-887, GitHub #455).

Am Monatsersten gilt ein allgemeiner Tarif, und an einem späteren Tag **desselben Monats** beginnt ein anderer allgemeiner
Tarif mit anderem Bezugspreis (Arbeitspreis, Zeitfenster-Preise oder fester ↔ dynamischer Bezug). Die Rechenregel bleibt:
der Monat rechnet mit dem Tarif vom Monatsersten (ADR-002/P8). Den Wechsel gleicht der eingetragene «Ø Strompreis» aus.

Drei Leser, eine Antwort: das Feld «Ø Strompreis» im Monatsabschluss, sein Vorschlag (:func:`vorschlag_nach_tagen`) und der
Daten-Checker-Befund ``tarifwechsel_im_monat``. Nicht hier: der Monat, in dem der **erste** Tarif beginnt
(``monate_vor_erstem_tarif``), und Tarife mit eigener Verwendung (Wärmepumpe, Wallbox).
"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.routes.strompreise import tarife_zum_stichtag
from backend.core.berechnungen.preis_reihe import ist_dynamisch
from backend.core.berechnungen.tarifwechsel import tagesgewichteter_arbeitspreis_cent
from backend.core.berechnungen.zeittarif import hat_zeitfenster
from backend.models.strompreis import Strompreis


@dataclass(frozen=True)
class TarifAbschnitt:
    """Ein Teil des Monats mit gleichem Bezugspreis: ``von`` … ``bis`` (inklusiv)."""

    von: date
    bis: date
    tarif: Strompreis


@dataclass(frozen=True)
class Tarifwechsel:
    """Der Monat mit seinen Abschnitten; der erste beginnt am Monatsersten, jeder weitere mit einem Wechsel."""

    jahr: int
    monat: int
    abschnitte: tuple[TarifAbschnitt, ...]
    #: An jedem Tag des Monats gilt der Tarifpreis seines Abschnitts (kein Tag ohne Tarif).
    lueckenlos: bool


@dataclass(frozen=True)
class TagesVorschlag:
    """Der nach Tagen gewichtete Preis und je Abschnitt ``(Abschnitt, Netzbezug in kWh)``."""

    preis_cent: float
    mengen: tuple[tuple[TarifAbschnitt, float], ...]


def _bezugspreis(tarif: Strompreis) -> tuple:
    """Woran sich zwei Tarife auf der Bezugsseite unterscheiden — Name, Grundpreis und Vergütung zählen nicht."""
    return ist_dynamisch(tarif), tarif.netzbezug_arbeitspreis_cent_kwh, tuple(sorted(
        (f.von_stunde, f.bis_stunde, f.wochentage or "", f.arbeitspreis_cent_kwh) for f in tarif.zeitfenster or ()))


def _allgemein_am(zeilen: list[Strompreis], tag: date) -> Optional[Strompreis]:
    return tarife_zum_stichtag([z for z in zeilen if z.gilt_am(tag)], tag)["allgemein"]


def tarifwechsel_im_monat(strompreise: Iterable[Strompreis], jahr: int, monat: int) -> Optional[Tarifwechsel]:
    """Der Tarifwechsel in diesem Monat oder ``None`` — reine Regel auf den Tarifzeilen der Anlage."""
    erster, letzter = date(jahr, monat, 1), date(jahr, monat, monthrange(jahr, monat)[1])
    zeilen = sorted(
        (z for z in strompreise if (z.verwendung or "allgemein") == "allgemein"),
        key=lambda z: z.gueltig_ab, reverse=True)
    start = _allgemein_am(zeilen, erster)
    if start is None:
        return None
    folge = [(erster, start)]
    for tag in sorted({z.gueltig_ab for z in zeilen if erster < z.gueltig_ab <= letzter}):
        tarif = _allgemein_am(zeilen, tag)
        if tarif is not None and _bezugspreis(tarif) != _bezugspreis(folge[-1][1]):
            folge.append((tag, tarif))
    if len(folge) == 1:
        return None
    enden = [ab - timedelta(days=1) for ab, _ in folge[1:]] + [letzter]
    abschnitte = tuple(TarifAbschnitt(ab, bis, tarif) for (ab, tarif), bis in zip(folge, enden))
    lueckenlos = all(
        (gilt := _allgemein_am(zeilen, a.von + timedelta(days=n))) is not None and _bezugspreis(gilt) == _bezugspreis(a.tarif)
        for a in abschnitte for n in range((a.bis - a.von).days + 1))
    return Tarifwechsel(jahr, monat, abschnitte, lueckenlos)


def monate_mit_tarifwechsel(strompreise: Iterable[Strompreis], bis: date) -> list[Tarifwechsel]:
    """Alle Monate bis einschließlich ``bis``, in denen ein Tarif mit anderem Bezugspreis beginnt, aufsteigend."""
    zeilen = list(strompreise)
    monate = sorted({(z.gueltig_ab.year, z.gueltig_ab.month) for z in zeilen if z.gueltig_ab <= bis})
    return [w for w in (tarifwechsel_im_monat(zeilen, j, m) for j, m in monate) if w is not None]


async def lade_tarifwechsel(db: AsyncSession, anlage_id: int, jahr: int, monat: int) -> Optional[Tarifwechsel]:
    """:func:`tarifwechsel_im_monat` mit den Tarifzeilen der Anlage aus der Datenbank."""
    zeilen = (await db.execute(select(Strompreis).where(Strompreis.anlage_id == anlage_id))).scalars().all()
    return tarifwechsel_im_monat(zeilen, jahr, monat)


async def vorschlag_nach_tagen(db: AsyncSession, anlage, wechsel: Tarifwechsel) -> Optional[TagesVorschlag]:
    """Σ(Netzbezug des Tages × Arbeitspreis des Tages) ÷ Σ Netzbezug — der Vorschlag am Feld «Ø Strompreis».

    Die Tagesmengen sind die der Spalte *Netzbezug* der Tageswerte (``baue_tage_werte``), aus denen auch die Tageskosten
    entstehen. ``None``, wenn ein Tag des Monats keinen Netzbezug trägt oder kein Tarif an ihm gilt (nichts wird
    hochgerechnet), und wenn ein beteiligter Tarif keinen **einen** Arbeitspreis je Tag hat (dynamisch, Zeitfenster).
    """
    if not wechsel.lueckenlos or any(ist_dynamisch(a.tarif) or hat_zeitfenster(a.tarif) for a in wechsel.abschnitte):
        return None
    from backend.services.energie_profil.tage_werte import baue_tage_werte

    von, bis = wechsel.abschnitte[0].von, wechsel.abschnitte[-1].bis
    bezug = {tag: b.netzbezug_kwh for tag, b in await baue_tage_werte(db, anlage, von, bis, _nur_bilanzen=True)
             if b.netzbezug_erfasst}
    if len(bezug) != (bis - von).days + 1:
        return None
    preis = tagesgewichteter_arbeitspreis_cent(
        (kwh, a.tarif.netzbezug_arbeitspreis_cent_kwh)
        for a in wechsel.abschnitte for tag, kwh in bezug.items() if a.von <= tag <= a.bis)
    if preis is None:
        return None
    return TagesVorschlag(round(preis, 2), tuple(
        (a, sum(kwh for tag, kwh in bezug.items() if a.von <= tag <= a.bis)) for a in wechsel.abschnitte))
