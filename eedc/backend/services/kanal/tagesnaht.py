"""Die Naht zwischen Bestandstag und Kanal-Tag — jede Stunde zählt genau einmal (Ein Sensor je Feld, Nachtrag 2t-N,
Entscheid Master H62 = A, 26.11.2026).

**Warum.** Ein Kanal-Tag ist der Kalendertag ``[D 00:00, D+1 00:00)`` (``fenster.tagesfenster``, HAs Statistik-Zeilen),
ein Bestandstag das Rückwärts-Fenster seiner Stundenzeilen ``[D-1 23:00, D 23:00)`` (Slot 0 = Vortag 23–24 Uhr). Wo
beide aneinanderstoßen, verliert bzw. verdoppelt der Übergang eine Stunde:

* **Bestandstag D → Kanal-Tag D+1:** die Stunde D 23–24 steht in keinem Tag (gemessen Lab: 5 Übergänge, 39 Kanal-Stunden
  mit Menge).
* **Kanal-Tag D → Bestandstag D+1:** die Stunde D 23–24 steht im Kanal-Tag D und in Slot 0 von D+1 (Lab: 2 Übergänge).

**Regel (H62 = A).** Über eine Naht trägt jede Stunde genau einmal; der **Bestandstag** nimmt seine Randstunde aus dem
Kanal-Fenster (Kalendertag), der Kanal-Tag bleibt, wie er ist: vor einem Kanal-Tag kommt die Stunde D 23–24 aus dem
Kanal dazu (``Naht.ende``), nach einem Kanal-Tag zählt Slot 0 nicht (``Naht.anfang`` — er gehört dem Kanal-Tag davor).
Die Leser nehmen die Randstunde **beim Lesen** — die gespeicherte Zeile bleibt, wie sie ist; der Tag wird nicht neu
gebildet, braucht dafür kein Home Assistant (die Stunde steht im Kanal), und ein späteres Neubilden ergibt dasselbe.

**Was die Naht anfasst:** genau die Mengen, die der Kanal-Tag aus dem Kanal nimmt — die Bilanz-Gruppe und jede
Geräte-Gruppe (E-Mobilität, Wärmepumpe, Sonstiges) mit Wahl ``kanal`` am Kanal-Tag (``stunden_leser.kanal_stundentag``):
ihre Schlüssel in ``komponenten_kwh``, ihre Felder der Stundenzeile (``KanalStunden.felder``), Überschuss/Defizit. Die
Stunde vor einem Kanal-Tag ist die Stunde 23 des Kanal-Stundentags davor (Slot 0 zählt dort); die Stunde D 23–24 vor
einem Kanal-Tag kommt für die Bilanz aus ihrer Komposition (``bilanz_leser.zeitraum_bilanz``, die Wahl wie am Tag), für
eine Geräte-Gruppe aus Stunde 23 ihres Kanal-Stundentags D (nur, wenn sie an beiden Tagen Wahl ``kanal`` hat). Ein
Schlüssel, den die Randstunde aus dem Kanal trägt, zählt am Bestandstag mit seinem Wert der Randstunde, auch wenn die
Tageszeile ihn sonst nicht trägt (Nachtrag N13, Entscheid Master 30.11.2026, Grundregel «eedc zeigt, was Home Assistant
führt» — Lab Anl. 6 18.11.: die erste Stunde eines Moduls ist die Randstunde); so zählen ``komponenten_kwh`` und das
Summenfeld der Randzeile (``pv_kw`` …) dieselbe Menge. Ein Feld, dessen Werte gelöscht sind («Daten vor der Änderung
löschen»), trägt die Randstunde nicht (gemessen N13: der Tag wird neu gebildet, die Kanalzeilen sind gelöscht); ein Schlüssel,
den die Tageszeile mit ``None`` trägt, bleibt leer. Die
Verbraucher-Schlüssel (``wallbox_*``, ``eauto_*``, ``waermepumpe_*``) rechnet die Naht als Betrag mit dem Vorzeichen der
Tageszeile (``energie.verbraucher_als_betrag``). Die Tageszeile nur, wenn sie im Rückwärts-Fenster steht
(``boundary_range.tageszeile_ist_rueckwaerts``); die Stundenzeilen stehen es immer (N-382). Eine Randstunde, die der
Kanal nicht für alle Zähler des Tages trägt (Wahl ``bestand`` über die Stunde), kommt nicht dazu.

**Leser** (alle über diese Datei): ``kanal_stunden.komponenten_der_tage`` (``/tage``, Monat, Daten-Checker …),
``pv_ist_je_tag``, ``tages_eingaenge`` (*Cockpit → Tag*), ``ueberschuss_defizit_der_tage``, ``stunden_des_tages``
(``/stunden``: Zeile 24 = D 23–24), ``stunden_der_tage`` (nur Slot 0; Bereichs-Leser zählen Stunden 0…23 und bekommen
keine Zeile 24), ``tage_werte`` (Zeilenfolge), ``monat`` (Tagesbilanzen), ``monats_aus_tagen._falte_lesart1``.

**Fenster der Zählerstände am Naht-Tag (Nachtrag N2, H64 = A).** Wer an einem Bestandstag Stände liest (*Cockpit → Tag*
``get_tagesdetail_kwh``/``get_betriebsart_strom_tageswerte``, die Netzladung der Monats-Fakten, der Wärme-Verlauf), liest
im Fenster seines Bezugs (``boundary_range.tagesfenster_fuer``, N-444). Am Naht-Tag folgt das Fenster derselben Regel wie
oben (``fenster_naehte``): für einen Gerätetyp, dessen Gruppe (``GRUPPE_JE_TYP``) der Kanal-Tag davor aus dem Kanal nimmt,
beginnt es um 00:00 (Slot 0 zählt dort); kommt seine Stunde D 23–24 aus dem Kanal (Gruppen der Randstunde), endet es um
24:00. Für Gruppen mit Wahl ``bestand`` bleibt das Rückwärts-Fenster auf beiden Seiten. So trägt über die Naht jede Stunde
genau einmal, und *Cockpit → Tag* zeigt am Naht-Tag je Gerät dieselbe Zahl wie ``/tage``.
"""

