"""Finanzen von *Cockpit → Monat*: Tarife und Preise des Monats, Komponenten-Ersparnis, Betriebskosten und sonstige
Positionen, die T-Konto-Zeilen je Investition und das eMob-Aggregat mit Effizienz und spezifischem Ertrag.
"""
# Vorlage 2 des Refactorings grosser Dateien (18.09.2026): Abschnitte des Endpunkts
# `get_aktueller_monat` byte-identisch als Funktionen, Schnittstelle als Schluesselwort-
# Parameter und Rueckgabe-Dict; der Endpunkt orchestriert. Kein Verhaltenswechsel — Gate ist
# `plans/skript-golden-master-aktueller-monat.py` (alte gegen neue Antworten, bitgleich).
from dataclasses import dataclass
from datetime import date
from typing import Optional
from sqlalchemy import select
from backend.models.investition import InvestitionMonatsdaten
from backend.models.monatsdaten import Monatsdaten
from backend.services.strompreis_aggregator import (
    PREIS_HERKUNFT_STAMM,
    PREIS_HERKUNFT_VORBELEGUNG,
    aufgeloester_monatspreis,
)
from backend.api.routes.strompreise import lade_tarife_fuer_anlage, resolve_einspeise_preis_cent
from backend.core.berechnungen.anlagen_kwp import anlagen_kwp
from backend.core.berechnungen import (
    betriebskosten_je_investition,
    bewerte_eigenverbrauch,
    eauto_effizienz_monat,
    einspeise_erloes_euro,
    spezifischer_ertrag_kwh_kwp,
)
from backend.services.einspeise_erloes_service import get_neg_preis_einspeisung_monat
from backend.core.zahlenformat import fmt_zahl
from backend.services.eauto_wirtschaftlichkeit import (
    compute_emob_pool_attribution,
    entscheide_emob_heimladung,
)
from backend.services.emob_kontext import lade_emob_kontext
from backend.services.monats_fakten import SonstigesFakten, grundpreis_des_monats, komponenten_anteile, stromrechnung_euro
from backend.core.berechnungen import abgetretene_bkw_ids
from backend.core.wirtschaftlichkeit_defaults import (
    EINSPEISEVERGUETUNG_DEFAULT_CENT,
    NETZBEZUG_DEFAULT_CENT,
)
from backend.core.investition_parameter import ist_dienstlich, ist_gast_eauto, km_der_verteilung
from backend.api.routes.aktueller_monat.schemas import InvestitionFinancialDetail
from backend.api.routes.aktueller_monat.tkonto import _baue_investition_financial
from backend.api.routes.aktueller_monat.vergleich import _zeittarif_preis


