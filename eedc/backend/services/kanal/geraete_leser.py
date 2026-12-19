"""Leser der E-Mob- und der Sonstiges-Gruppe aus Kanälen (HA-Bauform E4c, Bauplan §6 U5/U6, §3b; Auftrag Punkt 1, 2, 4).

**Zwei Gruppen, je Zeitraum EINE Quellenwahl, getrennt von der Bilanz-Gruppe** (eine Gruppe kann decken, die andere
nicht; Auftrag Punkt 4). Je Gruppe gilt dieselbe Regel wie in der Bilanz-Gruppe (§3b, B-4): ``kanal`` nur, wenn jeder
benötigte Kanal den Zeitraum voll deckt — in einer Ersatzgruppe (Entweder-oder, W2-R4) genügt einer, und der ERSTE mit
voller Deckung trägt; sonst ``bestand`` (der heutige Leser, Lesart 1 — im Monat ohne Abschluss: nichts).

* **E-Mob-Gruppe** — je aktivem Gerät (Wallbox, E-Auto, auch dienstlich) jedes Energiefeld mit Zähler
  (``KUMULATIVE_ZAEHLER_FELDER`` des Typs, ``feld_hat_zaehler``: HA-Sensor oder MQTT) — die Felder, die ein Abschluss in
  die Monatszeile schriebe —, dazu der abgeleitete PV-Anteil (``abgeleitet.py``) jedes Geräts, das ihn braucht (auf der
  Wallbox-Achse, ohne gemessene Aufteilung). **Die Regeln wendet NICHT dieser Leser an:** er liefert je Gerät eine Zeile
  ``{feld: Δ}``; Wallbox-Regel, Pool, Rest nach km und Dienstwagen-Filter entscheiden die Monats-Fakten über die eine
  Funktion (``eauto_wirtschaftlichkeit.entscheide_emob_heimladung``) zur Lesezeit — genau wie im abgeschlossenen Monat
  (ADR-002/P10). Die Aufteilung kommt als Anteil ``Σ Δ abgeleitet / Σ Δ Ladung`` der abgeleiteten Geräte; er wird wie
  die Quote der Tagesebene auf die Ladung der Zeilen angewandt (``emob_ladeanteil.reichere_ladezeilen_an``).
* **Sonstiges-Gruppe** — je aktivem Sonstiges-Gerät seine Energiefelder in der Reihenfolge der Kategorie
  (``sonstiges_feld_reihenfolge``) als EINE Ersatzgruppe (wie ``investition_beitraege``), OHNE die Felder der Erzeugung
  hinter dem Zähler (``_categorize_counter`` → ``erzeugung_sonstiges``) — die gehören zur Bilanz-Gruppe und kommen aus
  deren Komposition (``bilanz_leser.als_monatssumme`` → ``sonstige_erzeuger_je_inv``).

Fenster: Monat = ``fenster.monatsfenster`` (die Grenze der Monats-Fakten, wie die Bilanz-Gruppe), Kalendermonat =
``fenster.kalendermonatsfenster`` (Cockpit → Monat). Aktiv-Filter je Zeitraum (``ist_aktiv_im_monat``, P10).

Schwesterdateien: ``abgeleitet.py``, ``bilanz_leser.py``, ``lesen.py``, ``quellenwahl.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.pv_anteil_ladung import pv_anteil_prozent
from backend.models.kanal import ART_SUM
from backend.services.kanal.abgeleitet import EMOB_TYPEN, abgeleitet_key, lade_auswahl, verfuegbarkeit
from backend.services.kanal.bilanz_leser import gedeckt_mit_wert
from backend.services.kanal.fenster import kalendermonatsfenster, monate, monatsgrenzen
from backend.services.kanal.lesen import GRUND_KEIN_KANAL, Zeitraum, kanaele_laden, reihe_stapel, soll_ende
from backend.services.kanal.quellenwahl import GRUND_KEINE_EINGAENGE, QUELLE_BESTAND, QUELLE_KANAL, Quellenwahl

MonatsSchluessel = tuple[int, int]

#: Herkunft der Zeilen, die die Monats-Fakten aus einer Gruppe dieses Lesers falten (``source_provenance`` der Zeile):
#: keine gespeicherte, keine alte — „Heim: gesamt" gilt (``field_definitions.ist_heim_gesamt``, Regel 8).
HERKUNFT_KANAL = "kanal"


# ── Ergebnisformen ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class GruppeZeitraum:
    """Eine Gruppe in einem Zeitraum: die Wahl und bei ``kanal`` die Zeilen je Gerät."""

    wahl: Quellenwahl
    #: inv_id → ``{feld: Δ}`` (ungerundet) — nur bei Wahl ``kanal``.
    zeilen: dict[int, dict[str, float]] = field(default_factory=dict)
    #: E-Mob: Σ Δ abgeleitet (PV-Teil) und Σ Δ Ladung der Geräte, die die Ableitung brauchen.
    abgeleitet_pv_kwh: float = 0.0
    abgeleitet_ladung_kwh: float = 0.0
    #: Nachtrag N10: dieselben Summen je Gerät ``{inv_id: (PV-Teil, Ladung)}`` — der Monat des Beginns setzt sie mit einer
    #: gemessenen Aufteilung desselben Geräts zusammen (``_mit_abgeleitetem_anteil``).
    abgeleitet_je_inv: dict = field(default_factory=dict)
    #: HP-1 (docs/HA-PARITAET.md): die Kanäle der Gruppe, die den Zeitraum decken, darin aber keine Zeile führen — ihr Feld
    #: fehlt in ``zeilen`` (ohne Wert), der Kanal gehört trotzdem zur Gruppe (die Weiche leert den Schlüssel der Tageszeile).
    ohne_wert: frozenset = frozenset()

    @property
    def kanal(self) -> bool:
        return self.wahl.quelle == QUELLE_KANAL

    @property
    def quote(self) -> Optional[float]:
        """Der PV-Anteil der Heimladung im Zeitraum (0…1) — ``None`` ohne abzuleitende Ladung („keine Aussage")."""
        if not self.kanal:
            return None
        anteil = pv_anteil_prozent(self.abgeleitet_pv_kwh, self.abgeleitet_ladung_kwh, faktor=1)  # Layer, Z1b
        return None if anteil is None else max(0.0, min(1.0, anteil))


@dataclass(frozen=True)
class GeraeteZeitraum:
    emob: GruppeZeitraum
    sonstiges: GruppeZeitraum


def herkunft_der_zeile(zeile: dict) -> dict:
    """``source_provenance`` einer Kanal-Zeile in der Form der persistenten Schreibwege (``verbrauch_daten.<feld>``)."""
    return {f"verbrauch_daten.{f}": {"source": HERKUNFT_KANAL} for f in zeile}


# ── Bedarf je Zeitraum ──────────────────────────────────────────────────────


@dataclass
class _Bedarf:
    #: inv_id → Felder, die ALLE decken müssen.
    direkt: dict[int, list[str]] = field(default_factory=dict)
    #: inv_id → Ersatzgruppen (geordnet; einer je Gruppe muss decken, der erste deckende trägt).
    ersatz: dict[int, list[list[str]]] = field(default_factory=dict)
    #: inv_id → Ladezähler der Wallbox-Achse (Basis des Anteils) für die Geräte mit abgeleitetem Kanal.
    abgeleitet: dict[int, tuple[str, ...]] = field(default_factory=dict)
    #: Teil 2s (H59 = B): Geräte, deren abgeleiteter Anteil im Zeitraum nicht verlangt wird — ein Auswahl-Feld des E-Autos ist
    #: dort gelöscht (``BewusstLeer.geloescht``); fehlt der Kanal, zählt die Ladung ohne PV/Netz-Aufteilung (H-2 bleibt).
    ohne_aufteilung: frozenset = frozenset()

    def keys(self) -> set[str]:
        out = {f"inv:{i}:{f}" for i, fs in self.direkt.items() for f in fs}
        out |= {f"inv:{i}:{f}" for i, gs in self.ersatz.items() for g in gs for f in g}
        out |= {abgeleitet_key(i) for i in self.abgeleitet}
        out |= {k for ks in self.abgeleitet.values() for k in ks}
        return out

    @property
    def leer(self) -> bool:
        return not (self.direkt or self.ersatz)


@dataclass
class _Stamm:
    anlage: Any
    invs: list
    hat_feld: Any
    _auswahl: dict = field(default_factory=dict)

    async def auswahl(self, db, tag: date):
        if tag not in self._auswahl:
            self._auswahl[tag] = await lade_auswahl(db, self.anlage, self.invs, tag, self.hat_feld)
        return self._auswahl[tag]


async def _stamm(db: AsyncSession, anlage_id: int) -> _Stamm:
    """Stammdaten samt Verfügbarkeit; im Lade-Kontext einer Anfrage einmal (samt Ladeauswahl je Tag)."""
    from backend.models.anlage import Anlage
    from backend.models.investition import Investition
    from backend.services.kanal.lade_kontext import gemerkt

    async def _laden() -> _Stamm:
        anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
        invs = list((await db.execute(select(Investition).where(Investition.anlage_id == anlage_id))).scalars().all())
        return _Stamm(anlage, invs, await verfuegbarkeit(db, anlage))

    return await gemerkt(db, ("geraete_stamm", anlage_id), _laden)


def _emob_felder(inv, hat_feld) -> list[str]:
    """Die Felder eines E-Mob-Geräts, die die Gruppe verlangt: jedes Zählerfeld mit Zähler, für das der Katalog
    einen Kanal führt (``katalog.zaehler_art``). #110: ``e-auto/v2h_entladung_kwh`` ist ein Zählerfeld des Tages,
    hat aber die Katalog-Klasse ``AUSNAHME_TAGESGROESSE`` (kein Kanal) — die Gruppe verlangt es deshalb nicht, ihre
    Deckung und ihre Zeilen bleiben wie vor #110 (Konzept §2.6: der Monat bleibt)."""
    from backend.services.kanal.katalog import zaehler_art
    from backend.services.snapshot.keys import KUMULATIVE_ZAEHLER_FELDER

    return [f for f in KUMULATIVE_ZAEHLER_FELDER.get(inv.typ, ())
            if hat_feld(inv, f) and zaehler_art(f"inv:{inv.id}:{f}", inv.typ) is not None]


def _sonstiges_gruppe(inv, hat_feld) -> list[str]:
    from backend.core.field_definitions import SONSTIGES_KATEGORIE_UNGEPFLEGT, sonstiges_feld_reihenfolge
    from backend.services.snapshot.keys import _categorize_counter

    params = inv.parameter if isinstance(getattr(inv, "parameter", None), dict) else {}
    kategorie = params.get("kategorie", SONSTIGES_KATEGORIE_UNGEPFLEGT)
    return [f for f in sonstiges_feld_reihenfolge(kategorie)
            if hat_feld(inv, f) and _categorize_counter(f, "sonstiges", params) != "erzeugung_sonstiges"]


async def _bedarf(db, stamm: _Stamm, aktiv, stichtag: date,
                  fenster: Optional[tuple[int, int]] = None, *, monat: bool = False) -> tuple[_Bedarf, _Bedarf]:
    """Der Bedarf beider Gruppen. ``fenster`` (``[von, bis)`` des Zeitraums): ein dort bewusst leeres Feld (vor dem
    Zeitraum verworfen, ``bilanz_adapter.BewusstLeer``, HA-Bauform S4 E-S4-3, S4-R-V4) ist nicht benötigt. ``monat``
    (Abschnitt 2q, H50 = A): ein Feld, das den ganzen Monat nach seiner eigenen Grenze auf «Keine» steht, gilt dort als
    «ohne Sensor» (``feld_bis_grenze.ohne_sensor_im_zeitraum``) und ist nicht benötigt; Teil 2s (Q1): neben einer messenden
    Wallbox schon im Monat seines Wechsels auf «Keine» (``_ohne_sensor``)."""
    from backend.services.kanal.bilanz_adapter import bewusst_leer

    from backend.services.kanal.bilanz_adapter import geloeschte_eauto_felder
    from backend.services.kanal.fenster import tagesfenster

    leer = await bewusst_leer(db, stamm.anlage.id)
    ohne = await _ohne_sensor(db, stamm, fenster, aktiv) if monat and fenster is not None else frozenset()
    if fenster is not None and fenster == tagesfenster(stichtag):     # N10: am Tag leere Regel-Felder (Tagesgrenze)
        ohne = ohne | await geloeschte_eauto_felder(db, stamm.anlage.id, stichtag)

    def _da(inv_id, f) -> bool:
        return fenster is None or (not leer.leer(f"inv:{inv_id}:{f}", *fenster) and f"inv:{inv_id}:{f}" not in ohne)

    emob, sonst = _Bedarf(), _Bedarf()
    for inv in stamm.invs:
        if not aktiv(inv):
            continue
        if inv.typ in EMOB_TYPEN:
            felder = [f for f in _emob_felder(inv, stamm.hat_feld) if _da(inv.id, f)]
            if felder:
                emob.direkt[inv.id] = felder
        elif inv.typ == "sonstiges":
            gruppe = [f for f in _sonstiges_gruppe(inv, stamm.hat_feld) if _da(inv.id, f)]
            if gruppe:
                sonst.ersatz[inv.id] = [gruppe]
    if emob.direkt:
        a = await stamm.auswahl(db, stichtag)
        emob.abgeleitet = {i: a.ladung[i] for i in a.abzuleiten if i in emob.direkt}
        if fenster is not None and emob.abgeleitet:
            from backend.services.kanal.bilanz_adapter import _verworfene_schluessel

            verworfene = await _verworfene_schluessel(db, stamm.anlage.id)
            if verworfene:
                emob.ohne_aufteilung = _mit_geloeschtem_feld(stamm, leer, emob.abgeleitet, fenster, verworfene)
            if await _regel_lage(db, stamm, leer, fenster):
                emob.ohne_aufteilung = frozenset(emob.ohne_aufteilung | set(emob.abgeleitet))
    return emob, sonst


async def _regel_lage(db, stamm: "_Stamm", leer, fenster: tuple[int, int]) -> bool:
    """**Nachtrag N10 (Konzept §3 Nr. 3):** liegt im Zeitraum ein Regel-Feld der Anlage vor dem bestätigten Beginn seiner Quelle
    oder beginnt sie darin (``bilanz_adapter.REGEL_FELDER``)? Dann zählt dort, was vor dem Beginn galt — der abgeleitete
    PV-Anteil wird verlangt, wo es ihn gibt (``ohne_aufteilung``); fehlt er (H-2: kein abgeschlossener Monat wird gedeckt; ein
    Gerät, das erst vor dem Beginn in die Auswahl kommt), zählt die Ladung ohne Aufteilung, und der Tag bleibt ein Kanal-Tag.
    Zeiträume ohne solche Lage wählen wie bisher."""
    from backend.services.kanal.bilanz_adapter import _regel_schluessel

    von, bis = fenster
    inv = {str(i.id): i for i in stamm.invs}

    def _zugeordnet(k: str) -> bool:        # nur ein Feld mit Zähler (``hat_feld``): ein bloßer Stempel ohne Wert zählt nicht
        _x, i, f = k.split(":")
        return i in inv and stamm.hat_feld(inv[i], f)
    return any(_zugeordnet(k) and (leer.vor_beginn(k, von, bis) or von < (leer.beginn.get(k) or von) < bis)
               for k in await _regel_schluessel(db, stamm.anlage.id))


def _mit_geloeschtem_feld(stamm: _Stamm, leer, inv_ids, fenster: tuple[int, int], verworfene: frozenset) -> frozenset:
    """Die E-Autos unter ``inv_ids``, von denen ein Auswahl-Feld in ``fenster`` gelöscht ist (Teil 2s, H59 = B)."""
    from backend.services.snapshot.feld_bis_grenze import EAUTO_AUSWAHL_FELDER

    typ = {i.id: i.typ for i in stamm.invs}
    return frozenset(i for i in inv_ids if typ.get(i) == "e-auto"
                     and any(leer.geloescht(f"inv:{i}:{f}", *fenster, verworfene) for f in EAUTO_AUSWAHL_FELDER))


# ── Teil 2s (Q1): der Monat eines Wechsels auf «Keine» ist die Summe seiner Tage ──


def _wallbox_misst(stamm: _Stamm, grenzen_je_key: dict, leer, aktiv, fenster: tuple[int, int]) -> bool:
    """Misst im Zeitraum eine private Wallbox in Betrieb die Ladung — ihr Ladezähler ist im Zeitraum nicht bewusst leer und
    steht nicht den ganzen Zeitraum in der Regel-Null?"""
    from backend.core.investition_parameter import ist_dienstlich
    from backend.services.snapshot.feld_bis_grenze import ganz_in_regel_null

    for inv in stamm.invs:
        if inv.typ != "wallbox" or ist_dienstlich(inv) or not aktiv(inv) or not stamm.hat_feld(inv, "ladung_kwh"):
            continue
        key = f"inv:{inv.id}:ladung_kwh"
        if not leer.leer(key, *fenster) and not ganz_in_regel_null(grenzen_je_key.get(key), *fenster):
            return True
    return False


async def _ohne_sensor(db, stamm: _Stamm, fenster: tuple[int, int], aktiv) -> frozenset[str]:
    """Die E-Auto-Felder, die im Monatsfenster als «ohne Sensor» gelten (``feld_bis_grenze.ohne_sensor_im_zeitraum``): ganz
    nach ihrer Grenze (H50) — und, wenn im Monat eine private Wallbox misst, schon im Monat ihres Wechsels auf «Keine»
    (Teil 2s, Q1): die Tage zählen dort die Wallbox bzw. das Auto in seinen Stunden, und der Monat ist ihre Summe; das Auto
    bekommt den Rest der Wallbox (``_monat_aus_tagen``). Ohne Zeile «Keine» leer (bitgleich)."""
    from backend.services.kanal.bilanz_adapter import bewusst_leer
    from backend.services.snapshot import feld_bis_grenze as fbg

    g = await fbg.grenzen(db, stamm.anlage.id)
    if not g:
        return frozenset()
    misst = _wallbox_misst(stamm, g, await bewusst_leer(db, stamm.anlage.id), aktiv, fenster)
    return fbg.ohne_sensor_im_zeitraum(g, fenster, {str(i.id): i.typ for i in stamm.invs}, teilweise=misst)


async def ohne_sensor_im_monat(db, anlage_id: int, fenster: tuple[int, int], jahr: int, monat: int) -> frozenset[str]:
    """``_ohne_sensor`` für den Kalendermonat ``jahr``/``monat`` — der Leser der Felder auf «Keine» in *Cockpit → Monat*
    (``aktueller_monat/quellen_leser._keine_felder``) nimmt dieselbe Antwort wie die Gruppe."""
    from backend.services.snapshot.feld_bis_grenze import grenzen

    if not await grenzen(db, anlage_id):
        return frozenset()
    return await _ohne_sensor(db, await _stamm(db, anlage_id), fenster, lambda i: i.ist_aktiv_im_monat(jahr, monat))


def _monat_eines_wechsels(stamm: _Stamm, grenzen_je_key: dict, aktiv, fenster: tuple[int, int]) -> bool:
    """Geht im Fenster ein Feld eines E-Mob-Geräts in Betrieb auf «Keine» (oder endet seine Spanne) — trifft eine Spanne der
    Regel-Null das Fenster, ohne es ganz zu füllen?"""
    from backend.services.snapshot import feld_bis_grenze as fbg

    emob = {str(i.id) for i in stamm.invs if i.typ in EMOB_TYPEN and aktiv(i)}
    return any(key.split(":")[1] in emob and fbg.schneidet_regel_null(liste, *fenster)
               and not fbg.ganz_in_regel_null(liste, *fenster)
               for key, liste in grenzen_je_key.items() if key.startswith("inv:") and key.count(":") == 2)


async def monat_eines_wechsels(db, anlage_id: int, jahr: int, monat: int) -> bool:
    """Geht im Kalendermonat ein Feld eines E-Mob-Geräts auf «Keine» (``_monat_eines_wechsels``)? Dort nimmt der Monat die Tage
    (``_monat_aus_tagen``) — Leser: die Ladeblöcke des Monats (``monats_aus_tagen.emob_je_auto_monate``). Ohne Zeile «Keine»
    ``False`` ohne weitere Abfrage."""
    from backend.services.snapshot.feld_bis_grenze import grenzen

    g = await grenzen(db, anlage_id)
    stamm, aktiv, fenster = await _stamm(db, anlage_id), lambda i: i.ist_aktiv_im_monat(jahr, monat), \
        kalendermonatsfenster(jahr, monat)
    if g and _monat_eines_wechsels(stamm, g, aktiv, fenster):
        return True
    return await _beginn_im_fenster(db, stamm, aktiv, fenster)


async def _beginn_im_fenster(db, stamm: _Stamm, aktiv, fenster: tuple[int, int]) -> bool:
    """**Nachtrag N10 (Konzept §3 Nr. 4, Monat des Beginns):** beginnt im Fenster die Quelle eines Regel-Felds eines E-Mob-Geräts
    in Betrieb (bestätigter Beginn, ``bilanz_adapter.REGEL_FELDER``)? Dann nimmt der Monat die Tage wie im Monat eines Wechsels
    auf «Keine»: vor dem Beginn zählt, was vorher galt, danach die neue Quelle — der Monat ist ihre Summe."""
    from backend.services.kanal.bilanz_adapter import _regel_schluessel, bewusst_leer

    emob = {str(i.id) for i in stamm.invs if i.typ in EMOB_TYPEN and aktiv(i)}
    regel = [k for k in await _regel_schluessel(db, stamm.anlage.id) if k.split(":")[1] in emob]
    if not regel:
        return False
    beginn = (await bewusst_leer(db, stamm.anlage.id)).beginn
    von, bis = fenster
    return any(von < beginn[k] < bis for k in regel if k in beginn)


def _tage_des_fensters(fenster: tuple[int, int], jetzt: int) -> list[date]:
    """Die Kalendertage des Fensters, deren Tag schon begonnen hat (``soll_ende``)."""
    from backend.services.kanal.fenster import tagesfenster

    erster, letzter = datetime.fromtimestamp(fenster[0]).date(), datetime.fromtimestamp(fenster[1] - 1).date()
    se = soll_ende(jetzt)
    return [d for d in (erster + timedelta(days=n) for n in range((letzter - erster).days + 1))
            if tagesfenster(d)[0] < se]


_LADEFELDER = frozenset({"ladung_kwh", "ladung_pv_kwh", "ladung_netz_kwh"})


async def _summe_der_tagesgruppen(db, stamm: _Stamm, tage: list[date], jetzt: int):
    """Je Tag die Wahl der E-Mob-Gruppe wie im Tagespfad (``_bedarf`` des Tages, Lückentag-Regel) und die Σ ihrer Zeilen und
    ihres abgeleiteten Anteils — ``None``, sobald ein Tag mit Bedarf nicht aus den Kanälen kommt."""
    from backend.services.kanal.fenster import tagesfenster

    bedarfe = {d: (await _bedarf(db, stamm, lambda i, d=d: i.ist_aktiv_an(d), d, tagesfenster(d)))[0] for d in tage}
    keys = set().union(*(b.keys() for b in bedarfe.values()))
    mengen = [k for k in (await kanaele_laden(db, stamm.anlage.id, keys)).values() if k.art == ART_SUM]
    grenzen = [tagesfenster(d)[0] for d in tage] + [tagesfenster(tage[-1])[1]]
    je = await reihe_stapel(db, mengen, grenzen, jetzt=jetzt) if mengen else {}
    zeilen: dict[int, dict[str, float]] = {}
    pv = ladung = 0.0
    je_inv: dict[int, tuple[float, float]] = {}
    gesamt_tage: dict[int, tuple[float, float]] = {}
    for n, d in enumerate(tage):
        if bedarfe[d].leer:
            continue
        g = waehle_gruppe(bedarfe[d], {k: lst[n] for k, lst in je.items()}, lueckentag=True)
        if not g.kanal:
            return None
        for inv_id, zeile in g.zeilen.items():
            for f, v in zeile.items():
                zeilen.setdefault(inv_id, {})[f] = zeilen.get(inv_id, {}).get(f, 0.0) + v
            if "ladung_kwh" in zeile and not {"ladung_pv_kwh", "ladung_netz_kwh"} & set(zeile):    # N11: Tag ohne Aufteilung
                alt = gesamt_tage.get(inv_id, (0.0, 0.0))
                gesamt_tage[inv_id] = (alt[0] + g.abgeleitet_je_inv.get(inv_id, (0.0, 0.0))[0], alt[1] + zeile["ladung_kwh"])
        pv += g.abgeleitet_pv_kwh
        ladung += g.abgeleitet_ladung_kwh
        for inv_id, (p, lad) in g.abgeleitet_je_inv.items():
            # N11 (H-N11-2): nur Tage, an denen das Gerät mit einem Ladefeld zählte — ein Tag mit der Schätzung aus dem
            # Fahrverbrauch kommt im Monat nicht in eine gemessene Aufteilung (N-555 Regel 1); er bleibt in der Quote der Gruppe.
            if not _LADEFELDER & set(g.zeilen.get(inv_id, ())):
                continue
            alt = je_inv.get(inv_id, (0.0, 0.0))
            je_inv[inv_id] = (alt[0] + p, alt[1] + lad)
    return zeilen, pv, ladung, keys, je_inv, gesamt_tage


async def _netz_ab_dem_beginn(db, stamm: _Stamm, fenster: tuple[int, int], zeilen: dict, pv: float, ladung: float,
                              je_inv: dict, gesamt_tage: dict) -> tuple[float, float]:
    """**Nachtrag N11 (Fund 1, Entscheid Master H-N11-1):** beginnt die Quelle von «Heim: Netz» eines E-Autos im Fenster, wählt
    die eine Funktion für den Monat «Heim: PV/Netz» (N-555) — diese Quelle deckt den Monat nicht. Der Monat ist dann die Summe
    der Tage: die Tage, an denen das Auto ohne Aufteilung zählte («Ladung gesamt», ``gesamt_tage``; ein Tag mit der Schätzung
    aus dem Fahrverbrauch nicht — sie zählt im Monat nur ohne Heimlade-Wert, N-555 Regel 1, H-N11-2), kommen in seine Aufteilung — ihr abgeleiteter PV-Teil nach «Heim: PV», der Rest nach «Heim: Netz» (ohne Ableitung ganz
    Netz, wie die eine Funktion «Ladung gesamt» ohne Anteil teilt). Deckt «Heim: Netz» den Monat, gibt es keinen solchen Tag. Die Zeilen der
    Werkzeuge pro Feld (Vorschlag, «Aus HA laden») lesen das Kanal-Δ (``wahl.ergebnisse``), nicht diese Zeilen.
    Gibt ``(pv, ladung)`` der Ableitung ohne diese Autos zurück; ``je_inv`` verliert sie (kein zweites Mal in
    ``_mit_abgeleitetem_anteil``)."""
    from backend.services.kanal.bilanz_adapter import bewusst_leer

    if not gesamt_tage:
        return pv, ladung
    beginn = (await bewusst_leer(db, stamm.anlage.id)).beginn
    autos = {i.id for i in stamm.invs if i.typ == "e-auto"}
    for inv_id, (p, g) in gesamt_tage.items():
        z = zeilen.get(inv_id)
        b = beginn.get(f"inv:{inv_id}:ladung_netz_kwh")
        if inv_id not in autos or not z or "ladung_netz_kwh" not in z or b is None or not fenster[0] < b < fenster[1]:
            continue
        z["ladung_pv_kwh"] = z.get("ladung_pv_kwh", 0.0) + p
        z["ladung_netz_kwh"] += g - p
        p_abg, lad_abg = je_inv.pop(inv_id, (0.0, 0.0))
        pv, ladung = pv - p_abg, ladung - lad_abg
    return pv, ladung


def _mit_abgeleitetem_anteil(zeilen: dict, pv: float, ladung: float, je_inv: dict) -> tuple[float, float]:
    """**Nachtrag N10 (Monat des Beginns von «Heim: PV/Netz»):** ein Gerät, das im Monat an einem Teil der Tage den
    abgeleiteten Anteil trägt und an den übrigen eine gemessene Aufteilung, trägt im Monat die Summe beider: der abgeleitete
    PV-Teil kommt in seine Zeile «Heim: PV», der Rest seiner Ladung dieser Tage in «Heim: Netz» — je nur, wo die Zeile da ist
    (die gemessene Aufteilung des Monats). Gibt ``(pv, ladung)`` der Ableitung ohne diese Geräte zurück."""
    for inv_id, (p, lad) in je_inv.items():
        z = zeilen.get(inv_id)
        if not z or not ({"ladung_pv_kwh", "ladung_netz_kwh"} & set(z)):
            continue
        if "ladung_pv_kwh" in z:
            z["ladung_pv_kwh"] += p
        if "ladung_netz_kwh" in z:
            z["ladung_netz_kwh"] += lad - p
        pv, ladung = pv - p, ladung - lad
    return pv, ladung


async def _eauto_in_den_stunden_der_wallbox(db, stamm: _Stamm, tage: list[date], jetzt: int) -> float:
    """Σ der Tageswerte ``eauto_<id>`` der privaten E-Autos — ihre Ladung in den Stunden, in denen die Wallbox steht und das
    Auto in der Kategorie zählt (``stunden_leser.geraete_tageswerte``, ``feld_bis_grenze.zaehlt_das_eauto``)."""
    from backend.core.investition_parameter import ist_dienstlich
    from backend.services.kanal.stunden_leser import GRUPPE_EMOB, geraete_tageswerte

    privat = {f"eauto_{i.id}" for i in stamm.invs if i.typ == "e-auto" and not ist_dienstlich(i)}
    werte = await geraete_tageswerte(db, stamm.anlage.id, tage, gruppe=GRUPPE_EMOB, jetzt=jetzt)
    return sum(v for w in werte.values() for k, v in w.items() if k in privat)


def _wallbox_der_gruppe(stamm: _Stamm, zeilen: dict, grenzen_je_key: dict, fenster: tuple[int, int]) -> Optional[int]:
    """Die private Wallbox mit Ladezeile, deren Ladezähler im Fenster auf «Keine» geht (die erste nach Kennung), sonst die
    erste private Wallbox mit Ladezeile."""
    from backend.core.investition_parameter import ist_dienstlich
    from backend.services.snapshot import feld_bis_grenze as fbg

    inv = {i.id: i for i in stamm.invs}
    wbs = [i for i in sorted(zeilen) if getattr(inv.get(i), "typ", None) == "wallbox" and not ist_dienstlich(inv[i])
           and "ladung_kwh" in zeilen[i]]
    return next((i for i in wbs if fbg.schneidet_regel_null(grenzen_je_key.get(f"inv:{i}:ladung_kwh"), *fenster)),
                wbs[0] if wbs else None)


async def _monat_aus_tagen(db, stamm: _Stamm, fenster: tuple[int, int], jetzt: int, aktiv,
                           ergebnisse: dict[str, Zeitraum]) -> Optional["GruppeZeitraum"]:
    """**Teil 2s (Q1, Gernots Prämisse 24.11.2026: der Monat ist die Summe der Tage):** im Monat, in dem ein Feld eines
    E-Mob-Geräts auf «Keine» geht (``_monat_eines_wechsels``) — und seit Nachtrag N10 im Monat, in dem die Quelle eines
    Regel-Felds beginnt (``_beginn_im_fenster``) —, nimmt die E-Mob-Gruppe die Tage — EIN Rechenweg:

    * je Tag die Wahl und die Zeilen wie im Tagespfad (``_summe_der_tagesgruppen``); deckt ein Tag mit Bedarf nicht, bleibt
      der Monat bei seiner eigenen Wahl (``None``);
    * die E-Autos, die im Monat als «ohne Sensor» gelten (``_ohne_sensor``), tragen keine eigene Zeile — sie bekommen den Rest;
    * die Wallbox-Zeile trägt dazu die Ladung der Autos in den Stunden, in denen die Wallbox steht bzw. noch nicht zählt
      (``_eauto_in_den_stunden_der_wallbox``) — Wallbox = Σ Tage der Gruppe; die eine Funktion
      (``entscheide_emob_heimladung``) teilt den Monat wie sonst (eigene Messung, Rest), der PV-Anteil ist der der Tage.

    Ohne solchen Wechsel ``None`` (bitgleich)."""
    from backend.services.snapshot.feld_bis_grenze import grenzen

    g = await grenzen(db, stamm.anlage.id)
    if not (g and _monat_eines_wechsels(stamm, g, aktiv, fenster)) and not await _beginn_im_fenster(db, stamm, aktiv, fenster):
        return None
    tage = _tage_des_fensters(fenster, jetzt)
    summe = await _summe_der_tagesgruppen(db, stamm, tage, jetzt) if tage else None
    if summe is None:
        return None
    zeilen, pv, ladung, keys, je_inv, gesamt_tage = summe
    pv, ladung = await _netz_ab_dem_beginn(db, stamm, fenster, zeilen, pv, ladung, je_inv, gesamt_tage)
    pv, ladung = _mit_abgeleitetem_anteil(zeilen, pv, ladung, je_inv)
    ohne = await _ohne_sensor(db, stamm, fenster, aktiv)
    zeilen = {i: z for i, z in ((i, {f: v for f, v in z.items() if f"inv:{i}:{f}" not in ohne})
                                for i, z in zeilen.items()) if z}
    wb = _wallbox_der_gruppe(stamm, zeilen, g, fenster)
    if wb is not None:
        zeilen[wb]["ladung_kwh"] += await _eauto_in_den_stunden_der_wallbox(db, stamm, tage, jetzt)
    vorhanden = {k: z for k, z in ergebnisse.items() if k in keys}
    return GruppeZeitraum(Quellenwahl(QUELLE_KANAL, {}, vorhanden), zeilen, abgeleitet_pv_kwh=pv,
                          abgeleitet_ladung_kwh=ladung)


# ── Wahl je Gruppe (rein) ───────────────────────────────────────────────────


def gedeckt_delta(z: Optional[Zeitraum], lueckentag: bool) -> Optional[float]:
    """Das Δ eines Kanals, der den Zeitraum deckt und darin eine Zeile führt — sonst ``None``. Die Regel steht EINMAL, in
    der Bilanz (``bilanz_leser.gedeckt_mit_wert``): voll gedeckt, oder an einem beendeten Tag (``lueckentag``) ein Rand in
    einer Spanne > Tag mit ``teil_delta`` (die Menge der Lücke steht an der ersten Stunde danach), oder an einem
    abgeschlossenen Tag oder Monat eine Lücke, die bis heute andauert (``endet_vor_bis``, ``teil_delta`` bis zur letzten
    Zeile — wie HA, 19.12.2026). Ein Tag ganz in der Lücke hat keinen Wert (HP-1, docs/HA-PARITAET.md), bleibt aber
    gedeckt (``ist_gedeckt``). Fund-Päckchen E (N-818): die
    Gerätegruppen (E-Mobilität, Sonstiges, Wärmepumpe) wählen ihren Tag mit derselben Regel."""
    return gedeckt_mit_wert(z, lueckentag)[1]


def ist_gedeckt(z: Optional[Zeitraum], lueckentag: bool) -> bool:
    """Deckt der Kanal den Zeitraum (die Wahl ``kanal``)? — auch ohne Zeile darin (HP-1: dann ohne Wert)."""
    return gedeckt_mit_wert(z, lueckentag)[0]


def waehle_gruppe(bedarf: _Bedarf, ergebnisse: dict[str, Zeitraum], *, lueckentag: bool = False) -> GruppeZeitraum:
    """Die Wahl einer Gruppe in EINEM Zeitraum und bei ``kanal`` die Zeilen. Reine Funktion. ``lueckentag``: der Zeitraum
    ist ein Tag — die Lückentag-Regel der Bilanz gilt (``gedeckt_delta``); Monate wählen ohne sie (wie ``monate_bilanz``)."""
    if bedarf.leer:
        return GruppeZeitraum(Quellenwahl(QUELLE_BESTAND, {"": GRUND_KEINE_EINGAENGE}, {}))
    gruende: dict[str, str] = {}

    def _delta(key: str) -> Optional[float]:
        return gedeckt_delta(ergebnisse.get(key), lueckentag)

    def _gedeckt(key: str) -> bool:
        return ist_gedeckt(ergebnisse.get(key), lueckentag)

    def _grund(key: str) -> None:
        z = ergebnisse.get(key)
        gruende[key] = GRUND_KEIN_KANAL if z is None else (z.grund or "nicht_voll")

    # HP-1 (docs/HA-PARITAET.md): ein gedeckter Kanal ohne Zeile hält die Wahl ``kanal``, sein Feld bleibt ohne Wert
    # (es fehlt in ``zeilen``) — kein Rückfall auf den Bestand, kein Füllen aus einem anderen Feld der Ersatzgruppe.
    zeilen: dict[int, dict[str, float]] = {}
    ohne_wert: set[str] = set()

    def _nimm(inv_id: int, f: str) -> None:
        if (d := _delta(f"inv:{inv_id}:{f}")) is not None:
            zeilen.setdefault(inv_id, {})[f] = d
        else:
            ohne_wert.add(f"inv:{inv_id}:{f}")

    for inv_id, felder in bedarf.direkt.items():
        for f in felder:
            if _gedeckt(f"inv:{inv_id}:{f}"):
                _nimm(inv_id, f)
            else:
                _grund(f"inv:{inv_id}:{f}")
    for inv_id, gruppen in bedarf.ersatz.items():
        for gruppe in gruppen:
            gewaehlt = next((f for f in gruppe if _gedeckt(f"inv:{inv_id}:{f}")), None)
            if gewaehlt is None:
                _grund(f"inv:{inv_id}:{gruppe[0]}")
            else:
                _nimm(inv_id, gewaehlt)
    pv = ladung = 0.0
    je_inv: dict[int, tuple[float, float]] = {}
    for inv_id, ladekeys in bedarf.abgeleitet.items():
        ak = abgeleitet_key(inv_id)
        if not _gedeckt(ak):
            if inv_id not in bedarf.ohne_aufteilung:      # Teil 2s (H59 = B): in gelöschter Zeit ohne Aufteilung
                _grund(ak)
            continue
        if not all(_gedeckt(k) for k in ladekeys):
            for k in ladekeys:
                if not _gedeckt(k):
                    _grund(k)
            continue
        if _delta(ak) is None or any(_delta(k) is None for k in ladekeys):
            continue                                      # HP-1: ohne Zeile kein Anteil
        pv += _delta(ak)
        ladung += sum(_delta(k) for k in ladekeys)
        je_inv[inv_id] = (_delta(ak), sum(_delta(k) for k in ladekeys))
    vorhanden = {k: ergebnisse[k] for k in bedarf.keys() if k in ergebnisse}
    if gruende:
        return GruppeZeitraum(Quellenwahl(QUELLE_BESTAND, gruende, vorhanden))
    return GruppeZeitraum(Quellenwahl(QUELLE_KANAL, {}, vorhanden), zeilen, abgeleitet_pv_kwh=pv,
                          abgeleitet_ladung_kwh=ladung, abgeleitet_je_inv=je_inv, ohne_wert=frozenset(ohne_wert))


# ── Zeiträume ───────────────────────────────────────────────────────────────


def uhr() -> int:
    """Die Uhr des Lesers (Unix-Sekunden) — EINE Stelle (die Matrizen stellen sie wie ``bilanz_leser.uhr``)."""
    from backend.services.kanal import bilanz_leser

    return bilanz_leser.uhr()


def _letzter_tag(jahr: int, monat: int) -> date:
    return (date(jahr + 1, 1, 1) if monat == 12 else date(jahr, monat + 1, 1)) - timedelta(days=1)


async def _je_zeitraum(
    db: AsyncSession, stamm: _Stamm, fenster: dict[MonatsSchluessel, tuple[int, int]], jetzt: int,
) -> dict[MonatsSchluessel, GeraeteZeitraum]:
    """Je Monat (mit seinem Fenster) die Wahl beider Gruppen — EINE Lese-Anweisung für alle Monate (die Ränder). Im
    Lade-Kontext einer Anfrage einmal je Fenstersatz (HA-Bauform E4f)."""
    from backend.services.kanal.lade_kontext import gemerkt

    if not fenster:
        return {}
    schluessel = ("geraete_je_zeitraum", stamm.anlage.id, tuple(sorted(fenster.items())), jetzt)
    return dict(await gemerkt(db, schluessel, lambda: _je_zeitraum_rechnen(db, stamm, fenster, jetzt)))


async def _je_zeitraum_rechnen(
    db: AsyncSession, stamm: _Stamm, fenster: dict[MonatsSchluessel, tuple[int, int]], jetzt: int,
) -> dict[MonatsSchluessel, GeraeteZeitraum]:
    bedarf = {m: await _bedarf(db, stamm, lambda i, m=m: i.ist_aktiv_im_monat(*m), _letzter_tag(*m), fenster[m], monat=True)
              for m in fenster}
    keys = {k for e, s in bedarf.values() for k in e.keys() | s.keys()}
    if not keys:
        return {}
    kanaele = await kanaele_laden(db, stamm.anlage.id, keys)
    mengen = [k for k in kanaele.values() if k.art == ART_SUM]
    grenzen = sorted({g for f in fenster.values() for g in f})
    pos = {g: j for j, g in enumerate(grenzen)}
    je = await reihe_stapel(db, mengen, grenzen, jetzt=jetzt) if mengen and len(grenzen) >= 2 else {}
    out: dict[MonatsSchluessel, GeraeteZeitraum] = {}
    for m, (von, bis) in fenster.items():
        e_bedarf, s_bedarf = bedarf[m]
        if e_bedarf.leer and s_bedarf.leer:
            continue
        if pos[bis] != pos[von] + 1:          # das Fenster ist kein einzelnes Intervall der Grenzen
            continue
        ergebnisse = {k: lst[pos[von]] for k, lst in je.items()}
        emob = (await _monat_aus_tagen(db, stamm, (von, bis), jetzt, lambda i, m=m: i.ist_aktiv_im_monat(*m), ergebnisse)
                or waehle_gruppe(e_bedarf, ergebnisse))
        out[m] = GeraeteZeitraum(emob, waehle_gruppe(s_bedarf, ergebnisse))
    return out


async def geraete_monate(
    db: AsyncSession, anlage_id: int, *, von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, GeraeteZeitraum]:
    """Je Monat (``fenster.monatsfenster``, die Grenze der Monats-Fakten) mit fälliger Stunde die Wahl beider Gruppen.
    Offenes ``von``: ab dem ersten Kanal-Stand der Anlage; offenes ``bis``: bis zum laufenden Monat."""
    from backend.services.kanal.bilanz_leser import _erster_kanal_monat

    jetzt = uhr() if jetzt is None else int(jetzt)
    if von is None:
        von = await _erster_kanal_monat(db, anlage_id)
        if von is None:
            return {}
    if bis is None:
        d = datetime.fromtimestamp(jetzt).date()
        bis = (d.year, d.month)
    liste = monate(von, bis)
    if not liste:
        return {}
    grenzen = monatsgrenzen(von, bis)
    se = soll_ende(jetzt)
    fenster = {m: (grenzen[i], grenzen[i + 1]) for i, m in enumerate(liste) if grenzen[i] < se}
    stamm = await _stamm(db, anlage_id)
    return await _je_zeitraum(db, stamm, fenster, jetzt)


async def geraete_kalendermonate(
    db: AsyncSession, anlage_id: int, monate_liste: Sequence[MonatsSchluessel], *, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, GeraeteZeitraum]:
    """Dasselbe über den Kalendermonat (``fenster.kalendermonatsfenster``) — der Zeitraum von Cockpit → Monat."""
    jetzt = uhr() if jetzt is None else int(jetzt)
    se = soll_ende(jetzt)
    fenster = {m: kalendermonatsfenster(*m) for m in set(monate_liste)}
    fenster = {m: f for m, f in fenster.items() if f[0] < se}
    if not fenster:
        return {}
    stamm = await _stamm(db, anlage_id)
    return await _je_zeitraum(db, stamm, fenster, jetzt)


async def geraete_sensorwerte_kalendermonate(
    db: AsyncSession, anlage_id: int, monate_liste: Sequence[MonatsSchluessel], *, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, dict[str, Any]]:
    """HA-Bauform E4f (Auftrag Punkt 2, E4c H-5): die Kalendermonats-Schreibwege für E-Mob und Sonstiges.

    Je Kalendermonat und Gruppe (E-Mob · Sonstiges) DIESELBE Quellenwahl wie ``geraete_kalendermonate`` (Cockpit →
    Monat, E4c): deckt eine Gruppe den Kalendermonat aus den Kanälen — die E-Mob-Gruppe nur samt dem abgeleiteten
    PV-Anteil der Geräte, die ihn brauchen —, wird für jedes Feld ihrer Zeilen (E-Mob: jedes Zählerfeld; Sonstiges: je
    Ersatzgruppe das gewählte, W2-R4) der HA-Sensor des Feldes (``sensor_mapping``, Strategie ``sensor``) als
    ``{HA-Entity: SensorMonatswert}`` aus dem Kanal-Δ genannt — ohne Deckel, ohne Rücksprung-Verwurf, wie die
    Bilanz-Gruppe (``bilanz_leser.kanal_kalendermonate``, B-2). Eine Gruppe ohne volle Deckung fehlt (dort bleibt der
    HA-Leser, Lesart 1).

    ⚠ Der abgeleitete PV-Anteil selbst ist kein Sensor und wird hier NICHT als Wert genannt: die Monats-Fakten wenden
    ihn zur Lesezeit auch auf gespeicherte Monate an (E4c, N-631 „eine Aufteilung mit und ohne Abschluss").
    """
    from backend.services.ha_statistics_service import SensorMonatswert

    if not monate_liste:
        return {}
    je = await geraete_kalendermonate(db, anlage_id, monate_liste, jetzt=jetzt)
    if not je:
        return {}
    from backend.models.anlage import Anlage

    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
    inv_map = ((anlage.sensor_mapping or {}).get("investitionen") or {})

    def _sensor(inv_id: int, feld: str) -> Optional[str]:
        cfg = (((inv_map.get(str(inv_id)) or {}).get("felder") or {}).get(feld)) or {}
        return cfg.get("sensor_id") if cfg.get("strategie") == "sensor" else None

    out: dict[MonatsSchluessel, dict[str, Any]] = {}
    for m, g in je.items():
        werte: dict[str, Any] = {}
        for gruppe in (g.emob, g.sonstiges):
            if not gruppe.kanal:
                continue
            for inv_id, zeile in gruppe.zeilen.items():
                for feld in zeile:
                    sid = _sensor(inv_id, feld)
                    z = gruppe.wahl.ergebnisse.get(f"inv:{inv_id}:{feld}")
                    if sid is None or z is None or z.delta is None:
                        continue
                    werte[sid] = SensorMonatswert(
                        sensor_id=sid, start_wert=round(z.wert_von, 3), end_wert=round(z.wert_bis, 3),
                        differenz=round(z.delta, 2), verworfen_kwh=0.0,
                        intervalle=max(1, round((z.gedeckt_bis - z.gedeckt_von) / 3600)),
                    )
        if werte:
            out[m] = werte
    return out


async def emob_quoten(
    db: AsyncSession, anlage_id: int, *, von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None,
) -> dict[MonatsSchluessel, Optional[float]]:
    """Je Monat, dessen E-Mob-Gruppe die Kanäle voll decken, der PV-Anteil der Heimladung (``None`` = keine Aussage).
    Monate ohne Deckung fehlen — dort gilt die Quote der Tagesebene (Lesart 1)."""
    return {m: g.emob.quote for m, g in (await geraete_monate(db, anlage_id, von=von, bis=bis)).items()
            if g.emob.kanal}


__all__ = [
    "GeraeteZeitraum", "GruppeZeitraum", "HERKUNFT_KANAL", "emob_quoten", "gedeckt_delta", "geraete_kalendermonate",
    "geraete_monate", "ist_gedeckt", "geraete_sensorwerte_kalendermonate",
    "herkunft_der_zeile", "uhr", "waehle_gruppe",
]
