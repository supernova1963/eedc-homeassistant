"""Monats-Fakten — `_baue_fakt`: aus einem Rohmonat wird der kanonische `MonatsFakt` (P7-Auflösung, Layer-Helfer rufen,
Zeitfilter und Dienstwagen-Filter genau hier).
"""
# Reiner Umzug aus `services/monats_fakten.py` (19.09.2026, Vorlage 10 des Refactorings grosser Dateien):
# Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py` exportiert die Namen weiter, die
# Aufrufer und Tests bisher aus dem Modul importierten (ADR-002/P10 bleibt: die Schicht ist das Paket).

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.services.strompreis_aggregator import PreisMessung
from backend.core.berechnungen import (
    QUELLE_FEHLT,
    PvModulWert,
    berechne_verbrauchs_kennzahlen,
    erzeugung_hinter_zaehler_kwh,
)
from backend.core.berechnungen.anlagen_kwp import BKW_TYP, PV_MODUL_TYP
from backend.core.berechnungen.erzeuger_traeger import abgetretene_bkw_ids
from backend.models.investition import Investition
from backend.models.monatsdaten import Monatsdaten
from backend.core.investition_parameter import (
    ist_dienstlich,
    ist_plug_in_hybrid,
    ist_privates_eauto,
    km_der_verteilung,
    km_des_monats,
)
from backend.core.investition_kennwerte import aggregiere_speicher_basis
from backend.services.eauto_wirtschaftlichkeit import (
    eauto_zeile_ohne_altwert,
    entscheide_emob_heimladung,
    summiere_emob_quelle,
)
from backend.services.emob_ladeanteil import reichere_ladezeilen_an
from backend.services.energie_profil.monats_aus_tagen import TagesMonatsSumme
from backend.utils.sonstige_positionen import berechne_md_sonstige_summen
from backend.services.monats_fakten.fakten import BkwFakten, EegFakten, EmobFakten, ErzeugungFakten, MetaFakten, MonatsFakt, MonatsSchluessel, SonstigesFakten, SonstigesGeraetFakten, SpeicherFakten, TAGESWERT_BKW, TAGESWERT_EMOB_ANTEIL, TAGESWERT_PV, TAGESWERT_SPEICHER, TAGESWERT_ZAEHLER, ZaehlerFakten
from backend.services.monats_fakten.fakten_wp import WpFakten, WpGeraetFakten
from backend.services.monats_fakten.roh import _RohMonat, _erzeuger_aktiv, netzfeld_ist_erfasst
from backend.services.monats_fakten.tarif import _lade_tarif, dienstliche_ladekosten_euro


async def _baue_fakt(
    db: AsyncSession,
    anlage_id: int,
    schluessel: MonatsSchluessel,
    roh: _RohMonat,
    *,
    monatsdaten: Optional[Monatsdaten],
    pv_modul_summe: Optional[float],
    pv_je_modul: dict[int, PvModulWert],
    pv_modul_teilsumme: Optional[float] = None,
    investitionen: list[Investition],
    bkw_aus_anlagenwert: Optional[dict[int, float]] = None,
    neg_preis_kwh: Optional[float],
    tarif_cache: dict[date, dict],
    zeittarif_cache: dict,
    tages_summe: Optional[TagesMonatsSumme] = None,
    netzladung_tage=None,
    preis_cache: Optional[dict] = None,
    preis_messung: Optional[PreisMessung] = None,
    heimlade_quellen: frozenset = frozenset(),
    bloecke: Optional[dict] = None,
    verluste_summe: Optional[TagesMonatsSumme] = None,
    emob_kanal=None,
    kanal_gruppen: frozenset = frozenset(),
) -> MonatsFakt:
    """Aus einem Rohmonat wird der kanonische ``MonatsFakt`` (einziger Aufrufer ``laden.lade_monats_fakten``).

    Form (RF-63, Bauform RF-1): der Orchestrator baut den ``MonatsFakt`` in derselben Feldreihenfolge; die Mengen
    kommen aus Phasen über den Kontext ``_FaktKontext``: ``_zaehler_fakten`` (N-121/N-736/N-751), ``_pv_aus_tagen``
    (N-121/N-627/N-626/N-725), ``_bkw_rest`` (N-640, N-621), ``_erzeugung`` (``pv_kwh`` N-621, Wandlungsverluste
    N-588), ``_emob_heimladung`` (PV-Anteil N-141, N-555 Stufe 1), ``_lade_tarif`` (P8, die einzige Abfrage),
    ``_speicher_aus_tagen`` (#427), ``_dienstliche_ladekosten`` (N-633, nach dem Tarif), ``_bkw_fakten``,
    ``_kennzahlen`` und ``_meta_fakten``.
    """
    jahr, monat = schluessel

    # ── Lücken aus der Tagesebene füllen (N-121, nur mit `inkl_nur_tageswerte`) ──
    # Präzedenz wie bei P7: was in der DB steht, gewinnt. Die Tageswerte füllen
    # **Lücken**, sie überschreiben nichts — und zwar feldgruppen-weise, nicht
    # monatsweise: ein Monat, dessen einzige DB-Spur eine Sonstiges-Zeile ist,
    # bekommt dadurch seine PV, statt sie still als 0 zu zeichnen.
    tageswert_gruppen: set[str] = set(kanal_gruppen)

    zaehler, einspeisung_erfasst, netzbezug_erfasst = _zaehler_fakten(monatsdaten, tages_summe, tageswert_gruppen)

    ctx = _FaktKontext(
        jahr=jahr, monat=monat, roh=roh, monatsdaten=monatsdaten, investitionen=investitionen,
        pv_modul_summe=pv_modul_summe, pv_modul_teilsumme=pv_modul_teilsumme, pv_je_modul=pv_je_modul,
        bkw_aus_anlagenwert=bkw_aus_anlagenwert, tages_summe=tages_summe, netzladung_tage=netzladung_tage,
        heimlade_quellen=heimlade_quellen, bloecke=bloecke, verluste_summe=verluste_summe, emob_kanal=emob_kanal,
        tageswert_gruppen=tageswert_gruppen,
    )
    _pv_aus_tagen(ctx)
    _bkw_rest(ctx)
    erzeugung = _erzeugung(ctx)
    emob = _emob_heimladung(ctx)

    md_summen = berechne_md_sonstige_summen(monatsdaten) if monatsdaten else None
    ertraege = roh.ertraege_euro + (md_summen["ertraege_euro"] if md_summen else 0.0)
    ausgaben = roh.ausgaben_euro + (md_summen["ausgaben_euro"] if md_summen else 0.0)

    tarif = await _lade_tarif(
        db, anlage_id, schluessel, monatsdaten, tarif_cache, zeittarif_cache,
        preis_cache=preis_cache, preis_messung=preis_messung,
    )

    speicher = _speicher_aus_tagen(ctx)
    emob = _dienstliche_ladekosten(emob, tarif)

    return MonatsFakt(
        jahr=jahr,
        monat=monat,
        zaehler=zaehler,
        erzeugung=erzeugung,
        bkw=_bkw_fakten(ctx),
        speicher=speicher,
        emob=emob,
        wp=_wp_fakten(roh),
        sonstiges=_sonstiges_fakten(roh, md_summen, ertraege, ausgaben),
        tarif=tarif,
        eeg=EegFakten(neg_preis_kwh=neg_preis_kwh),
        kennzahlen=_kennzahlen(roh, erzeugung, zaehler, speicher, emob),
        meta=_meta_fakten(ctx, erzeugung, einspeisung_erfasst=einspeisung_erfasst, netzbezug_erfasst=netzbezug_erfasst),
    )