from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from itertools import groupby
from typing import Any, Iterable, Mapping, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.energie import (
    BATTERIE_KOMPONENTEN_PREFIXE,
    PV_KOMPONENTEN_PREFIXE,
    SONSTIGES_KOMPONENTEN_PREFIX,
    VERBRAUCHER_BETRAG_PREFIXE,
    WAERMEPUMPE_KOMPONENTEN_PREFIXE,
    WALLBOX_KOMPONENTEN_PREFIXE,
)
from backend.core.berechnungen.slot_konvention import RASTER_ENDE, ist_beginn_raster
from backend.services.kanal.fenster import tagesfenster
from backend.services.kanal.stunden_adapter import FELDER_JE_GRUPPE, bilanz_felder, stunden_aus_kanaelen
from backend.services.kanal.stunden_leser import GRUPPE_BILANZ, GRUPPE_EMOB, GRUPPE_WP, kanal_stundentag

#: Die Mengen-Felder der Stundenzeile (ohne ``komponenten``/``spannen`` — Leistungspfad und Spannen bleiben aus der Zeile).
_KEINE_MENGE = ("komponenten", "spannen")
#: Die Stunde der Randzeile: im Ende-Raster ``[23, 24)`` des Tages (``stundenBereich(24, "ende")`` = «23–24»).
STUNDE_RAND = 24


@dataclass(frozen=True)
class Randstunde:
    """Eine Stunde aus dem Kanal: die Schlüssel der Gruppen mit Wahl ``kanal`` (``komponenten_kwh``-Form, Vorzeichen der
    Beitragsschicht) und ihre Felder der Stundenzeile."""

    komponenten: dict
    felder: dict


