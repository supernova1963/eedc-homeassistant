"""
Lernfaktor (MOS-basiert, saisonale Kaskade) und die Registry der Prognose-Quellen.

Ausgelagert aus ``api/routes/live_wetter.py`` (Teilung T3, Stufe C3 «App: Prognose-Seiten», 11.12.2026) — nur
verschoben, kein Wert bewegt sich. ``live_wetter`` importiert jeden Namen wieder (Re-Export): Aufrufer, die den
Lernfaktor **am Modul ``live_wetter``** nachschlagen (``get_live_wetter``, ``prognose_kanon``,
``energie_profil/tag.py``, ``energie_profil/prognose.py``), und Proben, die ``live_wetter._get_lernfaktor`` ersetzen,
bleiben gültig. Innerhalb dieses Moduls ruft ``_get_lernfaktor`` das ``_get_lernfaktor_detail`` **dieses** Moduls; eine
feste Uhr (``date``) für die Kaskade gehört an dieses Modul (oder als ``heute=`` in den Aufruf).
"""

import logging
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.energie import summe_pv_bkw_kwh
from backend.models.tages_energie_profil import TagesZusammenfassung

# Derselbe Kanal wie vor der Teilung: die Zeile «Lernfaktor Anlage …» trägt weiter den Logger-Namen der Route —
# wer `backend.api.routes.live_wetter` filtert, sieht dieselben Zeilen wie vorher (Muster `live_wetter_antwort.py`).
logger = logging.getLogger("backend.api.routes.live_wetter")


# ── Prognose-Quellen Registry ────────────────────────────────────────────────

PROGNOSE_QUELLEN = {
    "openmeteo": {
        "label": "Open-Meteo",
        "db_feld": "pv_prognose_kwh",
        "braucht_lernfaktor": True,
        "standalone": True,
    },
    "solcast": {
        "label": "Solcast",
        "db_feld": "solcast_prognose_kwh",
        "braucht_lernfaktor": True,
        "standalone": False,
    },
    # "sfml": {
    #     "label": "Solar Forecast ML",
    #     "db_feld": "sfml_prognose_kwh",
    #     "braucht_lernfaktor": False,  # ML-Modell kalibriert sich selbst
    #     "standalone": False,
    # },
}

# ── Lernfaktor (MOS-basiert, saisonale Kaskade) ─────────────────────────────

from dataclasses import dataclass


@dataclass
class LernfaktorResult:
    """Ergebnis der Lernfaktor-Berechnung mit Metadaten."""
    faktor: Optional[float]
    stufe: Optional[str] = None   # "saisonal", "quartal", "gesamt"
    label: Optional[str] = None   # z.B. "saisonal April (23 Tage)"
    tage_count: int = 0
    quelle: Optional[str] = None  # "openmeteo", "solcast"
    # O1 (Recency) + O2 (Trim-Mean) als Doppel-Variante neben Legacy.
    # Live-Pfad nutzt weiterhin `faktor`; faktor_o12 läuft parallel zu Diagnose-
    # Zwecken im Prognosen-Tab. Aktivierung als neuer Default erst nach mehrwöchiger
    # Beobachtung — siehe docs/archive/KONZEPT-KORREKTURPROFIL.md.
    faktor_o12: Optional[float] = None
    delta_o12_pct: Optional[float] = None  # 100 * (o12 - legacy) / legacy
    #: ⭐ **Der zweite Faktor — derselbe Lernstoff, andere Basis** (N-551).
    #:
    #: `faktor` steht auf der **rohen** Tagesprognose (`pv_prognose_kwh`, W1:
    #: ungekappt, unkorrigiert). Wer ihn auf eine **gekappte** Reihe anwendet —
    #: der Kanon-Fallback tut das (`prognose_kanon.py`, `korrigiere_tagesprofil`
    #: auf den bereits an der AC-Grenze gekappten Slots) —, rechnet die
    #: Abregelung ein zweites Mal heraus: an einer r28-Messkopie mit 12-kW-Grenze
    #: 0,809 statt 0,923 (**−12,4 %**).
    #:
    #: ⛔ **Ein Nenner-Tausch wäre die falsche Antwort gewesen.** Denselben Faktor
    #: lesen fünf Stellen auf der **rohen** Basis (`prognosen.py`,
    #: `prognose_genauigkeit_service`, `energie_profil/tag.py`,
    #: `energie_profil/prognose.py`, der Kanon-Schätzpfad) — mit dem gekappten
    #: Nenner lägen die um **+14,2 %** zu hoch. Deshalb **zwei** Faktoren, je
    #: Basis einer; jeder aus seinem eigenen, reinen Tage-Pool.
    #:
    #: `None`, solange weniger als `_MIN_TAGE_GEKAPPT` Tage ein `lern_soll_kwh`
    #: tragen — dann nimmt der Kanon-Fallback weiter den Roh-Faktor.
    faktor_gekappt: Optional[float] = None
    tage_count_gekappt: int = 0


