"""Leser der Bilanz-Gruppe aus Kanälen — Weg 2 (HA-Bauform E4a-2, Bauplan §6b; Auftrag Punkt 2).

**Die eine Fassade, über die Sichten die Kanäle der Bilanz-Gruppe lesen** (Netz, PV/Balkonkraftwerk samt
Anlagenzähler, Speicher Ladung/Entladung, Erzeuger hinter dem Zähler). Je Zeitraum (Tag, Monat):

1. die Zähler, die der Tagespfad für die Gruppe nähme (``bilanz_adapter.zaehler_eintraege`` → ``bilanz_eintraege``,
   Filter aktiv · Anschaffung · Stilllegung je Zeitraum); sie hängen nur an der Menge der aktiven Investitionen und
   werden je Menge EINMAL gebildet (eine Anlage mit vier Anschaffungen hat fünf Mengen, nicht 4 400 Tage);
2. je Kanal Δ und Abdeckung über ``lesen.reihe_stapel`` — EINE Anweisung für alle Zeiträume;
3. die EINE Quellenwahl (§3b) mit Entweder-oder (W2-R4, Bestätigung B-4): eine Ersatzgruppe ist gedeckt, wenn ein
   Kanal der Gruppe den Zeitraum deckt; jeder übrige Zähler muss selbst decken («deckt»: voll, Lückentag oder
   andauernde Lücke, ``_gedeckt`` — beide unten). ``kanal`` ⇒ die Komposition
   ``core/berechnungen/bilanz_zeitraum.komponiere_bilanz_zeitraum`` (W2-R1…R5); ``bestand`` ⇒ der Aufrufer rechnet
   den Zeitraum mit dem heutigen Leser (Lesart 1).

**Kein Deckel, kein Rücksprung-Verwurf** (R-5, HA-Teil): das Δ ist der Spiegel, wie HA ihn führt. Für Nicht-HA-
Quellen ist der Kanal die eigene Summe — dort wirkt der Deckel schon als Schreibfilter (``schreiber.py``).

**Lückentag** (Auftrag Punkt 4, Gegenprüfung „Übersehen" T4; seit HP-1, docs/HA-PARITAET.md): an einem BEENDETEN Tag
zählt ein Kanal, dessen Rand in einer Spanne > Tag liegt (``feiner_als_spanne``), als gedeckt — die Wahl bleibt ``kanal``.
Der erste Tag nach einer Randlücke trägt die Lückenmenge (``teil_delta``); ein Tag ganz in der Lücke — die Quelle führt im
Tag keine Zeile (``Zeitraum.traegt_zeile``) — hat an diesem Zähler **keinen Wert** («—»), nicht 0: Home Assistant führt für
einen Zeitraum ohne gültigen Stand keine Zeile (HA-PARITAET §1). Die Menge steht an der ersten Stunde mit Zeile danach; die
Summe über Ausfall und Rückkehr bleibt. Regel (c) der Lese-Schicht bleibt für Monate und den laufenden Tag.

**Andauernde Lücke** (seit 19.12.2026; ``quellenwahl.endet_mit_teilwert``): ein abgeschlossener Tag oder Monat, in dem die
Quelle vor dem Ende ihre letzte Zeile führt (``endet_vor_bis``), zählt ebenso als gedeckt — derselbe Tag zeigt dasselbe wie
in einer Lücke mit Rückkehr: mit Zeile den Teilwert (letzter Stand im Zeitraum minus letzter Stand davor, wie HA), ohne Zeile
«—». Die Gruppe bleibt ``kanal``, nichts füllt den Wert aus einem anderen Pfad, ein anderer Zähler der Gruppe behält seinen
Wert. Der laufende Zeitraum bleibt (Regel (b) der Lese-Schicht).

**Lücke am Rand** (HP-3 in docs/HA-PARITAET.md, 19.12.2026; ``randluecke``): welche Kategorien eines abgeschlossenen
Kanal-Zeitraums ihn nicht ganz decken — ``endet_vor_bis`` (Teilwert bei andauerndem Ausfall) oder ``feiner_als_spanne``
(erster Tag eines Ausfalls, Tag der Rückkehr mit der Menge der Lücke) —, trägt ``KanalZeitraum.randluecke_kategorien``. Die
Anzeige ändert das nicht; für die Prognose ist ein solcher PV-Tag kein Vergleichstag (``kanal_stunden.pv_ist_je_tag``).

Rückgabeformen: je Tag ``bilanz_adapter.KanalTag`` (Fassung ``weg2``), je Monat ``monats_aus_tagen.TagesMonatsSumme``
(über dieselbe Faltung ``falte_monat``); dazu die Fassaden ``lade_monats_summen`` (Kanal-Monate + Bestand-Monate,
E-Mob-Aufteilung aus dem Bestand, Entscheid D2), ``kanal_tage`` (nur Kanal-Tage) und ``monatswerte_mit_kanaelen``
(Kalendermonat je Sensor, B-2).
"""

from __future__ import annotations

import dataclasses
import time as _time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional, Sequence

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.anlagen_kwp import BKW_TYP, PV_MODUL_TYP
from backend.core.berechnungen.bilanz_zeitraum import BilanzZeitraum, Eingang, komponiere_bilanz_zeitraum
from backend.core.berechnungen.pv_verteilung import PvTraeger
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.kanal import ART_SUM
from backend.services.energie_profil.monats_aus_tagen import (
    MonatsSchluessel,
    TagesMonatsSumme,
    TagesZeile,
    falte_monat,
)
from backend.services.kanal.bilanz_adapter import (
    BILANZ_ACHSEN,
    KanalTag,
    bewusst_leer,
    bilanz_eintraege,
    zaehler_eintraege,
)
from backend.services.kanal.fenster import (
    kalendermonatsfenster,
    monate,
    monatsgrenzen,
    tagesfenster,
)
from backend.services.kanal.lesen import (
    GRUND_ENDET_VOR_BIS,
    GRUND_FEINER_ALS_SPANNE,
    GRUND_KEIN_KANAL,
    Zeitraum,
    kanaele_laden,
    reihe_stapel,
    soll_ende,
)
from backend.services.kanal.quellenwahl import QUELLE_BESTAND, QUELLE_KANAL, Quellenwahl, endet_mit_teilwert
from backend.services.snapshot.keys import PV_AGGREGAT_BASIS_FELD
from backend.services.snapshot.komponenten_beitraege import resolve_either_or_eintraege

FASSUNG_WEG2 = "weg2"
_AGGREGAT_KEY = f"basis:{PV_AGGREGAT_BASIS_FELD}"
_STUNDE = 3600