@dataclass
class _FaktKontext:
    """Die Eingänge EINES Monats und die Zwischenstände der Phasen von ``_baue_fakt`` (RF-63).

    ``pv_modul_summe`` ist der Eingang aus der P7-Auflösung und wird von ``_pv_aus_tagen`` an Ort und Stelle aufgelöst
    (Tageswert, dann Teilsumme); ``tageswert_gruppen`` sammeln die Marken der Gruppen, die die Tagesebene gefüllt hat.
    """

    jahr: int
    monat: int
    roh: _RohMonat
    monatsdaten: Optional[Monatsdaten]
    investitionen: list[Investition]
    pv_modul_summe: Optional[float]
    pv_modul_teilsumme: Optional[float]
    pv_je_modul: dict[int, PvModulWert]
    bkw_aus_anlagenwert: Optional[dict[int, float]]
    tages_summe: Optional[TagesMonatsSumme]
    netzladung_tage: object
    heimlade_quellen: frozenset
    bloecke: Optional[dict]
    verluste_summe: Optional[TagesMonatsSumme]
    emob_kanal: object
    tageswert_gruppen: set[str]
    tages_module: float = 0.0
    tages_bkw: float = 0.0
    tages_bkw_gemessen: float = 0.0
    #: Harte Regel Nr. 2 c: ein nicht abgetretenes Balkonkraftwerk trägt an einem Tag einen gemessenen Schlüssel (auch 0).
    tages_bkw_erfasst: bool = False
    pv_vollstaendig: bool = True
    pv_aus_tagen: bool = False
    bkw_anteil: dict[int, float] = field(default_factory=dict)
    bkw_aus_anlagenwert_kwh: float = 0.0
    bkw_erzeugung: float = 0.0
    wallbox_in_betrieb: bool = False
    pv_quote: Optional[float] = None
    eauto_ladedaten: list = field(default_factory=list)
    wallbox_ladedaten: list = field(default_factory=list)
    anteil_abgeleitet: bool = False
    #: N-881 Teil 3: die Marken «hat Wert» des Topfs (``EmobLadungPool.mengen_mit_wert``), gesetzt von ``_emob_heimladung``.
    emob_mengen_mit_wert: frozenset = frozenset()

    def aktiv(self, i: Investition) -> bool:
        """Ist die Investition in diesem Monat aktiv (aktiv · Anschaffung · Stilllegung)?"""
        return i.ist_aktiv_im_monat(self.jahr, self.monat)


def _pv_aus_tagen(ctx: _FaktKontext) -> None:
    """Die Modulsumme des Monats: P7-Auflösung, sonst Tageswert (N-121, Umbuchung abgetretener BKW N-627), sonst
    Teilsumme (N-626); ``pv_vollstaendig`` folgt den Modulen (N-725) — RF-63, Phase von ``_baue_fakt``."""
    # N-627 (Bauplan PV-Achse T4, Zusatz Master): die Monatsregel gilt auch im Tageswert-Rückfall.
    # Ein Balkonkraftwerk, dessen Modul-Kinder in diesem Monat aktiv sind, hat seine Erzeugung an
    # sie abgetreten (ADR-002/P11); sein Tages-Key (der E4-Rest) gehört im Monat zur Gruppe der
    # Module, nicht zur BKW-Zeile — sonst nennte derselbe Monat vor dem Abschluss BKW 90 / Module
    # 540 und danach 0 / 630. Eine Umbuchung zwischen den zwei Gruppen; die Summe bleibt.
    tages_summe = ctx.tages_summe
    if tages_summe is not None:
        _abgetreten = abgetretene_bkw_ids([
            i for i in ctx.investitionen
            if i.typ in (PV_MODUL_TYP, BKW_TYP) and ctx.aktiv(i)
        ])
        _abgetreten_tag = sum(
            v for k, v in (tages_summe.bkw_je_inv or {}).items() if k.isdigit() and int(k) in _abgetreten
        )
        ctx.tages_module = tages_summe.pv_module_kwh + _abgetreten_tag
        ctx.tages_bkw = max(0.0, tages_summe.bkw_kwh - _abgetreten_tag)
        # N-640: davon die eigene MESSUNG der Balkonkraftwerke (Tages-Keys ohne Marke `kwp_anteil`, N-628) — der Rest
        # der BKW-Tageswerte ist ein kWp-Anteil am Anlagenzähler des Tages, keine zweite Quelle.
        ctx.tages_bkw_erfasst = any(not (k.isdigit() and int(k) in _abgetreten) for k in tages_summe.bkw_erfasst_ids)
        ctx.tages_bkw_gemessen = min(ctx.tages_bkw, sum(
            v for k, v in (tages_summe.bkw_gemessen_je_inv or {}).items()
            if not (k.isdigit() and int(k) in _abgetreten)
        ))

    # PV nur, wenn die P7-Auflösung nichts ergab (`None` = kein Modulwert und
    # kein Anlagen-Aggregat). Ein aufgelöster Wert — auch ein teilweise
    # geschätzter — bleibt unangetastet.
    #
    # N-725: `pv_vollstaendig` folgt der Vollständigkeit der Module — auch im Tageswert-Rückfall. Bis 12.10.2026 setzte
    # der Rückfall das Flag auf True: trug der Monat Modulwerte mit einer Lücke (`pv_je_modul` mit einem `fehlt`-Modul,
    # kein Anlagenwert), lud aber die Tagesebene (eine Wallbox-Zeile ohne PV-Anteil genügt, `laden.py`), war dieselbe
    # Teilsumme (Form F16: 360) plötzlich „vollständig" — kein Hinweis in Cockpit → Monat/Jahr, der Daten-Checker prüfte
    # gegen sie. Ohne Modulwert im Monat (`pv_je_modul` leer, der laufende Monat) bleibt es True wie bisher.
    ctx.pv_vollstaendig = ctx.pv_modul_summe is not None or not ctx.pv_je_modul
    ctx.pv_aus_tagen = False
    # Harte Regel Nr. 2 c (Etappe 1, Lauf 2): ein Modul-Schlüssel mit Σ 0 ist ein Wert (Marke ``pv_erfasst``), wenn im
    # Monat ein Modul aktiv ist — dann 0 statt «kein Wert»; ohne Zeile bleibt es ohne Wert. Nr. 7: trägt ein Modul im
    # Monat einen gespeicherten Wert (Teilsumme), geht er der 0 der Tage vor (gemessen an einer Lab-Kopie: ein Tag mit
    # `pv_2: 0.0` hätte 761,48 kWh des Abschlusses durch 0 ersetzt).
    if ctx.pv_modul_summe is None and tages_summe is not None and (ctx.tages_module > 0 or (
            tages_summe.pv_erfasst and ctx.pv_modul_teilsumme is None
            and any(i.typ == PV_MODUL_TYP and ctx.aktiv(i) for i in ctx.investitionen))):
        ctx.pv_modul_summe = ctx.tages_module
        ctx.pv_aus_tagen = True
        ctx.tageswert_gruppen.add(TAGESWERT_PV)
    else:
        # N-626 (Gernot 04.10.2026): fehlt einem Modul der Wert und gibt es keinen Anlagenwert, trägt es
        # nichts bei — die vorhandenen Werte bleiben in der Summe (vorher fiel die ganze Modulsumme weg:
        # 90 statt 450). Reihenfolge: vollständige Summe → Tageswert (oben) → Teilsumme. `pv_vollstaendig`
        # bleibt False — der Hinweis „unvollständig" (`pv_unvollstaendig_hinweis`) und der Daten-Checker
        # sagen es weiter; `pv_module_kwh` trägt die Teilsumme, sonst blieben Tabelle und ROI leer.
        if ctx.pv_modul_summe is None and ctx.pv_modul_teilsumme is not None:
            ctx.pv_modul_summe = ctx.pv_modul_teilsumme