_MONAT_NAMEN = {
    1: "Januar", 2: "Februar", 3: "März", 4: "April",
    5: "Mai", 6: "Juni", 7: "Juli", 8: "August",
    9: "September", 10: "Oktober", 11: "November", 12: "Dezember",
}

# Cache-Key: (anlage_id, quelle) → (datum_str, LernfaktorResult)
_lernfaktor_cache: dict[tuple[int, str], tuple[str, LernfaktorResult]] = {}


def _quartal_fuer_monat(monat: int) -> tuple[int, list[int]]:
    """Returns (quarter_number, [months_in_quarter])."""
    q = (monat - 1) // 3 + 1
    monate = list(range((q - 1) * 3 + 1, q * 3 + 1))
    return q, monate


def _filtere_tage(tage: list, db_feld: str, ist_je_tag: Optional[dict] = None) -> list[tuple[date, float, float]]:
    """
    Filtert Tage mit gültigem Prognose- und IST-Wert.

    ``ist_je_tag`` (HA-Bauform S5, §3 (A) 11–15): das PV-IST je Tag aus ``kanal_stunden.pv_ist_je_tag`` — an einem
    Kanal-Tag aus ``kanal_tage``; ohne die Abbildung (reine Aufrufer, Proben) aus ``komponenten_kwh`` der Zeile.

    Returns: Liste von (datum, ist_kwh, prognose_kwh).
    Tage mit Prognose ≤ 0.5 kWh oder IST ≤ 0.5 kWh werden ausgeschlossen
    (Nacht/Schlechtwetter ohne Aussagekraft, Sensor-Lücken).

    IST = PV-Tages-Σ über den SoT-Helper `summe_pv_bkw_kwh` (Whitelist
    `pv_`/`bkw_`). Vor 2026-05-21 summierte diese Funktion `komponenten_kwh`
    über eine 3-Element-Blacklist — dadurch zählten Batterie-, WP-, Wallbox-
    und `sonstige_`-Keys als PV-Erzeugung mit, der Lernfaktor wurde
    systematisch zu hoch (Rainer-PN). Siehe core/berechnungen/energie.py.
    """
    out: list[tuple[date, float, float]] = []
    for tag in tage:
        prognose = getattr(tag, db_feld, None)
        if not prognose or prognose <= 0.5:
            continue
        ist_kwh = summe_pv_bkw_kwh(tag.komponenten_kwh) if ist_je_tag is None else ist_je_tag.get(tag.datum)
        if ist_kwh is not None and ist_kwh > 0.5:
            out.append((tag.datum, float(ist_kwh), float(prognose)))
    return out


def _aggregiere_legacy(
    daten: list[tuple[date, float, float]],
) -> tuple[Optional[float], int]:
    """
    Legacy-Aggregator: Σ(IST) / Σ(Prognose), produktionsgewichtet.

    Returns (raw_faktor, count). raw_faktor ist ungeklemmt; Caller
    entscheidet über Clamp [0.5; 1.3] und Rundung.
    """
    if not daten:
        return None, 0
    sum_ist = sum(d[1] for d in daten)
    sum_prog = sum(d[2] for d in daten)
    if sum_prog < 1:
        return None, len(daten)
    return sum_ist / sum_prog, len(daten)


