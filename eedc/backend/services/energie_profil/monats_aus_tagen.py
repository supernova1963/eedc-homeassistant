"""Monats-Summen aus der **lokalen** Tagesebene — reines Lesen (Fund N-121).

**Warum es das gibt.** Die Monats-Fakten-Schicht kennt einen Monat nur, wenn er
eine DB-Spur hat: eine ``Monatsdaten``-Zeile (entsteht erst beim Monatsabschluss)
oder eine ``InvestitionMonatsdaten``-Zeile. Einen automatischen Monatsabschluss
gibt es nicht — der Monatswechsel-Job (``scheduler.py::monthly_snapshot_job``)
setzt nur einen Log-Zeitstempel. Damit fehlt dem *laufenden* Monat die Spur
**immer**, und dem Vormonat so lange, bis jemand den Abschluss macht. In
*Cockpit → Jahr* stand deshalb eine Kopfzahl über acht Monate über einem Verlauf
mit sechs Balken (an Gernots Anlage gemessen: Juli — der ertragsstärkste Monat
des Jahres — und August fehlten).

**Warum die Tagesebene die richtige Quelle ist.** Sie liegt **lokal** und wird
von den ohnehin laufenden Snapshot-Jobs geschrieben. Ein Lesepfad darauf kostet
**null zusätzliche Home-Assistant-Abfragen** — das ist die Auflage, unter der
diese Erweiterung entschieden wurde (Entscheid Gernot 2026-08-03, direkt nach der
mit **L-1** gewonnenen HA-Entlastung: „Monatsfakten erweitern, aber Achtung gerade
erst HA DB Last reduziert").

**Warum das kein zweiter Tag→Monat-Falter ist** ([[feedback_aggregations_drift]],
Präzedenz ``komponenten_beitraege`` v3.33). Zwei Faltungen derselben Quelle sind
die Drift-Klasse, gegen die dieses Projekt seit zehn Vorfällen arbeitet. Hier
entsteht keine:

- ``rollup_month`` (nebenan) ist **kein** Konkurrent: es faltet fünf *andere*
  Felder (Überschuss, Defizit, Vollzyklen, Performance Ratio, Peak-Netzbezug) und
  **schreibt** sie in ``Monatsdaten``. Die Energiemengen fasst es gar nicht an.
- Die Faltung selbst kommt aus dem Berechnungs-Layer: ``bilanz_aus_stundenrows``
  (ADR-001) — derselbe Helfer, den die Tages-Tabelle benutzt, hier nur über die
  Stunden eines ganzen Monats statt eines Tages. Σ über Stunden ist assoziativ,
  die additive Symmetrie zum Tag bleibt damit per Konstruktion erhalten.
- Der PV/BKW-Split kommt aus ``summe_pv_anlage_kwh``/``summe_bkw_kwh`` auf
  ``TagesZusammenfassung.komponenten_kwh`` — dieselben Helfer und dieselbe
  Whitelist wie in der Tages-Tabelle.

**Gemessen, nicht angenommen** (Anlage 1, 2026-08-03, v4.0.8): über sechs Monate,
für die es *beide* Quellen gibt, weicht die Tages-Σ maximal **0,8 kWh** von der
DB-Zeile ab (0,05 %). Für Juli und August — die Monate ohne DB-Spur — trifft sie
die HA-Statistics-Kaskade der Kachel auf allen vier Größen: PV 1843,2 gegen
1843,25 · Einspeisung 1343,9 gegen 1343,91 · Netzbezug 10,3 gegen 10,31.
Das „Σ Tage ≠ Monat"-Risiko (dokumentiert für CO₂-Tageswerte und den Flex-Ø)
greift für **diese** Größen also nicht.

**Grenze.** Tageszeilen entstehen nur, wo Datenquellen zugeordnet sind
(``aggregate_day`` liest ``anlage.sensor_mapping``; das deckt HA-Sensor **und**
MQTT ab). Wer rein manuell pflegt, hat keine — dort füllt sich aber auch die
Kachel nicht, es gibt also keine Diskrepanz zu heilen. Ein Monat mit Zuordnung,
aber ohne je gelaufene Aggregation (Add-on war aus, kein Vollbackfill) bleibt
weiterhin unsichtbar; sein Reparaturweg ist der Vollbackfill aus LTS.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen import (
    TagesBilanz,
    bilanz_aus_stundenrows,
    bkw_gemessen_kwh_je_investition,
    monatsbilanz_aus_tagen,
    summe_bkw_kwh,
    summe_pv_anlage_kwh,
)
from backend.core.berechnungen.energie import pv_anlage_gemessen_kwh
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung

#: ``(jahr, monat)`` — dieselbe Achse wie die Monats-Fakten-Schicht.
MonatsSchluessel = tuple[int, int]


@dataclass(frozen=True)
class TagesMonatsSumme:
    """Die Monatsgrößen, die die Tagesebene **belegen kann** — mehr nicht.

    Bewusst schmal: Euro-Positionen, E-Mobilität, Wärmemengen und die
    §51-Mitschrift haben auf Tagesebene entweder keine Entsprechung oder eine
    mit anderer Semantik. Wer sie hier ergänzt, muss den Vergleich gegen die
    DB-Quelle genauso messen wie oben für PV/Zähler/Speicher geschehen.

    ``tage``/``stunden`` sind die Belegdichte — ein Monat mit drei Tageszeilen
    (laufender Monat) ist eine *vollständige* Aussage über diese drei Tage, aber
    keine über den Monat. Wer eine Hochrechnung daraus macht, macht sie selbst.
    """

    einspeisung_kwh: float = 0.0
    netzbezug_kwh: float = 0.0
    pv_module_kwh: float = 0.0
    bkw_kwh: float = 0.0
    #: Σ der **gemessenen** `bkw_<id>`-Tageswerte je Balkonkraftwerk (ohne Marke
    #: `kwp_anteil`, N-628) — die eigene BKW-Zeile des laufenden Monats. ``bkw_kwh``
    #: daneben zählt jeden Key und bleibt Teil der PV-Achse (``pv_kwh``).
    bkw_gemessen_je_inv: dict[str, float] = field(default_factory=dict)
    #: Σ ALLER `bkw_<id>`-Tageswerte je Balkonkraftwerk (N-627) — für den
    #: Tageswert-Rückfall der Monats-Fakten, der das Segment eines im Monat
    #: abgetretenen Balkonkraftwerks den Modulen zuschlägt.
    bkw_je_inv: dict[str, float] = field(default_factory=dict)
    speicher_ladung_kwh: float = 0.0
    speicher_entladung_kwh: float = 0.0
    #: N-585: hat mindestens eine Stunde des Monats einen Einspeise- bzw. Netzbezugswert getragen — auch 0?
    #: (``MonatsBilanz.*_erfasst``). ⚠ Die Mengen darüber sind ohne jede Messung ebenfalls 0,0; erst dieses Flag
    #: trennt „gemessen 0" (flacher Zähler) von „nicht zugeordnet" (alle Stunden ohne Wert).
    einspeisung_erfasst: bool = False
    netzbezug_erfasst: bool = False
    #: Harte Regel «Zähler und HA-Parität» Nr. 2 c (Etappe 1, Lauf 2): mindestens ein Tag trägt einen ``pv_``-Schlüssel
    #: (Module) bzw. einen gemessenen ``bkw_``-Schlüssel (ohne Marke ``kwp_anteil``) mit Zahl — auch 0 —, und die
    #: Speicher-Marken der Tage (``MonatsBilanz.speicher_*_erfasst``). Sie trennen «Zeile mit Σ 0» (0) von «keine Zeile»
    #: (kein Wert); die Mengen sind in beiden Fällen 0,0.
    pv_erfasst: bool = False
    #: … je Balkonkraftwerk (Investitions-ID als Text), damit ein im Monat abgetretenes (N-627) keine eigene Zeile macht.
    bkw_erfasst_ids: frozenset = frozenset()
    speicher_ladung_erfasst: bool = False
    speicher_entladung_erfasst: bool = False
    #: Abgeleiteter PV-/Netz-Anteil der Heimladung (N-141 Weg c). ⚠ **Das ist
    #: die einzige E-Mob-Größe hier, und sie ist mit Bedacht keine Ladungs-
    #: MENGE**, sondern eine Aufteilung: die Menge bleibt Sache der
    #: Monatszeile. Die Auflage aus dem Klassen-Docstring ist erfüllt — die
    #: Regel wurde am 2026-08-08 gegen evcc als externe Referenz vermessen
    #: (963 kWh, −3,2 pp), nachzulesen im Archiv `docs/archive/KONZEPT-WALLBOX-EAUTO-2026-08-28.md`
    #: Phase 5; die Messung vom 14.12.2026 steht in BERECHNUNGEN «PV-Anteil der Heimladung».
    emob_ladung_pv_abgeleitet_kwh: float = 0.0
    emob_ladung_netz_abgeleitet_kwh: float = 0.0
    #: N-569-Ergänzung: davon aus dem Speicher (Teilmenge des PV-Teils); ``None`` = kein Tag
    #: des Monats trug einen Speicherwert (ohne Speicherzähler: keine Aussage).
    emob_ladung_speicher_abgeleitet_kwh: Optional[float] = None
    tage: int = 0
    stunden: int = 0
    #: Erster und letzter Tag **mit Spur** (N-472). ⭐ Sie machen aus der
    #: Belegdichte oben eine *ausweisbare* Abdeckung: Wer diese Summe als
    #: Monatswert zeigt, kann daneben schreiben, ab wann sie misst — und genau
    #: das verlangt P4, wenn die Tagesebene erst mitten im Monat beginnt (ein
    #: später eingerichtetes Add-on, ein Vollbackfill, der nicht zurückreicht).
    #:
    #: ⚠ **Sie beschreiben die Ränder, nicht die Lückenlosigkeit dazwischen.**
    #: Ein Loch in der Mitte (Add-on war drei Tage aus) sieht man ihnen nicht
    #: an; dafür ist der Daten-Checker zuständig, der fehlende Tage meldet.
    erster_tag: Optional[date] = None
    letzter_tag: Optional[date] = None
    #: N-726: erster und letzter Tag MIT STUNDENZEILEN — ``"stunden"`` über alle Tage, ``"einspeisung"``/``"netzbezug"``
    #: über die Tage, an denen mindestens eine Stunde dieses Feld trug (auch 0, ``TagesBilanz.*_erfasst``). Sie machen
    #: aus ``*_erfasst`` („irgendeine Stunde") eine Abdeckung DES FELDES: trägt der Netz-Zähler nur den ersten Tag, die
    #: übrigen Größen aber drei, misst der Netzbezug eine Teilsumme. Nur aus Stundenzeilen des Bestands — ein Kanal-Monat
    #: (Pseudo-Zeile ohne Stunden, ``kanal/bilanz_leser.als_monatssumme``) deckt per Quellenwahl voll und trägt nichts.
    #: Fehlt ein Schlüssel, gab es keine solche Stunde.
    abdeckung_je_feld: dict[str, tuple[date, date]] = field(default_factory=dict)
    #: HA-Bauform E4a-2 (Weg 2, nur Kanal-Monate): ``max(0, Σ Geräte − Anlagenzähler)``; ``None`` im Bestand und ohne
    #: Anlagenzähler. Bewertet nur unter dem Messpunkt-Vertrag (N-588); ``verluste_grund`` nennt, warum nicht.
    wandlungsverluste_kwh: Optional[float] = None
    verluste_grund: Optional[str] = None
    #: HA-Bauform E4b: Σ der Geräte-Werte (String-Zähler) desselben Kanal-Monats — der Bezug der Prozentangabe
    #: (``pv_verteilung.wandlungsverluste_prozent``); ``None``, wo ``wandlungsverluste_kwh`` ``None`` ist.
    wandlungsverluste_bezug_kwh: Optional[float] = None
    #: HA-Bauform E4c (nur Kanal-Monate): die Erzeugung je Sonstiges-Erzeuger hinter dem Zähler (``sonstige_<id>`` der
    #: Bilanz-Komposition, Entweder-oder W2-R4 schon angewandt) — ``{inv_id: kWh}``. Leer im Bestand: dort führen die
    #: Monats-Fakten den Erzeuger nur aus der Monatszeile (heutiger Leser, Lesart 1).
    sonstige_erzeuger_je_inv: dict[str, float] = field(default_factory=dict)

    @property
    def pv_kwh(self) -> float:
        """Module + Balkonkraftwerk — die PV-Achse der Monats-Fakten."""
        return self.pv_module_kwh + self.bkw_kwh

    @property
    def bkw_erfasst(self) -> bool:
        """Marke der eigenen BKW-Zeile (``bkw_gemessen_je_inv``): ein Balkonkraftwerk mit Zeile (Nr. 2 c)."""
        return bool(self.bkw_erfasst_ids)

    @property
    def pv_erzeugung_erfasst(self) -> bool:
        """Marke der PV-Achse (``pv_kwh``): Module oder Balkonkraftwerk mit Zeile (Nr. 2 c)."""
        return self.pv_erfasst or self.bkw_erfasst

    @property
    def abgeleiteter_pv_anteil(self) -> Optional[float]:
        """Anteil der Heimladung, der aus eigener Sonne kam — 0…1.

        **Ein Anteil, keine Kilowattstunde.** Wer die abgeleiteten kWh direkt
        in die Monatszeile schriebe, zerbräche die Trias
        ``ladung_kwh == ladung_pv_kwh + ladung_netz_kwh``: die Tagesebene und
        die Monatszeile müssen nicht dieselbe Ladungsmenge kennen (Tagesspur
        unvollständig, Monat aus einer anderen Quelle gepflegt). Mit dem Anteil
        auf die kanonische Monatsladung angewandt bleibt sie exakt geschlossen
        — genau der Fehler, der bei #262 einen PV-Anteil > 100 % erzeugt hat.

        ``None`` heißt „keine Aussage" (keine Ladung in der Tagesspur).
        """
        gesamt = self.emob_ladung_pv_abgeleitet_kwh + self.emob_ladung_netz_abgeleitet_kwh
        if gesamt <= 0:
            return None
        return self.emob_ladung_pv_abgeleitet_kwh / gesamt

    @property
    def abgeleiteter_speicher_anteil(self) -> Optional[float]:
        """Anteil der Heimladung, der aus dem Speicher kam — 0…1, **Teil** von
        ``abgeleiteter_pv_anteil`` (N-569-Ergänzung, Anhang E). ``None`` ohne Speicherwert
        oder ohne Ladung. Nur Ausweis — keine Kosten- oder Ersparnisrechnung liest ihn."""
        gesamt = self.emob_ladung_pv_abgeleitet_kwh + self.emob_ladung_netz_abgeleitet_kwh
        if gesamt <= 0 or self.emob_ladung_speicher_abgeleitet_kwh is None:
            return None
        return min(self.emob_ladung_speicher_abgeleitet_kwh, self.emob_ladung_pv_abgeleitet_kwh) / gesamt


def _monatsgrenzen(
    von: Optional[MonatsSchluessel], bis: Optional[MonatsSchluessel]
) -> tuple[Optional[date], Optional[date]]:
    """``(jahr, monat)``-Fenster → Datumsgrenzen, beide inklusive."""
    erster = date(von[0], von[1], 1) if von else None
    if bis is None:
        return erster, None
    jahr, monat = (bis[0] + 1, 1) if bis[1] == 12 else (bis[0], bis[1] + 1)
    # Letzter Tag des `bis`-Monats = Tag vor dem Ersten des Folgemonats.
    letzter = date(jahr, monat, 1)
    return erster, letzter


async def lade_monats_summen_aus_tagen(
    db: AsyncSession,
    anlage_id: int,
    *,
    von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None,
    stunden_nur_fuer: Optional[set[MonatsSchluessel]] = None,
) -> dict[MonatsSchluessel, TagesMonatsSumme]:
    """Faltet die lokale Tagesebene je Monat — zwei Queries, danach reine Summe.

    ⚠ **Die Stundenzeilen kommen als Spalten-Tupel, nicht als ORM-Objekte.**
    Die Faltung (``bilanz_aus_stundenrows``) liest genau sechs Felder; ein
    Entity-Load baut daneben je Zeile ein ``TagesEnergieProfil``-Objekt **und
    deserialisiert dessen JSON-Spalten** (``komponenten``,
    ``source_provenance``, ``soc_je_speicher``, ``betriebsmodus_je_wp``).
    An der produktiven Anlage waren das 17.366 Objekte und 35.861
    ``json.loads`` je Anfrage — der Posten, der den Event-Loop für rund 0,7 s
    blockierte und parallele Seitenabrufe gegenseitig ausbremste (gemessen
    15.09.2026). Ein Spalten-Tupel trägt dieselben Attributnamen; die Faltung
    merkt den Unterschied nicht.

    Args:
        db: Session.
        anlage_id: Anlage.
        von: frühester Monat ``(jahr, monat)``, **inklusive**. ``None`` = offen.
        bis: spätester Monat ``(jahr, monat)``, **inklusive**. ``None`` = offen.
        stunden_nur_fuer: Monate, für die die **Stundenebene** überhaupt
            gebraucht wird. ``None`` (Default) = alle im Fenster, wie bisher.
            Eine **leere** Menge heißt: keine — dann entfällt die Stunden-Query
            ganz. Die Tageszusammenfassungen werden **immer** vollständig
            geladen; aus ihnen kommen PV, BKW und die Ladeanteils-Quote.

            ⛔ Wer die Menge setzt, muss wissen, was er aufgibt: ``stunden``,
            ``tage``, ``erster_tag`` und ``letzter_tag`` beschreiben dann nur
            noch die geladene Teilmenge. Im Fakten-Pfad liest sie heute
            niemand (baumweit geprüft); wer sie braucht, ruft ohne die Menge.

    Returns:
        Je Monat mit mindestens einer Tages-Spur eine ``TagesMonatsSumme``.
        Monate ohne jede Tageszeile fehlen — wie in der Monats-Fakten-Schicht
        ist Abwesenheit hier „keine Aussage", nicht „null".
    """
    ab, vor = _monatsgrenzen(von, bis)

    # Nur die Felder, die `bilanz_aus_stundenrows` liest — plus `datum` für die
    # Zuordnung zum Monat. Die Row-Objekte tragen dieselben Attributnamen.
    tep_query = select(
        TagesEnergieProfil.datum,
        TagesEnergieProfil.stunde,   # 2t-N: Slot 0 eines Bestandstags nach einem Kanal-Tag (`kanal/tagesnaht.py`)
        TagesEnergieProfil.pv_kw,
        TagesEnergieProfil.verbrauch_kw,
        TagesEnergieProfil.einspeisung_kw,
        TagesEnergieProfil.netzbezug_kw,
        TagesEnergieProfil.batterie_kw,
        TagesEnergieProfil.waermepumpe_kw,
    ).where(
        TagesEnergieProfil.anlage_id == anlage_id
    )
    tz_query = select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == anlage_id
    )
    if ab is not None:
        tep_query = tep_query.where(TagesEnergieProfil.datum >= ab)
        tz_query = tz_query.where(TagesZusammenfassung.datum >= ab)
    if vor is not None:
        tep_query = tep_query.where(TagesEnergieProfil.datum < vor)
        tz_query = tz_query.where(TagesZusammenfassung.datum < vor)

    if stunden_nur_fuer is not None:
        # Je gewünschtem Monat ein Datumsfenster — dieselbe Bauform wie oben,
        # damit der Index `ix_tep_anlage_datum` greift (kein `extract`).
        fenster = [
            and_(
                TagesEnergieProfil.datum >= date(jahr, monat, 1),
                TagesEnergieProfil.datum < date(
                    jahr + (monat == 12), (monat % 12) + 1, 1
                ),
            )
            for jahr, monat in sorted(stunden_nur_fuer)
        ]
        tep_query = tep_query.where(or_(*fenster)) if fenster else None

    # Stundenzeilen je Monat sammeln — die Faltung macht danach der Layer-Helfer
    # über den ganzen Monatsblock (Σ über Stunden ist assoziativ, s. Modul-Kopf).
    stunden_je_monat: dict[MonatsSchluessel, list] = defaultdict(list)
    if tep_query is not None:
        tep_result = await db.execute(tep_query)
        for row in tep_result.all():
            stunden_je_monat[(row.datum.year, row.datum.month)].append(row)

    tz_result = await db.execute(tz_query)
    tz_je_monat: dict[MonatsSchluessel, list] = defaultdict(list)
    for tz in tz_result.scalars().all():
        tz_je_monat[(tz.datum.year, tz.datum.month)].append(tz)

    kanal = await _kanal_tage_der_monate(db, anlage_id, stunden_je_monat, ab, vor, stunden_nur_fuer)
    # Ein Sensor je Feld 2t-N (H62 = A): die Bestandstage an einer Naht zum Kanal-Tag mit ihrer Randstunde.
    from backend.services.kanal import tagesnaht

    naht = await tagesnaht.naehte(db, anlage_id, {tz.datum for z in tz_je_monat.values() for tz in z}
                                  | {r.datum for z in stunden_je_monat.values() for r in z})
    summen: dict[MonatsSchluessel, TagesMonatsSumme] = {}
    for schluessel in sorted(set(stunden_je_monat) | set(tz_je_monat) | {(d.year, d.month) for d in kanal}):
        summen[schluessel] = _falte_lesart1(stunden_je_monat.get(schluessel, []), tz_je_monat.get(schluessel, []),
                                            {d: k for d, k in kanal.items() if (d.year, d.month) == schluessel}, naht)
    return summen


async def _kanal_tage_der_monate(db, anlage_id, stunden_je_monat, ab, vor, stunden_nur_fuer) -> dict:
    """Die Kanal-Tage (``bilanz_leser.kanal_tage``, ``KanalTag``) der Monate, deren Stunden die Faltung liest — HA-Bauform S5b
    (E-S5-3, Entscheid Master H-1 → B): seit S5b trägt die Stundenzeile eines Kanal-Tags keine Mengen; ein Monat mit Wahl
    ``bestand`` (Lesart 1, Rand der Kanal-Deckung oder laufender Monat) liest seine Kanal-Tage deshalb aus der Lesestelle,
    seine Bestandstage aus den Zeilen. ``stunden_nur_fuer`` leer ⇒ keine Stunden, keine Kanal-Tage."""
    if stunden_nur_fuer is not None and not stunden_nur_fuer:
        return {}
    monate = sorted(stunden_je_monat) if stunden_nur_fuer is None else sorted(stunden_nur_fuer)
    if not monate:
        return {}
    von = max(date(*monate[0], 1), ab) if ab is not None else date(*monate[0], 1)
    j, m = monate[-1]
    bis = date(j + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    if vor is not None:
        bis = min(bis, vor - timedelta(days=1))
    if von > bis:
        return {}
    from backend.services.energie_profil.kanal_stunden import _kanal_tage_ab_erstem_stand

    gefragt = set(monate)
    return {d: k for d, k in (await _kanal_tage_ab_erstem_stand(db, anlage_id, von, bis)).items()
            if (d.year, d.month) in gefragt}


def _falte_lesart1(stunden: list, tageszeilen: list, kanal: dict, naht: Optional[dict] = None) -> TagesMonatsSumme:
    """Ein Monat aus seinen Tagen: Bestandstage aus Stunden- und Tageszeilen (nach ihrer Regelmarke), Kanal-Tage aus der
    Lesestelle (``KanalTag``: Bilanz, PV/BKW-Schlüssel und Marken wie ``tage-werte``; die Heimladungs-Anteile bleiben die der
    Tageszeile — sie sind dort an einem Kanal-Tag aus den Kanal-Stunden gerechnet). Dieselbe Faltung ``falte_monat``.
    ``naht``: je Bestandstag an einer Naht zum Kanal-Tag seine Randstunde (``kanal/tagesnaht.py``, 2t-N)."""
    from backend.services.kanal.tagesnaht import mische_komponenten, zeilen_des_tages

    naht = naht or {}
    stunden_je_tag: dict[date, list] = defaultdict(list)
    for row in stunden:
        if row.datum not in kanal:
            stunden_je_tag[row.datum].append(row)
    tz_je_tag = {tz.datum: tz for tz in tageszeilen}
    stunden_tage = [(tag, bilanz_aus_stundenrows(zeilen_des_tages(tag, rows, naht.get(tag)),
                                                 verworfen=getattr(tz_je_tag.get(tag), "verworfen", None)), len(rows))
                    for tag, rows in stunden_je_tag.items()]
    stunden_tage += [(d, k.bilanz, k.stunden) for d, k in kanal.items()]
    zeilen = [_tageszeile(tz.datum, mische_komponenten(tz.komponenten_kwh, naht.get(tz.datum)), tz.source_provenance, tz)
              for tz in tageszeilen if tz.datum not in kanal]
    zeilen += [_tageszeile(d, k.komponenten_kwh, k.source_provenance, tz_je_tag.get(d)) for d, k in kanal.items()]
    return falte_monat(stunden_tage=sorted(stunden_tage, key=lambda x: x[0]), tageszeilen=zeilen)


def _tageszeile(datum: date, komponenten_kwh, source_provenance, tz) -> "TagesZeile":
    """Eine ``TagesZeile`` der Faltung; die Heimladungs-Anteile aus der Tageszeile ``tz`` (``None`` ohne Zeile)."""
    return TagesZeile(
        datum=datum, komponenten_kwh=komponenten_kwh, source_provenance=source_provenance,
        emob_ladung_pv_abgeleitet_kwh=getattr(tz, "emob_ladung_pv_abgeleitet_kwh", None),
        emob_ladung_netz_abgeleitet_kwh=getattr(tz, "emob_ladung_netz_abgeleitet_kwh", None),
        emob_ladung_speicher_abgeleitet_kwh=getattr(tz, "emob_ladung_speicher_abgeleitet_kwh", None),
    )


@dataclass(frozen=True)
class TagesZeile:
    """Was die Monatsfaltung aus EINER Tageszeile liest — die Felder von ``TagesZusammenfassung``, die
    ``falte_monat`` braucht. Eigene Form, damit dieselbe Faltung Tageszeilen aus einer anderen Quelle nimmt
    (HA-Bauform E4a: die Tageswerte aus den Kanälen, ``services/kanal/bilanz_adapter.py``)."""

    datum: date
    komponenten_kwh: Optional[dict] = None
    source_provenance: Optional[dict] = None
    emob_ladung_pv_abgeleitet_kwh: Optional[float] = None
    emob_ladung_netz_abgeleitet_kwh: Optional[float] = None
    emob_ladung_speicher_abgeleitet_kwh: Optional[float] = None


def falte_monat(
    *, stunden_tage: list[tuple[date, TagesBilanz, int]], tageszeilen: list[TagesZeile],
) -> TagesMonatsSumme:
    """Die EINE Faltung eines Monats aus seinen Tagen (bis 06.10.2026 im Rumpf von
    ``lade_monats_summen_aus_tagen``; herausgelöst für den Kanal-Adapter der HA-Bauform E4a, damit es keine
    zweite Faltung gibt — [[feedback_aggregations_drift]]).

    Args:
        stunden_tage: je Tag MIT Stundenzeilen ``(datum, Tagesbilanz, Zahl der Stundenzeilen)``, aufsteigend;
            die Tagesbilanz nach der Regelmarke ihrer Tageszeile (``bilanz_aus_stundenrows(…, verworfen=…)``).
        tageszeilen: die Tageszeilen des Monats.
    """
    # ⭐ Zählerlücken wie HA (R8): der Monat faltet TAGESbilanzen — jeder
    # Tag nach seiner Regelmarke. Für die Mengen dieser Summe ist das
    # bitgleich zur Σ über die Stunden (Σ ist assoziativ); es ist dieselbe
    # Faltung wie im Monats-Endpunkt, damit keine zweite entsteht.
    bilanz = monatsbilanz_aus_tagen(b for _tag, b, _n in stunden_tage)
    pv = bkw = lade_pv = lade_netz = 0.0
    lade_speicher: Optional[float] = None
    bkw_gemessen: dict[str, float] = {}
    bkw_alle: dict[str, float] = {}
    pv_erfasst = False
    bkw_erfasst: set[str] = set()
    for tz in tageszeilen:
        pv += summe_pv_anlage_kwh(tz.komponenten_kwh)
        bkw += summe_bkw_kwh(tz.komponenten_kwh)
        # Harte Regel Nr. 2 c: ein Schlüssel mit 0 ist eine Zeile — die Marke trennt ihn vom Tag ohne Schlüssel.
        pv_erfasst = pv_erfasst or pv_anlage_gemessen_kwh(tz.komponenten_kwh) is not None
        bkw_erfasst |= set(bkw_gemessen_kwh_je_investition(tz.komponenten_kwh, tz.source_provenance, mit_null=True))
        for inv_id, wert in bkw_gemessen_kwh_je_investition(
            tz.komponenten_kwh, tz.source_provenance,
        ).items():
            bkw_gemessen[inv_id] = bkw_gemessen.get(inv_id, 0.0) + wert
        # Ohne Provenienz kennt der Helfer keine Marke — er liefert dann JEDEN `bkw_`-Key je Gerät.
        for inv_id, wert in bkw_gemessen_kwh_je_investition(tz.komponenten_kwh, None).items():
            bkw_alle[inv_id] = bkw_alle.get(inv_id, 0.0) + wert
        # `or 0.0` ist hier korrekt und NICHT die `is not None`-Falle: eine
        # Tageszeile ohne Ableitung trägt None, und None trägt zur Summe
        # nichts bei. Ob der Monat überhaupt eine Aussage hat, entscheidet
        # danach `abgeleiteter_pv_anteil` an der Gesamtsumme — nicht dieses
        # Feld je Tag.
        lade_pv += tz.emob_ladung_pv_abgeleitet_kwh or 0.0
        lade_netz += tz.emob_ladung_netz_abgeleitet_kwh or 0.0
        if tz.emob_ladung_speicher_abgeleitet_kwh is not None:
            lade_speicher = (lade_speicher or 0.0) + tz.emob_ladung_speicher_abgeleitet_kwh
    tage = {tag for tag, _b, _n in stunden_tage} | {tz.datum for tz in tageszeilen}
    # N-726: die Abdeckung je Feld — nur Tage mit Stundenzeilen (``n > 0``).
    abdeckung: dict[str, tuple[date, date]] = {}
    for name, traegt in (
        ("stunden", lambda _b: True),
        ("einspeisung", lambda b: b.einspeisung_erfasst),
        ("netzbezug", lambda b: b.netzbezug_erfasst),
    ):
        mit = [tag for tag, b, n in stunden_tage if n > 0 and traegt(b)]
        if mit:
            abdeckung[name] = (min(mit), max(mit))
    return TagesMonatsSumme(
        einspeisung_kwh=bilanz.einspeisung_kwh,
        netzbezug_kwh=bilanz.netzbezug_kwh,
        pv_module_kwh=pv,
        bkw_kwh=bkw,
        bkw_gemessen_je_inv=bkw_gemessen,
        bkw_je_inv=bkw_alle,
        speicher_ladung_kwh=bilanz.speicher_ladung_kwh,
        speicher_entladung_kwh=bilanz.speicher_entladung_kwh,
        einspeisung_erfasst=bilanz.einspeisung_erfasst,
        netzbezug_erfasst=bilanz.netzbezug_erfasst,
        pv_erfasst=pv_erfasst,
        bkw_erfasst_ids=frozenset(bkw_erfasst),
        speicher_ladung_erfasst=bilanz.speicher_ladung_erfasst,
        speicher_entladung_erfasst=bilanz.speicher_entladung_erfasst,
        emob_ladung_pv_abgeleitet_kwh=lade_pv,
        emob_ladung_netz_abgeleitet_kwh=lade_netz,
        emob_ladung_speicher_abgeleitet_kwh=lade_speicher,
        tage=len(tage),
        stunden=sum(n for _tag, _b, n in stunden_tage),
        erster_tag=min(tage) if tage else None,
        letzter_tag=max(tage) if tage else None,
        abdeckung_je_feld=abdeckung,
    )


# ═════════════════════════════════════════════════════════════════════════════
# N-555 Stufe 3 — die Heimladung je Auto aus seinen Ladeblöcken (S3-4)
# ═════════════════════════════════════════════════════════════════════════════
#
# Konzept Heimladung/Fahrverbrauch 7.2, Regel 9 Punkt 3 und Anhang D (W-C). Die Monatsmenge
# eines Autos ist Σ seiner **monatsverteilten Sprünge** (G2), nicht der gespeicherte
# Monatswert von „Heim: gesamt"; die Blöcke liegen lokal (`emob_ladebloecke`, geschrieben vom
# Stufe-3-Hook in `aggregate_day`) — null zusätzliche HA-Abfragen, dieselbe Auflage wie oben.
#
# **W-C (Anhang D):** die Blöcke eines Autos gelten für einen Monat nur, wenn JEDER Tag des
# Monats (bis gestern), an dem das Auto in Betrieb war, eine Tageszeile **mit Regelmarke** trägt
# (`TagesZusammenfassung.verworfen IS NOT NULL`, R9 des Lückenhandlings). Blöcke entstehen nur
# an Tagen, die mit dem Stufe-3-Code aggregiert wurden; im Release-Monat hätte ein Auto sonst
# nur die Blöcke ab dem Update-Tag — zu kleine Monatsmenge, zu großer Rest. Ohne die Bedingung
# rechnet der Monat nach Stufe 2.


async def emob_je_auto_monate(
    db: AsyncSession,
    anlage_id: int,
    investitionen,
    monate,
    *,
    heute: Optional[date] = None,
) -> dict[MonatsSchluessel, dict]:
    """``{(jahr, monat): {inv_id: BlockMonat}}`` der Autos, deren Blöcke im Monat gelten (W-C).

    Args:
        investitionen: die Investitionen der Anlage (die E-Autos darunter entscheiden
            „in Betrieb" je Tag; ein Auto, das hier fehlt, bekommt keinen Monat).
        monate: die gefragten ``(jahr, monat)``.
        heute: der laufende Tag (Probe); ohne ihn die Uhr des Prozesses. Die Bedingung gilt bis
            gestern, die Blöcke von heute nur mit heutiger Tageszeile (NF-3).
    """
    from calendar import monthrange
    from datetime import datetime, timedelta

    from backend.models.emob_ladeblock import EmobLadeblock
    from backend.services.emob_ladebloecke import block_monate
    from backend.services.emob_ladebloecke_speicher import ladeblock_aus_zeile

    monate = sorted(set(monate or ()))
    autos = {i.id: i for i in (investitionen or ()) if getattr(i, "typ", None) == "e-auto"}
    if not monate or not autos:
        return {}
    heute = heute or date.today()
    erster = date(monate[0][0], monate[0][1], 1)
    j, m = monate[-1]
    letzter = date(j, m, monthrange(j, m)[1])
    # Ein Block trägt Stunden höchstens ab D−1: Sprünge bis zwei Tage nach Monatsende können
    # noch Stunden im Monat haben.
    zeilen = (await db.execute(
        select(EmobLadeblock).where(and_(
            EmobLadeblock.anlage_id == anlage_id,
            EmobLadeblock.ende > datetime(erster.year, erster.month, erster.day),
            EmobLadeblock.ende <= datetime(letzter.year, letzter.month, letzter.day) + timedelta(days=3),
        ))
    )).scalars().all()
    if not zeilen:
        return {}

    marken = {
        d for (d,) in (await db.execute(
            select(TagesZusammenfassung.datum).where(and_(
                TagesZusammenfassung.anlage_id == anlage_id,
                TagesZusammenfassung.datum >= erster,
                TagesZusammenfassung.datum <= min(letzter, heute),
                TagesZusammenfassung.verworfen.is_not(None),
            ))
        )).all()
    }

    # W-C „bis gestern" (Master 27.09., NF-3): der heutige Tag hat vor dem ersten
    # Scheduler-Lauf (00:15) noch keine Tageszeile — er zählt deshalb nicht zur Bedingung.
    # Seine Blöcke zählen nur, wenn die heutige Tageszeile mit Marke schon existiert;
    # sonst bleibt der Monat bei den Blöcken bis gestern, statt nach Stufe 2 zu fallen.
    if heute not in marken:
        h0 = datetime(heute.year, heute.month, heute.day)
        zeilen = [z for z in zeilen if not (h0 <= z.ende <= h0 + timedelta(hours=23))]
    je_monat = block_monate(ladeblock_aus_zeile(z) for z in zeilen)
    beginn = await _messung_beginnt(db, anlage_id, autos)

    def _monat_vollstaendig(inv, jahr: int, monat: int) -> bool:
        tag = date(jahr, monat, 1)
        ende = min(date(jahr, monat, monthrange(jahr, monat)[1]), heute - timedelta(days=1))
        erster_aktiver = None
        while tag <= ende:
            if inv.ist_aktiv_an(tag) and tag not in marken:
                return False
            if erster_aktiver is None and inv.ist_aktiv_an(tag):
                erster_aktiver = tag
            tag += timedelta(days=1)
        return _deckt_ab(beginn.get(inv.id), erster_aktiver)

    out: dict[MonatsSchluessel, dict] = {}
    for schluessel in monate:
        wechsel = await _monat_eines_wechsels(db, anlage_id, schluessel)
        for inv_id, bm in (je_monat.get(schluessel) or {}).items():
            inv = autos.get(inv_id)
            if inv is None or not _monat_vollstaendig(inv, *schluessel):
                continue
            out.setdefault(schluessel, {})[inv_id] = replace(bm, nur_vorgaenge=True) if wechsel else bm
    return out


def _deckt_ab(beginn, erster_aktiver: Optional[date]) -> bool:
    """Nachtrag N9 (P2): die Zahl je Auto gilt im Monat nur, wenn die Quelle von «Heim: gesamt» ab dem ersten Tag Werte
    führt, an dem das Auto im Monat in Betrieb ist (bis gestern) — sonst trügen die Blöcke ab Monatsmitte den ganzen Monat
    (Produktiv-Kopie 03/2026: Quelle ab 27.03., Blöcke 41,35 kWh gegen die Wallbox-Zeile 239,8)."""
    from datetime import datetime

    if erster_aktiver is None or beginn is None:
        # Nachtrag N10 (Entscheid Master H-N10-5): ohne Kanal-Zeile und ohne Zählerstand ist der Beginn der Quelle unbekannt —
        # im Zweifel gilt die Regel nicht (ein Ladeblock markiert eine Ladung, nicht den ersten Wert des Zählers).
        return True
    return beginn <= datetime(erster_aktiver.year, erster_aktiver.month, erster_aktiver.day)


async def _messung_beginnt(db: AsyncSession, anlage_id: int, autos: dict) -> dict:
    """Nachtrag N9 (P2): ``{inv_id: Zeitpunkt}`` des ersten Werts der Quelle von «Heim: gesamt» je Auto — der früheste
    Kanal-Stand des Felds oder sein frühester Zählerstand (N10, H-N10-5: nicht der Sprung des frühesten Ladeblocks — vor der
    ersten Ladung führt der Zähler schon Werte). Ohne beides fehlt das Auto (Beginn unbekannt)."""
    from datetime import datetime

    from sqlalchemy import func

    from backend.models.kanal import Kanal, KanalStatistik
    from backend.models.sensor_snapshot import SensorSnapshot
    from backend.services.emob_ladebloecke_speicher import HEIM_GESAMT_FELD

    inv_je_key = {f"inv:{i}:{HEIM_GESAMT_FELD}": i for i in autos}
    out: dict = {}

    def _frueher(inv_id: int, t) -> None:
        if t is not None and (out.get(inv_id) is None or t < out[inv_id]):
            out[inv_id] = t
    for key, ts in (await db.execute(select(Kanal.key, func.min(KanalStatistik.start_ts)).join(
            KanalStatistik, KanalStatistik.kanal_id == Kanal.id).where(and_(
            Kanal.anlage_id == anlage_id, Kanal.key.in_(list(inv_je_key)))).group_by(Kanal.key))).all():
        _frueher(inv_je_key[key], None if ts is None else datetime.fromtimestamp(int(ts)))
    for key, t in (await db.execute(select(SensorSnapshot.sensor_key, func.min(SensorSnapshot.zeitpunkt)).where(and_(
            SensorSnapshot.anlage_id == anlage_id, SensorSnapshot.sensor_key.in_(list(inv_je_key)))).group_by(
            SensorSnapshot.sensor_key))).all():
        _frueher(inv_je_key[key], t)
    return out


async def _monat_eines_wechsels(db: AsyncSession, anlage_id: int, schluessel: MonatsSchluessel) -> bool:
    """Teil 2s (Q1): im Monat, in dem ein Feld eines E-Mob-Geräts auf «Keine» geht, nimmt der Monat die Tage
    (``kanal/geraete_leser.monat_eines_wechsels``, ``_monat_aus_tagen``) — die Ladeblöcke sind dort nicht die Messung (Stufe 2):
    sonst trüge ein Auto, das im Monat als «ohne Sensor» gilt, seine Blöcke bis zum Wechsel als Zahl je Auto. **Teil 2t
    (Punkt 4):** sie tragen dort nur ihre Ladevorgänge (``BlockMonat.nur_vorgaenge``) — keine Zahl, die vorher da war,
    verschwindet. (Die 719 statt 720 Stunden aus 2s: der Block der Stunde 30.11. 23–24 entsteht mit dem Tag 01.12., Fenster
    ``[Vortag 23:00, 23:00)``; gemessen in Teil 2t, kein Fehler des Monats.)"""
    from backend.services.kanal.geraete_leser import monat_eines_wechsels

    return await monat_eines_wechsels(db, anlage_id, *schluessel)


async def emob_je_auto(
    db: AsyncSession,
    anlage_id: int,
    investitionen,
    jahr: int,
    monat: int,
    *,
    heute: Optional[date] = None,
) -> dict:
    """``{inv_id: BlockMonat}`` EINES Monats — Kurzform von ``emob_je_auto_monate``."""
    return (await emob_je_auto_monate(
        db, anlage_id, investitionen, [(jahr, monat)], heute=heute,
    )).get((jahr, monat), {})


async def lade_speicher_anteile(
    db: AsyncSession,
    anlage_id: int,
    monate,
) -> dict[MonatsSchluessel, float]:
    """N-569-Ergänzung: ``{(jahr, monat): Speicheranteil der Heimladung}`` aus den Tageszeilen.

    Eine Abfrage auf ``tages_zusammenfassung`` (keine Stundenzeilen — der Abfrage-Wächter der
    Stundentabelle bleibt unberührt). Dieselbe Faltung wie
    ``TagesMonatsSumme.abgeleiteter_speicher_anteil``; Monate ohne Speicherwert fehlen
    (keine Aussage). Für die Sichten, die ``InvestitionMonatsdaten`` selbst laden
    (``emob_kontext``) — nur Ausweis, keine Rechnung liest die Zahl.
    """
    monate = sorted(set(monate or ()))
    if not monate:
        return {}
    ab, vor = _monatsgrenzen(monate[0], monate[-1])
    q = select(
        TagesZusammenfassung.datum,
        TagesZusammenfassung.emob_ladung_pv_abgeleitet_kwh,
        TagesZusammenfassung.emob_ladung_netz_abgeleitet_kwh,
        TagesZusammenfassung.emob_ladung_speicher_abgeleitet_kwh,
    ).where(TagesZusammenfassung.anlage_id == anlage_id)
    if ab is not None:
        q = q.where(TagesZusammenfassung.datum >= ab)
    if vor is not None:
        q = q.where(TagesZusammenfassung.datum < vor)
    pv: dict = defaultdict(float)
    netz: dict = defaultdict(float)
    speicher: dict = {}
    for datum, p_, n_, s_ in (await db.execute(q)).all():
        k = (datum.year, datum.month)
        pv[k] += p_ or 0.0
        netz[k] += n_ or 0.0
        if s_ is not None:
            speicher[k] = speicher.get(k, 0.0) + s_
    out: dict[MonatsSchluessel, float] = {}
    for k, sp in speicher.items():
        summe = TagesMonatsSumme(
            emob_ladung_pv_abgeleitet_kwh=pv[k], emob_ladung_netz_abgeleitet_kwh=netz[k],
            emob_ladung_speicher_abgeleitet_kwh=sp,
        )
        if (quote := summe.abgeleiteter_speicher_anteil) is not None and k in set(monate):
            out[k] = quote
    return out