@dataclass(frozen=True)
class Naht:
    """Die Naht eines Bestandstags: ``ende`` — die Stunde D 23–24 aus dem Kanal (Folgetag ist Kanal-Tag); ``anfang`` —
    der Vortag ist Kanal-Tag (Slot 0 zählt dort), ``anfang_felder`` die Felder, die er aus dem Kanal nimmt,
    ``anfang_eigen`` die Stunde, die der Tag selbst in seinem Slot 0 trägt (seine eigene Stundenzeile — sie gibt die
    Tageszeile ab, Nachtrag N3, R4), ``anfang_kanal`` dieselbe Stunde aus dem Kanal (Aufteilung je Gerät, nur wenn die eigene
    Stunde ihrer Art dieselbe Summe trägt). ``tz_rueckwaerts``: die Tageszeile steht im Rückwärts-Fenster (nur dann gilt die
    Naht für ``komponenten_kwh``)."""

    datum: date
    ende: Optional[Randstunde] = None
    anfang: bool = False
    anfang_felder: frozenset = frozenset()
    anfang_eigen: Optional[Randstunde] = None
    anfang_kanal: Optional[Randstunde] = None
    tz_rueckwaerts: bool = False


def _ts(tag: date, stunde: int) -> int:
    return int(round(datetime.combine(tag, time(stunde)).timestamp()))


async def _kanal_tage_um(db: AsyncSession, anlage_id: int, tage: list[date]) -> set[date]:
    """Die Kanal-Tage von ``tage[0] − 1`` bis ``tage[-1] + 1`` (``bilanz_leser.kanal_tage``), erst ab dem Monat der ersten
    Kanalzeile gefragt (davor gibt es keinen Kanal-Tag)."""
    from backend.services.kanal.bilanz_leser import _erster_kanal_monat, kanal_tage

    erster = await _erster_kanal_monat(db, anlage_id)
    if erster is None:
        return set()
    von = max(tage[0] - timedelta(days=1), date(*erster, 1) - timedelta(days=1))
    bis = tage[-1] + timedelta(days=1)
    return set(await kanal_tage(db, anlage_id, von, bis)) if von <= bis else set()


def _stunde_23(ks) -> Randstunde:
    z = ks.zeilen[23]
    return Randstunde(dict(z.komponenten or {}), {f: getattr(z, f) for f in ks.felder if f not in _KEINE_MENGE})


async def _anfang(db: AsyncSession, anlage_id: int, vortag: date) -> tuple[frozenset, Randstunde]:
    """Die Felder, die der Kanal-Tag ``vortag`` für seine Stunde 23–24 aus dem Kanal nimmt, und diese Stunde (Stunde 23
    seines Kanal-Stundentags)."""
    ks = stunden_aus_kanaelen(await kanal_stundentag(db, anlage_id, vortag))
    return frozenset(f for f in ks.felder if f not in _KEINE_MENGE), _stunde_23(ks)


async def _eigener_slot0(db: AsyncSession, anlage_id: int, tag: date) -> Optional[Randstunde]:
    """Nachtrag N3 (R4): die Stunde ``tag − 1`` 23–24, wie der Bestandstag ``tag`` sie selbst trägt — Slot 0 seiner eigenen
    Stundenzeile (``snapshot/eigene_stunde.eigener_slot0``, Bestands-Tagespfad); ``None`` ohne diese Zeile."""
    from backend.services.snapshot.eigene_stunde import eigener_slot0

    werte = await eigener_slot0(db, anlage_id, tag, (*_STUNDENFELDER_NAHT, *(f for _p, f in _SUMMENFELD_JE_PRAEFIXE)))
    if werte is None:
        return None
    komponenten = {s: werte[f] for f, s in (("netzbezug_kw", "netzbezug"), ("einspeisung_kw", "einspeisung"))
                   if werte.get(f) is not None}
    return Randstunde(komponenten, werte)


#: Die Felder der eigenen Stunde, die die Naht neben den Summenfeldern je Art liest.
_STUNDENFELDER_NAHT = ("netzbezug_kw", "einspeisung_kw", "ueberschuss_kw", "defizit_kw")


#: Nachtrag N3 (R4): je Art der Geräte-Schlüssel das Stundenfeld, das ihre Summe in der Stundenzeile trägt (dieselbe
#: Zuordnung wie die Invariante Stunde ↔ Tag, ``core/berechnungen/invarianten.py``; ``pv_kw`` trägt auch die Erzeuger hinter
#: dem Zähler, ``sonstige_<id>`` mit positivem Tageswert, ``stunden_adapter``).
_SUMMENFELD_JE_PRAEFIXE = ((PV_KOMPONENTEN_PREFIXE + (SONSTIGES_KOMPONENTEN_PREFIX,), "pv_kw"),
                           (WAERMEPUMPE_KOMPONENTEN_PREFIXE, "waermepumpe_kw"), (WALLBOX_KOMPONENTEN_PREFIXE, "wallbox_kw"),
                           (BATTERIE_KOMPONENTEN_PREFIXE, "batterie_kw"))