def _bkw_rest(ctx: _FaktKontext) -> None:
    """Die BKW-Erzeugung des Monats: Anteil am Anlagenwert (N-621), eigene Zeile, sonst Tageswert bzw. Rest des
    Anlagenzählers (N-640) — RF-63, Phase von ``_baue_fakt``."""
    # N-621: der Anteil der Balkonkraftwerke ohne eigenen Wert am gespeicherten
    # Anlagenwert (`pv_monatswerte.lade_pv_je_monat`, `bkw_anteile`). Leer ohne
    # Anlagenwert — dann ist jede Zahl unten dieselbe wie vorher.
    ctx.bkw_anteil = dict(ctx.bkw_aus_anlagenwert or {})
    ctx.bkw_aus_anlagenwert_kwh = sum(ctx.bkw_anteil.values())

    # BKW nur ohne eigene IMD-Zeile im Monat — und nicht neben einem Anteil am
    # Anlagenwert (N-621, Tageswert-Vorrang): der gespeicherte Anlagenwert steht
    # für ALLE PV-Quellen und hat das BKW schon bedacht; der Tageswert käme
    # obendrauf (gemessen vorher: Anlagenwert 1000, Strings 550 + 380, BKW-Tag
    # 45 ⇒ mit Tagesebene 975, nach dem Bau sonst 1045).
    #
    # N-640 (Frank85, Entscheid Master 08.10.2026, Bauplan §6b W2-R2): ist der BKW-Tageswert NICHT gemessen, sondern ein
    # kWp-Anteil am Anlagenzähler der Tage (Balkonkraftwerk ohne eigenen kWh-Zähler), trägt er nicht als eigene Menge
    # neben gespeicherten Modulwerten. Das Balkonkraftwerk bekommt den REST des Anlagenzählers: Σ der Tageswerte (das
    # ist der Anlagenzähler, auf die Lücken verteilt) − Σ der gespeicherten Modulwerte − die gemessenen BKW-Tageswerte,
    # nie < 0. Ohne diese Regel setzte die Monatsleiste den Anteil obendrauf (Frank: 215,2 = 161,4 + 53,8 gegen Kopf
    # und Tabelle 161,4, Gesamtzähler 161,4). Kommen die Module selbst aus der Tagesebene (`pv_aus_tagen`) oder sind
    # sie nur eine Teilsumme, bleibt der Tageswert wie bisher — dann sind beide Seiten Anteile derselben Tage.
    ctx.bkw_erzeugung = ctx.roh.bkw_erzeugung
    if (
        "balkonkraftwerk" not in ctx.roh.typen_mit_zeile
        and not ctx.bkw_anteil
        and ctx.tages_summe is not None
        and (ctx.tages_bkw > 0 or ctx.tages_bkw_erfasst)       # Harte Regel Nr. 2 c: gemessene 0 ist ein Wert
    ):
        bkw_tag = ctx.tages_bkw
        if (ctx.tages_bkw > ctx.tages_bkw_gemessen and not ctx.pv_aus_tagen and ctx.pv_modul_summe is not None
                and ctx.pv_vollstaendig):
            bkw_tag = ctx.tages_bkw_gemessen + max(
                0.0, ctx.tages_module + ctx.tages_bkw - ctx.pv_modul_summe - ctx.tages_bkw_gemessen)
        if bkw_tag > 0 or ctx.tages_bkw_erfasst:
            ctx.bkw_erzeugung = bkw_tag
            ctx.tageswert_gruppen.add(TAGESWERT_BKW)


def _erzeugung(ctx: _FaktKontext) -> ErzeugungFakten:
    """Die Erzeugungsgruppe: ``pv_kwh`` = Module + BKW + BKW-Anteil am Anlagenwert (N-621), Netzpunkt-Bilanz,
    Wandlungsverluste aus dem Kanal-Monat (E4b, N-588) — RF-63, Phase von ``_baue_fakt``."""
    roh, verluste_summe = ctx.roh, ctx.verluste_summe
    pv_kwh = (ctx.pv_modul_summe or 0.0) + ctx.bkw_erzeugung + ctx.bkw_aus_anlagenwert_kwh
    return ErzeugungFakten(
        pv_module_kwh=ctx.pv_modul_summe,
        bkw_kwh=ctx.bkw_erzeugung,
        sonstige_erzeuger_kwh=roh.sonstiges_erzeugung,
        pv_kwh=pv_kwh,
        # Netzpunkt-Bilanz: der sonstige Erzeuger speist hinter denselben Zähler.
        hinter_zaehler_kwh=erzeugung_hinter_zaehler_kwh(pv_kwh, roh.sonstiges_erzeugung),
        pv_je_modul=ctx.pv_je_modul,
        pv_vollstaendig=ctx.pv_vollstaendig,
        bkw_aus_anlagenwert_kwh=ctx.bkw_aus_anlagenwert_kwh,
        bkw_aus_anlagenwert_je_investition=ctx.bkw_anteil,
        # HA-Bauform E4b: aus dem Kanal-Monat (`verluste_summe`), unabhängig davon, woher die Mengen dieses Monats
        # kommen; der Bestandspfad liefert keinen Wert. N-588: samt Messpunkt-Vertrag (`verluste_grund`) — bewertet
        # werden sie erst beim Konsumenten (`eigenverbrauch_ohne_verluste_kwh`), die Bilanz bleibt.
        wandlungsverluste_kwh=verluste_summe.wandlungsverluste_kwh if verluste_summe is not None else None,
        wandlungsverluste_bezug_kwh=(
            verluste_summe.wandlungsverluste_bezug_kwh if verluste_summe is not None else None
        ),
        verluste_grund=verluste_summe.verluste_grund if verluste_summe is not None else None,
    )


def _emob_heimladung(ctx: _FaktKontext) -> EmobFakten:
    """Die E-Mob-Gruppe ohne den Geldposten: PV-Anteil der Heimladung (``_emob_anreicherung``), die EINE Funktion
    (``_emob_entscheid``, N-555 Stufe 1), die Fakten (``_emob_fakten``) — RF-63, Phase von ``_baue_fakt``. Die
    dienstlichen Ladekosten (N-633) setzt ``_dienstliche_ladekosten`` nach dem Tarif."""
    _emob_anreicherung(ctx)
    entscheid = _emob_entscheid(ctx)
    ctx.emob_mengen_mit_wert = entscheid.pool.mengen_mit_wert
    return _emob_fakten(ctx, entscheid)


def _emob_anreicherung(ctx: _FaktKontext) -> None:
    """PV-Anteil der Heimladung: echter Wert gewinnt, sonst ableiten (N-141 Weg c, E4c/N-631) — RF-63, Unterphase von
    ``_emob_heimladung``."""
    roh, tages_summe = ctx.roh, ctx.tages_summe
    # ── PV-Anteil der Heimladung: echter Wert gewinnt, sonst ableiten ──────
    # Rahmenbedingung 1 (N-141 Weg c): die Ableitung füllt NUR Lücken. Gepflegt
    # ist der Anteil, sobald irgendeine Quellzeile den Schlüssel trägt — auch
    # mit **0**. Das ist bewusst `is not None` und nicht `> 0`: eine gepflegte
    # 0 („diesen Monat nur nachts geladen") ist eine Aussage, keine Lücke, und
    # sie darf keine Schätzung auslösen (CLAUDE.md §0-Werte prüfen).
    #
    # ⚠ **Angereichert wird VOR dem Pool, nicht danach (F-16).** Bis `a7a50abc`
    # saß die Ableitung unter `pool` und traf damit nur die Felder
    # `ladung_pv_kwh`/`ladung_netz_kwh` — jede Sicht, die die mitgereichten
    # Rohdicts selbst poolt (Cockpit → Jahr, Jahresbericht-PDF) oder die IMD
    # direkt liest (Komponenten-Hub, Aussichten, HA-Export), zeigte weiter 0 %.
    # Unterhalb des Pools angesetzt gilt die Aufteilung für jeden dieser Wege.
    # N-555 Stufe 2: „Wallbox in Betrieb" kommt aus der Investitionsliste, nicht aus der
    # Existenz einer Zeile — eine Wallbox ohne Monatszeile ist trotzdem da (Regel 2).
    ctx.wallbox_in_betrieb = bool(roh.wallbox_ladedaten) or any(
        i.typ == "wallbox" and not ist_dienstlich(i)
        and ctx.aktiv(i)
        for i in ctx.investitionen
    )
    # HA-Bauform E4c (N-631): deckt die E-Mob-Gruppe den Monat aus den Kanälen, ist der Anteil der des abgeleiteten
    # Kanals (Σ Δ abgeleitet / Σ Δ Ladung, `kanal/geraete_leser.py`) — mit UND ohne Abschluss derselbe; sonst die Quote
    # der Tagesebene wie bisher (Lesart 1). `None` heißt in beiden Fällen „keine Aussage".
    ctx.pv_quote = (
        ctx.emob_kanal.quote if ctx.emob_kanal is not None
        else (tages_summe.abgeleiteter_pv_anteil if tages_summe is not None else None)
    )
    ctx.eauto_ladedaten, ctx.wallbox_ladedaten, ctx.anteil_abgeleitet = reichere_ladezeilen_an(
        eauto_daten=roh.eauto_ladedaten,
        wallbox_daten=roh.wallbox_ladedaten,
        quote=ctx.pv_quote,
        wallbox_in_betrieb=ctx.wallbox_in_betrieb,
    )
    if ctx.anteil_abgeleitet:
        ctx.tageswert_gruppen.add(TAGESWERT_EMOB_ANTEIL)


