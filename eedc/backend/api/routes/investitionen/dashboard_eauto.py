"""Komponenten-Dashboard E-Auto.

GET /api/investitionen/dashboard/e-auto/{anlage_id}
"""
# Reiner Umzug aus `api/routes/investitionen/dashboards.py` (18.09.2026, Vorlage 6 des Refactorings grosser
# Dateien): Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `dashboards.py` haengt den Router an der
# bisherigen Stelle ein und exportiert die Namen weiter, die Aufrufer und Tests bisher von dort importierten.

from dataclasses import dataclass, field
from typing import Optional, Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from backend.api.deps import get_db
from backend.utils.investition_value import param_zahl
from backend.models.investition import Investition, InvestitionTyp, InvestitionMonatsdaten
from backend.models.monatsdaten import Monatsdaten
from backend.api.routes.strompreise import (
    lade_tarife_fuer_anlage,
    resolve_einspeiseverguetung_cent,
    resolve_strompreis_for_komponente,
)
from backend.core.investition_parameter import (
    fahrzeugart,
    ist_dienstlich,
    ist_gast_eauto,
    ist_plug_in_hybrid,
    km_des_monats,
)
from backend.services.eauto_wirtschaftlichkeit import (
    ART_GEMESSEN,
    ART_REST,
    ART_SCHAETZUNG,
    QUELLE_NULL,
    berechne_eauto_ersparnis_periode,
    dienstliche_ladung_der_zeile,
    emob_extern_im_monat,
    emob_heimladung_im_monat,
    emob_pv_hat_wert_im_monat,
    monate_des_autos,
)
from backend.core.berechnungen.pv_anteil_ladung import pv_anteil_prozent
from backend.core.wirtschaftlichkeit_defaults import EXTERNE_LADUNG_DEFAULT_EURO_KWH
from backend.services.emob_kontext import lade_emob_kontext
from backend.services.finanz_zeilen import ev_preis_je_monat
from backend.core.berechnungen.speicher_wirtschaftlichkeit import berechne_v2h_ersparnis
from backend.core.calculations import CO2_FAKTOR_BENZIN_KG_LITER, CO2_FAKTOR_STROM_KG_KWH
from backend.core.berechnungen import eauto_effizienz_100km, eauto_effizienz_zeitraum
from backend.api.routes.investitionen.crud import InvestitionResponse
from backend.api.routes.investitionen.dashboard_basis import InvestitionMonatsdatenResponse, _gewichtete_monatspreise

router = APIRouter()


class EAutoDashboardResponse(BaseModel):
    """E-Auto Dashboard Daten."""
    investition: InvestitionResponse
    monatsdaten: list[InvestitionMonatsdatenResponse]
    zusammenfassung: dict[str, Any]


def _speicher_addieren(summe, entscheid, inv_id: int):
    """N-569-Ergänzung: „davon aus dem Speicher" des Monats zur Summe — ``None`` bleibt
    ``None``, solange kein Monat eine Aussage hat (ohne Speicherzähler keine Unterzeile)."""
    a = entscheid.je_auto.get(inv_id) if entscheid is not None else None
    if a is None or a.speicher_kwh is None:
        return summe
    return (summe or 0.0) + a.speicher_kwh


def _bloecke_kennzeichnen(d: dict, entscheid, inv_id: int) -> None:
    """N-555 Stufe 3 (Auftrag S3-4): ein Monat, dessen Heimladung aus Ladeblöcken stammt, sagt
    es — „aus n Ladevorgängen" (Sprünge über der Kleinstgrenze, D-4) und, wenn ein Vorgang
    die Wallbox-Stunden nicht deckt (``stunden_gedeckt`` < 0,95), wie viele. Die Menge selbst
    steht schon aus dem Entscheid in ``ladung_*`` (Σ monatsverteilter Sprünge, G2)."""
    a = entscheid.je_auto.get(inv_id) if entscheid is not None else None
    if a is not None and a.speicher_kwh:
        # N-569-Ergänzung: davon aus dem Speicher (Teil von `ladung_pv_kwh`).
        d['ladung_speicher_kwh'] = round(a.speicher_kwh, 2)
    bm = (entscheid.bloecke_je_auto.get(inv_id) if entscheid is not None else None)
    if bm is None:
        # Teil 2t (Punkt 4): im Monat eines Wechsels kommt die Menge aus den Tagen; die Ladevorgänge der Tage, an denen der
        # Fahrzeug-Zähler gemessen hat, bleiben stehen (ohne «aus Ladevorgängen»).
        v = (getattr(entscheid, "vorgaenge_je_auto", None) or {}).get(inv_id) if entscheid is not None else None
        if v is not None and v.ladevorgaenge:
            d['ladevorgaenge_bloecke'] = v.ladevorgaenge
            if v.ladevorgaenge_ungedeckt:
                d['ladevorgaenge_ungedeckt'] = v.ladevorgaenge_ungedeckt
        return
    d['ladung_aus_bloecken'] = True
    d['ladevorgaenge_bloecke'] = bm.ladevorgaenge
    if bm.ladevorgaenge_ungedeckt:
        d['ladevorgaenge_ungedeckt'] = bm.ladevorgaenge_ungedeckt

# ── RF-16 (Serie „Funktion vor Datei", 13.10.2026): `get_eauto_dashboard` ist ein Orchestrator ──────────────────
# Er lädt, was alle Autos der Anfrage teilen (Tarif, Investitionen, Monatszeilen, E-Mob-Kontext, Anlagen-Monate —
# in dieser Reihenfolge, sie ist die SQL-Folge der Route), und baut je Auto die Karte über `_dashboard_eines_autos`.
# Die Phasen darunter sind wortgleich umgezogen; Zustand reist in `_HubKontext` (je Anfrage) und `_AutoSummen`
# (je Auto). Die Lader bleiben hier, weil die Wächter P8 (Tarif ohne Stichtag) und P10 (IMD-Lader, Phase →
# Lader) sie an diesem Namen führen.


@dataclass
class _HubKontext:
    """Was alle E-Autos EINER Anfrage teilen — im Orchestrator geladen, von den Phasen nur gelesen."""
    anlage_id: int
    strompreis_cent: Optional[float]
    allgemein_tarif: Any
    einspeise_verg_fallback_cent: Optional[float]
    md_by_inv: dict[int, list]
    emob_ctx: Any
    emob_daten_by_md: dict
    anlage_md: dict[tuple[int, int], Any]
    benzinpreis_lookup: dict[tuple[int, int], Optional[float]]
    ev_tarif_cache: dict