# ── Stammdaten und Zähler je Menge aktiver Investitionen ────────────────────


@dataclass
class _Stamm:
    anlage: Any
    invs: list
    _cache: dict

    async def eintraege(self, db: AsyncSession, aktiv, stichtag: date) -> list:
        """Die Bilanz-Zähler bei der Menge ``aktiv`` (Prädikat je Investition) — je Menge einmal gebildet. Die
        Auswahl hängt außer an der Menge nur an der Wallbox-Regel (E-Mob, nicht Teil der Gruppe)."""
        menge = frozenset(i.id for i in self.invs if aktiv(i))
        if menge not in self._cache:
            invs_by_id = {str(i.id): i for i in self.invs if i.id in menge}
            self._cache[menge] = bilanz_eintraege(await zaehler_eintraege(db, self.anlage, invs_by_id, stichtag))
        return self._cache[menge]


async def _stamm(db: AsyncSession, anlage_id: int) -> _Stamm:
    """Stammdaten der Anlage; im Lade-Kontext einer Anfrage einmal (samt Zählern je Menge, ``_Stamm.eintraege``)."""
    from backend.services.kanal.lade_kontext import gemerkt

    async def _laden() -> _Stamm:
        anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
        invs = list((await db.execute(select(Investition).where(Investition.anlage_id == anlage_id))).scalars().all())
        return _Stamm(anlage, invs, {})

    return await gemerkt(db, ("bilanz_stamm", anlage_id), _laden)


async def bilanz_stamm(db: AsyncSession, anlage_id: int) -> _Stamm:
    """Der öffentliche Zugang zu den Stammdaten der Bilanz (``anlage``, ``invs``, ``eintraege``) — für Leser außerhalb
    dieser Datei (N-799 F12: ``kanal/stillstand.py`` griff auf ``_stamm`` zu)."""
    return await _stamm(db, anlage_id)


def _dc_grund(invs: Iterable, aktiv) -> Optional[str]:
    """Messpunkt-Vertrag (iii) der Wandlungsverluste (N-588): ein im Zeitraum aktiver DC-gekoppelter Speicher —
    ``dc_speicher`` bei gepflegter Kopplung, ``dc_speicher_angenommen``, wenn sie aus der Zuordnung zum Wechselrichter
    abgeleitet ist (``get_speicher_kopplung``, #351). Sonst ``None``. Hier im Kanal-Leser, weil er die Investitionen
    kennt; die Komposition (Layer) bekommt nur das Ergebnis."""
    from backend.core.berechnungen.pv_verteilung import (
        VERLUSTE_GRUND_DC_SPEICHER,
        VERLUSTE_GRUND_DC_SPEICHER_ANGENOMMEN,
    )
    from backend.core.investition_kennwerte import get_speicher_kopplung, get_speicher_kopplung_gepflegt
    from backend.core.investition_parameter import SPEICHER_KOPPLUNG_DC

    angenommen = False
    for i in invs:
        if getattr(i, "typ", None) != "speicher" or not aktiv(i) or get_speicher_kopplung(i) != SPEICHER_KOPPLUNG_DC:
            continue
        if get_speicher_kopplung_gepflegt(i) is not None:
            return VERLUSTE_GRUND_DC_SPEICHER
        angenommen = True
    return VERLUSTE_GRUND_DC_SPEICHER_ANGENOMMEN if angenommen else None


def _traeger(invs: Iterable, aktiv) -> list[PvTraeger]:
    from backend.services.pv_monatswerte import _kwp_gewicht

    return [PvTraeger(i.id, i.typ, float(_kwp_gewicht(i) or 0.0), getattr(i, "parent_investition_id", None))
            for i in invs if getattr(i, "typ", None) in (PV_MODUL_TYP, BKW_TYP) and aktiv(i)]


# ── Quellenwahl und Komposition je Zeitraum ─────────────────────────────────


@dataclass(frozen=True)
class KanalZeitraum:
    """Ein Zeitraum aus den Kanälen: die Wahl, bei ``kanal`` die Komposition."""

    wahl: Quellenwahl
    komposition: Optional[BilanzZeitraum]
    #: Die Kategorien der gewählten Zähler, die den abgeschlossenen Zeitraum nicht ganz decken (``randluecke``: Lücke am
    #: Rand, HP-3) — ihr Wert gilt wie in HA, für die Prognose ist der Tag kein Vergleichstag. Leer bei ``bestand``.
    randluecke_kategorien: frozenset[str] = frozenset()


def _gedeckt(z: Optional[Zeitraum], lueckentag: bool) -> tuple[bool, Optional[float]]:
    if z is None:
        return False, None
    if z.voll:
        return True, z.delta
    if endet_mit_teilwert(z):      # andauernde Lücke wie HA (Modulkopf): Tag und Monat, abgeschlossen
        return True, z.teil_delta
    if lueckentag and z.grund == GRUND_FEINER_ALS_SPANNE and not z.laufend and z.teil_delta is not None:
        return True, z.teil_delta
    return False, None


def randluecke(z: Optional[Zeitraum]) -> bool:
    """Deckt der Zähler den abgeschlossenen Zeitraum nicht ganz? — eine Lücke am Rand (HP-3, docs/HA-PARITAET.md): die
    Quelle führt ihre letzte Zeile vor dem Ende (``endet_vor_bis``, Teilwert bei andauerndem Ausfall) oder ein Rand liegt
    in einer Spanne über die Länge des Zeitraums (``feiner_als_spanne``: erster Tag eines Ausfalls, Tag der Rückkehr mit
    der Menge der Lücke). Eine Lücke im Inneren mit gedeckten Rändern ist ``voll``. Der laufende Zeitraum trägt die Marke
    nicht. **Die eine Stelle der Marke** ``KanalZeitraum.randluecke_kategorien``."""
    return z is not None and not z.laufend and z.grund in (GRUND_ENDET_VOR_BIS, GRUND_FEINER_ALS_SPANNE)


def gedeckt_mit_wert(z: Optional[Zeitraum], lueckentag: bool) -> tuple[bool, Optional[float]]:
    """``(gedeckt, Wert)`` — wie ``_gedeckt``, aber ein gedeckter Zeitraum, in dem die Quelle keine Zeile führt, hat
    keinen Wert (HP-1, docs/HA-PARITAET.md): ``(True, None)``. Die Wahl bleibt ``kanal``, nichts füllt den Wert."""
    ok, d = _gedeckt(z, lueckentag)
    return ok, (d if ok and z.traegt_zeile else None)