async def finanzen_des_monats(*, _zt_cache, anlage_id, db, eigenverbrauch, einspeisung, jahr, monat, netzbezug, tarif_fakten=None, anteile=None):
    """Finanzen: Tarife, Netzbezugskosten, Einspeise-Erloes, EV-Ersparnis (N-267: eigener Tarif-Cache je Aufruf).

    Aus `get_aktueller_monat` Zeilen 772-899 (Stand vor dem Umzug) byte-identisch herausgeloest — Vorlage 2.
    """
    # ── Finanzen ──
    einspeise_erloes = None
    einspeisung_neg_preis = None
    nicht_vergueteter_erloes = None
    netzbezug_kosten = None
    netzbezug_arbeitspreis_kosten = None
    ev_ersparnis = None
    netzbezug_preis_cent = None
    netzbezug_preis_effektiv_cent = None
    netzbezug_preis_herkunft = None
    netzbezug_preis_abdeckung = None
    ev_preis_cent = None
    ev_preis_herkunft = None
    einspeise_cent = None
    grundgebuehr = None
    grundgebuehr_aufteilung = None
    zaehlergebuehr_jahr = None

    # Die Monatszeile trägt sowohl den flexiblen Durchschnittspreis als auch die
    # Gas-/Kraftstoffpreise. Sie wird VOR dem Finanzblock geladen, weil der
    # Durchschnittspreis in die Kosten eingeht (siehe unten) — vorher lag der
    # Load hinter der Berechnung und stand erst zu spät zur Verfügung.
    md_result = await db.execute(
        select(Monatsdaten).where(
            Monatsdaten.anlage_id == anlage_id,
            Monatsdaten.jahr == jahr,
            Monatsdaten.monat == monat,
        )
    )
    md_for_gas = md_result.scalar_one_or_none()
    monats_gaspreis = md_for_gas.gaspreis_cent_kwh if md_for_gas else None
    monats_benzinpreis = md_for_gas.kraftstoffpreis_euro if md_for_gas else None
    # Flexibler Tarif: Durchschnittspreis aus Monatsdaten lesen
    netzbezug_durchschnittspreis = (
        md_for_gas.netzbezug_durchschnittspreis_cent if md_for_gas else None
    )

    # Tarif DES angezeigten Monats (ADR-002/P8) — der Endpoint bedient jeden
    # Monat über `jahr`/`monat`, nicht nur den laufenden. Mit dem heutigen Tarif
    # wich er von Cockpit/Monat ab, sobald ein Tarifwechsel dazwischenlag; und
    # ein Tarif ab Monatsmitte hätte hier sofort gegolten, dort erst im
    # Folgemonat (Stichtag = Monatserster). Wie `stichtag_vj` weiter oben.
    tarife = await lade_tarife_fuer_anlage(
        db, anlage_id, target_date=date(jahr, monat, 1)
    )
    allgemein_tarif = tarife.get("allgemein")
    if allgemein_tarif:
        # G19-1 K3: jährliche Zählergebühr (Ausweis in der Jahresaufstellung,
        # NICHT verrechnet) — Frontend zeigt sie nur im Jahres-Finanzblock.
        zaehlergebuehr_jahr = allgemein_tarif.zaehlergebuehr_euro_jahr
    # ⭐ N-712 (12.10.2026, Entscheid Gernot: Kanon ist der Monatspreis der Monats-Fakten): auch OHNE Tarif zum
    # Stichtag (Monate vor dem ersten Tarif) rechnet dieser Block — mit der Vorbelegung, wie die Monats-Fakten
    # (`monats_fakten/tarif.py::_lade_tarif`: Stammpreis `NETZBEZUG_DEFAULT_CENT`, Vergütung
    # `EINSPEISEVERGUETUNG_DEFAULT_CENT`, kein Grundpreis), Cockpit → Übersicht, PDF und HA-Export. Bis dahin stand hier
    # `if allgemein_tarif:` — der Monat hatte keine Geldposten („fehlende_posten: Stromrechnung"), und Cockpit → Jahr lag
    # um diese Monate unter der Übersicht (Fall C: E-Auto 495,00 statt 675,00 €). Die Herkunft des Preises sagt es
    # (`vorbelegung`, P4 — die Zahl steht, der Hinweis sagt, woher sie kommt); der Daten-Checker meldet die Lücke.
    # N-267: mit Zeitfenstern der gewichtete Preis, sonst die Spalte.
    netzbezug_preis_cent = await _zeittarif_preis(
        db, anlage_id, jahr, monat, allgemein_tarif,
        NETZBEZUG_DEFAULT_CENT, _zt_cache,
    )
    einspeise_cent = (
        allgemein_tarif.einspeiseverguetung_cent_kwh
        if allgemein_tarif is not None and allgemein_tarif.einspeiseverguetung_cent_kwh is not None
        else EINSPEISEVERGUETUNG_DEFAULT_CENT
    )
    # #392: variable Einspeisevergütung — der gepflegte Satz des Monats
    # schlägt den Stammwert. Anders als beim Netzbezug (der „Verwendeter
    # Tarif" und Effektiv-Preis getrennt ausliefert) gibt es hier nur EIN
    # Response-Feld — Erlös, T-Konto und Anzeige tragen dieselbe Zahl.
    # Laufender Monat ohne gepflegten Wert → Stammwert (Auftrag #392).
    einspeise_cent = resolve_einspeise_preis_cent(md_for_gas, einspeise_cent)
    # Der Preis, mit dem GELD gerechnet wird: bei flexiblem Tarif der
    # verbrauchsgewichtete Monatsdurchschnitt, sonst der Tarif-Arbeitspreis.
    # `netzbezug_preis_cent` bleibt daneben der ausgelieferte Tarif-Wert
    # (Response-Feld „Verwendeter Tarif") und wird NICHT überschrieben.
    #
    # Bis v4.0.6 versprach hier nur ein Kommentar die Überschreibung — gebaut
    # war sie nie: Netzbezugskosten, EV-Ersparnis und der WP-Fallback des
    # laufenden Monats rechneten mit dem Tarifpreis, während der Vorjahres-
    # Pfad (`_load_vorjahr`) und die per-Investition-Details längst den
    # Durchschnitt nahmen. Derselbe Monat trug damit je nach Sicht zwei
    # Beträge, und in Cockpit → Monat passte die Ø-Preis-Kachel nicht zu
    # ihrer eigenen Kostenzeile (Forum simon42 #89667, Algie).
    #
    # Aufgelöst über den SoT-Helper, NICHT über `durchschnitt or tarif`:
    # ein Monats-Ø von **0,0 ct** ist bei dynamischem Tarif real (viele
    # Negativpreis-Stunden) und wäre als falsy stillschweigend auf den
    # Tarifpreis zurückgefallen — die 0-Werte-Falle.
    # ⭐ **#412 (11.09.2026): die Kaskade hat eine dritte Stufe bekommen** —
    # gepflegt → **gemessen** → Zeitfenster → Stamm. Zwischen dem
    # abgerechneten Ø und dem Tarifpreis fehlte die **Messung**: Wer einen
    # dynamischen Tarif hat, sah im laufenden Monat den festen Tarif,
    # obwohl eedc die Stundenpreise mitschreibt (OB73-gif).
    _preis = await aufgeloester_monatspreis(
        db, anlage_id, jahr, monat, md_for_gas, allgemein_tarif,
    )
    netzbezug_preis_effektiv_cent = _preis.cent
    netzbezug_preis_herkunft = (
        PREIS_HERKUNFT_VORBELEGUNG
        if allgemein_tarif is None and _preis.herkunft == PREIS_HERKUNFT_STAMM
        else _preis.herkunft
    )
    netzbezug_preis_abdeckung = _preis.abdeckung
    # N-607 (03.10.2026, SOLL Flex-Tarife A-2): die Eigenverbrauchs-Ersparnis bewertet VERMIEDENEN Bezug — mit dem
    # EV-gewichteten Ø der gemessenen Stundenpreise, wenn es ihn gibt, sonst mit dem Bezugspreis. Dieselbe Regel wie
    # die Monats-Fakten (`finanz_zeilen.py`, `finanz_aggregat.py`), die Übersicht, Monatsreihe, PDF und HA-Export
    # speisen. Bis dahin nahm diese Route den bezugsgewichteten Ø (Probe: 160,00 € gegen 40,00 €). Die
    # Stromrechnung bleibt beim Bezugspreis.
    ev_preis_cent = _preis.ev_cent if _preis.ev_cent is not None else netzbezug_preis_effektiv_cent
    ev_preis_herkunft = "ev_gemessen" if _preis.ev_cent is not None else netzbezug_preis_herkunft

    if einspeisung is not None:
        # §51 EEG: siehe `_load_vorjahr` für Begründung.
        m_neg = await get_neg_preis_einspeisung_monat(db, anlage_id, jahr, monat)
        m_erloes = einspeise_erloes_euro(
            einspeisung_kwh=einspeisung,
            neg_preis_kwh=m_neg,
            verguetung_ct_kwh=einspeise_cent,
        )
        einspeise_erloes = round(m_erloes.erloes_euro, 2)
        # Den Abzug mitgeben, sonst ist die Kürzung im Erlös unsichtbar.
        # `m_neg is None` = Anlage nicht §51-pflichtig / keine Mitschrift.
        if m_neg is not None:
            einspeisung_neg_preis = round(m_erloes.nicht_verguetete_kwh, 1)
            nicht_vergueteter_erloes = round(m_erloes.nicht_vergueteter_erloes_euro, 2)
    if netzbezug is not None:
        # N-769 (30.10.2026): Σ der Grundpreise aller gültigen Tarife (allgemein + eigener WP-/Wallbox-Tarif) aus der
        # einen Bildungsstelle der Tarif-Fakten — bis dahin nur `allgemein_tarif.grundpreis_euro_monat`.
        _grundpreis = grundpreis_des_monats(tarife)
        grundpreis = _grundpreis.summe_euro
        # ⭐ N-770 E2 (30.10.2026): die Stromrechnung entsteht an der EINEN Stelle der Tarif-Fakten
        # (`monats_fakten.stromrechnung_euro`) — mit dem Haushaltspreis und dem Grundpreis DER FAKTEN, wo der Monat einen
        # Fakt hat (`tarif_fakten`), sonst (laufender Monat ohne Abschluss) mit derselben Kaskade hier oben
        # (`aufgeloester_monatspreis`, dieselbe Funktion wie `monats_fakten/tarif.py::_lade_tarif`). `anteile`: der
        # gemessene Netzbezug zum WP-/Wallbox-Tarif (`komponenten_anteile`), sonst `None`.
        _haushaltspreis = (
            tarif_fakten.netzbezug_preis_cent if tarif_fakten is not None else netzbezug_preis_effektiv_cent
        )
        _grundpreis_summe = tarif_fakten.grundpreis_euro_monat if tarif_fakten is not None else grundpreis
        netzbezug_kosten = round(stromrechnung_euro(netzbezug, _haushaltspreis, _grundpreis_summe, anteile), 2)
        # Der reine Arbeitspreis-Anteil OHNE Grundpreis. Reiner Ausweis für
        # die Ø-Preis-Kachel: dort stehen kWh und € nebeneinander, und wer
        # sie dividiert, muss auf die Kopfzahl kommen. Mit den Gesamtkosten
        # ging das nie auf (559 kWh · 210,45 € ⇒ 37,6 ct statt 33 ct —
        # Forum simon42 #89667, Algie). Kein zweiter Kostenposten.
        netzbezug_arbeitspreis_kosten = round(stromrechnung_euro(netzbezug, _haushaltspreis, 0.0, anteile), 2)
        # G19-1 K3 (R19-3): Grundgebühr separat ausweisen — steckt bereits
        # in netzbezug_kosten (kein zweiter Posten, nur Annotation).
        grundgebuehr = round(grundpreis, 2)
        # N-769: je Verwendung, nur wenn ein eigener Komponenten-Tarif beiträgt (sonst None) — Herleitung und Teaser.
        if _grundpreis.aufteilung is not None:
            grundgebuehr_aufteilung = {k: round(v, 2) for k, v in _grundpreis.aufteilung.items()}
    if eigenverbrauch is not None:
        # N-770 E2: dieselbe Formel wie `finanz_aggregat` (Layer `bewerte_eigenverbrauch`) — mit gemessenem Netzbezug zum
        # WP-Tarif der PV-Anteil der Wärmepumpe zum WP-Tarif, sonst bitgleich `EV × ev_preis / 100`.
        ev_ersparnis = round(bewerte_eigenverbrauch(
            eigenverbrauch, ev_preis_cent,
            anteile.wp_pv_kwh if anteile is not None else None,
            anteile.wp_cent if anteile is not None else None,
        ).euro, 2)
    # Der Netto-Ertrag entsteht hier NICHT mehr (bis 03.10.2026: `einspeise_erloes + ev_ersparnis`, ohne USt,
    # BKW-Rest, Erlös eigener Satz und Sonstiges — N-601). Er ist Stufe 1 der Ergebnis-Leiter und wird in
    # `ergebnis_des_monats` über den Layer gebildet, sobald alle Posten feststehen.
    _loc = locals()  # nur gebundene Namen zurueckgeben — ein bedingt gesetzter Name bleibt sonst UnboundLocal
    return {k: _loc[k] for k in ("allgemein_tarif", "einspeise_cent", "einspeise_erloes", "einspeisung_neg_preis", "ev_ersparnis", "ev_preis_cent", "ev_preis_herkunft", "grundgebuehr", "grundgebuehr_aufteilung", "monats_benzinpreis", "monats_gaspreis", "netzbezug_arbeitspreis_kosten", "netzbezug_durchschnittspreis", "netzbezug_kosten", "netzbezug_preis_abdeckung", "netzbezug_preis_cent", "netzbezug_preis_effektiv_cent", "netzbezug_preis_herkunft", "nicht_vergueteter_erloes", "tarife", "zaehlergebuehr_jahr",) if k in _loc}


