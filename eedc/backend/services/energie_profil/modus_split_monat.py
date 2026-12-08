"""Modus-Split je Monat und Gerät aus der lokalen Tagesebene (#263 K-2, S3).

**Ein Lader, zwei Aufrufer** — das ist der Zweck dieser Datei, nicht ihre
Nebenwirkung:

* **Schreiben:** ``monatsabschluss_aggregator`` persistiert die zwei Teilmengen
  und die Abdeckung beim Monatsabschluss (Entscheid E-A/E-I).
* **Lesen:** der **laufende** Monat hat nie einen Abschluss und damit nie eine
  gespeicherte Aufteilung. Einen automatischen Monatsabschluss gibt es in eedc
  nicht — ``monats_aus_tagen.py`` sagt das im eigenen Modul-Kopf.

Beides über **dieselbe** Faltung. Zwei Faltungen derselben Quelle sind die
Drift-Klasse, gegen die dieses Projekt seit zehn Vorfällen arbeitet
([[feedback_aggregations_drift]]); genau hier wäre sie fast entstanden, weil
der Schreibpfad für sich genommen vollständig ausgesehen hätte.

**Warum die Tagesebene die richtige Quelle ist** — dieselbe Begründung wie bei
``monats_aus_tagen.py``: sie liegt lokal, wird von den ohnehin laufenden Jobs
geschrieben und kostet **null** zusätzliche Home-Assistant-Abfragen.

**Grenze (Konzept §5.1):** Der Split entsteht nur, wo Tageszeilen entstehen —
also bei zugeordneten Datenquellen. Wer seine Klimaanlage über den
Monatsabschluss, den HA-Statistik-Import oder CSV pflegt, bekommt **nie** eine
Aufteilung. Das ist keine Lücke, die später zuwächst, sondern die Bauform.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen import (
    ModusSplit,
    ModusStunde,
    falte_modus_split_tag,
    leistung_traegt_stunde,
    summiere_modus_split,
    teilmengen_passen,
    waermepumpe_kwh_je_investition,
)
from backend.core.betriebsmodus import AUFGETEILTE_MODI, HEIZEN, KUEHLEN, WARMWASSER
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung

#: ``(jahr, monat)`` — dieselbe Achse wie die Monats-Fakten-Schicht.
MonatsSchluessel = tuple[int, int]

#: ``(jahr, monat)`` → ``{investition_id_als_string: ModusSplit}``.
SplitJeMonat = dict[MonatsSchluessel, dict[str, ModusSplit]]


@dataclass(frozen=True)
class _TagesEingang:
    """Die Stundenzeilen **eines** Tages, schon nach Gerät sortiert."""

    stunden_je_inv: dict[str, list[ModusStunde]]


def _monatsgrenzen(
    von: Optional[MonatsSchluessel], bis: Optional[MonatsSchluessel]
) -> tuple[Optional[date], Optional[date]]:
    """``(jahr, monat)``-Fenster → Datumsgrenzen (``ab`` inklusive, ``vor`` exklusiv)."""
    erster = date(von[0], von[1], 1) if von else None
    if bis is None:
        return erster, None
    jahr, monat = (bis[0] + 1, 1) if bis[1] == 12 else (bis[0], bis[1] + 1)
    return erster, date(jahr, monat, 1)


def _bereiche_ohne(
    ab: Optional[date], vor: Optional[date], ohne_monate: frozenset,
) -> list[tuple[Optional[date], Optional[date]]]:
    """``[ab, vor)`` ohne die Monate ``ohne_monate`` — als Liste disjunkter Datumsbereiche (``None`` = offen).

    HA-Bauform E4d: Monate, deren WP-Gruppe die Kanäle decken, liest der Kanal-Leser; der Bestand lädt sie nicht
    (Lesart 1, Bauplan §3b) — die Stundenzeilen eines gedeckten Monats zu laden kostete die Übersicht den großen Posten
    (Konzept §3: 1 235 ms für zwölf Jahre)."""
    bereiche: list[tuple[Optional[date], Optional[date]]] = [(ab, vor)]
    for jahr, monat in sorted(ohne_monate):
        m_ab, m_vor = _monatsgrenzen((jahr, monat), (jahr, monat))
        neu: list[tuple[Optional[date], Optional[date]]] = []
        for a, v in bereiche:
            if (v is not None and v <= m_ab) or (a is not None and a >= m_vor):
                neu.append((a, v))
                continue
            if a is None or a < m_ab:
                neu.append((a, m_ab))
            if v is None or v > m_vor:
                neu.append((m_vor, v))
        bereiche = neu
    return [(a, v) for a, v in bereiche if a is None or v is None or a < v]


async def _lade_tages_eingaenge(
    db: AsyncSession, anlage_id: int, ab, vor, *, ohne_monate: frozenset = frozenset(), mit_tagesmenge: bool = True,
) -> tuple[dict[date, "_TagesEingang"], dict[date, dict[str, float]]]:
    """Stundenzeilen + Tages-Zählersummen laden — der Teil, den Monat und Tag teilen.

    **Warum extrahiert** (#263/T2): Die Tagesansicht braucht dieselben Eingänge
    wie die Monatssicht, nur ohne die Zusammenfassung am Ende. Sie ein zweites
    Mal zu laden hieße, die Auswahlregeln („Tage über die Modus-Spur, Stunden
    vollständig") zweimal zu pflegen — und der Modul-Kopf sagt, warum das nicht
    geht: *eine Regel, die an zwei Stellen nachgebaut wird, driftet.*

    Returns:
        ``(je_tag, zaehler_je_tag)`` — leer, wenn die Anlage keine Modus-Spur hat. ``mit_tagesmenge=False``
        (Daten-Checker, N-846 E7): nur die Stunden, ohne die Tagesmengen (``zaehler_je_tag`` leer).
    """
    # ⚠ **Zwei Schritte, und der Grund dafür ist gemessen.** Der erste Entwurf
    # filterte direkt auf `betriebsmodus_je_wp IS NOT NULL` — das hält die
    # Menge klein, hat aber die Stunden **ohne** Modus-Spur auch aus dem
    # **Nenner der Normierung** entfernt. Folge an einer eigenen Instanz
    # gemessen (20 Tage, 2 Standby-Stunden je Tag ohne Signal): die erfassten
    # Stunden wurden auf die volle Tagesmenge hochgerechnet, `Σ Teilmengen`
    # traf exakt den Gesamtwert und „nicht aufgeteilt" wurde 0 — statt der
    # 4,3 kWh, die das Gerät ohne Beobachtung verbraucht hat. Genau die
    # Extrapolation, die Entscheid E-H ausschließt.
    #
    # Deshalb: **Tage** über die Modus-Spur auswählen, **Stunden** aber
    # vollständig laden. Eine Anlage ohne Modus-Sensor lädt weiterhin nichts.
    tage_query = select(TagesEnergieProfil.datum).where(
        TagesEnergieProfil.anlage_id == anlage_id,
        TagesEnergieProfil.betriebsmodus_je_wp.is_not(None),
    ).distinct()
    tep_query = select(TagesEnergieProfil).where(
        TagesEnergieProfil.anlage_id == anlage_id,
    )
    tz_query = select(
        TagesZusammenfassung.datum, TagesZusammenfassung.komponenten_kwh
    ).where(TagesZusammenfassung.anlage_id == anlage_id)
    if ohne_monate:
        from sqlalchemy import and_, or_, true

        bereiche = _bereiche_ohne(ab, vor, ohne_monate)
        if not bereiche:
            return {}, {}

        def _im(spalte):
            return or_(*[and_(spalte >= a if a is not None else true(), spalte < v if v is not None else true())
                         for a, v in bereiche])

        tage_query = tage_query.where(_im(TagesEnergieProfil.datum))
        tep_query = tep_query.where(_im(TagesEnergieProfil.datum))
        tz_query = tz_query.where(_im(TagesZusammenfassung.datum))
    else:
        if ab is not None:
            tage_query = tage_query.where(TagesEnergieProfil.datum >= ab)
            tep_query = tep_query.where(TagesEnergieProfil.datum >= ab)
            tz_query = tz_query.where(TagesZusammenfassung.datum >= ab)
        if vor is not None:
            tage_query = tage_query.where(TagesEnergieProfil.datum < vor)
            tep_query = tep_query.where(TagesEnergieProfil.datum < vor)
            tz_query = tz_query.where(TagesZusammenfassung.datum < vor)

    tage = {d for (d,) in (await db.execute(tage_query)).all()}
    if not tage:
        return {}, {}
    tep_query = tep_query.where(TagesEnergieProfil.datum.in_(tage))

    tep_result = await db.execute(tep_query)
    # Erst je Tag sammeln, welche Geräte überhaupt eine Modus-Spur haben —
    # nur für sie entstehen Stunden-Einträge (auch leere).
    zeilen_je_tag: dict[date, list] = defaultdict(list)
    geraete_je_tag: dict[date, set[str]] = defaultdict(set)
    for row in tep_result.scalars().all():
        zeilen_je_tag[row.datum].append(row)
        for inv_id in (row.betriebsmodus_je_wp or {}):
            geraete_je_tag[row.datum].add(str(inv_id))

    je_tag: dict[date, _TagesEingang] = {}
    for datum, zeilen in zeilen_je_tag.items():
        geraete = geraete_je_tag.get(datum)
        if not geraete:
            continue
        eingang = _TagesEingang(stunden_je_inv=defaultdict(list))
        for row in zeilen:
            modi = row.betriebsmodus_je_wp or {}
            # ⚠ Vorzeichen: `komponenten` führt die WP negativ (Leistungspfad).
            # Der Helfer liefert Beträge — das ist die eine Stelle, an der die
            # zwei Vorzeichen-Welten zusammenkommen.
            mengen = waermepumpe_kwh_je_investition(row.komponenten)
            for inv_id in geraete:
                # `modi.get(...)` ist hier bewusst None-tolerant: eine Stunde
                # ohne Eintrag ist „nicht hingesehen" und trägt zu keiner
                # Teilmenge bei — ihre **Menge** gehört aber in den Nenner der
                # Normierung, sonst entsteht die Hochrechnung von oben.
                # N-846 (E1): ob die gespeicherte Leistung die Stunde in IHRER Betriebsart trägt, sagt die Art des
                # Schlüssels — der Helfer oben verwirft den Suffix und kann es nicht.
                modus = modi.get(inv_id)
                eingang.stunden_je_inv[inv_id].append(
                    ModusStunde(
                        kwh=mengen.get(inv_id), modus=modus, stunde=row.stunde,
                        getragen=leistung_traegt_stunde(row.komponenten, inv_id, modus),
                    )
                )
        je_tag[datum] = eingang

    if not je_tag or not mit_tagesmenge:
        return je_tag, {}

    tz_result = await db.execute(tz_query)
    komp_je_tag = {datum: k for datum, k in tz_result.all() if datum in je_tag}
    # HA-Bauform S5 (E-S5-3, §10h 6): an einem Kanal-Tag mit WP-Wahl `kanal` steht der WP-Tagesstrom (der Bezug der
    # Normierung) seit S5b nicht mehr in der Tageszeile — er kommt dort aus den Kanälen, über die eine Mischung
    # `komponenten_der_tage` (Lade-Hinweis: nur die WP-Gruppe), wie in *Cockpit → Tag*.
    from backend.services.energie_profil.kanal_stunden import GRUPPE_WP, komponenten_der_tage

    komp_je_tag = await komponenten_der_tage(db, anlage_id, min(je_tag), max(je_tag), komp_je_tag, gruppen=(GRUPPE_WP,))
    zaehler_je_tag: dict[date, dict[str, float]] = {}
    for datum, komponenten_kwh in komp_je_tag.items():
        if datum in je_tag and komponenten_kwh:
            zaehler_je_tag[datum] = waermepumpe_kwh_je_investition(komponenten_kwh)

    return je_tag, zaehler_je_tag


async def lade_modus_split_je_monat(
    db: AsyncSession,
    anlage_id: int,
    *,
    von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None,
    ohne_monate: frozenset = frozenset(),
) -> SplitJeMonat:
    """Faltet die Stundenzeilen je Monat und Wärmepumpe.

    Args:
        db: Session.
        anlage_id: Anlage.
        von: frühester Monat ``(jahr, monat)``, **inklusive**. ``None`` = offen.
        bis: spätester Monat ``(jahr, monat)``, **inklusive**. ``None`` = offen.

    Returns:
        Je Monat und Gerät ein ``ModusSplit``. Geräte ohne **eine einzige**
        Stunde mit Modus-Signal erscheinen **nicht** — Abwesenheit heißt hier
        „keine Aussage", nicht „null" (ADR-002/P4).

    Zwei Queries, danach reine Rechnung. Die Tages-Normierung braucht die
    zweite (``TagesZusammenfassung.komponenten_kwh``); fehlt sie für einen Tag
    oder ein Gerät, gilt für diesen Tag die Summe der gezählten Stunden des
    Leistungspfads (``core/berechnungen/modus_split.py``, Modul-Kopf Punkt 4).
    N-846 (U5): ein Tag ohne getragene Stunde trägt nur seinen Bezug bei — er
    zählt zu „nicht aufgeteilt“, sobald das Gerät im Monat eine getragene Stunde hat.
    """
    ab, vor = _monatsgrenzen(von, bis)
    je_tag, zaehler_je_tag = await _lade_tages_eingaenge(db, anlage_id, ab, vor, ohne_monate=ohne_monate)
    if not je_tag:
        return {}

    # Tagesweise falten (die Normierung ist tagesweise — s. `summiere_modus_split`),
    # danach je Monat aufsummieren.
    splits_je_monat: dict[MonatsSchluessel, dict[str, list[ModusSplit]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for datum, eingang in je_tag.items():
        zaehler = zaehler_je_tag.get(datum, {})
        schluessel = (datum.year, datum.month)
        for inv_id, stunden in eingang.stunden_je_inv.items():
            splits_je_monat[schluessel][inv_id].append(
                falte_modus_split_tag(stunden, tages_kwh=zaehler.get(inv_id))
            )

    ergebnis: SplitJeMonat = {}
    for schluessel, je_inv in splits_je_monat.items():
        zusammengefasst = {
            inv_id: summiere_modus_split(tage) for inv_id, tage in je_inv.items()
        }
        # Geräte ohne jede erfasste Stunde fallen heraus (P4: keine Aussage
        # statt einer 0, die wie eine Messung aussieht).
        gefiltert = {i: s for i, s in zusammengefasst.items() if not s.ist_leer}
        if gefiltert:
            ergebnis[schluessel] = gefiltert
    return ergebnis


async def lade_modus_split_tag(
    db: AsyncSession, anlage_id: int, datum: date,
) -> dict[str, ModusSplit]:
    """Der Modus-Split **eines Tages**, je Wärmepumpe (#263/T2).

    **Warum es das gibt** (gemeldet von OB73-gif, 2026-08-20): Die Aufteilung
    Heizen/Kühlen gab es nur je Monat — *„Die Übersicht am Ende (wie beim
    Monat) … fehlt hier auch."* Die Rechnung selbst ist ohnehin **tagesweise**
    (`falte_modus_split_tag`, die Normierung braucht die Tages-Zählersumme);
    die Monatssicht summiert sie nur hinterher auf. Diese Funktion bleibt eine
    Ebene früher stehen — **derselbe Ladepfad, dieselbe Faltung, kein zweiter
    Rechenweg.**

    ⚠ **Kein Vorrang gegenüber einem Abschluss.** Der Monatsabschluss
    persistiert seine Teilmengen (`auto:monatsabschluss`) — auf Tagesebene gibt
    es dazu kein Gegenstück, weil es keine Tages-Zeile gibt, die etwas anderes
    behaupten könnte. Was hier steht, ist immer die frisch gefaltete Stunde.

    Returns:
        ``{investitions_id_str: ModusSplit}`` — Geräte ohne **eine einzige**
        erfasste Stunde erscheinen **nicht** (P4: keine Aussage statt einer 0).
    """
    je_tag, zaehler_je_tag = await _lade_tages_eingaenge(
        db, anlage_id, datum, datum + timedelta(days=1),
    )
    eingang = je_tag.get(datum)
    if eingang is None:
        return {}
    zaehler = zaehler_je_tag.get(datum, {})
    splits = {
        inv_id: falte_modus_split_tag(stunden, tages_kwh=zaehler.get(inv_id))
        for inv_id, stunden in eingang.stunden_je_inv.items()
    }
    return {i: s for i, s in splits.items() if not s.ist_leer}


async def lade_modus_stunden_tag(
    db: AsyncSession, anlage_id: int, datum: date,
) -> tuple[dict[str, list[ModusStunde]], dict[str, float]]:
    """Die **Stundenzeilen** eines Tages je Wärmepumpe — und die Tages-Zählermenge.

    Der Eingang, aus dem {@link lade_modus_split_tag} faltet, eine Ebene früher:
    Der Tag-Verlauf (Konzept Wärme/Klima §8, Bauschnitt 5) braucht die Stunden
    selbst, nicht nur ihre Summe. **Derselbe Ladepfad** — keine zweite
    Auswahlregel (Tage über die Modus-Spur, Stunden vollständig).

    Returns:
        ``({inv_id_str: [ModusStunde mit stunde]}, {inv_id_str: tages_kwh})``;
        beide leer, wenn der Tag keine Modus-Spur trägt.
    """
    je_tag, zaehler_je_tag = await _lade_tages_eingaenge(
        db, anlage_id, datum, datum + timedelta(days=1),
    )
    eingang = je_tag.get(datum)
    if eingang is None:
        return {}, {}
    return dict(eingang.stunden_je_inv), zaehler_je_tag.get(datum, {})


async def lade_modus_split_je_tag(
    db: AsyncSession,
    anlage_id: int,
    *,
    von: date,
    bis: date,
) -> dict[date, dict[str, ModusSplit]]:
    """Die Tages-Splits eines **Bereichs**, je Tag und Wärmepumpe.

    **Die Ebene zwischen den beiden bestehenden Ladern** und der Grund, warum
    der Monats-Verlauf (Konzept Wärme/Klima §8, Bauschnitt 4) keine 28–31
    Einzelaufrufe braucht:

    * {@link lade_modus_split_tag} liefert **einen** Tag,
    * {@link lade_modus_split_je_monat} faltet dieselben Tage und **summiert**
      sie je Monat weg,
    * diese Funktion bleibt bei den Tagen stehen.

    ⭐ **Derselbe Ladepfad, dieselbe Faltung, kein zweiter Rechenweg** —
    ``_lade_tages_eingaenge`` ist bereits ein Bereichs-Leser (zwei Queries für
    den ganzen Zeitraum), und die Normierung auf die Tages-Zählersumme
    (``falte_modus_split_tag``, W-17b) passiert ohnehin tagesweise. Es fehlte
    allein ein Einstieg auf dieser Ebene.

    Args:
        von: erster Tag, **einschließlich**.
        bis: letzter Tag, **einschließlich**.

    Returns:
        ``{datum: {investitions_id_str: ModusSplit}}``. Geräte ohne **eine
        einzige** erfasste Stunde erscheinen nicht (ADR-002/P4: keine Aussage
        statt einer 0), Tage ohne jeden Beitrag ebenfalls nicht.
    """
    je_tag, zaehler_je_tag = await _lade_tages_eingaenge(
        db, anlage_id, von, bis + timedelta(days=1),
    )
    ergebnis: dict[date, dict[str, ModusSplit]] = {}
    for datum, eingang in je_tag.items():
        zaehler = zaehler_je_tag.get(datum, {})
        splits = {
            inv_id: falte_modus_split_tag(stunden, tages_kwh=zaehler.get(inv_id))
            for inv_id, stunden in eingang.stunden_je_inv.items()
        }
        gefiltert = {i: s for i, s in splits.items() if not s.ist_leer}
        if gefiltert:
            ergebnis[datum] = gefiltert
    return ergebnis


async def lade_tage_ohne_leistung(
    db: AsyncSession, anlage_id: int, ab: Optional[date] = None, vor: Optional[date] = None,
) -> dict[str, dict[str, set[date]]]:
    """N-846 (E7, Daten-Checker): je Gerät und Betriebsart mit Teilmenge (Heizen, Warmwasser, Kühlen) die Tage, an denen
    Stunden dieser Betriebsart die gespeicherte Leistung nicht tragen (``ModusStunde.ist_getragen``) — deren Strom steht
    unter „nicht aufgeteilt“. Derselbe Ladepfad wie die Faltung (Tage über die Modus-Spur, Stunden vollständig), ohne
    die Tagesmengen; ``ab`` (inklusive) / ``vor`` (exklusiv) begrenzen die Tage (Korrektur-Runde 5: der Befund prüft die
    letzten 30 Tage).

    Returns:
        ``{inv_id_str: {betriebsart: {datum, …}}}`` — leer, wenn jede Betriebsart-Stunde getragen ist.
    """
    je_tag, _ = await _lade_tages_eingaenge(db, anlage_id, ab, vor, mit_tagesmenge=False)
    out: dict[str, dict[str, set[date]]] = {}
    for datum, eingang in je_tag.items():
        for inv_id, stunden in eingang.stunden_je_inv.items():
            for s in stunden:
                if s.modus in AUFGETEILTE_MODI and not s.ist_getragen:
                    out.setdefault(inv_id, {}).setdefault(s.modus, set()).add(datum)
    return out


async def lade_modus_split_monat(
    db: AsyncSession, anlage_id: int, jahr: int, monat: int
) -> dict[str, ModusSplit]:
    """Bequemer Einzelmonat — sonst identisch zu {@link lade_modus_split_je_monat}."""
    alle = await lade_modus_split_je_monat(
        db, anlage_id, von=(jahr, monat), bis=(jahr, monat)
    )
    return alle.get((jahr, monat), {})


@dataclass(frozen=True)
class AngewandterSplit:
    """Ein Modus-Split, der die Vorrang- und Invariantenprüfung bestanden hat.

    ``bezug_kwh`` ist der Gesamtwert, gegen den geprüft wurde — und aus dem die
    Zeile „nicht aufgeteilt" entsteht (``bezug − Σ Teilmengen``).

    ⚠ **Die Teilmengen sind ausgeschrieben, nicht generiert** — dieselbe
    Grep-Barkeits-Entscheidung wie beim Kanon selbst. Dass keine fehlt, hält
    ``test_263_k2_modus_split.py`` gegen ``AUFGETEILTE_MODI``.
    """

    heizen_kwh: float
    kuehlen_kwh: float
    #: N-336 (27.08.): der abgeleitete Split kann Warmwasser — deshalb steht es
    #: hier und **nicht** bei den gemessenen Betriebsart-Zählern.
    #: ⚠ **Ohne Default, wie seine Nachbarn.** Ein `= 0.0` hier hieße: eine
    #: Konstruktionsstelle darf die Menge vergessen, und niemand merkt es —
    #: genau die Bauform, die eine fehlende Größe still zu 0 macht (P4).
    warmwasser_kwh: float
    abdeckung_h: float
    bezug_kwh: float


async def lade_modus_split_ohne_abschluss(
    db: AsyncSession,
    anlage_id: int,
    *,
    inv_by_id: dict,
    gespeichert: dict[MonatsSchluessel, dict[str, tuple[bool, float]]],
    von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None,
    ohne_monate: frozenset = frozenset(),
) -> dict[MonatsSchluessel, dict[str, AngewandterSplit]]:
    """Der **zweite Aufrufer** aus dem Modul-Kopf — für Monate ohne Abschluss (F-52).

    ``ohne_monate`` (HA-Bauform E4d): Monate, deren WP-Gruppe die Kanäle decken — sie werden nicht geladen; ihren
    Split trägt ``kanal_split_ohne_abschluss`` nach denselben zwei Regeln (Lesart 1, Bauplan §3b).

    **Warum das eine Funktion ist und keine zwei.** Sie hat selbst zwei
    Aufrufer: die Monats-Fakten-Schicht (Komponenten-Hub, Cockpit Monat/Jahr)
    und den HA-Export, der seine IMD-Zeilen **je Investition** faltet und
    deshalb nicht über die Monats-Fakten geht (bekannte P10-Restschuld). Beide
    brauchen dieselben zwei Regeln — und genau daran ist S3 gescheitert: eine
    Regel, die an zwei Stellen nachgebaut wird, driftet.

    Args:
        inv_by_id: die in Frage kommenden Investitionen, nach ID. Nur für sie
            wird etwas geliefert — der HA-Export übergibt genau eine.
        gespeichert: ``(jahr, monat) → {inv_id_str: (hat_gespeicherten_split,
            gepflegter_wp_strom_kwh)}``. Der Aufrufer baut sie beim Falten
            seiner IMD-Zeilen; diese Funktion liest **keine** Monatszeilen, um
            keine dritte Quelle für denselben Wert zu öffnen.

    Returns:
        Nur Monat/Gerät-Paare, für die tatsächlich etwas anzuwenden ist.

    Die zwei Regeln:

    * **Gespeichert schlägt gerechnet** (ADR-002/P8) — wo ein Abschluss lief,
      gilt sein Ergebnis; ein fertiger Monat wird nicht rückwirkend
      umgeschrieben.
    * **Die Teilmengen-Invariante gilt hier genauso.** Beim Abschluss
      *verworfene* Splits hinterlassen keine Spur (``_entferne_split``); ohne
      erneute Prüfung kämen sie über diesen Weg zurück.
    """
    splits = await lade_modus_split_je_monat(db, anlage_id, von=von, bis=bis, ohne_monate=ohne_monate)
    if not splits:
        return {}

    ergebnis: dict[MonatsSchluessel, dict[str, AngewandterSplit]] = {}
    for schluessel, je_inv in splits.items():
        for inv_id_str, split in je_inv.items():
            inv = inv_by_id.get(int(inv_id_str))
            # Dieselben drei Achsen wie im Schreibpfad (#153/#155/#236/#308).
            if inv is None or not inv.ist_aktiv_im_monat(*schluessel):
                continue
            hat_gespeicherten, gepflegter_strom = gespeichert.get(
                schluessel, {}
            ).get(inv_id_str, (False, 0.0))
            if hat_gespeicherten:
                continue
            bezug = gepflegter_strom if gepflegter_strom > 0 else split.bezug_kwh
            if not teilmengen_passen(split, bezug):
                continue
            ergebnis.setdefault(schluessel, {})[inv_id_str] = AngewandterSplit(
                heizen_kwh=split.teilmenge_kwh(HEIZEN),
                kuehlen_kwh=split.teilmenge_kwh(KUEHLEN),
                warmwasser_kwh=split.teilmenge_kwh(WARMWASSER),
                abdeckung_h=split.abdeckung_h,
                bezug_kwh=float(bezug or 0.0),
            )
    return ergebnis


def kanal_split_ohne_abschluss(
    wp_kanal: dict,
    *,
    inv_by_id: dict,
    gespeichert: dict[MonatsSchluessel, dict[str, tuple[bool, float]]],
) -> dict[MonatsSchluessel, dict[str, AngewandterSplit]]:
    """Der Split der Monate, deren WP-Gruppe die Kanäle decken (HA-Bauform E4d) — DIESELBEN zwei Regeln wie
    {@link lade_modus_split_ohne_abschluss}, nur aus dem abgeleiteten Kanal „Strom je Betriebsart"
    (``kanal/modus_strom.py``) statt aus den Stundenzeilen:

    * **gespeichert schlägt gerechnet** (P8) — ein Gerät mit gespeicherter Aufteilung bekommt keinen (eine Zeile nur mit
      Zählern hat keine gespeicherte, G1/N-845 — ihr Split geht über ``nachtrag_neben_zaehlern``);
    * **die Teilmengen-Invariante** — Bezug ist der gepflegte Strom der Zeile, sonst die K3-Menge der Kanal-Zeile.

    Ein Gerät ohne eine einzige Stunde mit Signal bekommt keinen Split (P4, wie ``ModusSplit.ist_leer``).

    Args:
        wp_kanal: ``kanal/wp_leser.wp_monate`` — je Monat ein ``WpZeitraum``; nur Monate mit Wahl ``kanal`` zählen.
    """
    from backend.core.field_definitions import get_wp_strom_kwh

    ergebnis: dict[MonatsSchluessel, dict[str, AngewandterSplit]] = {}
    for schluessel, z in sorted(wp_kanal.items()):
        if not z.kanal:
            continue
        for inv_id in sorted(z.abgeleitet):
            inv = inv_by_id.get(int(inv_id))
            zeile = z.zeilen.get(inv_id) or {}
            if inv is None or not inv.ist_aktiv_im_monat(*schluessel):
                continue
            hat_gespeicherten, gepflegter_strom = gespeichert.get(schluessel, {}).get(str(inv_id), (False, 0.0))
            if hat_gespeicherten:
                continue
            split = ModusSplit(
                kwh_je_modus={
                    HEIZEN: float(zeile.get("modus_strom_heizen_kwh") or 0.0),
                    KUEHLEN: float(zeile.get("modus_strom_kuehlen_kwh") or 0.0),
                    WARMWASSER: float(zeile.get("modus_strom_warmwasser_kwh") or 0.0),
                },
                abdeckung_h=float(zeile.get("modus_abdeckung_h") or 0.0),
            )
            if split.ist_leer:
                continue
            bezug = gepflegter_strom if gepflegter_strom > 0 else get_wp_strom_kwh(zeile, inv.parameter)
            if not teilmengen_passen(split, bezug):
                continue
            ergebnis.setdefault(schluessel, {})[str(inv_id)] = AngewandterSplit(
                heizen_kwh=split.teilmenge_kwh(HEIZEN),
                kuehlen_kwh=split.teilmenge_kwh(KUEHLEN),
                warmwasser_kwh=split.teilmenge_kwh(WARMWASSER),
                abdeckung_h=split.abdeckung_h,
                bezug_kwh=float(bezug or 0.0),
            )
    return ergebnis


def _monate(ab: MonatsSchluessel, bis: MonatsSchluessel) -> list[MonatsSchluessel]:
    """``ab`` … ``bis`` (beide inklusive). ⚠ Nicht ``kanal.fenster.monate``: dieses Modul gehört nicht zu den Lesern der
    Kanal-Schicht (``test_kanal_lesen_waechter``)."""
    (j, m), out = ab, []
    while (j, m) <= bis:
        out.append((j, m))
        j, m = (j + 1, 1) if m == 12 else (j, m + 1)
    return out


def _im_fenster(m: MonatsSchluessel, von: Optional[MonatsSchluessel], bis: Optional[MonatsSchluessel]) -> bool:
    return (von is None or m >= von) and (bis is None or m <= bis)


async def _tep_split_gedeckter_monate(
    db: AsyncSession,
    anlage_id: int,
    wp_kanal: dict,
    *,
    inv_by_id: dict,
    gespeichert: dict[MonatsSchluessel, dict[str, tuple[bool, float]]],
    von: Optional[MonatsSchluessel],
    bis: Optional[MonatsSchluessel],
) -> dict[MonatsSchluessel, dict[str, AngewandterSplit]]:
    """Der Split der Stundenzeilen für die Geräte eines gedeckten Monats **ohne** abgeleiteten Kanal (V-1).

    Geladen werden nur die gedeckten Monate, in denen eine aktive Wärmepumpe nicht in ``z.abgeleitet`` steht (sonst bleibt
    der große Posten der Übersicht aus, E4d, ``test_kanal_wp_gleichheit``); die Regeln
    (P8, Teilmengen-Invariante) sind die von {@link lade_modus_split_ohne_abschluss} — gerufen, nicht nachgebaut."""
    rueckfall = {
        m: frozenset(z.abgeleitet) for m, z in wp_kanal.items()
        if z.kanal and _im_fenster(m, von, bis)
        and any(i not in z.abgeleitet and getattr(inv, "typ", None) == "waermepumpe" and inv.ist_aktiv_im_monat(*m)
                for i, inv in inv_by_id.items())
    }
    if not rueckfall:
        return {}
    ab, vor = min(rueckfall), max(rueckfall)
    tep = await lade_modus_split_ohne_abschluss(
        db, anlage_id, inv_by_id=inv_by_id, gespeichert=gespeichert, von=ab, bis=vor,
        ohne_monate=frozenset(m for m in _monate(ab, vor) if m not in rueckfall),
    )
    return {m: je for m, je in ((m, {i: sp for i, sp in je.items() if int(i) not in rueckfall[m]})
                                for m, je in tep.items()) if je}


async def lade_modus_split_mit_kanaelen(
    db: AsyncSession,
    anlage_id: int,
    *,
    wp_kanal: Optional[dict],
    inv_by_id: dict,
    gespeichert: dict[MonatsSchluessel, dict[str, tuple[bool, float]]],
    von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None,
) -> dict[MonatsSchluessel, dict[str, AngewandterSplit]]:
    """Der Split der Monate ohne Abschluss mit der WP-Gruppe aus den Kanälen — **die eine Weiche** der zwei Aufrufer
    (Monats-Fakten ``laden._ergaenze_modus_split_ohne_abschluss``, HA-Export ``investition_sensoren._wp_nachtrag``;
    N-727: beide nennen dieselbe Aufteilung).

    * Monate, deren WP-Gruppe die Kanäle **nicht** decken: der Split der Stundenzeilen (Lesart 1, wie seit F-52).
    * Gedeckte Monate (HA-Bauform E4d), **je Gerät** (V-1, das Monats-Gegenstück zu E-S4-3 H-2a
      ``kanal_stunden.modus_stunden_mit_rueckfall``): ein Gerät mit abgeleitetem Kanal «Strom je Betriebsart»
      (``z.abgeleitet``) aus dem Kanal (``kanal_split_ohne_abschluss``); ein Gerät ohne — Betriebsart nur in den
      Stundenzeilen, nie eine Mitschrift — aus den Stundenzeilen (``_tep_split_gedeckter_monate``). Bis V-1 bekam es im
      gedeckten Monat gar keine Aufteilung, während Cockpit → Tag sie zeigte.

    ⚠ Benannte Grenze: der Split der Stundenzeilen liegt im Bestands-Raster (rückwärts), der Bezug eines gedeckten
    Monats ist der Kanal-Strom des Kalendermonats — die Teilmengen-Invariante prüft gegen ihn (Randstunde, S4-R-3c).
    """
    gedeckt = frozenset(m for m, z in (wp_kanal or {}).items() if z.kanal)
    angewandt = await lade_modus_split_ohne_abschluss(
        db, anlage_id, inv_by_id=inv_by_id, gespeichert=gespeichert, von=von, bis=bis, ohne_monate=gedeckt,
    )
    if not gedeckt:
        return angewandt
    for m, je in kanal_split_ohne_abschluss(wp_kanal, inv_by_id=inv_by_id, gespeichert=gespeichert).items():
        angewandt.setdefault(m, {}).update(je)
    for m, je in (await _tep_split_gedeckter_monate(db, anlage_id, wp_kanal, inv_by_id=inv_by_id,
                                                      gespeichert=gespeichert, von=von, bis=bis)).items():
        angewandt.setdefault(m, {}).update(je)
    return angewandt


def nachtrag_neben_zaehlern(
    angewandt: dict[MonatsSchluessel, dict[str, AngewandterSplit]],
    zaehler_zeilen: dict[MonatsSchluessel, dict[str, dict]],
    inv_by_id: dict,
) -> dict[MonatsSchluessel, dict[str, AngewandterSplit]]:
    """G1 (N-845, Entscheid Gernot 7.12.2026): der Nachtrag einer Monatszeile **mit** Betriebsart-Zählern und ohne
    gespeicherte Aufteilung — nur der Teil, den die Regel «der Zähler ersetzt seine Betriebsart, die Ableitung bleibt»
    neben den Zählern zeigt (``betriebsart_gemessen.ableitung_neben_zaehlern``: abgeleitete Betriebsarten nach Deckel,
    gemessene 0). Der Bezug ist 0: die Zeile steht mit ihrer Menge schon in der Faltung. Geräte ohne Zähler-Zeile
    bleiben, wie sie sind (dieselben zwei Aufrufer wie {@link lade_modus_split_mit_kanaelen}).

    Args:
        zaehler_zeilen: ``(jahr, monat) → {inv_id_str: verbrauch_daten}`` der Zeilen mit Zähler ohne gespeicherte
            Aufteilung (``betriebsart_gemessen.aufteilung_gespeichert``), vom Aufrufer beim Falten gesammelt.
    """
    import dataclasses

    from backend.core.berechnungen.betriebsart_gemessen import ableitung_neben_zaehlern, summanden_gelten

    out: dict[MonatsSchluessel, dict[str, AngewandterSplit]] = {}
    for m, je_inv in angewandt.items():
        for inv_id, sp in je_inv.items():
            daten = zaehler_zeilen.get(m, {}).get(inv_id)
            if daten is not None:
                teil = ableitung_neben_zaehlern(
                    daten, heizen_kwh=sp.heizen_kwh, warmwasser_kwh=sp.warmwasser_kwh, kuehlen_kwh=sp.kuehlen_kwh,
                    abdeckung_h=sp.abdeckung_h,
                    summanden_zaehlen=summanden_gelten(getattr(inv_by_id.get(int(inv_id)), "parameter", None)),
                )
                sp = dataclasses.replace(sp, heizen_kwh=teil.heizen_kwh, kuehlen_kwh=teil.kuehlen_kwh,
                                         warmwasser_kwh=teil.warmwasser_kwh, bezug_kwh=0.0)
            out.setdefault(m, {})[inv_id] = sp
    return out


async def zeilen_mit_split_der_stundenzeilen(
    db: AsyncSession, anlage_id: int, schluessel: MonatsSchluessel, z, *, inv_by_id: dict,
) -> dict[int, dict]:
    """Die Kanal-Zeilen eines gedeckten Kalendermonats (``wp_leser.wp_kalendermonate``) — für ein Gerät **ohne**
    abgeleiteten Kanal mit dem Split der Stundenzeilen in den Feldern, die der abgeleitete Kanal trüge
    (``MODUS_STROM_FELD``, ``MODUS_ABDECKUNG_FELD``). V-1, Cockpit → Monat (``aktueller_monat.quellen_leser.
    _wp_aus_kanaelen`` → ``monats_fakten.wp_aus_zeilen``): dieselbe Auswahl und dieselben Regeln wie die Monats-Fakten
    (``_tep_split_gedeckter_monate``; Bezug der Teilmengen-Invariante = Kanal-Strom der Zeile). «Gespeichert» ist eine Zeile
    nur mit einer Aufteilung (``aufteilung_gespeichert``, G1) — seit N-846 (B4) auch hier: eine Zeile nur mit
    Betriebsart-Zählern bekommt den Split der Stundenzeilen in die abgeleiteten Felder, ``modus_strom_zeile`` lässt dann den
    Zähler seine Betriebsart ersetzen (dieselbe Regel wie ``nachtrag_neben_zaehlern`` der Monats-Fakten)."""
    from backend.core.berechnungen.betriebsart_gemessen import aufteilung_gespeichert
    from backend.core.betriebsmodus import MODUS_ABDECKUNG_FELD, MODUS_STROM_FELD
    from backend.core.field_definitions import get_wp_strom_kwh

    zeilen = {i: dict(zeile) for i, zeile in z.zeilen.items()}
    gespeichert = {schluessel: {
        str(i): (aufteilung_gespeichert(zeile), get_wp_strom_kwh(zeile, getattr(inv_by_id.get(int(i)), "parameter", None)))
        for i, zeile in zeilen.items()}}
    tep = await _tep_split_gedeckter_monate(db, anlage_id, {schluessel: z}, inv_by_id=inv_by_id,
                                            gespeichert=gespeichert, von=schluessel, bis=schluessel)
    for inv_id, sp in tep.get(schluessel, {}).items():
        zeilen.setdefault(int(inv_id), {}).update({
            MODUS_STROM_FELD[HEIZEN]: sp.heizen_kwh, MODUS_STROM_FELD[KUEHLEN]: sp.kuehlen_kwh,
            MODUS_STROM_FELD[WARMWASSER]: sp.warmwasser_kwh, MODUS_ABDECKUNG_FELD: sp.abdeckung_h,
        })
    return zeilen