#: Weg B (F2): alle Felder der Gruppe sind im Zeitraum bewusst leer — die Wahl bleibt beim Bestand (keine Aussage), der
#: Tag zählt aber nicht als «ohne Kanal-Deckung».
GRUND_BEWUSST_LEER = "bewusst_leer"


def waehle_und_komponiere(
    eintraege: Sequence, ergebnisse: dict[str, Zeitraum], traeger: Sequence[PvTraeger], *, lueckentag: bool,
    dc_grund: Optional[str] = None, alle_bewusst_leer: bool = False,
) -> KanalZeitraum:
    """Die Quellenwahl der Gruppe (B-4) und — bei ``kanal`` — W2 auf den Δ. Reine Funktion. ``dc_grund``: siehe
    ``_dc_grund`` (Messpunkt-Vertrag (iii), N-588)."""
    if not eintraege:
        return KanalZeitraum(Quellenwahl(QUELLE_BESTAND, {"": GRUND_BEWUSST_LEER if alle_bewusst_leer else "keine_eingaenge"},
                                         {}), None)
    # HP-1: «gedeckt» trägt die Wahl (auch die Entweder-oder-Wahl, wie vorher); ``deltas`` nur den Wert einer Zeile.
    gedeckt: set[str] = set()
    deltas: dict[str, Optional[float]] = {}
    for e in eintraege:
        ok, deltas[e.schluessel] = gedeckt_mit_wert(ergebnisse.get(e.schluessel), lueckentag)
        if ok:
            gedeckt.add(e.schluessel)
    gruende: dict[str, str] = {}
    gruppen: dict[str, list] = {}
    for e in eintraege:
        if e.gruppe:
            gruppen.setdefault(e.gruppe, []).append(e)
        elif e.schluessel not in gedeckt:
            z = ergebnisse.get(e.schluessel)
            gruende[e.schluessel] = GRUND_KEIN_KANAL if z is None else (z.grund or "nicht_voll")
    for mitglieder in gruppen.values():
        if not any(e.schluessel in gedeckt for e in mitglieder):
            z = ergebnisse.get(mitglieder[0].schluessel)
            gruende[mitglieder[0].schluessel] = GRUND_KEIN_KANAL if z is None else (z.grund or "nicht_voll")
    vorhanden = {e.schluessel: ergebnisse[e.schluessel] for e in eintraege if e.schluessel in ergebnisse}
    if gruende:
        return KanalZeitraum(Quellenwahl(QUELLE_BESTAND, gruende, vorhanden), None)
    gewaehlt = resolve_either_or_eintraege(
        eintraege, gruppe_fn=lambda e: e.gruppe, hat_tagesdaten_fn=lambda e: e.schluessel in gedeckt,
    )
    eingaenge = []
    for e in gewaehlt:
        pv_id = None
        if e.kategorie == "pv" and e.sensor_key != _AGGREGAT_KEY:
            pv_id = int(e.sensor_key.split(":", 2)[1])
        eingaenge.append(Eingang(e.kategorie, e.target_key, e.vorzeichen, deltas.get(e.schluessel), pv_id))
    # HP-1: ohne Zeile ist der Zeitraum gedeckt, aber ohne Wert — eine leere Komposition (alle Achsen «—»), kein Bestand.
    return KanalZeitraum(Quellenwahl(QUELLE_KANAL, {}, vorhanden),
                         komponiere_bilanz_zeitraum(eingaenge, _traeger_mit_zeile(traeger, eingaenge),
                                                    dc_grund=dc_grund, leer_ist_zeitraum=True),
                         frozenset(e.kategorie for e in gewaehlt if randluecke(ergebnisse.get(e.schluessel))))


def _traeger_mit_zeile(traeger: Sequence[PvTraeger], eingaenge: Sequence[Eingang]) -> list[PvTraeger]:
    """HP-1 (H-1): ohne die PV-Geräte mit eigenem Zähler, der im Zeitraum keine Zeile führt — sie sind weder gemessen
    noch Empfänger eines kWp-Anteils (Regel Nr. 4; wie ``stunden_leser._traeger_der_stunde`` je Stunde)."""
    mit = {e.pv_inv_id for e in eingaenge if e.pv_inv_id is not None and e.delta is not None}
    stumm = {e.pv_inv_id for e in eingaenge if e.pv_inv_id is not None and e.delta is None} - mit
    return [t for t in traeger if t.inv_id not in stumm]


async def _ergebnisse(db, anlage_id: int, keys: set[str], grenzen: list[int], jetzt: int) -> dict[str, list]:
    kanaele = await kanaele_laden(db, anlage_id, keys)
    mengen = [k for k in kanaele.values() if k.art == ART_SUM]
    if not mengen or len(grenzen) < 2:
        return {}
    return await reihe_stapel(db, mengen, grenzen, jetzt=jetzt)


def _tage(von: date, bis: date) -> list[date]:
    out, d = [], von
    while d <= bis:
        out.append(d)
        d += timedelta(days=1)
    return out


def uhr() -> int:
    """Die Uhr der Leser (Unix-Sekunden) — EINE Stelle, damit Proben mit gestellter Uhr (Matrizen) sie stellen.
    Innerhalb einer Anfrage steht sie still (``lade_kontext.uhr_der_anfrage``, HA-Bauform E4f)."""
    from backend.services.kanal.lade_kontext import uhr_der_anfrage

    return uhr_der_anfrage(lambda: int(_time.time()))


def _jetzt(jetzt: Optional[int]) -> int:
    return uhr() if jetzt is None else int(jetzt)