async def komponenten_anteile_des_monats(db, anlage_id, jahr, monat, monats_fakt, wp_kanal, netzbezug, *,
                                         emob_kanal=({}, None), investitionen=()):
    """N-770/N-771: die gemessenen Anteile zum WP-/Wallbox-Tarif für *Cockpit → Monat* — über die eine Bildungsstelle
    (``monats_fakten.komponenten_anteile``) mit dem Tarif und den Mengen des Fakts; die WP-Mengen wie die WP-Abschnitte
    der Route (``_wp_sicht``: aus den Kanälen, wo der Monat keine WP-Zeile hat).

    **Laufender Monat ohne Abschluss** (E3, Auftrag Fassung 2): ohne Fakt kommt N aus der Kanal-Zeile der WP-Gruppe
    (``wp_kanal`` — ``monats_fakten.wp_aus_zeilen`` über ``wp_kanal_zeile``; der Kanal des Felds zählt zum Kanal-Bedarf
    der WP, die Gruppe deckt den Monat also nur MIT ihm) und der Tarif über ``monatstarif_der_route``
    (``tarif_des_monats``, dieselbe Auflösung wie die Schicht). Ohne gemessenes N keine Abfrage.

    ⭐ **N-771 Rest 2 (E6): die Wallbox ebenso** — ``emob_kanal`` = ``(Kanal-Zeilen der E-Mob-Gruppe, PV-Quote)``
    (``quellen_leser._geraete_aus_kanaelen``; nur gefüllt, wenn die Gruppe den Monat bis jetzt deckt — der Kanal des
    Felds gehört zu ihrem Kanal-Bedarf, ein Zuordnungsmonat deckt also nicht). Ladung aller Wallboxen, N_wb und die
    Netzladung nach Regel (F12) entstehen über ``monats_fakten.wallbox_aus_zeilen`` (dieselbe Faltung wie der Fakt),
    der Anteil an derselben Bildungsstelle (Klemme N_wb ≤ min(Ladung, Netzbezug − N_wp)); F6 über
    ``netzanteil_preise_des_monats(…, ["waermepumpe", "wallbox"])``. F11 gilt in der E-Mob-Zeile des Pools
    (``aggregation.emob_heimladung_pool``, Rest 1 eingeschlossen)."""
    if netzbezug is None:
        return None
    wb = _wallbox_aus_kanal(investitionen, jahr, monat, emob_kanal)
    if monats_fakt is None:
        return await _anteile_ohne_fakt(db, anlage_id, jahr, monat, netzbezug, wp_kanal, wb)
    wp = wp_kanal if wp_kanal is not None else monats_fakt.wp
    e = monats_fakt.emob
    ladung, n_wb, netzladung = wb if wb is not None else (
        e.wallbox_ladung_alle_kwh, e.wallbox_netz_eigener_tarif_kwh, e.wallbox_netzladung_kwh)
    return komponenten_anteile(
        netzbezug, monats_fakt.tarif,
        wp_strom_kwh=wp.strom_kwh, wp_netz_eigener_tarif_kwh=wp.netz_eigener_tarif_kwh,
        wallbox_ladung_kwh=ladung, wallbox_netz_eigener_tarif_kwh=n_wb, wallbox_netzladung_kwh=netzladung,
    )


def _wallbox_aus_kanal(investitionen, jahr, monat, emob_kanal):
    """N-771 Rest 2: ``(Ladung aller Wallboxen, N_wb, Netzladung nach Regel)`` aus den Kanal-Zeilen der E-Mob-Gruppe —
    ``None`` ohne Wallbox-Zeile darin (dann gelten die Mengen des Fakts)."""
    zeilen, quote = emob_kanal
    wb_ids = {i.id for i in investitionen if i.typ == "wallbox"}
    wb_zeilen = {i: z for i, z in (zeilen or {}).items() if i in wb_ids}
    if not wb_zeilen:
        return None
    from backend.services.monats_fakten import wallbox_aus_zeilen

    return wallbox_aus_zeilen(list(investitionen), (jahr, monat), wb_zeilen, quote=quote)


async def _anteile_ohne_fakt(db, anlage_id, jahr, monat, netzbezug, wp_kanal, wb):
    """Laufender Monat ohne Fakt: N der WP aus der Kanal-Zeile der WP-Gruppe (E3), N_wb aus der E-Mob-Gruppe (Rest 2);
    Tarif über ``monatstarif_der_route``, F6 über ``netzanteil_preise_des_monats`` für die gemessenen Verwendungen."""
    n_wp = wp_kanal.netz_eigener_tarif_kwh if wp_kanal is not None else None
    n_wb = wb[1] if wb is not None else None
    if n_wp is None and n_wb is None:
        return None
    import dataclasses
    from datetime import date as _date

    from backend.api.routes.strompreise import lade_tarife_fuer_anlage
    from backend.services.monats_fakten.tarif import netzanteil_preise_des_monats

    tarif = await monatstarif_der_route(db, anlage_id, jahr, monat)
    verwendungen = [v for v, eigen, n in (("waermepumpe", tarif.wp_eigener_tarif, n_wp),
                                          ("wallbox", tarif.wallbox_eigener_tarif, n_wb)) if eigen and n is not None]
    if verwendungen:
        # F6 wie die Monats-Fakten (`mit_netzanteil_preisen`): HT/NT über N bzw. Netzbezug − N.
        _f6 = await netzanteil_preise_des_monats(
            db, anlage_id, (jahr, monat), await lade_tarife_fuer_anlage(db, anlage_id, target_date=_date(jahr, monat, 1)),
            tarif, verwendungen,
        )
        tarif = dataclasses.replace(tarif, netzanteil_preise=_f6) if _f6 is not None else tarif
    return komponenten_anteile(
        netzbezug, tarif,
        wp_strom_kwh=wp_kanal.strom_kwh if wp_kanal is not None else 0.0, wp_netz_eigener_tarif_kwh=n_wp,
        wallbox_ladung_kwh=wb[0] if wb is not None else 0.0, wallbox_netz_eigener_tarif_kwh=n_wb,
        wallbox_netzladung_kwh=wb[2] if wb is not None else 0.0,
    )


def anteile_antwort(anteile) -> dict:
    """Die Antwortfelder der Anteile (gerundet am Antwortrand): ``netzbezug_anteile``, ``ev_ersparnis_wp_tarif_*``."""
    if anteile is None:
        return {"netzbezug_anteile": None, "ev_ersparnis_wp_tarif_kwh": None, "ev_ersparnis_wp_tarif_cent": None}
    return {
        "netzbezug_anteile": [
            {**d, "kwh": round(d["kwh"], 2), "cent": round(d["cent"], 2), "euro": round(d["euro"], 2),
             "gemessen_kwh": round(d["gemessen_kwh"], 2)}
            for d in anteile.als_dict()
        ],
        "ev_ersparnis_wp_tarif_kwh": round(anteile.wp_pv_kwh, 2) if anteile.wp_pv_kwh is not None else None,
        "ev_ersparnis_wp_tarif_cent": round(anteile.wp_cent, 2) if anteile.wp_cent is not None else None,
        **({"netzbezug_rest_preis_cent": round(anteile.haushalt_cent, 2)} if anteile.haushalt_cent is not None else {}),
    }


