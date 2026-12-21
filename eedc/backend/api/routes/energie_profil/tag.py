"""Energie-Profil — der einzelne Tag.

GET /api/energie-profil/{anlage_id}/tag-detail — snapshot-teure Tages-Detailwerte (Cockpit → Tag)
GET /api/energie-profil/{anlage_id}/tag-status — warum ein Tag leer ist, und was hilft (F-2)

Dazu die W-18-Grund-Formulierer fuer Groessen aus mehreren Feldern.
"""
# Reiner Umzug aus `api/routes/energie_profil/views.py` (18.09.2026, Vorlage 4 des Refactorings grosser
# Dateien): Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `views.py` haengt den Router ein und
# exportiert die Endpunkt-Namen weiter, die Aufrufer und Tests bisher von dort importierten.

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.exceptions import not_found
from backend.api.deps import get_db
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.monatsdaten import Monatsdaten
from backend.models.tages_energie_profil import TagesZusammenfassung
from backend.services.monats_fakten import lade_monats_fakten
from ._shared import EmobBetriebZeile, EmobHeuteZeile, TagDetailResponse, TagStatusResponse

router = APIRouter()


def _grund_gewinner(
    grund_je_feld: dict[str, str], keys: tuple[str, ...],
) -> Optional[tuple[str, str]]:
    """``(ausgabe_key, grund)`` des aussagekräftigsten Grundes — oder ``None``.

    Die gemeinsame Hälfte der beiden Formulierer darunter. Sie ein zweites Mal
    hinzuschreiben wäre die F-56-Klasse: zwei Stellen, dieselbe Rangfolge, und
    die Kurzform würde beim nächsten Zustand einen anderen Gewinner nennen als
    die Langform.
    """
    from backend.core.tageswert_grund import GRUND_RANG

    treffer = [(k, grund_je_feld[k]) for k in keys if k in grund_je_feld]
    if not treffer:
        return None
    return max(treffer, key=lambda kg: GRUND_RANG.get(kg[1], -1))

def _tageswert_grund_kurz_kombiniert(
    grund_je_feld: dict[str, str], keys: tuple[str, ...],
) -> Optional[str]:
    """Die **Kurzform** für eine Größe aus mehreren Feldern — für Sperr-Gründe."""
    from backend.core.tageswert_grund import tageswert_grund_kurz

    gewinner = _grund_gewinner(grund_je_feld, keys)
    return tageswert_grund_kurz(gewinner[1]) if gewinner else None

def _tageswert_grund_kombiniert(
    grund_je_feld: dict[str, str], keys: tuple[str, ...],
) -> Optional[str]:
    """Der Grund für eine Größe, die aus **mehreren** Feldern entsteht (W-18).

    Die Tages-Wärme ist ``Heizwärme + Warmwasser``. Fehlen beide, gibt es zwei
    Gründe — und es wäre irreführend, den erstbesten zu nennen: Wer den
    Wärmemengenzähler für die Heizung zugeordnet hat und den fürs Warmwasser
    nicht, soll nicht lesen „kein Zähler zugeordnet". Deshalb gewinnt der
    aussagekräftigere (``GRUND_RANG``) — dieselbe Rangfolge wie in der Erhebung.

    Fehlt für **keines** der Felder ein Grund, gibt es nichts zu sagen.
    """
    from backend.core.tageswert_grund import tageswert_grund_text

    gewinner = _grund_gewinner(grund_je_feld, keys)
    if gewinner is None:
        return None
    key, grund = gewinner
    return tageswert_grund_text(grund, key)


def _ohne_zusatzheizung_tag(detail, werte_je_inv, wp_strom_je_inv, wp_jaz_tag, beitrag_je_inv) -> dict:
    """P-433-3 S2: die Felder der Ausweis-Zahl „AZ ohne Zusatzheizung" des Tages — eigene Phase, damit
    ``get_tag_detail`` nicht wächst. Geräte, die für die Geräte-Regel zählen, gegen Geräte mit Heizstab-Tageswert.

    S3-8 (Master 25.10.2026): «zählt» heißt wie im Monat **Strom nach Abzug von Kühlen, Lüften, Entfeuchten > 0**
    (``zaehlt_fuer_geraete_regel``, Mengen des Tages-Stapels je Gerät) — eine Klimaanlage, die nur gekühlt hat,
    sperrt die Zahl nicht mehr."""
    from backend.core.berechnungen.waermepumpe_kennzahl import zaehlt_fuer_geraete_regel
    from backend.services.waerme_klima_block import ohne_zusatzheizung_felder

    def _fremd(inv_id: str) -> float:
        b = beitrag_je_inv.get(inv_id)
        return (b.kuehlen_kwh + b.lueften_kwh + b.entfeuchten_kwh) if b is not None else 0.0

    return ohne_zusatzheizung_felder(
        detail.get("wp_heizstab_kwh"), wp_jaz_tag,
        geraete_mit_strom=[i for i, kwh in wp_strom_je_inv.items() if zaehlt_fuer_geraete_regel(kwh, _fremd(i))],
        geraete_mit_heizstab=werte_je_inv.get("wp_heizstab_kwh") or {},
    )


def _herleitung_je_funktion(az_funktion, az_kuehlen) -> dict:
    """P-433-3 S3 (#432): Zähler und Nenner der drei Arbeitszahlen je Funktion — die Zahlen, aus denen der Layer
    ``wert`` **tatsächlich** gebildet hat (``Arbeitszahl.zaehler_kwh/nenner_kwh``, nur mit Wert gesetzt), für die
    Herleitung in «Je Funktion». Eigene Phase, damit ``get_tag_detail`` nicht wächst; der Client rechnet nichts nach."""
    return {
        f"wp_jaz_{name}_{teil}_kwh": getattr(az, f"{teil}_kwh")
        for name, az in (("heizen", az_funktion.heizen), ("warmwasser", az_funktion.warmwasser),
                         ("kuehlen", az_kuehlen))
        for teil in ("zaehler", "nenner")
    }


async def _mit_betrieb_stunden(db, anlage, investitionen_by_id, datum, zeilen: list) -> list:
    """P-433-2c (Karte «Betrieb heute»): die Gerätezeilen des Tages mit ``betrieb_stunden`` — Stunden je Betriebsart aus
    der Betriebsart-Mitschrift (Tagesleser ``kanal_stunden.wp_betriebsart_anteile_je_stunde``, Formel
    ``core/berechnungen/betriebsstunden.stunden_je_betriebsart``). Eigene Phase, damit ``get_tag_detail`` nicht wächst;
    nur der Tag setzt das Feld (Monat/Jahr ``None``). Ein Gerät ohne Mitschrift behält ``None``."""
    from backend.core.berechnungen.betriebsstunden import stunden_je_betriebsart
    from backend.services.energie_profil.kanal_stunden import wp_betriebsart_anteile_je_stunde

    if not zeilen:
        return zeilen
    anteile = await wp_betriebsart_anteile_je_stunde(db, anlage, investitionen_by_id, datum)
    return [
        z.model_copy(update={"betrieb_stunden": stunden_je_betriebsart(anteile[str(z.investition_id)])})
        if str(z.investition_id) in anteile else z
        for z in zeilen
    ]


async def _mit_wp_zaehlern(db, anlage, investitionen_by_id, datum, zeilen: list) -> list:
    """Fachregel WK-13 (21.12.2026): die Gerätezeilen des Tages mit Kompressor-Starts und Betriebsstunden **je Gerät**
    aus ``TagesZusammenfassung.komponenten_starts`` — dieselbe Tageszeile und dieselbe Gerätemenge (aktiv im Monat) wie
    der Tageswert der Kachel (``tage_werte_zusatz._wp_zaehler``). Ohne Schlüssel bleibt das Feld ``None``."""
    from backend.services.energie_profil.tage_werte_zusatz import wp_zaehler_je_geraet
    from backend.services.waerme_klima_block import mit_wp_zaehlern

    wps = {str(i.id): i.bezeichnung for i in investitionen_by_id.values()
           if i.typ == "waermepumpe" and i.ist_aktiv_im_monat(datum.year, datum.month)}
    if not wps:
        return zeilen
    komp = (await db.execute(
        select(TagesZusammenfassung.komponenten_starts).where(
            TagesZusammenfassung.anlage_id == anlage.id, TagesZusammenfassung.datum == datum)
    )).scalar_one_or_none()
    starts = wp_zaehler_je_geraet(komp, "wp_starts_anzahl", set(wps))
    stunden = wp_zaehler_je_geraet(komp, "wp_betriebsstunden", set(wps))
    # WK-13 (21.12.2026): ein Gerät nur mit Zählerwert bekommt seine Zeile (Name aus `wps`), auch ohne andere Zeilen.
    return mit_wp_zaehlern(zeilen, {
        inv_id: {"wp_starts": int(starts[inv_id]) if inv_id in starts else None,
                 "wp_betriebsstunden": stunden.get(inv_id)}
        for inv_id in set(starts) | set(stunden)
    }, wps)


async def _mit_emob_betrieb(db, anlage, investitionen_by_id, datum) -> list:
    """P-433-2b K3 (Karte «Betrieb heute» E-Mobilität): je aktiver Wallbox/E-Auto und Mitschrift-Feld
    (``MITSCHRIFT_LIVE_FELDER``) die Stunden je Zustand — Tagesleser ``kanal_stunden.zustand_anteile_je_stunde``, Formel
    ``core/berechnungen/betriebsstunden.stunden_je_zustand`` mit ``WERTE_MIT_STUNDEN[feld]``; an der Wallbox dazu die
    «Ladevorgänge» (``zustand_wechsel_je_tag``). Eigene Phase wie ``_mit_betrieb_stunden``; eine Zeile nur mit
    Mitschrift (``stunden_je_zustand`` ≠ ``None``), sonst fehlt sie."""
    from functools import partial

    from backend.core import zustands_kanon
    from backend.core.berechnungen.betriebsstunden import stunden_je_zustand
    from backend.core.field_definitions import MITSCHRIFT_LIVE_FELDER
    from backend.services.energie_profil.kanal_stunden import zustand_anteile_je_stunde, zustand_wechsel_je_tag
    from backend.services.kanal.katalog import zustand_kanal_key

    zeilen: list[EmobBetriebZeile] = []
    for typ, feld in sorted(MITSCHRIFT_LIVE_FELDER):
        anteile = await zustand_anteile_je_stunde(
            db, anlage, investitionen_by_id, datum, typ=typ, feld=feld, kanon=zustands_kanon.KANON[feld],
            key=lambda i, w, _f=feld: zustand_kanal_key(i, _f, w))
        if not anteile:
            continue
        ziel = zustands_kanon.WECHSEL_FELDER.get((typ, feld))
        wechsel = (await zustand_wechsel_je_tag(db, anlage, investitionen_by_id, datum, typ=typ, feld=feld, wert=ziel)
                   if ziel is not None else {})
        werte = zustands_kanon.WERTE_MIT_STUNDEN[feld]
        label = partial(zustands_kanon.label, feld)
        for inv_id in sorted(anteile, key=int):
            stunden = stunden_je_zustand(anteile[inv_id], werte)
            if stunden is None:
                continue
            zeilen.append(EmobBetriebZeile(
                investition_id=int(inv_id), typ=typ, feld=feld, stunden=stunden,
                labels={w: label(w) for w in stunden}, wechsel=wechsel.get(inv_id)))
    return zeilen



def _gerundet(wert: Optional[float]) -> Optional[float]:
    return round(wert, 1) if wert is not None else None


def _betrag(wert: Optional[float]) -> Optional[float]:
    """Ladung heute als Betrag (K4-N1, Lab-Fund 28.10.2026): der Tageswert in ``komponenten_kwh`` trägt aus dem
    Leistungspfad (Stundenmittel der Live-Leistung) das Vorzeichen der Senke (negativ), aus dem Zählerpfad ist er
    positiv — beide stehen im selben JSON (Beispiel ``services/live_sensor_config.py:256``: «Zähler 12,00 kWh →
    ``wallbox_2`` −12,00»). Dieselbe Regel wie die Tage-Ansicht (``TagKomponenten.tsx``: ``Math.abs``). None bleibt None."""
    return abs(wert) if wert is not None else None


def _emob_heute_wallbox(inv_id: str, komp: dict, pv_je_inv: dict) -> EmobHeuteZeile:
    """Die Wallbox-Zeile von ``emob_heute`` (K4-4): Tagesladung, gemessene PV-Ladung und ihr Anteil über die eine
    Layer-Formel ``pv_anteil_prozent`` (ganze Prozent, gedeckelt: PV-Teil ≥ Ladung = 100, N-801) — beide Mengen aus dem Tag-Detail, nie aus dem
    Live-Pfad (Ü5)."""
    from backend.core.berechnungen.pv_anteil_ladung import pv_anteil_prozent

    ladung = _betrag(komp.get(f"wallbox_{inv_id}"))
    pv = pv_je_inv.get(inv_id)
    return EmobHeuteZeile(
        investition_id=int(inv_id), typ="wallbox", ladung_kwh=_gerundet(ladung), ladung_pv_kwh=_gerundet(pv),
        pv_anteil_prozent=pv_anteil_prozent(pv, ladung, stellen=0, gedeckelt=True),
        zaehler_ohne_zeile=_zaehler_ohne_zeile(komp, f"wallbox_{inv_id}"))


def _zaehler_ohne_zeile(komp: dict, key: str) -> Optional[bool]:
    """HP-1 (docs/HA-PARITAET.md), Harte Regel Nr. 4: ``True``, wenn der Ladezähler hinter ``key`` am Tag gewählt ist, aber
    keine Zeile führt (``kanal_stunden.ohne_wert_der``) — die Karte «Heute» zeigt dann «—» statt der Live-Ladung aus der
    Leistung. Sonst ``None`` (ein Gerät ohne Zähler behält den Live-Wert)."""
    from backend.services.energie_profil.kanal_stunden import ohne_wert_der

    return True if key in ohne_wert_der(komp) else None