async def tage_bilanz(
    db: AsyncSession, anlage_id: int, von: date, bis: date, *, jetzt: Optional[int] = None,
) -> dict[date, KanalZeitraum]:
    """Je Tag ``von`` … ``bis`` mit fälliger Stunde die Wahl und (bei ``kanal``) die Komposition."""
    jetzt = _jetzt(jetzt)
    se = soll_ende(jetzt)
    tage = [t for t in _tage(von, bis) if tagesfenster(t)[0] < se]
    if not tage:
        return {}
    stamm = await _stamm(db, anlage_id)
    leer = await bewusst_leer(db, anlage_id)       # S4-R-V4 + R-D1: verworfen bzw. vor dem Beginn seiner Quelle ⇒ nicht benötigt
    roh = {t: await stamm.eintraege(db, lambda i, t=t: i.ist_aktiv_an(t), t) for t in tage}
    je_tag = {t: leer.ohne(roh[t], *tagesfenster(t)) for t in tage}
    keys = {e.schluessel for lst in je_tag.values() for e in lst}
    grenzen = [tagesfenster(t)[0] for t in tage] + [tagesfenster(tage[-1])[1]]
    # Tage sind aufeinanderfolgend — die Grenzen stoßen lückenlos aneinander; an einem Umstellungstag bleibt das so.
    je = await _ergebnisse(db, anlage_id, keys, grenzen, jetzt)
    out: dict[date, KanalZeitraum] = {}
    for i, t in enumerate(tage):
        ergebnisse = {k: liste[i] for k, liste in je.items()}
        aktiv_an = (lambda inv, t=t: inv.ist_aktiv_an(t))
        out[t] = waehle_und_komponiere(je_tag[t], ergebnisse, _traeger(stamm.invs, aktiv_an),
                                       lueckentag=True, dc_grund=_dc_grund(stamm.invs, aktiv_an),
                                       alle_bewusst_leer=leer.alle_verworfen(roh[t], *tagesfenster(t)))
    return out


async def zeitraum_bilanz(db: AsyncSession, anlage_id: int, tag: date, von: int, bis: int, *,
                          jetzt: Optional[int] = None) -> Optional[BilanzZeitraum]:
    """Die Komposition (W2) der Bilanz-Gruppe über ``[von, bis)`` mit den Zählern des Tages ``tag`` — dieselbe Wahl wie
    ``tage_bilanz`` (Lückentag wie HA), ``None`` bei Wahl ``bestand``. Leser: die Randstunde eines Bestandstags an der
    Naht zum Kanal-Tag (``kanal/tagesnaht.py``, Ein Sensor je Feld 2t-N, H62 = A)."""
    jetzt = _jetzt(jetzt)
    stamm = await _stamm(db, anlage_id)
    leer = await bewusst_leer(db, anlage_id)
    eintraege = leer.ohne(await stamm.eintraege(db, lambda i: i.ist_aktiv_an(tag), tag), von, bis)
    je = await _ergebnisse(db, anlage_id, {e.schluessel for e in eintraege}, [von, bis], jetzt)
    aktiv_an = (lambda inv: inv.ist_aktiv_an(tag))
    kz = waehle_und_komponiere(eintraege, {k: liste[0] for k, liste in je.items()}, _traeger(stamm.invs, aktiv_an),
                               lueckentag=True, dc_grund=_dc_grund(stamm.invs, aktiv_an))
    return kz.komposition if kz.wahl.quelle == QUELLE_KANAL else None


async def bewusst_leere_tage(db: AsyncSession, anlage_id: int, tage: Iterable[date], *,
                             jetzt: Optional[int] = None) -> set[date]:
    """Die Tage aus ``tage``, an denen JEDES Feld der Bilanz-Gruppe bewusst leer ist (``BewusstLeer``: vor der ersten
    Zeile gelöscht bzw. verworfen) — dort gibt es nichts zu decken; kein Tag «ohne Kanal-Deckung» (Weg B, F2)."""
    tage = sorted(set(tage))
    if not tage:
        return set()
    erg = await tage_bilanz(db, anlage_id, tage[0], tage[-1], jetzt=jetzt)
    return {t for t in tage if t in erg and erg[t].wahl.gruende.get("") == GRUND_BEWUSST_LEER}


async def ha_statistik_beginn(db: AsyncSession, anlage_id: int) -> dict[str, int]:
    """Je Mengen-Kanal der Anlage, dessen erste Zeile die erste der HA-Statistik ist (``lesen._ha_beginn_sql`` — dieselbe
    Bedingung wie die Regel «Anfangsstand 0»), ihr ``start_ts``. EINE Anweisung. Leser: die Auskunft «Daten vor der Änderung
    gelöscht» (``daten_checker/datenquelle/geloescht.py``)."""
    from backend.services.kanal.lesen import _ha_beginn_sql

    return {key: int(erste) for key, erste in (await db.execute(text(f"""
        SELECT x.key, x.erste FROM (
            SELECT k.id AS kid, k.key AS key,
                (SELECT MIN(s.start_ts) FROM kanal_statistik s WHERE s.kanal_id = k.id AND s.sum IS NOT NULL) AS erste
            FROM kanal k WHERE k.anlage_id = :a AND k.art = 'sum') x
        WHERE x.erste IS NOT NULL AND {_ha_beginn_sql('x.kid', 'x.erste')} = 1
    """), {"a": anlage_id})).all()}


def _letzter_tag(jahr: int, monat: int) -> date:
    return (date(jahr + 1, 1, 1) if monat == 12 else date(jahr, monat + 1, 1)) - timedelta(days=1)


async def monate_bilanz(
    db: AsyncSession, anlage_id: int, von: MonatsSchluessel, bis: MonatsSchluessel, *, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, KanalZeitraum]:
    """Je Monat (``fenster.monatsfenster`` — die Grenze von ``lade_monats_summen_aus_tagen``) mit fälliger Stunde EIN
    Δ je Kanal und EINE Komposition. Der laufende Monat reicht bis zum letzten geschriebenen Stand. Im Lade-Kontext
    einer Anfrage einmal je Fenster (HA-Bauform E4f)."""
    from backend.services.kanal.lade_kontext import gemerkt

    jetzt = _jetzt(jetzt)
    return dict(await gemerkt(db, ("monate_bilanz", anlage_id, von, bis, jetzt),
                              lambda: _monate_bilanz(db, anlage_id, von, bis, jetzt)))


async def _monate_bilanz(
    db: AsyncSession, anlage_id: int, von: MonatsSchluessel, bis: MonatsSchluessel, jetzt: int,
) -> dict[MonatsSchluessel, KanalZeitraum]:
    se = soll_ende(jetzt)
    liste = monate(von, bis)
    if not liste:
        return {}
    grenzen = monatsgrenzen(von, bis)
    faellig = [(j, m) for i, (j, m) in enumerate(liste) if grenzen[i] < se]
    if not faellig:
        return {}
    stamm = await _stamm(db, anlage_id)
    leer = await bewusst_leer(db, anlage_id)       # S4-R-V4 über das Fenster des Monats
    fenster = {(j, m): (grenzen[i], grenzen[i + 1]) for i, (j, m) in enumerate(liste)}
    je_monat = {(j, m): leer.ohne(await stamm.eintraege(db, lambda inv, j=j, m=m: inv.ist_aktiv_im_monat(j, m),
                                                        _letzter_tag(j, m)), *fenster[(j, m)]) for j, m in faellig}
    keys = {e.schluessel for lst in je_monat.values() for e in lst}
    je = await _ergebnisse(db, anlage_id, keys, grenzen, jetzt)
    out: dict[MonatsSchluessel, KanalZeitraum] = {}
    for i, (j, m) in enumerate(liste):
        if (j, m) not in je_monat:
            continue
        ergebnisse = {k: lst[i] for k, lst in je.items()}
        aktiv_im_monat = (lambda inv, j=j, m=m: inv.ist_aktiv_im_monat(j, m))
        out[(j, m)] = waehle_und_komponiere(
            je_monat[(j, m)], ergebnisse, _traeger(stamm.invs, aktiv_im_monat),
            lueckentag=False, dc_grund=_dc_grund(stamm.invs, aktiv_im_monat))
    return out