def komponenten_ersparnis(*, get_val):
    """Komponenten-Ersparnis: WP-Strom/-Waerme und die Ersparnis-Startwerte fuer WP und E-Mob.

    Aus `get_aktueller_monat` Zeilen 900-911 (Stand vor dem Umzug) byte-identisch herausgeloest — Vorlage 2.
    """
    # ── Komponenten-Ersparnis ──
    wp_ersparnis = None
    wp_ersparnis_berechnung_text: Optional[str] = None
    emob_ersparnis = None

    # Monats-Gaspreis (für WP-Ersparnis hier + Per-Investition-Block unten) wird
    # oben mit der Monatszeile geladen. Drift-Audit Domäne A1 / Issue #178: ohne
    # diesen Override fiel der Code auf hartcodierte 10ct zurück.

    wp_waerme = get_val("wp_waerme_kwh")
    wp_strom = get_val("wp_strom_kwh")
    _loc = locals()  # nur gebundene Namen zurueckgeben — ein bedingt gesetzter Name bleibt sonst UnboundLocal
    return {k: _loc[k] for k in ("emob_ersparnis", "wp_ersparnis", "wp_ersparnis_berechnung_text", "wp_strom", "wp_waerme",) if k in _loc}


def betriebskosten_des_monats(investitionen, jahr: int, monat: int) -> tuple[Optional[float], Optional[float], Optional[int]]:
    """(Σ Monatsanteil, Σ Jahresbetrag, Anzahl) der Betriebskosten der IM MONAT aktiven Investitionen.

    N-602 (03.10.2026): bis dahin zählte die Kachel „Monatsergebnis" jede aktive Investition mit Betriebskosten in
    JEDEN Monat — auch Jahre vor ihrer Anschaffung (Probe: PV 120 €/J seit 2024, E-Auto 600 €/J ab 14.08.2026,
    September 2025 ⇒ 60 € statt 10 €), während die T-Konto-Zeile darunter seit #402 über `ist_aktiv_im_monat` filtert.
    Dieselbe Klasse eine Stelle später. Gerufen vom Monat UND vom Vorjahresmonat (`vergleich._load_vorjahr`).

    A6: dieselbe Filtermenge trägt Σ Monatsanteil UND Σ Jahresbetrag/Anzahl — ein zweiter Durchlauf mit anderem
    Filter wäre eine Herleitung, die auf eine andere Zahl führt als die Zeile daneben.

    N-699 (12.10.2026): der Monatsanteil kommt aus der Laufzeit-Regel des Layers (``betriebskosten_je_investition``)
    und bleibt **ungerundet** — gerundet wird an der Darstellung. Bis dahin stand er hier auf Cent gerundet, und
    Cockpit → Jahr summierte die gerundeten Monate (100 €/Jahr ⇒ 99,96 statt 100,00 €, wie Übersicht und ROI).
    Der Jahresbetrag daneben ist eine Eingabe und bleibt auf Cent gerundet.
    """
    anteile = betriebskosten_je_investition(investitionen, [(jahr, monat)])
    bk_jahre = [(i.betriebskosten_jahr or 0) for i in investitionen if i.id in anteile]
    bk_summe = sum(anteile.values())
    if bk_summe > 0:
        return bk_summe, round(sum(bk_jahre), 2), len(bk_jahre)
    return None, None, None


def betriebskosten_und_sonstige_positionen(*, investitionen, monats_fakt, jahr, monat):
    """Betriebskosten anteilig (nur im Monat aktive Investitionen, N-602) und die sonstigen Ertraege/Ausgaben.

    Aus `get_aktueller_monat` Zeilen 1186-1235 (Stand vor dem Umzug) herausgeloest — Vorlage 2.
    """
    # ── Betriebskosten anteilig ──
    betriebskosten_anteilig, betriebskosten_anteilig_jahr, betriebskosten_anteilig_anzahl = (
        betriebskosten_des_monats(investitionen, jahr, monat)
    )

    # ── Sonstige Erträge / Ausgaben über alle Investitionen aggregieren ──
    # Pro Investition gehen Detail-Zeilen ins T-Konto (siehe
    # investitionen_financials weiter unten). Aggregate als eigenes Feld
    # exponiert; seit 03.10.2026 gehen sie als Posten in die Ergebnis-Leiter (Stufe 1), der Client rechnet nicht mehr.
    #
    # Aus den Monats-Fakten (P10): dort gilt die Sichtbarkeitsregel einmal
    # (`aktiv` = wie gelöscht **plus** Laufzeit Anschaffung→Stilllegung, detLAN
    # [[feedback_anschaffungsdatum_grenze]], #236/#308 — Finanzpositionen sind
    # keine Ausnahme), und die Positionen hängen dort wie hier NICHT am Typ
    # (#310). Symmetrie zur Komponenten-Zeitreihe: dieselbe Quelle.
    #
    # G19-1: Basis-Positionen (Monatsdaten.sonstige_positionen, Anlage-Ebene)
    # wirken GENAU wie IMD-Positionen: eigene T-Konto-Zeile „Anlage — Sonstige …"
    # (anlage_*-Felder, reiner Ausweis) + einmalig in die Totals gefaltet
    # (R15-5-Muster: kein zweiter Kostenposten). `SonstigesFakten` hält beides
    # getrennt: die Totals tragen den Anlage-Anteil bereits.
    _sonstiges_fakten = monats_fakt.sonstiges if monats_fakt else SonstigesFakten()
    sonstige_ertraege_total = _sonstiges_fakten.ertraege_euro
    sonstige_ausgaben_total = _sonstiges_fakten.ausgaben_euro
    sonstige_netto_total = _sonstiges_fakten.netto_euro
    anlage_sonstige_ertraege = _sonstiges_fakten.anlage_ertraege_euro
    anlage_sonstige_ausgaben = _sonstiges_fakten.anlage_ausgaben_euro

    _loc = locals()  # nur gebundene Namen zurueckgeben — ein bedingt gesetzter Name bleibt sonst UnboundLocal
    return {k: _loc[k] for k in ("anlage_sonstige_ausgaben", "anlage_sonstige_ertraege", "betriebskosten_anteilig", "betriebskosten_anteilig_anzahl", "betriebskosten_anteilig_jahr", "sonstige_ausgaben_total", "sonstige_ertraege_total", "sonstige_netto_total",) if k in _loc}


