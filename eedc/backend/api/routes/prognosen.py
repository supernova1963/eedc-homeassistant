"""
Prognosen-Vergleich API Routes — OpenMeteo + Solcast + IST.

Ausgelagert aus aussichten.py (Router-Split).
Evaluierungs-Cockpit für PV-Prognosen.

GET /api/aussichten/prognosen/{anlage_id}
GET /api/aussichten/prognosen/{anlage_id}/genauigkeit
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, date, timedelta
from typing import Literal, Optional, List
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from backend.core.exceptions import bad_request, not_found
from backend.core.berechnungen.anlagen_kwp import anlagen_kwp
from backend.api.deps import get_db
from backend.services.energie_profil.kanal_stunden import pv_ist_je_tag, verworfen_der_tage
from backend.services.energie_profil.pv_ist_heute import PvIstHeute, pv_ist_heute
from backend.core.berechnungen.prognose_genauigkeit import (
    mae_prozent,
    mbe_prozent,
    relativer_tagesfehler_prozent,
)
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.services.prognose_auswahl import lade_aktive_prognose
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.services.wetter.open_meteo import fetch_open_meteo_forecast
from backend.services.wetter.utils import wetter_symbol_aus_tag
from backend.services.wetter.models import WETTER_MODELLE
from backend.services.prognose_service import berechne_pv_ertrag_tag
from backend.services.solcast_service import get_solcast_forecast, get_solcast_status
from backend.services.solar_forecast_service import _solar_noon_hour
from backend.services.prognose_kanon import kanon_tagesprognose, pv_invs_im_horizont
from backend.api.routes.live_wetter import _get_lernfaktor_detail
from backend.services.pv_orientation import resolve_system_losses
from backend.services.prognose_adapter import (
    StundenProfil,
    sfml_profil,
    sfml_stundenprofil_aus_hours,
    sfml_stundenprofile_aus_forecast,
    solcast_profil,
)
from backend.services.prognose_router import resolve_prognose_quelle
from backend.services.prognose_genauigkeit_service import (
    ZEITPUNKT_STANDARD,
    Zeitpunkt,
    prognosen_zum_zeitpunkt,
)

logger = logging.getLogger(__name__)

# DEFAULT_SYSTEM_LOSSES: zentral in services/pv_orientation.py
# TEMP_COEFFICIENT: in den Prognose-Adapter (services/prognose_adapter) gewandert.

router = APIRouter()


# =============================================================================
# Schemas
# =============================================================================

class TagesPrognoseSchema(BaseModel):
    datum: str
    pv_prognose_kwh: float
    # eedc-Tageswert (Kanon) je Tag — Backend liefert ihn, damit das Frontend
    # KEIN client-seitiges `om × lernfaktor` mehr nachrechnet (Drift-Quelle).
    eedc_kwh: Optional[float] = None
    globalstrahlung_kwh_m2: Optional[float]
    sonnenstunden: Optional[float]
    temperatur_max_c: Optional[float]
    temperatur_min_c: Optional[float]
    niederschlag_mm: Optional[float]
    bewoelkung_prozent: Optional[int]
    wetter_symbol: str


class StundenProfilEintrag(BaseModel):
    stunde: int
    # kw=None → Datenlücke (z.B. IST-Stunde ohne gemappten Zähler, Issue #135)
    kw: Optional[float] = None
    p10_kw: Optional[float] = None
    p90_kw: Optional[float] = None


class SolcastTagSchema(BaseModel):
    datum: str
    kwh: float
    p10: float
    p90: float


class TageshaelfteSchema(BaseModel):
    """Vormittag/Nachmittag-Aufteilung — geschnitten am **Solar Noon**.

    ⛔ **Hier stand bis zum 27.08.2026 „0:00–12:59" bzw. „13:00–23:59" (N-331).**
    Das war schon beim Schreiben falsch: `_berechne_tageshaelfte` drei Zeilen
    weiter unten teilt an der **astronomischen Tagesmitte** (Equation of Time,
    je Tag und Längengrad), und zwar für alle vier Quellen. Der Kommentar hat
    achtzehn Tage später eine öffentliche Zusage an einen Melder getragen
    (#395 Punkt 3: „fester Schnitt um 13 Uhr … die Aufteilung, die auf deinem
    Bildschirm steht") — beide Hälften der Zusage waren dadurch falsch.

    *Ein Kommentar ist auch nur eine Behauptung; dieser stand direkt neben dem
    Code, der ihn widerlegt.*
    """
    vormittag_kwh: float = 0   # bis Solar Noon (proportional in der Grenzstunde)
    nachmittag_kwh: float = 0  # ab Solar Noon


class PrognosenVergleichResponse(BaseModel):
    """Response für den Prognosen-Vergleich-Tab."""
    # OpenMeteo roh (immer verfügbar)
    openmeteo_heute_kwh: Optional[float] = None
    openmeteo_morgen_kwh: Optional[float] = None
    openmeteo_uebermorgen_kwh: Optional[float] = None
    openmeteo_tage: List[TagesPrognoseSchema] = []
    # VM/NM pro Tag: [heute, morgen, übermorgen] — jeweils {vormittag_kwh, nachmittag_kwh}
    openmeteo_tageshaelften: List[Optional[TageshaelfteSchema]] = []

    # EEDC = OpenMeteo × Lernfaktor (kalibriert mit historischen IST-Daten)
    eedc_heute_kwh: Optional[float] = None
    eedc_morgen_kwh: Optional[float] = None
    eedc_uebermorgen_kwh: Optional[float] = None
    eedc_stundenprofil: List[StundenProfilEintrag] = []
    eedc_lernfaktor: Optional[float] = None  # z.B. 0.92 = Anlage liefert 8% weniger
    eedc_lernfaktor_stufe: Optional[str] = None  # z.B. "saisonal April (23 Tage)"
    # Doppel-Variante O1+O2 (Trim-Mean + Recency-Boost) — läuft parallel zu Diagnose-
    # Zwecken neben dem Legacy-Faktor. Live-Pfad nutzt nur eedc_lernfaktor.
    eedc_lernfaktor_o12: Optional[float] = None
    eedc_lernfaktor_o12_delta_pct: Optional[float] = None  # 100 * (O12 - Legacy) / Legacy
    # ── N-551: es gibt ZWEI Faktoren, je Basis einen ────────────────────────
    #: Worauf `eedc_lernfaktor` steht — heute immer die **rohe**, ungekappte
    #: Tagesprognose (`pv_prognose_kwh`, W1 aus N-547). Als Feld und nicht als
    #: Wissen des Lesers: ein Faktor ohne seine Basis ist nicht anwendbar.
    eedc_lernfaktor_basis: str = "roh"
    #: Tage, aus denen `eedc_lernfaktor` gelernt ist (die Zahl steht auch im
    #: Text von `eedc_lernfaktor_stufe`, dort aber nicht auswertbar).
    eedc_lernfaktor_tage: Optional[int] = None
    #: Derselbe Lernstoff auf der **gekappten** Basis (`lern_soll_kwh`) — den
    #: nimmt der Kanon-Fallback für die an der Wechselrichter-Grenze gekappten
    #: Slots. `None` an Anlagen ohne Kappung oder mit zu wenigen Tagen; dann
    #: rechnet der Fallback wie bisher mit dem Roh-Faktor.
    eedc_lernfaktor_gekappt: Optional[float] = None
    eedc_lernfaktor_gekappt_tage: Optional[int] = None
    eedc_prognose_basis: str = "eedc"  # "eedc" oder "solcast" (für EEDC-Diagnose)
    eedc_tageshaelften: List[Optional[TageshaelfteSchema]] = []

    # Solcast (wenn konfiguriert)
    solcast_verfuegbar: bool = False
    solcast_quelle: Optional[str] = None
    solcast_status: Optional[str] = None  # "ok", "nicht_konfiguriert", "tageslimit", "auth_fehler", "ha_nicht_erreichbar", "fehler"
    solcast_hinweis: Optional[str] = None  # Benutzerfreundliche Fehlerbeschreibung
    solcast_heute_kwh: Optional[float] = None
    solcast_p10_kwh: Optional[float] = None
    solcast_p90_kwh: Optional[float] = None
    solcast_morgen_kwh: Optional[float] = None
    solcast_morgen_p10_kwh: Optional[float] = None
    solcast_morgen_p90_kwh: Optional[float] = None
    solcast_uebermorgen_kwh: Optional[float] = None
    solcast_stundenprofil: List[StundenProfilEintrag] = []
    solcast_tage: List[SolcastTagSchema] = []
    solcast_tageshaelften: List[Optional[TageshaelfteSchema]] = []

    # SFML / Tom-HA (nur HA-Add-on, wenn als Quelle gewählt) — echtes
    # mehrtägiges Stundenprofil, KEIN Cross-Quellen-Ranking (#110 „A").
    sfml_verfuegbar: bool = False
    sfml_heute_kwh: Optional[float] = None
    sfml_morgen_kwh: Optional[float] = None
    sfml_uebermorgen_kwh: Optional[float] = None
    sfml_stundenprofil: List[StundenProfilEintrag] = []
    sfml_tageshaelften: List[Optional[TageshaelfteSchema]] = []

    # IST-Ertrag heute (aus TagesEnergieProfil)
    ist_heute_kwh: Optional[float] = None
    ist_stundenprofil: List[StundenProfilEintrag] = []
    ist_tageshaelfte: Optional[TageshaelfteSchema] = None
    # True wenn mindestens eine Stunde des Tages pv_kw=None hatte
    # (kein kumulativer Zähler gemappt — Issue #135)
    ist_unvollstaendig: bool = False

    # Verbleibend: Hochrechnung basierend auf IST + beste Prognose für Rest
    verbleibend_kwh: Optional[float] = None
    verbleibend_om_kwh: Optional[float] = None
    verbleibend_eedc_kwh: Optional[float] = None
    verbleibend_solcast_kwh: Optional[float] = None
    # Fehlte bis 2026-08-30, obwohl die Projektion darunter längst gerechnet
    # wurde (nur eben ausschließlich für die Gesamtspalte). Die Matrix zeigte
    # in der SFML-Spalte deshalb einen festen Gedankenstrich (Burkard #401).
    verbleibend_sfml_kwh: Optional[float] = None

    # OpenMeteo Stundenprofil (GTI-basiert, roh)
    openmeteo_stundenprofil: List[StundenProfilEintrag] = []

    # Meta
    solcast_letzter_abruf: Optional[str] = None
    openmeteo_modell: Optional[str] = None
    aktuelle_stunde: Optional[int] = None


class GenauigkeitsEintrag(BaseModel):
    datum: str
    openmeteo_kwh: Optional[float] = None
    eedc_kwh: Optional[float] = None
    solcast_kwh: Optional[float] = None
    # Wurde längst mitgeschrieben (`TagesZusammenfassung.sfml_prognose_kwh`),
    # aber nie ausgeliefert — die SFML-Spalte der Historie zeigte deshalb einen
    # festen Gedankenstrich (Burkard #401). ⛔ Die Ausreißer-Markierung darunter
    # bezieht SFML bewusst NICHT ein: das würde bestehende Markierungen
    # rückwirkend verschieben, und das ist eine eigene Entscheidung, keine
    # Nebenwirkung dieser Anzeige.
    sfml_kwh: Optional[float] = None
    ist_kwh: Optional[float] = None
    # Repräsentatives Tages-Wettersymbol (aus Stundenprofil aggregiert, #296 #2)
    wetter_symbol: Optional[str] = None
    temperatur_max_c: Optional[float] = None
    # Tag mit großer Abweichung (max |Prognose−IST| über alle Quellen > Schwelle).
    # Wird NIE still weggerechnet (#296 #9) — nur markiert; Ausschluss aus MAE/MBE
    # nur auf ausdrücklichen Wunsch (ausreisser_ausblenden=True).
    ist_ausreisser: bool = False


class AsymmetrieEintrag(BaseModel):
    """Asymmetrie-Diagnostik: über vs. unter IST getrennt aggregiert.

    Zeigt ob die Streuung symmetrisch (Rauschen) oder einseitig (systematische
    Über-/Unterschätzung in bestimmten Wettersituationen) ist.
    """
    over_count: int = 0
    over_avg_prozent: Optional[float] = None
    under_count: int = 0
    under_avg_prozent: Optional[float] = None


class GenauigkeitsResponse(BaseModel):
    """Response für Genauigkeits-Tracking.

    Werte sind pro Tag durch den IST-Wert normiert ((Prognose−IST)/IST·100),
    also streng genommen MAPE/MPE (Rainer-PN 2026-06-23). Feldnamen behalten
    aus Kompatibilität das `_mae_/_mbe_`-Schema; die UI labelt MAPE/MPE.

    MAPE = mittlerer absoluter prozentualer Fehler (mit abs()) — Streuung
    MPE  = mittlerer prozentualer Fehler (ohne abs(), vorzeichenbehaftet) — systematischer Bias
    Asymmetrie = MPE aufgeteilt in „darüber" / „darunter" (Rainer-Mockup #151)
    Alle Werte in Prozent vom IST.
    """
    tage: List[GenauigkeitsEintrag] = []
    openmeteo_mae_prozent: Optional[float] = None
    openmeteo_mbe_prozent: Optional[float] = None
    openmeteo_asymmetrie: Optional[AsymmetrieEintrag] = None
    eedc_mae_prozent: Optional[float] = None
    eedc_mbe_prozent: Optional[float] = None
    eedc_asymmetrie: Optional[AsymmetrieEintrag] = None
    solcast_mae_prozent: Optional[float] = None
    solcast_mbe_prozent: Optional[float] = None
    solcast_asymmetrie: Optional[AsymmetrieEintrag] = None
    anzahl_tage: int = 0
    # Anzahl als Ausreißer markierter Tage (>Schwelle Abweichung), #296 #9
    anzahl_ausreisser: int = 0
    # Schwelle in % (für UI-Text)
    ausreisser_schwelle_prozent: float = 50.0
    #: N-782: welcher Prognosestand je Quelle in `tage` und den Kennzahlen steht —
    #: ``day_ahead`` (gespeicherte Stundenprofile), ``mittag`` (Stand ab 12:00, Päckchen CC) oder ``abend``
    #: (eingefrorene Abendstände).
    zeitpunkt: Zeitpunkt = ZEITPUNKT_STANDARD
    #: Päckchen CC (Quellen-Empfehlung): die Quelle mit der kleinsten MAE zu diesem Zeitpunkt unter denen mit mindestens
    #: 14 Tagen Werten (eedc, OpenMeteo, Solcast — SFML nicht, Tom-HA-Regel); ``None`` bei zu wenig Tagen.
    beste_quelle: Optional[Literal["eedc", "openmeteo", "solcast"]] = None
    beste_quelle_mae_prozent: Optional[float] = None
    #: Päckchen CC: die in der Anlage gewählte Prognosequelle (``eedc``/``solcast``/``sfml``, Einstellung) — für den Satz
    #: «kann als Quelle gewählt werden».
    prognose_quelle: Optional[str] = None
    #: Päckchen CC: Wächter «Korrektur nur, wenn sie hilft» — ``{ausgesetzt, mae_kaskade_prozent, mae_roh_prozent, tage}``.
    korrektur_status: Optional[dict] = None


# =============================================================================
# Helpers
# =============================================================================

def _berechne_tageshaelfte(
    stundenprofil: List[StundenProfilEintrag],
    solar_noon: float,
) -> TageshaelfteSchema:
    """Splittet Stundenprofil an Solar Noon proportional (Backward-Slot-Konvention).

    Slot ``stunde=h`` repräsentiert die Produktion im Intervall ``[h-1, h]``:
    - Liegt das Intervall komplett vor Solar Noon → VM
    - Liegt es komplett dahinter → NM
    - Enthält es Solar Noon → proportional aufteilen (frac_vm = noon - (h-1))

    NULL-Stunden (z.B. IST-Lücken ohne Zähler, Issue #135) werden übersprungen.
    """
    vm = 0.0
    nm = 0.0
    for s in stundenprofil:
        if s.kw is None:
            continue
        slot_start = s.stunde - 1
        slot_end = s.stunde
        if slot_end <= solar_noon:
            vm += s.kw
        elif slot_start >= solar_noon:
            nm += s.kw
        else:
            frac_vm = max(0.0, min(1.0, solar_noon - slot_start))
            vm += s.kw * frac_vm
            nm += s.kw * (1 - frac_vm)
    return TageshaelfteSchema(
        vormittag_kwh=round(vm, 1),
        nachmittag_kwh=round(nm, 1),
    )


# Horizont dieses Vergleichs — EINE Zahl für den Wetterabruf, die
# Bestandssperre und die kWp je Tag (N-317). Standen die getrennt, konnte die
# Sperre einen anderen Zeitraum prüfen als der Abruf liefert.
VERGLEICH_TAGE = 14


async def _lade_anlage_mit_pv(
    db: AsyncSession, anlage_id: int, von: date, bis: date,
):
    """Lädt Anlage + die PV-Erzeuger, die im Horizont [von, bis] aktiv sind.

    Gibt die **Investitionen** zurück, nicht EINE kWp-Zahl (N-317). Welche kWp
    gilt, hängt am Prognosetag und nicht am heutigen Bestand: ein am Tag +5
    stillgelegtes Modul zählt ab Tag +5 nicht mehr, ein erst am Tag +7
    angeschafftes vorher nicht. Genau diese Frage beantwortet
    ``anlagen_kwp(invs, tag, …)`` je Tag — derselbe SoT, den der Kanon seit N31
    fährt (``prognose_kanon._tages_gewichte``). Vorher stand hier eine Kopfzahl
    aus ``aktiv_jetzt()`` für **alle** 14 Tage; da Tag 0–3 vom Kanon
    überschrieben werden, trug dieselbe Antwort zwei verschiedene
    Bestandsbasen. ⚠ ``aktiv_jetzt()`` prüft die Anschaffungs-Untergrenze
    ohnehin nicht (``investition_filter.py``) — ein erst nächste Woche
    angeschafftes Modul zählte damit ab heute mit.

    Die Obermenge holt ``prognose_kanon.pv_invs_im_horizont`` — **derselbe**
    Loader, den der Kanon benutzt, statt einer zweiten Query mit eigener
    Handschrift daneben. Genau die Doppelung war der Fund; sie hier zu
    wiederholen hieße, ihn eine Ebene tiefer neu zu bauen.
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")
    if not anlage.latitude or not anlage.longitude:
        raise bad_request("Anlage hat keine Koordinaten")

    return anlage, await pv_invs_im_horizont(db, anlage, von, bis)


def _kwp_am_tag(anlage: Anlage, pv_invs: list[Investition], tag: date) -> float:
    """Σ kWp der an ``tag`` aktiven Erzeuger — der Multiplikator des Ertrags.

    Über den SoT ``anlagen_kwp`` (ADR-001, ``core/berechnungen/``) statt über
    eine eigene Summe: er trägt den Typ-Dispatcher (ADR-002/P3-a — die kWp kann
    in der Spalte ODER im ``parameter``-JSON stehen, #229-Klasse), die
    BKW-Abtretung an Modul-Kinder (N-266, sonst zählt dieselbe kWp zweimal) und
    den Fallback auf den gepflegten ``Anlage.leistung_kwp`` für Bestände ganz
    ohne Erzeuger-Investitionen. ``mit_bkw=True``, weil der Zähler dieser Seite
    die Erzeugung der **ganzen** Anlage ist.
    """
    return anlagen_kwp(
        pv_invs, tag, mit_bkw=True, referenzwert=anlage.leistung_kwp,
    )


# =============================================================================
# Endpoints
# =============================================================================

def _eintraege_zu_array(eintraege: list[StundenProfilEintrag]) -> list[float]:
    """Variabel langes Stundenprofil → 24-Slot-kW-Array (fehlende Slots = 0).

    NULL-Slots (IST-Lücken ohne Zähler, Issue #135) zählen als 0.
    """
    arr = [0.0] * 24
    for s in eintraege:
        if s.kw is not None and 0 <= s.stunde < 24:
            arr[s.stunde] = s.kw
    return arr


def _tagesprojektion(
    ist_kwh: float,
    stunden_kw: Optional[list[float]],
    bis_slot: Optional[int],
) -> Optional[float]:
    """Tagesprojektion = IST bis zur Messgrenze + Σ Prognose-Slots **nach** der Messgrenze (N-835).

    Einheitliches „Verbleibend"-Verfahren für alle Quellen-Spalten (#296); ``bis_slot`` ist die Messgrenze des IST
    (Backward-Index, ``messgrenze_slot``), nicht die Uhr — die Stunde(n) zwischen letzter Messstunde und jetzt tragen die
    Prognose der Quelle statt herauszufallen. Ohne Messung (``bis_slot is None``) zählt das ganze Profil. Formel im Layer
    (``core/berechnungen/prognose_nachfuehrung.heute_nachgefuehrt_kwh``, ohne Nachführ-Faktor). Gibt ``None`` zurück,
    wenn die Quelle kein Stundenprofil hat.
    """
    from backend.core.berechnungen.prognose_nachfuehrung import heute_nachgefuehrt_kwh

    if not stunden_kw:
        return None
    return heute_nachgefuehrt_kwh(ist_kwh, stunden_kw[:24], bis_slot)


def _profil_zu_eintraegen(p: StundenProfil) -> list[StundenProfilEintrag]:
    """Kanonisches ``StundenProfil`` (Adapter-Layer) → API-Schema-Liste.

    Gibt nur die ``present_stunden`` aus (in deren Reihenfolge) — so bleibt die
    variabel lange Ausgabe des Vergleich-Tabs erhalten (IST: nur abgelaufene
    Stunden; OpenMeteo: nur Indizes mit GTI-Wert). p10/p90 nur, wenn die Quelle
    ein Band trägt (Solcast).
    """
    return [
        StundenProfilEintrag(
            stunde=h,
            kw=p.slots_kw[h],
            p10_kw=p.p10_kw[h] if p.p10_kw is not None else None,
            p90_kw=p.p90_kw[h] if p.p90_kw is not None else None,
        )
        for h in p.present_stunden
    ]


@router.get("/prognose-quellen/status")
async def get_prognose_quellen_status():
    """Was die Auto-Erkennung für SFML und Solcast je Rolle findet.

    ⚑ Der Pfad heißt bewusst NICHT ``/prognosen/…`` — darunter liegt
    ``/prognosen/{anlage_id}``, und FastAPI würde ein Wort dahinter als
    Anlagen-ID lesen. Ein eigener Zweig ist billiger als eine Reihenfolge-Wette.

    Anlagenunabhängig: die Erkennung fragt die HA-Instanz, nicht die Anlage.
    """
    from backend.services.prognose_discovery import discovery_status
    return {i: await discovery_status(i) for i in ("sfml", "solcast")}


# ── Zwischenstände der Vergleichs-Route (RF-28) ──────────────────────────────
# Je Spalte EIN Ergebnis-Objekt, gebaut von genau einer Phase. Die Feldnamen
# sind die lokalen Namen, die bis RF-28 im Rumpf von `get_prognosen_vergleich`
# standen — `_antwort` liest sie Feld für Feld in der Reihenfolge der Response.


@dataclass
class _KanonSpalten:
    """OpenMeteo- und eedc-Spalte nach dem Prognose-Kanon (`_kanon_spalten`)."""
    lf_result: object
    lernfaktor: Optional[float]
    openmeteo_heute_kwh: Optional[float]
    openmeteo_morgen_kwh: Optional[float]
    openmeteo_uebermorgen_kwh: Optional[float]
    openmeteo_stundenprofil: list
    openmeteo_tagesprofile: list
    eedc_heute_kwh: Optional[float]
    eedc_morgen_kwh: Optional[float]
    eedc_uebermorgen_kwh: Optional[float]
    eedc_stundenprofil: list
    eedc_tagesprofile: list


@dataclass
class _SfmlSpalte:
    """SFML-Spalte (`_sfml_spalte`) — Tagesprofile als kWh-Slots und als Schema-Einträge."""
    sfml_tagesprofile: list
    sfml_heute_kwh: Optional[float]
    sfml_morgen_kwh: Optional[float]
    sfml_uebermorgen_kwh: Optional[float]
    sfml_verfuegbar: bool
    sfml_tagesprofile_eintraege: list
    sfml_stundenprofil: list


@dataclass
class _IstHeute:
    """IST-Ertrag heute (`_ist_heute`)."""
    ist_p: StundenProfil
    ist_stundenprofil: list
    ist_heute_kwh: float
    ist_unvollstaendig: bool
    #: N-835: Messgrenze des IST (höchster Slot mit Messwert, Backward-Index) — ``None`` ohne Messung.
    ist_bis_slot: Optional[int] = None


@dataclass
class _Verbleibend:
    """Tagesprojektionen je Quelle und die Gesamtspalte (`_verbleibend`)."""
    verbleibend_kwh: Optional[float]
    verbleibend_om_kwh: Optional[float]
    verbleibend_eedc_kwh: Optional[float]
    verbleibend_solcast_kwh: Optional[float]
    verbleibend_sfml_kwh: Optional[float]


@dataclass
class _SolcastSpalte:
    """Solcast-Spalte ohne die Tageshälften (`_solcast_aufbereiten`)."""
    solcast_stundenprofil: list
    solcast_tage: list
    solcast_morgen_p10: Optional[float]
    solcast_morgen_p90: Optional[float]
    solcast_uebermorgen_kwh: Optional[float]


@dataclass
class _Tageshaelften:
    """Vormittag/Nachmittag je Quelle und Tag (`_tageshaelften`)."""
    om_ths: list
    eedc_ths: list
    sfml_ths: list
    sc_ths: list
    ist_th: Optional[TageshaelfteSchema]


@router.get("/prognosen/{anlage_id}", response_model=PrognosenVergleichResponse)
async def get_prognosen_vergleich(
    anlage_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Prognosen-Vergleich: OpenMeteo + Solcast + IST.

    Evaluierungs-Cockpit mit Vormittag/Nachmittag-Split.
    Ziel: Optimales Zusammenspiel beider Quellen erarbeiten.
    """
    # RF-28 (Serie „Funktion vor Datei"): Orchestrator. Kopf, Bestandssperre und
    # Solcast-Status stehen hier; jede Spalte rechnet eine Phase darunter, in der
    # Reihenfolge, in der sie vorher im Rumpf stand (Abrufe, SQL und Log behalten
    # damit ihre Folge). Der Docstring oben ist die OpenAPI-Beschreibung — bleibt.
    now = datetime.now(ZoneInfo("Europe/Berlin"))
    heute = date.today()
    horizont = [heute + timedelta(days=o) for o in range(VERGLEICH_TAGE)]
    anlage, pv_invs = await _lade_anlage_mit_pv(
        db, anlage_id, horizont[0], horizont[-1],
    )

    # N-317: Die Sperre fragt den ganzen Horizont ab, nicht nur heute. Eine
    # Anlage, deren erstes Modul in drei Tagen anläuft, HAT eine Prognose — sie
    # beginnt nur später. Mit der früheren Kopfzahl („heute") hätte sie hier
    # HTTP 400 bekommen.
    if max((_kwp_am_tag(anlage, pv_invs, t) for t in horizont), default=0.0) <= 0:
        raise bad_request("Keine PV-Leistung konfiguriert")

    # Systemverluste aus PVGIS
    pvgis = await lade_aktive_prognose(db, anlage_id)
    system_losses = resolve_system_losses(pvgis)

    # Wettermodell (nur noch für die 14-Tage-Wettertabelle unten). Die
    # Orientierung der Anlage wird hier bewusst NICHT mehr abgeleitet: bis
    # v4.0.0 stand hier ein „Haupt"-Neigung/-Azimut aus dem ERSTEN PV-Modul
    # (mit Defaults 35°/Süd) für einen eigenen GTI-Abruf — siehe die
    # Roh-Kurve weiter unten (R21-1).
    wetter_modell = anlage.wetter_modell or "auto"

    wetter, solcast, ist_rows = await _parallele_abrufe(db, anlage, anlage_id, heute, wetter_modell)
    openmeteo_tage, openmeteo_heute_kwh, openmeteo_morgen_kwh, openmeteo_uebermorgen_kwh = (
        _openmeteo_tageswerte(wetter, anlage, pv_invs, system_losses)
    )
    kanon = await _kanon_spalten(
        db, anlage, anlage_id, heute, openmeteo_tage,
        openmeteo_heute_kwh, openmeteo_morgen_kwh, openmeteo_uebermorgen_kwh,
    )

    # ── SFML / Tom-HA: echtes mehrtägiges Stundenprofil (wenn als Quelle gewählt) ──
    # Einzelquellen-Treue (#110 „A"): bei gewählter SFML-Quelle SFMLs eigene
    # Kurvenform (evcc `forecast`, 3 Tage stündlich) statt GTI-Schmier. Nur
    # HA-Add-on; KEIN Cross-Quellen-Genauigkeits-Ranking.
    pq = resolve_prognose_quelle(anlage)
    sfml = await _sfml_spalte(pq, heute)

    ist = await _ist_heute(db, anlage_id, heute, now, ist_rows.zeilen, tagessumme_kwh=ist_rows.summe_kwh)

    aktuelle_stunde = now.hour
    verbleibend = _verbleibend(pq, ist.ist_heute_kwh, ist.ist_bis_slot, kanon, solcast, sfml)
    sc = _solcast_aufbereiten(solcast, heute)
    haelften = _tageshaelften(anlage, heute, kanon, sfml, sc.solcast_stundenprofil, solcast, ist.ist_stundenprofil)

    # ── Solcast-Status ermitteln ──
    sc_status, sc_hinweis = get_solcast_status(anlage)
    # Wenn Solcast Daten da sind, ist der Status immer "ok"
    if solcast is not None:
        sc_status = "ok"
        sc_hinweis = ""

    return _antwort(
        openmeteo_tage, kanon, sfml, ist, verbleibend, sc, haelften,
        solcast, sc_status, sc_hinweis, wetter_modell, aktuelle_stunde,
    )


async def _fetch_wetter_mit_fallback(anlage, model_name, max_days):
    """Primary-Modell + best_match Fallback parallel abrufen und mergen."""
    primary, fallback = await asyncio.gather(
        fetch_open_meteo_forecast(
            latitude=anlage.latitude, longitude=anlage.longitude,
            days=max_days, skip_jitter=True, model=model_name,
        ),
        fetch_open_meteo_forecast(
            latitude=anlage.latitude, longitude=anlage.longitude,
            days=VERGLEICH_TAGE, skip_jitter=True, model=None,
        ),
    )
    if not primary and not fallback:
        return None
    if not primary:
        return fallback
    if not fallback:
        return primary
    # Beide verfügbar → Primary-Tage haben Vorrang, Fallback füllt auf
    primary_dates = {t["datum"] for t in primary.get("tage", [])}
    merged_tage = list(primary.get("tage", []))
    merged_tage.extend(t for t in fallback.get("tage", []) if t["datum"] not in primary_dates)
    merged_tage.sort(key=lambda t: t["datum"])
    return {**primary, "tage": merged_tage}


async def _parallele_abrufe(db: AsyncSession, anlage: Anlage, anlage_id: int, heute: date, wetter_modell: str):
    """Wetter (mit Modell-Kaskade), Solcast und die IST-Stunden von heute — parallel.

    Ein fehlgeschlagener Abruf wird geloggt und als ``None`` (IST: leere Liste)
    weitergereicht; der Endpoint liefert, was verfügbar ist.
    """
    model_name, max_days = WETTER_MODELLE.get(wetter_modell, (None, 16))

    # ── Wetter-Abruf: Kaskade bei Modellen mit kurzem Horizont (z.B. icon_d2 = 2 Tage) ──
    needs_fallback = wetter_modell != "auto" and VERGLEICH_TAGE > max_days

    # ── Parallele Datenabrufe (return_exceptions: ein API-Timeout crasht nicht alles) ──
    wetter, solcast, ist_rows = await asyncio.gather(
        _fetch_wetter_mit_fallback(anlage, model_name, max_days) if needs_fallback else fetch_open_meteo_forecast(
            latitude=anlage.latitude, longitude=anlage.longitude,
            days=VERGLEICH_TAGE, skip_jitter=True, model=model_name,
        ),
        get_solcast_forecast(anlage),
        # HA-Bauform S5 (S5-R1): die IST-Stunden von heute aus `stunden_der_tage` (an einem Kanal-Tag die Mischzeilen);
        # N-852: über `pv_ist_heute` ohne sonstige Erzeuger — dieselbe Stelle wie die Nachführung des Kanons.
        pv_ist_heute(db, anlage_id, heute),
        return_exceptions=True,
    )
    # Exceptions → None/leeres Ergebnis (Endpoint liefert was verfügbar ist)
    if isinstance(wetter, BaseException):
        logger.warning(f"OpenMeteo Forecast fehlgeschlagen: {wetter}")
        wetter = None
    if isinstance(solcast, BaseException):
        logger.warning(f"Solcast Forecast fehlgeschlagen: {solcast}")
        solcast = None
    if isinstance(ist_rows, BaseException):
        logger.warning(f"IST-Daten Abfrage fehlgeschlagen: {ist_rows}")
        ist_rows = None
    ist_rows = ist_rows if ist_rows is not None else PvIstHeute(heute)
    return wetter, solcast, ist_rows


def _openmeteo_tageswerte(wetter, anlage: Anlage, pv_invs: list[Investition], system_losses):
    """OpenMeteo-Tageswerte der Wettertabelle und die drei Kopfzahlen — vor der Kanon-Übernahme."""
    # ── OpenMeteo Tageswerte ──
    openmeteo_tage = []
    if wetter:
        for tag in wetter["tage"]:
            # N-317: die kWp DIESES Tages, nicht die von heute. Tag 0–3 werden
            # weiter unten ohnehin vom Kanon überschrieben, der seit N31 genau
            # so rechnet — vorher trug dieselbe Antwort ab Tag 4 eine andere
            # Bestandsbasis als davor.
            pv_kwh = berechne_pv_ertrag_tag(
                globalstrahlung_kwh_m2=tag["globalstrahlung_kwh_m2"],
                anlagenleistung_kwp=_kwp_am_tag(
                    anlage, pv_invs, date.fromisoformat(tag["datum"]),
                ),
                temperatur_max_c=tag["temperatur_max_c"],
                system_losses=system_losses,
            )
            openmeteo_tage.append(TagesPrognoseSchema(
                datum=tag["datum"], pv_prognose_kwh=pv_kwh,
                globalstrahlung_kwh_m2=tag["globalstrahlung_kwh_m2"],
                sonnenstunden=tag["sonnenstunden"],
                temperatur_max_c=tag["temperatur_max_c"],
                temperatur_min_c=tag["temperatur_min_c"],
                niederschlag_mm=tag["niederschlag_mm"],
                bewoelkung_prozent=tag["bewoelkung_prozent"],
                wetter_symbol=wetter_symbol_aus_tag(
                    tag["wetter_code"],
                    tag.get("bewoelkung_prozent"),
                    tag.get("niederschlag_mm"),
                ),
            ))

    openmeteo_heute_kwh = openmeteo_tage[0].pv_prognose_kwh if len(openmeteo_tage) >= 1 else None
    openmeteo_morgen_kwh = openmeteo_tage[1].pv_prognose_kwh if len(openmeteo_tage) >= 2 else None
    openmeteo_uebermorgen_kwh = openmeteo_tage[2].pv_prognose_kwh if len(openmeteo_tage) >= 3 else None
    return openmeteo_tage, openmeteo_heute_kwh, openmeteo_morgen_kwh, openmeteo_uebermorgen_kwh


async def _kanon_spalten(
    db: AsyncSession, anlage: Anlage, anlage_id: int, heute: date, openmeteo_tage: list,
    openmeteo_heute_kwh: Optional[float], openmeteo_morgen_kwh: Optional[float],
    openmeteo_uebermorgen_kwh: Optional[float],
) -> _KanonSpalten:
    """eedc- und OpenMeteo-Spalte aus dem Prognose-Kanon; ohne Kanon der Skalar-Fallback.

    Hängt je Tag den Kanon-Wert in ``openmeteo_tage`` ein (**dieselben**
    Schema-Objekte, in place) und überschreibt die drei OM-Kopfzahlen, wenn der
    Kanon den Tag kennt.
    """
    # ── OpenMeteo-Roh-Stundenprofile (3 Tage) — Quelle: Prognose-Kanon ──
    # Gefüllt wird unten aus `kanon_prog.tage[i].om_stundenprofil_kwh` (Slot-
    # Summe des Multi-String-Fan-outs), NICHT aus einem eigenen GTI-Abruf.
    # Bis v4.0.0 holte diese Kurve OpenMeteo selbst: EIN Abruf mit der
    # Orientierung des ERSTEN PV-Moduls (Defaults 35°/Süd) und der Gesamt-kWp
    # der Anlage. Bei mehreren Ausrichtungen zeigte sie damit weder die Anlage
    # noch die eigene Tagessumme — der OM-Tageswert derselben Spalte kommt
    # längst aus dem Kanon (Rainer-PN 89608, R21-1). Jetzt gilt per
    # Konstruktion: Σ Kurve == OM-Tageswert == `kanon.om_kwh`.
    # Slot-Raster bleibt Backward (#144/#297) — der Kanon füllt
    # `om_stundenprofil_kwh` aus `SolarPrognoseTag.stunden_kw`, das dieselbe
    # `openmeteo_preceding_hour_slot`-Zuordnung nutzt; Stunden-kWh == Ø-kW,
    # also passt es unverändert in das kW-Feld des Vergleichs (wie die
    # eedc-Kurve, die schon so gebaut wird).
    openmeteo_stundenprofil = []  # Heute (erste 24h)
    openmeteo_tagesprofile: list[list[StundenProfilEintrag]] = [[], [], []]  # [heute, morgen, übermorgen]

    # ── EEDC = OpenMeteo × Korrekturprofil-Kaskade — gemeinsamer Pfad mit dem
    # HA-Export #150 (`eedc_prognose_service`): Vergleichs-Spalte „eedc" und
    # Export-Sensoren zeigen per Konstruktion denselben Tageswert (Tageswert =
    # Σ korrigierte Stunden-Slots). EEDC nutzt immer OpenMeteo als Basis —
    # Solcast/SFML sind eigene Quellen. Das Lernfaktor-Detail bleibt als
    # Anzeige/Diagnose (eedc_lernfaktor*-Felder) UND als Fallback-Pfad.
    lf_result = await _get_lernfaktor_detail(anlage_id, db, quelle="openmeteo")
    lernfaktor = lf_result.faktor
    eedc_stundenprofil = []
    eedc_tagesprofile: list[list[StundenProfilEintrag]] = [[], [], []]
    eedc_heute_kwh = None
    eedc_morgen_kwh = None
    eedc_uebermorgen_kwh = None
    # Prognose-Kanon: eedc UND OpenMeteo-Spalte aus DEMSELBEN Multi-String-
    # Fan-out — die OM-Spalte ist damit garantiert die Basis der eedc-Spalte
    # (Symmetrie-Test "OM == OM-Basis"), und eedc hier == Live/MQTT/Export.
    kanon_prog = None
    try:
        # days=4: heute/morgen/übermorgen werden hier gelesen, der HA-Export
        # rechnet denselben Horizont. Der OpenMeteo-Snapshot ist seit E15/A29
        # ohnehin für alle Horizonte derselbe (`cache.snapshot_days`).
        kanon_prog = await kanon_tagesprognose(db, anlage, days=4, skip_jitter=True)
    except Exception as e:
        logger.warning(f"eedc-Kaskaden-Prognose fehlgeschlagen: {e}")
    if kanon_prog:
        kanon_by_datum, eedc_tagessummen = _kanon_tage(kanon_prog, eedc_tagesprofile, openmeteo_tagesprofile)
        eedc_stundenprofil = eedc_tagesprofile[0]
        openmeteo_stundenprofil = openmeteo_tagesprofile[0]
        eedc_heute_kwh, eedc_morgen_kwh, eedc_uebermorgen_kwh = eedc_tagessummen

        # OM-Spalte (Headline + 7-Tage-Tabelle) = kanon-OM, damit sie die Basis
        # der eedc-Spalte ist. Per-Tag eedc in openmeteo_tage einhängen, damit
        # das Frontend KEIN client-seitiges `om × lernfaktor` mehr nachrechnet.
        if kanon_by_datum.get((heute).isoformat()) is not None:
            openmeteo_heute_kwh = kanon_by_datum[heute.isoformat()].om_kwh
        if kanon_by_datum.get((heute + timedelta(days=1)).isoformat()) is not None:
            openmeteo_morgen_kwh = kanon_by_datum[(heute + timedelta(days=1)).isoformat()].om_kwh
        if kanon_by_datum.get((heute + timedelta(days=2)).isoformat()) is not None:
            openmeteo_uebermorgen_kwh = kanon_by_datum[(heute + timedelta(days=2)).isoformat()].om_kwh
        for ot in openmeteo_tage:
            kt = kanon_by_datum.get(ot.datum)
            if kt is not None:
                if kt.om_kwh is not None:
                    ot.pv_prognose_kwh = kt.om_kwh
                ot.eedc_kwh = kt.eedc_kwh
            elif lernfaktor is not None and ot.pv_prognose_kwh is not None:
                # Tage jenseits des Kanon-Horizonts (Tag 4–6): Skalar-Fallback.
                ot.eedc_kwh = round(ot.pv_prognose_kwh * lernfaktor, 1)
    elif lernfaktor is not None:
        # Fallback: der OpenMeteo-Solar-Abruf des Kanons ist ausgefallen. Die
        # Tageswerte der Wettertabelle (`fetch_open_meteo_forecast`, eigener
        # Endpunkt) können trotzdem dastehen → eedc-Tageswerte per Skalar.
        # Stundenkurven gibt es in diesem Zustand für KEINE der beiden Spalten:
        # sie kämen sonst aus einem anderen Rechenweg als die Tageswerte
        # darüber (genau die Drift, die A11 beseitigt).
        eedc_heute_kwh = round(openmeteo_heute_kwh * lernfaktor, 1) if openmeteo_heute_kwh is not None else None
        eedc_morgen_kwh = round(openmeteo_morgen_kwh * lernfaktor, 1) if openmeteo_morgen_kwh is not None else None
        eedc_uebermorgen_kwh = round(openmeteo_uebermorgen_kwh * lernfaktor, 1) if openmeteo_uebermorgen_kwh is not None else None
    return _KanonSpalten(
        lf_result=lf_result,
        lernfaktor=lernfaktor,
        openmeteo_heute_kwh=openmeteo_heute_kwh,
        openmeteo_morgen_kwh=openmeteo_morgen_kwh,
        openmeteo_uebermorgen_kwh=openmeteo_uebermorgen_kwh,
        openmeteo_stundenprofil=openmeteo_stundenprofil,
        openmeteo_tagesprofile=openmeteo_tagesprofile,
        eedc_heute_kwh=eedc_heute_kwh,
        eedc_morgen_kwh=eedc_morgen_kwh,
        eedc_uebermorgen_kwh=eedc_uebermorgen_kwh,
        eedc_stundenprofil=eedc_stundenprofil,
        eedc_tagesprofile=eedc_tagesprofile,
    )


def _kanon_tage(kanon_prog, eedc_tagesprofile: list, openmeteo_tagesprofile: list):
    """Kanon-Tage nach Datum, eedc-Tagessummen [heute, morgen, übermorgen] und die
    Stundenkurven beider Spalten — die zwei Profil-Listen werden **in place**
    je Tag belegt (ein Tag ohne Kanon-Eintrag oder ohne Stundenbasis bleibt ``[]``)."""
    kanon_by_datum: dict[str, object] = {}
    for kt in kanon_prog.tage:
        if kt is not None:
            kanon_by_datum[kt.datum] = kt
    eedc_tagessummen: list[Optional[float]] = [None, None, None]
    for tag_idx in range(3):
        tag = kanon_prog.tage[tag_idx] if tag_idx < len(kanon_prog.tage) else None
        if tag is None:
            continue
        eedc_tagessummen[tag_idx] = tag.eedc_kwh
        if tag.profil is not None:
            eedc_tagesprofile[tag_idx] = [
                StundenProfilEintrag(
                    stunde=h, kw=tag.profil.stundenprofil_export_kwh[h]
                )
                for h in range(24)
            ]
        # OM-Roh-Kurve aus demselben Kanon-Tag (R21-1). `None` heißt: der
        # Kanon hatte für diesen Tag keine Stundenbasis (OpenMeteo-Schätz-
        # pfad ohne hourly) — dann bleibt die Kurve leer, statt hier einen
        # zweiten Rechenweg ins selbe Chart zu mischen.
        if tag.om_stundenprofil_kwh is not None:
            openmeteo_tagesprofile[tag_idx] = [
                StundenProfilEintrag(stunde=h, kw=tag.om_stundenprofil_kwh[h])
                for h in range(24)
            ]
    return kanon_by_datum, eedc_tagessummen


async def _sfml_discovery(pq, heute: date):
    """SFML-Werte und -Tagesprofile aus der HA-Discovery (nur bei gewählter SFML-Quelle).

    Bricht die Discovery mittendrin ab, bleibt stehen, was bis dahin gesetzt war
    — derselbe Stand, den der ``except`` vorher im Rumpf der Route hinterließ.
    """
    sfml_tagesprofile: list[list[float]] = [[], [], []]  # kWh-Slots je Tag (Backward)
    sfml_heute_kwh = None
    sfml_morgen_kwh = None
    sfml_uebermorgen_kwh = None
    if pq.ist_sfml:
        try:
            from backend.services.prognose_discovery import discover_prognose_sensoren
            sfml_disc = await discover_prognose_sensoren("sfml")
            if sfml_disc.gefunden:
                sfml_heute_kwh = sfml_disc.wert("heute_kwh")
                sfml_morgen_kwh = sfml_disc.wert("morgen_kwh")
                sfml_uebermorgen_kwh = sfml_disc.wert("uebermorgen_kwh")
                forecast_attr = sfml_disc.attribut("stundenprofil")
                if forecast_attr:
                    sfml_tagesprofile = sfml_stundenprofile_aus_forecast(forecast_attr, heute)
                else:
                    hours_attr = sfml_disc.attribut("heute_kwh")
                    if hours_attr:
                        sfml_tagesprofile = [sfml_stundenprofil_aus_hours(hours_attr), [], []]
        except Exception as e:
            logger.debug(f"SFML-Discovery (Prognosen-Tab) fehlgeschlagen: {e}")
    return sfml_tagesprofile, sfml_heute_kwh, sfml_morgen_kwh, sfml_uebermorgen_kwh


async def _sfml_spalte(pq, heute: date) -> _SfmlSpalte:
    """SFML-Spalte: Discovery, Tagessummen aus dem Profil, Schema-Einträge je Tag."""
    sfml_tagesprofile, sfml_heute_kwh, sfml_morgen_kwh, sfml_uebermorgen_kwh = await _sfml_discovery(pq, heute)
    sfml_verfuegbar = bool(sfml_tagesprofile and sfml_tagesprofile[0] and any(sfml_tagesprofile[0]))
    # Tagessummen aus dem Profil ableiten, wenn die State-Skalare fehlen.
    if sfml_verfuegbar and sfml_heute_kwh is None:
        sfml_heute_kwh = round(sum(sfml_tagesprofile[0]), 1)
    if sfml_morgen_kwh is None and len(sfml_tagesprofile) > 1 and any(sfml_tagesprofile[1] or []):
        sfml_morgen_kwh = round(sum(sfml_tagesprofile[1]), 1)
    if sfml_uebermorgen_kwh is None and len(sfml_tagesprofile) > 2 and any(sfml_tagesprofile[2] or []):
        sfml_uebermorgen_kwh = round(sum(sfml_tagesprofile[2]), 1)
    sfml_tagesprofile_eintraege = [
        _profil_zu_eintraegen(sfml_profil(tag, datum=heute + timedelta(days=i)))
        if (tag and any(tag)) else []
        for i, tag in enumerate(sfml_tagesprofile)
    ]
    sfml_stundenprofil = sfml_tagesprofile_eintraege[0] if sfml_tagesprofile_eintraege else []
    return _SfmlSpalte(
        sfml_tagesprofile=sfml_tagesprofile,
        sfml_heute_kwh=sfml_heute_kwh,
        sfml_morgen_kwh=sfml_morgen_kwh,
        sfml_uebermorgen_kwh=sfml_uebermorgen_kwh,
        sfml_verfuegbar=sfml_verfuegbar,
        sfml_tagesprofile_eintraege=sfml_tagesprofile_eintraege,
        sfml_stundenprofil=sfml_stundenprofil,
    )


async def _ist_heute(db: AsyncSession, anlage_id: int, heute: date, now: datetime, ist_rows,
                     tagessumme_kwh: Optional[float] = None) -> _IstHeute:
    """IST-Ertrag heute über den zentralen Adapter (samt verworfener PV der Tageszeile). ``ist_rows`` und
    ``tagessumme_kwh``: aus ``pv_ist_heute`` (N-852 — an einem Bestandstag mit sonstigem Erzeuger die Summe der PV-Zähler)."""
    # ── IST-Ertrag heute (zentraler Adapter) ──
    # Issue #135: pv_kw kann None sein (kein Zähler gemappt / Datenlücke). None-
    # Stunden fließen NICHT in die Summe ein und bleiben im Profil als Lücke
    # (kw=None). ⭐ Zählerlücken wie HA (§2): `unvollstaendig` nur noch bei einem
    # Mitternachtsbündel mit Energie oder `verworfen.pv` der heutigen
    # Tageszeile; eine gebündelte Stunde fällt aus dem Stundenvergleich, ihre
    # Energie zählt im IST. Logik in prognose_adapter.
    # HA-Bauform S5: die Regelmarke wie `tage-werte` (an einem Kanal-Tag ohne die Bilanz-Achsen).
    from backend.core.berechnungen.prognose_nachfuehrung import messgrenze_slot
    from backend.core.berechnungen.slot_konvention import ist_beginn_raster

    _kanal = [heute] if any(ist_beginn_raster(r) for r in ist_rows) else []
    # M-1 Hinweis H-1 (E-S5-2): ohne Marke `{}` wie vor S5 (die Lesestelle liefert nur Tage mit Marke).
    _tz_heute_verworfen = (await verworfen_der_tage(db, anlage_id, heute, heute, kanal=_kanal)).get(heute) or {}
    ist_p = PvIstHeute(heute, list(ist_rows), tagessumme_kwh).profil(verworfen=_tz_heute_verworfen)
    ist_stundenprofil = _profil_zu_eintraegen(ist_p)
    ist_heute_kwh = ist_p.tageswert_kwh  # roh/ungerundet — für verbleibend-Rechnung
    ist_unvollstaendig = ist_p.unvollstaendig
    return _IstHeute(
        ist_p=ist_p,
        ist_stundenprofil=ist_stundenprofil,
        ist_heute_kwh=ist_heute_kwh,
        ist_unvollstaendig=ist_unvollstaendig,
        ist_bis_slot=messgrenze_slot(ist_p.slots_kw, ist_p.buendel_stunden),
    )


def _verbleibend(
    pq, ist_heute_kwh: float, ist_bis_slot: Optional[int], kanon: _KanonSpalten, solcast, sfml: _SfmlSpalte,
) -> _Verbleibend:
    """Verbleibend je Quelle und für die Gesamtspalte (gewählte Quelle mit Fallback-Kaskade)."""
    # ── Verbleibend = Tagesprojektion (IST bisher + Reststunden der Quelle) ──
    # Einheitliches Verfahren für ALLE Spalten (#296 #3/#5/#6):
    #   • #6: nicht mehr „Tagesprognose − IST" je Quelle vs. „IST + Reststunden"
    #     gesamt, sondern durchgängig IST + Σ Reststunden-Slots der Quelle.
    #   • #3: die Gesamtspalte konsumiert die in den Einstellungen aktive Quelle
    #     (pq.quelle), nicht mehr hardcodiert Solcast→OpenMeteo.
    #   • #5: IST + Rest funktioniert auch bei ist_heute_kwh==0 (frühmorgens) —
    #     keine „—"-Lücke mehr in den Pro-Quellen-Spalten.
    #   • N-835: die Reststunden beginnen an der Messgrenze des IST, nicht an der Uhr.
    def _projektion(arr: Optional[list[float]]) -> Optional[float]:
        return _tagesprojektion(ist_heute_kwh, arr, ist_bis_slot)

    om_arr = _eintraege_zu_array(kanon.openmeteo_stundenprofil)
    eedc_arr = _eintraege_zu_array(kanon.eedc_stundenprofil)
    sc_arr = list(solcast.hourly_kw) if solcast else None
    sfml_arr = list(sfml.sfml_tagesprofile[0]) if sfml.sfml_verfuegbar else None

    verbleibend_om_kwh = _projektion(om_arr) if kanon.openmeteo_stundenprofil else None
    verbleibend_eedc_kwh = _projektion(eedc_arr) if kanon.eedc_stundenprofil else None
    verbleibend_solcast_kwh = _projektion(sc_arr)
    verbleibend_sfml_kwh = _projektion(sfml_arr)

    # Gesamtspalte: gewählte Quelle (#3) mit Fallback-Kaskade.
    if pq.ist_sfml and sfml_arr:
        verbleibend_kwh = _projektion(sfml_arr)
    elif pq.ist_solcast and verbleibend_solcast_kwh is not None:
        verbleibend_kwh = verbleibend_solcast_kwh
    elif pq.ist_eedc and verbleibend_eedc_kwh is not None:
        verbleibend_kwh = verbleibend_eedc_kwh
    else:
        # Fallback wenn die gewählte Quelle keine Daten hat: Solcast (feinste
        # Auflösung) → eedc → OpenMeteo.
        verbleibend_kwh = (
            verbleibend_solcast_kwh
            if verbleibend_solcast_kwh is not None
            else verbleibend_eedc_kwh
            if verbleibend_eedc_kwh is not None
            else verbleibend_om_kwh
        )
    return _Verbleibend(
        verbleibend_kwh=verbleibend_kwh,
        verbleibend_om_kwh=verbleibend_om_kwh,
        verbleibend_eedc_kwh=verbleibend_eedc_kwh,
        verbleibend_solcast_kwh=verbleibend_solcast_kwh,
        verbleibend_sfml_kwh=verbleibend_sfml_kwh,
    )


def _solcast_aufbereiten(solcast, heute: date) -> _SolcastSpalte:
    """Solcast-Spalte: Stundenprofil heute, Tagesliste, Perzentile morgen, Übermorgen."""
    # ── Solcast aufbereiten ──
    solcast_stundenprofil = []
    solcast_tage = []
    solcast_morgen_p10 = None
    solcast_morgen_p90 = None
    solcast_uebermorgen_kwh = None

    if solcast:
        # Zentraler Adapter: 24-Slot-Profil + p10/p90-Band, fehlende Slots → 0.
        solcast_stundenprofil = _profil_zu_eintraegen(solcast_profil(solcast, datum=heute))
        solcast_tage = [SolcastTagSchema(**t) for t in solcast.tage_voraus]
        morgen_str = (heute + timedelta(days=1)).isoformat()
        uebermorgen_str = (heute + timedelta(days=2)).isoformat()
        for t in solcast.tage_voraus:
            if t["datum"] == morgen_str:
                solcast_morgen_p10 = t["p10"]
                solcast_morgen_p90 = t["p90"]
            if t["datum"] == uebermorgen_str:
                solcast_uebermorgen_kwh = t["kwh"]
    return _SolcastSpalte(
        solcast_stundenprofil=solcast_stundenprofil,
        solcast_tage=solcast_tage,
        solcast_morgen_p10=solcast_morgen_p10,
        solcast_morgen_p90=solcast_morgen_p90,
        solcast_uebermorgen_kwh=solcast_uebermorgen_kwh,
    )


def _tageshaelften(
    anlage: Anlage, heute: date, kanon: _KanonSpalten, sfml: _SfmlSpalte,
    solcast_stundenprofil: list, solcast, ist_stundenprofil: list,
) -> _Tageshaelften:
    """Vormittag/Nachmittag je Quelle (je 3 Einträge: heute, morgen, übermorgen) und IST heute."""
    # ── Tageshälften (je 3 Einträge: heute, morgen, übermorgen) ──
    # Solar Noon pro Tag (Equation of Time) — Split an astronomischer Tagesmitte,
    # nicht an 12:00 Clockzeit. Konsistent zu solar_forecast_service.
    solar_noons = [
        _solar_noon_hour((heute + timedelta(days=d)).isoformat(), anlage.longitude)
        for d in range(3)
    ]
    om_ths = [
        _berechne_tageshaelfte(p, solar_noons[i]) if p else None
        for i, p in enumerate(kanon.openmeteo_tagesprofile)
    ]
    eedc_ths = [
        _berechne_tageshaelfte(p, solar_noons[i]) if p else None
        for i, p in enumerate(kanon.eedc_tagesprofile)
    ]
    # SFML VM/NM pro Tag direkt aus dem echten Stundenprofil (kein Schätzen nötig)
    sfml_ths: list[Optional[TageshaelfteSchema]] = [
        _berechne_tageshaelfte(p, solar_noons[i]) if p else None
        for i, p in enumerate(sfml.sfml_tagesprofile_eintraege[:3])
    ]
    while len(sfml_ths) < 3:
        sfml_ths.append(None)

    sc_ths = _solcast_tageshaelften(solcast, heute, solcast_stundenprofil, solar_noons, om_ths)

    ist_th = _berechne_tageshaelfte(ist_stundenprofil, solar_noons[0]) if ist_stundenprofil else None
    return _Tageshaelften(om_ths=om_ths, eedc_ths=eedc_ths, sfml_ths=sfml_ths, sc_ths=sc_ths, ist_th=ist_th)


def _solcast_tageshaelften(
    solcast, heute: date, solcast_stundenprofil: list, solar_noons: list, om_ths: list,
) -> list[Optional[TageshaelfteSchema]]:
    """Solcast-Tageshälften: eigenes Profil je Tag (#357), sonst die OM-Verteilung der Tagesmenge."""
    # Solcast VM/NM pro Tag. Seit #357 hat jeder Tag, für den Solcast ein
    # eigenes Stundenprofil liefert, seine EIGENE Tageshälfte — vorher wurde
    # für Morgen/Übermorgen die OpenMeteo-Verteilung übernommen, die
    # Solcast-Spalte trug dort also fremde Form (Einzelquellen-Treue).
    # Wo Solcast weiterhin nur die Tagesmenge kennt, bleibt die
    # OM-Schätzung — sie ist die beste verfügbare Aufteilung (Entscheid
    # Gernot 2026-08-05: lieber geschätzt als gar keine Zahl).
    sc_ths: list[Optional[TageshaelfteSchema]] = [None, None, None]
    if solcast_stundenprofil:
        sc_ths[0] = _berechne_tageshaelfte(solcast_stundenprofil, solar_noons[0])
    for day_idx in [1, 2]:
        eigenes = solcast.profil_fuer(heute + timedelta(days=day_idx)) if solcast else None
        if eigenes is None:
            continue
        eintraege = _profil_zu_eintraegen(
            solcast_profil(solcast, datum=heute + timedelta(days=day_idx))
        )
        sc_ths[day_idx] = _berechne_tageshaelfte(eintraege, solar_noons[day_idx])
    for day_idx in [1, 2]:
        if sc_ths[day_idx] is not None:
            continue
        sc_tag = next((t for t in solcast.tage_voraus if t["datum"] == (heute + timedelta(days=day_idx)).isoformat()), None) if solcast else None
        om_day_th = om_ths[day_idx] if day_idx < len(om_ths) else None
        if sc_tag and om_day_th and (om_day_th.vormittag_kwh + om_day_th.nachmittag_kwh) > 0:
            om_total = om_day_th.vormittag_kwh + om_day_th.nachmittag_kwh
            vm_anteil = om_day_th.vormittag_kwh / om_total
            sc_ths[day_idx] = TageshaelfteSchema(
                vormittag_kwh=round(sc_tag["kwh"] * vm_anteil, 1),
                nachmittag_kwh=round(sc_tag["kwh"] * (1 - vm_anteil), 1),
            )
    return sc_ths


def _antwort(
    openmeteo_tage: list, kanon: _KanonSpalten, sfml: _SfmlSpalte, ist: _IstHeute, verbleibend: _Verbleibend,
    sc: _SolcastSpalte, haelften: _Tageshaelften, solcast, sc_status, sc_hinweis, wetter_modell: str,
    aktuelle_stunde: int,
) -> PrognosenVergleichResponse:
    """Die Response — Feld für Feld in der Reihenfolge, in der sie bis RF-28 im Rumpf der Route stand."""
    lf_result = kanon.lf_result
    return PrognosenVergleichResponse(
        openmeteo_heute_kwh=kanon.openmeteo_heute_kwh,
        openmeteo_morgen_kwh=kanon.openmeteo_morgen_kwh,
        openmeteo_uebermorgen_kwh=kanon.openmeteo_uebermorgen_kwh,
        openmeteo_tage=openmeteo_tage,
        openmeteo_tageshaelften=haelften.om_ths,
        eedc_heute_kwh=kanon.eedc_heute_kwh,
        eedc_morgen_kwh=kanon.eedc_morgen_kwh,
        eedc_uebermorgen_kwh=kanon.eedc_uebermorgen_kwh,
        eedc_stundenprofil=kanon.eedc_stundenprofil,
        eedc_tageshaelften=haelften.eedc_ths,
        eedc_lernfaktor=kanon.lernfaktor,
        eedc_lernfaktor_stufe=lf_result.label,
        eedc_lernfaktor_o12=lf_result.faktor_o12,
        eedc_lernfaktor_o12_delta_pct=lf_result.delta_o12_pct,
        eedc_lernfaktor_tage=lf_result.tage_count or None,
        eedc_lernfaktor_gekappt=lf_result.faktor_gekappt,
        eedc_lernfaktor_gekappt_tage=lf_result.tage_count_gekappt or None,
        eedc_prognose_basis="eedc",  # EEDC basiert immer auf OpenMeteo
        solcast_verfuegbar=solcast is not None,
        solcast_status=sc_status,
        solcast_hinweis=sc_hinweis if sc_hinweis else None,
        solcast_quelle=solcast.quelle if solcast else None,
        solcast_heute_kwh=solcast.daily_kwh if solcast else None,
        solcast_p10_kwh=solcast.daily_p10_kwh if solcast else None,
        solcast_p90_kwh=solcast.daily_p90_kwh if solcast else None,
        solcast_morgen_kwh=solcast.tomorrow_kwh if solcast else None,
        solcast_morgen_p10_kwh=sc.solcast_morgen_p10,
        solcast_morgen_p90_kwh=sc.solcast_morgen_p90,
        solcast_uebermorgen_kwh=sc.solcast_uebermorgen_kwh,
        solcast_stundenprofil=sc.solcast_stundenprofil,
        solcast_tage=sc.solcast_tage,
        solcast_tageshaelften=haelften.sc_ths,
        sfml_verfuegbar=sfml.sfml_verfuegbar,
        sfml_heute_kwh=sfml.sfml_heute_kwh,
        sfml_morgen_kwh=sfml.sfml_morgen_kwh,
        sfml_uebermorgen_kwh=sfml.sfml_uebermorgen_kwh,
        sfml_stundenprofil=sfml.sfml_stundenprofil,
        sfml_tageshaelften=haelften.sfml_ths,
        # N-52: `> 0` machte aus einer **gemessenen Null** ein „—" — im Winter,
        # bei Schnee und jede Nacht. Eine gemessene 0 ist eine Aussage
        # (`docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md` §3, Richtung 2), keine Lücke.
        # ⛔ NICHT `is not None`: `ist_profil` liefert `tageswert_kwh` nie als
        # `None` (Summe startet bei 0.0) — die Regel wäre immer wahr und eine
        # Anlage ganz ohne PV-Zähler bekäme „0,0 kWh IST" statt „—". Träger ist
        # deshalb `hat_messung` (mindestens ein Slot mit Wert), analog
        # `TagesBilanz.pv_erfasst`.
        ist_heute_kwh=round(ist.ist_heute_kwh, 1) if ist.ist_p.hat_messung else None,
        ist_stundenprofil=ist.ist_stundenprofil,
        ist_tageshaelfte=haelften.ist_th,
        ist_unvollstaendig=ist.ist_unvollstaendig,
        verbleibend_kwh=verbleibend.verbleibend_kwh,
        verbleibend_om_kwh=verbleibend.verbleibend_om_kwh,
        verbleibend_eedc_kwh=verbleibend.verbleibend_eedc_kwh,
        verbleibend_solcast_kwh=verbleibend.verbleibend_solcast_kwh,
        verbleibend_sfml_kwh=verbleibend.verbleibend_sfml_kwh,
        openmeteo_stundenprofil=kanon.openmeteo_stundenprofil,
        solcast_letzter_abruf=datetime.now().isoformat(),
        openmeteo_modell=wetter_modell,
        aktuelle_stunde=aktuelle_stunde,
    )


@router.get("/prognosen/{anlage_id}/genauigkeit", response_model=GenauigkeitsResponse)
async def get_prognosen_genauigkeit(
    anlage_id: int,
    tage: int = Query(default=30, ge=7, le=90, description="Anzahl Tage für Genauigkeit"),
    ausreisser_ausblenden: bool = Query(
        default=False,
        description="Ausreißer-Tage (große Abweichung) aus MAE/MBE ausschließen (#296 #9, Default aus)",
    ),
    zeitpunkt: Zeitpunkt = Query(
        default=ZEITPUNKT_STANDARD,
        description="Welcher Prognosestand je Quelle: day_ahead (gespeicherte Stundenprofile, Stand bis 00:45) "
                    "oder abend (eingefrorene Abendstände) — N-782",
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Genauigkeits-Tracking: Prognose vs. IST für die letzten N Tage.

    Die Prognosewerte je Quelle und Zeitpunkt kommen aus
    ``prognose_genauigkeit_service.prognosen_zum_zeitpunkt`` (N-782): die eedc-Spalte ist die
    Prognose, die eedc an dem Tag gezeigt hat — nicht mehr OpenMeteo × heutiger Lernfaktor.
    Tage-Liste, MAE/MBE, Asymmetrie und Ausreißer-Markierung rechnen mit den Werten des gewählten
    Zeitpunkts.
    """
    # Direktaufrufe ohne Parameter (Tests) bekommen das Query-Objekt — alles außer "abend"/"mittag" ist Day-Ahead.
    zeitpunkt = zeitpunkt if zeitpunkt in ("abend", "mittag") else ZEITPUNKT_STANDARD
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    von = date.today() - timedelta(days=tage)
    result = await db.execute(
        select(TagesZusammenfassung).where(
            TagesZusammenfassung.anlage_id == anlage_id,
            TagesZusammenfassung.datum >= von,
            TagesZusammenfassung.datum < date.today(),
        ).order_by(TagesZusammenfassung.datum)
    )
    tage_daten = result.scalars().all()

    # ── Repräsentatives Tages-Wettersymbol je Tag (#296 #2) ──
    # TagesZusammenfassung trägt keinen WMO-Code; er liegt nur stündlich im
    # TagesEnergieProfil. Pro Tag: mittlere Bewölkung + Tagessumme Niederschlag +
    # Code der Mittagsstunde → SoT-Helper wetter_symbol_aus_tag (gleiche Symbole
    # wie der Forecast-Pfad, damit Rück- und Vorausschau konsistent aussehen).
    tep_result = await db.execute(
        select(TagesEnergieProfil).where(
            TagesEnergieProfil.anlage_id == anlage_id,
            TagesEnergieProfil.datum >= von,
            TagesEnergieProfil.datum < date.today(),
        )
    )
    _bew: dict = {}
    _nieder: dict = {}
    _codes: dict = {}
    for row in tep_result.scalars().all():
        if row.bewoelkung_prozent is not None:
            _bew.setdefault(row.datum, []).append(row.bewoelkung_prozent)
        if row.niederschlag_mm is not None:
            _nieder[row.datum] = _nieder.get(row.datum, 0.0) + row.niederschlag_mm
        if row.wetter_code is not None:
            _codes.setdefault(row.datum, []).append((row.stunde, row.wetter_code))
    wetter_pro_tag: dict = {}
    for d in set(_bew) | set(_nieder) | set(_codes):
        codes = _codes.get(d)
        # Code der Stunde, die am nächsten an der Mittagsstunde (13 Uhr) liegt.
        mittag_code = min(codes, key=lambda c: abs(c[0] - 13))[1] if codes else None
        bews = _bew.get(d)
        bew = sum(bews) / len(bews) if bews else None
        wetter_pro_tag[d] = wetter_symbol_aus_tag(mittag_code, bew, _nieder.get(d))

    eintraege = []
    om_signed = []  # vorzeichenbehaftete relative Fehler (Prognose - IST) / IST * 100
    eedc_signed = []
    sc_signed = []
    # Ausreißer-Schwelle: ein Tag, an dem irgendeine Quelle > 50 % daneben lag,
    # gilt als Ausreißer (Sensor-Aussetzer, Datenlücke …). Bewusst KEIN stiller
    # Cap (#296 #9) — die Tage bleiben sichtbar, MAE/MBE schließt sie nur auf
    # Wunsch aus.
    AUSREISSER_SCHWELLE = 50.0
    anzahl_ausreisser = 0

    # ⭐ Zählerlücken wie HA (§2): Tage um ein Mitternachtsbündel (D und D+1) und
    # Tage mit verworfener PV bleiben sichtbar, gehen aber nicht in MAE/MBE —
    # ihr Tageswert ist um die Energie der Lücke verschoben (wie im HA-Dashboard).
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
    ohne_vergleich = await tage_ohne_tagesvergleich(
        db, anlage_id, "pv", von=von, bis=date.today() - timedelta(days=1),
    )

    # PV-IST über den SoT-Helper `summe_pv_bkw_kwh` — Whitelist und v>0-Filter
    # gehören zentral nach `core/berechnungen/energie.py` (ADR-001, BKW-Drift-
    # Klasse 2026-05-19, Rainer-PN). Frontend-Pendant: `PV_KOMPONENTEN_PREFIXE`
    # in `frontend/src/lib/constants.ts`.
    # HA-Bauform S5 (§3 (A) 11–15): an einem Kanal-Tag aus `kanal_tage` — `pv_ist_je_tag`, die eine Stelle.
    ist_je_tag = await pv_ist_je_tag(db, anlage_id, tage_daten)
    for tz in tage_daten:
        ist_kwh = ist_je_tag.get(tz.datum)

        # N-782: die Werte des gewählten Zeitpunkts je Quelle — Day-Ahead aus den gespeicherten
        # first-write-Stundenprofilen, Abend aus den eingefrorenen Tageswerten (Prognose-Kanon §6:
        # OpenMeteo `pv_prognose_final_kwh`, Fallback rollend). Bis N-782 stand hier für eedc
        # `forecast_kwh × lernfaktor` mit dem HEUTIGEN Skalar, rückwirkend für alle Tage.
        prog = prognosen_zum_zeitpunkt(tz, zeitpunkt)
        forecast_kwh = prog.openmeteo_kwh
        eedc_kwh = prog.eedc_kwh
        solcast_kwh = prog.solcast_kwh

        # Vorzeichenbehaftete relative Tagesfehler je Quelle (nur bei brauchbarem IST)
        # ⭐ Seit 21.09.2026 aus dem Layer (`relativer_tagesfehler_prozent`): die
        # Abweichungs-Ampel des HA-Exports (S3/P6) braucht dieselbe Rechnung als
        # Schwelle, und zwei Fassungen hiessen zwei mittlere Fehler unter einem
        # Namen. Die Bedingung `IST > 0,5 kWh` steckt jetzt in der Funktion — sie
        # galt hier fuer alle drei Quellen gemeinsam und gilt dort ebenso.
        om_err = relativer_tagesfehler_prozent(forecast_kwh, ist_kwh)
        eedc_err = relativer_tagesfehler_prozent(eedc_kwh, ist_kwh)
        sc_err = relativer_tagesfehler_prozent(solcast_kwh, ist_kwh)

        abweichungen = [abs(e) for e in (om_err, eedc_err, sc_err) if e is not None]
        ist_ausreisser = bool(abweichungen) and max(abweichungen) > AUSREISSER_SCHWELLE
        if ist_ausreisser:
            anzahl_ausreisser += 1

        eintraege.append(GenauigkeitsEintrag(
            datum=tz.datum.isoformat(),
            openmeteo_kwh=round(forecast_kwh, 1) if forecast_kwh is not None else None,
            eedc_kwh=round(eedc_kwh, 1) if eedc_kwh is not None else None,
            solcast_kwh=round(solcast_kwh, 1) if solcast_kwh is not None else None,
            sfml_kwh=round(prog.sfml_kwh, 1) if prog.sfml_kwh is not None else None,
            ist_kwh=round(ist_kwh, 1) if ist_kwh is not None else None,
            wetter_symbol=wetter_pro_tag.get(tz.datum),
            temperatur_max_c=round(tz.temperatur_max_c) if tz.temperatur_max_c is not None else None,
            ist_ausreisser=ist_ausreisser,
        ))

        # Auf Wunsch Ausreißer-Tage aus der MAE/MBE-Aggregation ausschließen (#296 #9).
        if ausreisser_ausblenden and ist_ausreisser:
            continue
        if tz.datum in ohne_vergleich:
            continue
        if om_err is not None:
            om_signed.append(om_err)
        if eedc_err is not None:
            eedc_signed.append(eedc_err)
        if sc_err is not None:
            sc_signed.append(sc_err)

    _mae = mae_prozent    # Layer-SoT (21.09.2026) — die Namen bleiben, der Rechner ist einer
    _mbe = mbe_prozent

    def _asymmetrie(xs) -> AsymmetrieEintrag:
        """Splittet signed errors an 0 in „darüber" (Prognose > IST) und „darunter"."""
        over = [x for x in xs if x > 0]
        under = [x for x in xs if x < 0]
        return AsymmetrieEintrag(
            over_count=len(over),
            over_avg_prozent=round(sum(over) / len(over), 1) if over else None,
            under_count=len(under),
            under_avg_prozent=round(sum(under) / len(under), 1) if under else None,
        )

    return GenauigkeitsResponse(
        tage=eintraege,
        openmeteo_mae_prozent=_mae(om_signed),
        openmeteo_mbe_prozent=_mbe(om_signed),
        openmeteo_asymmetrie=_asymmetrie(om_signed),
        eedc_mae_prozent=_mae(eedc_signed),
        eedc_mbe_prozent=_mbe(eedc_signed),
        eedc_asymmetrie=_asymmetrie(eedc_signed),
        solcast_mae_prozent=_mae(sc_signed),
        solcast_mbe_prozent=_mbe(sc_signed),
        solcast_asymmetrie=_asymmetrie(sc_signed),
        anzahl_tage=len(eintraege),
        anzahl_ausreisser=anzahl_ausreisser,
        ausreisser_schwelle_prozent=AUSREISSER_SCHWELLE,
        zeitpunkt=zeitpunkt,
        **await _empfehlung_und_status(db, anlage, eedc_signed, om_signed, sc_signed),
    )


async def _empfehlung_und_status(db: AsyncSession, anlage, eedc_signed, om_signed, sc_signed) -> dict:
    """Päckchen CC: Quellen-Empfehlung (Layer ``beste_quelle``), gewählte Quelle und Wächter-Stand für Block ④."""
    from backend.core.berechnungen.prognose_genauigkeit import beste_quelle
    from backend.services.prognose_korrektur_nutzen import korrektur_nutzen

    # eedc zuerst: bei gleicher MAE empfiehlt eedc keinen Wechsel.
    beste = beste_quelle({"eedc": eedc_signed, "openmeteo": om_signed, "solcast": sc_signed})
    nutzen = await korrektur_nutzen(db, anlage.id, date.today())
    return {
        "beste_quelle": beste[0] if beste else None,
        "beste_quelle_mae_prozent": beste[1] if beste else None,
        # die GEWÄHLTE Quelle (Einstellung), nicht die nach einem Rückfall wirksame — der Satz nennt die Einstellung.
        "prognose_quelle": getattr(anlage, "prognose_quelle", None) or "eedc",
        "korrektur_status": {
            "ausgesetzt": nutzen.ausgesetzt,
            "mae_kaskade_prozent": nutzen.mae_kaskade_prozent,
            "mae_roh_prozent": nutzen.mae_roh_prozent,
            "tage": nutzen.tage,
        },
    }