#: Rundungsfuge, in der die eigene Summe einer Art als «dieselbe Stunde wie der Kanal» gilt (Stundenzeilen auf 3 Stellen).
_GLEICHE_STUNDE_KWH = 0.011


def _art(k: str, w: Any) -> Optional[tuple]:
    for praefixe, feld in _SUMMENFELD_JE_PRAEFIXE:
        if str(k).startswith(praefixe):
            if str(k).startswith(SONSTIGES_KOMPONENTEN_PREFIX) and not (isinstance(w, (int, float)) and w > 0):
                return None
            return praefixe, feld
    return None


def _eigene_stunde(k: str, werte: Mapping[str, Any], eigen: Randstunde,
                   kanal: Optional[Randstunde] = None) -> Optional[float]:
    """Der Wert, den der Tag für den Schlüssel ``k`` in seinem Slot 0 selbst trägt (Nachtrag N3, R4) — Netzbezug und
    Einspeisung aus ihren Stundenfeldern; ein Gerät: trägt die eigene Stunde seiner Art (Stundenfeld) dieselbe Summe wie die
    Stunde des Kanal-Tags davor über alle Schlüssel dieser Art, dessen Wert je Schlüssel (die Stunde, die der Tag trägt, nur
    nach Gerät aufgeteilt); sonst das Stundenfeld, wenn ``k`` der einzige Schlüssel seiner Art ist; ``None`` ohne."""
    if k in ("netzbezug", "einspeisung"):
        return eigen.komponenten.get(k)
    art = _art(k, werte.get(k))
    if art is None:
        return None
    gleiche = [x for x, w in werte.items() if _art(x, w) == art]
    summe = eigen.felder.get(art[1])
    if summe is None:
        return None
    vorzeichen = art[0] == BATTERIE_KOMPONENTEN_PREFIXE      # Netto mit Vorzeichen: jeder Schlüssel muss da sein
    if kanal is not None and (not vorzeichen or all(kanal.komponenten.get(x) is not None for x in gleiche)):
        betrag = art[0] in (WAERMEPUMPE_KOMPONENTEN_PREFIXE, WALLBOX_KOMPONENTEN_PREFIXE)
        da = [x for x in gleiche if kanal.komponenten.get(x) is not None]
        k_summe = sum(abs(kanal.komponenten[x]) if betrag else kanal.komponenten[x] for x in da)
        if da and abs(k_summe - (abs(summe) if betrag else summe)) <= _GLEICHE_STUNDE_KWH * len(gleiche):
            # Mengen ohne Vorzeichen: trägt die eigene Stunde genau die Summe der Kanal-Stunden, trägt ein Schlüssel ohne
            # Kanal-Stunde dort nichts.
            return kanal.komponenten.get(k, 0.0)
    return summe if gleiche == [k] else None


async def _ende(db: AsyncSession, anlage_id: int, tag: date) -> Optional[Randstunde]:
    """Die Stunde ``tag`` 23–24 für den Bestandstag ``tag`` vor einem Kanal-Tag: die Bilanz aus ihrer Komposition mit den
    Zählern des Kalendertags (``None``, wenn der Kanal sie nicht für alle trägt), jede Geräte-Gruppe mit Wahl ``kanal`` am
    Tag und am Folgetag aus Stunde 23 ihres Kanal-Stundentags."""
    from backend.services.kanal.bilanz_leser import als_kanaltag, zeitraum_bilanz

    k = await zeitraum_bilanz(db, anlage_id, tag, _ts(tag, 23), tagesfenster(tag)[1])
    if k is None:
        return None
    komponenten, felder = dict(als_kanaltag(tag, k).komponenten_kwh), bilanz_felder(k, {})
    heute = await kanal_stundentag(db, anlage_id, tag)
    folge = (await kanal_stundentag(db, anlage_id, tag + timedelta(days=1))).gruppen
    for g, gs in heute.gruppen.items():
        if g == GRUPPE_BILANZ or g not in folge:
            continue
        z = stunden_aus_kanaelen(dataclasses.replace(heute, gruppen={g: gs})).zeilen[23]
        komponenten.update(z.komponenten or {})
        felder.update({f: getattr(z, f) for f in FELDER_JE_GRUPPE.get(g, ())})
    return Randstunde(komponenten, {f: (None if v is None else round(v, 3)) for f, v in felder.items()})


