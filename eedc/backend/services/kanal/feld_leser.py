"""Kanal vor Reihe, feldweise — die Feld-Auskunft der Tagesleser (Sensorwechsel mit Grund, Bauplan B-5, S-7; Sitzung 2).

**Was sie beantwortet.** Für einen Zählerschlüssel (``inv:<id>:<feld>``, auch eine Innengerät-Kopie ``…-<n>``) und das
Fenster, in dem die Zählerstand-Reihe ihn an einem Tag lesen würde: das **Δ seines eigenen Kanals** über genau dieses
Fenster — aber nur, wenn der Kanal das Fenster **voll** deckt (``lesen.Zeitraum.voll``, die eine Abdeckungsregel der
Lese-Schicht) und ein Mengen-Kanal (Art ``sum``) ist. Sonst keine Antwort, und der Leser bleibt bei der Reihe.

**Warum.** Die Reihe (``sensor_snapshots``) trägt, was HA zur Lesezeit sagte, mit der damals zugeordneten Entität; der
HA-Spiegel (``kanal_statistik``) trägt HAs Summe je Quelle mit Versatz über jeden Quellwechsel (``kanal_quelle``). An einer
Naht oder in einem fremden Abschnitt der Reihe (Produktiv, Wallbox «Ladung PV», 1.7.–10.8.2026: 15 Tage) liegt der Spiegel
richtig. Die Gruppen-Regel der Quellenwahl (``geraete_leser.waehle_gruppe``: fehlt EINEM Feld der Kanal, liest die ganze
Gruppe die Reihe) bleibt für Bilanz und Summen; die Tagesansicht liest jedes Feld für sich aus seinem Kanal, wenn der
Kanal es trägt — gemischt je **(Gerät, Feld, Innengerät-Kopie)**, die Summe des Ausgabe-Schlüssels danach.

**Dasselbe Fenster wie die Reihe.** Der Aufrufer reicht das Fenster, in dem er die Reihe an diesem Tag liest
(``boundary_range.tagesfenster_fuer`` mit denselben Argumenten) — am Bestandstag rückwärts ``[Vortag 23:00, 23:00)``, am
Kanal-Tag der Kalendertag. Eine Nachtladung 23–24 Uhr wandert damit nicht zwischen den Tagen (Messblatt §10 M2).

**Die Marke folgt der Quelle des Werts** (Bauplan §9 Nr. 24). ``voll`` heißt nur: über keinen Rand reicht eine Spanne, die
größer ist als das Fenster — nicht, dass der Kanal das Fenster bis zum Ende trägt (Kanal mit einem Stand je Tag: Fenster
``[Vortag 23:00, 23:00)``, gedeckt bis 00:00). Der Leser bildet die Abdeckungs-Marke deshalb aus ``gedeckt_von``/
``gedeckt_bis`` des Zeitraums nach derselben Regel wie bei der Reihe (``aggregator._kanal_rand_menge``). Ein Leser **ohne**
Marke (Bereichs-Leser, ``kanal_feldwerte_je_fenster``) nimmt den Kanal nur bei echter Deckung des Fensters (Entscheid H-K4 (a)).

Leser: ``snapshot/aggregator.get_tagesdetail_kwh`` (*Cockpit → Tag*, Wärme-Verlauf Stunden, Wärme-Verteilung Tag) ·
``snapshot/bereichs_leser.lade_tageswerte_je_geraet(kanal_zuerst=True)`` (Speicher-Netzladung der Monats-Fakten,
``monats_fakten/netzladung_tage.py``). Wächter «Reihen-Leser» (``tests/test_reihen_leser_waechter.py``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import TYPE_CHECKING, Iterable, Mapping, Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.kanal import ART_SUM

if TYPE_CHECKING:
    from backend.services.kanal.lesen import Zeitraum


def _ts(zeit: datetime) -> int:
    """Wanduhr (Prozesszone) als Unix-Sekunden — wie ``fenster._mitternacht``."""
    return int(round(zeit.timestamp()))


async def _mengen_kanaele(db: AsyncSession, anlage_id: int, keys: Iterable[str]) -> list:
    from backend.services.kanal.lesen import kanaele_laden

    return [k for k in (await kanaele_laden(db, anlage_id, keys)).values() if k.art == ART_SUM]


async def erste_mengen_zeile(db: AsyncSession, anlage_id: int, keys: Iterable[str]) -> Optional[datetime]:
    """N-831: die erste geschriebene Stunde der Mengen-Kanäle von ``keys`` (``angaben.erste_zeile``) — vor ihr deckt
    ``kanal_feldwerte_je_fenster`` kein Fenster. ``None`` ohne Mengen-Kanal oder ohne Zeile."""
    from backend.services.kanal.angaben import erste_zeile

    zeiten = [z for k in await _mengen_kanaele(db, anlage_id, keys) if (z := await erste_zeile(db, k.id)) is not None]
    return min(zeiten, default=None)


async def kanal_feldzeitraeume(db: AsyncSession, anlage_id: int, keys: Iterable[str], von: datetime,
                               bis: datetime) -> dict[str, "Zeitraum"]:
    """Je Schlüssel der Kanal-``Zeitraum`` über ``[von, bis)`` (Wanduhr der Reihe) — nur Schlüssel mit Mengen-Kanal und
    voller Auflösung (``voll``); ein Schlüssel ohne Antwort fehlt (der Leser nimmt dann die Reihe). Der Zeitraum trägt
    neben dem Δ ``gedeckt_von``/``gedeckt_bis``: ``voll`` ist eine **Auflösungsregel** (die Spanne über jeden Rand ist
    nicht größer als das Fenster), keine Deckung — der Leser bildet die Abdeckungs-Marke daraus wie bei der Reihe
    (Bauplan §9 Nr. 24). Eine Anweisung für die Kanäle, eine für die Randstände (im Lade-Kontext gemerkt)."""
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.kanal.lesen import zeitraum_stapel

    kanaele = await _mengen_kanaele(db, anlage_id, keys)
    if not kanaele:
        return {}
    zr = await zeitraum_stapel(db, kanaele, _ts(von), _ts(bis), jetzt=uhr())
    return {key: z for key, z in zr.items() if z.voll and z.delta is not None}


async def kanal_feldwerte(db: AsyncSession, anlage_id: int, keys: Iterable[str], von: datetime,
                          bis: datetime) -> dict[str, float]:
    """``kanal_feldzeitraeume``, nur das Δ je Schlüssel."""
    return {key: z.delta for key, z in (await kanal_feldzeitraeume(db, anlage_id, keys, von, bis)).items()}


def _monatswert_ist_differenz(key: str) -> bool:
    """Ist der Monatswert des Felds hinter ``key`` (``inv:<id>:<feld>``, ``basis:<feld>``) eine Zählerdifferenz
    (``karten.ist_zaehler_differenz_feld``: Kilometer, Ladevorgänge, WP-Starts, Betriebsstunden, jede Energie)? Der Stand
    eines Gas- oder Wasserzählers ist es nicht — sein Monatswert ist der Stand selbst (#377)."""
    from backend.core.field_definitions.karten import basis_feld_key, ist_zaehler_differenz_feld

    return ist_zaehler_differenz_feld(basis_feld_key(key.rsplit(":", 1)[-1]))


def _deckt(z) -> bool:
    """Der Kanal deckt das Fenster wirklich: voll aufgelöst UND vom Fensterbeginn bis zum Fensterende gedeckt."""
    return z.voll and z.delta is not None and z.gedeckt_von <= z.von and z.gedeckt_bis >= z.bis


async def kanal_feldwerte_je_fenster(
    db: AsyncSession, anlage_id: int, keys: Iterable[str], fenster_je_tag: Mapping[date, tuple[datetime, datetime]],
) -> dict[str, dict[date, float]]:
    """Für einen Bereich: je Schlüssel und Tag das Kanal-Δ über das Fenster des Tages — **nur bei echter Deckung**
    (``gedeckt_von ≤ von`` und ``gedeckt_bis ≥ bis``), nicht schon bei ``voll``. Grund (Bauplan §9, Entscheid H-K4 (a)): der
    Bereichs-Leser kann keine Abdeckungs-Marke tragen; ein «voller» Kanal mit einem Stand je Tag lieferte sonst die Menge des
    Vortags ohne Hinweis (``kanal.db``, 183 Tage). Ohne Deckung gilt die Reihe. EINE Anweisung für alle Randstände
    (``lesen.zeitraeume_stapel``)."""
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.kanal.lesen import zeitraeume_stapel

    kanaele = await _mengen_kanaele(db, anlage_id, keys)
    if not kanaele or not fenster_je_tag:
        return {}
    tage: Sequence[date] = list(fenster_je_tag)
    fenster = [(_ts(fenster_je_tag[t][0]), _ts(fenster_je_tag[t][1])) for t in tage]
    out: dict[str, dict[date, float]] = {}
    for key, liste in (await zeitraeume_stapel(db, kanaele, fenster, jetzt=uhr())).items():
        werte = {t: z.delta for t, z in zip(tage, liste) if _deckt(z)}
        if werte:
            out[key] = werte
    return out



@dataclass(frozen=True)
class Monatswert:
    """Der Monatswert eines Felds aus seinem Kanal: ``delta`` über ``[von, bis)``, ``gedeckt_von`` = Beginn der gespeicherten
    Werte (liegt er nach ``von``, beginnen sie erst im Zeitraum)."""

    delta: float
    von: int
    gedeckt_von: Optional[int]


async def kanal_monatszeitraeume(db: AsyncSession, anlage_id: int, keys: Iterable[str], von: datetime,
                                 bis: datetime, *, ohne_ruecksprung: bool = False) -> dict[str, Monatswert]:
    """**Abschnitt 2n (M4):** der Monatswert je Feld aus seinem Kanal — für einen Mengen-Kanal das Δ wie
    ``kanal_feldzeitraeume`` (volle Auflösung), dazu die **Stand-Kanäle, deren Monatswert eine Zählerdifferenz ist**
    (``_monatswert_ist_differenz``: Kilometer, Ladevorgänge, …) als Σ der Zuwächse ihrer Stunden — dieselbe Regel wie
    ``/tage-werte`` (``kanal_stunden._fahrt_summe``: die erste Zeile eines Kanals ist ein Stand, keine Menge, und zählt 0;
    ein Δ ab «Anfangsstand 0» gäbe dort den ganzen Tachostand); ein Rücksprung im Zeitraum ⇒ keine Antwort. Leser: der Vorschlag «gespeichert»
    (``monatsabschluss/views._gespeicherte_summe``) und der laufende Monat für ein Feld auf «Keine»
    (``aktueller_monat/quellen_leser._mit_keine_feldern``). Die Tagesleser bleiben bei ``kanal_feldzeitraeume``.

    ``ohne_ruecksprung`` (Abschnitt 2p, P6 a — nur der Vorschlag «gespeichert»): die Regel «Rücksprung im Zeitraum ⇒ keine
    Antwort» gilt dann auch für einen Mengen-Kanal (eine Stunde mit negativem Zuwachs, ebenso ein negatives Ergebnis); die
    Sichten fragen ohne und zeigen, was Home Assistant führt. Rücksprung heißt dabei: um mehr als die Toleranz des Befunds
    «Zähler läuft rückwärts» (``daten_checker/datenquelle/ha_rueckgang.TOLERANZ_KWH``, Abschnitt 2r, H57 = A) — Rundungsrauschen
    der Gleitkomma-Summe (Lab Anl. 5, 07.10.2026 09:00: −7,39·10⁻¹³) ist keiner."""
    from backend.models.kanal import ART_STAND
    from backend.services.daten_checker.datenquelle.ha_rueckgang import TOLERANZ_KWH
    from backend.services.kanal.bilanz_leser import uhr
    from backend.services.kanal.lesen import kanaele_laden, stunden_stapel, zeitraum_stapel

    alle = (await kanaele_laden(db, anlage_id, keys)).values()
    mengen = [k for k in alle if k.art == ART_SUM]
    staende = [k for k in alle if k.art == ART_STAND and _monatswert_ist_differenz(k.key)]
    out: dict[str, Monatswert] = {}
    if mengen:
        for key, z in (await zeitraum_stapel(db, mengen, _ts(von), _ts(bis), jetzt=uhr())).items():
            if z.voll and z.delta is not None:
                out[key] = Monatswert(z.delta, z.von, z.gedeckt_von)
        if ohne_ruecksprung and out:
            mit = [k for k in mengen if k.key in out]
            for key, st in (await stunden_stapel(db, mit, _ts(von), _ts(bis), jetzt=uhr())).items():
                if out[key].delta < -TOLERANZ_KWH or any(w.change is not None and w.change < -TOLERANZ_KWH
                                                         for w in st.werte):
                    out.pop(key, None)
    if staende:
        for key, st in (await stunden_stapel(db, staende, _ts(von), _ts(bis), jetzt=uhr())).items():
            zuwachs = [w for w in st.werte if w.change is not None]
            # Ein Rücksprung im Zeitraum (Zähler zurückgesetzt, z. B. «Ladevorgänge im Monat») macht die Summe mehrdeutig —
            # keine Aussage statt einer erfundenen Zahl.
            if st.voll and zuwachs and all(w.change >= 0 for w in zuwachs):
                out[key] = Monatswert(sum(w.change for w in zuwachs), st.von, zuwachs[0].start_ts)
    return out


__all__ = ["Monatswert", "kanal_feldwerte", "kanal_feldwerte_je_fenster", "kanal_feldzeitraeume", "kanal_monatszeitraeume"]
