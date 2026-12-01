"""Speicher-Netzladung eines Monats aus den Tagen — die EINE Rechenstelle (#427 Punkt 2, Entscheid Gernot 13.10.2026).

Bis zum 13.10.2026 stand der Bereichs-Leser-Pfad in der Route *Cockpit → Monat* (`aktueller_monat/komponenten.py`) und
galt nur im laufenden Monat; die Monats-Fakten ließen die Netzladung im Tageswert-Rückfall aus (N-121-Lesart: „eine
Preis-Aussage, und die trägt die Tagesebene nicht"). Seit #427 trägt der Tag Menge **und** Preis — deshalb steht beides
hier, und zwei Leser rufen dieselbe Funktion:

* der Tageswert-Rückfall der Monats-Fakten (`laden.py` → `bau._baue_fakt`, jeder Monat ohne Speicher-Zeile mit Tagen,
  dieselbe Regel wie Ladung/Entladung),
* *Cockpit → Monat* für jeden Monat ohne Speicher-Zeile. Die Route hat für genau diese Monate keinen Fakt (ihr Kontext
  lädt ohne ``inkl_nur_tageswerte``, Ladung/Entladung kommen dort aus der Vier-Quellen-Auflösung) — sie ruft deshalb
  diese Funktion statt einer eigenen Zweitschrift (Entscheid Master 13.10.2026, Option A).
"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional


@dataclass(frozen=True)
class NetzladungTage:
    """Netzladung eines Monats als Σ der abgelaufenen Tage, mit dem Preis der Tage.

    ``preis_summe_cent_kwh``/``gewicht_kwh`` in der Form von `SpeicherFakten.netzladung_preis_*` (Summe und Gewicht
    getrennt): der TEP-gewichtete Ladepreis (`berechne_effektiver_ladepreis`, derselbe Helfer wie *Cockpit → Tag*).
    Ohne belastbaren Stundenpreis (kein dynamischer Tarif, Standalone) bleiben beide 0 — dann greift bei jedem Leser
    die Kette auf den Bezugspreis (`berechne_netzladung_kosten`), wie am Tag.
    """

    kwh: float
    preis_summe_cent_kwh: float = 0.0
    gewicht_kwh: float = 0.0
    #: Nachtrag N2: bei mehreren Speichern die Teile je Speicher des Monats (``SpeicherTeil``, Σ der Tage, ohne Bestand).
    teile: tuple = ()
    #: Nachtrag N3 (R2): der Netzstrom über den Speicher als Σ der Tages-Teilungen (``netzstrom_im_speicher.
    #: netzstrom_der_tage``) — der Monat ohne Abschluss ist die Summe seiner Tage; ``None`` ohne Kette.
    netzstrom_kwh: Optional[float] = None


def _fenster(jahr: int, monat: int, heute: date) -> Optional[tuple[date, date]]:
    """``[1., min(Monatsende, gestern)]`` — der heutige Tag hat seinen rechten Rand noch nicht."""
    von = date(jahr, monat, 1)
    bis = min(date(jahr, monat, monthrange(jahr, monat)[1]), heute - timedelta(days=1))
    return None if bis < von else (von, bis)


async def speicher_netzladung_aus_tagen(db, anlage, speicher_invs, jahr: int, monat: int, heute: date) -> Optional[float]:
    """Die Netzladung des Speichers im Monat als Σ der abgelaufenen Tage — dieselbe Boundary-Differenz wie
    *Cockpit → Tag* (`get_tagesdetail_kwh`), über den Bereichs-Leser in EINER Standreihe je Zähler.

    * **Feldmenge und Fenster aus den geteilten Tabellen**: `aggregator.TAGESDETAIL_AUSGABE` (`speicher/ladung_netz_kwh`
      → `speicher_ladung_netz_kwh`) und `boundary_range.TAGESFENSTER_JE_TYP["speicher"]` (rückwärts: je Tag
      [Vortag 23:00, 23:00) — derselbe Tag wie die Speicher-Ladung der Tagesbilanz) — **nur für Bestandstage**.
    * **Ein Kanal-Tag liegt im Kalendertag** (H-3, HA-Bauform S4 R-3a): Cockpit → Tag nimmt an einem Kanal-Tag
      (`bilanz_leser.kanal_tage`) `tagesfenster_fuer(…, kanal_tag=True)` = [00:00, 24:00); dieselbe Weiche hier, sonst
      lägen Monat und Σ der Tage um die Netzladung der Stunde 23–24 Uhr an den Monatsrändern auseinander.
    * **Kanal vor Reihe** (Sensorwechsel B-5, §7 Nr. 12): trägt der eigene Kanal des Netzlade-Zählers einen Tag voll, gilt
      sein Δ über dasselbe Fenster (``bereichs_leser`` mit ``kanal_zuerst``); sonst die Reihe wie bisher.
    * **Nur abgelaufene Tage** (bis gestern): der heutige Tag hat seinen rechten Rand noch nicht.
    * **Ein Tag mit Rücksprung oder ohne Rand fehlt** (Bereichs-Leser) — keine 0 als Platzhalter. Ohne zugeordneten
      Netzlade-Zähler oder ohne einen einzigen Tageswert: ``None``. Eine gemessene 0 bleibt 0.
    * Kein neuer Tagesschlüssel, kein Nachfüllen alter Tage; eine Speicher-Zeile ersetzt den Wert (P8, gespeichert
      schlägt gerechnet — das Tor steht beim Aufrufer).
    """
    if anlage is None or not speicher_invs:
        return None
    fenster = _fenster(jahr, monat, heute)
    if fenster is None:
        return None
    je_tag = await speicher_netzladung_je_tag(db, anlage, speicher_invs, *fenster)
    werte = list(je_tag.values())
    return sum(werte) if werte else None


async def speicher_netzladung_je_tag(db, anlage, speicher_invs, von: date, bis: date) -> dict[date, float]:
    """Die Netzladung des Speichers **je Tag** über ``[von, bis]`` — die Rechenstelle hinter
    `speicher_netzladung_aus_tagen` (Monat) und der Netzstrom-Kette der Tage (Teil 2u,
    ``energie_profil/netzstrom_im_speicher.py``). Regeln wie dort beschrieben (Fenster je Tag, Kanal vor Reihe, ein Tag
    ohne Rand fehlt); ``{}`` ohne Speicher oder ohne zugeordneten Netzlade-Zähler."""
    from backend.services.snapshot.aggregator import TAGESDETAIL_AUSGABE
    from backend.services.snapshot.bereichs_leser import lade_tageswerte_je_feld

    if anlage is None or not speicher_invs or bis < von:
        return {}
    felder = {k: v for k, v in TAGESDETAIL_AUSGABE.items() if k == ("speicher", "ladung_netz_kwh")}
    ausgabe_key = felder[("speicher", "ladung_netz_kwh")]
    # HA-Bauform S5 (E-S5-4, Bauplan §10j 4): die Wahl zuerst — ein Kanal-Tag liegt im Kalendertag; nur die Bestandstage
    # fragen das Fenster ihres Typs (`TAGESFENSTER_JE_TYP`, Lesart 1).
    rueckwaerts, naht = await _fenster_der_tage(db, anlage, von, bis)
    # Sensorwechsel B-5 (Bauplan §7 Nr. 12): «Kanal zuerst» — je Tag das Δ des eigenen Kanals über dasselbe Fenster, wo er
    # den Tag voll trägt; eine Naht oder ein fremder Abschnitt der Reihe zählt dann nicht als Menge.
    je_tag = await lade_tageswerte_je_feld(
        db, anlage, {str(i.id): i for i in speicher_invs}, von, bis, felder, rueckwaerts_tage=rueckwaerts,
        kanal_zuerst=True, naht_je_tag=naht,
    )
    return {tag: w[ausgabe_key] for tag, w in je_tag.items() if ausgabe_key in w}


async def _fenster_der_tage(db, anlage, von: date, bis: date) -> tuple[frozenset, dict]:
    """Die Fenster der Speicher-Zähler je Tag: Kanal-Tage im Kalendertag, Bestandstage rückwärts (``TAGESFENSTER_JE_TYP``,
    Lesart 1), an einem Naht-Tag dem Bezug folgend (Nachtrag N2, H64 = A: Bilanz-Gruppe, wie *Cockpit → Tag*)."""
    from backend.services.kanal.bilanz_leser import kanal_tage
    from backend.services.kanal.tagesnaht import fenster_naehte
    from backend.services.snapshot.boundary_range import TAGESFENSTER_JE_TYP

    tage = [von + timedelta(days=i) for i in range((bis - von).days + 1)]
    bestandstage = frozenset(tage) - frozenset(await kanal_tage(db, anlage.id, von, bis))
    rueckwaerts = bestandstage if TAGESFENSTER_JE_TYP.get("speicher") == "rueckwaerts" else frozenset()
    naht = {d: n.fuer("speicher") for d, n in (await fenster_naehte(db, anlage.id, rueckwaerts)).items()}
    return rueckwaerts, naht


#: Nachtrag N2: die Felder der Teilung je Speicher — Netzladung (Name aus ``TAGESDETAIL_AUSGABE``) und Entladung des Geräts.
NL_KEY, ENTLADUNG_KEY = "speicher_ladung_netz_kwh", "speicher_entladung_kwh"
#: N-831: das Feld des Netzlade-Zählers für den Bereichs-Leser (``speicher_netzladung_je_tag``, ``bereichs_leser.fruehester_stand``).
NL_FELD = {("speicher", "ladung_netz_kwh"): NL_KEY}


async def speicher_je_geraet_je_tag(db, anlage, speicher_invs, von: date, bis: date) -> dict[date, dict[str, tuple]]:
    """Nachtrag N2 (Gernot 26.11.2026: die Teilung gilt je Speicher): **bei mehreren Speichern** je Tag und Speicher mit
    Wert des Netzlade-Zählers ``(Netzladung, Entladung)`` — dieselben Fenster und dieselbe Regel «Kanal vor Reihe» wie
    ``speicher_netzladung_je_tag``; die Entladung ``None``, wenn der Speicher an dem Tag keinen Wert trägt. ``{}`` bei
    einem Speicher (dort ist seine Entladung die der Anlage)."""
    from backend.services.snapshot.bereichs_leser import lade_tageswerte_je_geraet

    if anlage is None or len(speicher_invs or ()) < 2 or bis < von:
        return {}
    rueckwaerts, naht = await _fenster_der_tage(db, anlage, von, bis)
    je = await lade_tageswerte_je_geraet(
        db, anlage, {str(i.id): i for i in speicher_invs}, von, bis,
        {("speicher", "ladung_netz_kwh"): NL_KEY, ("speicher", "entladung_kwh"): ENTLADUNG_KEY},
        rueckwaerts_tage=rueckwaerts, kanal_zuerst=True, naht_je_tag=naht,
    )
    out: dict[date, dict[str, tuple]] = {}
    for tag, keys in je.items():
        entl = keys.get(ENTLADUNG_KEY) or {}
        werte = {inv: (nl, entl.get(inv)) for inv, nl in (keys.get(NL_KEY) or {}).items()}
        if werte:
            out[tag] = werte
    return out


async def netzladung_aus_tagen(db, anlage, speicher_invs, jahr: int, monat: int, heute: date) -> Optional[NetzladungTage]:
    """Menge (`speicher_netzladung_aus_tagen`) und Preis der Tage für den Tageswert-Rückfall der Monats-Fakten.

    Der Preis über dasselbe Fenster wie die Menge und denselben Helfer wie der Tag (`berechne_effektiver_ladepreis`,
    TEP-gewichtet, nur bei dynamischem Tarif ein Wert); übernommen wird er nur, wenn er > 0 ist — dieselbe Schwelle wie
    die Kette in `berechne_netzladung_kosten`.
    """
    from backend.services.energie_profil.netzstrom_im_speicher import netzstrom_der_tage

    kwh = await speicher_netzladung_aus_tagen(db, anlage, speicher_invs, jahr, monat, heute)
    if kwh is None:
        return None
    von, bis = _fenster(jahr, monat, heute)
    # Nachtrag N3 (R2): Σ der Tages-Teilungen — auch ohne Netzladung im Monat (Bestand vom Vormonat).
    netzstrom = await netzstrom_der_tage(db, anlage, speicher_invs, von, bis)
    if kwh <= 0:
        return NetzladungTage(kwh=kwh, netzstrom_kwh=netzstrom)
    from backend.services.speicher_wirtschaftlichkeit import berechne_effektiver_ladepreis

    teile = await _teile_des_monats(db, anlage, speicher_invs, von, bis)
    eff = await berechne_effektiver_ladepreis(db, anlage_id=anlage.id, von=von, bis=bis)
    preis = eff.effektiver_ladepreis_cent
    if preis is None or preis <= 0:
        return NetzladungTage(kwh=kwh, teile=teile, netzstrom_kwh=netzstrom)
    return NetzladungTage(kwh=kwh, preis_summe_cent_kwh=kwh * preis, gewicht_kwh=kwh, teile=teile, netzstrom_kwh=netzstrom)


async def _teile_des_monats(db, anlage, speicher_invs, von: date, bis: date) -> tuple:
    """Nachtrag N2: bei mehreren Speichern die Teile je Speicher des Monats (Σ der Tage, ohne Bestand) — leer, wenn ein Tag
    mit Netzladung keine vollständigen Teile trägt (dann teilt der Monat gemeinsam)."""
    from backend.core.berechnungen.speicher_wirtschaftlichkeit import summiere_teile

    if len(speicher_invs or ()) < 2:
        return ()
    nl_tage = {d for d, w in (await speicher_netzladung_je_tag(db, anlage, speicher_invs, von, bis)).items() if w}
    je_tag = await speicher_teile_je_tag(db, anlage, speicher_invs, von, bis)
    return summiere_teile(je_tag.values()) if je_tag and nl_tage <= set(je_tag) else ()


def teile_aus(werte: dict, basis: dict, bestand: Optional[dict] = None) -> Optional[tuple]:
    """Nachtrag N2: die Teile je Speicher EINES Zeitraums aus ``{inv: (Netzladung, Entladung)}`` und ``{inv: (Kapazität,
    η)}`` (``bestand``: Netzstrom je Speicher zu Beginn) — ``None``, wenn ein Speicher mit Netzladung keine Entladung trägt
    (dann teilt der Zeitraum gemeinsam wie bei einem Speicher)."""
    from backend.core.berechnungen.speicher_wirtschaftlichkeit import SpeicherTeil

    if not werte or any(e is None for _nl, e in werte.values()):
        return None
    return tuple(SpeicherTeil(kennung=inv, entladung_kwh=e, netzladung_kwh=nl,
                              wirkungsgrad_prozent=basis.get(inv, (None, 95.0))[1],
                              netz_im_speicher_kwh=(bestand or {}).get(inv, 0.0),
                              kapazitaet_kwh=basis.get(inv, (None, 95.0))[0])
                 for inv, (nl, e) in sorted(werte.items()))


async def speicher_teile_je_tag(db, anlage, speicher_invs, von: date, bis: date) -> dict[date, tuple]:
    """Nachtrag N2: bei mehreren Speichern je Tag die Teile je Speicher (ohne Bestand) — ``speicher_je_geraet_je_tag``
    über ``teile_aus``; Tage ohne vollständige Teile fehlen."""
    from backend.core.investition_kennwerte import aggregiere_speicher_basis

    je = await speicher_je_geraet_je_tag(db, anlage, speicher_invs, von, bis)
    basis = {str(i.id): aggregiere_speicher_basis([i]) for i in speicher_invs}
    return {d: t for d, w in je.items() if (t := teile_aus(w, basis))}