# ── Rückgabeformen ──────────────────────────────────────────────────────────


def als_kanaltag(datum: date, k: BilanzZeitraum, *, randluecke_kategorien: frozenset[str] = frozenset()) -> KanalTag:
    return KanalTag(
        datum=datum, fassung=FASSUNG_WEG2, komponenten_kwh={kk: round(v, 2) for kk, v in k.komponenten.items()},
        pv_marken=dict(k.marken), verworfen={}, bilanz=k.bilanz, stunden=0,
        wandlungsverluste_kwh=k.pv.wandlungsverluste_kwh if k.pv else None,
        verluste_grund=k.pv.verluste_grund if k.pv else None,
        randluecke_kategorien=randluecke_kategorien,
    )


def als_monatssumme(jahr: int, monat: int, k: BilanzZeitraum, *, jetzt: int) -> TagesMonatsSumme:
    """Der Monat in der Datenform von ``lade_monats_summen_aus_tagen`` — über DIESELBE Faltung (eine Pseudo-Zeile);
    ``tage``/``erster_tag``/``letzter_tag`` sind die Tage des Monats mit fälliger Stunde (der Kanal deckt sie voll),
    ``stunden`` 0 (keine Stundenzeile)."""
    d0 = date(jahr, monat, 1)
    prov = {f"komponenten_kwh.{kk}": {"abgeleitet": v} for kk, v in k.marken.items()}
    s = falte_monat(stunden_tage=[(d0, k.bilanz, 0)],
                    tageszeilen=[TagesZeile(datum=d0, komponenten_kwh=k.komponenten, source_provenance=prov)])
    se = soll_ende(jetzt)
    tage = [t for t in _tage(d0, _letzter_tag(jahr, monat)) if tagesfenster(t)[0] < se]
    # E4c: die Sonstiges-Erzeuger der Komposition — in der Bilanz-Gruppe stehen nur Erzeuger hinter dem Zähler
    # (Kategorie `erzeugung_sonstiges`), ihr Ziel ist `sonstige_<id>`.
    erzeuger = {kk[len("sonstige_"):]: v for kk, v in k.komponenten.items() if kk.startswith("sonstige_")}
    return dataclasses.replace(s, tage=len(tage), stunden=0, erster_tag=tage[0] if tage else None,
                               letzter_tag=tage[-1] if tage else None, sonstige_erzeuger_je_inv=erzeuger,
                               wandlungsverluste_kwh=k.pv.wandlungsverluste_kwh if k.pv else None,
                               verluste_grund=k.pv.verluste_grund if k.pv else None,
                               wandlungsverluste_bezug_kwh=(k.pv.geraete_kwh if k.pv and k.pv.wandlungsverluste_kwh
                                                            is not None else None))


# ── Fassaden für die Sichten ────────────────────────────────────────────────

#: Felder der Monatssumme, die NICHT zur Bilanz-Gruppe gehören (E-Mob-Aufteilung) — bleiben aus dem Bestand (D2). Seit
#: E4c nehmen die Monats-Fakten für einen Monat, dessen E-Mob-Gruppe die Kanäle decken, den Anteil des abgeleiteten
#: Kanals (`kanal/geraete_leser.py`); diese Felder tragen dann nur noch „davon aus dem Speicher" (Ausweis).
_NICHT_GRUPPE = ("emob_ladung_pv_abgeleitet_kwh", "emob_ladung_netz_abgeleitet_kwh",
                 "emob_ladung_speicher_abgeleitet_kwh")


async def _erster_kanal_monat(db: AsyncSession, anlage_id: int) -> Optional[MonatsSchluessel]:
    from backend.services.kanal.lade_kontext import gemerkt

    async def _frage():
        return (await db.execute(text(
            "SELECT MIN((SELECT MIN(s.start_ts) FROM kanal_statistik s WHERE s.kanal_id = k.id)) "
            "FROM kanal k WHERE k.anlage_id = :a"), {"a": anlage_id})).scalar()

    ts = await gemerkt(db, ("erster_kanal_ts", anlage_id), _frage)
    if ts is None:
        return None
    d = datetime.fromtimestamp(int(ts)).date()
    return d.year, d.month


async def hat_anlagenzaehler_kanal(db: AsyncSession, anlage_id: int) -> bool:
    """Hat die Anlage einen Kanal für den Anlagen-PV-Zähler (``basis:pv_gesamt``)? — die Vorfrage der
    Wandlungsverluste (HA-Bauform E4b, B-1): ohne ihn sind sie ``None``, und niemand muss die Kanal-Monate laden."""
    from backend.models.kanal import Kanal
    from backend.services.kanal.lade_kontext import gemerkt

    async def _frage() -> bool:
        return (await db.execute(select(Kanal.id).where(
            Kanal.anlage_id == anlage_id, Kanal.key == _AGGREGAT_KEY,
        ).limit(1))).scalar_one_or_none() is not None

    return await gemerkt(db, ("hat_anlagenzaehler_kanal", anlage_id), _frage)


async def kanal_monate(
    db: AsyncSession, anlage_id: int, *, von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, TagesMonatsSumme]:
    """Die Monate im Fenster, für die die Bilanz-Gruppe aus den Kanälen kommt (Wahl ``kanal``), als Monatssumme.
    Offenes ``von``: ab dem ersten Kanal-Stand der Anlage; offenes ``bis``: bis zum laufenden Monat."""
    jetzt = _jetzt(jetzt)
    if von is None:
        von = await _erster_kanal_monat(db, anlage_id)
        if von is None:
            return {}
    if bis is None:
        d = datetime.fromtimestamp(jetzt).date()
        bis = (d.year, d.month)
    if von > bis:
        return {}
    out = {}
    for (j, m), kz in (await monate_bilanz(db, anlage_id, von, bis, jetzt=jetzt)).items():
        if kz.wahl.quelle == QUELLE_KANAL and kz.komposition is not None:
            out[(j, m)] = als_monatssumme(j, m, kz.komposition, jetzt=jetzt)
    return out