async def t_konto_je_investition(*, monats_fakt=None, _zt_cache, allgemein_tarif, anlage_id, db, einspeise_cent, investitionen, jahr, monat, monats_benzinpreis, monats_gaspreis, netzbezug_preis_effektiv_cent, tarife, ev_preis_cent=None):
    """Per-Investition Finanzdetails (T-Konto) — laedt die InvestitionMonatsdaten je Investition (P10-Ausnahme PER_INVESTITION).

    Aus `get_aktueller_monat` Zeilen 1817-1930 (Stand vor dem Umzug) byte-identisch herausgeloest — Vorlage 2.

    N-609: die WP-Zeile liest ihre Mengen aus ``monats_fakt.wp.je_geraet`` (dieselben wie Übersicht und
    Komponenten-Zeitreihe); ohne Fakten-Eintrag aus der IMD-Zeile wie bisher.
    """
    # ── Per-Investition Finanzdetails (T-Konto) ──
    investitionen_financials: list[InvestitionFinancialDetail] = []
    # N-712: ohne Tarif zum Stichtag (vor dem ersten Tarif) rechnet das T-Konto mit der Vorbelegung wie die
    # Monats-Fakten — bis dahin `if investitionen and allgemein_tarif:` (keine Zeilen, keine WP-/E-Mob-Ersparnis).
    if investitionen:
        # `is not None` statt `or`: ein gepflegter Monats-Ø von 0,0 ct ist ein Wert (dieselbe Regel wie die Vergütung
        # eine Zeile darunter); oben ist der Preis seit N-712 immer gesetzt, der Rückfall ist nur noch Schutz.
        netz_p = (
            netzbezug_preis_effektiv_cent if netzbezug_preis_effektiv_cent is not None else NETZBEZUG_DEFAULT_CENT
        )
        # `einspeise_cent` ist oben bereits mit `is not None` aufgelöst — ein
        # `or` hätte hier nur noch den gepflegten Wert **0** überschrieben und
        # dem T-Konto eine andere Vergütung gegeben als der Zeile darüber.
        einsp_p = einspeise_cent if einspeise_cent is not None else EINSPEISEVERGUETUNG_DEFAULT_CENT
        # ⭐ N-713 (12.10.2026): WP- und Wallbox-Preis des Monats aus den Monats-Fakten (`wp_preis_cent`,
        # `wallbox_preis_effektiv_cent`), dieselben wie Übersicht, Hubs, HA-Export und Aussichten. Bis dahin stand hier
        # `_zeittarif_preis(tarife.get("waermepumpe"/"wallbox"), …)` — ohne eigenen WP-/Wallbox-Tarif ist das die
        # Zeile des Allgemeintarifs (`tarife_zum_stichtag`), also dessen Spalte statt des gepflegten bzw. gemessenen
        # Monats-Ø (gemessen K5a 10/2025: WP 43,33 statt 61,33 €, E-Auto 93,60 statt 99,00 €).
        _tarif = await monatstarif_der_route(db, anlage_id, jahr, monat, monats_fakt)
        wp_p = _tarif.wp_preis_cent
        wb_p = _tarif.wallbox_preis_effektiv_cent
        # WP-Ersparnis pro Investition siehe wp_wirtschaftlichkeit.berechne_wp_ersparnis()
        # — nicht mehr lokal mit hartcodiertem Gaspreis berechnet (Drift-Audit A1).
        # Der monatliche Gaspreis-Override wird oben (md_for_gas) bereits geladen.

        # Alle InvestitionMonatsdaten in einem Query laden
        all_ids = [i.id for i in investitionen]
        all_imd_result = await db.execute(
            select(InvestitionMonatsdaten).where(
                InvestitionMonatsdaten.investition_id.in_(all_ids),
                InvestitionMonatsdaten.jahr == jahr,
                InvestitionMonatsdaten.monat == monat,
            )
        )
        imd_by_inv: dict[int, dict] = {}
        _imd_objekte = all_imd_result.scalars().all()
        for imd in _imd_objekte:
            imd_by_inv[imd.investition_id] = imd.verbrauch_daten or {}

        # Wallbox-Pool-Attribution für die E-Auto-Komponente: bei evcc-Setups
        # steht die Ladung auf der Wallbox-IMD, das E-Auto trägt nur km. Ohne
        # diese Attribution rechnet die Komponente mit netz=0 + extern=0 und
        # weicht vom Hauptwert (Pool-Tile) ab — Drift gleicher Sicht.
        # F-16: der abgeleitete PV-Anteil erreicht auch DIESEN Block. Er ist der
        # letzte Rest, der `InvestitionMonatsdaten` selbst faltet (N-107, von C1d
        # bewusst offen gelassen) — und er sitzt in derselben Route wie die
        # Heimladungs-Trias aus den Monats-Fakten. Ohne die Anreicherung stünden
        # in EINER Sicht zwei PV-Anteile derselben Ladung nebeneinander.
        # N-555 Stufe 2: Zeilen und Entscheid des Monats aus dem einen Kontext
        # (`services/emob_kontext.py`) — mit Dienstwagen, dienstlicher Wallbox, Herkunft
        # von „Heim: gesamt" und den Quellen des laufenden Monats (Regel 1, 2, 3, 8).
        _kontext = await lade_emob_kontext(
            db, anlage_id, [i for i in investitionen if i.aktiv], _imd_objekte,
        )
        _emob_invs = [
            i for i in investitionen
            if i.aktiv
            and i.ist_aktiv_im_monat(jahr, monat)
            and not ist_dienstlich(i)
            # E-15: ein Gastfahrzeug ist kein Auto des Haushalts — sein Extern bewegt die eigenen Autos nicht.
            and not ist_gast_eauto(i)
            and i.id in imd_by_inv
            and i.typ in ("e-auto", "wallbox")
        ]
        for i in _emob_invs:
            imd_by_inv[i.id] = _kontext.daten.get((i.id, jahr, monat), imd_by_inv[i.id])

        # Wallbox-Pool-Attribution auf denselben (angereicherten) Zeilen — nur noch für
        # die externe Ladung (F-5, `waehle_extern_paar`).
        eauto_imd_data = [imd_by_inv[i.id] for i in _emob_invs if i.typ == "e-auto"]
        wb_imd_data = [imd_by_inv[i.id] for i in _emob_invs if i.typ == "wallbox"]
        emob_pool_attr = compute_emob_pool_attribution(
            eauto_imd_data=eauto_imd_data,
            wallbox_imd_data=wb_imd_data,
            # E-19 Satz 1: der Nenner des Extern-Anteils nach den km der Verteilung (Hybrid ohne erfasste km = 0).
            eauto_km=[km_der_verteilung(i, imd_by_inv[i.id], jahr, monat) for i in _emob_invs if i.typ == "e-auto"],
        )
        # N-555: der Entscheid des Monats — dieselbe Funktion wie die Schicht.
        emob_entscheid = _kontext.ctx.entscheide.get((jahr, monat)) or entscheide_emob_heimladung(
            eauto_je_inv={}, wallbox_zeilen=[],
        )

        # N-724: die Balkonkraftwerke rechnen über dieselbe Stelle wie *Komponenten → Balkonkraftwerk*
        # (`bkw_beitrag_im_monat`, im Builder) — Abtretung an Modul-Kinder (ADR-002/P11) über die im Monat aktiven
        # Investitionen, wie der Hub.
        _abgetreten = abgetretene_bkw_ids([i for i in investitionen if i.ist_aktiv_im_monat(jahr, monat)])

        for inv in investitionen:
            # Anschaffungs-/Stilllegungsdatum begrenzen die Zeile
            # ([[feedback_anschaffungsdatum_grenze]]). Ohne diesen Filter trug
            # das T-Konto die anteiligen **Betriebskosten** jeder aktiven
            # Investition in JEDEN Monat — auch Jahre vor dem Kauf: gemeldet von
            # rilmor-mhrs (#402, ein E-Auto seit 14.08.2026 stand mit 4,17 € im
            # September 2025) und an einer Probe-Anlage nachgestellt.
            #
            # ⚠ Die Asymmetrie war im selben Modul sichtbar und ist der Beleg,
            # dass hier ein Filter fehlte, statt einer zu viel zu sein: der
            # **Vorjahres**-Aufruf desselben Helfers filtert seit jeher
            # (`_emob_aktiv`, weiter oben), und `komponenten_geraete` zwölf
            # Zeilen darüber nennt sich ausdrücklich „deckungsgleich mit der
            # Aggregation (ist_aktiv_im_monat)". `aussichten/finanzen.py` rechnet die
            # historischen Betriebskosten ebenfalls über die tatsächliche
            # Laufzeit — dort steht seit dem Bau „die vier Sichten waren
            # darüber uneins". Dies war die vierte.
            #
            # Nur die Betriebskosten stammen aus einem Jahresparameter und
            # konnten deshalb überhaupt vor dem Kauf entstehen; alle anderen
            # Größen kommen aus den Monatsdaten und sind dort naturgemäß leer.
            if not inv.ist_aktiv_im_monat(jahr, monat):
                continue
            detail = _baue_investition_financial(
                inv,
                imd_by_inv.get(inv.id, {}),
                netz_p=netz_p,
                einsp_p=einsp_p,
                wp_p=wp_p,
                wb_p=wb_p,
                monats_gaspreis=monats_gaspreis,
                monats_benzinpreis=monats_benzinpreis,
                emob_pool_attr=emob_pool_attr,
                emob_entscheid=emob_entscheid,
                ev_p=ev_preis_cent,
                wp_fakt=(
                    monats_fakt.wp.je_geraet.get(inv.id)
                    if monats_fakt is not None and inv.typ == "waermepumpe" else None
                ),
                monats_fakt=monats_fakt if inv.typ == "balkonkraftwerk" else None,
                bkw_abgetreten=inv.id in _abgetreten,
                jahr=jahr, monat=monat,
            )
            if detail is not None:
                investitionen_financials.append(detail)
        _netzladung_herkunft_nennen(investitionen_financials, wb_imd_data, imd_by_inv)

    # #358 Phase 1: Σ Speicher-Ersparnis des Monats — AUFGESAMMELT aus den
    # T-Konto-Zeilen, nicht zweitgerechnet. Damit kann die Kachel nie eine
    # andere Zahl zeigen als die Zeile darunter (die Klasse hinter N-129/N-130).
    # `None`, solange keine Speicher-Zeile finanziell relevant ist.
    _sp_zeilen = [d for d in investitionen_financials if d.typ == "speicher"]
    if _sp_zeilen:
        speicher_ersparnis = round(
            sum(d.ersparnis_euro or 0 for d in _sp_zeilen), 2
        )
    _loc = locals()  # nur gebundene Namen zurueckgeben — ein bedingt gesetzter Name bleibt sonst UnboundLocal
    return {k: _loc[k] for k in ("investitionen_financials", "speicher_ersparnis",) if k in _loc}


