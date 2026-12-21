"""Leser der Wärmepumpen-Gruppe aus Kanälen (HA-Bauform E4d, Bauplan §6 U4, §3b; Auftrag Punkt 2).

**Je Zeitraum EINE Quellenwahl für die WP-Gruppe, getrennt von der Bilanz-, E-Mob- und Sonstiges-Gruppe** (dieselbe
Regel wie ``geraete_leser.waehle_gruppe``): ``kanal`` nur, wenn JEDER benötigte Kanal den Zeitraum voll deckt; sonst
``bestand`` — der heutige Leser, Lesart 1 (Bauplan §3b; im Monat ohne Abschluss: der Modus-Split der Tagesebene,
``energie_profil/modus_split_monat.py``, und sonst nichts).

**Die WP-Gruppe** = je aktiver Wärmepumpe

* jedes Energiefeld mit Zähler (``KUMULATIVE_ZAEHLER_FELDER['waermepumpe']`` und ihre Innengerät-Felder,
  ``snapshot/keys.feld_hat_zaehler``: HA-Sensor oder MQTT) — Strom (Gesamt · Heizen · Warmwasser), Wärme (Gesamt ·
  Heizwärme · Warmwasser-Wärme), Betriebsart-Strom und -Nutzenergie (Kälte). Die Felder, die ein Abschluss in die
  Monatszeile schriebe. ⚠ **Die Wärme wird nicht nach dem Etikett geteilt** (Bauplan §8a, W1): ein Wärmezähler ohne
  Funktionstrennung bleibt ``waerme_kwh``;
* für ein Gerät mit Betriebsart-Mitschrift der abgeleitete Strom je Betriebsart (``modus_strom.py``):
  ``modus_strom_heizen_kwh`` · ``modus_strom_warmwasser_kwh`` · ``modus_strom_kuehlen_kwh`` und ``modus_abdeckung_h`` —
  genau die Felder, die der Monatsabschluss für die Aufteilung speichert (``MODUS_SPLIT_FELDER``). Lüften/Entfeuchten
  führt der Kanal, gelesen werden sie nicht (§5.4, D11). ⭐ **Bedarf-Regel (docs/HA-PARITAET.md §5, Lauf 14; vorher
  N-845 F8 nur für Geräte mit Betriebsart-Zähler):** der abgeleitete Kanal ist für kein Gerät Bedingung der Gruppenwahl —
  Bedingung sind nur die Felder mit Zähler. Deckt er den Zeitraum, steht er in der Zeile (ein Betriebsart-Zähler ersetzt
  dort nur seine Betriebsart, ``betriebsart_gemessen.modus_strom_zeile``); sonst zeigt das Gerät nur Gemessenes, und seine
  Aufteilung kommt, wo der Bestand sie holt (die Tagesebene). Ein Zeitraum ganz ohne Feld mit Zähler und ohne deckenden
  abgeleiteten Kanal bleibt beim Bestand. Ein Betriebsart-Zähler, der den ganzen Zeitraum nach seiner Grenze «Keine» mit «Bisherige Werte bleiben»
  steht (Regel-Null, ``kanal/regel_null.py``), gehört dort nicht in die Zeile (F5): seine gedachte 0 verdrängt nichts.

Ergebnis je Gerät eine Zeile ``{feld: Δ}`` in der Form einer Monatszeile — **keine Regel im Leser**: K3, D1, die
Betriebsart-Weiche, die Teilmengen-Invariante und die abgeleitete Heizwärme entscheiden die Monats-Fakten bzw. die
Faltung zur Lesezeit (P10), genau wie im abgeschlossenen Monat.

Fenster: Monat = ``fenster.monatsfenster`` (die Grenze der Monats-Fakten), Kalendermonat =
``fenster.kalendermonatsfenster`` (Cockpit → Monat). Aktiv-Filter je Zeitraum (``ist_aktiv_im_monat``, P10).

Schwesterdateien: ``modus_strom.py`` (der abgeleitete Kanal), ``geraete_leser.py`` (Vorbild, E-Mob und Sonstiges),
``bilanz_leser.py``, ``lesen.py``, ``quellenwahl.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.betriebsmodus import MODUS_ABDECKUNG_FELD, MODUS_STROM_FELD
from backend.models.kanal import ART_SUM
from backend.services.kanal.fenster import kalendermonatsfenster, monate, monatsgrenzen
from backend.services.kanal.lesen import GRUND_KEIN_KANAL, Zeitraum, kanaele_laden, reihe_stapel, soll_ende
from backend.services.kanal.quellenwahl import GRUND_KEINE_EINGAENGE, QUELLE_BESTAND, QUELLE_KANAL, Quellenwahl

MonatsSchluessel = tuple[int, int]

#: Typ der Gruppe.
WP_TYP = "waermepumpe"
#: Die abgeleiteten Felder, die eine Zeile trägt (Feldname der Monatszeile → Modus des Kanals).
ABGELEITETE_FELDER: dict[str, str] = {feld: modus for modus, feld in MODUS_STROM_FELD.items()}


@dataclass(frozen=True)
class WpZeitraum:
    """Die WP-Gruppe in einem Zeitraum: die Wahl und bei ``kanal`` die Zeilen je Gerät."""

    wahl: Quellenwahl
    #: inv_id → ``{feld: Δ}`` (ungerundet) — nur bei Wahl ``kanal``.
    zeilen: dict[int, dict[str, float]] = field(default_factory=dict)
    #: Geräte, deren Zeile den abgeleiteten Strom je Betriebsart trägt.
    abgeleitet: frozenset[int] = frozenset()

    @property
    def kanal(self) -> bool:
        return self.wahl.quelle == QUELLE_KANAL


@dataclass
class _Bedarf:
    #: inv_id → Felder mit Zähler (alle müssen decken).
    direkt: dict[int, list[str]] = field(default_factory=dict)
    #: Geräte mit abgeleitetem Strom je Betriebsart ohne Betriebsart-Zähler, der im Zeitraum zählt.
    abgeleitet: set[int] = field(default_factory=set)
    #: N-845 (F8): Geräte mit abgeleitetem Strom je Betriebsart **und** Betriebsart-Zähler. Seit Lauf 14
    #: (docs/HA-PARITAET.md §5) ist der abgeleitete Kanal beider Mengen keine Bedingung der Wahl (er steht in der Zeile,
    #: wenn er deckt).
    abgeleitet_wahlweise: set[int] = field(default_factory=set)

    def keys(self) -> set[str]:
        out = {f"inv:{i}:{f}" for i, fs in self.direkt.items() for f in fs}
        for i in self.abgeleitet | self.abgeleitet_wahlweise:
            out |= _abgeleitete_keys(i)
        return out

    @property
    def leer(self) -> bool:
        return not (self.direkt or self.abgeleitet or self.abgeleitet_wahlweise)


def _abgeleitete_keys(inv_id: int) -> set[str]:
    from backend.services.kanal.modus_strom import abdeckung_key, modus_strom_key

    return {modus_strom_key(inv_id, m) for m in ABGELEITETE_FELDER.values()} | {abdeckung_key(inv_id)}


def wp_felder(inv, inv_map: dict, hat_feld) -> list[str]:
    """Die Energiefelder einer Wärmepumpe mit Zähler — Registry-Felder und ihre Innengerät-Varianten."""
    from backend.core.field_definitions import basis_feld_key
    from backend.services.snapshot.keys import KUMULATIVE_ZAEHLER_FELDER

    basis = KUMULATIVE_ZAEHLER_FELDER.get(WP_TYP, ())
    zugeordnet = [f for f in ((inv_map.get(str(inv.id)) or {}).get("felder") or {})
                  if basis_feld_key(f) in basis and f not in basis]
    return [f for f in (*basis, *sorted(zugeordnet)) if hat_feld(inv, f)]


async def _bedarf(db: AsyncSession, stamm, aktiv, fenster: Optional[tuple[int, int]] = None) -> _Bedarf:
    """Der Bedarf der WP-Gruppe. ``fenster`` (``[von, bis)``): ein dort bewusst leeres Feld (vor dem Zeitraum verworfen,
    ``bilanz_adapter.BewusstLeer``, HA-Bauform S4 E-S4-3, S4-R-V4) ist nicht benötigt."""
    from backend.core.betriebsmodus import ist_betriebsart_strom_feld
    from backend.services.kanal.bilanz_adapter import bewusst_leer
    from backend.services.kanal.modus_strom import abzuleitende_geraete, hat_gemessene_betriebsart_zaehler

    leer = await bewusst_leer(db, stamm.anlage.id)
    b = _Bedarf()
    inv_map = ((stamm.anlage.sensor_mapping or {}).get("investitionen") or {})
    wps = [i for i in stamm.invs if i.typ == WP_TYP and aktiv(i)]
    if not wps:
        return b
    tag_leer = await _am_tag_leer(db, stamm.anlage.id, fenster)
    in_regel_null = await _betriebsart_in_regel_null(db, stamm.anlage.id, fenster)
    for inv in wps:
        felder = [f for f in wp_felder(inv, inv_map, stamm.hat_feld)
                  if fenster is None or (not leer.leer(f"inv:{inv.id}:{f}", *fenster)
                                         and f"inv:{inv.id}:{f}" not in tag_leer
                                         and not in_regel_null(f"inv:{inv.id}:{f}"))]
        if felder:
            b.direkt[inv.id] = felder
    if stamm.abzuleiten is None:
        stamm.abzuleiten = set(await abzuleitende_geraete(db, stamm.anlage, stamm.invs, stamm.hat_feld))
    for i in wps:
        if i.id not in stamm.abzuleiten:
            continue
        # N-845, F8: ein Gerät, dessen Betriebsart-Zähler im Zeitraum zählt (in ``direkt``: nicht vor seinem Beginn, nicht
        # ganz in der Regel-Null), steht in ``abgeleitet_wahlweise``; zählt der Zähler im Zeitraum nicht (vor dem Beginn,
        # nach «Keine» mit «bleiben»), ist das Gerät dort eines ohne Zähler. Bedingung der Wahl ist der abgeleitete Kanal
        # seit Lauf 14 für keines der beiden (docs/HA-PARITAET.md §5, ``waehle_wp``).
        zaehlt = (any(ist_betriebsart_strom_feld(f) for f in b.direkt.get(i.id, ())) if fenster is not None
                  else hat_gemessene_betriebsart_zaehler(i, inv_map, stamm.hat_feld))
        (b.abgeleitet_wahlweise if zaehlt else b.abgeleitet).add(i.id)
    return b


async def _betriebsart_in_regel_null(db: AsyncSession, anlage_id: int, fenster: Optional[tuple[int, int]]):
    """N-845 (F5): ``key -> bool`` — steht dieses Betriebsart-Strom-Feld den ganzen ``fenster`` nach seiner Grenze «Keine»
    mit «Bisherige Werte bleiben» (``feld_bis_grenze.ganz_in_regel_null``, wie die Wallbox in ``geraete_leser``)? Dann
    gehört es dort nicht in die Zeile: die gedachte 0 der Regel-Null ist keine Messung, die eine Betriebsart verdrängt."""
    from backend.core.betriebsmodus import ist_betriebsart_strom_feld
    from backend.services.snapshot.feld_bis_grenze import ganz_in_regel_null
    from backend.services.zuordnung_wechsel.zeitpunkt import lade_wechsel

    if fenster is None:
        return lambda _key: False
    wechsel = await lade_wechsel(db, anlage_id)
    return lambda key: (ist_betriebsart_strom_feld(key.split(":", 2)[2])
                        and ganz_in_regel_null(wechsel.get(key), *fenster))


async def _am_tag_leer(db: AsyncSession, anlage_id: int, fenster: Optional[tuple[int, int]]) -> frozenset:
    """Nachtrag N10: ist ``fenster`` ein Kalendertag, die Felder, die an ihm leer sind (``bilanz_adapter.
    geloeschte_eauto_felder``: am Tag des Beginns zählt der bisherige Wert, Tagesgrenze) — sonst keine."""
    from backend.services.kanal.bilanz_adapter import geloeschte_eauto_felder
    from backend.services.kanal.fenster import tagesfenster

    if fenster is None:
        return frozenset()
    tag = datetime.fromtimestamp(fenster[0]).date()
    return await geloeschte_eauto_felder(db, anlage_id, tag) if tagesfenster(tag) == tuple(fenster) else frozenset()


def waehle_wp(bedarf: _Bedarf, ergebnisse: dict[str, Zeitraum], *, lueckentag: bool = False) -> WpZeitraum:
    """Die Wahl der WP-Gruppe in EINEM Zeitraum und bei ``kanal`` die Zeilen. Reine Funktion. ``lueckentag``: der Zeitraum
    ist ein Tag — die Lückentag-Regel der Bilanz gilt (``geraete_leser.gedeckt_delta``, Fund-Päckchen E, N-818). HP-1
    (docs/HA-PARITAET.md): ein gedeckter Kanal ohne Zeile hält die Wahl ``kanal``, sein Feld bleibt ohne Wert.

    Bedingung der Wahl sind nur die Felder mit Zähler (``bedarf.direkt``); der abgeleitete Strom je Betriebsart ist es für
    kein Gerät (docs/HA-PARITAET.md §5, Lauf 14 — ``_abgeleitet_gedeckt``). Hat der Zeitraum kein Feld mit Zähler und
    deckt kein abgeleiteter Kanal, bleibt die Gruppe beim Bestand."""
    from backend.services.kanal.geraete_leser import gedeckt_delta, ist_gedeckt

    if bedarf.leer:
        return WpZeitraum(Quellenwahl(QUELLE_BESTAND, {"": GRUND_KEINE_EINGAENGE}, {}))
    gruende: dict[str, str] = {}
    zeilen: dict[int, dict[str, float]] = {}
    for inv_id, felder in bedarf.direkt.items():
        for f in felder:
            key = f"inv:{inv_id}:{f}"
            z = ergebnisse.get(key)
            if not ist_gedeckt(z, lueckentag):
                gruende[key] = _grund(z)
            elif (d := gedeckt_delta(z, lueckentag)) is not None:
                zeilen.setdefault(inv_id, {})[f] = d
    vorhanden = {k: ergebnisse[k] for k in bedarf.keys() if k in ergebnisse}
    if gruende:
        return WpZeitraum(Quellenwahl(QUELLE_BESTAND, gruende, vorhanden))
    gedeckt, offen = _abgeleitet_gedeckt(bedarf, ergebnisse, zeilen, lueckentag)
    if not bedarf.direkt and not gedeckt:
        # docs/HA-PARITAET.md §5 (Lauf 14): ohne ein Feld mit Zähler und ohne deckenden abgeleiteten Kanal hat die Gruppe im
        # Zeitraum keinen Eingang aus Kanälen — sie bleibt beim Bestand (wie ``bedarf.leer``), nie «kanal» mit leerer Zeile.
        return WpZeitraum(Quellenwahl(QUELLE_BESTAND, offen, vorhanden))
    return WpZeitraum(Quellenwahl(QUELLE_KANAL, {}, vorhanden), zeilen, gedeckt)


def _grund(z: Optional[Zeitraum]) -> str:
    return GRUND_KEIN_KANAL if z is None else (z.grund or "nicht_voll")


def _abgeleitet_gedeckt(bedarf: _Bedarf, ergebnisse: dict[str, Zeitraum], zeilen: dict[int, dict[str, float]],
                        lueckentag: bool) -> tuple[frozenset[int], dict[str, str]]:
    """docs/HA-PARITAET.md §5 (Lauf 14; vorher N-845 F8 nur für Geräte mit Betriebsart-Zähler): der abgeleitete Kanal ist
    für kein Gerät Bedingung der Wahl. Deckt er den Zeitraum ganz, kommen seine Felder in die Zeile (``zeilen``, an Ort und
    Stelle) und das Gerät in die Rückgabe; ein nicht deckender bleibt draußen und ist kein Grund der Wahl — das Gerät zeigt
    dort nur Gemessenes, seine Betriebsart-Aufteilung kommt, wo der Bestand sie heute holt (die Tagesebene,
    ``energie_profil/modus_split_monat.py``). HP-1: ein gedeckter Kanal ohne Zeile bringt kein Feld mit (ohne Wert), das
    Gerät bleibt gedeckt. Zweite Rückgabe: die Gründe der nicht deckenden Kanäle (nur für die Wahl ohne Feld mit Zähler)."""
    from backend.services.kanal.geraete_leser import gedeckt_delta, ist_gedeckt
    from backend.services.kanal.modus_strom import abdeckung_key, modus_strom_key

    gedeckt: set[int] = set()
    offen: dict[str, str] = {}
    for inv_id in sorted(bedarf.abgeleitet | bedarf.abgeleitet_wahlweise):
        felder = {**{feld: modus_strom_key(inv_id, modus) for feld, modus in ABGELEITETE_FELDER.items()},
                  MODUS_ABDECKUNG_FELD: abdeckung_key(inv_id)}
        fehlt = {key: _grund(ergebnisse.get(key)) for key in felder.values()
                 if not ist_gedeckt(ergebnisse.get(key), lueckentag)}
        if fehlt:
            offen.update(fehlt)
            continue
        werte = {feld: d for feld, key in felder.items() if (d := gedeckt_delta(ergebnisse.get(key), lueckentag))
                 is not None}
        if werte:
            zeilen.setdefault(inv_id, {}).update(werte)
        gedeckt.add(inv_id)
    return frozenset(gedeckt), offen


@dataclass
class _WpStamm:
    anlage: object
    invs: list
    hat_feld: object
    abzuleiten: Optional[set] = None


async def _stamm(db: AsyncSession, anlage_id: int) -> _WpStamm:
    from backend.services.kanal.geraete_leser import _stamm as _geraete_stamm

    s = await _geraete_stamm(db, anlage_id)
    return _WpStamm(s.anlage, s.invs, s.hat_feld)


async def _je_zeitraum(
    db: AsyncSession, stamm: _WpStamm, fenster: dict[MonatsSchluessel, tuple[int, int]], jetzt: int,
) -> dict[MonatsSchluessel, WpZeitraum]:
    """Je Monat (mit seinem Fenster) die Wahl der WP-Gruppe — EINE Lese-Anweisung für alle Monate (die Ränder). Im
    Lade-Kontext einer Anfrage einmal je Fenstersatz (HA-Bauform E4f)."""
    from backend.services.kanal.lade_kontext import gemerkt

    if not fenster:
        return {}
    schluessel = ("wp_je_zeitraum", stamm.anlage.id, tuple(sorted(fenster.items())), jetzt)
    return dict(await gemerkt(db, schluessel, lambda: _je_zeitraum_rechnen(db, stamm, fenster, jetzt)))


async def _je_zeitraum_rechnen(
    db: AsyncSession, stamm: _WpStamm, fenster: dict[MonatsSchluessel, tuple[int, int]], jetzt: int,
) -> dict[MonatsSchluessel, WpZeitraum]:
    bedarf = {m: await _bedarf(db, stamm, lambda i, m=m: i.ist_aktiv_im_monat(*m), fenster[m]) for m in fenster}
    keys = {k for b in bedarf.values() for k in b.keys()}
    if not keys:
        return {}
    kanaele = await kanaele_laden(db, stamm.anlage.id, keys)
    mengen = [k for k in kanaele.values() if k.art == ART_SUM]
    grenzen = sorted({g for f in fenster.values() for g in f})
    pos = {g: j for j, g in enumerate(grenzen)}
    je = await reihe_stapel(db, mengen, grenzen, jetzt=jetzt) if mengen and len(grenzen) >= 2 else {}
    out: dict[MonatsSchluessel, WpZeitraum] = {}
    for m, (von, bis) in fenster.items():
        if bedarf[m].leer or pos[bis] != pos[von] + 1:
            continue
        out[m] = waehle_wp(bedarf[m], {k: lst[pos[von]] for k, lst in je.items()})
    return out


def uhr() -> int:
    """Die Uhr des Lesers — EINE Stelle (``bilanz_leser.uhr``; die Matrizen stellen sie)."""
    from backend.services.kanal import bilanz_leser

    return bilanz_leser.uhr()


async def hat_wp_kanaele(db: AsyncSession, anlage_id: int) -> bool:
    """Hat die Anlage überhaupt einen Kanal einer Wärmepumpe? (billiger Vorfilter, ein Index-Schritt; im Lade-Kontext
    einmal je Anfrage)"""
    from backend.services.kanal.lade_kontext import gemerkt

    return await gemerkt(db, ("hat_wp_kanaele", anlage_id), lambda: _hat_wp_kanaele(db, anlage_id))


async def _hat_wp_kanaele(db: AsyncSession, anlage_id: int) -> bool:
    from sqlalchemy import and_, select

    from backend.models.investition import Investition
    from backend.models.kanal import Kanal

    ids = [str(i) for i in (await db.execute(select(Investition.id).where(and_(
        Investition.anlage_id == anlage_id, Investition.typ == WP_TYP)))).scalars().all()]
    if not ids:
        return False
    from sqlalchemy import or_

    return (await db.execute(select(Kanal.id).where(and_(
        Kanal.anlage_id == anlage_id, or_(*[Kanal.key.like(f"inv:{i}:%") for i in ids]),
    )).limit(1))).scalar() is not None


async def wp_monate(
    db: AsyncSession, anlage_id: int, *, von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, WpZeitraum]:
    """Je Monat (``fenster.monatsfenster``, die Grenze der Monats-Fakten) mit fälliger Stunde die Wahl der WP-Gruppe.
    Offenes ``von``: ab dem ersten Kanal-Stand der Anlage; offenes ``bis``: bis zum laufenden Monat."""
    from backend.services.kanal.bilanz_leser import _erster_kanal_monat

    if not await hat_wp_kanaele(db, anlage_id):
        return {}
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
    return await _je_zeitraum(db, await _stamm(db, anlage_id), fenster, jetzt)


async def wp_kalendermonate(
    db: AsyncSession, anlage_id: int, monate_liste: Sequence[MonatsSchluessel], *, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, WpZeitraum]:
    """Dasselbe über den Kalendermonat (``fenster.kalendermonatsfenster``) — der Zeitraum von Cockpit → Monat."""
    if not await hat_wp_kanaele(db, anlage_id):
        return {}
    jetzt = uhr() if jetzt is None else int(jetzt)
    se = soll_ende(jetzt)
    fenster = {m: kalendermonatsfenster(*m) for m in set(monate_liste)}
    fenster = {m: f for m, f in fenster.items() if f[0] < se}
    if not fenster:
        return {}
    return await _je_zeitraum(db, await _stamm(db, anlage_id), fenster, jetzt)


__all__ = [
    "ABGELEITETE_FELDER", "WpZeitraum", "hat_wp_kanaele", "uhr", "waehle_wp", "wp_felder", "wp_kalendermonate",
    "wp_monate",
]