async def kanal_kompositionen(
    db: AsyncSession, anlage_id: int, *, bis: MonatsSchluessel, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, BilanzZeitraum]:
    """Die Komposition (W2) jedes Monats vom ersten Kanal-Stand bis ``bis``, dessen Bilanz-Gruppe aus den Kanälen kommt
    (Wahl ``kanal``) — für Prüfungen, die die Eingänge selbst brauchen (Daten-Checker „Messpunkt", N-588 F5: Anlagenzähler,
    Σ Strings, Σ Balkonkraftwerk-Δ, Vertrag). Dieselbe Komposition, aus der die Monats-Fakten ihre Verluste haben."""
    von = await _erster_kanal_monat(db, anlage_id)
    if von is None or von > bis:
        return {}
    return {m: kz.komposition for m, kz in sorted((await monate_bilanz(db, anlage_id, von, bis, jetzt=jetzt)).items())
            if kz.wahl.quelle == QUELLE_KANAL and kz.komposition is not None}


async def lade_monats_summen(
    db: AsyncSession, anlage_id: int, *, von: Optional[MonatsSchluessel] = None,
    bis: Optional[MonatsSchluessel] = None, stunden_nur_fuer: Optional[set[MonatsSchluessel]] = None,
    jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, TagesMonatsSumme]:
    """``lade_monats_summen_aus_tagen`` mit der Quellenwahl je Monat (E4a-2, Umschaltstelle Monat): Monate mit Wahl
    ``kanal`` aus den Kanälen (W2), die übrigen unverändert aus der Tagesebene (Lesart 1). Die E-Mob-Aufteilung eines
    Kanal-Monats kommt aus dem Bestand (D2); die Stunden des Bestands werden für Kanal-Monate nicht geladen."""
    from backend.services.energie_profil.monats_aus_tagen import lade_monats_summen_aus_tagen

    kanal = await kanal_monate(db, anlage_id, von=von, bis=bis, jetzt=jetzt)
    if stunden_nur_fuer is None and kanal:
        # Alle Monate des Bestands außer den Kanal-Monaten — ohne Fenster: die Monate mit Tageszeilen.
        stunden_nur_fuer = await _bestand_monate(db, anlage_id, von, bis)
    if stunden_nur_fuer is not None:
        stunden_nur_fuer = set(stunden_nur_fuer) - set(kanal)
    bestand = await lade_monats_summen_aus_tagen(db, anlage_id, von=von, bis=bis, stunden_nur_fuer=stunden_nur_fuer)
    out = dict(bestand)
    for m, k in kanal.items():
        b = bestand.get(m)
        out[m] = dataclasses.replace(k, **{f: getattr(b, f) for f in _NICHT_GRUPPE}) if b is not None else k
    return out


async def _bestand_monate(db, anlage_id, von, bis) -> set[MonatsSchluessel]:
    from backend.models.tages_energie_profil import TagesZusammenfassung

    q = select(TagesZusammenfassung.datum).where(TagesZusammenfassung.anlage_id == anlage_id)
    out = {(d.year, d.month) for (d,) in (await db.execute(q)).all()}
    return {m for m in out if (von is None or m >= von) and (bis is None or m <= bis)}


async def kanal_tage(
    db: AsyncSession, anlage_id: int, von: date, bis: date, *, jetzt: Optional[int] = None,
) -> dict[date, KanalTag]:
    """Die Tage ``von`` … ``bis``, deren Bilanz-Gruppe aus den Kanälen kommt (Wahl ``kanal``) — Umschaltstelle der
    Tages-Leser. Ein Tag mit Wahl ``bestand`` fehlt: der Leser rechnet ihn aus Tages- und Stundenzeilen.

    **Gemerkt je Prozess** (HA-Bauform S5 E-S5-1c, S5-R7a, Entscheid H-1 → A): die Tageswahl je abgeschlossenem Tag
    (``kanal/merken.py``, Speicher ``TAGESWAHL``); die Fehltage rechnet EIN ``tage_bilanz``-Bereich."""
    from backend.services.kanal import merken

    jetzt = _jetzt(jetzt)

    async def _laden(fehl: list[date]) -> dict[date, KanalTag]:
        return await _kanal_tage(db, anlage_id, fehl[0], fehl[-1], jetzt)

    return await merken.je_tag(db, merken.TAGESWAHL, anlage_id, _tage(von, bis), (), jetzt, _laden)


async def _kanal_tage(db: AsyncSession, anlage_id: int, von: date, bis: date, jetzt: int) -> dict[date, KanalTag]:
    """``kanal_tage`` ohne Speicher."""
    return {t: als_kanaltag(t, kz.komposition, randluecke_kategorien=kz.randluecke_kategorien)
            for t, kz in (await tage_bilanz(db, anlage_id, von, bis, jetzt=jetzt)).items()
            if kz.wahl.quelle == QUELLE_KANAL and kz.komposition is not None}


#: Die ``komponenten_kwh``-Schlüssel, die an einem Kanal-Tag aus dem Kanal kommen (B-3): die PV-Träger und jedes
#: Ziel eines Bilanz-Zählers. Alle übrigen Schlüssel der Tageszeile bleiben.
def ist_bilanz_schluessel(key: str, ziele: set[str]) -> bool:
    k = str(key)
    if k in ziele or k == PV_AGGREGAT_BASIS_FELD:
        return True
    from backend.core.berechnungen.energie import PV_KOMPONENTEN_PREFIXE

    for p in PV_KOMPONENTEN_PREFIXE:
        if k.startswith(p) and k[len(p):].isdigit():
            return True
    return False


async def bilanz_ziele(db: AsyncSession, anlage_id: int, tage: Iterable[date]) -> dict[date, set[str]]:
    """Je Tag die Ziel-Schlüssel der Bilanz-Zähler (für das Mischen der Tageszeile, B-3)."""
    stamm = await _stamm(db, anlage_id)
    return {t: {e.target_key for e in await stamm.eintraege(db, lambda i, t=t: i.ist_aktiv_an(t), t)} for t in tage}


def mische_komponenten(tageszeile: Optional[dict], kanal: KanalTag, ziele: set[str]) -> dict:
    """B-3: die Bilanz-Schlüssel aus dem Kanal-Tag, alle übrigen aus der Tageszeile."""
    out = {k: v for k, v in (tageszeile or {}).items() if not ist_bilanz_schluessel(k, ziele)}
    out.update(kanal.komponenten_kwh)
    return out