async def _ende_gruppen(db: AsyncSession, anlage_id: int, tag: date) -> frozenset[str]:
    """Die Gruppen, deren Stunde ``tag`` 23–24 ``_ende`` aus dem Kanal nimmt: die Bilanz, wenn ihre Komposition die Stunde
    trägt, und jede Geräte-Gruppe mit Wahl ``kanal`` am Tag und am Folgetag — dieselbe Regel wie ``_ende``."""
    from backend.services.kanal.bilanz_leser import zeitraum_bilanz

    if await zeitraum_bilanz(db, anlage_id, tag, _ts(tag, 23), tagesfenster(tag)[1]) is None:
        return frozenset()
    heute = await kanal_stundentag(db, anlage_id, tag)
    folge = (await kanal_stundentag(db, anlage_id, tag + timedelta(days=1))).gruppen
    return frozenset({GRUPPE_BILANZ} | {g for g in heute.gruppen if g != GRUPPE_BILANZ and g in folge})


async def _tz_rueckwaerts(db: AsyncSession, anlage_id: int, tag: date) -> bool:
    from backend.services.snapshot.boundary_range import tageszeile_ist_rueckwaerts, tageszeile_marken

    marken = await tageszeile_marken(db, anlage_id, tag)
    return marken is not None and tageszeile_ist_rueckwaerts(marken[0], marken[1])


async def naehte(db: AsyncSession, anlage_id: int, tage: Iterable[date], *,
                 nur_anfang: bool = False) -> dict[date, Naht]:
    """Je Bestandstag aus ``tage`` mit einem Kanal-Tag als Nachbar seine Naht; die übrigen Tage fehlen.
    ``nur_anfang``: nur die Marke «Slot 0 zählt der Kanal-Tag davor» (ohne Kanal-Abfrage der Randstunden)."""
    tage = sorted(set(tage))
    if not tage:
        return {}
    kanal = await _kanal_tage_um(db, anlage_id, tage)
    if not kanal:
        return {}
    out: dict[date, Naht] = {}
    for d in tage:
        vor, nach = d - timedelta(days=1), d + timedelta(days=1)
        if d in kanal or (vor not in kanal and nach not in kanal):
            continue
        anfang_felder, anfang_kanal = await _anfang(db, anlage_id, vor) if vor in kanal else (frozenset(), None)
        if nur_anfang:
            if vor in kanal:
                out[d] = Naht(datum=d, anfang=True, anfang_felder=anfang_felder)
            continue
        out[d] = Naht(datum=d, ende=await _ende(db, anlage_id, d) if nach in kanal else None, anfang=vor in kanal,
                      anfang_felder=anfang_felder,
                      anfang_eigen=await _eigener_slot0(db, anlage_id, d) if vor in kanal else None,
                      anfang_kanal=anfang_kanal,
                      tz_rueckwaerts=await _tz_rueckwaerts(db, anlage_id, d))
    return out


#: Der Gerätetyp des Fensters (``boundary_range.TAGESFENSTER_JE_TYP``) → die Gruppe, deren Naht sein Bezug trägt
#: (Speicher: Ladung der Bilanz; Wallbox/E-Auto: E-Mobilität; Wärmepumpe: ihr Strom).
GRUPPE_JE_TYP = {"speicher": GRUPPE_BILANZ, "wallbox": GRUPPE_EMOB, "e-auto": GRUPPE_EMOB, "waermepumpe": GRUPPE_WP}


@dataclass(frozen=True)
class NahtFenster:
    """Das Fenster der Zählerstände eines Bestandstags an einer Naht (H64 = A): ``anfang`` — die Gruppen, deren Slot 0
    der Kanal-Tag davor zählt (das Fenster beginnt 00:00); ``ende`` — die Gruppen, deren Stunde D 23–24 aus dem Kanal kommt
    (das Fenster endet 24:00)."""

    anfang: frozenset = frozenset()
    ende: frozenset = frozenset()

    def fuer(self, typ: Optional[str]) -> tuple[bool, bool]:
        """``(ab 00:00, bis 24:00)`` für den Gerätetyp ``typ`` (ohne Gruppe: das Fenster bleibt)."""
        g = GRUPPE_JE_TYP.get(typ or "")
        return (False, False) if g is None else (g in self.anfang, g in self.ende)