# O1+O2 Parameter — siehe docs/archive/KONZEPT-KORREKTURPROFIL.md
#: Gate des **gekappten** Faktors (N-551) — dieselbe Zahl wie die letzte Stufe
#: der Kaskade oben („gesamt", ≥ 7 Tage). Weniger Tage heißt: kein zweiter
#: Faktor, der Kanon-Fallback bleibt beim Roh-Faktor.
_MIN_TAGE_GEKAPPT = 7

#: Die Stufe «gesamt» der Kaskade: so viele Tage zurück, und so viele brauchbare Tage braucht sie mindestens.
LERNFAKTOR_FENSTER_TAGE = 30
LERNFAKTOR_MINDEST_TAGE = 7

_O1_RECENCY_DAYS = 30      # Tage jünger als N erhalten Recency-Boost
_O1_RECENCY_BOOST = 1.30   # +30 % Gewicht für junge Tage
_O2_TRIM_PCT = 0.10        # 10 % oberste/unterste Tage werden verworfen


def _aggregiere_o12(
    daten: list[tuple[date, float, float]],
    heute: date,
) -> tuple[Optional[float], int]:
    """
    O1+O2-Aggregator: Trim-Mean (O2) + Recency-Boost (O1) kombiniert.

    1. Pro Tag Quotient q_d = IST/Prognose und Gewicht w_d = Prognose × Recency
       (Recency = 1.30 wenn Tag jünger als 30 Tage, sonst 1.0)
    2. Sortiere nach q_d, trimme oberste/unterste 10 %
    3. Gewichteter Mittelwert über getrimmte Tage

    Trim-Mean entfernt Sensor-Aussetzer / Snapshot-Lücken; Recency lässt
    schleichende Veränderungen (Verschmutzung, Vegetation) schneller
    durchschlagen.

    Returns (raw_faktor, anzahl_verbleibender_tage).
    """
    if not daten:
        return None, 0

    quotienten: list[tuple[float, float]] = []
    for datum_d, ist, prog in daten:
        if prog <= 0:
            continue
        q = ist / prog
        days_ago = (heute - datum_d).days
        recency = _O1_RECENCY_BOOST if days_ago < _O1_RECENCY_DAYS else 1.0
        w = prog * recency
        quotienten.append((q, w))

    if not quotienten:
        return None, 0

    quotienten.sort(key=lambda x: x[0])
    n = len(quotienten)
    n_trim = int(n * _O2_TRIM_PCT)
    if n_trim > 0:
        quotienten = quotienten[n_trim : n - n_trim]

    if not quotienten:
        return None, 0

    sum_qw = sum(q * w for q, w in quotienten)
    sum_w = sum(w for _, w in quotienten)
    if sum_w <= 0:
        return None, len(quotienten)

    return sum_qw / sum_w, len(quotienten)


# Backwards-compat alias — manche Callsites nutzen den Namen evtl. extern,
# die Funktionssignatur weicht aber ab. Wer (sum_ist, sum_prog, count)
# braucht, kann es trivial aus _filtere_tage rekonstruieren.
def _berechne_faktor(tage: list, db_feld: str) -> tuple[float, float, int]:
    """Legacy-Signatur: Σ(IST), Σ(Prognose), Count."""
    daten = _filtere_tage(tage, db_feld)
    sum_ist = sum(d[1] for d in daten)
    sum_prog = sum(d[2] for d in daten)
    return sum_ist, sum_prog, len(daten)