@dataclass
class _AutoSummen:
    """Summen und Monatsreihen EINES Autos — die Kopfzahlen sind ihre Σ (Kachel = Σ Tabelle, N-564)."""
    # Zusammenfassung berechnen
    gesamt_km: float = 0
    gesamt_verbrauch: float = 0
    gesamt_pv_ladung: float = 0
    gesamt_netz_ladung: float = 0
    gesamt_extern_ladung: float = 0
    gesamt_extern_kosten: float = 0
    gesamt_v2h: float = 0
    # N-878 (E-11b): Nenner des PV-Anteils nur aus Monaten mit PV-Wert (oder ohne Heimladung) — Heim bzw. Heim + Extern.
    ohne_pv_wert: bool = False
    heim_mit_pv_wert: float = 0
    gesamt_mit_pv_wert: float = 0
    # N-569-Ergänzung: davon aus dem Speicher (Teil der PV-Heimladung) — nur Ausweis.
    gesamt_speicher: Optional[float] = None
    # #260: km pro Monat sammeln, damit berechne_eauto_ersparnis_periode
    # mit dem jeweils gültigen Monats-Benzinpreis rechnen kann.
    km_pro_monat: list[tuple[int, int, float]] = field(default_factory=list)
    # ADR-002/P8: Gewichte je Monat mitführen, um den Tarif über die
    # tatsächlich gültigen Monatstarife zu mitteln statt über den heutigen.
    netz_pro_monat: dict[tuple[int, int], float] = field(default_factory=dict)
    km_gewichte: dict[tuple[int, int], float] = field(default_factory=dict)
    # ⭐ N-672: die PV-Ladung je Monat — Gewicht des Preises, mit dem sie belastet wird.
    pv_pro_monat: dict[tuple[int, int], float] = field(default_factory=dict)
    # N-555 Stufe 2: Heimladung je Monat nach dem Entscheid der einen Funktion
    # (`entscheid.je_auto`) — gemessen, Anteil am Rest der Wallbox nach km (bei 0 km
    # zusammen gleich verteilt, E6), Schätzung aus dem Fahrverbrauch oder 0. Bis
    # 26.09.2026 verteilte dieser Hub die Wallbox-Monate mit EINEM km-Anteil über den
    # ganzen Zeitraum (`attribute_emob_pool_by_km`) — ein Auto, das in einem Monat viel
    # und im anderen wenig fuhr, bekam den Durchschnitt, und ein Auto mit eigener
    # Messung neben der Wallbox bekam trotzdem seinen km-Anteil statt seiner Werte.
    # N-557: kWh/100 km je Monat nach der Layer-Regel, der Zeitraum ist
    # Σ Monatswerte ÷ Σ km (`eauto_effizienz_zeitraum`).
    effizienz_monate: list = field(default_factory=list)
    # N-634: die Regel-3-Menge des Dienstwagens je Monat — dieselbe Zahl, die die Kachel
    # unten summiert, trägt auch seine Tabellenzeile (``(pv, netz, gemessen)``).
    dienst_je_monat: dict[tuple[int, int], tuple[float, float, bool]] = field(default_factory=dict)
    # N-728: das Extern-Paar ``(kWh, €)`` je Monat — Kopf und Zeilen lesen es von hier.
    extern_je_monat: dict[tuple[int, int], tuple[float, float]] = field(default_factory=dict)
    # E-16/E-19 Satz 3/4: die Monate eines Plug-in-Hybrids, deren km nicht erfasst sind
    # (`investition_parameter.km_des_monats` ⇒ None) — ihre Ladung bleibt in den Mengen, in die
    # Ersparnis, die CO₂-Ersparnis und den Verbrauch je 100 km gehen sie nicht ein.
    ohne_km: set[tuple[int, int]] = field(default_factory=set)
    # Der Fahrverbrauch der Monate mit erfassten km — Grundlage der CO₂-Ersparnis (beim Elektroauto
    # = `gesamt_verbrauch`).
    verbrauch_bewertet: float = 0