def _emob_heute_eauto(inv, inv_id: str, komp: dict, fahrt: dict, wallbox_deckt: bool, datum: date) -> EmobHeuteZeile:
    """Die E-Auto-Zeile von ``emob_heute`` (K4-2): Gefahren/Fahrverbrauch heute aus den Kanal-Stunden, die Ladung
    ``eauto_<id>`` nur ohne deckende Wallbox (sonst zählte die Wallbox-Energie zweimal, W3/N-555). Die km folgen dem
    Monat (``km_des_tages``, Stufe 2b): keine beim Gastfahrzeug und beim Plug-in-Hybrid vor «Kilometer bestätigen»."""
    from backend.core.investition_parameter import km_des_tages

    werte = fahrt.get(inv_id) or {}
    return EmobHeuteZeile(
        investition_id=int(inv_id), typ="e-auto", km=_gerundet(km_des_tages(inv, werte.get("km"), datum)),
        fahrverbrauch_kwh=_gerundet(werte.get("verbrauch_kwh")),
        ladung_kwh=None if wallbox_deckt else _gerundet(_betrag(komp.get(f"eauto_{inv_id}"))),
        zaehler_ohne_zeile=None if wallbox_deckt else _zaehler_ohne_zeile(komp, f"eauto_{inv_id}"))


async def _mit_emob_heute(db, anlage, investitionen_by_id, datum, tagesdetail) -> list:
    """P-433-2b K4 (K4-5, Karten «Heute» E-Mobilität): je aktiver Wallbox/E-Auto die Tagesmengen — Wallbox-Ladung aus
    ``komponenten_der_tage`` (die eine Mischung, E-Mob-Gruppe), gemessene PV-Ladung aus ``werte_je_inv`` (nur, wenn
    ``grund_je_feld`` für ``emob_ladung_pv_kwh`` leer ist: «nur gemessen», P2), Fahrt aus ``fahrt_je_tag``. Eigene
    Phase wie ``_mit_emob_betrieb``; eine Zeile nur mit mindestens einem Wert — oder mit der Marke
    ``zaehler_ohne_zeile`` (HP-1: der Ladezähler führt für den Tag keine Zeile, die Karte zeigt «—»)."""
    from backend.services.energie_profil.kanal_stunden import fahrt_je_tag

    geraete = _emob_geraete(investitionen_by_id, datum)
    if not geraete:
        return []
    komp, deckt = await _emob_komp_und_deckung(db, anlage, investitionen_by_id, datum)
    pv_je_inv = ({} if tagesdetail.grund_je_feld.get("emob_ladung_pv_kwh")
                 else tagesdetail.werte_je_inv.get("emob_ladung_pv_kwh") or {})
    fahrt = await fahrt_je_tag(db, anlage, investitionen_by_id, datum)
    zeilen = [
        _emob_heute_wallbox(i, komp, pv_je_inv) if investitionen_by_id[i].typ == "wallbox"
        else _emob_heute_eauto(investitionen_by_id[i], i, komp, fahrt, deckt, datum)
        for i in geraete
    ]
    return [z for z in zeilen if z.model_dump(exclude={"investition_id", "typ"}, exclude_none=True)]


def _emob_geraete(investitionen_by_id: dict, datum: date, *, nur_privat: bool = False) -> list[str]:
    """Die am ``datum`` aktiven Wallboxen und E-Autos (Ids, numerisch sortiert) — geteilt von ``_mit_emob_heute`` (alle
    Geräte, Karten «Heute») und ``_emob_ladung_tag`` (``nur_privat``: ohne Dienstgeräte, ``ist_dienstlich`` — die
    Gerätemenge der Heimladung von *Cockpit → Monat* und ``tage-werte.wallbox_ladung``; Päckchen BB2, N-783)."""
    from backend.core.investition_parameter import ist_dienstlich, ist_gast_eauto

    # E-15: ``nur_privat`` lässt auch ein Gastfahrzeug weg — seine Ladung ist nicht die Heimladung des Haushalts.
    return sorted((i for i, inv in investitionen_by_id.items()
                   if inv.typ in ("wallbox", "e-auto") and inv.ist_aktiv_an(datum)
                   and not (nur_privat and (ist_dienstlich(inv) or ist_gast_eauto(inv)))), key=int)


async def _emob_komp_und_deckung(db, anlage, investitionen_by_id: dict, datum: date) -> tuple[dict, bool]:
    """Die Tageswerte der E-Mob-Gruppe aus ``komponenten_der_tage`` (die eine Mischung) und ob eine Wallbox die Ladung
    abdeckt (W3/N-555: dann zählt ``eauto_<id>`` nicht) — geteilt von ``_mit_emob_heute`` und ``_emob_ladung_tag``."""
    # Die Gruppe über den benannten Tagesleser, nicht aus der Lese-Schicht (Wächter `test_kanal_lesen_waechter.py`).
    from backend.services.energie_profil.kanal_stunden import GRUPPE_EMOB, komponenten_der_tage
    from backend.services.snapshot.komponenten_beitraege import wallbox_deckt_ladung_ab

    from backend.services.snapshot.feld_bis_grenze import mapping_des_tags

    komp = (await komponenten_der_tage(db, anlage.id, datum, datum, gruppen=(GRUPPE_EMOB,))).get(datum)
    komp = komp if komp is not None else {}     # HP-1: eine leere Mischung trägt ihre Schlüssel «gewählt, ohne Wert»
    mapping = await mapping_des_tags(db, anlage, datum)     # K1 «Keine», Abschnitt 2i: die Wallbox-Regel gilt je Tag
    deckt = wallbox_deckt_ladung_ab(
        investitionen_by_id.values(), mapping, datum=datum,
        ist_verfuegbar=lambda i, _f: f"wallbox_{i.id}" in komp,
    ) or wallbox_deckt_ladung_ab(investitionen_by_id.values(), mapping, datum=datum)
    return komp, deckt


def _emob_ladung_zaehler(geraete: list[str], investitionen_by_id: dict, komp: dict, deckt: bool) -> Optional[float]:
    """Zählerpfad der Tagesladung (BB2): Σ ``|wallbox_<id>|`` der Wallboxen plus ``|eauto_<id>|`` der E-Autos nur ohne
    deckende Wallbox (N-555) — dieselben Schlüssel und derselbe Betrag wie ``emob_heute`` (``_betrag``, K4-N1).
    ``None``, wenn keiner der Schlüssel am Tag steht (dann gilt der Leistungspfad, nur für Geräte ohne Zähler, HP-1)."""
    werte = []
    for i in geraete:
        if investitionen_by_id[i].typ == "wallbox":
            key = f"wallbox_{i}"
        elif not deckt:
            key = f"eauto_{i}"
        else:
            continue
        if komp.get(key) is not None:
            werte.append(_betrag(komp[key]))
    return sum(werte) if werte else None


def _emob_ladung_leistung(zeilen: list, geraete: list[str], investitionen_by_id: dict, datum: date,
                          ohne_rueckfall: frozenset[str] = frozenset()) -> Optional[float]:
    """Leistungspfad der Tagesladung (BB2, Rückfall): je Serie ``wallbox``/``eauto`` der Geräte die Σ der Stunden-
    ``komponenten`` (dieselben Zeilen und Schlüssel wie ``/stunden``), davon der Betrag, summiert — Reihenfolge und
    Betrag je Serien-Summe wie bis dahin der Client (``TagKomponenten.tsx``: ``Math.abs`` der Tagessumme). Die
    N-555-Serienregel beim Lesen (``emob_auto_verdraengt`` über ``verdraengte_autos``): Bestandsstunden vor dem 25.9.2026
    können Wallbox- und E-Auto-Serie derselben Ladung tragen. ``ohne_rueckfall`` (HP-1, Harte Regel Nr. 4): Geräte, deren
    Serie nicht zählt — sie verdrängen ein E-Auto trotzdem (die Serie des Autos trägt dann dieselbe Ladung wie die der
    Wallbox). ``None`` ohne zählende Serie."""
    from backend.services.live_sensor_config import verdraengte_autos
    from ._shared import _key_to_serie_info

    inv_map = {int(i): inv for i, inv in investitionen_by_id.items()}
    serien = []
    for key in sorted({k for z in zeilen for k in (z.komponenten or {})}):
        info = _key_to_serie_info(key, inv_map)
        if info and info["kategorie"] in ("wallbox", "eauto") and key.split("_")[1] in geraete:
            serien.append((info["kategorie"], key.split("_")[1], key))
    if not serien:
        return None
    # N11 (Regel 6): eine Wallbox verdrängt das E-Auto nur, wenn ihre Serie an dem Tag Werte hat; N12: hat auch das Auto
    # keine, fällt es wie bisher — dieselbe Stelle wie Live und Langzeitstatistik (``verdraengte_autos``).
    werte = {i: [(z.komponenten or {}).get(key) for z in zeilen] for kat, i, key in serien}
    weg = verdraengte_autos(((kat, i) for kat, i, _ in serien), investitionen_by_id, datum, werte)
    serien = [s for s in serien if (s[0] != "eauto" or str(s[1]) not in weg) and s[1] not in ohne_rueckfall]
    if not serien:
        return None
    summe = 0
    for _, _, key in serien:
        serie = 0
        for z in zeilen:
            wert = (z.komponenten or {}).get(key)
            serie += wert if wert is not None else 0
        summe += abs(serie)
    return summe


def _emob_ohne_rueckfall(geraete: list[str], investitionen_by_id: dict, deckt: bool,
                         mit_zaehler: frozenset[str]) -> frozenset[str]:
    """HP-1 (docs/HA-PARITAET.md, Harte Regel Nr. 4): die Geräte, deren Ladung am Tag NICHT aus dem Leistungspfad kommen
    darf — jedes Gerät mit zugeordnetem Zähler (``mit_zaehler``: ``serien._geraete_mit_zaehler_am_kanal_tag``, an einem
    Tag des Bestands leer); führt seine Quelle am Tag keine Zeile, bleibt es ohne Wert. Deckt eine Wallbox mit Zähler die
    Ladung ab (N-555), dazu jedes E-Auto; sonst verdrängt ihre Serie ein E-Auto mit Serie im Leistungspfad
    (``_emob_ladung_leistung``). Quelle der Heimladung ist die Ladeseite (Fachregel E-1): die Serie eines E-Autos füllt
    die Lücke der Wallbox nicht."""
    ohne = {i for i in geraete if i in mit_zaehler}
    if deckt and any(investitionen_by_id[i].typ == "wallbox" for i in ohne):
        ohne |= {i for i in geraete if investitionen_by_id[i].typ == "e-auto"}
    return frozenset(ohne)


async def _emob_ladung_tag(ctx: "_TagKontext") -> None:
    """Phase von ``get_tag_detail`` (Päckchen BB2, N-783): die Ladung des Tages für den Block «E-Mobilität» —
    **Zählerpfad hat Vorrang, Leistungspfad ist der Rückfall nur für Geräte ohne Zähler** (HP-1, Harte Regel Nr. 4:
    ``_emob_ohne_rueckfall``; ein Gerät mit Zähler ohne Zeile der Quelle bleibt ohne Wert, «—»),
    über die privaten, am Tag aktiven Geräte (Heimladung wie *Cockpit → Monat*). Bis dahin summierte der Client nur die
    Stunden-Serien, und der Block fehlte an jedem Tag ohne Leistungspfad-Komponente der Wallbox (Produktiv-Box 108 von
    130 Ladetagen). Dazu ``emob_km`` = Σ der gefahrenen km der privaten E-Autos (``fahrt_je_tag``, wie ``emob_heute``).
    Ohne Ladung > 0 bleibt ``emob_ladung_kwh`` leer (der Tag ohne Ladung zeigt keinen Block, wie bisher)."""
    from backend.services.energie_profil.kanal_stunden import fahrt_je_tag
    from .serien import _geraete_mit_zaehler_am_kanal_tag, zeilen_der_stunden_sicht

    geraete = _emob_geraete(ctx.investitionen_by_id, ctx.datum, nur_privat=True)
    if not geraete:
        return
    komp, deckt = await _emob_komp_und_deckung(ctx.db, ctx.anlage, ctx.investitionen_by_id, ctx.datum)
    ladung, quelle = _emob_ladung_zaehler(geraete, ctx.investitionen_by_id, komp, deckt), "zaehler"
    if ladung is None:
        mit_zaehler = await _geraete_mit_zaehler_am_kanal_tag(ctx.db, ctx.anlage.id, ctx.datum)
        ohne = _emob_ohne_rueckfall(geraete, ctx.investitionen_by_id, deckt, mit_zaehler)
        if set(geraete) - ohne:
            _vortag, zeilen = await zeilen_der_stunden_sicht(ctx.db, ctx.anlage.id, ctx.datum)
            ladung = _emob_ladung_leistung(zeilen, geraete, ctx.investitionen_by_id, ctx.datum, ohne)
            quelle = "leistung"
    mit_ladung = ladung is not None and ladung > 0
    autos = [i for i in geraete if ctx.investitionen_by_id[i].typ == "e-auto"]
    fahrt = await fahrt_je_tag(ctx.db, ctx.anlage, ctx.investitionen_by_id, ctx.datum) if autos else {}
    from backend.core.investition_parameter import km_des_tages
    # Stufe 2b: der Tag folgt seinem Monat (`km_des_tages`) — ohne km eines Plug-in-Hybrids vor «Kilometer bestätigen».
    km = [k for i in autos
          if (k := km_des_tages(ctx.investitionen_by_id[i], (fahrt.get(i) or {}).get("km"), ctx.datum)) is not None]
    ctx.emob_felder = dict(
        emob_ladung_kwh=ladung if mit_ladung else None,
        emob_ladung_quelle=quelle if mit_ladung else None,
        emob_km=sum(km) if km else None,
    )