#: N-771 F11: die Herkunft der Netzladung, wenn sie der Zähler des Versorgers misst (Herleitung der E-Mob-Zeilen).
NETZLADUNG_HERKUNFT_ZAEHLER = "Netzladung: Zähler des Versorgers (Netzbezug zum Wallbox-Tarif)"


def _netzladung_herkunft_nennen(investitionen_financials, wallbox_zeilen, imd_by_inv) -> None:
    """N-771 F11 (Auftrag E4): misst eine private Wallbox des Monats den **Netzbezug zum Wallbox-Tarif**, IST er ihre
    Netzladung (``reader.netzladung_des_zaehlers``, Vorrang Zähler → evcc-Regel → eedc-Tagesquote) — die Herleitung sagt
    es an der Wallbox-Zeile und an jedem E-Auto, dessen Heimladung aus der Wallbox kommt. Ein Auto mit **eigener**
    Heimlade-Messung (Regel 2 Schritt 1) behält seine Aufteilung; seine Zeile bleibt ohne den Satz. Ohne das Feld bleibt
    der Text, wie er war."""
    from backend.core.field_definitions.heimladung import traegt_heimlade_wert
    from backend.core.field_definitions.reader import misst_netz_zaehler

    # N-771 Rest 1: im Zuordnungsmonat des Felds misst der Zähler die Netzladung der Zeile nicht (bisherige Regel).
    if not any(misst_netz_zaehler(z) for z in wallbox_zeilen):
        return
    for d in investitionen_financials:
        eigen = d.typ == "e-auto" and traegt_heimlade_wert("e-auto", imd_by_inv.get(d.investition_id))
        if d.typ in ("e-auto", "wallbox") and d.ersparnis_euro is not None and d.berechnung and not eigen:
            d.berechnung = f"{d.berechnung}\n{NETZLADUNG_HERKUNFT_ZAEHLER}"


def wp_aggregat_aus_zeilen(investitionen_financials, wp_ersparnis, wp_ersparnis_berechnung_text):
    """N-605 (03.10.2026): die Wärmepumpen-Ersparnis des Monats = Σ der WP-Zeilen des T-Kontos — Bauform G20-2.

    Bis dahin nahm die Kachel (und damit die Ergebnis-Leiter) ein Aggregat über die Summenmengen mit dem Parametersatz
    der ERSTEN Wärmepumpe (`waerme.py`, `wp_ref_parameter`), während das T-Konto je Gerät mit dessen Parametern
    rechnete — bei mehreren Wärmepumpen zwei Zahlen (r28 2026-02: 114,37 € im T-Konto gegen 78,82 € in der Kachel;
    43 Monate, Σ 1 117,02 €). Dieselbe Klasse, die G20-2 für die E-Mobilität geschlossen hat.

    Gibt es keine WP-Zeile mit Ersparnis (z. B. laufender Monat ohne Gerätewerte), bleibt das Aggregat stehen.
    Herleitung aus denselben Zeilen (je Gerät benannt, sobald es mehrere sind).
    """
    zeilen = [
        d for d in investitionen_financials
        if d.typ == "waermepumpe" and d.ersparnis_euro is not None
    ]
    if not zeilen:
        return wp_ersparnis, wp_ersparnis_berechnung_text
    summe = round(sum(d.ersparnis_euro for d in zeilen), 2)
    text = "\n".join(
        f"{d.bezeichnung}: {d.berechnung}" if len(zeilen) > 1 else d.berechnung
        for d in zeilen if d.berechnung
    ) or wp_ersparnis_berechnung_text
    return summe, text