def _emob_entscheid(ctx: _FaktKontext):
    """N-555 Stufe 1: die EINE Funktion ``entscheide_emob_heimladung`` mit den Eingängen des Monats — RF-63,
    Unterphase von ``_emob_heimladung``."""
    roh, tages_summe = ctx.roh, ctx.tages_summe
    dienstliche_wallbox_in_betrieb = bool(roh.dienstliche_wallbox_ids) or any(
        i.typ == "wallbox" and ist_dienstlich(i)
        and ctx.aktiv(i)
        for i in ctx.investitionen
    )
    # ── N-555 Stufe 1: die EINE Funktion entscheidet (Regel 1, 2-Ü, 6) ──────
    # Abgeschlossene Monate entscheiden nur nach dem gespeicherten Wert; nur für
    # den laufenden Monat reicht `laden.py` die Heimlade-Quellen herein. „Wallbox in Betrieb" kommt aus der
    # Investitionsliste, nicht aus der Existenz einer Zeile: eine Wallbox ohne
    # Monatszeile ist trotzdem da (Regel 2-Ü Schritt 2, alter Gesamtwert am Auto).
    # Die Tages-Quote gilt auch für die Schätzung — dieselbe Zahl wie vor N-555,
    # als die Anreicherung sie über den Fahrverbrauch der Zeile legte.
    eauto_je_inv = dict(zip(roh.eauto_ladedaten_ids, ctx.eauto_ladedaten))
    inv_je_id = {i.id: i for i in ctx.investitionen}
    entscheid = entscheide_emob_heimladung(
        eauto_je_inv=eauto_je_inv,
        wallbox_zeilen=ctx.wallbox_ladedaten,
        wallbox_in_betrieb=ctx.wallbox_in_betrieb,
        # N-555 Stufe 2 (Regel 3): Dienstwagen und dienstliche Wallboxen getrennt — eine
        # gemessene dienstliche Ladung fehlt im Rest der privaten Wallbox, eine dienstliche
        # Wallbox in Betrieb macht Felder und Schätzung der Dienstwagen wirkungslos.
        dienstwagen_je_inv={
            i: z for i, z in roh.dienstlich_je_inv.items()
            if i not in roh.dienstliche_wallbox_ids
        },
        dienstliche_wallbox_je_inv={
            i: z for i, z in roh.dienstlich_je_inv.items()
            if i in roh.dienstliche_wallbox_ids
        },
        dienstliche_wallbox_in_betrieb=dienstliche_wallbox_in_betrieb,
        # Nur im laufenden Monat nicht leer (Regel 1: dort zählt auch eine Quelle).
        heimlade_quellen=ctx.heimlade_quellen,
        pv_quote=ctx.pv_quote,
        # Regel 8 (E5): welches `ladung_kwh` „Heim: gesamt" ist — nach Herkunft.
        heim_gesamt=roh.heim_gesamt_ids,
        # Wessen Quelle ist eine Wallbox-Quelle? (Die Quellen tragen seit Stufe 2 auch
        # Dienstwagen — eine Quelle am Dienstwagen sagt nichts über die private Wallbox.)
        wallbox_ids={
            i.id for i in ctx.investitionen
            if i.typ == "wallbox" and not ist_dienstlich(i)
            and ctx.aktiv(i)
        },
        # Regel 2 Schritt 3: Empfänger des Rests sind alle privaten Autos in Betrieb, auch
        # die ohne Monatszeile (0 km, E6) — sonst fiele der Rest eines Monats, in dem nur
        # die Wallbox erfasst ist, aus dem Topf. E-15: ein Gastfahrzeug ist nie Empfänger.
        eauto_in_betrieb=[
            i.id for i in ctx.investitionen
            if ist_privates_eauto(i)
            and ctx.aktiv(i)
        ],
        # W-1 (Konzept Regel 2 Schritt 3): „nur eine Wallbox" nur ohne Dienstwagen in Betrieb.
        dienstwagen_in_betrieb=[
            i.id for i in ctx.investitionen
            if i.typ == "e-auto" and ist_dienstlich(i)
            and ctx.aktiv(i)
        ],
        # N-555 Stufe 3 (Regel 9 Punkt 3): hat ein Auto im Monat geltende Ladeblöcke, sind
        # sie seine Messung (Menge und Anteil), nicht der gespeicherte „Heim: gesamt".
        bloecke=ctx.bloecke,
        # N-569-Ergänzung: „davon aus dem Speicher" — nur Ausweis je Auto.
        speicher_quote=(
            tages_summe.abgeleiteter_speicher_anteil if tages_summe is not None else None
        ),
        # E-19 Satz 2: die Gastfahrzeuge — ihre Zahl je Auto wird vom Rest abgezogen, nie Empfänger.
        gast_je_inv=roh.gast_je_inv or None,
        # E-19 Satz 1: die km der Rest-Verteilung über die eine Regel (Plug-in-Hybrid ohne erfasste km zählt 0).
        km_je_inv={
            i: km_der_verteilung(inv_je_id.get(i, {}), z, ctx.jahr, ctx.monat) for i, z in eauto_je_inv.items()
        },
    )
    if entscheid.anteil_abgeleitet:
        ctx.anteil_abgeleitet = True
        ctx.tageswert_gruppen.add(TAGESWERT_EMOB_ANTEIL)
    return entscheid


def _emob_km_der_hybride(ctx: _FaktKontext) -> tuple[float, dict[int, float], frozenset]:
    """E-16/E-19 Satz 3/4: ``(km, km_je_fahrzeug, km_nicht_erfasst)`` der Plug-in-Hybride in Betrieb — über die eine
    Regel ``investition_parameter.km_des_monats``. Ein Hybrid ohne Zeile, ohne Wert oder vor der Schwelle
    ``km_bestaetigt_ab`` ist «nicht erfasst»: keine Ersparnis, kein Verbrauch je 100 km; seine Ladung bleibt."""
    roh = ctx.roh
    km_summe = 0.0
    km_je: dict[int, float] = {}
    nicht_erfasst: set[int] = set()
    for inv in ctx.investitionen:
        if not (ist_privates_eauto(inv) and ist_plug_in_hybrid(inv) and ctx.aktiv(inv)):
            continue
        zeile = roh.hybrid_km_zeilen.get(inv.id, (inv, {}))[1]
        km = km_des_monats(inv, zeile, ctx.jahr, ctx.monat)
        if km is None:
            nicht_erfasst.add(inv.id)
            continue
        km_summe += km
        if km:
            km_je[inv.id] = km
    return km_summe, km_je, frozenset(nicht_erfasst)