def mische_verworfen(verworfen: Optional[dict]) -> dict:
    """Die Regelmarke eines Kanal-Tags: was die Tageszeile auf den Bilanz-Achsen verworfen hat, gilt nicht mehr (der
    Kanal verwirft nichts); Befunde anderer Achsen bleiben."""
    return {k: v for k, v in (verworfen or {}).items() if k not in BILANZ_ACHSEN}


def mische_bilanz(kanal, stunden):
    """B-3/D4: Mengen, Gesamtverbrauch, Eigenverbrauch und Quoten aus dem Kanal-Tag; die stundengepaarten Größen
    (Direktverbrauch, Überschuss, Defizit) samt ihrem Kennzeichen (N-799 E-5: ``stundenpaarung``,
    ``mindest_netzladung_kwh``, ``paarung_zeilen``), der WP-Strom und die Zahl der Stunden aus den Stundenzeilen."""
    return dataclasses.replace(
        kanal, direktverbrauch_kwh=stunden.direktverbrauch_kwh, ueberschuss_kwh=stunden.ueberschuss_kwh,
        defizit_kwh=stunden.defizit_kwh, wp_strom_kwh=stunden.wp_strom_kwh, stunden=stunden.stunden,
        # E4d: mit dem WP-Strom seine Marke „gemessen" (eine gemessene 0 ist erfasst, Bauplan §8a).
        wp_erfasst=getattr(stunden, "wp_erfasst", False),
        # N-799 E-5: mit den stundengepaarten Größen ihr Kennzeichen (Fenster-Rechnung / nicht rechenbar).
        stundenpaarung=getattr(stunden, "stundenpaarung", kanal.stundenpaarung),
        mindest_netzladung_kwh=getattr(stunden, "mindest_netzladung_kwh", None),
        paarung_zeilen=getattr(stunden, "paarung_zeilen", ()),
    )


# ── Kalendermonat je Sensor (B-2) ───────────────────────────────────────────


async def _bilanz_sensoren(stamm: _Stamm, aktiv, stichtag: date, cache: dict, grenzen: Optional[dict] = None,
                          ) -> dict[str, str]:
    """``{HA-Entity: Kanal-Schlüssel}`` der Bilanz-Zähler (HA-Auswahl) bei der Menge ``aktiv`` (Prädikat je
    Investition) — je Menge einmal gebildet. Der Stichtag geht in die Wallbox-Regel (nicht Teil der Gruppe) und, mit
    ``grenzen`` (K1 «Keine», Abschnitt 2i), in die Zuordnung des Tags: ein Feld auf «Keine» mit «bleiben» steht im Monat
    mit seinem Kanal-Schlüssel als «Entity» darin (vor der Grenze sein Gespeichertes, danach die Regel-Null)."""
    from backend.services.snapshot.feld_bis_grenze import tag_art
    from backend.services.snapshot.lts_aggregator import _lts_eintraege

    menge = frozenset(i.id for i in stamm.invs if aktiv(i))
    merk = (menge, tag_art(grenzen, stichtag))
    if merk not in cache:
        invs_by_id = {str(i.id): i for i in stamm.invs if i.id in menge}
        cache[merk] = {e.schluessel: e.sensor_key
                       for e in bilanz_eintraege(_lts_eintraege(stamm.anlage, invs_by_id, stichtag, grenzen=grenzen))}
    return cache[merk]


async def kanal_kalendermonate(
    db: AsyncSession, anlage_id: int, monate_liste: Sequence[MonatsSchluessel], *, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, dict[str, Any]]:
    """B-2: je Kalendermonat, den die Spiegel ALLER Bilanz-Sensoren DIESES Monats voll decken, ``{HA-Entity:
    SensorMonatswert}`` aus dem Kanal-Δ — ohne Deckel, ohne Rücksprung-Verwurf. Monate ohne volle Deckung fehlen
    (dort bleibt der HA-Leser). Die Sensormenge je Monat folgt den Filtern aktiv · Anschaffung · Stilllegung des
    Monats (``ist_aktiv_im_monat``, wie die Monats-Fakten, P10) — ein Gerät, das es im Monat nicht gab, verlangt keinen
    Kanal, eines, das es gab, schon (Nachmessung E4a-2, Punkt 5). EINE Anweisung für alle Monate (die Monatsränder
    als Grenzen)."""
    from backend.services.kanal.lade_kontext import gemerkt

    if not monate_liste:
        return {}
    jetzt = _jetzt(jetzt)
    je = await gemerkt(db, ("kanal_kalendermonate", anlage_id, frozenset(monate_liste), jetzt),
                       lambda: _kanal_kalendermonate(db, anlage_id, monate_liste, jetzt))
    return {m: dict(w) for m, w in je.items()}


async def _kanal_kalendermonate(
    db: AsyncSession, anlage_id: int, monate_liste: Sequence[MonatsSchluessel], jetzt: int,
) -> dict[MonatsSchluessel, dict[str, Any]]:
    from backend.services.ha_statistics_service import SensorMonatswert

    se = soll_ende(jetzt)
    fenster = {m: kalendermonatsfenster(*m) for m in set(monate_liste)}
    fenster = {m: f for m, f in fenster.items() if f[0] < se}
    if not fenster:
        return {}
    from backend.services.snapshot.feld_bis_grenze import grenzen as _keine_grenzen

    stamm = await _stamm(db, anlage_id)
    cache: dict = {}
    g = await _keine_grenzen(db, anlage_id)       # K1 «Keine», Abschnitt 2i
    sensoren_je = {m: await _bilanz_sensoren(stamm, lambda i, m=m: i.ist_aktiv_im_monat(*m), _letzter_tag(*m), cache, g)
                   for m in fenster}
    alle = {k for s in sensoren_je.values() for k in s.values()}
    if not alle:
        return {}
    kanaele = await kanaele_laden(db, anlage_id, alle)
    mengen = [k for k in kanaele.values() if k.art == ART_SUM]
    if not mengen:
        return {}
    grenzen = sorted({g for f in fenster.values() for g in f})
    pos = {g: j for j, g in enumerate(grenzen)}
    je = await reihe_stapel(db, mengen, grenzen, jetzt=jetzt)
    out: dict[MonatsSchluessel, dict[str, Any]] = {}
    for m, (von, bis) in fenster.items():
        sensoren = sensoren_je[m]
        if not sensoren or pos[bis] != pos[von] + 1:
            continue
        z = {k: lst[pos[von]] for k, lst in je.items()}
        if not all(z.get(k) is not None and z[k].voll for k in sensoren.values()):
            continue
        out[m] = {
            sid: SensorMonatswert(
                sensor_id=sid, start_wert=round(z[key].wert_von, 3), end_wert=round(z[key].wert_bis, 3),
                differenz=round(z[key].delta, 2), verworfen_kwh=0.0,
                intervalle=max(1, round((z[key].gedeckt_bis - z[key].gedeckt_von) / _STUNDE)),
            )
            for sid, key in sensoren.items()
        }
    return out