@router.get("/dashboard/e-auto/{anlage_id}", response_model=list[EAutoDashboardResponse])
async def get_eauto_dashboard(
    anlage_id: int,
    strompreis_cent: Optional[float] = Query(None, description="Override: Strompreis (auto aus Wallbox-Tarif wenn leer)"),
    db: AsyncSession = Depends(get_db),
):
    """
    E-Auto Dashboard für eine Anlage.

    Zeigt alle E-Autos mit Monatsdaten, km-Statistik, PV-Anteil, Ersparnis.

    **Befund F-7 der Drift-Inventur 2026-07-31**, hier behoben: diese Datei
    enthielt keinen einzigen ``ist_dienstlich``-Aufruf, während Cockpit,
    Aussichten, Jahresbericht-PDF und HA-Export das Flag längst führen
    ([[feedback_dienstwagen_alle_checks]]). Ein dienstlich geladenes Fahrzeug
    erschien im Komponenten-Hub als **private** Ersparnis.

    Zwei Wirkungen, bewusst getrennt:

    1. **Der Pool wird privat gebildet.** Ein Dienstwagen und eine dienstliche
       Wallbox gehen nicht mehr in den Topf ein (seit N-728 der Kontext ``lade_emob_kontext``) — sonst
       zieht ihre Ladung die km-anteilige Attribution der privaten Fahrzeuge
       nach oben. Das ist derselbe Schnitt, den die Monats-Fakten-Schicht
       macht (``EmobFakten``: gefiltert, aber als ``dienstlich_*`` getrennt
       ausgewiesen statt verworfen).
    2. **Die Karte bleibt, die Ersparnis nicht.** Das Fahrzeug ist registriert
       und seine physischen Größen (km, Ladung, PV-Anteil, V2H) sind gemessen —
       es zu verstecken wäre ein Lösch-Feature
       ([[feedback_reparatur_statt_loesch_features]]). Die Euro- und
       CO₂-Ersparnis steht auf 0 und die Zusammenfassung trägt ``dienstlich``,
       damit die Oberfläche den Grund nennen kann statt eine stille Null zu
       zeigen.
    """
    # Wallbox-Tarif laden (E-Auto lädt über Wallbox)
    tarife = await lade_tarife_fuer_anlage(db, anlage_id)
    wallbox_tarif = tarife.get("wallbox")
    allgemein_tarif = tarife.get("allgemein")
    strompreis_cent = strompreis_cent or resolve_strompreis_for_komponente(tarife, "wallbox")
    # Einspeisevergütung für V2H-Spread-Berechnung (Drift-Audit D). Nur der
    # FALLBACK — der bewertete Wert kommt je E-Auto aus `_gewichtete_monats-
    # preise` unten, weil der Spread sonst einen Monatspreis gegen die heutige
    # Vergütung rechnet (ADR-002/P8, beide Seiten).
    einspeise_verg_fallback_cent = resolve_einspeiseverguetung_cent(tarife)

    # E-Autos laden — Issue #123: Dashboard ist historische Übersicht,
    # stillgelegte E-Autos bleiben mit ihrer Historie sichtbar.
    inv_result = await db.execute(
        select(Investition)
        .where(Investition.anlage_id == anlage_id)
        .where(Investition.typ == InvestitionTyp.E_AUTO.value)
    )
    eautos = inv_result.scalars().all()

    if not eautos:
        return []

    # Batch-Query: E-Auto-Monatsdaten + Wallbox-Monatsdaten auf einmal laden
    # (#262 junky84: evcc-Portal-Import schreibt Ladedaten in die Wallbox-
    # Investition; ohne diesen Pool sähe das E-Auto-Dashboard nichts).
    eauto_ids = [e.id for e in eautos]
    wallbox_result = await db.execute(
        select(Investition)
        .where(Investition.anlage_id == anlage_id)
        .where(Investition.typ == InvestitionTyp.WALLBOX.value)
    )
    wallboxen = wallbox_result.scalars().all()
    wallbox_ids = [w.id for w in wallboxen]

    all_md_result = await db.execute(
        select(InvestitionMonatsdaten)
        .where(InvestitionMonatsdaten.investition_id.in_(eauto_ids + wallbox_ids))
        .order_by(InvestitionMonatsdaten.investition_id, InvestitionMonatsdaten.jahr, InvestitionMonatsdaten.monat)
    )
    all_monatsdaten = all_md_result.scalars().all()
    md_by_inv: dict[int, list] = {}
    for md in all_monatsdaten:
        md_by_inv.setdefault(md.investition_id, []).append(md)

    # F-7: der Pool ist eine PRIVATE Größe. Ein dienstlich geladenes Fahrzeug gehört nicht hinein — sonst verteilt
    # der km-Anteil seine Ladung auf die privaten Fahrzeuge und überhöht deren Ersparnis. Seit N-728 trägt das der
    # Kontext unten allein (`lade_emob_kontext` baut den Topf aus den privaten Zeilen).

    # F-16 + N-555: der Kontext der einen Funktion (`services/emob_kontext.py`) — die
    # Zeilen mit abgeleitetem PV-Anteil (Phase 5, je Zeile), der Entscheid je Monat mit
    # Dienstwagen, dienstlicher Wallbox, Herkunft von „Heim: gesamt" und den Quellen des
    # laufenden Monats. Dieser Hub liest `InvestitionMonatsdaten` direkt (P10-Restschuld).
    _kontext = await lade_emob_kontext(
        db, anlage_id, [*eautos, *wallboxen], all_monatsdaten,
    )
    emob_ctx = _kontext.ctx
    emob_daten_by_md = _kontext.daten

    # ⭐ N-728 (12.10.2026): die EXTERNE Ladung je Monat über `emob_extern_im_monat` (Topf-Regel
    # `waehle_extern_paar` mit dem km-Anteil des Monats am Extern der Wallbox-Zeilen) — dieselbe Funktion wie
    # HA-Export und Aussichten. Bis dahin stand hier ein Pool über den GANZEN Zeitraum
    # (`compute_emob_pool_attribution`), aus dem der Kopf das Paar EINMAL wählte, während Verlauf, Tabelle und
    # Jahresvergleich das rohe `ladung_extern_kwh` der Zeilen des Autos lasen (Kopf 0 gegen Σ Reihe 80, Altbestand an
    # der Wallbox 40 gegen 0). Jetzt trägt jede Zeile das gewählte Paar, und der Kopf ist ihre Summe.

    # #260 (NongJoWo): Benzinpreis pro Monat aus Anlage.monatsdaten (EU
    # Weekly Oil Bulletin, seit v3.17.0) — vorher zog dieses Dashboard nur
    # einen statischen Default 1.65 €/L und driftete damit gegen die
    # Cockpit-Übersicht, die seit v3.17.0 monatlich rechnet.
    anlage_md_result = await db.execute(
        select(Monatsdaten).where(Monatsdaten.anlage_id == anlage_id)
    )
    _anlage_md = {(md.jahr, md.monat): md for md in anlage_md_result.scalars().all()}
    benzinpreis_lookup: dict[tuple[int, int], Optional[float]] = {
        k: md.kraftstoffpreis_euro for k, md in _anlage_md.items()
    }
    # N-672: ein Tarif-Cache für die Preise der Eigenverbrauchs-Ersparnis aller Fahrzeuge dieser Anfrage.
    _ev_tarif_cache: dict = {}

    kx = _HubKontext(
        anlage_id=anlage_id,
        strompreis_cent=strompreis_cent,
        allgemein_tarif=allgemein_tarif,
        einspeise_verg_fallback_cent=einspeise_verg_fallback_cent,
        md_by_inv=md_by_inv,
        emob_ctx=emob_ctx,
        emob_daten_by_md=emob_daten_by_md,
        anlage_md=_anlage_md,
        benzinpreis_lookup=benzinpreis_lookup,
        ev_tarif_cache=_ev_tarif_cache,
    )
    dashboards = []
    for eauto in eautos:
        dashboards.append(await _dashboard_eines_autos(db, kx, eauto))

    return dashboards


def _emob_daten_von(emob_daten_by_md: dict, inv, md) -> dict:
    """Die Zeile mit abgeleitetem PV-Anteil — Fallback ist das Original.

    Der Fallback greift für Monate außerhalb der Laufzeit (sie gehören nicht in den
    Entscheid, F-7 / [[feedback_dienstwagen_alle_checks]]); dienstliche Zeilen stehen
    unverändert im Kontext.
    """
    return emob_daten_by_md.get(
        (inv.id, md.jahr, md.monat), md.verbrauch_daten or {}
    )


async def _dashboard_eines_autos(db: AsyncSession, kx: _HubKontext, eauto) -> EAutoDashboardResponse:
    """Die Karte EINES E-Autos: Summen der Monate → Monate ohne Zeile → Kopfzahlen → Tabelle (Reihenfolge = SQL-Folge)."""
    # F-7: dienstlich = die Mengen sind gemessen, die Ersparnis ist keine
    # private. Steuert unten die Pool-Attribution und die Euro-/CO₂-Zeilen.
    dienstlich = ist_dienstlich(eauto)
    # E-15: ein Gastfahrzeug zeigt nur seine geladenen kWh — keine km, keine Ersparnis.
    gast = ist_gast_eauto(eauto)

    # Issue #153 / #155 / #236: SoT-Filter inkl. stilllegungsdatum
    monatsdaten = [
        md for md in kx.md_by_inv.get(eauto.id, [])
        if eauto.ist_aktiv_im_monat(md.jahr, md.monat)
    ]

    s = _summen_der_monate(kx, eauto, dienstlich, monatsdaten, gast)
    monate_ohne_zeile = _monate_ohne_zeile(kx, eauto, dienstlich or gast, monatsdaten, s)
    zusammenfassung = await _zusammenfassung(db, kx, eauto, dienstlich, monatsdaten, s, gast)
    monatsdaten_response = _tabellen_zeilen(kx, eauto, dienstlich, monatsdaten, s, gast)
    _zeilen_aus_rest(kx, eauto, monate_ohne_zeile, monatsdaten_response)

    return EAutoDashboardResponse(
        investition=eauto,
        monatsdaten=monatsdaten_response,
        zusammenfassung=zusammenfassung,
    )


