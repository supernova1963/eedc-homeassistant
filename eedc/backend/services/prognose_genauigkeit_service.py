"""Prognose-Genauigkeit: welcher Prognosewert eines Tages gilt, und der mittlere Fehler der letzten N Tage.

Zwei Dinge stehen hier: der Prognosewert eines Tages je Quelle und Stand (die Güte, ``api/routes/prognose_guete.py``)
und die Abweichungs-Ampel des HA-Exports (S3/P6, ``eedc_mae_prozent``):

1. :func:`prognosen_zum_zeitpunkt` — der Prognosewert je Quelle für einen vergangenen Tag,
   zu einem von drei **Zeitpunkten** (N-782, «Mittag» seit Päckchen CC):

   * ``day_ahead`` — Σ der gespeicherten first-write-Stundenprofile: eedc
     ``pv_prognose_stundenprofil`` (die gezeigte, korrigierte Kanon-Reihe), OpenMeteo
     ``lern_soll_stundenprofil_kwh`` (roh, gekappt), Solcast ``solcast_prognose_stundenprofil``,
     SFML ``sfml_prognose_stundenprofil``. eedc, OpenMeteo und Solcast schreibt der Prefetch im
     ersten Lauf nach Mitternacht (bis 00:45; Solcast erst seit N-782 — davor beim ersten Aufruf
     der Live-Sicht), SFML nur die Live-Sicht beim ersten Aufruf des Tages.
   * ``mittag`` (Päckchen CC) — der Stand beim ersten Lauf 12:00–13:59 lokal (Prefetch bis 12:45 oder die Live-Sicht):
     eedc ``pv_prognose_eedc_mittag_kwh`` («heute (nachgeführt)» des Kanons; N-835: IST bis zur Messgrenze + Slots danach), OpenMeteo ``pv_prognose_om_mittag_kwh``
     (Modell-Tageswert des Laufs, gekappt), Solcast ``solcast_mittag_kwh`` (per Satellit nachgeführt), SFML
     ``sfml_mittag_kwh``. Ab dem Päckchen erhoben, ältere Tage ``None``; ein eedc-Stand ≤ 0 ist ``None`` (N-800).
   * ``abend`` — die eingefrorenen Abendstände: OpenMeteo ``pv_prognose_final_kwh`` (Fallback
     ``pv_prognose_kwh``, roh und **ungekappt**), eedc ``pv_prognose_eedc_final_kwh`` (seit N-782),
     Solcast ``solcast_prognose_kwh`` (letzter Schreiber, tagsüber per Satellit nachgeführt),
     SFML ``sfml_prognose_kwh``. (Die Güte nimmt SFML und NoxCast aus der Mitschrift, NoxCast am Abend mit
     «Prognose heute» — :data:`ABEND_AUS_FESTEM_TAGESWERT`, N-880.)

   Wo kein Wert aufgezeichnet ist, steht ``None`` — „nicht erhoben", keine Rückrechnung, kein
   Rückfall auf einen anderen Stand (N-547-Haltung).

2. :func:`eedc_mae_prozent` — der mittlere Fehler der eedc-Prognose, Zeitpunkt Day-Ahead.

⛔ **Bis N-782 war die eedc-Quelle hier „OpenMeteo-Endwert × heutiger Lernfaktor"** — ein
Skalar, rückwirkend auf alle Tage angewandt, und nicht die Prognose, die eedc an dem Tag gezeigt
hat (die läuft über die Korrekturprofil-Kaskade). Gemessen 9.11.2026 (Winterborn, 30 Tage):
Tabelle +13 % Bias, die gezeigte Prognose abends +4 %. Die eedc-Reihe hängt seitdem an keinem
Lernfaktor mehr: **ohne Day-Ahead-Profile keine Reihe und damit keine Schwelle** — dann entsteht
auch kein Ampel-Sensor (ADR-002/P4).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal, Optional, Sequence

from sqlalchemy import select

from backend.core.berechnungen.prognose_genauigkeit import (
    mae_prozent,
    relativer_tagesfehler_prozent,
)
from backend.models.tages_energie_profil import TagesZusammenfassung

logger = logging.getLogger(__name__)

#: Die drei Zeitpunkte des Genauigkeits-Trackings (N-782; «Mittag» seit Päckchen CC). Day-Ahead ist der Standard: er
#: vergleicht gleich lange Vorlaufzeiten; der Mittags- und der Abendstand von Solcast sind per Satellit nachgeführt.
Zeitpunkt = Literal["day_ahead", "mittag", "abend"]
ZEITPUNKT_STANDARD: Zeitpunkt = "day_ahead"


def profil_tageswert_kwh(profil: Optional[Sequence[Optional[float]]]) -> Optional[float]:
    """Tagessumme eines gespeicherten Stundenprofils (kWh-Slots) — ``None``, wenn nichts erhoben ist.

    ``None`` bei fehlendem oder leerem Profil **und** bei Σ ≤ 0: eine Reihe aus lauter Nullen ist
    kein Prognosestand, sondern „keine Daten" (der Solcast-Dienst füllte so die Heute-Slots, wenn
    die Quelle kein Profil lieferte, und die Live-Sicht hat solche Reihen bis N-782 eingefroren).
    """
    if not profil:
        return None
    summe = sum(v for v in profil if v is not None)
    return summe if summe > 0 else None


@dataclass(frozen=True)
class TagesPrognosen:
    """Die Prognosewerte eines Tages je Quelle zu einem Zeitpunkt (kWh, ``None`` = nicht erhoben)."""

    openmeteo_kwh: Optional[float]
    eedc_kwh: Optional[float]
    solcast_kwh: Optional[float]
    sfml_kwh: Optional[float]


def prognosen_zum_zeitpunkt(tz: TagesZusammenfassung, zeitpunkt: str) -> TagesPrognosen:
    """Die Prognosewerte eines vergangenen Tages zum gewählten Zeitpunkt (Modul-Kopf).

    Jeder Wert, der nicht ``"abend"`` oder ``"mittag"`` ist, gilt als Day-Ahead (der Standard der Route).
    """
    if zeitpunkt == "mittag":
        # N-800: ein gespeicherter eedc-Mittagsstand ≤ 0 ist «nicht erhoben» (Regel des Abendstands, Σ ≤ 0 = keine
        # Daten) — heilt Bestandszeilen, in denen ein später erster Lauf «IST bisher 0 + Rest 0» festgehalten hat.
        eedc_mittag = tz.pv_prognose_eedc_mittag_kwh
        return TagesPrognosen(
            openmeteo_kwh=tz.pv_prognose_om_mittag_kwh,
            eedc_kwh=eedc_mittag if eedc_mittag is not None and eedc_mittag > 0 else None,
            solcast_kwh=tz.solcast_mittag_kwh,
            sfml_kwh=tz.sfml_mittag_kwh,
        )
    if zeitpunkt == "abend":
        # Prognose-Kanon §6: der konvergenz-gefrorene Endwert hat Vorrang, solange ein Tag
        # noch nicht final ist der rollende Wert — die Vorrangregel aus der Zeit vor N-782.
        om = (
            tz.pv_prognose_final_kwh
            if tz.pv_prognose_final_kwh is not None
            else tz.pv_prognose_kwh
        )
        return TagesPrognosen(
            openmeteo_kwh=om,
            eedc_kwh=tz.pv_prognose_eedc_final_kwh,
            solcast_kwh=tz.solcast_prognose_kwh,
            sfml_kwh=tz.sfml_prognose_kwh,
        )
    return TagesPrognosen(
        openmeteo_kwh=profil_tageswert_kwh(tz.lern_soll_stundenprofil_kwh),
        eedc_kwh=profil_tageswert_kwh(tz.pv_prognose_stundenprofil),
        solcast_kwh=profil_tageswert_kwh(tz.solcast_prognose_stundenprofil),
        sfml_kwh=profil_tageswert_kwh(tz.sfml_prognose_stundenprofil),
    )


async def eedc_mae_prozent(
    db, anlage_id: int, *, heute: date, tage: int = 30
) -> tuple[Optional[float], int]:
    """``(MAE in %, Anzahl ausgewerteter Tage)`` der eedc-Prognose, Zeitpunkt Day-Ahead.

    Die eedc-Reihe ist die gezeigte Prognose (Σ ``pv_prognose_stundenprofil``, derselbe Wert wie
    die eedc-Spalte der Auswertung im Standard-Zeitpunkt) — kein Lernfaktor (N-782).

    ``heute`` ist ein **Parameter** und kein ``date.today()`` in dieser
    Funktion — dasselbe Muster wie ``grundlast_sensorwert``: sonst müsste jede
    Probe die Prozessuhr lesen und auf die Stunde ihres Laufs wetten (N-167).

    Returns:
        ``(None, 0)``, wenn kein Tag ein Day-Ahead-Profil und ein brauchbares IST hat.
    """
    try:
        von = heute - timedelta(days=tage)
        res = await db.execute(
            select(TagesZusammenfassung).where(
                TagesZusammenfassung.anlage_id == anlage_id,
                TagesZusammenfassung.datum >= von,
                TagesZusammenfassung.datum < heute,
            )
        )
        from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
        # Zählerlücken wie HA (§2): D und D+1 um ein Mitternachtsbündel sowie
        # Tage mit verworfener PV sind keine Einzeltage für einen Tagesfehler.
        ohne = await tage_ohne_tagesvergleich(db, anlage_id, "pv", von=von, bis=heute)
        tageszeilen = res.scalars().all()
        # HA-Bauform S5 (§3 (A) 11–15): PV-IST an der einen Stelle — an einem Kanal-Tag aus `kanal_tage`.
        from backend.services.energie_profil.kanal_stunden import pv_ist_je_tag

        ist_je_tag = await pv_ist_je_tag(db, anlage_id, tageszeilen)
        fehler: list[float] = []
        for tz in tageszeilen:
            if tz.datum in ohne:
                continue
            eedc = prognosen_zum_zeitpunkt(tz, ZEITPUNKT_STANDARD).eedc_kwh
            abweichung = relativer_tagesfehler_prozent(eedc, ist_je_tag.get(tz.datum))
            if abweichung is not None:
                fehler.append(abweichung)

        return mae_prozent(fehler), len(fehler)
    except Exception as e:  # der Export darf an der Genauigkeit nicht sterben
        logger.warning(
            "MAE-Ermittlung fehlgeschlagen (Anlage %s): %s: %s",
            anlage_id, type(e).__name__, e,
        )
        return None, 0


# ── «App: Prognose-Seiten» C3 — Güte in kWh (K3-3, K3-2), Nutzen der Korrektur (K3-4), Regel F-21 ──────────────────────
#
# Seit der Stufe C4 (O-10) trägt die Route ``/genauigkeit`` nur noch diese Felder — die alten (``mae``/``mbe``, Ausreißer,
# ``beste_quelle``, ``tage[]``) sind entfallen, SFML zählt wie jede Quelle. Die Formeln stehen im Layer
# (``core/berechnungen/prognose_genauigkeit.py``); hier wird nur gesammelt: welche Quelle zählt, welche Tage, welcher Stand.

#: K3-3 / K3-2: die Quellen der Güte-Tabelle, in dieser Reihenfolge — jede mit denselben Formeln, keine Ausnahme mehr.
GUETE_QUELLEN: tuple[str, ...] = ("eedc", "openmeteo", "solcast", "sfml", "noxcast")
#: F-21: die Quellen, die zum Home Assistant gehören und nicht zu einer Anlage (``solcast`` nur ohne eigenen API-Schlüssel).
HA_INTEGRATIONEN: tuple[str, ...] = ("solcast", "sfml", "noxcast")
#: K3-3 Punkt 2: diese Quellen nehmen alle vier Stände aus der Mitschrift (``prognose_staende``), die übrigen nur «Morgen».
NUR_MITSCHRIFT: tuple[str, ...] = ("sfml", "noxcast")
#: N-880: diese Quellen gehen am Stand «Abend» mit dem festen Tageswert der Mitschrift ein (``modell_tag_kwh`` =
#: «Prognose heute», von NoxCast um 6 Uhr festgeschrieben), nicht mit ``kwh`` («Erwartung heute» — abends der gezählte
#: Ertrag der Quelle). Ein Tag ohne diesen Wert fehlt (ältere Stände tragen ihn nicht; nichts wird nachgefüllt).
ABEND_AUS_FESTEM_TAGESWERT: tuple[str, ...] = ("noxcast",)
#: Die Stände der Güte (K3-3) und der Zeitpunkt der Tageszeile, den «Vortag», «Mittag», «Abend» lesen (N-782).
Stand = Literal["vortag", "morgen", "mittag", "abend"]
STAENDE: tuple[str, ...] = ("vortag", "morgen", "mittag", "abend")
STAND_ZU_ZEITPUNKT: dict[str, str] = {"vortag": "day_ahead", "mittag": "mittag", "abend": "abend"}
ZEITPUNKT_ZU_STAND: dict[str, str] = {"day_ahead": "vortag", "mittag": "mittag", "abend": "abend"}
#: F-21: Gründe, aus denen eine Quelle an einer Anlage nicht gezeigt und nicht gezählt wird.
GRUND_NICHT_GEWAEHLT = "nicht_gewaehlt"      # Home Assistant führt die Quelle, an dieser Anlage ist sie nicht gewählt
GRUND_KEINE_MITSCHRIFT = "keine_mitschrift"  # an diese Anlage schreibt die Mitschrift nicht
#: F-21 (Stufe C4, Nebenfund 3 der Sitzung 4): die Quelle gibt es an dieser Installation nicht — sie zählt nicht und wird
#: auch nicht als «nicht gezählt» genannt (:func:`nicht_gezaehlt_genannt`). Regel: :func:`_quellen_der_installation`.
GRUND_NICHT_VORHANDEN = "nicht_vorhanden"
#: Die Gründe, die eine Antwort als «nicht gezählt» nennt (ein Satz je Grund auf der Seite).
GRUENDE_GENANNT: tuple[str, ...] = (GRUND_NICHT_GEWAEHLT, GRUND_KEINE_MITSCHRIFT)
#: Wie weit vor der jüngsten Tageszeile eine Tageszeile als Spur einer Quelle zählt — so lange, wie die Mitschrift ihre
#: Stände aufbewahrt (ohne Uhr: die Spur altert mit den Daten, nicht mit dem Kalender).
SPUR_TAGE = 400
#: K3-3: die Vergleichsgrößen ohne Prognosequelle («Wetterdienst ohne Korrektur» ist die Zeile ``openmeteo``).
VERGLEICH_WIE_GESTERN = "wie_gestern"
VERGLEICH_MONATSMITTEL = "monatsmittel"


async def quellen_der_anlage(db, anlage) -> dict[str, Optional[str]]:
    """Regel F-21 — welche Quellen eedc an dieser Anlage zeigt und zählt, und warum eine nicht. Die EINE Stelle (Güte,
    später die Lese-Routen der Stufe C3).

    Je Quelle aus :data:`GUETE_QUELLEN`: ``None`` = zählt, sonst der Grund (:data:`GRUND_NICHT_GEWAEHLT`,
    :data:`GRUND_KEINE_MITSCHRIFT`). ``eedc`` und ``openmeteo`` gehören zur Anlage, ebenso ``solcast`` mit eigenem
    API-Schlüssel (``solcast_weg == "api"``). Eine Quelle des Home Assistant zählt, wenn (b) sie an dieser Anlage die
    **gewünschte** Prognosequelle ist — ``gewuenscht`` des Resolvers, vor dem Rückfall (sonst verschwände ihre Güte, sobald
    Home Assistant nicht erreichbar ist) — oder (a) diese Anlage die einzige ist, an die die Mitschrift schreibt; eine
    Demo-Anlage zählt dabei nicht mit (Merkmal ``ist_demo_anlage``). Die Regel gilt für den heutigen Bestand an Anlagen,
    nicht je Tag. *Grund:* eine Integration sagt den Ertrag eines Dachs voraus; gegen das Ist einer anderen Anlage gezählt,
    wäre jeder Tagesfehler falsch.

    Nur wenn ein Grund vorliegt (mehrere Anlagen oder keine Mitschrift): eine fragliche Quelle, die es an der Installation
    nicht gibt (:func:`_quellen_der_installation`), trägt den Grund :data:`GRUND_NICHT_VORHANDEN` — sie zählt nicht (wie
    jede Quelle mit Grund) und wird nicht genannt. An der einzigen Anlage (a) zählt eine Quelle des Home Assistant auch
    ohne Spur (``None``): eben erst eingerichtet, zeigt der Prognosen-Vergleich sie sofort; Güte, Kalender, Lagen, Stände
    und «heute» bilden ohne Werte bzw. Stände der Quelle keine Zeile, keine Linie und keinen Satz.
    """
    from backend.services.prognose_router import resolve_prognose_quelle
    from backend.services.solcast_service import solcast_weg

    gewuenscht = resolve_prognose_quelle(anlage).gewuenscht
    fraglich = [q for q in HA_INTEGRATIONEN
                if q != gewuenscht and not (q == "solcast" and solcast_weg(anlage) == "api")]
    grund = await _grund_ohne_wahl(db, anlage) if fraglich else None
    if grund is None:
        return {q: None for q in GUETE_QUELLEN}
    vorhanden = await _quellen_der_installation(db)
    return {q: ((grund if q in vorhanden else GRUND_NICHT_VORHANDEN) if q in fraglich else None) for q in GUETE_QUELLEN}


def nicht_gezaehlt_genannt(quellen: dict[str, Optional[str]]) -> list[tuple[str, str]]:
    """Die Quellen, die eine Antwort als «nicht gezählt» nennt, mit Grund — ohne die, die es an der Installation nicht gibt.
    Die eine Stelle für jede Route mit dem Feld ``quellen_nicht_gezaehlt`` (Güte, Kalender, Lagen, Stände, «heute»)."""
    return [(q, g) for q, g in quellen.items() if g in GRUENDE_GENANNT]


async def _quellen_der_installation(db) -> set[str]:
    """F-21 (Stufe C4): welche Quellen des Home Assistant es an dieser Installation gibt — nur aus dem, was eedc schon
    gespeichert hat, ohne Abruf an Home Assistant. Eine Quelle gibt es, wenn (1) die Mitschrift an irgendeiner Anlage
    einen Stand von ihr trägt (``prognose_staende``, 400 Tage), (2) sie an irgendeiner Anlage als Prognosequelle eingestellt
    ist (``anlagen.prognose_quelle``), oder (3) eine Tageszeile irgendeiner Anlage der :data:`SPUR_TAGE` Tage vor der jüngsten Tageszeile einen
    Wert von ihr trägt (``solcast_*`` bzw. ``sfml_*``: Tageswert, Mittagsstand, Day-Ahead-Profil; NoxCast hat keine
    Spalte). *Grenzen:* eine Integration, die eben erst eingerichtet ist und noch keine Spur hat, fehlt bis zum ersten
    Stand — gefragt wird das nur an Anlagen mit Grund (:func:`quellen_der_anlage`), an der einzigen Anlage zählt sie auch
    ohne Spur; eine entfernte bleibt so lange genannt, wie ihre Spur reicht."""
    from sqlalchemy import String, and_, cast, func, or_

    from backend.models.anlage import Anlage
    from backend.models.prognose_stand import PrognoseStand

    TZ = TagesZusammenfassung
    da = set((await db.execute(select(PrognoseStand.quelle).distinct())).scalars().all())
    da |= {q for q in (await db.execute(select(Anlage.prognose_quelle).distinct())).scalars().all() if q}
    juengste = (await db.execute(select(func.max(TZ.datum)))).scalar()
    seit = juengste - timedelta(days=SPUR_TAGE) if juengste is not None else None
    for q, zahlen, profil in (("solcast", (TZ.solcast_prognose_kwh, TZ.solcast_mittag_kwh), TZ.solcast_prognose_stundenprofil),
                              ("sfml", (TZ.sfml_prognose_kwh, TZ.sfml_mittag_kwh), TZ.sfml_prognose_stundenprofil)):
        if q in da or seit is None:
            continue
        # Ein Profil ist eine Spur, wenn es gespeichert ist — auch ein als JSON-«null» geschriebenes ``None`` ist keine.
        spur = or_(*[z.isnot(None) for z in zahlen], and_(profil.isnot(None), cast(profil, String) != "null"))
        treffer = (await db.execute(select(TZ.id).where(TZ.datum >= seit, spur).limit(1))).first()
        if treffer is not None:
            da.add(q)
    return da & set(HA_INTEGRATIONEN)


async def _grund_ohne_wahl(db, anlage) -> Optional[str]:
    """F-21 (a): ``None``, wenn diese Anlage die einzige ist, an die die Mitschrift schreibt (Demo-Anlagen daneben zählen
    nicht mit) — sonst der Grund. Das Prädikat ist das des Schreibers (``prognose_staende.schreibt_mitschrift``)."""
    from backend.models.anlage import Anlage
    from backend.services.community_senden import ist_demo_anlage
    from backend.services.prognose_staende import schreibt_mitschrift

    if not await schreibt_mitschrift(db, anlage):
        return GRUND_KEINE_MITSCHRIFT
    andere = (await db.execute(select(Anlage).where(Anlage.id != anlage.id))).scalars().all()
    for a in andere:
        if await schreibt_mitschrift(db, a) and not await ist_demo_anlage(db, a.id):
            return GRUND_NICHT_GEWAEHLT
    return None


def stand_der_anfrage(stand: Optional[str], zeitpunkt: str) -> str:
    """Der Stand der Güte-Tabelle: der angefragte, sonst der zum Zeitpunkt der alten Felder (``day_ahead`` → ``vortag``)."""
    return stand if stand in STAENDE else ZEITPUNKT_ZU_STAND.get(zeitpunkt, "vortag")


async def _prognose_je_tag(db, anlage_id: int, quelle: str, stand: str, tageszeilen: Sequence,
                           mit_staenden: set[str]) -> dict[date, float]:
    """Die Prognose ``P`` einer Quelle je Tag zum Stand (K3-3 Punkt 2): ``eedc``/``openmeteo``/``solcast`` «Vortag»,
    «Mittag», «Abend» aus der Tageszeile (:func:`prognosen_zum_zeitpunkt`), «Morgen» und jeder Stand von ``sfml``/``noxcast``
    aus der Mitschrift (Lesestellen in ``prognose_staende``); «Abend» von ``noxcast`` ist «Prognose heute» des letzten
    Stands mit diesem Wert (:data:`ABEND_AUS_FESTEM_TAGESWERT`, ``stand_abend_fest``, N-880). Kein Wert ⇒ der Tag fehlt."""
    from backend.services import prognose_staende as ps

    if stand != "morgen" and quelle not in NUR_MITSCHRIFT:
        zp = STAND_ZU_ZEITPUNKT[stand]
        werte = {tz.datum: getattr(prognosen_zum_zeitpunkt(tz, zp), f"{quelle}_kwh") for tz in tageszeilen}
        return {d: v for d, v in werte.items() if v is not None}
    if quelle not in mit_staenden:
        return {}
    fest = stand == "abend" and quelle in ABEND_AUS_FESTEM_TAGESWERT
    lesen = ps.stand_abend_fest if fest else {"vortag": ps.stand_vortag, "morgen": ps.stand_morgen,
                                               "mittag": ps.stand_mittag, "abend": ps.stand_abend}[stand]
    out: dict[date, float] = {}
    for tz in tageszeilen:
        s = await lesen(db, anlage_id, quelle, tz.datum)
        if s is not None:
            out[tz.datum] = s.modell_tag_kwh if fest else s.kwh
    return out


async def _ist_des_vortags(db, anlage_id: int, tag: date) -> Optional[float]:
    """Das Ist des Tags vor dem Fenster, nur mit Tagesvergleich — die Vergleichsgröße «wie gestern» des ersten Tags; das
    gemessene Ist wie die Güte (``pv_ist_gemessen_je_tag``: ohne PV-Schlüssel kein Ist)."""
    from backend.services.energie_profil.pv_ist_heute import pv_ist_gemessen_je_tag
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich

    zeile = (await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum == tag))).scalar_one_or_none()
    if zeile is None or tag in await tage_ohne_tagesvergleich(db, anlage_id, "pv", von=tag, bis=tag):
        return None
    return (await pv_ist_gemessen_je_tag(db, anlage_id, [zeile])).get(tag)


async def _wie_gestern(db, anlage_id: int, tage: list[date], ist: dict[date, float]) -> dict[date, float]:
    """Vergleichsgröße «wie gestern»: ``P_d = I_{d−1}``, nur mit gültigem Ist des Vortags (vorhanden, mit Tagesvergleich)."""
    if not tage:
        return {}
    vortag_erster = tage[0] - timedelta(days=1)
    gueltig = dict(ist)
    if vortag_erster not in gueltig:
        wert = await _ist_des_vortags(db, anlage_id, vortag_erster)
        if wert is not None:
            gueltig[vortag_erster] = wert
    return {d: gueltig[d - timedelta(days=1)] for d in tage if (d - timedelta(days=1)) in gueltig}


async def _monatsmittel(db, anlage_id: int, tage: list[date]) -> Optional[dict[date, float]]:
    """Vergleichsgröße «langjähriges Monatsmittel» aus der aktiven PVGIS-Prognose (A-25); ``None`` ohne aktive Prognose."""
    from backend.core.berechnungen.prognose_genauigkeit import monatsmittel_je_tag_kwh
    from backend.services.prognose_auswahl import lade_aktive_monatsprognosen

    je_monat = {m.monat: m.ertrag_kwh for m in await lade_aktive_monatsprognosen(db, anlage_id)}
    if not je_monat:
        return None
    return {d: monatsmittel_je_tag_kwh(je_monat[d.month], d.year, d.month) for d in tage
            if je_monat.get(d.month) is not None}


#: Die Zeilen der Tabelle «Prognosegüte» (Mindestfall, O-5): eedc, der Wetterdienst ohne Korrektur und die zwei
#: Vergleichsgrößen — soweit vorhanden. Eine fremde Quelle steht nur im Quellen-Vergleich (O-6).
MINDESTFALL_ZEILEN: tuple[tuple[str, str], ...] = (
    ("eedc", "quelle"), ("openmeteo", "quelle"), (VERGLEICH_WIE_GESTERN, "vergleich"), (VERGLEICH_MONATSMITTEL, "vergleich"),
)


@dataclass(frozen=True)
class GueteTabelle:
    """Eine Güte-Tabelle eines Stands (K3-3): Zeilen ``(Name, Art, Kennzahlen)`` über die gemeinsamen Tage DIESER Tabelle."""

    stand: str
    tage: int
    belastbar: bool
    zeilen: list[tuple[str, str, object]]
    monatsmittel_fehlt: Optional[str]
    #: K3-9: die gemeinsamen Tage selbst (``tage`` ist ihre Zahl), die Prognose je Zeile ``(Name, Art) → {Tag: P}`` und das
    #: gezählte Ist ``{Tag: I}`` — die Lese-Routen «guete/kalender» und «guete/lagen» zählen über genau diese Tage.
    gemeinsame_tage: tuple[date, ...] = ()
    reihen: dict = field(default_factory=dict)
    ist: dict = field(default_factory=dict)


@dataclass(frozen=True)
class GueteTabellen:
    """Die zwei Tabellen eines Stands (K3-3 Punkt 2: «Vergleichsmenge einer Tabelle»): ``mindestfall`` (Block
    «Prognosegüte», O-5) und ``quellen_vergleich`` (Block «Quellen-Vergleich», O-6) — jede mit ihren eigenen gemeinsamen
    Tagen. ``reihen`` trägt jede Zeile mit Wert (beide Tabellen; für die Tage des Fensters neben der Güte), ``ist`` das
    gezählte Ist."""

    mindestfall: GueteTabelle
    quellen_vergleich: GueteTabelle
    reihen: dict
    ist: dict


def _tabelle_aus(stand: str, reihen: dict, ist: dict, monatsmittel_fehlt: Optional[str]) -> GueteTabelle:
    """Eine Tabelle aus ihren Zeilen: Vergleichsmenge = die Tage mit Ist, an denen **jede** Zeile der Tabelle einen Wert
    hat; ohne jede Quellen-Zeile bleibt die Tabelle leer (die Vergleichsgrößen stehen nur «daneben»)."""
    from backend.core.berechnungen.prognose_genauigkeit import GUETE_BELASTBAR_AB_TAGEN, guete_kennzahlen

    if not any(art == "quelle" for _name, art in reihen):
        reihen = {}
    gemeinsam = [d for d in sorted(ist) if reihen and all(d in r for r in reihen.values())]
    zeilen = [(name, art, guete_kennzahlen([(r[d], ist[d]) for d in gemeinsam])) for (name, art), r in reihen.items()]
    return GueteTabelle(
        stand=stand, tage=len(gemeinsam), belastbar=len(gemeinsam) >= GUETE_BELASTBAR_AB_TAGEN, zeilen=zeilen,
        monatsmittel_fehlt=monatsmittel_fehlt, gemeinsame_tage=tuple(gemeinsam), reihen=reihen, ist=ist,
    )


async def guete_tabellen(db, anlage_id: int, tageszeilen: Sequence, ist_je_tag: dict, ohne_vergleich: set,
                         stand: str, quellen: dict[str, Optional[str]]) -> GueteTabellen:
    """K3-3 Punkt 2 — die Güte der **gezählten** Quellen und der zwei Vergleichsgrößen «wie gestern» und «Monatsmittel»,
    in zwei Tabellen mit je eigener Vergleichsmenge: «Prognosegüte» (Mindestfall: die Zeilen :data:`MINDESTFALL_ZEILEN`,
    soweit vorhanden) und «Quellen-Vergleich» (jede gezählte Quelle). Eine Quelle mit wenigen Tagen Mitschrift kürzt damit
    nur den Quellen-Vergleich, nicht die Prognosegüte.

    Ein Tag zählt mit Tagesvergleich (nicht in ``ohne_vergleich``) und Ist; eine Zeile entsteht, wenn sie an mindestens
    einem solchen Tag einen Wert hat. ``quellen``: das Ergebnis von :func:`quellen_der_anlage` — eine nicht gezählte
    Quelle (Grund gesetzt) wird **vor** der Bildung der gemeinsamen Tage verworfen (F-21) und ändert weder «Tage» noch einen
    Tagesfehler. Ein Tag, für den der PV-Zähler keine Zeile führt, hat kein Ist und zählt nicht (HP-1, docs/HA-PARITAET.md;
    bis 18.12.2026 Ertrag 0, F-23); die Menge der Lücke steht am ersten Tag mit Zeile.
    """
    from backend.services.prognose_staende import quellen_mit_staenden

    ist = {tz.datum: ist_je_tag[tz.datum] for tz in tageszeilen
           if tz.datum not in ohne_vergleich and ist_je_tag.get(tz.datum) is not None}
    zaehltage = [tz for tz in tageszeilen if tz.datum in ist]
    mit_staenden = await quellen_mit_staenden(db, anlage_id)
    reihen: dict[tuple[str, str], dict[date, float]] = {}
    for q in GUETE_QUELLEN:
        if quellen.get(q) is None:
            reihen[(q, "quelle")] = await _prognose_je_tag(db, anlage_id, q, stand, zaehltage, mit_staenden)
    tage = sorted(ist)
    reihen[(VERGLEICH_WIE_GESTERN, "vergleich")] = await _wie_gestern(db, anlage_id, tage, ist)
    monatsmittel = await _monatsmittel(db, anlage_id, tage)
    if monatsmittel is not None:
        reihen[(VERGLEICH_MONATSMITTEL, "vergleich")] = monatsmittel
    reihen = {k: v for k, v in reihen.items() if v}
    if not any(art == "quelle" for _name, art in reihen):
        reihen = {}    # ohne eine Quelle mit Werten keine Zeile — die Vergleichsgrößen stehen nur «daneben»
    fehlt = None if monatsmittel is not None else "keine_aktive_prognose"
    return GueteTabellen(
        mindestfall=_tabelle_aus(stand, {k: r for k, r in reihen.items() if k in MINDESTFALL_ZEILEN}, ist, fehlt),
        quellen_vergleich=_tabelle_aus(stand, {k: r for k, r in reihen.items() if k[1] == "quelle"}, ist, None),
        reihen=reihen, ist=ist,
    )


def korrektur_nutzen_je_monat(tageszeilen: Sequence, ist_je_tag: dict, ohne_vergleich: set) -> list[tuple[str, Optional[float], int]]:
    """K3-4 — je Kalendermonat ``(JJJJ-MM, Nutzen in kWh je Tag, Tage)``: um wie viel die gelernte Korrektur die Prognose
    näher ans Ist gebracht hat. Je Tag mit Tagesvergleich aus den drei gespeicherten Größen — ``roh`` = Σ
    ``lern_soll_stundenprofil_kwh``, ``korrigiert`` = Σ ``pv_prognose_stundenprofil`` (Stand Vortag, beide über
    :func:`prognosen_zum_zeitpunkt`), Ist = ``pv_ist_gemessen_je_tag`` (der Aufrufer übergibt es); fehlt eine, zählt der Tag nicht. Unabhängig von der Regel
    F-21 und von ``services/prognose_korrektur_nutzen.py`` (dem 30-Tage-Wächter, unberührt)."""
    from backend.core.berechnungen.prognose_genauigkeit import korrektur_nutzen_tag_kwh, mittel_je_tag_kwh

    je_monat: dict[str, list[float]] = {}
    for tz in tageszeilen:
        if tz.datum in ohne_vergleich:
            continue
        p = prognosen_zum_zeitpunkt(tz, ZEITPUNKT_STANDARD)
        nutzen = korrektur_nutzen_tag_kwh(p.openmeteo_kwh, p.eedc_kwh, ist_je_tag.get(tz.datum))
        if nutzen is not None:
            je_monat.setdefault(tz.datum.strftime("%Y-%m"), []).append(nutzen)
    return [(m, mittel_je_tag_kwh(w), len(w)) for m, w in sorted(je_monat.items())]


# ── K3-9 · Lese-Routen der Güte («guete», «guete/kalender», «guete/lagen») ─────────────────────────────────────────────
#
# Eine Lesart (Auftrag Sitzung 6, Punkt 0): das Tages-Ist nur über ``pv_ist_gemessen_je_tag``, die Tage über
# ``tage_ohne_tagesvergleich``; Kalender und Lagen zählen über die gemeinsamen Tage der Güte-Tabellen desselben Stands und
# Zeitraums (Kalender und erste Gruppierung: Tabelle «Prognosegüte»; zweite Gruppierung: «Quellen-Vergleich») — nie über
# ``tage[]`` der alten Felder. Ein Tag, für den der PV-Zähler keine Zeile führt, hat kein Ist (HP-1, docs/HA-PARITAET.md;
# bis 18.12.2026 Ertrag 0, F-23); «kein Ist» heißt: kein PV-Schlüssel bzw. kein Zähler der Bilanz mit Zeile.

#: Gründe, aus denen ein Kalendertag keine Abweichung trägt (O-7).
GRUND_KEIN_IST = "kein_ist"                          # keine Tageszeile oder kein PV-Schlüssel (Punkt 0)
GRUND_OHNE_TAGESVERGLEICH = "ohne_tagesvergleich"    # Mitternachtsbündel oder verworfene PV (Zählerlücken wie HA)
GRUND_KEINE_PROGNOSE = "keine_prognose"              # die Quelle nennt für den Tag keinen Wert zum Stand
GRUND_NICHT_GEMEINSAM = "nicht_in_allen_zeilen"      # eine andere Zeile der Tabelle hat an dem Tag keinen Wert
#: HP-3 (docs/HA-PARITAET.md): der PV-Zähler deckt den Tag nicht ganz (Lücke am Rand) — kein Vergleichstag; statt
#: ``kein_ist`` in den Tagen neben der Güte (``tage_der_tabelle``), im Fehlerkalender (``kalender_der_quelle``) und in den
#: «Ständen eines Tages» (``api/routes/prognose_guete.py::get_staende``, Feld ``ist_grund``).
GRUND_RANDLUECKE = "pv_randluecke"


@dataclass(frozen=True)
class GueteGrundlage:
    """Die Bausteine einer Güte-Anfrage: Fenster ``von`` … ``bis`` (gestern), Tageszeilen, gemessenes Ist, Tage ohne
    Tagesvergleich, Regel F-21 und die zwei Güte-Tabellen des Stands (:class:`GueteTabellen`)."""

    von: date
    bis: date
    tageszeilen: list
    ist_je_tag: dict
    ohne_vergleich: set
    quellen: dict
    tabellen: GueteTabellen
    #: O-10 (Stufe C4): die Prognose jeder gezählten Quelle an den Tagen, die keine Tabelle zählt (ohne Ist oder ohne
    #: Tagesvergleich) — ``{Quelle: {Tag: kWh}}``; für die Tage des Fensters neben der Güte, nie für eine Kennzahl.
    prognosen_ungezaehlt: dict = field(default_factory=dict)

    @property
    def mindestfall(self) -> GueteTabelle:
        """Die Tabelle «Prognosegüte» (O-5) — ihre gemeinsamen Tage tragen Tage-Liste, Kalender und die erste Gruppierung."""
        return self.tabellen.mindestfall

    @property
    def quellen_vergleich(self) -> GueteTabelle:
        """Die Tabelle «Quellen-Vergleich» (O-6) — eigene gemeinsame Tage über die gezählten Quellen."""
        return self.tabellen.quellen_vergleich


async def guete_grundlage(db, anlage, *, heute: date, tage: int, stand: str) -> GueteGrundlage:
    """Die Tage ``heute − tage`` bis gestern — dieselbe Fensterregel und dieselben Bausteine wie die Felder ``guete`` und
    ``quellen_vergleich`` der Route ``/genauigkeit`` (``prognose_guete._guete_felder``)."""
    from backend.services.energie_profil.pv_ist_heute import pv_ist_gemessen_je_tag
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
    from backend.services.prognose_staende import quellen_mit_staenden

    von, bis = heute - timedelta(days=tage), heute - timedelta(days=1)
    zeilen = list((await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == anlage.id, TagesZusammenfassung.datum >= von,
        TagesZusammenfassung.datum < heute,
    ).order_by(TagesZusammenfassung.datum))).scalars().all())
    ohne = await tage_ohne_tagesvergleich(db, anlage.id, "pv", von=von, bis=bis)
    ist = await pv_ist_gemessen_je_tag(db, anlage.id, zeilen)
    quellen = await quellen_der_anlage(db, anlage)
    tabellen = await guete_tabellen(db, anlage.id, zeilen, ist, ohne, stand, quellen)
    rest = [tz for tz in zeilen if tz.datum not in tabellen.ist]
    ungezaehlt: dict = {}
    if rest:
        mit_staenden = await quellen_mit_staenden(db, anlage.id)
        for q in GUETE_QUELLEN:
            if quellen.get(q) is None:
                werte = await _prognose_je_tag(db, anlage.id, q, stand, rest, mit_staenden)
                if werte:
                    ungezaehlt[q] = werte
    return GueteGrundlage(von, bis, zeilen, ist, ohne, quellen, tabellen, ungezaehlt)


def _grund_ohne_abweichung(g: GueteGrundlage, reihe: Optional[dict], tag: date) -> str:
    if g.ist_je_tag.get(tag) is None:
        return GRUND_KEIN_IST
    if tag in g.ohne_vergleich:
        return GRUND_OHNE_TAGESVERGLEICH
    if reihe is None or tag not in reihe:
        return GRUND_KEINE_PROGNOSE
    return GRUND_NICHT_GEMEINSAM


def tage_der_tabelle(g: GueteGrundlage, *, randluecke: frozenset
                     ) -> list[tuple[date, Optional[float], Optional[str], dict]]:
    """O-5 (Tages-Ist neben der Güte, Stufe C4) — je Kalendertag des Fensters ``(Tag, gemessenes Ist, Grund, Prognose je
    Zeile)``. Grund ``None`` genau an den gemeinsamen Tagen der Tabelle «Prognosegüte» (Mindestfall); sonst der Grund wie im
    Kalender, gefragt an den Zeilen dieser Tabelle: ohne jede Zeile mit Wert ``keine_prognose``, mit einer
    ``nicht_in_allen_zeilen``. Das Ist ist das gezählte (``pv_ist_gemessen_je_tag``): ein Tag ohne PV-Schlüssel hat keins,
    ein Tag mit gemessenen 0 kWh steht mit 0. Kein Tag fällt heraus. Die Prognose je Zeile kommt an den Tagen mit
    Tagesvergleich und Ist aus jeder Zeile beider Tabellen (``tabellen.reihen`` — der 7-Tage-Vergleich liest auch die fremden
    Quellen); an den übrigen Tagen (O-10) die Prognose jeder gezählten Quelle zum selben Stand (``prognosen_ungezaehlt``) —
    die Vergleichsgrößen «wie gestern» und «Monatsmittel» stehen nur an Tagen mit Ist.

    ``randluecke`` (HP-3, docs/HA-PARITAET.md): die Tage, an denen der PV-Zähler eine Zeile führt, den Tag aber nicht ganz
    deckt (``pv_ist_heute.pv_randluecke_tage(mit_wert=True)``) — sie tragen ``pv_randluecke`` statt ``kein_ist``. Das Ist
    bleibt das gezählte (``None``, kein Vergleichstag): die Tabelle liest den Wert wie Cockpit → Tag nicht ein zweites Mal.
    Güte, Spanne, Lernfaktor und Korrekturprofil sind davon nicht berührt."""
    gemeinsam = set(g.mindestfall.gemeinsame_tage)
    reihen_mf = g.mindestfall.reihen.values()
    out = []
    tag = g.von
    while tag <= g.bis:
        werte = {name: r[tag] for (name, _art), r in g.tabellen.reihen.items() if tag in r}
        werte.update({q: r[tag] for q, r in g.prognosen_ungezaehlt.items() if tag in r and q not in werte})
        # ``_grund_ohne_abweichung`` fragt eine Reihe: eine mit Wert an diesem Tag, wenn irgendeine Zeile der Tabelle
        # «Prognosegüte» einen hat.
        mit_wert = any(tag in r for r in reihen_mf)
        grund = None if tag in gemeinsam else _grund_ohne_abweichung(g, {tag: None} if mit_wert else None, tag)
        if grund == GRUND_KEIN_IST and tag in randluecke:
            grund = GRUND_RANDLUECKE
        out.append((tag, g.ist_je_tag.get(tag), grund, werte))
        tag += timedelta(days=1)
    return out


def kalender_der_quelle(g: GueteGrundlage, quelle: str, *, randluecke: frozenset
                        ) -> list[tuple[date, Optional[float], Optional[str], Optional[str]]]:
    """O-7 — je Kalendertag des Fensters ``(Tag, P − I in kWh, Stufe, Grund)`` der Zeile ``quelle``: Abweichung und Stufe
    (Layer ``kalender_tag``) genau an den Tagen, an denen jede Zeile der Tabelle «Prognosegüte» **und** die Quelle einen
    Wert haben — für eedc und den Wetterdienst ohne Korrektur (Zeilen der Tabelle) sind das ihre gemeinsamen Tage; sonst der
    Grund. Die Quelle selbst kann eine fremde sein (Quelle der Seite). ``randluecke`` (HP-3): dieselbe Menge wie
    ``tage_der_tabelle`` — ein Tag, an dem der PV-Zähler eine Zeile führt, den Tag aber nicht ganz deckt, trägt
    ``pv_randluecke`` statt ``kein_ist``; Abweichung und Stufe bleiben ``None`` (kein Vergleichstag)."""
    from backend.core.berechnungen.prognose_genauigkeit import kalender_tag

    reihe = g.tabellen.reihen.get((quelle, "quelle"))
    gefaerbt = {d for d in g.mindestfall.gemeinsame_tage if d in reihe} if reihe is not None else set()
    out = []
    tag = g.von
    while tag <= g.bis:
        if tag in gefaerbt:
            abweichung, stufe = kalender_tag(reihe[tag], g.tabellen.ist[tag])
            out.append((tag, abweichung, stufe, None))
        else:
            grund = _grund_ohne_abweichung(g, reihe, tag)
            out.append((tag, None, None, GRUND_RANDLUECKE if grund == GRUND_KEIN_IST and tag in randluecke else grund))
        tag += timedelta(days=1)
    return out


async def wetter_symbol_je_tag(db, anlage_id: int, von: date, bis: date) -> dict[date, str]:
    """Das Tages-Wettersymbol je Tag (#296 #2; aus der Route ``/genauigkeit`` hierher, Stufe C4 O-10): die Stunden des
    Energieprofils tragen den Wettercode, der Tag nicht — je Tag mittlere Bewölkung, Summe Niederschlag und der Code der
    Stunde nächst 13 Uhr, über ``wetter_symbol_aus_tag`` (dieselben Symbole wie der Vorhersage-Weg)."""
    from backend.models.tages_energie_profil import TagesEnergieProfil as TEP
    from backend.services.wetter.utils import wetter_symbol_aus_tag

    zeilen = (await db.execute(select(TEP.datum, TEP.stunde, TEP.bewoelkung_prozent, TEP.niederschlag_mm, TEP.wetter_code)
                               .where(TEP.anlage_id == anlage_id, TEP.datum >= von, TEP.datum <= bis))).all()
    bew: dict = {}
    nieder: dict = {}
    codes: dict = {}
    for datum, stunde, b, n, code in zeilen:
        if b is not None:
            bew.setdefault(datum, []).append(b)
        if n is not None:
            nieder[datum] = nieder.get(datum, 0.0) + n
        if code is not None:
            codes.setdefault(datum, []).append((stunde, code))
    out: dict[date, str] = {}
    for d in set(bew) | set(nieder) | set(codes):
        c = codes.get(d)
        mittag_code = min(c, key=lambda x: abs(x[0] - 13))[1] if c else None
        b = bew.get(d)
        out[d] = wetter_symbol_aus_tag(mittag_code, sum(b) / len(b) if b else None, nieder.get(d))
    return out


async def wetterlage_je_tag(db, anlage_id: int, von: date, bis: date) -> dict[date, str]:
    """Die Wetterlage je Tag (``services/wetter/utils.klassifiziere_tag`` über die Stunden des Energieprofils); ein Tag
    ohne klassifizierte Stunde mit Strahlung ist ``ohne_wetter``. Je Stunde zählt die erste Zeile."""
    from backend.models.tages_energie_profil import TagesEnergieProfil as TEP
    from backend.services.wetter.utils import LAGE_OHNE_WETTER, klassifiziere_tag

    zeilen = (await db.execute(select(
        TEP.datum, TEP.stunde, TEP.globalstrahlung_wm2, TEP.bewoelkung_prozent, TEP.niederschlag_mm, TEP.wetter_code,
    ).where(TEP.anlage_id == anlage_id, TEP.datum >= von, TEP.datum <= bis).order_by(TEP.datum, TEP.stunde, TEP.id))).all()
    je_tag: dict[date, dict[int, tuple]] = {}
    for datum, stunde, *wetter in zeilen:
        je_tag.setdefault(datum, {}).setdefault(stunde, tuple(wetter))
    return {d: klassifiziere_tag(stunden.values()) or LAGE_OHNE_WETTER for d, stunden in je_tag.items()}


def guete_nach_gruppen(tabelle: GueteTabelle, gruppe_je_tag: dict, reihenfolge: Sequence[str]) -> list[tuple]:
    """O-8 — die Kennzahlen jeder Zeile der Tabelle je Gruppe (Wetterlage oder Monat) über die gemeinsamen Tage der Gruppe:
    ``[(Gruppe, Tage, [(Name, Art, Kennzahlen)])]`` in ``reihenfolge``, danach unbekannte Gruppen sortiert. Jeder gemeinsame
    Tag liegt in genau einer Gruppe — die Tage aller Gruppen ergeben ``tabelle.tage``."""
    from backend.core.berechnungen.prognose_genauigkeit import guete_kennzahlen

    gruppen: dict[str, list[date]] = {}
    for d in tabelle.gemeinsame_tage:
        gruppen.setdefault(gruppe_je_tag[d], []).append(d)
    folge = [g for g in reihenfolge if g in gruppen] + sorted(g for g in gruppen if g not in reihenfolge)
    return [(g, len(gruppen[g]), [(name, art, guete_kennzahlen([(r[d], tabelle.ist[d]) for d in gruppen[g]]))
                                  for (name, art), r in tabelle.reihen.items()]) for g in folge]
