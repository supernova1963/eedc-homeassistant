"""Komponenten-Dashboard Speicher (IST-Aggregate, Spread ueber die Lebensdauer, Wirkungsgrad-SoT).

GET /api/investitionen/dashboard/speicher/{anlage_id}
"""
# Reiner Umzug aus `api/routes/investitionen/dashboards.py` (18.09.2026, Vorlage 6 des Refactorings grosser
# Dateien): Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `dashboards.py` haengt den Router an der
# bisherigen Stelle ein und exportiert die Namen weiter, die Aufrufer und Tests bisher von dort importierten.

import logging
from typing import Optional, Any
from dataclasses import dataclass
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from dataclasses import asdict
from datetime import date
from backend.api.deps import get_db
from backend.utils.investition_value import param_zahl
from backend.models.investition import Investition, InvestitionTyp, InvestitionMonatsdaten
from backend.models.monatsdaten import Monatsdaten
from backend.api.routes.strompreise import (
    lade_tarife_fuer_anlage,
    resolve_einspeiseverguetung_cent,
    resolve_strompreis_for_komponente,
)
from backend.services.monats_fakten import tarife_der_monate
from backend.core.investition_kennwerte import (
    get_speicher_kapazitaet_kwh,
    get_speicher_nutzbare_kapazitaet_kwh,
)
from backend.core.investition_parameter import PARAM_SPEICHER, PARAM_SPEICHER_DEFAULTS
from backend.core.berechnungen.speicher_wirtschaftlichkeit import (
    aggregiere_speicher_ist,
    berechne_speicher_ersparnis,
    ist_eta_degradation_alarm,
    netzladung_kosten_euro,
)
from backend.services.speicher_wirtschaftlichkeit import (
    berechne_effektiver_ladepreis,
    berechne_ist_wirkungsgrad,
    wirkungsgrad_ist_fuer_speicher,
)
from backend.core.field_definitions import get_speicher_netzladung_kwh
from backend.core.berechnungen.ergebnis import quote
from backend.core.berechnungen.speicher_bilanz import (
    SpeicherPaarSummen,
    speicher_paar_summen,
    speicher_pv_ladung_kwh,
    speicher_verlust_kwh,
)
from backend.core.berechnungen import (
    gleitende_effizienz,
    pruefe_speicher_durchsatz_konsistenz,
    speicher_wirkungsgrad,
    vollzyklen as berechne_vollzyklen,
)
from backend.api.routes.energie_profil._shared import BefundVerweisResponse
from backend.api.routes.investitionen.crud import InvestitionResponse
from backend.api.routes.investitionen.dashboard_basis import InvestitionMonatsdatenResponse
from backend.services.daten_checker._helpers import erwartete_monate

logger = logging.getLogger(__name__)

router = APIRouter()


class SpeicherMonatsWert(BaseModel):
    """Ein Monat des Speichers, so wie die Kopfzahlen ihn rechnen (N-641, N-642; Bauform N-638).

    Der Hub-Verlauf (``SpeicherVerlaufCharts``) und die Jahresbilanz (``SpeicherJahresbilanz``) lasen bis 4.1.3 die
    rohen ``verbrauch_daten``: die Vollzyklen als LADUNG ÷ Kapazität (Kopf und Layer: Entladung, Kanon seit
    28.07.2026) und die Netzladung unter dem Legacy-Schlüssel ``speicher_ladung_netz_kwh`` (die Zeile trägt seit
    v3.25 den Kanon ``ladung_netz_kwh``) — Netzladung 0, die ganze Ladung als PV-Ladung. Diese Reihe ist dieselbe
    Rechnung je Monat; Σ Monate = Kopfzahl (``gesamt_ladung_kwh``, ``gesamt_entladung_kwh``, ``arbitrage_kwh``,
    ``vollzyklen``).
    """
    jahr: int
    monat: int
    #: ``None``: die Zeile des Monats trägt keine Ladung (kein Wert, Nr. 2 b); eine gespeicherte 0 bleibt 0 (Nr. 2 c)
    ladung_kwh: Optional[float]
    #: ``None``: die Zeile des Monats trägt keine Entladung (kein Wert, Harte Regel «Zähler und HA-Parität» Nr. 2 b);
    #: eine gespeicherte 0 bleibt 0 (Nr. 2 c)
    entladung_kwh: Optional[float]
    #: Lesetür ``get_speicher_netzladung_kwh`` (Kanon zuerst, Legacy als Rückfall) — wie ``arbitrage_kwh``
    netzladung_kwh: float
    #: Ladung − Netzladung, nie < 0; ``None`` ohne Ladungswert
    pv_ladung_kwh: Optional[float]
    #: ``berechne_vollzyklen`` (Entladung ÷ Brutto-Kapazität), 0 bei Entladung 0; ``None`` ohne Kapazität (N127) oder
    #: ohne Entladungswert — wie der Kopf ``vollzyklen``
    vollzyklen: Optional[float]


class SpeicherJahresWert(BaseModel):
    """Ein Jahr der Speicher-Jahresbilanz (Päckchen BB): Σ der ``monatsreihe`` des Jahres, Verlust = Ladung − Entladung,
    nie < 0 (Layer ``speicher_bilanz.speicher_verlust_kwh``) — «Ladung = Entladung + Verlust». Bis dahin faltete der
    Client (``SpeicherJahresbilanz.tsx``)."""
    jahr: int
    #: Σ der Monate mit Ladungswert; ``None``, wenn kein Monat des Jahres einen trägt
    pv_ladung_kwh: Optional[float]
    netzladung_kwh: float
    #: Σ der Monate mit Entladungswert; ``None``, wenn kein Monat des Jahres einen trägt (dann auch kein Verlust)
    entladung_kwh: Optional[float]
    #: Σ der Monate mit Ladungswert; ``None``, wenn kein Monat des Jahres einen trägt
    ladung_gesamt_kwh: Optional[float]
    #: Ladung − Entladung, nie < 0; ``None``, wenn eine Zeile des Jahres keine Ladung oder keine Entladung trägt
    #: (Differenz mit fehlendem Eingang, Fall HP-2)
    verlust_kwh: Optional[float]
    #: Trägt eine Zeile des Jahres keine Ladung oder keine Entladung? Dann sind die Summen des Jahres die Summen der
    #: vorhandenen Werte — «unvollständig» (Harte Regel «Zähler und HA-Parität» Nr. 6)
    unvollstaendig: bool = False
    #: Das Symbol «siehe Daten-Checker» an der Jahreszeile: je Befund, der einen Monat des Jahres nennt, eine Zeile
    #: (``_monate_mit_befund``); ohne deckenden Befund leer
    verweise: list[BefundVerweisResponse] = []