def _summen_der_monate(
    kx: _HubKontext, eauto, dienstlich: bool, monatsdaten: list, gast: bool = False,
) -> _AutoSummen:
    """Die Monatsschleife: km, Fahrverbrauch, Heimladung (PV/Netz), Extern-Paar, V2H und kWh/100 km je Monat."""
    s = _AutoSummen()
    for md in monatsdaten:
        # F-16: mit abgeleitetem PV-Anteil, wo keiner gepflegt ist.
        d = _emob_daten_von(kx.emob_daten_by_md, eauto, md)
        _entscheid = kx.emob_ctx.entscheide.get((md.jahr, md.monat))
        if gast:
            _gast_monat(s, eauto, md, _entscheid)
            continue
        # E-16/E-19: die km des Monats über die eine Regel (`km_des_monats`) — None heißt «nicht erfasst».
        km_erfasst = km_des_monats(eauto, d, md.jahr, md.monat)
        km_this = km_erfasst or 0.0
        if km_erfasst is None:
            s.ohne_km.add((md.jahr, md.monat))
        s.gesamt_km += km_this
        if km_this > 0:
            s.km_pro_monat.append((md.jahr, md.monat, km_this))
            s.km_gewichte[(md.jahr, md.monat)] = km_this
        s.gesamt_verbrauch += d.get('verbrauch_kwh', 0)
        if km_erfasst is not None:
            s.verbrauch_bewertet += d.get('verbrauch_kwh', 0) or 0
        pv, netz = _heimladung_des_monats(kx, eauto, dienstlich, s, md, d, km_this, _entscheid)
        s.gesamt_pv_ladung += pv
        s.gesamt_netz_ladung += netz
        if netz:
            s.netz_pro_monat[(md.jahr, md.monat)] = netz
        if pv and not dienstlich:
            s.pv_pro_monat[(md.jahr, md.monat)] = s.pv_pro_monat.get((md.jahr, md.monat), 0.0) + pv
        # Der Extern-Anteil an den Wallbox-Zeilen folgt den km der Verteilung wie der Rest (E-19 Satz 1,
        # `km_der_verteilung` = `km_this`; ein Dienstwagen behält sein Extern ohnehin).
        ext_kwh, ext_eur = _extern_des_monats(kx, dienstlich, km_this, md, d)
        # N-878: ein Dienstwagen behält die bisherige Rechnung (jeder Monat zählt).
        _pv_basis(s, pv + netz, ext_kwh, dienstlich or emob_pv_hat_wert_im_monat(
            kx.emob_ctx, eauto.id, md.jahr, md.monat, d))
        s.extern_je_monat[(md.jahr, md.monat)] = (ext_kwh, ext_eur)
        s.gesamt_extern_ladung += ext_kwh
        s.gesamt_extern_kosten += ext_eur
        s.gesamt_v2h += d.get('v2h_entladung_kwh', 0)
        if km_erfasst is not None:
            s.effizienz_monate.append(eauto_effizienz_100km(
                d.get('verbrauch_kwh', 0) or 0,
                pv + netz + ext_kwh,
                km_this,
            ))
    return s


def _gast_monat(s: _AutoSummen, eauto, md, _entscheid) -> None:
    """E-15/E-19 Satz 2: ein Gastfahrzeug trägt nur seine Zahl je Auto («Heim: gesamt», nach dem PV-Anteil der
    Wallbox geteilt) — aus dem Entscheid des Monats (`gast_je_auto`); ohne Zahl 0. Keine km, kein Extern, kein V2H."""
    a = _entscheid.gast_je_auto.get(eauto.id) if _entscheid is not None else None
    pv, netz = (a.pv_kwh, a.netz_kwh) if a is not None else (0.0, 0.0)
    s.gesamt_pv_ladung += pv
    s.gesamt_netz_ladung += netz
    _pv_basis(s, pv + netz, 0.0, a is not None and a.pv_hat_wert)
    s.ohne_km.add((md.jahr, md.monat))


def _pv_basis(s: _AutoSummen, heim_kwh: float, extern_kwh: float, pv_hat_wert: bool) -> None:
    """N-878 (E-11b): ein Monat zählt in den Nenner des PV-Anteils, wenn sein PV-Teil einen Wert trägt oder er keine
    Heimladung hat (nichts aufzuteilen); ein Monat mit Heimladung ohne Wert zählt nicht («kein Wert», nicht 0 %)."""
    if pv_hat_wert or heim_kwh <= 0:
        s.heim_mit_pv_wert += heim_kwh
        s.gesamt_mit_pv_wert += heim_kwh + extern_kwh
    else:
        s.ohne_pv_wert = True


def _heimladung_des_monats(
    kx: _HubKontext, eauto, dienstlich: bool, s: _AutoSummen, md, d: dict, km_this, _entscheid,
) -> tuple[float, float]:
    """Heimladung ``(pv, netz)`` des Monats — Dienstwagen nach Regel 3, privat nach dem Entscheid (`je_auto`)."""
    if dienstlich:
        # Regel 3: die dienstliche Menge DIESES Dienstwagens aus dem Entscheid —
        # seine Messung, sonst sein Fahrverbrauch als Netz; neben einer
        # dienstlichen Wallbox in Betrieb zählt sie nicht (die Wallbox ist dort
        # die dienstliche Ladung).
        _dl = (
            _entscheid.dienstlich_je_inv.get(eauto.id)
            if _entscheid is not None else None
        ) or dienstliche_ladung_der_zeile(d)
        if _entscheid is not None and eauto.id not in _entscheid.dienstlich_je_inv:
            pv = netz = 0.0
            s.dienst_je_monat[(md.jahr, md.monat)] = (0.0, 0.0, True)
        else:
            pv, netz = _dl.pv_kwh, _dl.netz_kwh
            s.dienst_je_monat[(md.jahr, md.monat)] = (pv, netz, _dl.gemessen)
    else:
        pv, netz = emob_heimladung_im_monat(
            kx.emob_ctx, eauto.id, km_this, md.jahr, md.monat, d,
        )
        s.gesamt_speicher = _speicher_addieren(s.gesamt_speicher, _entscheid, eauto.id)
    return pv, netz