def _emob_fakten(ctx: _FaktKontext, entscheid) -> EmobFakten:
    """Die ``EmobFakten`` aus dem Topf der EINEN Funktion und den Rohzeilen — RF-63, Unterphase von
    ``_emob_heimladung``."""
    roh = ctx.roh
    hybrid_km, hybrid_km_je, km_nicht_erfasst = _emob_km_der_hybride(ctx)
    eauto_ladedaten, wallbox_ladedaten = ctx.eauto_ladedaten, ctx.wallbox_ladedaten
    pool = entscheid.pool
    return EmobFakten(
        ladung_kwh=pool.ladung_kwh,
        ladung_pv_kwh=pool.pv_kwh,
        ladung_netz_kwh=pool.netz_kwh,
        ladung_mit_pv_wert_kwh=pool.ladung_mit_pv_wert_kwh,
        wallbox_netz_eigener_tarif_kwh=roh.netz_eigener_tarif_kwh("wallbox"),
        wallbox_ladung_alle_kwh=roh.wallbox_ladung_alle,
        # F12 (E6, F12a = A): N_wb des gemeinsamen Zählers = die Netzladung der Wallbox-Zeilen nach der bisherigen Regel.
        wallbox_netzladung_kwh=wallbox_netzladung_der_zeilen(
            [*wallbox_ladedaten, *(roh.dienstlich_je_inv[i] for i in sorted(roh.dienstliche_wallbox_ids))]),
        ladung_anteil_abgeleitet=ctx.anteil_abgeleitet,
        extern_kwh=pool.extern_kwh,
        extern_euro=pool.extern_euro,
        ladevorgaenge=pool.ladevorgaenge,
        quelle=pool.quelle,
        km=roh.eauto_km + hybrid_km if hybrid_km else roh.eauto_km,
        fahrverbrauch_kwh=roh.eauto_fahrverbrauch,
        v2h_entladung_kwh=roh.eauto_v2h,
        km_je_fahrzeug={**roh.eauto_km_je_fahrzeug, **hybrid_km_je},
        km_nicht_erfasst=km_nicht_erfasst,
        gast_je_auto=dict(entscheid.gast_je_auto),
        gast_ladedaten_je_inv=dict(roh.gast_je_inv),
        fahrverbrauch_je_fahrzeug=dict(roh.eauto_fahrverbrauch_je_fahrzeug),
        extern_je_fahrzeug=dict(entscheid.extern_je_auto),
        extern_ohne_auto_kwh=entscheid.extern_ohne_auto_kwh,
        dienstlich_ladung_pv_kwh=entscheid.dienstlich_pv_kwh,
        dienstlich_ladung_netz_kwh=entscheid.dienstlich_netz_kwh,
        dienstlich_geschaetzt=any(
            not d.gemessen for d in entscheid.dienstlich_je_inv.values()
            if d.pv_kwh + d.netz_kwh > 0
        ),
        # N-555 Stufe 2: die Ausgabe je Auto (Regel 2/3); ihre Summe ist der Topf oben.
        je_auto=dict(entscheid.je_auto),
        rest_pv_kwh=entscheid.rest_pv_kwh,
        rest_netz_kwh=entscheid.rest_netz_kwh,
        rest_zugeordnet=entscheid.rest_zugeordnet,
        wallbox_hat_wert=entscheid.wallbox_hat_wert,
        wallbox_in_betrieb=entscheid.wallbox_in_betrieb,
        dienstlich_gemessen_pv_kwh=sum(
            entscheid.dienstlich_je_inv[i].pv_kwh for i in entscheid.dienstwagen_gemessen
        ),
        dienstlich_gemessen_netz_kwh=sum(
            entscheid.dienstlich_je_inv[i].netz_kwh for i in entscheid.dienstwagen_gemessen
        ),
        dienstwagen_ungemessen=entscheid.dienstwagen_ungemessen,
        dienstwagen_gemessen=entscheid.dienstwagen_gemessen,
        dienstliche_wallbox_in_betrieb=entscheid.dienstliche_wallbox_in_betrieb,
        dienstwagen_in_betrieb=any(
            i.typ == "e-auto" and ist_dienstlich(i) and ctx.aktiv(i)
            for i in ctx.investitionen
        ),
        heim_gesamt_ids=frozenset(roh.heim_gesamt_ids),
        dienstlich_ladedaten_je_inv=dict(roh.dienstlich_je_inv),
        eauto_ladedaten=tuple(eauto_ladedaten),
        ladedaten_je_inv={
            **dict(zip(roh.eauto_ladedaten_ids, eauto_ladedaten)),
            **dict(zip(roh.wallbox_ladedaten_ids, wallbox_ladedaten)),
        },
        wallbox_ladedaten=tuple(wallbox_ladedaten),
        eauto_summe=summiere_emob_quelle(eauto_ladedaten),
        wallbox_summe=summiere_emob_quelle(wallbox_ladedaten),
        # Ungeschätzt — nur für den Community-Payload (s. Feld-Docstring).
        # N-555 Stufe 2 (F2 der Nachmessung, Regel 8): die E-Auto-Seite liest die Zeilen wie
        # die eine Funktion — ein alter Gesamtwert `ladung_kwh` (Herkunft `legacy:unknown`
        # oder ohne) zählt neben einer privaten Wallbox in Betrieb nicht, auch nicht als
        # Messwert an die Community; „Heim: gesamt" mit Herkunft und ohne Wallbox der
        # Altwert (Steckerlader) schon.
        eauto_summe_gemessen=summiere_emob_quelle(
            eauto_zeile_ohne_altwert(
                z, wallbox_in_betrieb=ctx.wallbox_in_betrieb,
                heim_gesamt=i in roh.heim_gesamt_ids,
            )
            for i, z in zip(roh.eauto_ladedaten_ids, roh.eauto_ladedaten)
        ),
        wallbox_summe_gemessen=summiere_emob_quelle(roh.wallbox_ladedaten),
    )


def _speicher_aus_tagen(ctx: _FaktKontext) -> SpeicherFakten:
    """Die Speichergruppe: aus den Zeilen, ohne Speicher-Zeile aus den Tagen samt Netzladung und Preis (#427) —
    RF-63, Phase von ``_baue_fakt``."""
    roh, tages_summe, netzladung_tage = ctx.roh, ctx.tages_summe, ctx.netzladung_tage
    # Teil 2u: der Wirkungsgrad der Teilung «Netzstrom zuerst» (kleinster der Speicher, sonst der Kanon-Default).
    eta = aggregiere_speicher_basis(i for i in ctx.investitionen if i.typ == "speicher")[1]
    speicher_invs = [i for i in ctx.investitionen if i.typ == "speicher"]
    speicher = SpeicherFakten(
        ladung_kwh=roh.speicher_ladung,
        entladung_kwh=roh.speicher_entladung,
        netzladung_kwh=roh.speicher_netzladung,
        netzladung_preis_summe_cent_kwh=roh.speicher_preis_summe,
        netzladung_gewicht_kwh=roh.speicher_preis_gewicht,
        wirkungsgrad_prozent=eta,
        teile=_teile_der_zeilen(roh, speicher_invs),
    )
    # Speicher nur ohne eigene IMD-Zeile im Monat. Seit dem Entscheid Gernot vom
    # 13.10.2026 auch die Netzladung (Arbitrage) samt Preis: hier stand bis dahin,
    # sie sei eine Preis-Aussage, die die Tagesebene nicht trägt (N-121-Lesart).
    # Seit #427 trägt der Tag beides — Menge aus dem Bereichs-Leser, Preis
    # TEP-gewichtet (ohne Stundenpreis: Bezugspreis-Rückfall beim Leser, wie am
    # Tag). `netzladung_tage` kommt aus der einen Rechenstelle
    # `netzladung_tage.netzladung_aus_tagen` (`laden.py`), die auch *Cockpit →
    # Monat* ruft. Ohne Netzlade-Zähler bleibt sie ``None`` ⇒ 0 wie bisher.
    if (
        "speicher" not in roh.typen_mit_zeile
        and tages_summe is not None
        # Harte Regel Nr. 2 c: ein Speicher-Zähler mit Zeile und Σ 0 ist ein Wert (Marken der Tage).
        and (tages_summe.speicher_ladung_kwh > 0 or tages_summe.speicher_entladung_kwh > 0
             or tages_summe.speicher_ladung_erfasst or tages_summe.speicher_entladung_erfasst)
    ):
        speicher = SpeicherFakten(
            ladung_kwh=tages_summe.speicher_ladung_kwh,
            entladung_kwh=tages_summe.speicher_entladung_kwh,
            netzladung_kwh=netzladung_tage.kwh if netzladung_tage is not None else 0.0,
            netzladung_preis_summe_cent_kwh=(
                netzladung_tage.preis_summe_cent_kwh if netzladung_tage is not None else 0.0
            ),
            netzladung_gewicht_kwh=netzladung_tage.gewicht_kwh if netzladung_tage is not None else 0.0,
            wirkungsgrad_prozent=eta,
            teile=netzladung_tage.teile if netzladung_tage is not None else (),
            netzstrom_aus_tagen_kwh=netzladung_tage.netzstrom_kwh if netzladung_tage is not None else None,
        )
        ctx.tageswert_gruppen.add(TAGESWERT_SPEICHER)
    return speicher


def _teile_der_zeilen(roh: _RohMonat, speicher_invs) -> tuple:
    """Nachtrag N2 (die Teilung gilt je Speicher): bei mehreren Speichern die Teile der Speicher mit Netzladung aus ihren
    Zeilen (Entladung, Netzladung, η des Speichers; ohne Bestand über die Monatsgrenze). Leer bei einem Speicher."""
    from backend.core.berechnungen.speicher_wirtschaftlichkeit import SpeicherTeil

    if len(speicher_invs) < 2:
        return ()
    eta = {str(i.id): aggregiere_speicher_basis([i])[1] for i in speicher_invs}
    return tuple(SpeicherTeil(kennung=k, entladung_kwh=e, netzladung_kwh=nl, wirkungsgrad_prozent=eta.get(k, 95.0))
                 for k, (e, nl) in sorted(roh.speicher_je.items()) if nl > 0)


def _dienstliche_ladekosten(emob: EmobFakten, tarif) -> EmobFakten:
    """N-633: der Posten «Dienstliche Ladekosten» mit dem Tarif DIESES Monats (P8) — RF-63, Phase von ``_baue_fakt``
    nach ``_lade_tarif``."""
    # N-633: der Posten „Dienstliche Ladekosten" — bewertet mit dem Tarif DIESES Monats (P8), über die eine
    # Layer-Formel. Hier statt im EmobFakten-Aufbau oben, weil der Tarif erst danach geladen ist.
    # HA-Bauform E4e: dieselbe Bewertung ruft Cockpit → Monat für einen Monat ohne Fakt (`tarif.dienstliche_ladekosten_euro`).
    return replace(emob, dienstliche_ladekosten_euro=dienstliche_ladekosten_euro(
        emob.dienstlich_ladung_pv_kwh, emob.dienstlich_ladung_netz_kwh, tarif,
    ))