async def fenster_naehte(db: AsyncSession, anlage_id: int, tage: Iterable[date]) -> dict[date, NahtFenster]:
    """Je Bestandstag aus ``tage`` mit einem Kanal-Tag als Nachbar sein ``NahtFenster`` (Modul-Docstring, H64); die
    übrigen Tage fehlen."""
    tage = sorted(set(tage))
    kanal = await _kanal_tage_um(db, anlage_id, tage) if tage else set()
    out: dict[date, NahtFenster] = {}
    for d in tage:
        vor, nach = d - timedelta(days=1), d + timedelta(days=1)
        if d in kanal or (vor not in kanal and nach not in kanal):
            continue
        anfang = frozenset((await kanal_stundentag(db, anlage_id, vor)).gruppen) if vor in kanal else frozenset()
        ende = await _ende_gruppen(db, anlage_id, d) if nach in kanal else frozenset()
        if anfang or ende:
            out[d] = NahtFenster(anfang=anfang, ende=ende)
    return out


# ── Tageszeile ──────────────────────────────────────────────────────────────


def _ohne_eigene_stunde(w: float, v: float, verbraucher: bool, netto: bool = False) -> float:
    """Nachtrag N3 (R4): der Tageswert ``w`` ohne die Stunde ``v``, die der Tag selbst in Slot 0 trägt — nie über den
    Tageswert hinaus, nie über 0 hinweg (kein Vorzeichen-Dreh); ein Verbraucher-Schlüssel als Betrag. ``netto`` (Speicher,
    Ladung und Entladung saldiert): die Stunde geht mit ihrem Vorzeichen ab — eine Entladestunde an einem Ladetag macht den
    Tag ohne sie zu einem größeren Ladetag; nur ein Vorzeichen-Dreh endet bei 0."""
    if verbraucher:
        betrag = max(0.0, abs(w) - abs(v))
        return round(math.copysign(betrag, w), 2) if betrag else 0.0
    rest = w - v
    if netto:
        return round(rest if (w >= 0) == (rest >= 0) or rest == 0 else 0.0, 2)
    return round(min(max(rest, 0.0), w) if w >= 0 else max(min(rest, 0.0), w), 2)


def _plus_minus(werte: Mapping[str, Any], naht: Naht, aus, *, neue_schluessel: bool = False) -> dict:
    """``werte`` − die eigene Stunde in Slot 0 (``anfang_eigen``, Nachtrag N3 R4: der Tag gibt ab, was er selbst trägt) +
    die Randstunde aus dem Kanal (``ende``) je Schlüssel, den ``werte`` trägt (``aus``: Randstunde → ihr Dict). Trägt der
    Tag für einen Schlüssel keine eigene Stunde, bleibt sein Tageswert dafür (der Kanal-Tag davor behält die Stunde).
    Ein Verbraucher-Schlüssel als Betrag mit dem Vorzeichen des Tageswerts (``verbraucher_als_betrag``). ``neue_schluessel``
    (``komponenten_kwh``, Nachtrag N13): ein Schlüssel der Randstunde, der in ``werte`` fehlt, kommt mit ihrem Wert dazu."""
    out = dict(werte)
    if naht.anfang_eigen is not None:
        eigen = aus(naht.anfang_eigen)
        for k, w in werte.items():
            v = (_eigene_stunde(k, werte, naht.anfang_eigen, naht.anfang_kanal) if eigen is naht.anfang_eigen.komponenten
                 else eigen.get(k))
            if w is None or v is None:
                continue
            out[k] = _ohne_eigene_stunde(w, v, str(k).startswith(VERBRAUCHER_BETRAG_PREFIXE),
                                         str(k).startswith(BATTERIE_KOMPONENTEN_PREFIXE))
    for k, v in (aus(naht.ende) if naht.ende is not None else {}).items():
        w = out.get(k)
        if v is None:
            continue
        if w is None:
            if neue_schluessel and k not in werte:   # N13 (Variante B): die Randstunde trägt ihn, der Tag sonst nicht
                out[k] = round(v, 2)
            continue
        if str(k).startswith(VERBRAUCHER_BETRAG_PREFIXE):
            out[k] = round(math.copysign(abs(w) + abs(v), w if w else 1.0), 2)
        else:
            out[k] = round(w + v, 2)
    return out