def _extern_des_monats(kx: _HubKontext, dienstlich: bool, km_this, md, d: dict) -> tuple[float, float]:
    """Das Extern-Paar ``(kWh, €)`` des Monats."""
    # N-728: das Extern-Paar DIESES Monats — ein Dienstwagen schöpft nicht aus dem privaten Topf (F-7) und
    # behält seine Zeile.
    if dienstlich:
        ext_kwh = float(d.get('ladung_extern_kwh', 0) or 0)
        ext_eur = float(d.get('ladung_extern_euro', 0) or 0)
    else:
        ext_kwh, ext_eur = emob_extern_im_monat(kx.emob_ctx, km_this, md.jahr, md.monat, d)
    return ext_kwh, ext_eur


def _monate_ohne_zeile(
    kx: _HubKontext, eauto, dienstlich: bool, monatsdaten: list, s: _AutoSummen,
) -> list[tuple[int, int]]:
    """Monate ohne eigene Zeile, in denen das (private) Auto Rest der Wallbox bekommt — ihre Heimladung zählt mit."""
    # N-555 Stufe 2 (Konzept Regel 2 Schritt 3): Monate OHNE Zeile, in denen das Auto
    # Rest der Wallbox bekommt (Empfänger sind alle privaten Autos in Betrieb) — sonst
    # gingen Topf und Summe der Fahrzeuge auseinander. N-564: dieselbe Monatsmenge
    # bekommt unten die Tabelle — je Monat eine Zeile „aus Wallbox-Rest", damit Kachel
    # und Summe der Tabelle dieselbe Zahl ergeben (bis 26.09.2026 zeigte sie nur Zeilen).
    monate_ohne_zeile: list[tuple[int, int]] = []
    if not dienstlich:
        _mit_zeile = {(md.jahr, md.monat) for md in monatsdaten}
        for _j, _m, _ in monate_des_autos(kx.emob_ctx, eauto.id, {}):
            if (_j, _m) in _mit_zeile or not eauto.ist_aktiv_im_monat(_j, _m):
                continue
            monate_ohne_zeile.append((_j, _m))
            if km_des_monats(eauto, {}, _j, _m) is None:
                s.ohne_km.add((_j, _m))  # E-19 Satz 3: ein Hybrid ohne Zeile hat keine erfassten km
            pv, netz = emob_heimladung_im_monat(kx.emob_ctx, eauto.id, 0.0, _j, _m, {})
            _pv_basis(s, pv + netz, 0.0, emob_pv_hat_wert_im_monat(kx.emob_ctx, eauto.id, _j, _m, {}))
            s.gesamt_speicher = _speicher_addieren(
                s.gesamt_speicher, kx.emob_ctx.entscheide.get((_j, _m)), eauto.id,
            )
            s.gesamt_pv_ladung += pv
            s.gesamt_netz_ladung += netz
            if netz:
                s.netz_pro_monat[(_j, _m)] = netz
            if pv:
                s.pv_pro_monat[(_j, _m)] = s.pv_pro_monat.get((_j, _m), 0.0) + pv
    return monate_ohne_zeile


def _bewertete_mengen(s: _AutoSummen) -> tuple[float, float, float, dict, dict]:
    """E-16/E-19 Satz 3: ``(netz, pv, extern €, netz je Monat, pv je Monat)`` der Monate mit erfassten km — die
    Eingänge der Ersparnis. Ohne Monat ohne km (jedes Elektroauto) genau die Summen der Karte."""
    if not s.ohne_km:
        return s.gesamt_netz_ladung, s.gesamt_pv_ladung, s.gesamt_extern_kosten, s.netz_pro_monat, s.pv_pro_monat
    netz_pm = {k: v for k, v in s.netz_pro_monat.items() if k not in s.ohne_km}
    pv_pm = {k: v for k, v in s.pv_pro_monat.items() if k not in s.ohne_km}
    extern = sum(e for k, (_, e) in s.extern_je_monat.items() if k not in s.ohne_km)
    return sum(netz_pm.values()), sum(pv_pm.values()), extern, netz_pm, pv_pm