def emob_aggregat_und_kennzahlen(*, anlage, einspeise_erloes, emob_ladung_extern=None, emob_ersparnis, ev_ersparnis, get_val, investitionen, investitionen_financials, jahr, monat, netzbezug_kosten, pv, wp_ersparnis, monats_fakt=None, emob_entscheid=None, emob_km_je_auto=None):
    """G20-2: eMob-Ersparnis-Aggregat = Summe der Fahrzeug-Zeilen, E-Auto-Effizienz, spezifischer Ertrag.

    Aus `get_aktueller_monat` Zeilen 1931-1990 (Stand vor dem Umzug) byte-identisch herausgeloest — Vorlage 2.
    """
    # ── G20-2: eMob-Ersparnis-Aggregat = Σ der Per-Fahrzeug-Ersparnisse ──
    # Deckungsgleich mit den investitionen_financials-Zeilen (jede mit dem
    # parameter-Satz IHRES Fahrzeugs), statt Einmal-Lauf über die Gesamt-km mit
    # dem Referenz-Parameter des ersten E-Autos. Nur die vs-Verbrenner-Zeilen
    # (E-Auto + km-fahrende Wallbox) — die Wallbox-PV-Ladung-Ersparnis gehört
    # nicht in dieses Aggregat (wie zuvor). Dienstwagen sind bereits durch
    # `_baue_investition_financial` ausgeschlossen ([[feedback_aggregator_symmetrie]]).
    _emob_rows = [
        d for d in investitionen_financials
        if d.typ in ("e-auto", "wallbox")
        and d.ersparnis_label == "Ersparnis vs. Verbrenner"
        and d.ersparnis_euro is not None
    ]
    if _emob_rows:
        emob_ersparnis = round(sum(d.ersparnis_euro for d in _emob_rows), 2)
        # N-555 (Nebenfund 2): der Rechenweg dazu aus denselben Zeilen — mit den
        # Werten, mit denen gerechnet wurde, statt fester Defaults im Client.
        emob_ersparnis_berechnung = "\n".join(
            f"{d.bezeichnung}: {d.berechnung}" if len(_emob_rows) > 1 else d.berechnung
            for d in _emob_rows if d.berechnung
        ) or None

    # Bis 03.10.2026 entstand hier `gesamtnettoertrag` (Einspeise + EV + WP + E-Mob − Stromrechnung). Das Feld ist mit
    # der Ergebnis-Leiter entfallen — sein Nachfolger mit vollständigen Posten ist `ergebnis_vor_betriebskosten_euro`
    # (`ergebnis_des_monats`, Layer `core/berechnungen/ergebnis.py`), kein Leser greift mehr darauf zu (G4).

    # N-557 (Konzept Regel 10): „Ladung gesamt" = Heimladung + Extern, soweit
    # Extern bekannt ist. Eine eigene Größe — `emob_ladung_kwh` bleibt Heim.
    _heim = get_val("emob_ladung_kwh")
    emob_ladung_gesamt = (
        round((_heim or 0) + (emob_ladung_extern or 0), 2)
        if _heim is not None or emob_ladung_extern is not None else None
    )

    # Ø Verbrauch (kWh/100 km): je Auto gemessener Fahrverbrauch vor Heim + Extern (N-557), die Anlage summiert Basis
    # und km der Autos mit Basis (N-873, `eauto_effizienz_monat`). Bis 13.12.2026 stand hier ein Aufruf über die
    # Anlagen-Summen — mit zwei Autos teilte er den Fahrverbrauch des einen durch die km beider (Issue #453).
    emob_eff = eauto_effizienz_monat(**_emob_eingaenge_je_auto(monats_fakt, emob_entscheid, emob_km_je_auto))

    # Spez. Ertrag über den Nenner-SoT (F-58). Hier stand bis 2026-08-24 der
    # gepflegte `anlage.leistung_kwp` mit der Begründung „gleiche Basis wie der
    # Community-Vergleich". Das machte Cockpit/Monat zur einzigen Sicht mit
    # einem anderen Nenner als Cockpit/Jahr (`cockpit/uebersicht.py` rechnet
    # seit jeher die Σ der Erzeuger) — zwei Zahlen für dieselbe Kennzahl.
    # Der Community-Vergleich teilt seit N-877 (C-8) durch denselben Nenner: die
    # Payload in `community_service.py` sendet ihn je Monat; der Kopf meldet
    # weiterhin den gepflegten Wert (Anlagen-Hash, Größenklasse).
    from calendar import monthrange as _monthrange_spez

    # N-355: `pv` statt `pv or 0`. Das `or 0` machte aus „für diesen Monat liegt
    # keine PV-Zahl vor" eine **gemessene Null** — der Anwender sah
    # `0,0 kWh/kWp` neben einer PV-Erzeugung „—". Der Nenner-Zweig des SoT
    # deckte nur die fehlende kWp ab; der Zähler-Zweig ist jetzt dort.
    # Der Nenner geht als eigenes Feld mit (`spez_ertrag_nenner_kwp`, Monatstext): derselbe Aufruf, kein zweiter Weg.
    spez_ertrag_nenner_kwp = anlagen_kwp(
        investitionen,
        # Stichtag Monatsende: ein im Monat zugebauter String gehört in den
        # Nenner dieses Monats, ein stillgelegter nicht mehr.
        date(jahr, monat, _monthrange_spez(jahr, monat)[1]),
        mit_bkw=True,
        referenzwert=anlage.leistung_kwp,
    )
    spez_ertrag = spezifischer_ertrag_kwh_kwp(pv, spez_ertrag_nenner_kwp)
    _loc = locals()  # nur gebundene Namen zurueckgeben — ein bedingt gesetzter Name bleibt sonst UnboundLocal
    return {k: _loc[k] for k in ("emob_eff", "emob_ersparnis", "emob_ersparnis_berechnung", "emob_ladung_gesamt", "spez_ertrag", "spez_ertrag_nenner_kwp",) if k in _loc}



def _r2(werte) -> dict:
    """Je Auto auf zwei Stellen gerundet — wie ``get_val`` die Anlagen-Summen rundete (ein Auto bleibt bitgleich)."""
    return {i: round(float(w), 2) for i, w in werte.items()}


def _emob_eingaenge_je_auto(monats_fakt, emob_entscheid, emob_km_je_auto) -> dict:
    """N-873: die Eingänge von ``eauto_effizienz_monat`` je privatem Auto, aus derselben Herkunft wie die
    Anlagen-Felder der Route. Fahrverbrauch nur aus dem Monats-Fakt (wie ``emob_verbrauch_kwh``); km aus der
    Summe der Sensoren je Auto, wenn ``emob_heimladung_pool`` daraus ``emob_km`` gebildet hat, sonst aus dem Fakt;
    Heimladung aus dem Entscheid der Route, sonst aus dem Fakt; Extern wie ``komponenten._emob_mengen`` aus dem
    Entscheid, wenn sein Topf Extern über 0 trägt, sonst aus dem Fakt. Nichts wird verteilt."""
    mf = monats_fakt.emob if monats_fakt is not None else None
    heim = (
        {i: a.ladung_kwh for i, a in emob_entscheid.je_auto.items()} if emob_entscheid is not None
        else {i: a.ladung_kwh for i, a in mf.je_auto.items()} if mf is not None else {}
    )
    if emob_entscheid is not None and emob_entscheid.pool.extern_kwh > 0:
        extern, ohne_auto = emob_entscheid.extern_je_auto, emob_entscheid.extern_ohne_auto_kwh
    elif mf is not None and mf.extern_kwh > 0:
        extern, ohne_auto = mf.extern_je_fahrzeug, mf.extern_ohne_auto_kwh
    else:
        extern, ohne_auto = {}, 0.0
    km = emob_km_je_auto if emob_km_je_auto is not None else (mf.km_je_fahrzeug if mf is not None else {})
    return {
        "fahrverbrauch_je_auto": _r2(mf.fahrverbrauch_je_fahrzeug if mf is not None else {}),
        "heimladung_je_auto": _r2(heim),
        "extern_je_auto": _r2(extern),
        "km_je_auto": _r2(km),
        "extern_ohne_auto_kwh": round(float(ohne_auto), 2),
    }


@dataclass(frozen=True)
class DienstlicheLadungOhneFakt:
    """Die dienstliche Ladung eines Monats ohne Monats-Fakt — Mengen aus der Entscheidung der einen Funktion
    (``emob_heimladung_pool`` → ``entscheide_emob_heimladung``), Tarif und Betrag wie die Monats-Fakten."""

    pv_kwh: float
    netz_kwh: float
    tarif: object          # TarifFakten des Monats
    euro: float


async def monatstarif_der_route(db, anlage_id: int, jahr: int, monat: int, monats_fakt=None):
    """Der Monatstarif der Monats-Fakten für *Cockpit → Monat* (N-712/N-713): der des Fakts, wo es ihn gibt, sonst
    derselbe über ``tarif_des_monats`` (laufender Monat ohne Abschluss, HA-Bauform E4e). Eine Lesetür für T-Konto und
    WP-Aggregat — keine eigene Auflösung (``monats_fakten/tarif.py::_lade_tarif``)."""
    tarif = getattr(monats_fakt, "tarif", None)
    if tarif is not None:
        return tarif
    from backend.services.monats_fakten import tarif_des_monats

    md = (await db.execute(select(Monatsdaten).where(
        Monatsdaten.anlage_id == anlage_id, Monatsdaten.jahr == jahr, Monatsdaten.monat == monat,
    ))).scalar_one_or_none()
    return await tarif_des_monats(db, anlage_id, jahr, monat, md)


async def dienstliche_ladung_ohne_fakt(*, db, anlage_id, jahr, monat, emob_entscheid):
    """HA-Bauform E4e (``E4E-DIENSTLICHE-LADEKOSTEN``, N-633): der Posten „Dienstliche Ladekosten" für einen Monat OHNE
    Monats-Fakt (laufender Monat ohne Abschluss) — wie die Monats-Fakten: die Mengen sind die der Entscheidung, die
    diese Route ohnehin trifft (``emob_entscheid``, dieselbe Funktion wie ``monats_fakten/bau.py``), bewertet mit dem
    Monatstarif der Schicht (``monats_fakten.tarif_des_monats``) über die eine Bewertung
    (``monats_fakten.dienstliche_ladekosten_euro``). ``None`` ohne dienstliche Ladung."""
    from backend.services.monats_fakten import dienstliche_ladekosten_euro, tarif_des_monats

    if emob_entscheid is None:
        return None
    pv = float(emob_entscheid.dienstlich_pv_kwh or 0.0)
    netz = float(emob_entscheid.dienstlich_netz_kwh or 0.0)
    if pv <= 0 and netz <= 0:
        return None
    md = (await db.execute(select(Monatsdaten).where(
        Monatsdaten.anlage_id == anlage_id, Monatsdaten.jahr == jahr, Monatsdaten.monat == monat,
    ))).scalar_one_or_none()
    tarif = await tarif_des_monats(db, anlage_id, jahr, monat, md)
    return DienstlicheLadungOhneFakt(pv, netz, tarif, dienstliche_ladekosten_euro(pv, netz, tarif))