def _bkw_fakten(ctx: _FaktKontext) -> BkwFakten:
    """Die BKW-Gruppe (Erzeugung aus ``_bkw_rest``, Mengen der Zeilen) — RF-63, Phase von ``_baue_fakt``."""
    roh = ctx.roh
    return BkwFakten(
        erzeugung_kwh=ctx.bkw_erzeugung,
        eigenverbrauch_gemessen_kwh=roh.bkw_eigenverbrauch,
        rest_eigenverbrauch_kwh=roh.bkw_rest_eigenverbrauch,
        speicher_ladung_kwh=roh.bkw_speicher_ladung,
        speicher_entladung_kwh=roh.bkw_speicher_entladung,
        # Leer lassen, sobald die Zahl von der Tagesebene kommt: dort ist sie
        # anlagenweit, eine Aufteilung wäre erfunden (s. Feld-Docstring).
        erzeugung_je_investition=(
            {} if TAGESWERT_BKW in ctx.tageswert_gruppen
            else dict(roh.bkw_je_investition)
        ),
    )


def _kennzahlen(roh: _RohMonat, erzeugung: ErzeugungFakten, zaehler: ZaehlerFakten, speicher: SpeicherFakten,
                emob: EmobFakten):
    """Die Verbrauchs-Kennzahlen des Monats über den Layer (``berechne_verbrauchs_kennzahlen``) — RF-63, Phase von
    ``_baue_fakt``."""
    return berechne_verbrauchs_kennzahlen(
        pv_erzeugung_kwh=erzeugung.hinter_zaehler_kwh,
        einspeisung_kwh=zaehler.einspeisung_kwh,
        netzbezug_kwh=zaehler.netzbezug_kwh,
        speicher_ladung_kwh=speicher.ladung_kwh,
        speicher_entladung_kwh=speicher.entladung_kwh,
        v2h_entladung_kwh=emob.v2h_entladung_kwh,
        abgabe_dritte_kwh=roh.sonstiges_abgabe,
        # Teil 2u: Netzstrom aus dem Speicher ist kein Eigenverbrauch (0 kWh = ohne Netzladung, bitgleich).
        speicher_netzladung_kwh=speicher.netzladung_kwh,
        speicher_wirkungsgrad_prozent=speicher.wirkungsgrad_prozent,
        speicher_teile=speicher.teile or None,
        # Nachtrag N3 (R2): ohne Abschluss Σ der Tages-Teilungen.
        netzstrom_ueber_speicher_kwh=speicher.netzstrom_aus_tagen_kwh,
    )


def _meta_fakten(
    ctx: _FaktKontext, erzeugung: ErzeugungFakten, *, einspeisung_erfasst: bool, netzbezug_erfasst: bool,
) -> MetaFakten:
    """Die Meta-Gruppe (Zeile, Erfassung der Netzfelder, Erzeuger-Fenster, aktive Investitionen, Tageswert-Marken) —
    RF-63, Phase von ``_baue_fakt``."""
    monatsdaten = ctx.monatsdaten
    return MetaFakten(
        monatsdaten=monatsdaten,
        hat_zaehlerzeile=monatsdaten is not None,
        netzbezug_erfasst=netzbezug_erfasst,
        einspeisung_erfasst=einspeisung_erfasst,
        netz_erfasst=monatsdaten is not None and netzbezug_erfasst and einspeisung_erfasst,
        erzeuger_aktiv=_erzeuger_aktiv(ctx.investitionen, ctx.jahr, ctx.monat),
        pv_vollstaendig=erzeugung.pv_vollstaendig,
        aktive_investitionen=tuple(
            i.id for i in ctx.investitionen if ctx.aktiv(i)
        ),
        typen_mit_zeile=frozenset(ctx.roh.typen_mit_zeile),
        tageswert_gruppen=frozenset(ctx.tageswert_gruppen),
        mengen_mit_wert=_mengen_mit_wert(ctx, erzeugung),
    )


def _mengen_mit_wert(ctx: _FaktKontext, erzeugung: ErzeugungFakten) -> frozenset[str]:
    """N-881 Teil 2: ``MetaFakten.mengen_mit_wert`` — die Marken der Zeilen (``_RohMonat.mengen_mit_wert``), seit Teil 3
    die des Topfs der Heimladung (externe Ladung kWh und €, Ladevorgänge; ``EmobLadungPool.mengen_mit_wert``), die km der
    Plug-in-Hybride mit Erfassung (``km_des_monats``) und ``pv``: ein Modul mit Wert (``pv_je_modul`` mit einer Quelle
    außer «fehlt» — eigener Wert oder Anteil am Anlagenwert), ein Balkonkraftwerk mit eigener Erzeugung oder mit Anteil
    am Anlagenwert (``bkw_aus_anlagenwert_je_investition``). Ein Anlagenwert ohne PV-Quelle im Monat trägt keine Marke —
    die Auflösung gibt ihm keinen Träger (``lade_pv_je_monat``)."""
    mengen = set(ctx.roh.mengen_mit_wert) | ctx.emob_mengen_mit_wert  # Teil 3: externe Ladung, Ladevorgänge (Topf)
    if any(ist_privates_eauto(i) and ist_plug_in_hybrid(i) and ctx.aktiv(i)
           and km_des_monats(i, ctx.roh.hybrid_km_zeilen.get(i.id, (i, {}))[1], ctx.jahr, ctx.monat) is not None
           for i in ctx.investitionen):
        mengen.add("eauto_km")
    # Ein gespeicherter Anlagenwert zeigt sich über die Auflösung (P7, ohne die Rohspalte zu lesen): ein Modul ohne
    # eigenen Wert trägt «verteilt», ein Balkonkraftwerk ohne eigenen Wert einen Anteil (auch 0).
    mengen |= _marken_aus_tagen(ctx)
    if ("bkw_erzeugung" in mengen or erzeugung.bkw_aus_anlagenwert_je_investition
            or any(w.quelle != QUELLE_FEHLT for w in erzeugung.pv_je_modul.values())):
        mengen.add("pv")
    return frozenset(mengen)


def _marken_aus_tagen(ctx: _FaktKontext) -> set[str]:
    """Harte Regel «Zähler und HA-Parität» Nr. 2 c (Etappe 1, Lauf 2): die Marken «hat Wert» der Gruppen, die der Monat aus
    den Tagen nimmt (``tageswert_gruppen``) — mit Zeile auch bei Σ 0 (``TagesMonatsSumme.*_erfasst``). Ein Monat mit
    Monatsabschluss nimmt sie nicht aus den Tagen (Nr. 7)."""
    t, g = ctx.tages_summe, ctx.tageswert_gruppen
    if t is None:
        return set()
    marken = {"pv"} if TAGESWERT_PV in g else set()
    marken |= {"bkw_erzeugung"} if TAGESWERT_BKW in g else set()
    if TAGESWERT_SPEICHER in g:
        marken |= ({"speicher_ladung"} if t.speicher_ladung_erfasst or t.speicher_ladung_kwh > 0 else set())
        marken |= ({"speicher_entladung"} if t.speicher_entladung_erfasst or t.speicher_entladung_kwh > 0 else set())
    return marken