async def _zusammenfassung(
    db: AsyncSession, kx: _HubKontext, eauto, dienstlich: bool, monatsdaten: list, s: _AutoSummen,
    gast: bool = False,
) -> dict[str, Any]:
    """Die Kopfzahlen der Karte: Preise der Periode (P8), Ersparnis, V2H, Wallbox, CO₂ — Mengen = Σ Monate."""
    # N-555 F-5 / N-728: Extern nach der Topf-Regel steht oben je Monat (`extern_je_monat`) — Σ = Kopf.
    # E-15/E-16/E-19: bewertet wird ein privates Auto mit erfassten km in mindestens einem Monat; ein Gastfahrzeug
    # und ein Plug-in-Hybrid ohne erfasste km zeigen Ladung, aber keine Ersparnis (None, nicht 0).
    _monate = {(md.jahr, md.monat) for md in monatsdaten} | set(s.netz_pro_monat) | set(s.pv_pro_monat)
    bewertet = not gast and not (s.ohne_km and _monate <= s.ohne_km)
    netz_b, pv_b, extern_b, netz_pm_b, pv_pm_b = _bewertete_mengen(s)

    # ADR-002/P8: Tarif über die Monate der Periode mitteln — gewichtet mit der
    # Netzladung DIESES Autos je Monat (F-18). Seit N-555 Stufe 2 ist das seine
    # Menge aus dem Entscheid; vorher im Wallbox-Fall die Netzladung der ganzen
    # Wallbox je Monat (für ein Auto an der Wallbox dieselben Gewichte, für zwei
    # die falschen — der Preis des Monats, in dem das ANDERE Auto lud, zog mit).
    preis_gewichte = netz_pm_b
    # Ohne jede Netzladung (reines PV-Laden) bleibt km der einzige
    # Schlüssel, den es gibt — ein leeres Gewicht ergäbe den Fallback.
    if not preis_gewichte:
        preis_gewichte = s.km_gewichte
    _preise = await _gewichtete_monatspreise(
        db, kx.anlage_id, "wallbox",
        preis_gewichte,
        fallback_bezug=kx.strompreis_cent,
        fallback_einspeise=kx.einspeise_verg_fallback_cent,
    )
    eauto_strompreis_cent = _preise.bezug_cent
    eauto_einspeise_cent = _preise.einspeise_cent

    # Heim-Ladung (Wallbox) = PV + Netz
    gesamt_heim_ladung = s.gesamt_pv_ladung + s.gesamt_netz_ladung
    # Gesamt-Ladung = Heim + Extern
    gesamt_ladung = gesamt_heim_ladung + s.gesamt_extern_ladung
    # PV-Anteil nur auf Heim-Ladung bezogen bzw. auf Heim + Extern — N-878 (E-11b): nur Monate mit PV-Wert im Nenner;
    # tragen alle einen Wert, sind es die Summen oben (bitgleich). Ohne Ladung mit Wert None («—»), nicht 0 %.
    pv_anteil_heim = pv_anteil_prozent(
        s.gesamt_pv_ladung, s.heim_mit_pv_wert if s.ohne_pv_wert else gesamt_heim_ladung)
    pv_anteil_gesamt = pv_anteil_prozent(
        s.gesamt_pv_ladung, s.gesamt_mit_pv_wert if s.ohne_pv_wert else gesamt_ladung)

    # E-Auto-Ersparnis über die Periode mit per-Monat-Benzinpreis
    # (#260, NongJoWo): Σ km_monat × verbrauch × preis_monat aus dem
    # benzinpreis_lookup, statt einmaliger Multiplikation mit Default.
    params = eauto.parameter or {}
    # ⭐ N-672 (eine kWh ist einmal Geld): die PV-Ladung trägt den Preis, zu dem die Eigenverbrauchs-Ersparnis der
    # Anlage sie im selben Monat gutschreibt (Cockpit, Aussichten, HA-Export lesen denselben Builder). Der
    # PV-Anteil bleibt als Menge und Prozent in der Zusammenfassung — eine Information, kein eigener Geldposten.
    _ev_preise = await ev_preis_je_monat(
        db, kx.anlage_id, [(j, m, kx.anlage_md.get((j, m))) for (j, m) in pv_pm_b],
        tarif_cache=kx.ev_tarif_cache,
    )
    _allgemein_preis = (
        kx.allgemein_tarif.netzbezug_arbeitspreis_cent_kwh if kx.allgemein_tarif else eauto_strompreis_cent
    )
    eauto_result = berechne_eauto_ersparnis_periode(
        km_pro_monat=s.km_pro_monat,
        ladung_netz_kwh_gesamt=netz_b,
        ladung_pv_kwh_gesamt=0.0 if dienstlich else pv_b,
        pv_strompreis_cent=_allgemein_preis,
        monats_ev_preis_lookup=_ev_preise,
        pv_pro_monat=[(j, m, g) for (j, m), g in pv_pm_b.items()] or None,
        ladung_extern_euro_gesamt=extern_b,
        wallbox_strompreis_cent=eauto_strompreis_cent,
        eauto_parameter=params,
        monats_benzinpreis_lookup=kx.benzinpreis_lookup,
        # F-18: die Auflösung liegt im Layer — dieselbe Funktion, die
        # Cockpit, Aussichten und HA-Export rufen. Der Ø oben bleibt für
        # die Anzeige und den V2H-Spread.
        monats_strompreis_lookup=_preise.bezug_lookup,
        netz_pro_monat=[(j, m, g) for (j, m), g in preis_gewichte.items()],
    )
    benzin_kosten = eauto_result.benzin_kosten_euro
    heim_netz_kosten = s.gesamt_netz_ladung * eauto_strompreis_cent / 100
    strom_kosten_gesamt = eauto_result.strom_kosten_euro
    ersparnis_vs_benzin = eauto_result.ersparnis_euro
    benzin_verbrauch_100km = eauto_result.verwendeter_verbrauch_l_100km

    # V2H Ersparnis (Rückspeisung ins Haus, Drift-Audit D: Spread-Modell).
    # User kann `v2h_entlade_preis_cent` als expliziten Override pflegen;
    # ohne Override: Spread (Bezug − Einspeise) — die V2H-Energie hätte
    # alternativ eingespeist werden können.
    # N-571: param_zahl — `""` aus Import/Altbestand passierte das
    # `is not None` und beendete die Sicht mit TypeError/500; nicht
    # gepflegt ⇒ Spread-Modell (heutige Semantik).
    v2h_preis_override = param_zahl(params, 'v2h_entlade_preis_cent')
    if v2h_preis_override is not None:
        v2h_ersparnis = s.gesamt_v2h * v2h_preis_override / 100
    else:
        v2h_ersparnis = berechne_v2h_ersparnis(
            v2h_entladung_kwh=s.gesamt_v2h,
            bezug_preis_cent=eauto_strompreis_cent,
            einspeise_verg_cent=eauto_einspeise_cent,
        ).ersparnis_euro

    # Wallbox-Ersparnis: Was hätte externe Ladung gekostet?
    # Durchschnittlicher externer Preis (wenn vorhanden) oder kanon. Default.
    extern_preis_kwh = (
        s.gesamt_extern_kosten / s.gesamt_extern_ladung
        if s.gesamt_extern_ladung > 0
        else EXTERNE_LADUNG_DEFAULT_EURO_KWH
    )
    heim_ladung_als_extern = gesamt_heim_ladung * extern_preis_kwh
    heim_kosten_tatsaechlich = heim_netz_kosten  # PV ist kostenlos
    wallbox_ersparnis = heim_ladung_als_extern - heim_kosten_tatsaechlich

    # CO2 Ersparnis: Benzin vs. Strommix
    benzin_co2 = (s.gesamt_km / 100) * benzin_verbrauch_100km * CO2_FAKTOR_BENZIN_KG_LITER
    # E-16: nur der Fahrverbrauch der Monate mit erfassten km (beim Elektroauto der ganze); den Kraftstoff eines
    # Plug-in-Hybrids rechnet eedc nicht mehr (#331-Abzug entfallen).
    strom_co2 = s.verbrauch_bewertet * CO2_FAKTOR_STROM_KG_KWH
    co2_ersparnis = benzin_co2 - strom_co2

    # Ø Verbrauch (kWh/100 km) via zentralem Helper: gemessener verbrauch_kwh
    # hat Vorrang, sonst Näherung aus der Ladung (sonst zeigte die Karte 0,0,
    # wenn der User — korrekt — verbrauch_kwh nicht doppelt mappt). Quelle für
    # ehrliches UI-Label. Single Source: core/berechnungen/emob.py.
    # N-557 (Konzept Regel 10): Σ Monatswerte ÷ Σ km — jeder Monat nach der
    # Layer-Regel (gemessen vor Heim + Extern). Bis 25.09.2026 teilte die
    # Karte den Fahrverbrauch der Monate MIT Sensor durch die km ALLER Monate.
    eff = eauto_effizienz_zeitraum(s.effizienz_monate)

    # F-7: dienstlich gefahrene Kilometer sind keine private Ersparnis. Die
    # Mengen oben bleiben stehen (sie sind gemessen), die Bewertung fällt.
    if dienstlich:
        benzin_kosten = 0.0
        strom_kosten_gesamt = 0.0
        ersparnis_vs_benzin = 0.0
        v2h_ersparnis = 0.0
        wallbox_ersparnis = 0.0
        co2_ersparnis = 0.0
    if gast:
        # E-15: die Ladung eines Gastfahrzeugs gehört dem Gast — kein Heimladen-statt-Extern-Vorteil des Haushalts.
        wallbox_ersparnis = None
        v2h_ersparnis = 0.0

    return {
        'gesamt_km': round(s.gesamt_km, 0) if bewertet else None,
        'gesamt_verbrauch_kwh': round(s.gesamt_verbrauch, 1),
        'durchschnitt_verbrauch_kwh_100km': round(eff.wert, 1) if eff.wert is not None else None,
        'verbrauch_quelle': eff.quelle,
        # Ladung aufgeschlüsselt
        'gesamt_ladung_kwh': round(gesamt_ladung, 1),
        'ladung_heim_kwh': round(gesamt_heim_ladung, 1),
        'ladung_pv_kwh': round(s.gesamt_pv_ladung, 1),
        'ladung_netz_kwh': round(s.gesamt_netz_ladung, 1),
        'ladung_extern_kwh': round(s.gesamt_extern_ladung, 1),
        'ladung_extern_euro': round(s.gesamt_extern_kosten, 2),
        # PV-Anteile
        'pv_anteil_heim_prozent': round(pv_anteil_heim, 1) if pv_anteil_heim is not None else None,
        # N-569-Ergänzung (Anhang E): davon aus dem Speicher, in % der Heimladung — Teil
        # des PV-Anteils; `None` ohne Speicherzähler (keine Unterzeile). Nur Ausweis.
        'speicher_anteil_heim_prozent': (
            round(s.gesamt_speicher / gesamt_heim_ladung * 100, 1)
            if s.gesamt_speicher is not None and gesamt_heim_ladung > 0 and not dienstlich
            else None
        ),
        'pv_anteil_gesamt_prozent': round(pv_anteil_gesamt, 1) if pv_anteil_gesamt is not None else None,
        # V2H
        'v2h_entladung_kwh': round(s.gesamt_v2h, 1),
        'v2h_ersparnis_euro': round(v2h_ersparnis, 2),
        # Kosten-Vergleich
        'benzin_kosten_alternativ_euro': round(benzin_kosten, 2) if bewertet else None,
        # #260 NongJoWo: tatsächlich verwendeter (km-gewichteter) Benzinpreis
        # für den Ersparnis-Tooltip — monatlich-dynamisch (EU Oil Bulletin)
        # mit Fallback auf Investitions-Parameter/Default.
        'verwendeter_benzinpreis_euro': round(eauto_result.verwendeter_benzinpreis_euro, 2) if bewertet else None,
        'strom_kosten_heim_euro': round(heim_netz_kosten, 2),
        'strom_kosten_extern_euro': round(s.gesamt_extern_kosten, 2),
        # ⭐ N-672: die PV-Ladung zum Preis der Eigenverbrauchs-Ersparnis — Teil von `strom_kosten_gesamt_euro`.
        'strom_kosten_pv_euro': round(0.0 if dienstlich else eauto_result.pv_ladung_kosten_euro, 2) if bewertet else None,
        'strom_kosten_gesamt_euro': round(strom_kosten_gesamt, 2) if bewertet else None,
        'ersparnis_vs_benzin_euro': round(ersparnis_vs_benzin, 2) if bewertet else None,
        # Wallbox-Ersparnis (durch Heimladen statt extern)
        'wallbox_ersparnis_euro': round(wallbox_ersparnis, 2) if wallbox_ersparnis is not None else None,
        # Gesamt-Ersparnis
        'gesamt_ersparnis_euro': round(ersparnis_vs_benzin + v2h_ersparnis, 2) if bewertet else None,
        'co2_ersparnis_kg': round(co2_ersparnis, 1) if bewertet else None,
        'anzahl_monate': len(monatsdaten),
        # F-7: Grund für die Nullen oben — die Oberfläche soll „dienstlich,
        # keine private Ersparnis" sagen können statt still 0 € zu zeigen.
        'dienstlich': dienstlich,
        # E-15/E-16 (Stufe 2a, Anzeige in 2b): die Fahrzeugart und die Zahl der Monate, deren km nicht erfasst sind
        # (Plug-in-Hybrid ohne Wert oder vor der Bestätigung, Gastfahrzeug: jeder Monat) — der Grund einer fehlenden
        # Ersparnis, statt einer stillen 0.
        'fahrzeugart': fahrzeugart(eauto),
        'monate_ohne_km': len(s.ohne_km),
    }