def mische_komponenten(komp: Optional[dict], naht: Optional[Naht]) -> Optional[dict]:
    """``komponenten_kwh`` eines Bestandstags mit seiner Randstunde (nur im Rückwärts-Fenster der Tageszeile)."""
    if not komp or naht is None or not naht.tz_rueckwaerts:
        return komp
    return _plus_minus(komp, naht, lambda rs: rs.komponenten, neue_schluessel=True)


async def mit_naht_komponenten(db: AsyncSession, anlage_id: int, komp_je_tag: Mapping[date, Optional[dict]],
                               kanal: Iterable[date] = ()) -> dict[date, Optional[dict]]:
    """``komponenten_kwh`` je Tag, an jedem Bestandstag an einer Naht mit seiner Randstunde (``kanal``: die Tage, die der
    Aufrufer schon aus dem Kanal gemischt hat — sie bleiben)."""
    kanal = set(kanal)
    n = await naehte(db, anlage_id, [d for d, k in komp_je_tag.items() if k and d not in kanal])
    return {d: mische_komponenten(k, n.get(d)) if d not in kanal else k for d, k in komp_je_tag.items()}


async def mit_naht_ueberschuss(db: AsyncSession, anlage_id: int, werte: Mapping[date, tuple],
                               kanal: Iterable[date] = ()) -> dict[date, tuple]:
    """``(ueberschuss_kwh, defizit_kwh)`` der Tageszeile je Bestandstag mit seiner Randstunde (Σ der Stundenzeilen,
    darum unabhängig von der Herkunft der Tageszeile)."""
    kanal = set(kanal)
    n = await naehte(db, anlage_id, [d for d in werte if d not in kanal])
    out = dict(werte)
    for d, naht in n.items():
        u, df = werte[d]
        g = _plus_minus({"ueberschuss_kw": u, "defizit_kw": df}, naht, lambda rs: rs.felder)
        out[d] = (g["ueberschuss_kw"], g["defizit_kw"])
    return out


# ── Stundenzeilen ───────────────────────────────────────────────────────────


class _OhneKanalStunde:
    """Slot 0 eines Bestandstags nach einem Kanal-Tag: die Felder, die der Kanal-Tag davor aus dem Kanal nimmt, leer (er
    zählt die Stunde), alles andere aus der Zeile. Ein Stellvertreter — die gespeicherte Zeile wird nicht verändert."""

    def __init__(self, zeile, felder: frozenset):
        self._zeile, self._felder = zeile, felder

    def __getattr__(self, name):
        return None if name in self._felder else getattr(self._zeile, name)


class Randzeile:
    """Die Stunde D 23–24 als Zeile des Bestandstags (``stunde`` = 24 im Ende-Raster); Felder außerhalb der Bilanz leer."""

    def __init__(self, datum: date, felder: Mapping[str, Optional[float]]):
        self.datum, self.stunde, self.raster = datum, STUNDE_RAND, RASTER_ENDE
        self.__dict__.update(felder)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return None


def _ist_slot0(z, datum: date) -> bool:
    return z.datum == datum and z.stunde == 0 and not ist_beginn_raster(z)


def zeilen_des_tages(datum: date, zeilen: Iterable, naht: Optional[Naht]) -> list:
    """Die Stundenzeilen eines Bestandstags mit seiner Naht: Slot 0 ohne Bilanz-Felder (``anfang``), dazu die Randzeile
    (``ende``) — je Feld nur, wenn der Tag das Feld in einer Zeile trägt."""
    zeilen = list(zeilen)
    if naht is None:
        return zeilen
    out = [(_OhneKanalStunde(z, naht.anfang_felder) if naht.anfang and _ist_slot0(z, datum) else z) for z in zeilen]
    if naht.ende is not None:
        eigene = [z for z in out if z.datum == datum]
        felder = {f: (v if any(getattr(z, f, None) is not None for z in eigene) else None)
                  for f, v in naht.ende.felder.items()}
        if any(v is not None for v in felder.values()):
            out.append(Randzeile(datum, felder))
    return out