def _zaehler_fakten(
    monatsdaten: Optional[Monatsdaten], tages_summe: Optional[TagesMonatsSumme], tageswert_gruppen: set[str],
) -> tuple[ZaehlerFakten, bool, bool]:
    """Die Zählergruppe des Monats und je Netzfeld, ob es **erfasst** ist: ``(zaehler, einspeisung_erfasst,
    netzbezug_erfasst)``. Setzt ``TAGESWERT_ZAEHLER`` in ``tageswert_gruppen``, wenn die Tagesebene gefüllt hat.

    * **Ohne Zeile** füllt die Tagesebene beide Felder wie bisher (N-121). ⭐ **N-751 (16.10.2026):** die Flags sind dann
      die Marken der Tagesebene (``TagesMonatsSumme.einspeisung_erfasst``/``netzbezug_erfasst``, N-585: mindestens eine
      Stunde mit Wert) — ein Feld, das kein Tag erfasst hat, bleibt ``0.0`` in der Zahl mit Flag ``False``, wie N-736
      mit Zeile. Bis dahin waren sie ohne Zeile immer ``False``, und die Sichten mit ``inkl_nur_tageswerte`` rechneten
      die 0 als Messwert (Eigenverbrauch = PV, Quote 100 %). ``meta.netz_erfasst`` bleibt «Zeile UND beide Felder
      erfasst» (``_baue_fakt``) und schließt damit ``hat_zaehlerzeile`` weiter ein.
    * ⭐ **N-736 (12.10.2026), mit Zeile:** ein Netzfeld, das die Zeile nicht erfasst (0 ohne Herkunftseintrag,
      ``netzfeld_ist_erfasst``, N-734), füllt die Tagesebene — **nur dieses Feld**, und nur, wenn sie es erfasst; das
      erfasste Feld bleibt. Dieselbe Regel wie *Cockpit → Monat* (``aktueller_monat/quellen_leser.py``), nur ohne die
      HA-Statistik, die die Schicht nicht kennt. Ohne Tageswert bleibt das Feld nicht erfasst (``0.0`` in der Zahl,
      ``False`` im Flag) und die Sichten nehmen den Monat aus der Bilanz.
    """
    if monatsdaten is None:
        if tages_summe is None:
            return ZaehlerFakten(), False, False
        tageswert_gruppen.add(TAGESWERT_ZAEHLER)
        return (
            ZaehlerFakten(einspeisung_kwh=tages_summe.einspeisung_kwh, netzbezug_kwh=tages_summe.netzbezug_kwh),
            bool(tages_summe.einspeisung_erfasst), bool(tages_summe.netzbezug_erfasst),
        )
    werte: dict[str, float] = {}
    erfasst: dict[str, bool] = {}
    for feld in ("einspeisung_kwh", "netzbezug_kwh"):
        werte[feld] = getattr(monatsdaten, feld) or 0.0
        erfasst[feld] = netzfeld_ist_erfasst(monatsdaten, feld)
        if not erfasst[feld] and tages_summe is not None and getattr(tages_summe, feld.replace("_kwh", "_erfasst")):
            werte[feld] = getattr(tages_summe, feld)
            erfasst[feld] = True
            tageswert_gruppen.add(TAGESWERT_ZAEHLER)
    return ZaehlerFakten(**werte), erfasst["einspeisung_kwh"], erfasst["netzbezug_kwh"]


def _sonstiges_fakten(roh: _RohMonat, md_summen: Optional[dict], ertraege: float, ausgaben: float) -> SonstigesFakten:
    """Die Sonstiges-Gruppe eines Rohmonats — EINE Stelle für den Fakt und für Zeilen aus den Kanälen
    (``sonstiges_aus_zeilen``, HA-Bauform E4c)."""
    return SonstigesFakten(
        erzeugung_kwh=roh.sonstiges_erzeugung,
        abgabe_kwh=roh.sonstiges_abgabe,
        verbrauch_kwh=roh.sonstiges_verbrauch,
        eigenverbrauch_kwh=roh.sonstiges_eigenverbrauch,
        einspeisung_kwh=roh.sonstiges_einspeisung,
        bezug_pv_kwh=roh.sonstiges_bezug_pv,
        bezug_netz_kwh=roh.sonstiges_bezug_netz,
        einspeise_erloes_euro=roh.sonstiges_einspeise_erloes_euro,
        je_geraet={
            inv_id: SonstigesGeraetFakten(
                erzeugung_kwh=g["erzeugung"],
                verbrauch_kwh=g["verbrauch"],
                eigenverbrauch_kwh=g["eigenverbrauch"],
                einspeisung_kwh=g["einspeisung"],
                bezug_pv_kwh=g["bezug_pv"],
                bezug_netz_kwh=g["bezug_netz"],
                einspeise_erloes_euro=g.get("einspeise_erloes_euro", 0.0),
                hat_einspeise_erloes=bool(g.get("hat_einspeise_erloes")),
                abgabe_kwh=g.get("abgabe", 0.0),
            )
            for inv_id, g in roh.sonstiges_je_geraet.items()
        },
        ertraege_euro=round(ertraege, 2),
        ausgaben_euro=round(ausgaben, 2),
        netto_euro=round(ertraege - ausgaben, 2),
        anlage_ertraege_euro=round(md_summen["ertraege_euro"], 2) if md_summen else 0.0,
        anlage_ausgaben_euro=round(md_summen["ausgaben_euro"], 2) if md_summen else 0.0,
        hat_erzeuger_zeile=roh.hat_sonstigen_erzeuger,
        hat_verbraucher_zeile=roh.hat_sonstigen_verbraucher,
    )


def _wp_fakten(roh: _RohMonat) -> WpFakten:
    """Die Feldgruppe Wärmepumpe aus einem Rohmonat — EINE Konstruktion für den Fakt und für Zeilen, die keine
    Monatszeile sind (HA-Bauform E4d: ``wp_aus_zeilen``)."""
    return WpFakten(
        je_geraet={
            inv_id: WpGeraetFakten(strom_kwh=s, waerme_kwh=w, strom_kuehlen_kwh=k)
            for inv_id, (s, w, k) in roh.wp_je_geraet.items()
        },
        strom_kwh=roh.wp_strom,
        strom_mit_ersatz_kwh=roh.wp_strom_mit_ersatz,
        waerme_mit_ersatz_kwh=roh.wp_waerme_mit_ersatz,
        # N-885: der Kühlanteil derselben Geräte wie die zwei Teilmengen darüber — aus den Mengen je Gerät, damit der
        # Nachtrag des Modus-Splits (F-52, `laden._ergaenze_modus_split_ohne_abschluss`) mitzählt.
        strom_kuehlen_mit_ersatz_kwh=sum(
            g[2] for inv_id, g in roh.wp_je_geraet.items() if inv_id in roh.wp_geraete_mit_ersatz
        ),
        waerme_kwh=roh.wp_waerme,
        # N-673: ohne Messung der Achse keine Angabe (None), eine gemessene 0 bleibt 0.
        heizung_kwh=roh.wp_heizung if (roh.wp_heizung_gemessen or roh.wp_heizung > 0) else None,
        warmwasser_kwh=roh.wp_warmwasser if (roh.wp_warmwasser_gemessen or roh.wp_warmwasser > 0) else None,
        strom_heizen_kwh=roh.wp_strom_heizen,
        strom_warmwasser_kwh=roh.wp_strom_warmwasser,
        # P-433-3 S2: ohne gemessenen Heizstab-Zähler keine Angabe (None), eine gemessene 0 bleibt 0 (N-673-Bauform).
        heizstab_kwh=roh.wp_heizstab if roh.wp_heizstab_gemessen else None,
        # N-770 (F3): nur, wenn jedes Gerät mit Strom > 0 ihn misst.
        netz_eigener_tarif_kwh=roh.netz_eigener_tarif_kwh("waermepumpe"),
        heizung_gemessen=roh.wp_heizung_gemessen,
        warmwasser_gemessen=roh.wp_warmwasser_gemessen,
        strom_heizen_gemessen=roh.wp_strom_heizen_gemessen,
        strom_warmwasser_gemessen=roh.wp_strom_warmwasser_gemessen,
        strom_gemessen=roh.wp_strom_gemessen,
        waerme_gemessen=roh.wp_waerme_gemessen,
        hat_split=roh.wp_hat_split,
        waerme_ist_gesamt=roh.wp_waerme_ist_gesamt,
        modus_strom_heizen_kwh=roh.wp_modus_strom_heizen,
        modus_strom_kuehlen_kwh=roh.wp_modus_strom_kuehlen,
        modus_strom_warmwasser_kwh=roh.wp_modus_strom_warmwasser,
        modus_strom_lueften_kwh=roh.wp_modus_strom_lueften,
        modus_strom_entfeuchten_kwh=roh.wp_modus_strom_entfeuchten,
        modus_strom_funktionsfremd_abzug_kwh=(
            roh.wp_modus_strom_funktionsfremd_abzug
        ),
        nutzenergie_kuehlen_kwh=roh.wp_nutzenergie_kuehlen,
        nutzenergie_lueften_kwh=roh.wp_nutzenergie_lueften,
        nutzenergie_entfeuchten_kwh=roh.wp_nutzenergie_entfeuchten,
        modus_abdeckung_h=roh.wp_modus_abdeckung_h,
        modus_gemessen=roh.wp_modus_gemessen,
        modus_herkunft=dict(roh.wp_modus_herkunft),
        modus_strom_bezug_kwh=roh.wp_modus_strom_bezug,
        strom_nicht_aufgeteilt_kwh=roh.wp_strom_nicht_aufgeteilt,
        waerme_abgeleitet_kwh=roh.wp_waerme_abgeleitet,
        # `WpFakten` ist `frozen=True` — die Mengen frieren beim Übergang
        # mit ein, damit ein Leser sie nicht versehentlich fortschreibt.
        geraete_mit_strom=frozenset(roh.wp_geraete_mit_strom),
        geraete_mit_heizstab=frozenset(roh.wp_geraete_mit_heizstab),
        geraete_mit_waerme=frozenset(roh.wp_geraete_mit_waerme),
        geraete_e_heizen=frozenset(roh.wp_geraete_e_heizen),
        geraete_q_heizen=frozenset(roh.wp_geraete_q_heizen),
        geraete_e_warmwasser=frozenset(roh.wp_geraete_e_warmwasser),
        geraete_q_warmwasser=frozenset(roh.wp_geraete_q_warmwasser),
        geraete_e_kuehlen=frozenset(roh.wp_geraete_e_kuehlen),
        geraete_q_kuehlen=frozenset(roh.wp_geraete_q_kuehlen),
        geraete_luft_luft=roh.wp_geraete_luft_luft,
        geraete_luft_wasser=roh.wp_geraete_luft_wasser,
        abgrenzung_stoerung=roh.wp_abgrenzung,
    )