def _tabellen_zeilen(
    kx: _HubKontext, eauto, dienstlich: bool, monatsdaten: list, s: _AutoSummen, gast: bool = False,
) -> list[InvestitionMonatsdatenResponse]:
    """Die Monatstabelle: je gespeicherter Zeile das Extern-Paar und die Heimladung, die der Kopf summiert."""
    # #262: Detailzeilen mit dem km-anteiligen Wallbox-Pool anreichern, wenn
    # die Ladung in der Wallbox-Investition liegt (use_wb_pool). PV/Netz sind
    # die in der Tabelle gezeigten Spalten; verbrauch_kwh, V2H und km bleiben
    # roh (E-Auto-spezifisch). Override nur, wenn der Monat tatsächlich einen
    # Pool-Anteil hat — sonst Rohzeile unverändert.
    monatsdaten_response = []
    for md in monatsdaten:
        # F-16: dieselbe Zeile wie die Kacheln oben — die Tabelle zeigt die
        # PV-/Netz-Spalten, sie darf nicht ungeteilt daneben stehen.
        d = dict(_emob_daten_von(kx.emob_daten_by_md, eauto, md))
        # N-728: die Zeile trägt das Extern-Paar, das der Kopf summiert (nicht das rohe Feld des Autos).
        # Eine Zeile ohne Extern-Feld und ohne Extern-Paar bleibt ohne Feld (keine erfundene 0, P4).
        _ext = s.extern_je_monat.get((md.jahr, md.monat))
        if _ext is not None and (_ext[0] or _ext[1] or 'ladung_extern_kwh' in d or 'ladung_extern_euro' in d):
            d['ladung_extern_kwh'] = round(_ext[0], 2)
            d['ladung_extern_euro'] = round(_ext[1], 2)
        if gast:
            _zeile_gast(kx, eauto, md, d)
        elif not dienstlich:
            _zeile_privat(kx, eauto, md, d)
        else:
            _zeile_dienstwagen(s, md, d)
        monatsdaten_response.append(InvestitionMonatsdatenResponse(
            id=md.id,
            investition_id=md.investition_id,
            jahr=md.jahr,
            monat=md.monat,
            verbrauch_daten=d,
            einsparung_monat_euro=md.einsparung_monat_euro,
            co2_einsparung_kg=md.co2_einsparung_kg,
        ))
    return monatsdaten_response


