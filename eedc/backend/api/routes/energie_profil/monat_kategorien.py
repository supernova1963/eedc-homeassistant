"""*Cockpit → Monat*, Block «Erzeugung/Verbrauch nach Kategorie» (Feld ``kategorien`` von
``GET /api/energie-profil/{anlage_id}/monat``) — die Balken aus den **Monats-Fakten** des Monats.

Etappe 1 der Harten Regel «Zähler und HA-Parität», Lauf 10 (docs/HA-PARITAET.md §5). Bis dahin waren die Balken die Summe
der Tageszeilen (``komponenten_kwh``) und standen neben Kennzahlen aus den Monats-Fakten bzw. der Quellen-Kaskade von
``/api/aktueller-monat`` — zwei Herkünfte im selben Block. Regel: **ein Balken steht nur, wenn seine Menge aus derselben
Quelle kommt wie die Kennzahl daneben.**

* Monat mit Monatsabschluss (ein Fakt ohne Tageswerte): die Monats-Fakten — der gespeicherte Zweig der Kennzahlen
  (Harte Regel Nr. 7).
* laufender Monat (dieselbe Uhr wie ``aktueller_monat``): die Monats-Fakten mit Tageswerten (``inkl_nur_tageswerte``).
* vergangener Monat ohne Abschluss: die Monats-Fakten mit Tageswerten — gilt dort die fünfte Quelle
  (``aktueller_monat._summen_der_tagesebene``: Kanäle decken den Monat, N-758, oder behaltene Werte), jede Kategorie;
  sonst nur PV-Module, Balkonkraftwerk und Gesamtverbrauch, und nur, wo die Tage den Monat tragen (N7 Q1,
  ``aktueller_monat/tage_tragen.py::_tage_tragen``). Die Geräte-Kategorien haben dort keine Kennzahl.

Trägt der Fakt keinen Wert, steht kein Balken; eine getragene 0 bleibt 0. Kein Rückfall auf die Tagessummen (Harte Regel
Nr. 4). Die Liste ``komponenten`` derselben Antwort bleibt die Summe der Tageszeilen (``monat._komponenten_summen``).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.kategorien import kategorie_anteil_prozent, restverbrauch_kwh
from ._shared import KategorieSumme

#: Die Verbraucher, die der Restverbrauch abzieht — sie stehen im Gesamtverbrauch (die Abgabe an Dritte nicht).
_GETRENNT = ("waermepumpe", "wallbox_eauto", "sonstige_verbraucher")
#: Unterkategorien eines Sonstiges-Geräts, die keine Verbraucher sind (``_shared.detail_kategorie``).
_SONSTIGES_KEIN_VERBRAUCHER = ("erzeuger", "speicher", "abgabe")


def _kategorie_des_geraets(inv) -> Optional[str]:
    """Die Kategorie aus ``_GETRENNT``, deren Menge der Restverbrauch braucht, wenn das Gerät im Monat in Betrieb ist."""
    if inv.typ == "waermepumpe":
        return "waermepumpe"
    if inv.typ in ("wallbox", "e-auto"):
        return "wallbox_eauto"
    if inv.typ == "sonstiges":
        unterkat = (inv.parameter or {}).get("kategorie") if isinstance(inv.parameter, dict) else None
        return None if unterkat in _SONSTIGES_KEIN_VERBRAUCHER else "sonstige_verbraucher"
    return None


async def _zulassen_aus_tagen(db: AsyncSession, anlage_id: int, jahr: int, monat: int,
                              investitionen) -> Optional[frozenset[str]]:
    """Vergangener Monat ohne Abschluss: die Kategorien (und ``"gv"`` für den Gesamtverbrauch), für die *Cockpit → Monat*
    eine Kennzahl aus den Tagen bildet — ``None`` heißt «jede» (die fünfte Quelle gilt, N-758). Dieselben Aufrufe wie
    ``aktueller_monat._quellen_des_monats`` ohne HA-Antwort; die Rechnung dort bleibt unverändert."""
    from backend.api.routes.aktueller_monat import _collect_tagesebene_data, _summen_der_tagesebene
    from backend.api.routes.aktueller_monat.tage_tragen import _tage_tragen
    from backend.core.berechnungen.erzeuger_traeger import abgetretene_bkw_ids
    from backend.services.kanal.bilanz_leser import lade_monats_summen

    if await _summen_der_tagesebene(db, anlage_id, jahr, monat, ist_aktueller_monat=False, ha_geliefert=False) is not None:
        return None
    summen = await lade_monats_summen(db, anlage_id, von=(jahr, monat), bis=(jahr, monat))
    tagesebene = await _collect_tagesebene_data(
        db, anlage_id, jahr, monat, summen=summen,
        abgetretene_bkw=abgetretene_bkw_ids([i for i in investitionen if i.typ in ("pv-module", "balkonkraftwerk")
                                             and i.ist_aktiv_im_monat(jahr, monat)]))
    tt = _tage_tragen(tagesebene, datetime(jahr, monat, 1), summen.get((jahr, monat)), None, None,
                      monat_ende=datetime(jahr + monat // 12, monat % 12 + 1, 1))
    zul = {k for k, feld in (("pv_module", "pv_erzeugung_kwh"), ("bkw", "bkw_erzeugung_kwh")) if feld in tt}
    if {"pv_erzeugung_kwh", "einspeisung_kwh", "netzbezug_kwh"} <= tt:
        zul.add("gv")
    return frozenset(zul)


async def _fakt_des_monats(db: AsyncSession, anlage_id: int, jahr: int, monat: int, investitionen):
    """``(fakt, zulassen)`` nach der Regel im Modulkopf; ``(None, …)`` ohne Fakt."""
    from backend.services.monats_fakten import lade_monats_fakten

    jetzt = datetime.now()
    laufend = (jahr, monat) == (jetzt.year, jetzt.month)
    m = (jahr, monat)
    if not laufend:
        ohne = await lade_monats_fakten(db, anlage_id, von=m, bis=m)
        if ohne:
            return ohne[0], None
    mit = await lade_monats_fakten(db, anlage_id, von=m, bis=m, inkl_nur_tageswerte=True)
    if not mit:
        return None, None
    return mit[0], (None if laufend else await _zulassen_aus_tagen(db, anlage_id, jahr, monat, investitionen))


def _mengen_erzeugung(fakt) -> dict[str, float]:
    """Die Erzeugungs-Mengen, die der Fakt trägt — ein Wert mit Marke auch als 0 (N-881 Teil 2)."""
    e, mw = fakt.erzeugung, fakt.meta.mengen_mit_wert
    out: dict[str, float] = {}
    if e.pv_module_kwh is not None:
        out["pv_module"] = e.pv_module_kwh
    bkw = e.bkw_kwh + e.bkw_aus_anlagenwert_kwh
    if "bkw_erzeugung" in mw or bkw > 0:
        out["bkw"] = bkw
    if "sonstiges_erzeugung" in mw or e.sonstige_erzeuger_kwh > 0:
        out["sonstige_erzeuger"] = e.sonstige_erzeuger_kwh
    return out


def _mengen_verbrauch(fakt) -> dict[str, float]:
    """Die Verbraucher-Mengen, die der Fakt trägt. Wallbox (Lauf 10, Nachtrag A): die Ladung aller Wallboxen, wenn eine
    Wallbox einen Wert trägt; ohne Wallbox in Betrieb die Heimladung (docs/EMOBILITAET.md §1)."""
    w, em, so, mw = fakt.wp, fakt.emob, fakt.sonstiges, fakt.meta.mengen_mit_wert
    out: dict[str, float] = {}
    if w.strom_gemessen or w.strom_kwh > 0:
        out["waermepumpe"] = w.strom_kwh
    # Die 0 einer zugeordneten Wallbox-Quelle («Wert auch 0») gilt in einem Fakt aus Tageswerten nur, wenn die Tage oder
    # eine Monatszeile die Wallbox tragen — sonst führt die Quelle im Monat keine Zeile, die Kennzahl zeigt «—» (Harte
    # Regel Nr. 2 b).
    tg = fakt.meta.tageswert_gruppen
    wb_getragen = em.wallbox_hat_wert and (not tg or "emob" in tg or "wallbox" in fakt.meta.typen_mit_zeile)
    if wb_getragen or em.wallbox_ladung_alle_kwh > 0:
        out["wallbox_eauto"] = em.wallbox_ladung_alle_kwh
    elif not em.wallbox_in_betrieb and not em.dienstliche_wallbox_in_betrieb and em.ladung_kwh > 0:
        out["wallbox_eauto"] = em.ladung_kwh
    if so.hat_verbraucher_zeile:
        out["sonstige_verbraucher"] = so.verbrauch_kwh
    if "sonstiges_abgabe" in mw or so.abgabe_kwh > 0:
        out["sonstige_abgabe"] = so.abgabe_kwh
    return out


def _gesamtverbrauch(fakt, erzeugung: dict[str, float]) -> Optional[float]:
    """Der Gesamtverbrauch der Fakten, wo *Cockpit → Monat* ihn zeigt: Erzeugung und beide Netzfelder erfasst
    (``aktueller_monat/aggregation.py::berechne_bilanzwerte``); sonst ``None``."""
    m = fakt.meta
    if not (m.einspeisung_erfasst and m.netzbezug_erfasst and erzeugung):
        return None
    return fakt.kennzahlen.gesamtverbrauch_kwh


def balken_des_fakts(fakt, investitionen, zulassen: Optional[frozenset[str]] = None) -> list[KategorieSumme]:
    """Die Kategorie-Balken eines Fakts, nach Menge absteigend. ``zulassen`` (``None`` = jede) beschränkt auf die
    Kategorien mit Kennzahl; ``"gv"`` darin gibt den Gesamtverbrauch und damit den Restverbrauch frei."""
    def frei(k: str) -> bool:
        return zulassen is None or k in zulassen

    erzeugung = {k: v for k, v in _mengen_erzeugung(fakt).items() if frei(k)}
    verbrauch = {k: v for k, v in _mengen_verbrauch(fakt).items() if frei(k)}
    gv = _gesamtverbrauch(fakt, erzeugung) if frei("gv") else None
    aktiv = set(fakt.meta.aktive_investitionen)
    braucht = {_kategorie_des_geraets(i) for i in investitionen if i.id in aktiv} - {None}
    rest = restverbrauch_kwh(gv, [verbrauch.get(k) if k in braucht else verbrauch.get(k, 0.0) for k in _GETRENNT])
    if rest is not None and rest >= 0:
        verbrauch["haushalt"] = rest
    erz_summe = sum(erzeugung.values())
    balken = [KategorieSumme(kategorie=k, kwh=round(v, 2), anteil_prozent=kategorie_anteil_prozent(v, erz_summe))
              for k, v in erzeugung.items()]
    balken += [KategorieSumme(kategorie=k, kwh=round(v, 2), anteil_prozent=kategorie_anteil_prozent(v, gv))
               for k, v in verbrauch.items()]
    return sorted(balken, key=lambda b: -b.kwh)


async def kategorien_des_monats(db: AsyncSession, anlage_id: int, jahr: int, monat: int,
                                investitionen) -> list[KategorieSumme]:
    """Die Balken «Erzeugung/Verbrauch nach Kategorie» des Monats aus seinem Fakt (Regel im Modulkopf)."""
    fakt, zulassen = await _fakt_des_monats(db, anlage_id, jahr, monat, investitionen)
    return [] if fakt is None else balken_des_fakts(fakt, investitionen, zulassen)