def zeilenfolge(zeilen: Iterable, n: Mapping[date, Naht], *, mit_rand: bool = True) -> list:
    """Eine nach Tag und Stunde geordnete Zeilenfolge mit den Nähten ``n`` (Randzeile hinter der letzten Zeile ihres
    Tages); ``mit_rand=False``: nur Slot 0 (für Leser, die je Stunde 0…23 zählen)."""
    out: list = []
    for tag, gruppe in groupby(zeilen, key=lambda z: z.datum):
        naht = n.get(tag)
        if naht is not None and not mit_rand:
            naht = Naht(tag, anfang=naht.anfang, anfang_felder=naht.anfang_felder)
        out.extend(zeilen_des_tages(tag, gruppe, naht))
    return out


async def ohne_doppelte_stunde(db: AsyncSession, anlage_id: int, zeilen: Iterable) -> list:
    """Bereichs-Leser (``stunden_der_tage``): Slot 0 jedes Bestandstags nach einem Kanal-Tag ohne Bilanz-Felder — die
    Randzeile 24 bekommen nur die Tages-Leser (die Bereichs-Leser zählen je Stunde 0…23)."""
    zeilen = list(zeilen)
    n = await naehte(db, anlage_id, {z.datum for z in zeilen}, nur_anfang=True)
    return zeilenfolge(zeilen, n, mit_rand=False) if n else zeilen


class _MitRandstunde:
    """Die Stunde D 23–24 eines Tages im Beginn-Raster (Mischzeile, Stunde 23), dessen Bilanz Bestand ist, vor einem
    Kanal-Tag: die Felder der Randstunde aus dem Kanal, alles andere aus der Zeile (Nachtrag N3, R5)."""

    def __init__(self, zeile, felder: Mapping[str, Optional[float]]):
        self._zeile, self._felder = zeile, felder

    def __getattr__(self, name):
        wert = self._felder.get(name)
        return wert if wert is not None else getattr(self._zeile, name, None)


def mit_randstunde_23(datum: date, mischzeilen: list, naht: Optional[Naht], eigene: Iterable) -> list:
    """Nachtrag N3 (R5): ``/stunden`` eines Tages mit Kanal-Gruppe (Beginn-Raster), dessen Bilanz Bestand ist, vor einem
    Kanal-Tag — die Stunde 23 (= D 23–24) bekommt die Felder der Randstunde, die ``/tage`` diesem Tag zuzählt; je Feld
    nur, wenn der Tag das Feld in einer eigenen Stundenzeile trägt (wie ``zeilen_des_tages``)."""
    if naht is None or naht.ende is None:
        return mischzeilen
    eigene = [z for z in eigene if z.datum == datum]
    felder = {f: v for f, v in naht.ende.felder.items()
              if v is not None and any(getattr(z, f, None) is not None for z in eigene)}
    if not felder:
        return mischzeilen
    for z in mischzeilen:
        if z.stunde == 23:
            object.__setattr__(z, "_zeile", _MitRandstunde(object.__getattribute__(z, "_zeile"), felder))
            return mischzeilen
    return [*mischzeilen, Randzeile(datum, felder)]


async def mit_naht_zeilen(db: AsyncSession, anlage_id: int, datum: date, zeilen: Iterable) -> list:
    """``/stunden`` eines Bestandstags: seine Stundenzeilen mit der Naht."""
    zeilen = list(zeilen)
    return zeilen_des_tages(datum, zeilen, (await naehte(db, anlage_id, [datum])).get(datum)) if zeilen else zeilen


__all__ = ["GRUPPE_JE_TYP", "Naht", "NahtFenster", "Randstunde", "Randzeile", "fenster_naehte", "mische_komponenten",
           "mit_naht_komponenten", "mit_naht_ueberschuss", "mit_naht_zeilen", "mit_randstunde_23", "naehte",
           "ohne_doppelte_stunde",
           "zeilen_des_tages", "zeilenfolge"]