def _zeile_privat(kx: _HubKontext, eauto, md, d: dict) -> None:
    """Heimladung der Tabellenzeile eines privaten Autos aus dem Entscheid des Monats (schreibt in ``d``)."""
    # N-555: die Zeile zeigt, was der Entscheid des Monats DIESEM Auto gibt
    # (`je_auto`) — seine Messung, sein Anteil am Rest der Wallbox, die
    # Schätzung aus dem Fahrverbrauch oder 0. Eine Schätzung ist
    # gekennzeichnet (`ladung_geschaetzt`), nie gespeichert. Eine eigene
    # Messung steht schon so in der Zeile (bis auf die Teilung von
    # „Heim: gesamt" mit dem PV-Anteil der Wallbox) und wird mit übernommen.
    _e = kx.emob_ctx.entscheide.get((md.jahr, md.monat))
    _a = _e.je_auto.get(eauto.id) if _e is not None else None
    # Wie bis Stufe 1: ein Rest-Anteil von 0 lässt die Rohzeile stehen, eine 0
    # nur, wenn der ganze Monat 0 ist.
    if _a is not None and (
        _a.art in (ART_GEMESSEN, ART_SCHAETZUNG)
        or _a.ladung_kwh > 0
        or _e.quelle == QUELLE_NULL
    ):
        d['ladung_pv_kwh'] = round(_a.pv_kwh, 2)
        d['ladung_netz_kwh'] = round(_a.netz_kwh, 2)
        d['ladung_kwh'] = round(_a.pv_kwh + _a.netz_kwh, 2)
        if _a.art == ART_SCHAETZUNG:
            d['ladung_geschaetzt'] = True
    _bloecke_kennzeichnen(d, _e, eauto.id)


def _zeile_gast(kx: _HubKontext, eauto, md, d: dict) -> None:
    """E-15/E-19 Satz 2: die Zeile eines Gastfahrzeugs trägt seine Zahl je Auto, geteilt nach dem PV-Anteil der
    Wallbox (`gast_je_auto` des Entscheids) — dieselbe Menge wie die Kachel (schreibt in ``d``)."""
    _e = kx.emob_ctx.entscheide.get((md.jahr, md.monat))
    _a = _e.gast_je_auto.get(eauto.id) if _e is not None else None
    if _a is not None:
        d['ladung_pv_kwh'] = round(_a.pv_kwh, 2)
        d['ladung_netz_kwh'] = round(_a.netz_kwh, 2)
        d['ladung_kwh'] = round(_a.pv_kwh + _a.netz_kwh, 2)


def _zeile_dienstwagen(s: _AutoSummen, md, d: dict) -> None:
    """Lademenge der Tabellenzeile eines Dienstwagens — die Regel-3-Menge der Kachel (schreibt in ``d``)."""
    # ⭐ N-634 (05.10.2026): die Zeile des Dienstwagens trägt seine Lademenge wie die
    # eines privaten Autos — F-7 oben behält „die physischen Größen (km, Ladung,
    # PV-Anteil, V2H)" ausdrücklich; weg fällt nur die Ersparnis. Bis dahin fehlte
    # `ladung_kwh` in der Zeile, während die Kachel 60 kWh nannte. PV/Netz sind die
    # Regel-3-Menge der Kachel (`dienst_je_monat`), damit Kachel = Σ Tabelle (N-564)
    # auch hier gilt; der Fahrverbrauch als Schätzung (kein Ladefeld) ist
    # gekennzeichnet wie beim privaten Auto.
    _pv, _netz, _gemessen = s.dienst_je_monat.get((md.jahr, md.monat), (0.0, 0.0, True))
    d['ladung_pv_kwh'] = round(_pv, 2)
    d['ladung_netz_kwh'] = round(_netz, 2)
    d['ladung_kwh'] = round(_pv + _netz, 2)
    if not _gemessen and _pv + _netz > 0:
        d['ladung_geschaetzt'] = True


def _zeilen_aus_rest(
    kx: _HubKontext, eauto, monate_ohne_zeile: list[tuple[int, int]],
    monatsdaten_response: list[InvestitionMonatsdatenResponse],
) -> None:
    """Je Monat ohne gespeicherte Zeile eine Anzeige-Zeile „aus Wallbox-Rest" (hängt an und sortiert in ``monatsdaten_response``)."""
    # ⭐ N-564 (Konzept Regel 2 Schritt 3, Entscheid Master 26.09.2026): ein Monat, in dem
    # das Auto Rest der Wallbox bekommt, aber keine eigene Monatszeile hat, steht in der
    # Kachel „Heimladung" (Schleife oben) — bis hierher fehlte er in der Tabelle, und die
    # Summe der Tabelle ergab die Kachel nicht (Nachmessung Stufe 2, F3: Tesla 28 Monate
    # in der Kachel, 25 Zeilen). Jetzt trägt die Tabelle für genau diese Monate eine Zeile
    # **ohne km** und ohne ID (sie ist nicht gespeichert), mit `ladung_*` aus dem Entscheid
    # (`je_auto`), gekennzeichnet `ladung_aus_rest`. Sie ist Anzeige, kein Datensatz: der
    # Monatsabschluss und jede Zählung „erfasster Monate" sehen sie nicht.
    for _j, _m in monate_ohne_zeile:
        _e = kx.emob_ctx.entscheide.get((_j, _m))
        _a = _e.je_auto.get(eauto.id) if _e is not None else None
        if _a is None:
            continue
        _d: dict[str, Any] = {
            'ladung_pv_kwh': round(_a.pv_kwh, 2),
            'ladung_netz_kwh': round(_a.netz_kwh, 2),
            'ladung_kwh': round(_a.pv_kwh + _a.netz_kwh, 2),
        }
        if _a.art == ART_REST:
            _d['ladung_aus_rest'] = True
        elif _a.art == ART_SCHAETZUNG:
            _d['ladung_geschaetzt'] = True
        _bloecke_kennzeichnen(_d, _e, eauto.id)
        monatsdaten_response.append(InvestitionMonatsdatenResponse(
            id=None,
            investition_id=eauto.id,
            jahr=_j,
            monat=_m,
            verbrauch_daten=_d,
            einsparung_monat_euro=None,
            co2_einsparung_kg=None,
        ))
    if monate_ohne_zeile:
        monatsdaten_response.sort(key=lambda r: (r.jahr, r.monat))