@dataclass
class _TagKontext:
    """RF-71 (Bauform RF-1): die geteilten Eingänge und Zwischenergebnisse von ``get_tag_detail`` — je Phase gefüllt,
    in der Reihenfolge des Antwort-Aufbaus. Die Phasen laden über die Tageseingänge hinaus nichts selbst außer dem,
    was sie bisher an derselben Stelle geladen haben (Tagesprognose, Tarif, Slot-Preise, K3-Stufe, Monats-Fakten)."""

    db: AsyncSession
    anlage: Anlage
    datum: date
    investitionen_by_id: dict
    #: ``kanal_stunden.TagesEingaenge`` — Tageszeile, Tagesdetail, gemessene Betriebsart-Zähler, Splits.
    eingaenge: Any
    #: ``snapshot.aggregator.TagesDetail`` des Tages.
    tagesdetail: Any
    #: ``tagesdetail.werte`` — die Anlagensummen des Tages.
    detail: dict
    #: W-18 ``tagesdetail.grund_je_feld``.
    grund: dict
    #: Effektiver Ladepreis des Speichers.
    eff: Any
    # ── _tages_soll_pv / _tag_preis ──
    soll_pv: Optional[float] = None
    tarif: Any = None
    netzbezug_preis_tag: Optional[float] = None
    netzbezug_preis_herkunft_tag: Optional[str] = None
    # ── _wp_strom_je_geraet ──
    wp_strom_je_inv: dict = field(default_factory=dict)
    beitraege_tag: list = field(default_factory=list)
    stapel: Any = None
    # ── _waerme_tag ──
    wp_heizung_je_inv: dict = field(default_factory=dict)
    wp_waerme_je_geraet: dict = field(default_factory=dict)
    wp_heizung_tag: Optional[float] = None
    d1_heiz_grund_keys: tuple = ()
    wp_waerme_tag: Optional[float] = None
    wp_strom_tag: Optional[float] = None
    # ── _waerme_der_arbeitszahl (Fund-Päckchen A, A1) ──
    az_werte_je_inv: dict = field(default_factory=dict)
    az_heizung_je_inv: dict = field(default_factory=dict)
    az_waerme_je_geraet: dict = field(default_factory=dict)
    az_waerme_tag: Optional[float] = None
    az_heizung_tag: Optional[float] = None
    az_warmwasser_tag: Optional[float] = None
    az_kaelte_tag: Optional[float] = None
    wp_zeitraum_versetzt_je_inv: dict = field(default_factory=dict)
    # ── _geraete_mengen ──
    wp_beitrag_je_inv: dict = field(default_factory=dict)
    wp_kennzahlen_je_geraet: list = field(default_factory=list)
    wp_strom_ohne_waerme_tag: Any = None
    wp_geraete_ohne_waerme_tag: Any = None
    # ── _funktions_deckung ──
    deckung_je_funktion_tag: dict = field(default_factory=dict)
    deckung_kuehlen_tag: Optional[bool] = None
    wp_heizung_fn: Optional[float] = None
    wp_warmwasser_fn: Optional[float] = None
    wp_strom_heizen_fn: Optional[float] = None
    wp_strom_warmwasser_fn: Optional[float] = None
    # ── _abgrenzung_tag ──
    stoerung_tag: Optional[str] = None
    wp_abgrenzung_tag: Optional[str] = None
    wp_abgrenzung_je_funktion_tag: dict = field(default_factory=dict)
    # ── _schranke_und_kasten ──
    wp_waerme_grund_kurz_tag: Optional[str] = None
    wp_jaz_tag: Any = None
    # ── _arbeitszahl_je_funktion ──
    wp_az_funktion_tag: Any = None
    wp_az_kuehlen_tag: Any = None
    # ── _speicher_und_soll (Päckchen BB) ──
    bb_felder: dict = field(default_factory=dict)
    # ── _emob_ladung_tag (Päckchen BB2, N-783) ──
    emob_felder: dict = field(default_factory=dict)


