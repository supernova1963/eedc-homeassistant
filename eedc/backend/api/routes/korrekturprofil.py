"""
Korrekturprofil-Endpoints.

Bündelt Endpoints rund um das Korrekturprofil-Konzept:
- Wetter-Backfill aus Open-Meteo Archive
- Wetter-Stratifizierung als interne EEDC-Diagnose
- (später) Korrekturprofil-Status und Heatmap-Daten

Siehe `docs/archive/KONZEPT-KORREKTURPROFIL.md` für Architektur und Reihenfolge.
"""

from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.spannen import spannen_gebuendelt
from backend.core.exceptions import not_found
from backend.core.database import get_db
from backend.models.anlage import Anlage
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.services.wetter.utils import (
    WETTERKLASSEN,
    Wetterklasse,
    klassifiziere_stunde,
)
from backend.services.wetter_backfill_service import (
    DEFAULT_MAX_TAGE,
    wetter_backfill_anlage,
)
from backend.services.korrekturprofil_aggregator import (
    DEFAULT_LOOKBACK_TAGE as KP_LOOKBACK_DEFAULT,
    aggregiere_korrekturprofil_anlage,
)
from backend.models.korrekturprofil import (
    PROFIL_TYP_KASKADE,
    PROFIL_TYP_SONNENSTAND_WETTER,
    Korrekturprofil,
)

router = APIRouter()


class WetterBackfillResponse(BaseModel):
    status: str  # "ok" | "skipped" | "error"
    grund: Optional[str] = None
    fehler: Optional[str] = None
    tage_geupdated: Optional[int] = None
    stunden_geupdated: Optional[int] = None
    von: Optional[str] = None
    bis: Optional[str] = None