async def _get_lernfaktor_detail(
    anlage_id: int, db: AsyncSession, quelle: str = "openmeteo",
    heute: Optional[date] = None,
) -> LernfaktorResult:
    """
    Berechnet einen Korrekturfaktor (MOS-basiert) aus historischen IST/Prognose-Vergleichen.

    Saisonale Kaskade:
    1. Monatsfaktor — gleicher Kalendermonat über alle Jahre (≥15 Tage)
    2. Quartalsfaktor — gleiches Quartal über alle Jahre (≥15 Tage)
    3. Gesamtfaktor — letzte 30 Tage rollierend (≥7 Tage, bisheriges Verhalten)

    Args:
        quelle: "openmeteo" oder "solcast" — bestimmt welches Prognose-Feld verglichen wird.
        heute: Stichtag der Kaskade (Pools, Recency, Cache-Schlüssel). ``None``
            heißt „die echte Uhr" — der Produktivfall. Der Parameter existiert,
            damit Proben einen **festen** Tag setzen können, statt auf die
            Stunde ihres Laufs zu wetten (N-167; dieselbe Bauform wie
            ``aggregiere_korrekturprofil_anlage(..., heute=…)``).

    Produktionsgewichtete Berechnung: Σ(IST) / Σ(Prognose).
    Ergebnis wird tageweise gecacht (ändert sich max 1x/Tag nach Tagesabschluss).
    """
    quelle_config = PROGNOSE_QUELLEN.get(quelle)
    if not quelle_config or not quelle_config["braucht_lernfaktor"]:
        return LernfaktorResult(faktor=None, tage_count=0, quelle=quelle)

    db_feld = quelle_config["db_feld"]

    # Cache prüfen (pro Anlage + Quelle)
    cache_key = (anlage_id, quelle)
    heute = heute or date.today()
    heute_str = heute.isoformat()
    if cache_key in _lernfaktor_cache:
        cached_datum, cached_result = _lernfaktor_cache[cache_key]
        if cached_datum == heute_str:
            return cached_result

    # Alle historischen Tage laden (max ~730 Rows bei 2 Jahren, performant)
    prognose_col = getattr(TagesZusammenfassung, db_feld)
    result = await db.execute(
        select(TagesZusammenfassung).where(
            TagesZusammenfassung.anlage_id == anlage_id,
            TagesZusammenfassung.datum < heute,  # Heute ausschließen (noch nicht komplett)
            prognose_col.isnot(None),
            prognose_col > 0,
        )
    )
    alle_tage = result.scalars().all()
    # ⭐ Zählerlücken wie HA (§2, Ü2): ein Tag um ein Mitternachtsbündel mit
    # Energie (D zu niedrig, D+1 zu hoch) oder mit verworfener PV ist kein
    # Einzeltag für einen Quotienten IST/Prognose — beide fallen aus dem Pool.
    # N-799 F6: nur der Bereich der Tage mit Prognose — die Fenster-Lesestelle des Erfassungs-Stillstands rechnet
    # sonst kalt über die ganze Historie der Kanäle (Skalen-Kopie 3,7 s, obwohl die Prognose erst später beginnt).
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
    _ohne = (await tage_ohne_tagesvergleich(db, anlage_id, "pv", von=min(t.datum for t in alle_tage), bis=heute)
             if alle_tage else set())
    if _ohne:
        alle_tage = [t for t in alle_tage if t.datum not in _ohne]
    # HA-Bauform S5 (§3 (A) 11–15): das PV-IST an der einen Stelle — an einem Kanal-Tag aus `kanal_tage`.
    from backend.services.energie_profil.kanal_stunden import pv_ist_je_tag
    ist = await pv_ist_je_tag(db, anlage_id, alle_tage)

    # Tage in Pools aufteilen
    aktueller_monat = heute.month
    q_nr, q_monate = _quartal_fuer_monat(aktueller_monat)
    vor_30_tagen = heute - timedelta(days=LERNFAKTOR_FENSTER_TAGE)

    pool_monat = [t for t in alle_tage if t.datum.month == aktueller_monat]
    pool_quartal = [t for t in alle_tage if t.datum.month in q_monate]
    pool_gesamt = [t for t in alle_tage if t.datum >= vor_30_tagen]

    # Kaskade: saisonal → quartal → gesamt
    # Stufen-Entscheidung anhand der Datenmenge (≥15 / ≥15 / ≥7),
    # Legacy-Aggregator bestimmt den Live-Faktor; O1+O2 läuft auf den gleichen
    # Tagen parallel als Diagnose-Variante.
    stufe = None
    label = None
    daten_aktiv: list[tuple[date, float, float]] = []
    # N-551: die Stufe entscheidet der Roh-Faktor; der gekappte Faktor lernt aus
    # **derselben** Stufe, damit beide dieselbe Saison beschreiben.
    pool_aktiv: list = []

    daten = _filtere_tage(pool_monat, db_feld, ist)
    if len(daten) >= 15:
        stufe = "saisonal"
        label = f"saisonal {_MONAT_NAMEN[aktueller_monat]} ({len(daten)} Tage)"
        daten_aktiv = daten
        pool_aktiv = pool_monat
    else:
        daten = _filtere_tage(pool_quartal, db_feld, ist)
        if len(daten) >= 15:
            stufe = "quartal"
            label = f"Quartal Q{q_nr} ({len(daten)} Tage)"
            daten_aktiv = daten
            pool_aktiv = pool_quartal
        else:
            daten = _filtere_tage(pool_gesamt, db_feld, ist)
            if len(daten) >= LERNFAKTOR_MINDEST_TAGE:
                stufe = "gesamt"
                label = f"gesamt ({len(daten)} Tage)"
                daten_aktiv = daten
                pool_aktiv = pool_gesamt

    if stufe is None:
        lf_result = LernfaktorResult(faktor=None, tage_count=0, quelle=quelle)
        _lernfaktor_cache[cache_key] = (heute_str, lf_result)
        return lf_result

    # ⭐ **N-551: derselbe Pool, die gekappte Basis** — Σ IST / Σ `lern_soll_kwh`
    # über die Tage **dieser Stufe**, die das Feld tragen. Reiner Pool: kein Tag
    # ohne Lern-SOLL mischt sich hinein, sonst stünden in einer Summe zwei
    # verschiedene Nenner-Begriffe nebeneinander.
    daten_gekappt = _filtere_tage(pool_aktiv, "lern_soll_kwh", ist)

    raw_legacy, tage_count = _aggregiere_legacy(daten_aktiv)
    if raw_legacy is None:
        lf_result = LernfaktorResult(faktor=None, tage_count=tage_count, quelle=quelle)
        _lernfaktor_cache[cache_key] = (heute_str, lf_result)
        return lf_result

    faktor_legacy = round(max(0.5, min(1.3, raw_legacy)), 3)

    # O1+O2 (Trim-Mean + Recency-Boost) — seit v3.30 als Live-Default.
    # Legacy-Skalar bleibt als Diagnose-Vergleich im Log.
    raw_o12, _ = _aggregiere_o12(daten_aktiv, heute)
    faktor_o12: Optional[float] = None
    delta_o12_pct: Optional[float] = None
    if raw_o12 is not None:
        faktor_o12 = round(max(0.5, min(1.3, raw_o12)), 3)
        if faktor_legacy > 0:
            delta_o12_pct = round(100.0 * (faktor_o12 - faktor_legacy) / faktor_legacy, 2)

    # Live-Faktor: O12 wenn verfügbar, Legacy als Fallback
    faktor = faktor_o12 if faktor_o12 is not None else faktor_legacy

    # Der zweite Faktor, gleiche Bauform: O12 (Recency + Trim) mit Legacy als
    # Rückfall, dieselbe Klemmung, dieselbe Rundung — nur die Basis ist die
    # gekappte. Unterhalb des Gates gar kein Wert (nicht etwa der Roh-Faktor:
    # der Aufrufer soll den Unterschied sehen können).
    faktor_gekappt: Optional[float] = None
    tage_count_gekappt = len(daten_gekappt)
    if tage_count_gekappt >= _MIN_TAGE_GEKAPPT:
        raw_g_o12, _ = _aggregiere_o12(daten_gekappt, heute)
        raw_g_legacy, _ = _aggregiere_legacy(daten_gekappt)
        raw_gekappt = raw_g_o12 if raw_g_o12 is not None else raw_g_legacy
        if raw_gekappt is not None:
            faktor_gekappt = round(max(0.5, min(1.3, raw_gekappt)), 3)

    sum_ist = sum(d[1] for d in daten_aktiv)
    sum_prognose = sum(d[2] for d in daten_aktiv)
    quelle_label = quelle_config["label"]
    legacy_log = (
        f", Legacy={faktor_legacy:.3f} (Δ {delta_o12_pct:+.1f} %)"
        if delta_o12_pct is not None
        else ""
    )
    gekappt_log = (
        f", gekappte Basis={faktor_gekappt:.3f} ({tage_count_gekappt} Tage)"
        if faktor_gekappt is not None
        else (f", gekappte Basis: nur {tage_count_gekappt} Tage mit Lern-SOLL"
              if tage_count_gekappt else "")
    )
    logger.info(
        f"Lernfaktor Anlage {anlage_id} ({quelle_label}): {faktor:.3f} — {label} "
        f"(Σ IST={sum_ist:.1f} kWh / Σ Prognose={sum_prognose:.1f} kWh)"
        f"{legacy_log}{gekappt_log}"
    )

    lf_result = LernfaktorResult(
        faktor=faktor,
        stufe=stufe,
        label=label,
        tage_count=tage_count,
        quelle=quelle,
        faktor_o12=faktor_o12,
        delta_o12_pct=delta_o12_pct,
        faktor_gekappt=faktor_gekappt,
        tage_count_gekappt=tage_count_gekappt,
    )
    _lernfaktor_cache[cache_key] = (heute_str, lf_result)
    return lf_result