# RF-71 (Serie „Funktion vor Datei", Bauform RF-1): ``get_tag_detail`` ist ein Orchestrator — Laden, dann je
# Antwort-Abschnitt eine Phase über den Kontext ``_TagKontext``: ``_tag_laden`` (Anlage, Investitionen, Tageseingänge
# E4a-2, W-18-Grund, Ladepreis) · ``_tages_soll_pv`` (Tages-SOLL = Prognose × Lernfaktor) · ``_tag_preis`` (Monatstarif,
# Preis des Tages SOLL P-2) · ``_wp_strom_je_geraet`` (#263, R-4/N-482/N-491, Stapel) · ``_waerme_tag`` (Wärme gesamt
# und Heizwärme je Gerät, D1, Layer) · ``_geraete_mengen`` (D-Sicht 3) · ``_funktions_deckung`` (SOLL §3.2b, Nenner
# ``_nenner_der_funktion``, R2 Kühlen) · ``_abgrenzung_tag`` (R2/Bauart, R2 §4.2 Fall 1, N-441, §3.2b je Funktion) ·
# ``_schranke_und_kasten`` (E1b, W-18-Kurzform, R-5/N-492, Systemarbeitszahl) · ``_arbeitszahl_je_funktion`` (N-348,
# Kühlen) · ``_speicher_und_soll`` (Päckchen BB: Speicher-Bilanz/Wirkungsverluste, SOLL-Erreichung aus der Tag-Zeile von
# ``tage-werte``) · ``_emob_ladung_tag`` (BB2/N-783: Ladung des Tages, Zählerpfad vor Leistungspfad, privat; km) ·
# ``_antwort``. Der Docstring der Route ist ihre OpenAPI-Beschreibung und bleibt deshalb wortgleich; die
# Form steht hier als Kommentar (Lehre S7). Keine Layer-Formel ist in die Route gewandert (ADR-001).
@router.get("/{anlage_id}/tag-detail", response_model=TagDetailResponse)
async def get_tag_detail(
    anlage_id: int,
    datum: date = Query(..., description="Tag (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
):
    """Snapshot-teure Tages-Detailwerte für Cockpit/Tag (D1 „maximal erheben",
    SPEC-COCKPIT-TAG-JAHR Abschnitt F/I): WP-Strom-Split + WP-Wärme (Heizung/
    Warmwasser, nur mit Wärmemengenzähler), Speicher-Netzladung + effektiver
    Ladepreis, E-Mob PV-/Netz-Anteil der Ladung, PV-Tages-SOLL (OM × eedc-
    Lernfaktor) und Tagestarif (für Wirkungsverluste €/Tarif-Zeile). Alles
    tagesgenau aus Snapshots/TEP/Prognose. Bewusst EIN Aufruf pro gewähltem Tag
    (nicht über die 90-Tage-Werte-Spanne), da Snapshot-Boundary-Diffs teuer sind.
    """
    ctx = await _tag_laden(db, anlage_id, datum)
    await _tages_soll_pv(ctx)
    await _tag_preis(ctx)
    await _wp_strom_je_geraet(ctx)
    _waerme_tag(ctx)
    _waerme_der_arbeitszahl(ctx)
    _geraete_mengen(ctx)
    _funktions_deckung(ctx)
    await _abgrenzung_tag(ctx)
    _schranke_und_kasten(ctx)
    _arbeitszahl_je_funktion(ctx)
    await _speicher_und_soll(ctx)
    await _emob_ladung_tag(ctx)
    return await _antwort(ctx)


async def _tag_laden(db: AsyncSession, anlage_id: int, datum: date) -> _TagKontext:
    """Phase von ``get_tag_detail`` (RF-71): Anlage (404), Investitionen, die Tageseingänge (N-434/N-435, E4a-2, S4)
    samt W-18-Grund und der effektive Ladepreis des Speichers."""
    from backend.services.speicher_wirtschaftlichkeit import berechne_effektiver_ladepreis

    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage", anlage_id)

    inv_result = await db.execute(select(Investition).where(Investition.anlage_id == anlage_id))
    investitionen_by_id = {str(inv.id): inv for inv in inv_result.scalars().all()}

    # ⛔ **N-434/N-435: Die Tageszeile wird ZUERST gelesen**, weil ihre Herkunft
    # das Fenster aller Wärmepumpen-Zähler dieses Tages bestimmt (Bestandstag).
    # HA-Bauform E4a-2 (Umschaltstelle 4): an einem Kanal-Tag kommen die
    # Bilanz-Schlüssel aus den Kanälen (B-3). HA-Bauform S4 (E-S4-1, §10a (1)/(2)):
    # an einem Kanal-Tag stehen die Snapshot-Teilmengen im Kalendertag, und die
    # WP- bzw. E-Mob-Gruppe mit Wahl `kanal` bringt ihre Tageswerte aus dem
    # Kanal-Stundentag — die EINE Umschaltstelle ist `tages_eingaenge`.
    from backend.services.energie_profil.kanal_stunden import tages_eingaenge

    _eingaenge = await tages_eingaenge(db, anlage, investitionen_by_id, datum)
    _tagesdetail = _eingaenge.detail
    # W-18: Warum ein Tageswert fehlt. Der Grund wird **hergeleitet**, nicht
    # geraten — bis zum 26.08.2026 hing der Client an jedes „—" denselben Satz
    # „Sensor zuordnen", auch bei zugeordnetem Zähler (dietmar1968, T89667 #210).
    _grund = _tagesdetail.grund_je_feld
    eff = await berechne_effektiver_ladepreis(db, anlage_id=anlage_id, von=datum, bis=datum)
    return _TagKontext(
        db=db, anlage=anlage, datum=datum, investitionen_by_id=investitionen_by_id, eingaenge=_eingaenge,
        tagesdetail=_tagesdetail, detail=_tagesdetail.werte, grund=_grund, eff=eff,
    )


async def _speicher_und_soll(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (Päckchen BB, Z-Client-Halte H1/H3): Speicher-Bilanz und Wirkungsverluste des Tages
    sowie die SOLL-Erreichung — Eingänge aus der Tag-Zeile von ``tage-werte`` (``baue_tage_werte`` für genau diesen
    Tag, dieselbe Zeile, die *Cockpit → Tag* anzeigt), Netzladung und Preise aus dieser Antwort, Formeln im Layer.
    Bis dahin rechnete der Client (``KomponentenSektionen.tsx``, ``TagBilanz.tsx``) aus zwei Antworten."""
    from backend.core.berechnungen import pv_erzeugung_ohne_sonstige_kwh
    from backend.core.berechnungen.ergebnis import quote
    from backend.core.berechnungen.speicher_bilanz import speicher_bilanz_kwh, speicher_wirkungsverluste
    from backend.services.energie_profil.tage_werte import baue_tage_werte

    zeile = next((z for z in await baue_tage_werte(ctx.db, ctx.anlage, ctx.datum, ctx.datum)
                  if z.datum == ctx.datum), None)
    if zeile is None:
        return
    einspeise = ctx.tarif.einspeiseverguetung_cent if ctx.tarif is not None else None
    bezug = ctx.netzbezug_preis_tag
    wv = speicher_wirkungsverluste(
        zeile.speicher_ladung, zeile.speicher_entladung, ctx.detail.get("speicher_ladung_netz_kwh"),
        einspeise, bezug, ein_preis_bekannt=einspeise is not None or bezug is not None,
    )
    ctx.bb_felder = dict(
        speicher_bilanz_kwh=speicher_bilanz_kwh(zeile.speicher_ladung, zeile.speicher_entladung),
        speicher_wirkungsverluste_euro=wv.euro if wv else None,
        speicher_verlust_pv_kwh=wv.verlust_pv_kwh if wv else None,
        speicher_verlust_netz_kwh=wv.verlust_netz_kwh if wv else None,
        speicher_netzladung_anteil_prozent=wv.anteil_netz * 100 if wv else None,
        speicher_netzladung_anteil_gekappt=wv.gekappt if wv else None,
        # N-854: SOLL ist ein PV-SOLL — an einem Tag mit lieferndem sonstigem Erzeuger mit Zähler (BHKW) zählt nur die PV
        # der Zeile; die Weiche ist dieselbe wie beim spez. Ertrag der Zeile (`_sonstige_erzeugung_zaehler_kwh`).
        soll_erreichung_prozent=quote(
            pv_erzeugung_ohne_sonstige_kwh(zeile.erzeugung, zeile.pv_anlage, zeile.bkw,
                                           zeile._sonstige_erzeugung_zaehler_kwh),
            ctx.soll_pv, nur_positiver_nenner=True,
        ),
    )


async def _tages_soll_pv(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): ``soll_pv = round(pv_prognose × Lernfaktor(openmeteo), 1)``; ohne
    Prognose oder Lernfaktor die Prognose selbst (``None`` bleibt ``None``)."""
    from backend.api.routes.live_wetter import _get_lernfaktor

    # PV Tages-SOLL = OM-Tagesprognose × eedc-Lernfaktor (wie Genauigkeits-Tracking).
    tz_prog = await ctx.db.execute(
        select(TagesZusammenfassung.pv_prognose_kwh).where(
            TagesZusammenfassung.anlage_id == ctx.anlage.id,
            TagesZusammenfassung.datum == ctx.datum,
        )
    )
    pv_prognose = tz_prog.scalar_one_or_none()
    lernfaktor = await _get_lernfaktor(ctx.anlage.id, ctx.db, quelle="openmeteo")
    ctx.soll_pv = round(pv_prognose * lernfaktor, 1) if (pv_prognose and lernfaktor) else pv_prognose


async def _tag_preis(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): der Monatstarif (Tarif-Zeile) und der Netzbezugspreis DIESES Tages —
    Slot-Ø, wo Slot-Preise mitgeschrieben sind, sonst der Arbeitspreis des Monats (SOLL Flex-Tarife P-2, F-18)."""
    from backend.services.finanz_zeilen import FinanzZeileEingabe, baue_finanz_zeile

    anlage_id, datum, db = ctx.anlage.id, ctx.datum, ctx.db
    # Tagestarif (Monatstarif je Tag) — Preise hängen nicht von Mengen ab.
    # Die Monatsdaten-Zeile muss mit: bei dynamischem Tarif trägt sie den
    # abgerechneten Monats-Ø, der den Stammdaten-Arbeitspreis schlägt. Ohne sie
    # nennt die Tarif-Zeile hier einen anderen Preis als Cockpit/Monat.
    md_tag = (await db.execute(
        select(Monatsdaten).where(
            Monatsdaten.anlage_id == anlage_id,
            Monatsdaten.jahr == datum.year,
            Monatsdaten.monat == datum.month,
        )
    )).scalar_one_or_none()
    tarif = await baue_finanz_zeile(
        db,
        anlage_id,
        FinanzZeileEingabe(jahr=datum.year, monat=datum.month, monatsdaten=md_tag),
        tarif_cache={},
    )

    # ── Der Preis DIESES Tages (SOLL Flex-Tarife P-2, 17.09.2026) ──
    #
    # Die Zeile darüber liefert den **Monats**preis; bis hierher war er auch der
    # Preis des Tages. Wo Slot-Preise mitgeschrieben sind, ist der Tages-Ø die
    # feinere und damit richtige Quelle — und dieselbe, mit der die Tages-
    # Tabelle (`services/energie_profil/tage_werte.py`) seit demselben Bau
    # rechnet. Ohne diesen Block nennten die beiden Tagessichten verschiedene
    # Preise für denselben Tag (die F-18-Klasse).
    from backend.api.routes.strompreise import lade_tarife_je_stichtag as _ltjs
    from backend.services.strompreis_aggregator import lade_slot_kosten_je_tag

    _stichtag = date(datum.year, datum.month, 1)
    _tarife_tag = await _ltjs(db, anlage_id, [_stichtag])
    _slot_kosten = await lade_slot_kosten_je_tag(
        db, anlage_id, von=datum, bis=datum,
        tarif_fuer=lambda _t: (_tarife_tag.get(_stichtag) or {}).get("allgemein"),
        abgerechnet_fuer=lambda _t: getattr(
            md_tag, "netzbezug_durchschnittspreis_cent", None
        ) if md_tag else None,
    )
    _slot_tag = _slot_kosten.get(datum)
    ctx.tarif = tarif
    ctx.netzbezug_preis_tag = (
        _slot_tag.mittel_cent if _slot_tag is not None and _slot_tag.mittel_cent is not None
        else tarif.netzbezug_preis_cent
    )
    ctx.netzbezug_preis_herkunft_tag = _slot_tag.herkunft if _slot_tag is not None else None


async def _wp_strom_je_geraet(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): der Tages-Strom je Wärmepumpe, aufgelöst (R-4/N-482 · N-491, Layer
    ``loese_wp_tagesstrom_auf``), die gemessenen Betriebsart-Zähler (#263, K2) und der Tages-Stapel samt Beiträgen
    je Gerät (Layer ``beitraege_des_tages``/``falte_tages_stapel``, N-462, N-766)."""
    # #263/T2 — die Aufteilung Heizen/Kühlen des Tages, anlagenweite Σ.
    #
    # Die Rechnung ist ohnehin tagesweise (`falte_modus_split_tag`); die
    # Monatssicht summiert sie nur hinterher auf. Hier bleibt sie eine Ebene
    # früher stehen — derselbe Ladepfad, dieselbe Faltung.
    #
    from backend.core.berechnungen import waermepumpe_kwh_je_investition
    from backend.core.berechnungen.tages_stapel import (
        beitraege_des_tages, falte_tages_stapel, summanden_aus_tageswerten,
    )
    from backend.core.berechnungen.wp_tages_praezedenz import loese_wp_tagesstrom_auf
    from backend.services.snapshot.aggregator import (
        WP_STROM_AUSGABE_ZU_FELD as _WP_STROM_AUSGABE_ZU_FELD,
        get_wp_strom_stufe_je_investition,
    )

    _eingaenge, _tagesdetail = ctx.eingaenge, ctx.tagesdetail
    investitionen_by_id, datum = ctx.investitionen_by_id, ctx.datum
    # ── Zweig 1 laden: gemessene Betriebsart-Zähler (#263) ────────────────
    #
    # **Der Zähler ersetzt seine Betriebsart, die Ableitung bleibt** (N-845; bis 4.3.6
    # «gemessen schlägt abgeleitet, ganz oder gar nicht je Gerät»; SoT
    # `core/berechnungen/betriebsart_gemessen.py`).
    # Die Weiche wird **nicht** hier nachgebaut: die Feldnamen gehen
    # **unverändert** weiter, samt Innengerät-Suffix, und `modus_strom_zeile`
    # löst *Gerätefeld gewinnt, sonst Σ Innengeräte* selbst auf. Genau diese
    # Regel ein zweites Mal zu schreiben war F-56.
    # Der Bezug je Gerät kommt aus dem **Zählerpfad** (`komponenten_kwh`), nicht
    # aus der Stundensumme des Leistungspfads — die weicht ab, und genau daran
    # hängt W-17b (30 kWh Balken unter einer 284-kWh-Kachel). Die Tageszeile
    # und ihr Fenster sind oben schon gelesen (N-434/N-435).
    gemessen_je_inv = _eingaenge.gemessen_je_inv

    # ── R-4/N-482 · N-491: der Tages-Strom je Gerät, aufgelöst ────────────
    #
    # ⛔ **Hier stand bis zum 15.09.2026 nur** ``waermepumpe_kwh_je_investition
    # (tz_komp)`` — die aggregierte Tageszeile und sonst nichts. Sie fehlt für
    # ein Gerät in zwei Lagen, und beide standen auf Gernots Screenshot vom
    # 15.09.: ein an diesem Tag **stummer** Gesamtzähler (N-482) und ein Tag,
    # der erst um 11 Uhr beginnt bzw. noch läuft (N-491). Die Folge war jedes
    # Mal dieselbe: kein Nenner, keine Arbeitszahl, keine Verteilung — und der
    # Grund „kein Stromverbrauch erfasst" **neben** einer Strom-Kachel mit
    # Zahl. Die Präzedenz steht im Layer (n-gegen-1, Vorbild
    # ``pv_tages_praezedenz``); hier werden nur ihre Eingänge gesammelt.
    #
    # ⚠ **Die Registry-Feldnamen sind der Vertrag.** ``wp_strom_aufteilung``
    # liest eine IMD-Zeile; sie kann dieselbe Frage an Tageswerten nur
    # beantworten, wenn die Schlüssel dieselben sind — deshalb die Rückabbildung
    # der Ausgabe-Keys, und deshalb gehen die Betriebsart-Felder **unverändert**
    # (samt Innengerät-Suffix) mit hinein: ihre K2-Auflösung steht in
    # ``betriebsart_gemessen``, nicht hier.
    _wp_tageswerte_je_inv: dict[str, dict[str, float]] = {}
    for _ausgabe, _registry_feld in _WP_STROM_AUSGABE_ZU_FELD.items():
        for _inv_id, _kwh in (_tagesdetail.werte_je_inv.get(_ausgabe) or {}).items():
            _wp_tageswerte_je_inv.setdefault(_inv_id, {})[_registry_feld] = _kwh
    for _inv_id, _felder_tag in gemessen_je_inv.items():
        _wp_tageswerte_je_inv.setdefault(_inv_id, {}).update(_felder_tag)
    wp_strom_je_inv, wp_strom_herkunft = loese_wp_tagesstrom_auf(
        waermepumpe_kwh_je_investition(_eingaenge.tz_komp or {}),
        _wp_tageswerte_je_inv,
        investitionen_by_id,
    )
    wp_kwh_je_inv: dict[str, float] = {}
    if gemessen_je_inv:
        wp_kwh_je_inv = dict(wp_strom_je_inv)

    # ⭐ **Die Zusammenführung beider Zweige steht seit dem 10.09.2026 im Layer**
    # (`core/berechnungen/tages_stapel.py`) und nicht mehr hier. Auslöser war der
    # Monats-Verlauf (Konzept Wärme/Klima §8, Bauschnitt 4): Er braucht denselben
    # Stapel für 28–31 Tage, und in einer Route ist er für ihn unerreichbar. Ihn
    # dort ein zweites Mal hinzuschreiben wäre F-56 gewesen — die Probe
    # `test_263_t3_gemessene_betriebsart_tag.py` sagt im Kopf, warum das teuer
    # ist: *„die beiden Zweige treffen sich in `get_tag_detail`, die
    # Vorrang-Regel ist nur im Paar prüfbar."*
    #
    # **Geladen wird weiter hier, gefaltet wird dort** — dieselbe Bauform wie
    # `_lade_tages_eingaenge` neben `falte_modus_split_tag`.
    # Bauschnitt 6: Die BEITRÄGE je Gerät werden gebraucht, nicht nur ihre
    # Faltung — die Tages-Kühlzahl fragt, WELCHE Geräte Kühlstrom in den Stapel
    # bringen (R2 beidseitig, s. u.). `falte_tages_stapel` ist genau
    # `_falte(beitraege_des_tages(…))`; beides aus denselben Eingängen ⇒ bitgleich.
    _splits_tag = _eingaenge.splits
    # N-462: SOLL-§9-E7/Option A fragt „steckt der funktionsfremde Anteil im
    # Nenner?" — und das entscheidet die K3-Stufe des Bezugs, nicht das
    # Kennzeichen. Gemessen: 3,00 statt 3,75 an derselben Anlage.
    _stufe_je_inv = await get_wp_strom_stufe_je_investition(
        ctx.db, ctx.anlage, investitionen_by_id, tag=datum,      # N10 (Regel 5): die Stufe des Tags
    )
    # N-766: die Summanden des Tages (Strom Heizen/Warmwasser) — Zweig 1 liest sie bei getrennter Strommessung mit.
    _summanden_tag = summanden_aus_tageswerten(_tagesdetail.werte_je_inv)
    ctx.beitraege_tag = beitraege_des_tages(
        gemessen_je_inv, wp_kwh_je_inv, _splits_tag, investitionen_by_id, datum,
        stufe_je_inv=_stufe_je_inv, summanden_je_inv=_summanden_tag,
    )
    ctx.stapel = falte_tages_stapel(
        gemessen_je_inv,
        wp_kwh_je_inv,
        _splits_tag,
        investitionen_by_id,
        datum,
        stufe_je_inv=_stufe_je_inv,
        summanden_je_inv=_summanden_tag,
    )
    ctx.wp_strom_je_inv = wp_strom_je_inv


def _waerme_tag(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): Heizwärme und Wärme gesamt je Gerät aus dem Layer (D1-Stufe 3, N-391,
    N-391b, R-2/N-487), ihre Tagessummen, die W-18-Alternativ-Gruppe der Heizwärme und der Tages-Strom (R-4)."""
    from backend.core.berechnungen.waermepumpe_kennzahl import heizwaerme_je_geraet, waerme_gesamt_je_geraet

    _tagesdetail, _grund = ctx.tagesdetail, ctx.grund
    # ── Wärme gesamt + Arbeitszahl des Tages, beide aus dem Layer ──────────
    #
    # Der Tages-Strom ist die Σ der `waermepumpe_*`-Keys der Tageszusammen-
    # fassung — dieselbe Quelle, aus der der Modus-Split oben seinen Bezug
    # nimmt. Die Wärme ist im Tag **immer gemessen** (nur ein zugeordneter
    # Wärmemengenzähler kommt hier an), deshalb gibt es keinen abgeleiteten
    # Anteil und die Sperre greift nur über die beiden Mengen selbst.
    # ⭐ **N-391: das erste Argument ist seit dem 14.09.2026 belegt.** Hier stand
    # `None`, weil es den gemeinsamen Wärmemengenzähler als Feld nicht gab — der
    # Tag konnte die Vorrangregel D1 also gar nicht anwenden. Mit dem Feld
    # *Wärme gesamt* kommt sein Tageswert über den Aggregator an
    # (`TAGESDETAIL_AUSGABE`), und Tag, Monat und Jahr lesen dieselbe Regel.
    # ⛔ **N-391b: je GERÄT, dann summieren — nie auf `detail` (den Anlagen-
    # summen).** Das Feld liegt am Gerät; über den Summen verschlänge der
    # Gesamtzähler EINER Wärmepumpe die Aufteilung aller anderen (zwei WPs,
    # 30 + [20 + 5] ⇒ 30 statt 55, während der Monat für denselben Bestand 55
    # sagt). `werte_je_inv` trägt dieselben Zahlen je Gerät; `detail` ist ihre
    # Summe — die Auflösung gehört davor, nicht danach.
    # ⭐ **R-2/N-487: D1-Stufe 3 gilt auch am Tag.** Bis zum 15.09.2026 stand
    # hier `werte_je_inv["wp_heizung_kwh"]` roh — die **Achse** und sonst
    # nichts. Ein Gerät, das seine Heizwärme je Betriebsart misst, brachte im
    # Tag keine Wärme ein, und der Kasten nannte den Handgriff „Wärmemengen-
    # zähler zuordnen", den es längst getan hatte. Die Weiche ist dieselbe wie
    # im Monat und steht im Layer; hier wird sie **je Gerät** gerufen.
    _wp_heizung_je_inv = heizwaerme_je_geraet(
        _tagesdetail.werte_je_inv.get("wp_heizung_kwh"),
        _tagesdetail.werte_je_inv.get("wp_betriebsart_heizen_kwh"),
    )
    _wp_waerme_je_geraet = waerme_gesamt_je_geraet(
        _tagesdetail.werte_je_inv.get("wp_waerme_kwh"),
        _wp_heizung_je_inv,
        _tagesdetail.werte_je_inv.get("wp_warmwasser_kwh"),
    )
    # Die anlagenweite Heizwärme ist die Σ der **aufgelösten** Geräte (E1), nicht
    # die Σ der Achse — sonst nennt dieselbe Route zwei Zahlen.
    ctx.wp_heizung_tag = sum(_wp_heizung_je_inv.values()) if _wp_heizung_je_inv else None
    # W-18 für eine **Alternativ-Gruppe**: Die Heizwärme hat seit R-2 zwei
    # mögliche Zähler, und ein Grund gilt der Gruppe, nicht dem Feld.
    #
    # ⛔ **Die Bedingung ist nicht kosmetisch.** `grund_je_feld` enthält genau
    # die Keys **ohne** Wert — daran hängt die Zusage „ein Grund steht nur da,
    # wo nichts geliefert hat". Nähme man den Betriebsart-Key unbedingt dazu,
    # trüge jede ganz normale Wärmepumpe (Achse gepflegt, Betriebsart-Zähler
    # nicht zugeordnet) plötzlich den Grund *„kein Wärmemengenzähler
    # zugeordnet"* neben ihrer gemessenen Null — gemessen an
    # `test_n348_…::test_gemessene_null_heisst_kein_betrieb_nicht_kein_zaehler`,
    # und genau die Verwechslung, die dietmar1968 einen Zuordnungsfehler suchen
    # ließ (T89667 #322).
    ctx.d1_heiz_grund_keys = (
        ("wp_heizung_kwh", "wp_betriebsart_heizen_kwh")
        if "wp_heizung_kwh" in _grund else ("wp_heizung_kwh",)
    )
    _wp_waerme_tag = sum(_wp_waerme_je_geraet.values())
    ctx.wp_waerme_tag = round(_wp_waerme_tag, 2) if _wp_waerme_tag > 0 else None
    # ⛔ **Hier stand bis zum 15.09.2026 eine ZWEITE Abfrage derselben Spalte**
    # (`komponenten_kwh`) und eine zweite Faltung daneben — während `tz_komp`
    # dreißig Zeilen weiter oben schon gelesen war. `wp_strom_je_inv` kommt
    # jetzt aus der einen Auflösung (R-4), und damit lesen der Stapel, die
    # Verteilung und die Arbeitszahl **dieselbe** Menge.
    ctx.wp_strom_tag = sum(ctx.wp_strom_je_inv.values()) or None
    ctx.wp_heizung_je_inv, ctx.wp_waerme_je_geraet = _wp_heizung_je_inv, _wp_waerme_je_geraet


def _summe_der_geraete(je_inv: Optional[dict]) -> Optional[float]:
    return sum(je_inv.values()) if je_inv else None


def _waerme_der_arbeitszahl(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (Fund-Päckchen A, A1, 22.11.2026): die Nutzenergie, mit der die Arbeitszahlen des
    Tages rechnen — aus DEMSELBEN Zeitfenster wie der Strom (``waermepumpe_kennzahl``, Abschnitt «Ein Zeitfenster»).
    An einem WP-Kanal-Tag nur die Stunden mit Strom desselben Geräts (``TagesEingaenge.werte_der_arbeitszahl``); sonst
    bleibt die Nutzenergie, und ein Gerät, dessen Wärme außerhalb des Strom-Zeitraums gemessen ist, sperrt mit
    ``GRUND_ZEITRAUM``. Die Kacheln (Wärme, Heizung, Warmwasser) zeigen weiter die gemessenen Mengen des Tages."""
    from backend.core.berechnungen.waermepumpe_kennzahl import (
        heizwaerme_je_geraet, waerme_gesamt_je_geraet, zeitraum_versetzt,
    )

    az = ctx.eingaenge.werte_der_arbeitszahl
    if az is None:
        fenster = ctx.tagesdetail.fenster_je_inv
        ctx.wp_zeitraum_versetzt_je_inv = {i: zeitraum_versetzt(fenster.get(i, {})) for i in ctx.wp_strom_je_inv}
        ctx.az_werte_je_inv, ctx.az_heizung_je_inv = ctx.tagesdetail.werte_je_inv, ctx.wp_heizung_je_inv
        ctx.az_waerme_je_geraet, ctx.az_waerme_tag, ctx.az_heizung_tag = (
            ctx.wp_waerme_je_geraet, ctx.wp_waerme_tag, ctx.wp_heizung_tag)
        ctx.az_warmwasser_tag, ctx.az_kaelte_tag = ctx.detail.get("wp_warmwasser_kwh"), ctx.detail.get("wp_kaelte_kwh")
        return
    werte = {**ctx.tagesdetail.werte_je_inv, **az}
    ctx.az_werte_je_inv = werte
    ctx.az_heizung_je_inv = heizwaerme_je_geraet(werte.get("wp_heizung_kwh"), werte.get("wp_betriebsart_heizen_kwh"))
    ctx.az_waerme_je_geraet = waerme_gesamt_je_geraet(
        werte.get("wp_waerme_kwh"), ctx.az_heizung_je_inv, werte.get("wp_warmwasser_kwh"),
    )
    _waerme = sum(ctx.az_waerme_je_geraet.values())
    ctx.az_waerme_tag = round(_waerme, 2) if _waerme > 0 else None
    ctx.az_heizung_tag = _summe_der_geraete(ctx.az_heizung_je_inv)
    ctx.az_warmwasser_tag = _summe_der_geraete(werte.get("wp_warmwasser_kwh"))
    ctx.az_kaelte_tag = _summe_der_geraete(werte.get("wp_kaelte_kwh"))


def _geraete_mengen(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): D-Sicht 3 — die Mengen und Kennzahlen je Gerät des TAGES
    (``mengen_aus_tageswerten`` → ``kennzahlen_aus_mengen``, Geräte-Kreis der Strom-Beiträge, WK-16j/§7) und der
    Schranken-Eingang (E1b)."""
    from backend.core.berechnungen.tages_stapel import beitrag_abzug_kwh
    from backend.services.waermepumpe_kennzahlen_je_geraet import kennzahlen_aus_mengen, mengen_aus_tageswerten
    from backend.services.waerme_klima_block import schranken_eingang

    werte_je_inv = ctx.az_werte_je_inv      # A1: die Nutzenergie im Zeitfenster des Stroms (`_waerme_der_arbeitszahl`)
    # ── D-Sicht 3: die Mengen je Gerät des TAGES ──────────────────────────
    #
    # ⚠ **Die zweite Mengen-Herkunft** (s. Modulkopf des Dienstes): Der Tag
    # faltet Snapshots, nicht IMD-Zeilen — die **Kennzahl** entsteht trotzdem in
    # derselben Funktion wie im Hub, im Monat und im Jahr.
    _wp_kaelte_je_inv = werte_je_inv.get("wp_kaelte_kwh") or {}
    _wp_ww_je_inv = werte_je_inv.get("wp_warmwasser_kwh") or {}
    _wp_gesamtwaerme_je_inv = werte_je_inv.get("wp_waerme_kwh") or {}
    _wp_strom_heizen_je_inv = werte_je_inv.get("wp_strom_heizen_kwh") or {}
    _wp_strom_ww_je_inv = werte_je_inv.get("wp_strom_warmwasser_kwh") or {}
    _wp_beitrag_je_inv = {b.inv_id: b for b in ctx.beitraege_tag}
    # ⚠ **Der Geräte-Kreis ist der der STROM-Beiträge — und das ist heute eine
    # benannte Grenze, keine Absicht** (WK-16j/§7). Ein Gerät mit Wärmemengen-
    # zähler und ohne Stromwert **an diesem Tag** (r28/Demo, 15.06.2026: Daikin
    # mit 4,0 kWh Wärme) kommt hier nicht vor: Es fehlt deshalb in der Tabelle
    # *Zahlen je Gerät* **und** im Zähler-Kreis der Deckung. Es aufzunehmen ist
    # gemessen **nicht** folgenlos — ``kennzahlen_aus_mengen`` kennt den
    # W-18-Grund des Tages nicht und schriebe an so eine Zeile *„kein
    # Stromverbrauch erfasst"*, also genau den Satz, den N-492 abgestellt hat
    # (der Zähler **ist** zugeordnet, nur dieser Tag trägt keine Stände).
    _wp_kennzahlen_je_geraet = []
    for _inv_id_str, _inv_strom in ctx.wp_strom_je_inv.items():
        _inv = ctx.investitionen_by_id.get(_inv_id_str)
        if _inv is None:
            continue
        _b = _wp_beitrag_je_inv.get(_inv_id_str)
        _wp_kennzahlen_je_geraet.append(kennzahlen_aus_mengen(
            mengen_aus_tageswerten(
                _inv,
                strom_kwh=float(_inv_strom or 0.0),
                waerme_kwh=float(ctx.az_waerme_je_geraet.get(_inv_id_str, 0.0)),
                heizung_kwh=float(ctx.az_heizung_je_inv.get(_inv_id_str, 0.0)),
                warmwasser_kwh=float(_wp_ww_je_inv.get(_inv_id_str, 0.0)),
                strom_heizen_kwh=float(_wp_strom_heizen_je_inv.get(_inv_id_str, 0.0)),
                strom_warmwasser_kwh=float(_wp_strom_ww_je_inv.get(_inv_id_str, 0.0)),
                kaelte_kwh=float(_wp_kaelte_je_inv.get(_inv_id_str, 0.0)),
                modus_strom_kuehlen_kwh=(_b.kuehlen_kwh if _b else 0.0),
                funktionsfremd_abzug_kwh=(beitrag_abzug_kwh(_b) if _b else 0.0),
                waerme_ist_gesamt=bool(_wp_gesamtwaerme_je_inv.get(_inv_id_str)),
                # N-805 (#446): je Gerät und Größe «hat einen Tageswert» (auch 0) — ein Schlüssel in `werte_je_inv`
                # steht nur, wo der Zähler zugeordnet ist und der Tag Stände trägt (`get_tagesdetail_kwh`). Damit sagt
                # die Gerätezeile an einem Tag ohne Warmwasserbereitung bzw. ohne Heizbetrieb dasselbe wie die
                # Anlagenebene (`null_ist_gemessen=True` in `_arbeitszahl_je_funktion`), statt «kein Stromverbrauch
                # erfasst»; ein Gerät ohne Stromzähler der Funktion behält diesen Satz samt Handgriff.
                strom_heizen_gemessen=_inv_id_str in _wp_strom_heizen_je_inv,
                strom_warmwasser_gemessen=_inv_id_str in _wp_strom_ww_je_inv,
                heizung_gemessen=_inv_id_str in ctx.wp_heizung_je_inv,
                warmwasser_gemessen=_inv_id_str in _wp_ww_je_inv,
                zeitraum_versetzt=ctx.wp_zeitraum_versetzt_je_inv.get(_inv_id_str, False),
            ),
        ))
    ctx.wp_strom_ohne_waerme_tag, ctx.wp_geraete_ohne_waerme_tag = schranken_eingang(
        _wp_kennzahlen_je_geraet,
    )
    ctx.wp_beitrag_je_inv, ctx.wp_kennzahlen_je_geraet = _wp_beitrag_je_inv, _wp_kennzahlen_je_geraet


# ── Und Zähler und Nenner kommen aus DERSELBEN Faltung wie die Deckung ──
#
# ⛔ **Sonst bewacht die Deckung eine andere Rechnung, als sie sieht.**
# Gemessen an der Prüfstand-Lage **ohne** den Vaillant (Nibe + Brauchwasser-WP,
# laufender Monat): Die Faltung setzt die Brauchwasser-WP nach der
# Ein-Achsen-Regel (**R-4**) auf **beide** Seiten der Warmwasser-Achse ⇒ die
# Deckung sagt zu Recht „deckt sich". Der Tages-Nenner
# ``detail["wp_strom_warmwasser_kwh"]`` kennt sie aber nicht — ihr Strom steht
# unter ``stromverbrauch_kwh``. Ergebnis wäre 12,5 ÷ 1,5 = **8,33** statt
# 12,5 ÷ 3,5 = **3,57**: eine freigegebene Zahl mit halbem Nenner. *Cockpit →
# Monat* rechnet im laufenden Monat seit WK-16i aus genau derselben Faltung
# (dort 96,36 ÷ 29,08); der Tag zieht damit nach.
#
# ⭐ **Jede Seite aus der Quelle, die für sie vollständig ist.**
#
# * **Nenner — die Faltung.** Nur sie kennt die Ein-Achsen-Regel; ein Gerät
#   ohne Gesamt-Strom kann keinen Funktions-Strom tragen, ihr Geräte-Kreis
#   verliert auf dieser Seite also nichts.
# * **Zähler — die Tagessumme.** Sie deckt **jedes** Gerät mit Wärme ab, auch
#   eines ohne Tages-Stromwert (r27/Demo, 05.12.2025: 29,9 kWh Heizwärme ohne
#   einen einzigen Stromstand). Die Faltung sähe es nicht, und eine Kachel
#   darf nicht schrumpfen, weil ein Nachbargerät seinen Zähler hat.
#
# ⚠ **Die Faltung gewinnt nur, wo sie etwas trägt** — dieselbe Bauform wie
# die S5-Weiche ``traegt_menge``: Eine 0 ist hier keine Messung, sondern ein
# Gerät, das sie nicht sieht; der Tageswert trägt dann seinen vollen Wert
# **und** seine ``None``-heit, an der der W-18-Grund hängt.
# ⭐ **Gemessen bitgleich** auf r27 (alle fünf Tage) und auf den Demo-Tagen
# der r28; sichtbar wird der Unterschied nur, wo R-4 greift.
def _nenner_der_funktion(
    aus_faltung: float, aus_tageswerten: Optional[float],
) -> Optional[float]:
    # RF-71: bis 5.11.2026 eine Closure in ``get_tag_detail``; Aufrufer ist die Phase ``_funktions_deckung``.
    return aus_faltung if aus_faltung > 0 else aus_tageswerten


def _funktions_deckung(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): SOLL §3.2b am TAG — die Deckung je Funktion aus derselben Faltung wie
    der Monat (WK-16j/R-1, N-441), Zähler und Nenner je Funktion (Nenner ``_nenner_der_funktion``: Faltung, sonst
    Tageswert) und R2 für KÜHLEN aus dem Tag selbst, beidseitig (Bauschnitt 6)."""
    from backend.core.berechnungen.waermepumpe_kennzahl import ARBEITSZAHL_FUNKTIONEN, deckung_aus_geraeten
    from backend.services.waerme_klima_block import funktions_eingaenge_der_anlage

    detail = ctx.detail
    # ── SOLL §3.2b: WELCHE Funktionen die Verletzung trifft — am TAG gezählt ─
    #
    # ⛔ **Hier stand bis zum 15.09.2026 die Monats-Näherung**, und sie war im
    # **laufenden** Monat leer: Ohne `Monatsdaten`-Zeile antwortet
    # `WpFakten.deckung_je_funktion` überall `None` ⇒ „die Frage stellt sich
    # nicht" ⇒ keine Sperre. Gemessen an der Prüfstand-Anlage der r28
    # (`tag-detail?datum=2026-09-10`): *Arbeitszahl Heizen* **3,346** und
    # *Warmwasser* **4,211**, beide **ohne Grund** — genau die zwei Zahlen, die
    # *Cockpit → Monat* derselben Anlage seit WK-16i mit R2 zurückhält, und die
    # derselbe Monat nach seinem Abschluss sperrt (Juli, August 2026). **Zwei
    # Sichten, zwei Antworten auf dieselbe Frage** (N-506).
    #
    # ⭐ **Der Tag fragt jetzt dieselbe Faltung wie der Monat** (**WK-16j/R-1**,
    # `waerme_klima_block.funktions_eingaenge_der_anlage`) — Σ über dieselben
    # Geräte-Mengen, aus denen die Tabelle *Zahlen je Gerät* entsteht, und über
    # denselben Layer-SoT `deckung_aus_geraeten` (Identitäten, nicht Anzahlen,
    # N-441). **Keine zweite Faltung** (F-56): derselbe Aufruf, eine Route
    # weiter. Deshalb steht der Block mit den Geräte-Kennzahlen jetzt **über**
    # diesem hier — eine Deckungs-Aussage kommt aus denselben Mengen, die die
    # Zahl bilden.
    #
    # ⚠ **Die Monats-Näherung bleibt für die beiden Block-Lagen darüber**
    # (`_geraete_ohne_waerme_monat`, `_geraete_verschieden_monat` in
    # `wp_abgrenzung_tag`): Sie beschreiben den **Block**, nicht eine Funktion,
    # und die eine davon zählt der Tag ohnehin selbst (`_wp_abgrenzung_sperrt_tag`).
    # (RF-71: beide stehen seit dem Schnitt in der Phase `_abgrenzung_tag`, die nach dieser läuft.)
    _wp_funktions_eingaenge_tag = funktions_eingaenge_der_anlage(
        ctx.wp_kennzahlen_je_geraet,
    )
    _deckung_je_funktion_tag = {
        f: _wp_funktions_eingaenge_tag.deckung_je_funktion(f)
        for f in ARBEITSZAHL_FUNKTIONEN
    }

    # Zähler und Nenner: Begründung über `_nenner_der_funktion` (RF-71: dort steht der Block seit dem Schnitt).
    ctx.wp_heizung_fn = ctx.wp_heizung_tag
    ctx.wp_warmwasser_fn = detail.get("wp_warmwasser_kwh")
    ctx.wp_strom_heizen_fn = _nenner_der_funktion(
        _wp_funktions_eingaenge_tag.strom_heizen_kwh,
        detail.get("wp_strom_heizen_kwh"),
    )
    ctx.wp_strom_warmwasser_fn = _nenner_der_funktion(
        _wp_funktions_eingaenge_tag.strom_warmwasser_kwh,
        detail.get("wp_strom_warmwasser_kwh"),
    )
    # ── Bauschnitt 6: R2 für KÜHLEN aus dem Tag selbst, beidseitig ─────────
    #
    # ⛔ **Hier reicht die Monats-Näherung darüber NICHT**, und das ist gemessen:
    # Die Kälte summiert `get_tagesdetail_kwh` über alle Geräte, den Kühlstrom
    # trägt nur, wer den Tages-Stapel besteht (Bezug da · Teilmengen-Invariante
    # · aktiv, `tages_stapel.beitraege_des_tages`). Fällt ein Gerät an diesem Tag
    # heraus, stand seine Kälte im Zähler und sein Strom nirgends — **6,0 statt
    # 3,0**, während der Monat sich deckt und deshalb nicht sperrt.
    #
    # ⭐ Anders als bei der Wärme **kennt** der Tag hier beide Seiten je Gerät
    # (Kälte je Gerät aus `werte_je_inv`, Kühlstrom je Beitrag). Die Regel ist
    # dieselbe wie im Monat (`deckung_aus_geraeten`) — und seit N-441 vergleicht
    # sie selbst die **Identitäten**. Der Zwei-Zeilen-Sonderweg, der hier bis
    # zum 12.09.2026 stand (Anzahlen an die Regel, Identität per `if` daneben),
    # ist damit entfallen: eine Regel statt anderthalb.
    _kuehl_geraete_tag = {b.inv_id for b in ctx.beitraege_tag if b.kuehlen_kwh > 0}
    _kaelte_geraete_tag = {
        inv_id for inv_id, kwh in
        ctx.tagesdetail.werte_je_inv.get("wp_kaelte_kwh", {}).items()
        if kwh > 0
    }
    _deckung_kuehlen_tag = deckung_aus_geraeten(
        _kuehl_geraete_tag, _kaelte_geraete_tag,
    )
    # Nur „kuehlen" wird ersetzt: Die Faltung beantwortet diese Funktion
    # ausdrücklich **nicht** (sie liefert die Eingänge, deren Mengen sie auch
    # liefert), und der Tag kennt hier beide Seiten je Gerät — genauer geht es
    # nicht. Heizen und Warmwasser kommen seit WK-16j aus derselben Faltung.
    ctx.deckung_je_funktion_tag = {
        **_deckung_je_funktion_tag, "kuehlen": _deckung_kuehlen_tag,
    }
    ctx.deckung_kuehlen_tag = _deckung_kuehlen_tag


def _abgrenzung_stoerung_des_tages(wp_strom_je_inv: dict, investitionen_by_id: dict) -> Optional[str]:
    """Die erste gemeldete Abgrenzungs-Störung unter den Geräten, die an diesem Tag Strom beigetragen haben — oder
    ``None``. RF-71: bis 5.11.2026 dreimal wortgleich als Generator in ``get_tag_detail`` (Abgrenzung des Blocks,
    je Funktion, E1b); einmal gebildet, in ``_abgrenzung_tag`` und ``_schranke_und_kasten`` gelesen."""
    from backend.core.investition_parameter import abgrenzung_stoerung

    return next(
        (
            stoerung
            for inv_id_str, kwh in wp_strom_je_inv.items()
            if kwh
            for stoerung in (
                abgrenzung_stoerung(investitionen_by_id.get(inv_id_str)),
            )
            if stoerung
        ),
        None,
    )


async def _abgrenzung_tag(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): R2 am Tag — die anlagenweite Abgrenzung des Blocks (Störung, R2/Bauart
    SOLL §5, R2/§4.2 Fall 1 und N-441 aus den Monats-Fakten des Monats) und die Abgrenzung je Funktion (SOLL §3.2b,
    Deckung aus ``_funktions_deckung``). Die eine Phase, die die Bauart liest (P13: Kennzahl-Abgrenzung)."""
    from backend.core.berechnungen.waermepumpe_kennzahl import abgrenzung_je_funktion, abgrenzungs_grund
    from backend.core.investition_parameter import ist_luft_luft_waermepumpe

    wp_strom_je_inv, investitionen_by_id, datum = ctx.wp_strom_je_inv, ctx.investitionen_by_id, ctx.datum
    # R2 (26.08.2026): Auch der Tag kannte bisher **keine** Abgrenzungs-Sperre.
    # Die Anwender-Angabe hängt am **Gerät**, nicht am Zeitraum — ein Heizstab
    # auf dem WP-Zähler ist am Dienstag derselbe wie im Monatsbericht. Genau
    # deshalb galt hier sonst der Fall, den ADR-001 beschreibt: dieselbe Frage,
    # zwei Antworten, je nachdem welche Sicht der Anwender öffnet.
    #
    # ⚠ Gefragt werden nur die Geräte, die **an diesem Tag** Strom beigetragen
    # haben. Ein stillgelegtes oder stillstehendes Gerät mit gemeldeter Störung
    # darf die Zahl eines Tages nicht sperren, an dem es gar nicht lief.
    # R2/Bauart (SOLL §5): Trägt der Tag Luft-Wasser **und** Luft-Luft?
    #
    # ⚠ **Hier wird gezählt statt `WpFakten` gefragt, und das ist kein zweiter
    # Rechenweg:** Die Monats-Fakten gibt es für einen einzelnen Tag nicht — der
    # Tag faltet Snapshots, nicht IMD-Zeilen. Die **Regel** steht trotzdem nur
    # einmal (`abgrenzungs_grund` + `GRUND_BAUARTEN_GEMISCHT`); hier entsteht
    # allein ihr Eingang, mit derselben Bedingung wie die Störung darunter:
    # **nur Geräte, die an diesem Tag Strom beigetragen haben.**
    _bauarten_tag = {
        ist_luft_luft_waermepumpe(investitionen_by_id.get(inv_id_str))
        for inv_id_str, kwh in wp_strom_je_inv.items()
        if kwh and investitionen_by_id.get(inv_id_str) is not None
    }
    # R2/§4.2 Fall 1 (ADR-002/P12, 02.09.2026): Trägt der Tag Strom von Geräten,
    # deren Wärme fehlt? **Bis dahin fehlte diese Lage hier — unbegründet.**
    # Cockpit → Monat sperrte, die Tagesansicht daneben zeigte eine Zahl: zwei
    # Sichten, zwei Antworten auf dieselbe Frage.
    #
    # ⭐ **Warum sie aus dem MONAT kommt und nicht vom Tag.** Die Tagesebene
    # kennt den Strom je Gerät (`komponenten_kwh`), die Wärme aber nur als
    # **Anlagensumme** — aus ihr ist nicht ableitbar, von wie vielen Geräten sie
    # stammt. Die Frage ist damit auf Tagesdaten strukturell unbeantwortbar. Sie
    # aus den Monats-Fakten zu holen ist **kein zweiter Rechenweg**, sondern
    # derselbe SoT, den Cockpit → Monat liest (ADR-002/P10) — anders als
    # `bauarten_gemischt` darunter, das aus **Stammdaten** kommt und deshalb
    # ohne Fetch auskommt.
    #
    # ⚠ **Die Rest-Unschärfe gehört dazu:** Meldet ein Gerät im Monat Wärme,
    # aber an genau diesem Tag nicht, bleibt der Tag ungesperrt. Genauer geht es
    # erst, wenn die Tagesebene die Wärme je Gerät führt; die Aussage ist dann
    # „im Monat dieses Tages", und der einzige Fehler, den sie machen kann, ist
    # der mildere von beiden.
    _wp_fakten_monat = await lade_monats_fakten(
        ctx.db, ctx.anlage.id, von=(datum.year, datum.month), bis=(datum.year, datum.month),
    )
    _geraete_ohne_waerme_monat = any(
        f.wp.waerme_deckt_nicht_alle_geraete for f in _wp_fakten_monat
    )
    # N-441: die Gegenrichtung, aus derselben Monats-Naeherung wie die Zeile
    # darueber und aus demselben Grund — die Tagesebene fuehrt die Waerme nur
    # als Anlagensumme.
    _geraete_verschieden_monat = any(
        f.wp.geraete_verschieden for f in _wp_fakten_monat
    )
    ctx.stoerung_tag = _abgrenzung_stoerung_des_tages(wp_strom_je_inv, investitionen_by_id)
    _versetzt = any(v for i, v in ctx.wp_zeitraum_versetzt_je_inv.items() if wp_strom_je_inv.get(i))  # A1
    ctx.wp_abgrenzung_tag = abgrenzungs_grund(
        abgrenzung_stoerung=ctx.stoerung_tag,
        bauarten_gemischt=len(_bauarten_tag) > 1,
        geraete_ohne_waerme=_geraete_ohne_waerme_monat,
        zeitraum_versetzt=_versetzt,
        geraete_verschieden=_geraete_verschieden_monat,
    )
    # SOLL §3.2b je Funktion: die Deckung je Funktion (Kühlen ersetzt) aus `_funktions_deckung`.
    ctx.wp_abgrenzung_je_funktion_tag = abgrenzung_je_funktion(
        abgrenzung_stoerung=ctx.stoerung_tag,
        bauarten_gemischt=len(_bauarten_tag) > 1,
        geraete_ohne_waerme=_geraete_ohne_waerme_monat,
        zeitraum_versetzt=_versetzt,
        deckung_je_funktion=ctx.deckung_je_funktion_tag,
    )


def _schranke_und_kasten(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): E1b — die Tageszahl als Schranke, die Gegenrichtung am TAG gezählt;
    die W-18-Kurzformen für Wärme und Strom (Kasten, R-5/N-492) und die Systemarbeitszahl des Tages (Layer
    ``systemarbeitszahl``, SOLL-§9-E7/Option A)."""
    from backend.core.berechnungen.waermepumpe_kennzahl import abgrenzungs_grund, systemarbeitszahl
    from backend.core.tageswert_grund import GRUND_NICHT_ZUGEORDNET

    _grund, wp_strom_je_inv = ctx.grund, ctx.wp_strom_je_inv
    # ── E1b: die anlagenweite Tageszahl als Schranke statt als Strich ─────
    #
    # ⭐ Dieselbe Entscheidung wie in Monat und Jahr (14.09.2026): Der Grund
    # *„nicht alle Geräte melden Wärme"* sperrte hier eine Zahl, die er nur zu
    # **klein** macht — der Strom eines Geräts ohne Wärmemessung steht im
    # Nenner, seine Nutzenergie in keinem Zähler. Das ist eine untere Schranke
    # und als solche wahr (ADR-002/P4). Die Gegenrichtung — Wärme ohne den
    # zugehörigen Strom — sperrt weiter.
    # ⛔ **Die Gegenrichtung wird am TAG gezählt, nicht aus dem Monat genähert —
    # und das ist gemessen (r28, Demo-Anlage, 15.06.2026).** Dort trägt die
    # Daikin die Wärme des Tages, aber keinen Strom (kein Tages-Zähler), während
    # der Multisplit Strom trägt und keine Wärme. Die Monats-Näherung sieht die
    # Kreuzung nicht (im Monat decken sich die Geräte); mit ihr allein stand
    # **30,0** als Schranke im Block — Wärme des einen geteilt durch den Strom
    # des anderen. Eine untere Schranke ist das nicht: Der Zähler ist zu groß,
    # die Zahl kippt nach **oben**.
    #
    # ⭐ **Der Tag kann es seit N-391b exakt** — er führt die Wärme je Gerät
    # (`_wp_waerme_je_geraet`) und den Strom je Gerät (`wp_strom_je_inv`). Die
    # Rest-Unschärfe, die der Kommentar an `_geraete_ohne_waerme_monat` oben
    # benennt, gilt damit nur noch für die **andere** Richtung — und die wird
    # zur Schranke, wo sie zutrifft, statt zu sperren.
    _wp_strom_geraete_tag = {i for i, kwh in wp_strom_je_inv.items() if kwh}
    _wp_waerme_geraete_tag = {
        i for i, kwh in ctx.wp_waerme_je_geraet.items() if kwh and kwh > 0
    }
    _wp_abgrenzung_sperrt_tag = abgrenzungs_grund(
        abgrenzung_stoerung=ctx.stoerung_tag,
        # A1: Wärme außerhalb des Strom-Zeitraums eines Geräts (Tagesränder aus Zählerständen).
        zeitraum_versetzt=any(v for i, v in ctx.wp_zeitraum_versetzt_je_inv.items() if i in _wp_strom_geraete_tag),
        geraete_verschieden=bool(_wp_waerme_geraete_tag - _wp_strom_geraete_tag),
    )
    # W-18, als Eingang für BEIDES: die Sperre der Arbeitszahl und die Zeile im
    # Kasten. ⚠ **Die Kurzform, nicht die Langform** — der Kasten trägt Sätze
    # neben einem Handgriff; der Absatz aus `_tageswert_grund_kombiniert` steht
    # weiterhin unter der Wärme-Kachel, wo er hingehört.
    ctx.wp_waerme_grund_kurz_tag = _tageswert_grund_kurz_kombiniert(
        _grund, (*ctx.d1_heiz_grund_keys, "wp_warmwasser_kwh"),
    )
    # ── R-5/N-492: „kein Stromverbrauch erfasst" neben einer Strom-Kachel ──
    #
    # Der Satz ist eine Aussage über das **Gerät**; er ist falsch, sobald ein
    # Stromzähler zugeordnet ist und nur an **diesem Tag** nichts hergibt. Genau
    # das stand auf dem Lab-Screenshot vom 15.09.2026: *„Strom verbraucht
    # 2 kWh"* und daneben *„Arbeitszahl — kein Stromverbrauch erfasst"*.
    #
    # ⛔ **``GRUND_NICHT_ZUGEORDNET`` bleibt draußen, und zwar aus einem
    # gemessenen Grund:** seine Kurzform lautet *„kein Wärmemengenzähler
    # zugeordnet"* (``TAGESWERT_GRUND_KURZ``) — unter einer **Strom**-Zeile eine
    # Falschaussage. Für diese Lage ist ``GRUND_KEIN_STROM`` mit seinem
    # Handgriff *„Stromzähler zuordnen oder den Monatswert pflegen"* der
    # richtige Satz, und er bleibt.
    _wp_strom_grund_kurz_tag = _tageswert_grund_kurz_kombiniert(
        {
            k: g for k, g in _grund.items()
            if g != GRUND_NICHT_ZUGEORDNET
        },
        ("wp_strom_gesamt_kwh", "wp_strom_heizen_kwh", "wp_strom_warmwasser_kwh"),
    )
    ctx.wp_jaz_tag = systemarbeitszahl(
        ctx.az_waerme_tag, ctx.wp_strom_tag,      # A1: die Wärme im Zeitfenster des Stroms
        # W-14 + E4: Strom in Funktionen ohne bewertete Nutzenergie. Am Tag
        # wiegt der Effekt am schwersten: ein Sommertag kann fast reiner
        # Kühlbetrieb sein.
        #
        # ⭐ **SOLL-§9-E7/Option A (12.09.2026): abgezogen wird nur, was im
        # Nenner steht.** Hier stand bis dahin `kuehlen_tag + lueften_tag +
        # entfeuchten_tag` — die Mengen. Ein Gerät mit getrennter
        # Strommessung, dessen Aufteilung nur **abgeleitet** ist, kürzte damit
        # einen Nenner um eine Menge, die er nie enthielt (der Split verteilt
        # `strom_heizen + strom_warmwasser`, er stellt nichts daneben). Der
        # Stapel entscheidet das **je Gerät**; die drei Summanden daneben
        # bleiben unverändert und tragen weiter die Balken (K1).
        kuehlstrom_kwh=ctx.stapel.funktionsfremd_abzug_kwh,
        strom_ohne_waerme_kwh=ctx.wp_strom_ohne_waerme_tag,
        geraete_ohne_waerme=ctx.wp_geraete_ohne_waerme_tag,
        abgrenzung_verletzt=_wp_abgrenzung_sperrt_tag,
        # W-18: Die Sperre „kein Wärmemengenzähler zugeordnet" ist im Tag
        # regelmäßig falsch — der Zähler kann zugeordnet und für DIESEN Tag
        # trotzdem leer sein (Snapshots entstehen erst ab der Zuordnung; der
        # Monatswert kommt aus der HA-Langzeitstatistik und steht deshalb da).
        # Der Erhebungspfad weiß es, der Layer kann es nicht wissen.
        waerme_fehlt_grund=ctx.wp_waerme_grund_kurz_tag,
        # R-5: dieselbe Bauform auf der Stromseite — der Erhebungspfad weiß,
        # welcher der drei W-18-Zustände vorliegt, der Layer kann es nicht.
        strom_fehlt_grund=_wp_strom_grund_kurz_tag,
    )


def _arbeitszahl_je_funktion(ctx: _TagKontext) -> None:
    """Phase von ``get_tag_detail`` (RF-71): die Arbeitszahl JE FUNKTION (N-348, Layer ``arbeitszahl_je_funktion``,
    R-2/WK-16h ``achsen_der_anlage``) und die Arbeitszahl KÜHLEN (Bauschnitt 6, ``arbeitszahl_kuehlen``)."""
    from backend.core.berechnungen.waermepumpe_kennzahl import (
        GRUND_FUNKTION_NICHT_DECKUNGSGLEICH, als_arbeitszahl, arbeitszahl_je_funktion, arbeitszahl_kuehlen,
    )
    from backend.core.tageswert_grund import (
        GRUND_KEINE_ZAEHLERSTAENDE, GRUND_ZAEHLER_RUECKSPRUNG, tageswert_grund_kurz,
    )
    from backend.services.waerme_klima_block import achsen_der_anlage

    _grund, detail, investitionen_by_id = ctx.grund, ctx.detail, ctx.investitionen_by_id
    # ── Arbeitszahl JE FUNKTION — der dritte Aufrufer desselben SoT (N-348) ─
    #
    # ⛔ **Bis 2026-08-29 gab es diesen Block nicht, und der Tag hat die drei
    # Zeilen deshalb ERSATZLOS weggelassen** — nicht als „—", sondern gar nicht.
    # Der Monat ruft `arbeitszahl_je_funktion` unbedingt und liefert immer Wert
    # **oder** Grund; der Tag lieferte keines von beidem, und die geteilte
    # Blockfabrik rendert dann keine Zeile. Dieselbe Anlage, dieselbe Datenlage,
    # zwei Auskünfte — genau der S3-Verstoß aus SOLL §3.3.
    #
    # ⚠ **`hat_split` heißt hier etwas ANDERES als die gleichnamige lokale
    # Variable oben** — die trägt „der Modus-Split hat Daten". Gemeint ist das
    # Investitions-Kennzeichen `getrennte_strommessung`, dieselbe Quelle wie im
    # Monat (`imd_monatsaggregat.py:223`). Die Namensgleichheit ist genau die
    # Falle, an der ein Fix „im Vorbeigehen" eine falsche Zahl erzeugt hätte,
    # deshalb der ausgeschriebene Name.
    # (RF-71: «oben» ist seit dem Schnitt `stapel.hat_split` in `_antwort`.)
    #
    # ⚠ Gefragt werden — wie bei der Abgrenzung darüber — **nur die Geräte, die
    # an diesem Tag Strom beigetragen haben.** Ein stillgelegtes Gerät mit
    # getrennter Messung darf einen Tag nicht freischalten, an dem es nicht lief.
    _wp_getrennte_strommessung_tag = any(
        bool(((investitionen_by_id.get(inv_id_str).parameter or {})
              .get("getrennte_strommessung")))
        for inv_id_str, kwh in ctx.wp_strom_je_inv.items()
        if kwh and investitionen_by_id.get(inv_id_str) is not None
    )
    # `waerme_abgeleitet_kwh` bleibt 0: Im Tag kommt nur eine **gemessene**
    # Wärme an (nur ein zugeordneter Wärmemengenzähler erreicht `detail`) — der
    # abgeleitete Zweig existiert hier nicht, siehe die Begründung an
    # `_wp_waerme_tag` oben. `abgrenzung_verletzt` (die anlagenweite Sperre samt
    # N-441) wirkt hier NICHT: der Tag reicht `abgrenzung_je_funktion_grund`, und
    # dann gilt je Funktion allein dessen Grund (Störung trifft beide, sonst die
    # Tages-Deckung aus `_funktions_deckung`) — s. `arbeitszahl_je_funktion._abgrenzung`.
    ctx.wp_az_funktion_tag = arbeitszahl_je_funktion(
        # R-2: dieselbe aufgelöste Heizwärme wie oben — `detail` trägt nur die
        # Achse, und die ist bei einem Gerät mit Betriebsart-Wärme leer.
        heizung_kwh=ctx.az_heizung_tag,         # A1: Zähler im Zeitfenster des Stroms (sonst = wp_heizung_fn)
        strom_heizen_kwh=ctx.wp_strom_heizen_fn,
        warmwasser_kwh=ctx.az_warmwasser_tag,
        strom_warmwasser_kwh=ctx.wp_strom_warmwasser_fn,
        hat_split=_wp_getrennte_strommessung_tag,
        # N-391: derselbe Eingang wie im Monat, nur aus dem Tagesdetail. Trägt
        # der Tag einen Wert des gemeinsamen Wärmemengenzählers, sagen die zwei
        # Zeilen „Wärme nicht je Funktion gemessen" statt „kein Zähler
        # zugeordnet" — der Zähler ist zugeordnet.
        waerme_ist_gesamt=bool(detail.get("wp_waerme_kwh")),
        abgrenzung_verletzt=ctx.wp_abgrenzung_tag,
        abgrenzung_je_funktion_grund=ctx.wp_abgrenzung_je_funktion_tag,
        # W-18 je Funktion: dieselbe Sperre wie oben bei der Gesamt-Arbeitszahl,
        # aber **je Zähler**. Der Layer bekam den Parameter am 26.08.; dieser
        # Block entstand am 29.08. (N-348) und hat ihn nie durchgereicht — die
        # zwei Zeilen liefen deshalb weiter auf den Default „kein
        # Wärmemengenzähler zugeordnet", und der ist am Tag regelmäßig falsch:
        # Der Zähler kann zugeordnet und für DIESEN Tag trotzdem leer sein.
        # ⚠ Je EINE Feldliste, nicht die kombinierte von oben — sonst erbt die
        # eine Zeile den Grund der anderen.
        waerme_fehlt_grund_heizen=_tageswert_grund_kurz_kombiniert(
            _grund, ctx.d1_heiz_grund_keys,
        ),
        waerme_fehlt_grund_warmwasser=_tageswert_grund_kurz_kombiniert(
            _grund, ("wp_warmwasser_kwh",),
        ),
        # Der Tag ist die EINZIGE der fünf Sichten, die „gemessene 0" von
        # „nichts gemessen" trennen kann: `detail` trägt den Wert nur, wenn das
        # Feld aggregiert wurde, und `_grund` sagt sonst, warum nicht. Monat und
        # Jahr summieren vorher (`sum()` ⇒ immer eine Zahl) und dürfen den
        # Wortlaut deshalb nicht führen.
        null_ist_gemessen=True,
        # **R-2 (WK-16h, N-499): dieselbe Frage wie im Monat und im Jahr.**
        # Gemessen an der Demo-Anlage der r28 am 15.06.2026: An diesem Tag trägt
        # allein die Split-Klimaanlage Strom bei — und der Kasten empfahl
        # *„Getrennte Strommessung einschalten und beide Zähler zuordnen"* für
        # eine Warmwasser-Achse, die es an dieser Ausstattung nicht gibt.
        achsen=achsen_der_anlage(ctx.wp_kennzahlen_je_geraet),
        gesamt=als_arbeitszahl(ctx.wp_jaz_tag),
    )

    # ── Arbeitszahl KÜHLEN — derselbe Aufruf wie im Monat (Bauschnitt 6) ───
    #
    # Zähler: die Kälte des Tages (`wp_kaelte_kwh`, Gerätefeld oder Σ
    # Innengeräte, im Fenster der Tageszeile). Nenner: der Kühlstrom des
    # Stapels. Die Σ über ALLE Geräte ist hier richtig: Deckt sich der
    # Geräte-Kreis, sind es dieselben Geräte; deckt er sich nicht, sperrt R2.
    #
    # W-18 für die Kälte: nur „keine Stände" und „Rücksprung" gehen als
    # Kurzform hinein. ⛔ **Nicht „nicht zugeordnet"** — dessen Kurzform spricht
    # von einem *Wärme*mengenzähler; für die Kälte ist `GRUND_KEINE_KAELTEMENGE`
    # (der Default des Layers) der richtige Satz, und er trifft jeden kühlenden
    # Anwender ohne Kältemengenzähler.
    _kaelte_grund_roh = _grund.get("wp_kaelte_kwh")
    ctx.wp_az_kuehlen_tag = arbeitszahl_kuehlen(
        ctx.az_kaelte_tag,                      # A1: die Kälte im Zeitfenster des Stroms
        ctx.stapel.kuehlen_kwh,
        abgrenzung_verletzt=(
            ctx.wp_abgrenzung_je_funktion_tag["kuehlen"]
            or (
                GRUND_FUNKTION_NICHT_DECKUNGSGLEICH
                if ctx.deckung_kuehlen_tag is False else None
            )
        ),
        kaelte_fehlt_grund=(
            tageswert_grund_kurz(_kaelte_grund_roh)
            if _kaelte_grund_roh in (GRUND_KEINE_ZAEHLERSTAENDE, GRUND_ZAEHLER_RUECKSPRUNG)
            else None
        ),
        null_ist_gemessen=True,
    )


async def _ohne_handgriff_im_tag(db, anlage_id: int, datum: date, investitionen_by_id: dict) -> frozenset[str]:
    """Fund-Päckchen B: die Gründe, deren Handgriff im Tag nichts bewirkt — Kasten-Zeile ohne Handgriff (Grund bleibt).
    H5: «Zähler messen verschiedene Zeiträume» rät zum Monatsabschluss, den der Tag nicht hat (Handbuch Wärme & Klima §4: im
    Tag nichts zu tun). H4: «für diesen Tag keine Zählerstände» rät zur Werkbank — vor der ersten Zeile eines gelöschten Felds
    einer Wärmepumpe hat sie nichts nachzurechnen («Daten vor der Änderung löschen», Handbuch Einstellungen §7.7c)."""
    from backend.core.berechnungen.waermepumpe_kennzahl import GRUND_ZEITRAUM
    from backend.core.tageswert_grund import GRUND_KEINE_ZAEHLERSTAENDE, TAGESWERT_GRUND_KURZ
    from backend.services.daten_checker.datenquelle.geloescht import tag_vor_erster_zeile

    from backend.services.snapshot.aggregator import _vor_beginn_des_tags

    ohne = {GRUND_ZEITRAUM}
    wp = tuple(f"inv:{i}:" for i, inv in investitionen_by_id.items() if inv.typ == "waermepumpe")
    # N10 (Entscheid Master H-N10-4, T1): ebenso vor dem Beginn der Quelle eines Stromfelds — dort ist nichts nachzurechnen.
    if wp and (await tag_vor_erster_zeile(db, anlage_id, datum, wp)
               or any(k.startswith(wp) for k in await _vor_beginn_des_tags(db, anlage_id, datum))):
        ohne.add(TAGESWERT_GRUND_KURZ[GRUND_KEINE_ZAEHLERSTAENDE])
    return frozenset(ohne)


async def _antwort(ctx: _TagKontext) -> TagDetailResponse:
    """Phase von ``get_tag_detail`` (RF-71): die Gerätezeilen (D-Sicht 3, P-433-2c), die aktiven Geräte je Typ und
    die Antwort — Schlüssel und Reihenfolge wie bisher; die E-Mob-Phasen laufen an derselben Stelle wie bisher."""
    from backend.core.tageswert_grund import tages_abdeckung_hinweis, tageswert_grund_text
    from backend.services.waerme_klima_block import geraete_zeilen, was_noch_moeglich

    db, anlage, investitionen_by_id, datum = ctx.db, ctx.anlage, ctx.investitionen_by_id, ctx.datum
    detail, _grund, _tagesdetail, eff, tarif = ctx.detail, ctx.grund, ctx.tagesdetail, ctx.eff, ctx.tarif
    stapel, wp_jaz_tag = ctx.stapel, ctx.wp_jaz_tag
    wp_az_funktion_tag, wp_az_kuehlen_tag = ctx.wp_az_funktion_tag, ctx.wp_az_kuehlen_tag
    wp_waerme_tag = ctx.wp_waerme_tag
    hat_split = stapel.hat_split
    # D-Sicht 3: EINMAL gebaut — die Tabelle im Block **und** der Kasten lesen
    # dieselben Zeilen (R-4). Zwei Aufrufe nebeneinander wären zwei Wahrheiten
    # über dieselbe Frage, und die Dedup-Regel des Kastens hinge dann an einer
    # zweiten Liste.
    # P-433-2c: am Tag tragen die Zeilen zusätzlich die Stunden je Betriebsart (Phase, nicht im Block-Bauer).
    _wp_block_geraete = await _mit_wp_zaehlern(db, anlage, investitionen_by_id, datum, await _mit_betrieb_stunden(
        db, anlage, investitionen_by_id, datum, geraete_zeilen(ctx.wp_kennzahlen_je_geraet),
    ))

    # ── Aktive Geräte je Typ (Namen) für die „aggregiert aus …"-Hinweise ──
    #
    # Wortgleich zur Monatssicht (`aktueller_monat.py`), nur mit der feineren
    # Grenze: der Tag fragt `ist_aktiv_an`, nicht `ist_aktiv_im_monat`. Ein am
    # 20. angeschafftes Gerät gehört in den Hinweis des 21., nicht in den des 3.
    komponenten_geraete: dict[str, list[str]] = {}
    for _inv in investitionen_by_id.values():
        if _inv.ist_aktiv_an(datum):
            komponenten_geraete.setdefault(_inv.typ, []).append(_inv.bezeichnung)

    return TagDetailResponse(
        datum=datum,
        komponenten_geraete=komponenten_geraete,
        wp_modus_strom_heizen_kwh=round(stapel.heizen_kwh, 2) if hat_split else None,
        wp_modus_strom_kuehlen_kwh=round(stapel.kuehlen_kwh, 2) if hat_split else None,
        wp_modus_strom_warmwasser_kwh=round(stapel.warmwasser_kwh, 2) if hat_split else None,
        wp_modus_strom_lueften_kwh=round(stapel.lueften_kwh, 2) if hat_split else None,
        wp_modus_strom_entfeuchten_kwh=round(stapel.entfeuchten_kwh, 2) if hat_split else None,
        wp_modus_nicht_aufgeteilt_kwh=round(stapel.nicht_aufgeteilt_kwh, 2) if hat_split else None,
        wp_modus_abdeckung_h=round(stapel.abdeckung_h, 1) if hat_split else None,
        # W-17b: Der Balken sagt jetzt, worauf er sich bezieht. Ohne dieses
        # Feld stand er unter einer Kachel mit einer GROESSEREN Zahl, ohne dass
        # irgendwo die Differenz benannt war — dietmar1968 sah 30 kWh Balken
        # unter 284 kWh Kachel (T89667 #210).
        wp_modus_strom_bezug_kwh=round(stapel.bezug_kwh, 2) if hat_split else None,
        # Wie in der Monatssicht: „gemessen" gilt für die Zeile, sobald ein
        # Gerät des Tages seine Aufteilung aus Zählern hat. Ein
        # Betriebsart-Zähler hat keine „Stunden mit Signal" — die Abdeckung
        # bleibt dann 0, ohne dass etwas fehlt (das Frontend zeigt deshalb
        # „Herkunft: gemessen" statt „Modus erfasst: 0 Stunden").
        wp_modus_gemessen=stapel.hat_gemessen if hat_split else None,
        # N-845 (Schnitt 2): die Herkunft je Betriebsart — das Etikett; `wp_modus_gemessen` heißt nur «mindestens ein
        # Zähler» (eine Zeile kann Kühlen aus dem Zähler und Heizen aus dem Betriebsmodus tragen).
        wp_modus_herkunft=dict(stapel.herkunft) if hat_split else None,
        # A6: Die Kacheln zeigen, **womit die Kennzahl gerechnet hat** — also
        # dieselben vier Zahlen, die oben in `arbeitszahl_je_funktion` gehen.
        wp_strom_heizen_kwh=ctx.wp_strom_heizen_fn,
        wp_strom_warmwasser_kwh=ctx.wp_strom_warmwasser_fn,
        # R-2: die **aufgelöste** Heizwärme (D1-Stufe 3), nicht die Achse.
        # R-4: die Marke steht an der **Basis**-Größe des Blocks, nicht an
        # jeder abgeleiteten — dieselbe Regel, mit der N-472 die Gründe im
        # laufenden Monat verteilt hat. Sonst stünde derselbe Satz fünfmal.
        wp_abdeckung_hinweis=tages_abdeckung_hinweis(
            _tagesdetail.abdeckung_von.strftime("%H:%M")
            if _tagesdetail.abdeckung_von else None,
            _tagesdetail.abdeckung_bis.strftime("%H:%M")
            if _tagesdetail.abdeckung_bis else None,
        ),
        wp_heizung_kwh=ctx.wp_heizung_fn,
        wp_warmwasser_kwh=ctx.wp_warmwasser_fn,
        wp_waerme_kwh=wp_waerme_tag,
        # W-18: Warum die Wärme fehlt. Sie entsteht aus ZWEI Feldern; der
        # aussagekräftigere Grund gewinnt (`GRUND_RANG`), damit nicht „kein
        # Zähler" gemeldet wird, während der zweite Zähler zugeordnet, aber
        # leer ist. Steht ein Wert, steht kein Grund — nie beides.
        wp_waerme_grund=(
            _tageswert_grund_kombiniert(
                _grund, (*ctx.d1_heiz_grund_keys, "wp_warmwasser_kwh"),
            ) if wp_waerme_tag is None else None
        ),
        wp_jaz=wp_jaz_tag.wert,
        wp_jaz_grund=wp_jaz_tag.grund,
        wp_jaz_hinweis=wp_jaz_tag.hinweis,
        wp_jaz_zaehler_kwh=wp_jaz_tag.zaehler_kwh,
        wp_jaz_nenner_kwh=wp_jaz_tag.nenner_kwh,
        # N-348 — je Funktion, wie der Monat. Wert ODER Grund, nie beides leer.
        wp_jaz_heizen=wp_az_funktion_tag.heizen.wert,
        wp_jaz_heizen_grund=wp_az_funktion_tag.heizen.grund,
        wp_jaz_warmwasser=wp_az_funktion_tag.warmwasser.wert,
        wp_jaz_warmwasser_grund=wp_az_funktion_tag.warmwasser.grund,
        # Bauschnitt 6 (11.09.2026): Die Kältemenge hat jetzt einen Tagespfad —
        # bis dahin stand hier ein Grund „nur im Monat", weil der Zähler des
        # Quotienten den Tag nie erreichte (N-348).
        wp_jaz_kuehlen=wp_az_kuehlen_tag.wert,
        wp_jaz_kuehlen_grund=wp_az_kuehlen_tag.grund,
        # P-433-3 S3: Zähler/Nenner je Funktion für die Herleitung (A6), aus denselben Layer-Objekten.
        **_herleitung_je_funktion(wp_az_funktion_tag, wp_az_kuehlen_tag),
        wp_jaz_ist_schranke=wp_jaz_tag.ist_schranke,
        wp_jaz_schranke_hinweis=wp_jaz_tag.schranke_hinweis,
        # P-433-3 S2: Heizstab-Strom und „AZ ohne Zusatzheizung" — nur mit Zähler (B2); Geräte-Regel: jede
        # Wärmepumpe mit Strom-Beitrag des Tages trägt einen Heizstab-Zähler (sonst Grund).
        **_ohne_zusatzheizung_tag(detail, _tagesdetail.werte_je_inv, ctx.wp_strom_je_inv, wp_jaz_tag,
                                  ctx.wp_beitrag_je_inv),
        wp_geraete=_wp_block_geraete,
        # D-Sicht 1: Der Tag kennt einen Grund mehr als Monat und Jahr — den
        # der **Wärme** (W-18: „für diesen Tag keine Zählerstände"). Er gehört
        # in denselben Kasten; welche Klasse er trägt, entscheidet die
        # Grund-Konstante, nicht diese Route.
        wp_moeglich=was_noch_moeglich([
            ("Arbeitszahl", wp_jaz_tag.grund),
            (
                "Wärme erzeugt",
                ctx.wp_waerme_grund_kurz_tag if wp_waerme_tag is None else None,
            ),
            ("Arbeitszahl Heizen", wp_az_funktion_tag.heizen.grund),
            ("Arbeitszahl Warmwasser", wp_az_funktion_tag.warmwasser.grund),
            ("Arbeitszahl Kühlen", wp_az_kuehlen_tag.grund),
        # R-4: die Geräte-Ausstattungsgründe, dedupliziert gegen die Zeilen
        # darüber (WK-16h/N-502).
        ], _wp_block_geraete, ohne_handgriff=await _ohne_handgriff_im_tag(db, anlage.id, datum, investitionen_by_id)),
        # Bauschnitt 8: derselbe Wert, den die Kühlzahl eben als Zähler bekam.
        wp_kaelte_kwh=(
            round(detail["wp_kaelte_kwh"], 2)
            if (detail.get("wp_kaelte_kwh") or 0) > 0 else None
        ),
        speicher_ladung_netz_kwh=detail.get("speicher_ladung_netz_kwh"),
        speicher_effektiver_ladepreis_cent=(
            round(eff.effektiver_ladepreis_cent, 2)
            if eff.effektiver_ladepreis_cent is not None else None
        ),
        speicher_effektiver_ladepreis_quelle=eff.quelle,
        emob_ladung_pv_kwh=detail.get("emob_ladung_pv_kwh"),
        emob_ladung_netz_kwh=detail.get("emob_ladung_netz_kwh"),
        # P-433-2b K3: «Betrieb heute» der E-Mobilität (Phase, nicht im Block-Bauer).
        emob_betrieb=await _mit_emob_betrieb(db, anlage, investitionen_by_id, datum),
        # P-433-2b K4: Tagesmengen der Karten «Heute» (Kopfzahl PV-Anteil, Gefahren/Fahrverbrauch heute).
        emob_heute=await _mit_emob_heute(db, anlage, investitionen_by_id, datum, _tagesdetail),
        # W-18, dieselbe Klasse an der E-Mobilität: Der PV-Anteil trug denselben
        # fest verdrahteten „Sensor zuordnen"-Satz. Er wird ebenfalls über
        # denselben Weg erhoben und hat deshalb dieselben drei Zustände.
        emob_ladung_pv_grund=tageswert_grund_text(
            _grund.get("emob_ladung_pv_kwh"), "emob_ladung_pv_kwh",
        ),
        soll_pv_kwh=ctx.soll_pv,
        einspeise_preis_cent=tarif.einspeiseverguetung_cent,
        netzbezug_preis_cent=ctx.netzbezug_preis_tag,
        netzbezug_preis_herkunft=ctx.netzbezug_preis_herkunft_tag,
        **ctx.bb_felder,
        **ctx.emob_felder,
    )

@router.get("/{anlage_id}/tag-status", response_model=TagStatusResponse)
async def get_tag_status(
    anlage_id: int,
    datum: date = Query(..., description="Tag (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
):
    """Warum liegen für diesen Tag keine Werte vor — und was hilft? (F-2)

    Aufruf **nur** aus der leeren Tagessicht heraus, nicht bei jedem
    Tageswechsel: die letzte Prüfung ist ein HA-LTS-Read für den Tag, und nur
    er unterscheidet „Lücke, nachholbar" von „HA hat für den Tag selbst nichts".

    Bewusst getrennt vom Daten-Checker: der beschreibt die **Anlage** (letzte
    Tageszeile, 90-Tage-Lücken, ~2,5 s je Lauf) und beantwortet die Frage nach
    **diesem** Tag nicht.
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage", anlage_id)

    from backend.services.energie_profil.tag_status import baue_tag_status

    status = await baue_tag_status(db, anlage, datum)
    return TagStatusResponse(
        datum=datum,
        lage=status.lage,
        meldung=status.meldung,
        details=status.details,
        link=status.link,
        aktion_kind=status.aktion_kind,
        aktion_label=status.aktion_label,
    )