@router.post(
    "/{anlage_id}/wetter-backfill",
    response_model=WetterBackfillResponse,
)
async def wetter_backfill_endpoint(
    anlage_id: int,
    max_tage: int = Query(
        DEFAULT_MAX_TAGE,
        ge=1,
        le=2000,
        description="Maximale Rückwärts-Tiefe in Tagen (Default 730 = 2 Jahre)",
    ),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> dict:
    """
    Stößt einen Wetter-Backfill aus Open-Meteo Archive an.

    Strikt additiv — füllt nur fehlende Wetter-Felder
    (`bewoelkung_prozent`, `niederschlag_mm`, `wetter_code`) in
    `TagesEnergieProfil`. Bestehende Werte bleiben unangetastet.

    Idempotent: mehrfacher Aufruf ohne Effekt, sobald alle Felder gefüllt sind.
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    return await wetter_backfill_anlage(anlage, db, max_tage=max_tage)


# ── Wetter-Stratifizierung — interne EEDC-Diagnose ──────────────────────────


class StratifizierungEintrag(BaseModel):
    """MAPE/MPE pro Wetterklasse oder pro (Stunde × Wetterklasse).

    Werte sind durch den IST-Wert normiert, also MAPE/MPE (Rainer-PN 2026-06-23).
    Feldnamen behalten aus Kompatibilität das `mae_/mbe_`-Schema; die UI labelt MAPE/MPE.

    mae_pct = mittlerer absoluter prozentualer Fehler (MAPE) in % vom IST
    mbe_pct = mittlerer prozentualer Fehler (MPE) in % vom IST (vorzeichenbehaftet)
    """
    stunden_count: int = 0
    mae_pct: Optional[float] = None
    mbe_pct: Optional[float] = None


class StratifizierungResponse(BaseModel):
    """Wetter-stratifizierte Genauigkeit der EEDC-Tagesprognose.

    Pro Wetter-Klasse aggregierte Stunden-Statistik plus optional
    aufgeschlüsselt pro Stunde im Tagesgang. Datenbasis: stündliches IST
    aus TagesEnergieProfil + Day-Ahead-Prognose-Stundenprofil aus
    TagesZusammenfassung.

    Strikt EEDC-intern (kein Quellen-Vergleich, siehe Tom-HA-Versprechen).
    """
    anlage_id: int
    tage_zeitraum: int
    stunden_klassifiziert: int
    # Day-Ahead-Snapshots im Zeitraum (aus TagesZusammenfassung).
    tage_mit_prognose: int
    # Tage mit Day-Ahead-Snapshot, aber ohne irgendeine klassifizierbare
    # Stunde — typisch wenn Wetter-Backfill noch nicht gelaufen ist.
    tage_ohne_wetter: int
    # Unabhängig vom Stundenprofil: Anzahl der Tage im Zeitraum mit
    # mindestens einer TagesEnergieProfil-Zeile ohne Wetter-Spalten.
    # Dieses Feld treibt den Backfill-Button im UI — sodass der Trigger
    # auch dann erscheint, wenn Day-Ahead-Snapshots (noch) fehlen.
    tep_tage_ohne_wetter: int
    pro_klasse: dict[str, StratifizierungEintrag]
    # Schlüssel: "klar.7", "klar.8", ... — JSON-konform und einfach im Frontend
    # zu pivottieren. Nur Stunden 5-21 werden gefüllt (Tageslicht).
    pro_klasse_stunde: dict[str, StratifizierungEintrag]
    # ── N-547: woher die Faktoren stammen, die dieser Genauigkeit zugrunde
    # liegen ───────────────────────────────────────────────────────────────
    # Je Profil-Typ die Bin-Marken `"neu"` (gegen das rohe, gekappte Lern-SOLL
    # gelernt) oder `"alt"` (noch der zirkulär gelernte Bestand, gehalten bis
    # das Gate seiner Stufe mit neuen Datenpunkten erreicht ist). Leer, solange
    # gar kein Profil existiert.
    #
    # ⚠ Die Stratifizierung oben ist davon **unberührt** — sie vergleicht
    # weiter die *Vorhersage* (`pv_prognose_stundenprofil`) mit dem IST und
    # beantwortet damit „wie gut war eedc?". Diese zwei Felder beantworten die
    # andere Frage: „woraus hat eedc das gelernt?".
    lern_basis_pro_bin: dict[str, dict[str, str]] = {}
    # Frühestes `lern_umstellung_am` der Profil-Zeilen (ISO) — Beginn der
    # 365-Tage-Übergangsregel. `None`, solange kein Profil existiert.
    lern_umstellung_am: Optional[str] = None


def _aggregiere_eintrag(rel_errors: list[float]) -> StratifizierungEintrag:
    """rel_errors enthält (ist - prog) / ist als signed Werte."""
    if not rel_errors:
        return StratifizierungEintrag(stunden_count=0)
    n = len(rel_errors)
    mae = sum(abs(e) for e in rel_errors) / n * 100
    mbe = sum(rel_errors) / n * 100
    return StratifizierungEintrag(
        stunden_count=n,
        mae_pct=round(mae, 2),
        mbe_pct=round(mbe, 2),
    )


async def _lade_lern_herkunft(
    db: AsyncSession, anlage_id: int,
) -> tuple[dict[str, dict[str, str]], Optional[str]]:
    """N-547: Bin-Marken je Profil-Typ + Beginn der Übergangsregel."""
    res = await db.execute(
        select(Korrekturprofil).where(
            and_(
                Korrekturprofil.anlage_id == anlage_id,
                Korrekturprofil.investition_id.is_(None),
            )
        )
    )
    marken: dict[str, dict[str, str]] = {}
    daten: list[date] = []
    for profil in res.scalars().all():
        if profil.lern_basis_pro_bin:
            marken[profil.profil_typ] = dict(profil.lern_basis_pro_bin)
        if profil.lern_umstellung_am is not None:
            daten.append(profil.lern_umstellung_am)
    return marken, (min(daten).isoformat() if daten else None)


@router.get(
    "/{anlage_id}/stratifizierung",
    response_model=StratifizierungResponse,
)
async def stratifizierung_endpoint(
    anlage_id: int,
    tage: int = Query(90, ge=7, le=730, description="Auswertungs-Zeitraum in Tagen"),
    db: AsyncSession = Depends(get_db),
) -> StratifizierungResponse:
    """
    Wetter-stratifizierte Stunden-Genauigkeit der EEDC-Tagesprognose.

    Vergleicht die Day-Ahead-Stundenprognose (`pv_prognose_stundenprofil`)
    mit dem stündlichen IST (`TagesEnergieProfil.pv_kw`) und schlüsselt
    den Fehler nach Wetter-Klasse (klar/diffus/wechselhaft) auf.
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    heute = date.today()
    von = heute - timedelta(days=tage)

    # TagesEnergieProfil-Tage mit fehlendem Wetter zählen — unabhängig von
    # Day-Ahead-Snapshots. Treibt im Frontend den "Wetter-Historie nachladen"-
    # Empty-State, auch wenn pv_prognose_stundenprofil noch nicht gefüllt ist.
    tep_ohne_wetter_query = await db.execute(
        select(TagesEnergieProfil.datum)
        .where(
            and_(
                TagesEnergieProfil.anlage_id == anlage_id,
                TagesEnergieProfil.datum >= von,
                TagesEnergieProfil.datum < heute,
                TagesEnergieProfil.bewoelkung_prozent.is_(None),
            )
        )
        .distinct()
    )
    tep_tage_ohne_wetter = len({r[0] for r in tep_ohne_wetter_query.all()})

    # Day-Ahead-Prognose-Stundenprofile laden
    tz_query = await db.execute(
        select(TagesZusammenfassung.datum, TagesZusammenfassung.pv_prognose_stundenprofil)
        .where(
            and_(
                TagesZusammenfassung.anlage_id == anlage_id,
                TagesZusammenfassung.datum >= von,
                TagesZusammenfassung.datum < heute,
                TagesZusammenfassung.pv_prognose_stundenprofil.isnot(None),
            )
        )
    )
    prognose_pro_tag: dict[date, list[float]] = {}
    for tz_datum, profil in tz_query.all():
        if isinstance(profil, list) and len(profil) == 24:
            prognose_pro_tag[tz_datum] = profil

    if not prognose_pro_tag:
        return StratifizierungResponse(
            anlage_id=anlage_id,
            tage_zeitraum=tage,
            stunden_klassifiziert=0,
            tage_mit_prognose=0,
            tage_ohne_wetter=0,
            tep_tage_ohne_wetter=tep_tage_ohne_wetter,
            pro_klasse={k: StratifizierungEintrag(stunden_count=0) for k in WETTERKLASSEN},
            pro_klasse_stunde={},
        )

    # Stündliches IST + Wetter laden für die gleichen Tage (HA-Bauform S5: an einem Kanal-Tag die Mischzeilen, auf den
    # Slot des Day-Ahead-Profils gelegt — `lade_ist_wetter_stunden`, dieselbe Stelle wie das Korrekturprofil)
    from backend.services.korrekturprofil_aggregator import lade_ist_wetter_stunden

    ist_stunden = await lade_ist_wetter_stunden(db, anlage_id, prognose_pro_tag)

    # Rel-Error sammeln pro Klasse und pro (Klasse, Stunde)
    rel_pro_klasse: dict[Wetterklasse, list[float]] = {k: [] for k in WETTERKLASSEN}
    rel_pro_klasse_stunde: dict[tuple[Wetterklasse, int], list[float]] = {}
    # Pro-Tag-Tracking für Empty-State-Diagnose
    tage_mit_klassifikation: set[date] = set()

    for tep_datum, stunde, pv_kw, bw, ns, wc, spannen in ist_stunden:
        if pv_kw is None or pv_kw < 0.05:
            continue  # Nacht / Sensor-Lücke / unter Mess-Schwelle
        if spannen_gebuendelt(spannen, "pv"):
            continue  # Zählerlücken wie HA (§2): gebündelte Stunde ist keine Stichprobe
        prognose_profil = prognose_pro_tag.get(tep_datum)
        if not prognose_profil:
            continue
        prog = prognose_profil[stunde] if 0 <= stunde < 24 else None
        if prog is None or prog < 0.05:
            continue
        klasse = klassifiziere_stunde(bw, ns, wc)
        if klasse is None:
            continue

        # rel_error vorzeichenbehaftet: positiv = IST > Prognose (Prognose unterschätzt)
        rel = (pv_kw - prog) / pv_kw
        rel_pro_klasse[klasse].append(rel)
        key = (klasse, stunde)
        rel_pro_klasse_stunde.setdefault(key, []).append(rel)
        tage_mit_klassifikation.add(tep_datum)

    pro_klasse = {
        k: _aggregiere_eintrag(rel_pro_klasse[k]) for k in WETTERKLASSEN
    }
    pro_klasse_stunde = {
        f"{k}.{h}": _aggregiere_eintrag(errors)
        for (k, h), errors in rel_pro_klasse_stunde.items()
    }
    stunden_total = sum(e.stunden_count for e in pro_klasse.values())
    tage_ohne_wetter = len(prognose_pro_tag) - len(tage_mit_klassifikation)

    lern_basis, lern_umstellung = await _lade_lern_herkunft(db, anlage_id)

    return StratifizierungResponse(
        anlage_id=anlage_id,
        tage_zeitraum=tage,
        stunden_klassifiziert=stunden_total,
        tage_mit_prognose=len(prognose_pro_tag),
        tage_ohne_wetter=tage_ohne_wetter,
        tep_tage_ohne_wetter=tep_tage_ohne_wetter,
        pro_klasse=pro_klasse,
        pro_klasse_stunde=pro_klasse_stunde,
        lern_basis_pro_bin=lern_basis,
        lern_umstellung_am=lern_umstellung,
    )


# ── Korrekturprofil-Aggregator + Lesen ─────────────────────────────────────


class AggregateResponse(BaseModel):
    status: str
    grund: Optional[str] = None
    tage_eingegangen: Optional[int] = None
    bins_sonnenstand_wetter: Optional[int] = None
    bins_stunde: Optional[int] = None
    bins_sonnenstand: Optional[int] = None
    skalar: Optional[float] = None


@router.post(
    "/{anlage_id}/aggregate",
    response_model=AggregateResponse,
)
async def aggregate_endpoint(
    anlage_id: int,
    lookback_tage: int = Query(
        KP_LOOKBACK_DEFAULT,
        ge=30,
        le=2000,
        description="Lookback-Tiefe in Tagen (Default 730 = 2 Jahre)",
    ),
    db: AsyncSession = Depends(get_db, scope="function"),
) -> dict:
    """Aggregiert das Korrekturprofil aus historischen Daten neu.

    Schreibt vier Profil-Stufen pro Anlage:
    - `sonnenstand_wetter` (primär)
    - `stunde` (Saisonbin × Stunde, Variante A)
    - `sonnenstand` (Fallback ohne Wetter)
    - `skalar` (O1+O2 als letzter Fallback)
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    return await aggregiere_korrekturprofil_anlage(
        anlage, db, lookback_tage=lookback_tage
    )


class ProfilEintrag(BaseModel):
    profil_typ: str
    bin_definition: dict
    faktoren: dict
    datenpunkte_pro_bin: dict
    tage_eingegangen: int
    faktor_skalar: Optional[float] = None
    aktualisiert_am: Optional[str] = None


class ProfilResponse(BaseModel):
    """Alle Profile einer Anlage in der Kaskaden-Reihenfolge."""
    anlage_id: int
    profile: list[ProfilEintrag]


@router.get(
    "/{anlage_id}/profile",
    response_model=ProfilResponse,
)
async def profile_endpoint(
    anlage_id: int,
    db: AsyncSession = Depends(get_db),
) -> ProfilResponse:
    """Liefert alle gespeicherten Korrekturprofile einer Anlage.

    Reihenfolge: Kaskaden-Reihenfolge (sonnenstand_wetter, stunde,
    sonnenstand, skalar). Profile, die noch nie aggregiert wurden, fehlen.
    """
    result = await db.execute(
        select(Korrekturprofil).where(
            and_(
                Korrekturprofil.anlage_id == anlage_id,
                Korrekturprofil.investition_id.is_(None),
            )
        )
    )
    profile_raw = list(result.scalars().all())
    by_typ = {p.profil_typ: p for p in profile_raw}
    eintraege: list[ProfilEintrag] = []
    for typ in PROFIL_TYP_KASKADE:
        p = by_typ.get(typ)
        if p is None:
            continue
        eintraege.append(
            ProfilEintrag(
                profil_typ=p.profil_typ,
                bin_definition=p.bin_definition or {},
                faktoren=p.faktoren or {},
                datenpunkte_pro_bin=p.datenpunkte_pro_bin or {},
                tage_eingegangen=p.tage_eingegangen,
                faktor_skalar=p.faktor_skalar,
                aktualisiert_am=p.aktualisiert_am.isoformat() if p.aktualisiert_am else None,
            )
        )
    return ProfilResponse(anlage_id=anlage_id, profile=eintraege)


# ── Sonnenbahn und Korrekturprofil («App: Prognose-Seiten» C5, Go Gernot 12.12.2026) ──────────────────────────────


class SonnenbahnTick(BaseModel):
    az: float
    name: str
    kurz: str


class SonnenbahnAchse(BaseModel):
    """Bereich der Richtungs-Achse (Grad, gewickelt um ``mitte``: 180 = Süd, 360 = Nord) und der Höhe (Grad)."""
    mitte: int
    von: float
    bis: float
    hoehe_bis: int
    ticks: list[SonnenbahnTick]


class SonnenbahnStunde(BaseModel):
    stunde: int
    az: float
    hoehe: float


class SonnenbahnBahn(BaseModel):
    """``art``: heute · sommer (21. Juni) · tagundnacht (20. März) · winter (21. Dezember). ``punkte`` = [Azimut, Höhe];
    Höhe ``null`` = die Linie bricht. ``stunden`` nur bei «heute» (volle Stunden, Uhr des Prozesses)."""
    art: str
    datum: str
    punkte: list[list[Optional[float]]]
    hoechst_hoehe: Optional[float] = None
    stunden: list[SonnenbahnStunde] = []


class SonnenbahnSonne(BaseModel):
    zeit: str
    az: float
    richtung: str
    hoehe: float
    ueber_horizont: bool


class SonnenbahnHorizont(BaseModel):
    """Das gespeicherte Horizontprofil, gelegt wie PVGIS die Liste liest (``anzahl`` Werte gleichmäßig ab Nord)."""
    anzahl: int
    min: float
    max: float
    schrittweite: float
    punkte: list[list[float]]


class SonnenbahnFeld(BaseModel):
    """Ein Feld des Korrekturprofils (Azimut × Höhe, gewickelt; ``az_bin`` = Untergrenze ab Nord). ``wirkt`` = die
    Stunden des Felds erreichen ``schwelle``, ab der der Lookup es nimmt."""
    az: float
    az_bis: float
    az_bin: int
    az_bin_bis: int
    hoehe: int
    hoehe_bis: int
    faktor: Optional[float] = None
    stunden: int
    schwelle: int
    wirkt: bool


class SonnenbahnZaehlung(BaseModel):
    gesamt: int
    wirken: int


class SonnenbahnSaison(BaseModel):
    monat: int
    stunden: int
    wirkt: bool


class SonnenbahnHeuteStunde(BaseModel):
    """Stufe und Faktor, mit denen der Prognose-Kanon den Slot ``stunde`` (Energie von ``von`` bis ``bis`` Uhr) gerechnet
    hat (``KanonTag.korrektur_je_slot``); ``faktor_kaskade`` = Faktor der Kaskade (gleich ``faktor``, außer die
    Korrektur ist ausgesetzt). Ort = Sonnenstand in der Slot-Mitte, wie der Lookup ihn nimmt."""
    stunde: int
    von: int
    bis: int
    az: float
    hoehe: float
    faktor: float
    faktor_kaskade: float
    stufe: str
    klasse: Optional[str] = None
    anzahl: Optional[int] = None
    an_grenze: Optional[str] = None


class SonnenbahnStufe(BaseModel):
    stufe: str
    stunden: int


class SonnenbahnPvFlaeche(BaseModel):
    kwp: float
    neigung: float
    typ: str


class SonnenbahnPv(BaseModel):
    az: float
    richtung: str
    flaechen: list[SonnenbahnPvFlaeche]


class SonnenbahnResponse(BaseModel):
    """Antwort von ``GET /api/korrekturprofil/{anlage_id}/sonnenbahn`` — gerechnet in
    ``services/korrekturprofil_sonnenbahn.py``; der Client skaliert nur. Ohne Koordinaten nur ``hat_koordinaten``."""
    anlage_id: int
    hat_koordinaten: bool
    datum: Optional[str] = None
    achse: Optional[SonnenbahnAchse] = None
    bahnen: list[SonnenbahnBahn] = []
    winter_nahe_heute: bool = False
    sonne_jetzt: Optional[SonnenbahnSonne] = None
    horizont: Optional[SonnenbahnHorizont] = None
    felder: dict[str, list[SonnenbahnFeld]] = {}
    felder_zaehlung: dict[str, SonnenbahnZaehlung] = {}
    felder_tage: Optional[int] = None
    saison: list[SonnenbahnSaison] = []
    heute_stunden: list[SonnenbahnHeuteStunde] = []
    stufen_zaehlung: list[SonnenbahnStufe] = []
    prognose_heute: bool = False
    korrektur_ausgesetzt: bool = False
    pv: list[SonnenbahnPv] = []
    ausrichtung_fehlt: bool = False
    grenzen: dict[str, float] = {}
    schwellen: dict[str, int] = {}


@router.get(
    "/{anlage_id}/sonnenbahn",
    response_model=SonnenbahnResponse,
)
async def sonnenbahn_endpoint(
    anlage_id: int,
    db: AsyncSession = Depends(get_db),
) -> SonnenbahnResponse:
    """Sonnenbahn, Horizontprofil, Felder des Korrekturprofils und je Stunde von heute Stufe und Faktor des Kanons.

    Lesend; Bau in ``services/korrekturprofil_sonnenbahn.py`` (BERECHNUNGEN §4.1j).
    """
    from backend.services.korrekturprofil_sonnenbahn import sonnenbahn_der_anlage

    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")
    return SonnenbahnResponse(anlage_id=anlage_id, **await sonnenbahn_der_anlage(db, anlage))