def wallbox_netzladung_der_zeilen(zeilen) -> float:
    """F12 (N-770/N-771 E6, F12a = A): Σ Netzladung der Wallbox-Zeilen nach der bisherigen Regel — derselbe SoT-Leser wie
    der Pool (``reader.get_emob_pv_netz_kwh``: Zähler des Versorgers außerhalb des Zuordnungsmonats, evcc-Wert, sonst
    Gesamt − PV auf den angereicherten Zeilen der Tagesquote). N_wb im gemeinsamen Zähler (``tarif._anteile_gemeinsam``)."""
    from backend.core.field_definitions import get_emob_pv_netz_kwh

    return sum(get_emob_pv_netz_kwh(z)[1] for z in zeilen if z)


def wallbox_aus_zeilen(
    investitionen: list[Investition], schluessel: MonatsSchluessel, zeilen: dict[int, dict], *,
    quote: Optional[float] = None,
) -> tuple[float, Optional[float], float]:
    """N-771 Rest 2 (E6): ``(Ladung aller Wallboxen, Netzbezug zum Wallbox-Tarif, Netzladung nach Regel)`` eines Monats
    aus Zeilen ``{inv_id: {feld: kWh}}``, die KEINE Monatszeile sind — *Cockpit → Monat* ohne Abschluss mit den
    Kalendermonats-Zeilen der E-Mob-Gruppe aus den Kanälen. Dieselbe Faltung (``_RohMonat.falte`` → ``imd_typ_beitrag``,
    F3 und Rückfall wie im Fakt) und dieselbe Größe wie ``EmobFakten.wallbox_ladung_alle_kwh`` /
    ``wallbox_netz_eigener_tarif_kwh`` / ``wallbox_netzladung_kwh`` — kein zweiter Rechenweg; die Bildungsstelle des
    Anteils bleibt ``tarif.komponenten_anteile``. ``quote``: der PV-Anteil des abgeleiteten Kanals der Gruppe — auf die
    Zeilen ohne eigene Aufteilung angewandt wie im Fakt (``reichere_ladezeilen_an``), bevor die Netzladung gelesen wird."""
    from backend.services.kanal.geraete_leser import herkunft_der_zeile

    roh = _RohMonat()
    je_id = {i.id: i for i in investitionen}
    gefaltet = []
    for inv_id, zeile in sorted(zeilen.items()):
        inv = je_id.get(int(inv_id))
        if inv is None or inv.typ != "wallbox" or not inv.ist_aktiv_im_monat(*schluessel) or not zeile:
            continue
        roh.falte(inv, zeile, source_provenance=herkunft_der_zeile(zeile))
        gefaltet.append(zeile)
    _ea, angereichert, _ = reichere_ladezeilen_an(eauto_daten=[], wallbox_daten=gefaltet, quote=quote)
    return roh.wallbox_ladung_alle, roh.netz_eigener_tarif_kwh("wallbox"), wallbox_netzladung_der_zeilen(angereichert)


def sonstiges_aus_zeilen(
    investitionen: list[Investition], schluessel: MonatsSchluessel, zeilen: dict[int, dict],
) -> SonstigesFakten:
    """Die Sonstiges-Gruppe eines Monats aus Zeilen ``{inv_id: {feld: kWh}}``, die KEINE Monatszeile sind —
    HA-Bauform E4c: Cockpit → Monat ohne Abschluss mit den Kalendermonats-Zeilen der Kanäle. Dieselbe Faltung
    (``_RohMonat.falte`` → ``imd_typ_beitrag``) und dieselbe Gruppe wie der Fakt; Geld trägt eine solche Zeile nicht."""
    from backend.services.kanal.geraete_leser import herkunft_der_zeile

    roh = _RohMonat()
    je_id = {i.id: i for i in investitionen}
    for inv_id, zeile in sorted(zeilen.items()):
        inv = je_id.get(int(inv_id))
        if inv is None or inv.typ != "sonstiges" or not inv.ist_aktiv_im_monat(*schluessel) or not zeile:
            continue
        roh.falte(inv, zeile, source_provenance=herkunft_der_zeile(zeile))
    return _sonstiges_fakten(roh, None, 0.0, 0.0)


def wp_kanal_zeile(inv: Investition, zeile: dict) -> tuple[dict, dict]:
    """Eine WP-Zeile aus den Kanälen (HA-Bauform E4d, ``kanal/wp_leser.py``) in der Form, die der Monatsabschluss
    schriebe — ``(verbrauch_daten, source_provenance)``.

    Die Mengen sind die Kanal-Δ (Herkunft ``kanal``). Dazu, wie der Abschluss (``energie_profil/
    modus_split_schreiben._schreibe_abgeleitete_waerme``): trägt die Zeile einen abgeleiteten Heizstrom und KEINE
    gemessene Heizwärme, ist die Heizwärme ``Heizstrom × gepflegte Effizienz`` mit der Marke ``jaz_modus_split``
    (Konzept Wärme/Klima §8.2: multipliziert ja, geteilt nie) — dieselbe Layer-Funktion
    (``modus_split.abgeleitete_heizwaerme_kwh``), sonst nennte derselbe Monat vor und nach dem Abschluss eine andere
    Wärme. Ohne gepflegte Effizienz entsteht keine (nie aus einem Default).
    """
    from backend.core.berechnungen.betriebsart_gemessen import abgeleiteter_heizstrom_kwh, summanden_gelten
    from backend.core.berechnungen.modus_split import REGEL_JAZ_MODUS_SPLIT, abgeleitete_heizwaerme_kwh
    from backend.core.betriebsmodus import HEIZEN, MODUS_STROM_FELD
    from backend.services.kanal.geraete_leser import herkunft_der_zeile

    daten = dict(zeile)
    herkunft = herkunft_der_zeile(daten)
    # N-845 (Gegenentwurf Punkt 5): die Heizwärme entsteht nur aus ABGELEITETEM Heizstrom — hat Heizen einen Zähler,
    # keine; neben einem anderen Zähler aus dem Heizen-Wert nach Deckel (dieselbe Regel wie der Abschluss).
    heiz_strom = (abgeleiteter_heizstrom_kwh(daten, summanden_zaehlen=summanden_gelten(inv.parameter))
                  if daten.get(MODUS_STROM_FELD[HEIZEN]) is not None else None)
    if "heizenergie_kwh" not in daten and heiz_strom is not None and heiz_strom > 0:
        waerme = abgeleitete_heizwaerme_kwh(heiz_strom, inv.parameter)
        if waerme is not None:
            daten["heizenergie_kwh"] = waerme
            herkunft["verbrauch_daten.heizenergie_kwh"] = {"source": "kanal", "abgeleitet": REGEL_JAZ_MODUS_SPLIT}
    return daten, herkunft


def wp_aus_zeilen(
    investitionen: list[Investition], schluessel: MonatsSchluessel, zeilen: dict[int, dict],
) -> WpFakten:
    """Die WP-Gruppe eines Monats aus Zeilen ``{inv_id: {feld: kWh}}``, die KEINE Monatszeile sind — HA-Bauform E4d:
    Cockpit → Monat ohne Abschluss mit den Kalendermonats-Zeilen der Kanäle. Dieselbe Faltung (``_RohMonat.falte`` →
    ``imd_typ_beitrag``) und dieselbe Konstruktion (``_wp_fakten``) wie der Fakt."""
    roh = _RohMonat()
    je_id = {i.id: i for i in investitionen}
    for inv_id, zeile in sorted(zeilen.items()):
        inv = je_id.get(int(inv_id))
        if inv is None or inv.typ != "waermepumpe" or not inv.ist_aktiv_im_monat(*schluessel) or not zeile:
            continue
        daten, herkunft = wp_kanal_zeile(inv, zeile)
        roh.falte(inv, daten, source_provenance=herkunft)
    return _wp_fakten(roh)