class SpeicherDashboardResponse(BaseModel):
    """Speicher Dashboard Daten."""
    investition: InvestitionResponse
    monatsdaten: list[InvestitionMonatsdatenResponse]
    #: N-641/N-642: die bewertete Monatsreihe — Hub-Verlauf und Jahresbilanz lesen sie statt
    #: ``monatsdaten[].verbrauch_daten``.
    monatsreihe: list[SpeicherMonatsWert] = []
    #: Päckchen BB: die Jahresbilanz (Block «Vergleich») aus derselben Reihe, aufsteigend nach Jahr.
    jahresbilanz: list[SpeicherJahresWert] = []
    zusammenfassung: dict[str, Any]
    # Gleitende 12-Monats-Effizienz (carry-over-immun) — ersetzt die naive
    # Pro-Monats-Effizienz, die durch den SoC-Übertrag >100 % zappeln konnte.
    effizienz_verlauf: list[dict[str, Any]] = []

@router.get("/dashboard/speicher/{anlage_id}", response_model=list[SpeicherDashboardResponse])
async def get_speicher_dashboard(
    anlage_id: int,
    strompreis_cent: Optional[float] = Query(None),
    einspeiseverguetung_cent: Optional[float] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """
    Speicher Dashboard für eine Anlage.

    Zeigt alle Speicher mit Zyklen, Effizienz, Eigenverbrauchserhöhung.
    Drift-Audit E: Tarife aus DB statt 30/8-Defaults aus Query-Param.
    """
    # RF-29…RF-31-Paket, RF-30 (23.10.2026, Bauform RF-1): die Phasen stehen als Modulfunktionen unter der Route —
    # `_effektive_preise`, `_monatsdaten_je_speicher`, `_effektiver_ladepreis` (anlageweit, einmal) und je Speicher
    # `_speicher_dashboard` mit `_speicher_summen`, `_eta_ist`, `_speicher_ersparnis`, `_tep_kpis`. Reihenfolge der
    # Abfragen, Log-Texte und Antwortform unverändert.
    inv_result = await db.execute(
        select(Investition)
        .where(Investition.anlage_id == anlage_id)
        .where(Investition.typ == InvestitionTyp.SPEICHER.value)
    )
    speicher_list = inv_result.scalars().all()

    if not speicher_list:
        return []

    eff_strompreis_cent, eff_einspeise_cent = await _effektive_preise(
        db, anlage_id, strompreis_cent, einspeiseverguetung_cent,
    )
    md_by_inv = await _monatsdaten_je_speicher(db, speicher_list)
    periode_von, periode_bis, eff_ladepreis = await _effektiver_ladepreis(db, anlage_id, speicher_list)
    anlage_monatsdaten = (await db.execute(
        select(Monatsdaten).where(Monatsdaten.anlage_id == anlage_id).order_by(Monatsdaten.jahr, Monatsdaten.monat)
    )).scalars().all()
    ctx = _SpeicherKontext(
        db=db, anlage_id=anlage_id,
        eff_strompreis_cent=eff_strompreis_cent, eff_einspeise_cent=eff_einspeise_cent,
        md_by_inv=md_by_inv, periode_von=periode_von, periode_bis=periode_bis, eff_ladepreis=eff_ladepreis,
        anlage_monatsdaten=list(anlage_monatsdaten),
    )

    dashboards = []
    for speicher in speicher_list:
        dashboards.append(await _speicher_dashboard(ctx, speicher))

    return dashboards


@dataclass(frozen=True)
class _SpeicherKontext:
    """Die anlageweiten, nur gelesenen Eingänge je Speicher (RF-30)."""
    db: Any
    anlage_id: int
    eff_strompreis_cent: Any
    eff_einspeise_cent: Any
    md_by_inv: dict
    periode_von: Optional[date]
    periode_bis: date
    eff_ladepreis: Any
    #: Die Monatszeilen der Anlage — die Basis der Monate, für die der Daten-Checker eine Gerätezeile erwartet
    anlage_monatsdaten: list


@dataclass
class _SpeicherSummen:
    """Die Summen der Monatsschleife eines Speichers (RF-30) — Werte wie im Original (``0`` bleibt int)."""
    gesamt_ladung: Any
    gesamt_entladung: Any
    gesamt_arbitrage_kwh: Any
    arbitrage_preis_sum: Any
    arbitrage_count: Any
    monats_reihe: list
    hub_reihe: list
    #: Trägt mindestens ein Monat einen Entladungswert (auch 0)? Ohne ihn haben Kopf-Entladung und Vollzyklen keinen Wert.
    entladung_mit_wert: bool = False
    #: Dasselbe für die Ladung (Kopf «Ladung gesamt»).
    ladung_mit_wert: bool = False
    #: Trägt eine Zeile keine Ladung bzw. keine Entladung? Dann ist der Kopf unvollständig: die Summen zählen die
    #: vorhandenen Werte, Wirkungsgrad, Verlust und Ersparnis die Paar-Monate (R-Q), die PV-Ladung hat bei fehlender
    #: Ladung keinen Wert (Fall HP-2).
    zeile_ohne_ladung: bool = False
    zeile_ohne_entladung: bool = False


async def _effektive_preise(db, anlage_id, strompreis_cent, einspeiseverguetung_cent) -> tuple[Any, Any]:
    """Tarif-Defaults und der gewichtete Ø-Bezugs-/Einspeisepreis über die Monats-Fakten (RF-30, aus der Route).

    Rückgabe ``(eff_strompreis_cent, eff_einspeise_cent)``.
    """
    # Tarife aus DB laden (falls Query-Params nicht explizit übergeben)
    tarife = await lade_tarife_fuer_anlage(db, anlage_id)
    allgemein_tarif = tarife.get("allgemein")
    if strompreis_cent is None:
        strompreis_cent = resolve_strompreis_for_komponente(tarife, "allgemein")
    if einspeiseverguetung_cent is None:
        einspeiseverguetung_cent = resolve_einspeiseverguetung_cent(tarife)

    # Monatsdaten für Durchschnittspreis-Fallback laden
    anlage_md_result = await db.execute(
        select(Monatsdaten).where(Monatsdaten.anlage_id == anlage_id)
    )
    anlage_md_dict = {
        (m.jahr, m.monat): m for m in anlage_md_result.scalars().all()
    }

    # Gewichteter Ø-Netzbezugspreis für Spread-Berechnung — Basistarif JE MONAT
    # (ADR-002/P8). Mit dem heutigen Tarif als Basis hätte eine Preiserhöhung
    # den Ø über die gesamte Speicher-Historie angehoben und damit den
    # Arbitrage-Spread rückwirkend verändert. Der Flex-Ø des Monats behält
    # weiterhin Vorrang (`resolve_netzbezug_preis_cent`).
    #
    # Die Einspeisevergütung läuft seit v4.0.7 durch DIESELBE Schleife: der
    # Spread ist `bezug − einspeise`, und solange nur der Minuend je Monat
    # aufgelöst wurde, stammten die beiden Summanden aus verschiedenen
    # Zeitpunkten. Gewichtet wird sie mit derselben Menge wie der Bezugspreis
    # — der Spread wird auf die Entladung angewendet, für die es hier keine
    # eigene Monatsaufteilung gibt.
    #
    # ⭐ N-712 (12.10.2026): der Bezugspreis des Monats kommt aus den Monats-Fakten (`netzbezug_preis_cent`, Entscheid
    # Gernot: Kanon ist der Monatspreis der Schicht — gepflegt → gemessen → Zeitfenster → Stamm, vor dem ersten Tarif
    # die Vorbelegung). Bis dahin stand hier `resolve_netzbezug_preis_cent(m, Tarif ODER heutiger Tarif)`: für Monate
    # vor dem ersten Tarif der HEUTIGE Preis (Fall C: 194,40 statt 185,40 €), und die Stufen „gemessen" und
    # „Zeitfenster" fehlten.
    # ⭐ N-715 (12.10.2026): die Vergütung des Monats aus derselben Quelle (`einspeiseverguetung_cent`: #392-Monatssatz
    # → Tarif des Monats → Vorbelegung 8,2 ct). Bis dahin `resolve_einspeise_preis_cent(m, Tarif ODER heutige
    # Vergütung)`: vor dem ersten Tarif die HEUTIGE Vergütung (Ersparnis 192,00 statt 187,60 € = Σ T-Konto).
    _monatspreis = await tarife_der_monate(db, anlage_id, list(anlage_md_dict))
    gew_preis_sum = 0.0
    gew_einspeise_sum = 0.0
    for m in anlage_md_dict.values():
        m_tarif = _monatspreis[(m.jahr, m.monat)]
        gew_preis_sum += m_tarif.netzbezug_preis_cent * (m.netzbezug_kwh or 0)
        gew_einspeise_sum += m_tarif.einspeiseverguetung_cent * (m.netzbezug_kwh or 0)
    gew_kwh_sum = sum(m.netzbezug_kwh or 0 for m in anlage_md_dict.values())
    # Päckchen Z1d: der mengengewichtete Ø ist die Layer-Quote (dieselbe Rechenstelle wie der Strompreis-Aggregator).
    _eff_bezug = quote(gew_preis_sum, gew_kwh_sum, 1, nur_positiver_nenner=True)
    _eff_einspeise = quote(gew_einspeise_sum, gew_kwh_sum, 1, nur_positiver_nenner=True)
    eff_strompreis_cent = _eff_bezug if _eff_bezug is not None else strompreis_cent
    eff_einspeise_cent = _eff_einspeise if _eff_einspeise is not None else einspeiseverguetung_cent
    return eff_strompreis_cent, eff_einspeise_cent


async def _monatsdaten_je_speicher(db, speicher_list) -> dict[int, list]:
    """Batch-Query der Investitions-Monatsdaten aller Speicher, je Speicher geordnet (RF-30, aus der Route)."""
    # Batch-Query: Alle Monatsdaten für alle Speicher auf einmal laden
    speicher_ids = [s.id for s in speicher_list]
    all_md_result = await db.execute(
        select(InvestitionMonatsdaten)
        .where(InvestitionMonatsdaten.investition_id.in_(speicher_ids))
        .order_by(InvestitionMonatsdaten.investition_id, InvestitionMonatsdaten.jahr, InvestitionMonatsdaten.monat)
    )
    all_monatsdaten = all_md_result.scalars().all()
    md_by_inv: dict[int, list] = {}
    for md in all_monatsdaten:
        md_by_inv.setdefault(md.investition_id, []).append(md)
    return md_by_inv


async def _effektiver_ladepreis(db, anlage_id, speicher_list) -> tuple[Optional[date], date, Any]:
    """Periode der Speicher und der TEP-basierte effektive Ladepreis, anlageweit einmal (RF-30, aus der Route).

    Rückgabe ``(periode_von, periode_bis, eff_ladepreis)``.
    """
    # Etappe C (#264): TEP-basierter effektiver Ladepreis — anlageweit, einmal.
    # Periode = älteste Speicher-Installation bis heute (oder neueste
    # Stilllegung, wenn alle Speicher stillgelegt sind). Try/except-gekapselt:
    # das Dashboard darf nie an einem Helper sterben (analog aussichten/finanz_zerlegung.py).
    installs = [s.anschaffungsdatum for s in speicher_list if s.anschaffungsdatum]
    stilllegungen = [s.stilllegungsdatum for s in speicher_list if s.stilllegungsdatum]
    periode_von = min(installs) if installs else None
    periode_bis = (
        max(stilllegungen)
        if stilllegungen and len(stilllegungen) == len(speicher_list)
        else date.today()
    )
    eff_ladepreis = None
    if periode_von is not None:
        try:
            eff_ladepreis = await berechne_effektiver_ladepreis(
                db, anlage_id=anlage_id, von=periode_von, bis=periode_bis,
            )
        except Exception as e:
            logger.warning(
                f"Speicher-Dashboard Anlage {anlage_id}: effektiver Ladepreis "
                f"fehlgeschlagen: {type(e).__name__}: {e}"
            )
    return periode_von, periode_bis, eff_ladepreis


async def _speicher_dashboard(ctx: _SpeicherKontext, speicher) -> SpeicherDashboardResponse:
    """Das Dashboard EINES Speichers (RF-30: der Schleifenkörper der Route)."""
    # Issue #153 / #155 / #236: SoT-Filter inkl. stilllegungsdatum
    monatsdaten = [
        md for md in ctx.md_by_inv.get(speicher.id, [])
        if speicher.ist_aktiv_im_monat(md.jahr, md.monat)
    ]

    s = _speicher_summen(monatsdaten)
    # Variante A (Entscheid 21.12.2026): ein Monat, für den der Daten-Checker eine Zeile des Speichers erwartet und
    # keine findet, ist Harte Regel Nr. 2 b — der Wert fehlt. Er zählt als «ohne Ladung und ohne Entladung».
    erwartet = _erwartete_monate_des_speichers(ctx, speicher)
    ohne_zeile = _monate_ohne_zeile(erwartet, s.hub_reihe)
    ohne_ladung = s.zeile_ohne_ladung or bool(ohne_zeile)
    ohne_entladung = s.zeile_ohne_entladung or bool(ohne_zeile)

    # Effizienz — Σentladung/Σladung über die gesamte Historie. Über ein
    # langes Fenster mittelt sich der SoC-Übertrag aus (siehe
    # core/berechnungen/speicher.py); pro Monat wäre der Wert verzerrt.
    # Seit N-252 über den Layer-SoT: Er trägt dieselbe Rechnung, aber er
    # kappt bei 100 % und sagt dann, WARUM kein Wert kommt. Das `or 0`, das
    # hier stand, machte aus „nicht ermittelbar" eine glatte 0 % — dieselbe
    # Fake-0-Klasse wie in N-87.
    # R-Q (Entscheid Gernot 22.12.2026, Harte Regel «Zähler und HA-Parität» Nr. 6): Wirkungsgrad, Verlust und Ersparnis
    # rechnen über genau die Monate, die Ladung UND Entladung tragen — wie *Cockpit → Jahr*, ROI und der HA-Sensor. Bis
    # 22.12.2026 zeigte der Kopf bei einem Monat ohne Wert «—» (Fall HP-2); jetzt den Wert der Paar-Monate mit dem Symbol
    # «siehe Daten-Checker», «—» nur, wenn kein Monat beide trägt.
    paar = speicher_paar_summen(s.hub_reihe)
    _eta = speicher_wirkungsgrad(
        paar.ladung_kwh, paar.entladung_kwh, None, langes_fenster_quelle="fenster_lang"
    )
    effizienz = _eta.prozent
    # Ein Monat des Zeitraums ohne Ladung oder ohne Entladung: die Mengen-Summen zählen die vorhandenen Werte, die
    # Quoten und Differenzen nur die Paar-Monate — beschriftet als unvollständig, mit dem Symbol, wo ein Befund den
    # Monat nennt
    unvollstaendig = ohne_ladung or ohne_entladung
    # Der fehlende Monat steht in der Reihe des gleitenden Wirkungsgrads als Monat ohne Werte: ein Fenster, das ihn
    # enthält, hat keinen Wert (HP-2), statt still über einen Monat mehr zu reichen
    verlauf = gleitende_effizienz(sorted(s.monats_reihe + [(j, m, None, None) for j, m in ohne_zeile]))
    durchsatz = pruefe_speicher_durchsatz_konsistenz(s.gesamt_ladung, s.gesamt_entladung)
    if not durchsatz.konsistent:
        logger.warning(
            f"Speicher-Dashboard Anlage {ctx.anlage_id}, Speicher {speicher.id}: "
            f"{durchsatz}"
        )

    # Vollzyklen über den Layer-SoT — ENTLADUNG ÷ Kapazität (Kanon seit
    # 2026-07-28). Vorher stand hier die Ladung, während der HA-Sensor
    # schon die Entladung nahm: zwei Zahlen unter demselben Namen.
    params = speicher.parameter or {}
    # N127: BRUTTO-Kapazität über den SoT-Helper, ohne Default. Hier stand
    # `.get(…, 10)` — ein Speicher ohne gepflegte Kapazität bekam still
    # 10 kWh und daraus eine Zyklenzahl, die es nie gab. Ohne Kapazität
    # gibt es keine Zyklenzahl: `None` („unbekannt"), nicht 0 („nie
    # zyklisiert"). Bei gepflegter Kapazität ergibt eine Entladung 0 den Wert 0
    # aus dem Layer selbst (Harte Regel «Zähler und HA-Parität» Nr. 2 c) — kein `or 0` mehr.
    kapazitaet = get_speicher_kapazitaet_kwh(speicher)
    arbitrage_faehig = params.get(PARAM_SPEICHER["ARBITRAGE_FAEHIG"], PARAM_SPEICHER_DEFAULTS["arbitrage_faehig"])
    vollzyklen = (berechne_vollzyklen(s.gesamt_entladung, kapazitaet)
                  if kapazitaet is not None and s.entladung_mit_wert else None)

    # Der gemessene Wirkungsgrad wie der HA-Sensor: über die Zeilen der aktiven Monate; trägt eine Zeile keine Ladung
    # oder keine Entladung, sagt der Service selbst ``monat-ohne-wert`` (kein Wert), ein Monat ohne Zeile zählt nicht
    eta_ist = await _eta_ist(ctx, speicher, monatsdaten)

    # Entladung, Netzladung und Wirkungsgrad derselben Paar-Monate; ohne einen Paar-Monat kein Euro-Wert
    _sp, arbitrage_avg_preis = _speicher_ersparnis(ctx, s, paar, effizienz)
    ersparnis = _sp.ersparnis_euro if _sp is not None else None
    pv_anteil = _sp.pv_anteil_euro if _sp is not None else None
    arbitrage_gewinn = _sp.netz_anteil_euro if _sp is not None else None
    # Zyklen je Monat: Nenner sind die Monate, deren Entladung in den Vollzyklen zählt
    monate_mit_entladung = sum(1 for _j, _m, _l, ent, _n in s.hub_reihe if ent is not None)
    monate_mit_befund = _monate_mit_befund(ctx, speicher, s.hub_reihe, erwartet) if unvollstaendig else {}

    zusammenfassung = {
        # Σ über die Monate mit Ladungswert; ohne einen davon kein Wert (Harte Regel Nr. 6)
        'gesamt_ladung_kwh': round(s.gesamt_ladung, 1) if s.ladung_mit_wert else None,
        # Σ über die Monate mit Entladungswert; ohne einen davon kein Wert (Harte Regel Nr. 6)
        'gesamt_entladung_kwh': round(s.gesamt_entladung, 1) if s.entladung_mit_wert else None,
        # Paar-Monate (R-Q); ohne einen Monat mit Ladung und Entladung kein Wert
        'effizienz_prozent': round(effizienz, 1) if effizienz is not None else None,
        'effizienz_quelle': _eta.quelle if paar.monate else None,
        'vollzyklen': round(vollzyklen, 1) if vollzyklen is not None else None,
        # Vollzyklen ÷ die Monate, deren Entladung in den Vollzyklen zählt (``zyklen_monate``)
        'zyklen_pro_monat': (
            round(quote(vollzyklen, monate_mit_entladung, 1), 1) if vollzyklen is not None else None
        ),
        'zyklen_monate': monate_mit_entladung,
        'kapazitaet_kwh': kapazitaet,
        # P4: die fehlende Kapazität sagt sich selbst, statt als 0 oder als
        # erfundene 10 durchzulaufen (N127). Das Frontend hängt daraus einen
        # Hinweis in das bestehende `hinweise`-Array des Speicher-Geräts.
        'kapazitaet_fehlt': kapazitaet is None,
        # Über die Paar-Monate (R-Q); ``None`` nur, wenn kein Monat Ladung und Entladung trägt
        'ersparnis_euro': round(ersparnis, 2) if ersparnis is not None else None,
        # PV-Anteil und Arbitrage-Gewinn sind die beiden DISJUNKTEN Hälften
        # von `ersparnis_euro` (#358) — die Aufstellung im Hub addiert sie,
        # deshalb darf sich hier nichts überlappen.
        'pv_anteil_euro': round(pv_anteil, 2) if pv_anteil is not None else None,
        'anzahl_monate': len(monatsdaten),
        # Arbitrage-Daten
        'arbitrage_faehig': arbitrage_faehig,
        'arbitrage_kwh': round(s.gesamt_arbitrage_kwh, 1),
        'arbitrage_avg_preis_cent': round(arbitrage_avg_preis, 1) if arbitrage_avg_preis > 0 else None,
        'arbitrage_gewinn_euro': round(arbitrage_gewinn, 2) if arbitrage_gewinn is not None else None,
        # Invariante: Σentladung ≤ Σladung — kumulativ unmöglich zu verletzen.
        'durchsatz_inkonsistent': not durchsatz.konsistent,
        # Ein Monat trägt keine Ladung oder keine Entladung: Summen der vorhandenen Werte, Quoten, Differenzen und Euro
        # über die Paar-Monate; dazu das Symbol «siehe Daten-Checker», je Befund eine Zeile (ohne deckenden Befund leer)
        'unvollstaendig': unvollstaendig,
        'datenlage_verweise': _verweise_kopf(monate_mit_befund),
    }

    _tep_kpis(zusammenfassung, ctx.eff_ladepreis, eta_ist, params)
    _hub_kacheln(zusammenfassung, paar, ladung_vollstaendig=not ohne_ladung)
    # Die Monatsreihe trägt nur Monate mit Zeile — für den fehlenden Monat keine erfundene Zeile mit 0
    monatsreihe = _monatsreihe(s.hub_reihe, kapazitaet)

    jahresbilanz = _jahresbilanz(monatsreihe, ohne_zeile)
    for jw in jahresbilanz:
        jw.verweise = _verweise(monate_mit_befund.get(jw.jahr, {}))

    return SpeicherDashboardResponse(
        investition=speicher,
        monatsdaten=monatsdaten,
        monatsreihe=monatsreihe,
        jahresbilanz=jahresbilanz,
        zusammenfassung=zusammenfassung,
        effizienz_verlauf=[asdict(m) for m in verlauf],
    )


def _speicher_summen(monatsdaten) -> _SpeicherSummen:
    """Die Monatsschleife eines Speichers: Ladung, Entladung, Arbitrage, Monats- und Hub-Reihe (RF-30)."""
    gesamt_ladung = 0
    gesamt_entladung = 0
    gesamt_arbitrage_kwh = 0
    arbitrage_preis_sum = 0
    arbitrage_count = 0

    #: Ladung und Entladung ``None`` ohne Schlüssel in der Zeile — ``gleitende_effizienz`` gibt einem Fenster mit einem
    #: solchen Monat keinen Wert (HP-2)
    monats_reihe: list[tuple[int, int, Optional[float], Optional[float]]] = []
    #: N-641/N-642: je Monat dieselben Werte, die die Kopfzahlen summieren (Jahr, Monat, Ladung, Entladung,
    #: Netzladung) — die Vollzyklen folgen nach der Kapazität unten.
    hub_reihe: list[tuple[int, int, Optional[float], Optional[float], float]] = []
    entladung_mit_wert = False
    ladung_mit_wert = False
    zeile_ohne_ladung = False
    zeile_ohne_entladung = False
    for md in monatsdaten:
        d = md.verbrauch_daten or {}
        # Ladung wie Entladung (Lauf 5): ein Schlüssel mit Wert gilt, auch 0; ohne Schlüssel kein Wert
        md_ladung = d.get('ladung_kwh')
        if md_ladung is not None:
            ladung_mit_wert = True
        else:
            zeile_ohne_ladung = True
        # Die Zeile des Monats ist der Monatsabschluss des Geräts: ein Schlüssel mit Wert gilt, auch 0 (Harte Regel
        # «Zähler und HA-Parität» Nr. 2 c, Nr. 7 — dieselbe Regel wie die Marke «speicher_entladung» der Monats-Fakten,
        # ``imd_monatsaggregat._mengen_mit_wert``); ohne Schlüssel hat der Monat keine Entladung (Nr. 2 b). Ersparnis
        # und Wirkungsgrad zählen den Monat dann nicht (R-Q, ``speicher_paar_summen``, seit 22.12.2026).
        md_entladung = d.get('entladung_kwh')
        if md_entladung is not None:
            entladung_mit_wert = True
        else:
            zeile_ohne_entladung = True
        # Σ der vorhandenen Werte (Harte Regel Nr. 6) — dieselbe Zahl wie bis Lauf 4
        gesamt_ladung += md_ladung if md_ladung is not None else 0
        gesamt_entladung += md_entladung if md_entladung is not None else 0
        monats_reihe.append((md.jahr, md.monat, md_ladung, md_entladung))
        # Arbitrage (Netzladung zu günstigen Zeiten) — Kanon-Key
        # `ladung_netz_kwh` + Legacy-Fallback über den SoT-Helper; der
        # rohe Legacy-Read las nach der v3.26-Key-Migration immer 0.
        netzladung = get_speicher_netzladung_kwh(d)
        hub_reihe.append((md.jahr, md.monat, md_ladung, md_entladung, netzladung if netzladung > 0 else 0.0))
        if not netzladung > 0:
            continue
        gesamt_arbitrage_kwh += netzladung
        # ⛔ **Der Rückfall auf `netzbezug_durchschnittspreis_cent` ist
        # am 17.09.2026 entfallen, und er war schlimmer als eine Null.**
        # Er setzte den LADEpreis auf den Monats-Ø des BEZUGS — die
        # Gegenseite derselben Rechnung ist aber `eff_strompreis_cent`,
        # ebenfalls ein Mittel derselben Monatszahlen, nur anders
        # gewichtet (Netzladung gegen Netzbezug). Der „Arbitrage-Gewinn"
        # war damit die Differenz zweier Gewichtungen **einer** Zahl:
        # Rauschen, durch `max(0, …)` im Layer einseitig auf die
        # positive Seite geklemmt und kommentarlos als Gewinn
        # ausgewiesen. Ohne ihn ist das Ergebnis exakt 0 — die
        # dokumentierte Semantik „kostenneutrale Durchleitung".
        #
        # SOLL Flex-Tarife **P-1**: Eine Abrechnung gilt für die Größe,
        # für die sie ausgestellt ist. Eine Bezugsabrechnung sagt nichts
        # über den Preis einer Speicherladung.
        #
        # ⚠ **`is not None`, nicht `> 0`** (**P-8**): Bei dynamischen
        # Tarifen wird auch zu 0 ct oder negativ geladen — genau dann
        # ist die Arbitrage am größten. Die alte Prüfung warf diese
        # Monate aus der Gewichtung.
        preis = d.get('speicher_ladepreis_cent')
        if preis is not None:
            arbitrage_preis_sum += preis * netzladung
            arbitrage_count += netzladung
    return _SpeicherSummen(
        gesamt_ladung=gesamt_ladung, gesamt_entladung=gesamt_entladung, gesamt_arbitrage_kwh=gesamt_arbitrage_kwh,
        arbitrage_preis_sum=arbitrage_preis_sum, arbitrage_count=arbitrage_count,
        monats_reihe=monats_reihe, hub_reihe=hub_reihe, entladung_mit_wert=entladung_mit_wert,
        ladung_mit_wert=ladung_mit_wert, zeile_ohne_ladung=zeile_ohne_ladung, zeile_ohne_entladung=zeile_ohne_entladung,
    )


async def _eta_ist(ctx: _SpeicherKontext, speicher, monatsdaten):
    """SoC-korrigierter η-IST eines Speichers, ``None`` ohne Monatsdaten/Periode oder bei Fehler (RF-30)."""
    # Etappe C (#264): SoC-korrigierter η-IST pro Speicher.
    # aggregiere_speicher_ist als SoT-Helper statt Parallel-Summe.
    eta_ist = None
    if not (monatsdaten and ctx.periode_von is not None):
        return eta_ist
    try:
        # ⭐ **Seit S3b über den SoT-Helper** (22.09.2026) — er trägt die
        # N-140-Wache in sich: `aggregiere_speicher_ist` liefert `None`
        # im VÖLLIG NORMALEN Fall (weniger als `SPEICHER_IST_MIN_MONATE`
        # Monate Historie oder gar keine erfasste Entladung). Der
        # ungeprüfte Zugriff auf `.jahres_faktor` machte daraus einen
        # `AttributeError`, den der breite `except` unten als „η-IST
        # fehlgeschlagen" ins Log schrieb: eine frische Anlage erzeugte
        # bei jedem Abruf eine Warnung über einen Fehler, den es nicht
        # gab. Jetzt steht die Wache an **einer** Stelle statt an drei.
        # Identisches Verhalten: `eta_ist` bleibt `None`.
        eta_ist = await wirkungsgrad_ist_fuer_speicher(
            ctx.db, anlage_id=ctx.anlage_id, speicher=speicher,
            verbrauch_daten_je_monat=[md.verbrauch_daten or {} for md in monatsdaten],
            von=ctx.periode_von, bis=ctx.periode_bis,
        )
    except Exception as e:
        logger.warning(
            f"Speicher-Dashboard Anlage {ctx.anlage_id}, Speicher {speicher.id}: "
            f"η-IST fehlgeschlagen: {type(e).__name__}: {e}"
        )
    return eta_ist


def _speicher_ersparnis(ctx: _SpeicherKontext, s: _SpeicherSummen, paar: SpeicherPaarSummen, effizienz):
    """Ladepreis-Kaskade, Nutzenseite und Ersparnis über den Layer-SoT (RF-30); Rückgabe ``(_sp, arbitrage_avg_preis)``.

    Entladung und Netzladung sind die der Paar-Monate (R-Q, ``speicher_paar_summen``) — dieselbe Monatsmenge wie der
    Wirkungsgrad ``effizienz``; ohne einen Paar-Monat ``_sp = None``. Der Ø-Ladepreis bleibt der Preis der
    Netzlade-Monate."""
    eff_ladepreis = ctx.eff_ladepreis
    # Ersparnis über den Layer-SoT (#358): Spread zwischen Netzbezug und
    # Einspeisung, aber NUR auf dem PV-Anteil der Entladung. BEIDE Preis-
    # Seiten aus derselben Monatsschleife oben — ein Ø-Bezugspreis gegen die
    # heutige Vergütung wäre ein Spread aus zwei Zeitpunkten (ADR-002/P8).
    #
    # Hier stand der Spread als Inline-Formel auf der GESAMTEN Entladung,
    # daneben ein zweiter Posten „Arbitrage-Gewinn" auf der Netzladung — der
    # Hub addiert beide in der Wirtschaftlichkeits-Aufstellung
    # (`komponentenAdapter.tsx`), also wurde netzgeladene Energie zweimal
    # gutgeschrieben: einmal mit dem PV-Spread (den sie nicht verdient, sie
    # hätte nie eingespeist werden können) und einmal mit ihrem echten
    # Arbitrage-Vorteil. Der Layer trennt beides sauber; die zwei Posten
    # unten sind seither disjunkt und summieren sich auf `ersparnis`.
    # ── Die Ladepreis-Kaskade des Speichers (SOLL Flex-Tarife, [A-2]) ──
    #
    # **Messung schlägt gepflegt** — Entscheid Gernot 17.09.2026, und zwar
    # umgekehrt zum Netzbezug: Dort ist der gepflegte Wert die *Abrechnung*
    # und damit die externe Wahrheit. **Ein Ladepreis steht auf keiner
    # Rechnung**; der gepflegte Wert ist entweder der übernommene Vorschlag
    # (also dieselbe Messung) oder eine Schätzung. Er bleibt als bewusste
    # Korrektur erhalten, verdrängt die slot-scharfe Messung aber nicht mehr.
    #
    # ⚠ Nur belastbare Quellen: `dyn-tarif` (gemessener Endpreis) und
    # `boersenpreis` (Stundenform bei ausdrücklich dynamischem Tarif). Die
    # Diagnose-Quellen (`kein-dyn-tarif`, `keine-netzladung`, …) tragen
    # keinen verwendbaren Preis — dort gilt der gepflegte Wert, sonst keiner.
    _gemessener_ladepreis = (
        eff_ladepreis.effektiver_ladepreis_cent
        if eff_ladepreis is not None
        and eff_ladepreis.quelle in ("dyn-tarif", "boersenpreis")
        else None
    )
    arbitrage_avg_preis = (s.arbitrage_preis_sum / s.arbitrage_count) if s.arbitrage_count > 0 else 0
    ladepreis_fuer_gewinn = (
        _gemessener_ladepreis if _gemessener_ladepreis is not None
        else (arbitrage_avg_preis if s.arbitrage_count > 0 else None)
    )
    # ── Die Nutzenseite (SOLL Flex-Tarife P-5, 17.09.2026) ──
    #
    # Was eine Entladung wert ist, ist der Bezug, den sie **in ihrer
    # Stunde** vermeidet. Bewertet wurde sie bis hierher mit dem
    # Lebensdauer-Ø des Bezugs — bei einem Flex-Tarif systematisch zu
    # niedrig, denn entladen wird abends, wenn der Strom teuer ist.
    #
    # ⭐ **Der Wert gilt BEIDE Anteile** (Entscheid Gernot, 17.09.2026):
    # PV-Anteil (Entladung gegen Einspeisevergütung) und Netz-Anteil
    # (Arbitrage) teilen sich dieselbe Nutzenseite. Nur den Netz-Anteil
    # umzustellen hieße, zwei Auflösungen in eine Kachel zu schreiben —
    # genau der Widerspruch, gegen den P-5 steht.
    #
    # Ohne Stundenpreise liefert der Helper `None`, und es bleibt beim
    # bisherigen Lebensdauer-Ø: Für Festpreis-Anlagen bewegt sich damit
    # keine Zahl (SOLL §10, Prüfstein 2).
    _entladewert = (
        eff_ladepreis.entladewert_cent if eff_ladepreis is not None else None
    )
    if paar.entladung_kwh is None:
        return None, arbitrage_avg_preis
    _sp = berechne_speicher_ersparnis(
        entladung_kwh=paar.entladung_kwh,
        bezug_preis_cent=(
            _entladewert if _entladewert is not None else ctx.eff_strompreis_cent
        ),
        einspeise_verg_cent=ctx.eff_einspeise_cent,
        ladung_netz_kwh=paar.netzladung_kwh,
        # Nur ein ERMITTELTER η darf die Netz-/PV-Aufteilung steuern; ohne
        # ihn greift der dokumentierte Default (95 %). Vorher konnte hier
        # ein Wert über 100 % einlaufen und den Netz-Anteil aufblähen.
        **({"wirkungsgrad_prozent": effizienz} if effizienz else {}),
        # `is not None`, nicht `> 0` (P-8): Ein Ladepreis von 0 ct ist ein
        # Wert — und der Fall mit dem GRÖSSTEN Arbitrage-Gewinn.
        lade_preis_cent=ladepreis_fuer_gewinn,
    )
    return _sp, arbitrage_avg_preis


def _tep_kpis(zusammenfassung: dict, eff_ladepreis, eta_ist, params) -> None:
    """Die optionalen TEP-KPIs (Etappe C, #264) an die Zusammenfassung hängen — Schlüsselfolge wie bisher (RF-30)."""
    # Etappe C (#264): TEP-basierte KPIs fürs UI — effektiver Ladepreis
    # mit Quellen-Transparenz (C1/C4), SoC-korrigierter η-IST + Degradations-
    # Alarm (C3). Felder sind optional; das Frontend fällt sonst auf die
    # bestehenden Werte (arbitrage_avg_preis_cent, effizienz_prozent) zurück.
    if eff_ladepreis is not None:
        zusammenfassung['effektiver_ladepreis_cent'] = (
            round(eff_ladepreis.effektiver_ladepreis_cent, 2)
            if eff_ladepreis.effektiver_ladepreis_cent is not None else None
        )
        zusammenfassung['effektiver_ladepreis_quelle'] = eff_ladepreis.quelle
        if eff_ladepreis.quelle == "datenbasis-zu-duenn":
            zusammenfassung['ladepreis_abdeckung_prozent'] = round(
                eff_ladepreis.abdeckung_prozent, 0
            )
    if eta_ist is None:
        return
    # N-571: param_zahl — round("") eines geleerten Felds beendete
    # sonst Komponenten → Speicher mit TypeError/500.
    wirkungsgrad_param = param_zahl(
        params,
        PARAM_SPEICHER["WIRKUNGSGRAD_PROZENT"],
        PARAM_SPEICHER_DEFAULTS["wirkungsgrad_prozent"],
    )
    zusammenfassung['ist_wirkungsgrad_prozent'] = (
        round(eta_ist.wirkungsgrad_prozent, 1)
        if eta_ist.wirkungsgrad_prozent is not None else None
    )
    zusammenfassung['wirkungsgrad_quelle'] = eta_ist.quelle
    zusammenfassung['param_wirkungsgrad_prozent'] = round(wirkungsgrad_param, 1)
    if eta_ist.wirkungsgrad_prozent is not None:
        zusammenfassung['eta_degradation_alarm'] = ist_eta_degradation_alarm(
            ist_wirkungsgrad_prozent=eta_ist.wirkungsgrad_prozent,
            param_wirkungsgrad_prozent=wirkungsgrad_param,
        )


def _hub_kacheln(zusammenfassung: dict, paar: SpeicherPaarSummen, *, ladung_vollstaendig: bool) -> None:
    """Päckchen BB (Z-Client-Halt H1): die drei Kacheln des Speicher-Hubs, die bis dahin der Client rechnete
    (``komponentenAdapter.tsx``) — aus den **gerundeten** Feldern der Zusammenfassung, wie der Client sie las, damit die
    Anzeige bitgleich bleibt: «Verlust» = Ladung − Entladung (ungeklemmt), «Netzladung-Kosten» = Netzladung × Ø-Ladepreis
    (``effektiver_ladepreis_cent``, sonst ``arbitrage_avg_preis_cent``; ohne Preis ``None``), Segment «PV-Ladung» =
    Ladung − Netzladung.

    «Verlust» über die Paar-Monate (R-Q, ``speicher_paar_summen``, gerundet wie die Kopf-Summen — trägt jeder Monat
    beide Mengen, dieselbe Zahl wie aus den Kopf-Summen); ohne einen Paar-Monat kein Wert. Fall HP-2 (Lauf 5): trägt
    eine Zeile keine Ladung (``ladung_vollstaendig``), ist «PV-Ladung» eine Differenz ungleicher Teilsummen — kein
    Wert."""
    ladung = zusammenfassung['gesamt_ladung_kwh']
    netz = zusammenfassung['arbitrage_kwh']
    preis = zusammenfassung.get('effektiver_ladepreis_cent')
    if preis is None:
        preis = zusammenfassung['arbitrage_avg_preis_cent']
    zusammenfassung['verlust_kwh'] = (
        speicher_verlust_kwh(round(paar.ladung_kwh, 1), round(paar.entladung_kwh, 1)) if paar.monate else None
    )
    zusammenfassung['netzladung_kosten_euro'] = netzladung_kosten_euro(netz, preis)
    zusammenfassung['pv_ladung_kwh'] = speicher_pv_ladung_kwh(ladung, netz) if ladung_vollstaendig else None


def _jahresbilanz(
    monatsreihe: list[SpeicherMonatsWert], ohne_zeile: list[tuple[int, int]] = (),
) -> list[SpeicherJahresWert]:
    """Σ der Monatsreihe je Jahr (Reihenfolge der Reihe), Verlust über den Layer (nie < 0), aufsteigend nach Jahr.

    Die Summen zählen die Monate mit Wert, ohne einen davon kein Wert (Harte Regel Nr. 6); der Verlust ist eine
    Differenz — trägt ein Monat des Jahres keine Ladung oder keine Entladung, hat das Jahr keinen (Fall HP-2).
    ``ohne_zeile``: erwartete Monate ohne Zeile des Speichers (``_monate_ohne_zeile``) — ihr Jahr ist unvollständig;
    ein Jahr, in dem jeder Monat fehlt, hat keine Zeile (ohne Monat mit Wert wäre jede Summe erfunden)."""
    summen: dict[int, list] = {}
    for mw in monatsreihe:
        y = summen.setdefault(mw.jahr, [None, 0, None, None, False])
        if mw.ladung_kwh is not None:
            y[0] = (y[0] or 0) + mw.pv_ladung_kwh
            y[3] = (y[3] or 0) + mw.ladung_kwh
        y[1] += mw.netzladung_kwh
        if mw.entladung_kwh is not None:
            y[2] = (y[2] or 0) + mw.entladung_kwh
        if mw.ladung_kwh is None or mw.entladung_kwh is None:
            y[4] = True
    for jahr, _monat in ohne_zeile:
        if jahr in summen:
            summen[jahr][4] = True
    return [
        SpeicherJahresWert(
            jahr=jahr, pv_ladung_kwh=pv, netzladung_kwh=netz, entladung_kwh=ent, ladung_gesamt_kwh=lad,
            verlust_kwh=speicher_verlust_kwh(lad, ent, nur_positiv=True) if not luecke else None,
            unvollstaendig=luecke,
        )
        for jahr, (pv, netz, ent, lad, luecke) in sorted(summen.items())
    ]


#: Die Zeilen des Symbols «siehe Daten-Checker» am Speicher-Hub, je Befund eine (Monate angehängt).
ZEILE_BEFUND: dict[str, str] = {
    "geraet_feld_fehlt_monate": "Speicher-Ladung fehlt",
    "md_geraet_entladung_fehlt": "Speicher-Entladung fehlt",
}


def _erwartete_monate_des_speichers(ctx: _SpeicherKontext, speicher) -> list[tuple[int, int]]:
    """Die Monate, für die der Daten-Checker eine Ladung des Speichers erwartet (Befund ``geraet_feld_fehlt_monate``).

    Die Monatsmenge ist die des Checkers selbst (``daten_checker._helpers.erwartete_monate``: jede Monatszeile der
    Anlage ab der Anschaffung); geprüft werden dort nur Geräte, die heute aktiv sind (``stammdaten.py``,
    ``ist_aktiv_an(heute)``) — für ein anderes Gerät erwartet der Checker keinen Monat.
    """
    if not speicher.ist_aktiv_an(date.today()):
        return []
    return erwartete_monate(speicher, ctx.anlage_monatsdaten)


def _monate_ohne_zeile(
    erwartet: list[tuple[int, int]], hub_reihe: list[tuple[int, int, Optional[float], Optional[float], float]],
) -> list[tuple[int, int]]:
    """Die erwarteten Monate, für die der Speicher keine Zeile hat — der Wert fehlt (Harte Regel Nr. 2 b)."""
    zeilen = {(jahr, monat) for jahr, monat, *_ in hub_reihe}
    return [m for m in erwartet if m not in zeilen]


def _monate_mit_befund(
    ctx: _SpeicherKontext, speicher, hub_reihe: list[tuple[int, int, Optional[float], Optional[float], float]],
    erwartet: list[tuple[int, int]],
) -> dict[int, dict[str, list[str]]]:
    """Die Monate ohne Ladung bzw. ohne Entladung, die ein Befund nennt: ``{jahr: {code: ["MM/JJJJ", …]}}``.

    Liest die Reihe des Hubs (``_speicher_summen``: Ladung und Entladung je Monat, ``None`` ohne Schlüssel), nicht die
    Monatszeilen selbst.

    Ein Symbol «siehe Daten-Checker» (Style-Guide A7) steht nur, wo ein Befund den Monat nennt:

    * ``geraet_feld_fehlt_monate`` (Feld «Speicher-Ladung»): jeder Monat der Menge des Checkers
      (``_erwartete_monate_des_speichers``), dessen Zeile keine Ladung trägt oder der keine Zeile hat;
    * ``md_geraet_entladung_fehlt`` (``monatsdaten_plausibilitaet._speicher_index``): die Zeile trägt keine Entladung,
      aber eine Ladung über 0, die Anlage hat für den Monat eine Monatszeile, der Speicher ist nicht abgeschaltet
      (``aktiv``); die Monate des Hubs sind schon auf die Betriebszeit gefiltert.

    Eine Zeile ohne Entladung mit Ladung 0 oder ohne Ladung nennt kein Befund — dort steht «—» ohne Symbol.
    """
    anlage_monate = {(md.jahr, md.monat) for md in ctx.anlage_monatsdaten}
    erwartet_menge = set(erwartet)
    zeile_je_monat = {(jahr, monat): (ladung, entladung) for jahr, monat, ladung, entladung, _n in hub_reihe}
    fehlt: dict[int, dict[str, list[str]]] = {}
    for jahr, monat in sorted(erwartet_menge | set(zeile_je_monat)):
        ladung, entladung = zeile_je_monat.get((jahr, monat), (None, None))
        text = f"{monat:02d}/{jahr}"
        if ladung is None and (jahr, monat) in erwartet_menge:
            fehlt.setdefault(jahr, {}).setdefault("geraet_feld_fehlt_monate", []).append(text)
        if (entladung is None and ladung is not None and float(ladung) > 0 and speicher.aktiv
                and (jahr, monat) in anlage_monate):
            fehlt.setdefault(jahr, {}).setdefault("md_geraet_entladung_fehlt", []).append(text)
    return fehlt


def _verweise(je_code: dict[str, list[str]]) -> list[BefundVerweisResponse]:
    """Je Befund eine Zeile mit seinen Monaten (Schwere beider Befunde: Warnung)."""
    from backend.services.daten_checker.kategorien import CheckSeverity

    return [
        BefundVerweisResponse(
            code=code, schwere=CheckSeverity.WARNING.value,
            zeile=f"{ZEILE_BEFUND[code]}: {', '.join(monate)} — siehe Daten-Checker.",
        )
        for code, monate in je_code.items()
    ]


def _verweise_kopf(fehlt: dict[int, dict[str, list[str]]]) -> list[dict]:
    """Die Verweise des Kopfs: je Befund eine Zeile mit den Monaten aller Jahre, aufsteigend."""
    alle: dict[str, list[str]] = {}
    for jahr in sorted(fehlt):
        for code, monate in fehlt[jahr].items():
            alle.setdefault(code, []).extend(monate)
    return [v.model_dump() for v in _verweise(alle)]


def _monatsreihe(
    hub_reihe: list[tuple[int, int, Optional[float], Optional[float], float]], kapazitaet: Optional[float],
) -> list[SpeicherMonatsWert]:
    """Die Monatsreihe aus denselben Werten, die die Kopfzahlen summieren (N-641, N-642).

    Die Vollzyklen je Monat folgen der Kopf-Regel wörtlich: ``berechne_vollzyklen`` (Entladung ÷ Kapazität, Layer-SoT)
    und ``0`` für einen Monat mit Entladung 0 (die Zeile des Monats trägt den Wert), aber ``None``, wenn keine Kapazität gepflegt ist (N127 — „unbekannt",
    nicht „nie zyklisiert") oder der Monat keine Entladung trägt (Harte Regel Nr. 2 b). Der Layer ist linear in der
    Entladung, Σ Monate mit Wert = Kopf ``vollzyklen``.
    """
    return [
        SpeicherMonatsWert(
            jahr=jahr,
            monat=monat,
            ladung_kwh=ladung,
            entladung_kwh=entladung,
            netzladung_kwh=netz,
            pv_ladung_kwh=max(0.0, ladung - netz) if ladung is not None else None,
            vollzyklen=berechne_vollzyklen(entladung, kapazitaet) if kapazitaet is not None else None,
        )
        for jahr, monat, ladung, entladung, netz in hub_reihe
    ]