async def _get_lernfaktor(
    anlage_id: int, db: AsyncSession, quelle: str = "openmeteo",
    heute: Optional[date] = None,
) -> Optional[float]:
    """Abwärtskompatibel: gibt nur den Faktor-Wert zurück.

    ⚠ **Das ist der Faktor auf der ROHEN Basis** (`pv_prognose_kwh`, W1). Wer
    ihn auf eine an der Wechselrichter-Grenze **gekappte** Reihe anwendet,
    nimmt `_get_lernfaktor_gekappt` (N-551).
    """
    result = await _get_lernfaktor_detail(anlage_id, db, quelle=quelle, heute=heute)
    return result.faktor


async def _get_lernfaktor_gekappt(
    anlage_id: int, db: AsyncSession, quelle: str = "openmeteo",
    heute: Optional[date] = None,
) -> Optional[float]:
    """Der Lernfaktor auf der **gekappten** Basis (N-551) — `None` ohne Datenlage.

    Eigene Funktion und nicht ein Argument an `_get_lernfaktor`: die Proben
    ersetzen `_get_lernfaktor` an mehreren Stellen durch eigene Fassungen mit
    fester Signatur (`(anlage_id, db, quelle="openmeteo")`). Ein zusätzliches
    Schlüsselwort dort hätte sie reihenweise gebrochen, ohne dass es um ihren
    Gegenstand ginge. Beide teilen sich denselben Tagescache
    (`_get_lernfaktor_detail`), es kostet also keine zweite Messung.
    """
    result = await _get_lernfaktor_detail(anlage_id, db, quelle=quelle, heute=heute)
    return result.faktor_gekappt