async def monatswerte_mit_kanaelen(
    db: AsyncSession, anlage_id: int, antworten: Sequence, *, monate: Optional[Sequence[MonatsSchluessel]] = None,
    jetzt: Optional[int] = None,
) -> list:
    """``MonatswertResponse`` je Monat (wie ``get_monatswerte``/``get_alle_monatswerte``) mit dem Kanal-Δ der
    Bilanz-Sensoren, wo ``kanal_kalendermonate`` den Monat nennt, und — seit HA-Bauform E4f (E4c H-5) — dem Kanal-Δ
    der E-Mob- und der Sonstiges-Sensoren, wo ihre Gruppe den Monat deckt (``geraete_leser.
    geraete_sensorwerte_kalendermonate``, dieselbe Quellenwahl je Gruppe wie Cockpit → Monat). Je Gruppe EINE Wahl,
    getrennt voneinander; alle übrigen Sensoren (Wärmepumpe, Preis) und Monate bleiben, wie der HA-Leser sie liefert.
    Damit gilt die Wahl für alle fünf Kalendermonats-Wege („Aus HA laden", alle Monatswerte, Import-Vorschau,
    Sammelimport, Monatsabschluss-Vorschlag); einen gespeicherten Vorbestand ersetzt der Sammelimport weiter nur mit
    ``ueberschreiben``. ``monate``: der Monat je Antwort (sonst ``antwort.jahr/monat``). Rückgabe in derselben
    Reihenfolge. **Sensorwechsel U2 a1 (F7):** davor die Hülle ``zuordnung_wechsel/monat.monatswerte_je_abschnitt`` — ein
    Schlüssel mit angesetztem Wechsel «bleiben» zählt im Monat jede Quelle in ihrer Geltungszeit (auch ohne Kanal-Deckung)."""
    from backend.services.kanal.geraete_leser import geraete_sensorwerte_kalendermonate
    from backend.services.zuordnung_wechsel.monat import monatswerte_je_abschnitt

    antworten = list(antworten)
    if monate is None:
        monate = [(getattr(a, "jahr", None), getattr(a, "monat", None)) for a in antworten]
    monate = list(monate)
    # Sensorwechsel U2 a1 (F7): zuerst der Monat je Geltungsabschnitt (alte + neue Entität), dann der Kanal-Ersatz.
    antworten = await monatswerte_je_abschnitt(db, anlage_id, antworten, monate)
    gueltig = [m for m in monate if None not in m]
    ersatz = await kanal_kalendermonate(db, anlage_id, gueltig, jetzt=jetzt)
    for m, werte in (await geraete_sensorwerte_kalendermonate(db, anlage_id, gueltig, jetzt=jetzt)).items():
        ersatz.setdefault(m, {}).update(werte)
    out = []
    for a, m in zip(antworten, monate):
        e = ersatz.get(m)
        out.append(a if not e else a.model_copy(update={"sensoren": [e.get(w.sensor_id, w) for w in a.sensoren]}))
    return out


@dataclass(frozen=True)
class TagesDeltas:
    """``tagesdeltas``: die abgeschlossenen Tage (aufsteigend), je Mengen-Kanal das Δ je Tag (``None`` ohne volle
    Abdeckung) und je Kanal die Entität seiner jüngsten Quelle (HA-Entity bzw. MQTT-Schlüssel)."""

    tage: list[date]
    delta: dict[str, list[Optional[float]]]
    entitaet: dict[str, str]


async def tagesdeltas(
    db: AsyncSession, anlage_id: int, keys: Iterable[str], anzahl: int, *, jetzt: Optional[int] = None,
) -> TagesDeltas:
    """Das Δ je Tag der letzten ``anzahl`` abgeschlossenen Tage für die Mengen-Kanäle ``keys`` (Tagesfenster des
    Bestands wie Cockpit → Tag, EINE Anweisung) — für den Daten-Checker „PV – Zähler steht" (N-662), der die
    Lese-Schicht nicht selbst importiert (Wächter ``test_kanal_lesen_waechter``). Ein Schlüssel ohne Kanal fehlt."""
    from backend.models.kanal import KanalQuelle

    jetzt = _jetzt(jetzt)
    se = soll_ende(jetzt)
    heute = datetime.fromtimestamp(jetzt).date()
    tage = [t for t in (heute - timedelta(days=n) for n in range(anzahl, 0, -1)) if tagesfenster(t)[1] <= se]
    kanaele = [k for k in (await kanaele_laden(db, anlage_id, keys)).values() if k.art == ART_SUM]
    if not tage or not kanaele:
        return TagesDeltas(tage, {}, {})
    grenzen = [tagesfenster(t)[0] for t in tage] + [tagesfenster(tage[-1])[1]]
    je = await reihe_stapel(db, kanaele, grenzen, jetzt=jetzt)
    delta = {k: [z.delta if z.voll else None for z in lst] for k, lst in je.items()}
    nach_id = {k.id: k.key for k in kanaele}
    entitaet: dict[str, str] = {}
    for q in (await db.execute(
        select(KanalQuelle).where(KanalQuelle.kanal_id.in_(list(nach_id))).order_by(KanalQuelle.gueltig_ab)
    )).scalars().all():
        if q.statistic_id:
            entitaet[nach_id[q.kanal_id]] = q.statistic_id
    return TagesDeltas(tage, delta, entitaet)


__all__ = [
    "FASSUNG_WEG2", "KanalZeitraum", "TagesDeltas", "als_kanaltag", "als_monatssumme", "bilanz_stamm", "bilanz_ziele",
    "ist_bilanz_schluessel", "tagesdeltas",
    "kanal_kalendermonate", "kanal_kompositionen", "kanal_monate", "kanal_tage", "lade_monats_summen", "mische_bilanz", "mische_komponenten", "mische_verworfen",
    "monate_bilanz", "monatswerte_mit_kanaelen", "tage_bilanz", "waehle_und_komponiere", "zeitraum_bilanz",
]