def _dienstlich_berechnung(pv_kwh, netz_kwh, tarif) -> Optional[str]:
    """A6: die eingesetzten Werte der T-Konto-Zeile „Dienstliche Ladekosten" (N-633) — dieselben Mengen und Preise, mit
    denen der Betrag gebildet ist (`dienstliche_ladekosten.py`); Text, keine zweite Rechnung."""
    _teile = [
        *([f"{fmt_zahl(pv_kwh, 1)} kWh PV × {fmt_zahl(tarif.netzbezug_preis_cent, 2)} ct/kWh"]
          if pv_kwh else []),
        *([f"{fmt_zahl(netz_kwh, 1)} kWh Netz × {fmt_zahl(tarif.wallbox_preis_effektiv_cent, 2)} ct/kWh"]
          if netz_kwh else []),
    ]
    return " + ".join(_teile) or None


def ergebnis_des_monats(
    *, eigenverbrauch, einspeise_erloes, ev_ersparnis, monats_fakt, ev_preis_cent,
    sonstige_netto, wp_ersparnis, emob_ersparnis, netzbezug_kosten, betriebskosten, ust_satz,
    hat_waermepumpe=False, hat_emobilitaet=False, dienstlich_ohne_fakt=None,
):
    """Die Ergebnis-Leiter des Monats (Layer `core/berechnungen/ergebnis.py`) — Paket „Ergebnisgrößen", 03.10.2026.

    Füllt die Posten, die nur diese Route kennt, und ruft den Layer; gerundet wird HIER, am Antwortrand (G8):
    die Posten kommen gerundet herein (wie bisher je Posten auf 2 Stellen; die Betriebskosten seit N-699 ungerundet,
    die Laufzeit-Regel rundet nicht), die Stufen werden auf 2 Stellen gerundet ausgeliefert. Gerufen vom Monat und vom Vorjahresmonat — EINE Füllregel für beide (E5).

    * **BKW-Rest** — ``monats_fakt.bkw.rest_eigenverbrauch_kwh`` (P9, `bkw_finanz_beitrag` je BKW und Monat in der
      Schicht) × dem Preis, mit dem die EV-Ersparnis desselben Monats bewertet ist.
    * **Erlös eigener Satz** — ``monats_fakt.sonstiges.einspeise_erloes_euro`` (Konzept §9 Weg 2).
    * **USt-Anteil** — EV des Monats × Satz des Jahres (`services/ust_satz.py`, G1). ``ust_satz is None`` heißt
      „keine Regelbesteuerung" (kein Posten); ein Satz ohne Wert heißt „nicht ermittelbar" (fehlender Posten, P4).
    * **Dienstliche Ladekosten** (N-633) — ``monats_fakt.emob.dienstliche_ladekosten_euro`` (die Schicht bewertet sie mit
      dem Tarif des Monats, ``core/berechnungen/dienstliche_ladekosten.py``), auf 2 Stellen gerundet wie die übrigen
      Posten. Derselbe Wert, den Übersicht, HA-Export und Aussichten lesen.
    * Laufender Monat ohne Monats-Fakt: BKW-Rest, Erzeuger-Erlös und Sonstiges sind 0 — **kein** fehlender Posten. Die
      **dienstlichen Ladekosten** rechnet er seit HA-Bauform E4e wie die Monats-Fakten (``dienstlich_ohne_fakt`` aus
      ``dienstliche_ladung_ohne_fakt``: Mengen der einen Entscheidung, Tarif der Schicht) — bis dahin zog Cockpit →
      Monat sie ohne Abschluss nicht ab, der Jahr-Verlauf (Fakten) schon (12,24 € gegen 10,44 €).
    """
    from backend.core.berechnungen.ergebnis import (
        ErgebnisEingang, berechne_ergebnis, herleitung_als_dict, ust_anteil_euro,
    )

    bkw_ersparnis = None
    bkw_ersparnis_berechnung = None
    erzeuger_erloes = None
    dienstliche_ladekosten = 0.0
    dienstliche_ladekosten_berechnung = None
    if monats_fakt is None and dienstlich_ohne_fakt is not None:
        dienstliche_ladekosten = round(dienstlich_ohne_fakt.euro, 2)
        dienstliche_ladekosten_berechnung = _dienstlich_berechnung(
            dienstlich_ohne_fakt.pv_kwh, dienstlich_ohne_fakt.netz_kwh, dienstlich_ohne_fakt.tarif)
    if monats_fakt is not None:
        dienstliche_ladekosten = round(monats_fakt.emob.dienstliche_ladekosten_euro, 2)
        _e = monats_fakt.emob
        dienstliche_ladekosten_berechnung = _dienstlich_berechnung(
            _e.dienstlich_ladung_pv_kwh, _e.dienstlich_ladung_netz_kwh, monats_fakt.tarif)
        rest = monats_fakt.bkw.rest_eigenverbrauch_kwh
        if rest and rest > 0 and ev_preis_cent is not None:
            bkw_ersparnis = round(rest * ev_preis_cent / 100, 2)
            # A6: die eingesetzten Werte der T-Konto-Zeile „BKW-Ersparnis" (A2, 03.10.2026) — der Client rechnet sie nicht
            # aus dem gerundeten Euro-Betrag zurück.
            bkw_ersparnis_berechnung = (
                f"{fmt_zahl(rest, 1)} kWh × {fmt_zahl(ev_preis_cent, 2)} ct/kWh"
            )
        if monats_fakt.sonstiges.einspeise_erloes_euro:
            erzeuger_erloes = round(monats_fakt.sonstiges.einspeise_erloes_euro, 2)

    ust_anteil = None
    ust_herleitung = None
    if ust_satz is not None:
        anteil = ust_anteil_euro(eigenverbrauch, ust_satz.euro_je_kwh)
        ust_anteil = round(anteil, 2) if anteil is not None else None
        ust_herleitung = ust_satz.herleitung(eigenverbrauch)

    komponenten = frozenset(
        k for k, da in (("waermepumpe", hat_waermepumpe), ("emob", hat_emobilitaet), ("ust", ust_satz is not None))
        if da
    )
    leiter = berechne_ergebnis(ErgebnisEingang(
        einspeise_erloes=einspeise_erloes,
        ev_ersparnis=ev_ersparnis,
        bkw_rest_ersparnis=bkw_ersparnis,
        erzeuger_erloes=erzeuger_erloes,
        sonstige_netto=sonstige_netto,
        dienstliche_ladekosten=dienstliche_ladekosten,
        ust_anteil=ust_anteil,
        wp_ersparnis=wp_ersparnis,
        emob_ersparnis=emob_ersparnis,
        stromkosten=netzbezug_kosten,
        betriebskosten=betriebskosten,
        komponenten_vorhanden=komponenten,
    ))
    _r = lambda v: round(v, 2) if v is not None else None  # noqa: E731
    return {
        "netto_ertrag": _r(leiter.netto_ertrag),
        "ergebnis_vor_betriebskosten": _r(leiter.vor_betriebskosten),
        "ergebnis": _r(leiter.ergebnis),
        "ergebnis_herleitung": herleitung_als_dict(leiter, runde=2),
        "fehlende_posten": list(leiter.fehlende_posten),
        "bkw_ersparnis": bkw_ersparnis,
        "bkw_ersparnis_berechnung": bkw_ersparnis_berechnung,
        "erzeuger_erloes": erzeuger_erloes,
        "dienstliche_ladekosten": dienstliche_ladekosten,
        "dienstliche_ladekosten_berechnung": dienstliche_ladekosten_berechnung,
        "ust_anteil": ust_anteil,
        "ust_herleitung": ust_herleitung,
    }