async def lerntage_gesamt(anlage_id: int, db: AsyncSession, heute: date, quelle: str = "openmeteo") -> int:
    """Wie viele Tage die Stufe «gesamt» des Lernfaktors heute nutzen kann (Stufe C4, O-10: die Zahl des Hinweises
    «eedc-Prognose nicht verfügbar … (n von 7 Tagen)», als Feld statt im Client gezählt) — dieselben Tage wie
    :func:`_get_lernfaktor_detail`: die letzten :data:`LERNFAKTOR_FENSTER_TAGE` Tage vor ``heute`` mit gespeicherter
    Prognose, ohne Tage ohne Tagesvergleich, gefiltert mit :func:`_filtere_tage` (Prognose und Ist über 0,5 kWh, Ist aus
    ``pv_ist_je_tag``). Keine neue Regel: nur die Zahl, die die Stufe «gesamt» mit :data:`LERNFAKTOR_MINDEST_TAGE`
    vergleicht."""
    from backend.services.energie_profil.kanal_stunden import pv_ist_je_tag
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich

    db_feld = PROGNOSE_QUELLEN[quelle]["db_feld"]
    spalte = getattr(TagesZusammenfassung, db_feld)
    tage = (await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum < heute,
        TagesZusammenfassung.datum >= heute - timedelta(days=LERNFAKTOR_FENSTER_TAGE),
        spalte.isnot(None), spalte > 0,
    ))).scalars().all()
    if not tage:
        return 0
    ohne = await tage_ohne_tagesvergleich(db, anlage_id, "pv", von=min(t.datum for t in tage), bis=heute)
    tage = [t for t in tage if t.datum not in ohne]
    return len(_filtere_tage(tage, db_feld, await pv_ist_je_tag(db, anlage_id, tage)))
