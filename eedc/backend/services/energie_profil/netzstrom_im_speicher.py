"""Netzstrom im Speicher über die Tage — Teil 2u «Netzstrom über den Speicher» (Regel 2, Gernot 26.11.2026), Kette nach
Nachtrag N3 (R3, Entscheid Master 27.11.2026).

**Regel:** Netzstrom aus dem Speicher ist kein Eigenverbrauch und kein Beitrag zur Autarkie — **auch nicht am
Folgetag** (nachts vor Mitternacht geladen, morgens entladen). Die Teilung der Entladung rechnet der Layer
(``core/berechnungen/speicher_wirtschaftlichkeit.teile_entladung_nach_herkunft``: Netzstrom zuerst, mit η); dieses
Modul führt nur den **Bestand** von Tag zu Tag mit und holt die Eingänge.

**Wie der Bestand entsteht (beim Lesen, kein gespeicherter Wert):** der Netzstrom, der zu Beginn eines Tages D im
Speicher steht, ist der Rest einer Kette ``(Netzladung, Entladung)`` je Tag (``speicher_wirtschaftlichkeit.
netzstrom_bestand``), die mit 0 beginnt an dem Tag, **seit dem bis D so viel entladen wurde, wie der Speicher nutzbar
fasst** — ältere Netzladung kann dann nicht mehr im Speicher stehen (Netzstrom wird zuerst entladen). Ohne gepflegte
Kapazität beginnt sie am ersten Tag mit Netzladung. Der Beginn hängt nur am Tag D, nicht am Fenster der Sicht: die
Tagesliste, ein einzelner Tag, *Cockpit → Tag*, Live und der Monat aus Tagen bekommen für denselben Tag dieselbe Zahl.
Je Speicher gilt das mit seiner Kapazität und seinem η (Nachtrag N2), bei einem Speicher (oder einem Tag ohne Teile je
Speicher) für die Anlage.

**Ein Tag ohne Wert des Netzlade-Zählers** (Lücke) zählt 0 Netzladung und lässt den Bestand stehen; seine Entladung
nimmt wie jede andere zuerst den Netzstrom. Wird ein **früherer** Tag neu gebildet, ändert sich der Bestand der
Folgetage beim nächsten Lesen von selbst (es gibt nichts nachzuschreiben).

**Wie weit zurück gelesen wird** (``lade_netzstrom_kette``): zuerst ``VORLAUF_TAGE`` Tage vor dem ersten gezeigten Tag;
reicht deren Entladung nicht an die Kapazität jedes Speichers, verdoppelt sich der Rückblick, bis sie es tut oder der
erste Tag mit Netzladung erreicht ist (``_erste_tage``, je Anfrage gemerkt — ``db.info`` der Sitzung, nichts darüber hinaus);
ohne gepflegte Kapazität gleich bis dorthin. **N-831 (Laufzeit):** ``_erste_tage`` liest den Netzlade-Zähler erst ab zwei Tagen
vor dem frühesten Stand, den ein Weg des Bereichs-Lesers finden kann (``bereichs_leser.fruehester_stand``: Reihe, MQTT,
Kanal, Beginn der HA-Statistik) — davor hat kein Tag einen Wert, und die Heilung fragte je Tag und Anfrage vergebens.
**Nachtrag N4 (Laufzeit):** je ``(Speicher, Beginn)`` und Aufruf wird die Kette einmal vorwärts gerechnet und für den
nächsten Tag desselben Beginns fortgesetzt — dieselben Schritte, dieselbe Zahl wie ab dem eigenen Beginn (eine Kette ab dem
frühesten Beginn aller Tage wäre es mit Kapazität nicht: ein früherer Beginn trägt einen älteren Bestand weiter).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable, Optional

from backend.core.berechnungen.speicher_wirtschaftlichkeit import netzstrom_bestand
from backend.core.berechnungen.tagesbilanz import TagesBilanz, mit_netzladung
from backend.core.investition_kennwerte import aggregiere_speicher_basis

#: Der erste Rückblick vor dem ersten gezeigten Tag; er verdoppelt sich, bis die Kapazität entladen ist.
VORLAUF_TAGE = 7
#: Kennung der Kette der Anlage (ein Speicher, oder ein Tag ohne Teile je Speicher).
_ANLAGE = ""


def _beginn(tag: date, kapazitaet: Optional[float], entladung: Callable[[date], float], frueheste: date,
            erster_netzladetag: Optional[date]) -> date:
    """Der Tag, an dem die Kette für ``tag`` mit 0 beginnt: der späteste Tag ``s < tag``, seit dem bis zum Vortag so viel
    entladen wurde wie die Kapazität; ohne Kapazität (oder ohne ein solches ``s`` ab ``frueheste``) der erste Tag mit
    Netzladung, höchstens ``frueheste`` zurück."""
    untergrenze = max(frueheste, erster_netzladetag) if erster_netzladetag else frueheste
    if kapazitaet:
        summe, t = 0.0, tag - timedelta(days=1)
        while t >= untergrenze:
            summe += entladung(t) or 0.0
            if summe >= kapazitaet:
                return t
            t -= timedelta(days=1)
    return untergrenze


@dataclass
class NetzstromKette:
    """Die Netzladung je Tag und die Entladung je Tag; der Bestand eines Tages kommt aus seiner eigenen Kette (aufsteigend
    anwenden — die Entladung eines Tages kennt die Kette, sobald seine Bilanz angewandt ist)."""

    netzladung_je_tag: dict[date, float]
    wirkungsgrad_prozent: float
    kapazitaet_kwh: Optional[float]
    #: Nachtrag N2 (die Teilung gilt je Speicher): bei mehreren Speichern je Tag ``{inv: (Netzladung, Entladung)}`` der
    #: Speicher mit Netzlade-Wert (``netzladung_tage.speicher_je_geraet_je_tag``) und je Speicher ``(Kapazität, η)``.
    je_speicher: dict = field(default_factory=dict)
    basis_je_speicher: dict = field(default_factory=dict)
    #: Nachtrag N3: der erste Tag mit Netzladung (Beginn ohne Kapazität) und der früheste Tag, den die Kette kennt.
    erster_netzladetag: Optional[date] = None
    frueheste: Optional[date] = None
    _entladung: dict = field(default_factory=dict)
    #: Nachtrag N4 (Laufzeit): je ``(Speicher, Beginn)`` die Kette, so weit sie gerechnet ist — ``(bis_tag, Bestand zu Beginn
    #: von bis_tag)``. Ein späterer Tag mit demselben Beginn rechnet von dort weiter (dieselben Schritte wie ab dem Beginn).
    _ketten: dict = field(default_factory=dict)
    _rest: float = 0.0
    _rest_je: dict = field(default_factory=dict)
    _letzter: Optional[date] = field(default=None)

    def _frueheste(self, tag: date) -> date:
        return self.frueheste or min([tag, *self._entladung, *self.netzladung_je_tag])

    def bestand_vor(self, tag: date, inv: str = _ANLAGE) -> float:
        """Der Netzstrom im Speicher zu Beginn von ``tag`` (je Speicher ``inv``, sonst der Anlage) — Modul-Docstring."""
        if inv == _ANLAGE:
            nl = lambda t: self.netzladung_je_tag.get(t) or 0.0  # noqa: E731
            entl = lambda t: self._entladung.get(t, 0.0)  # noqa: E731
            kap, eta = self.kapazitaet_kwh, self.wirkungsgrad_prozent
        else:
            nl = lambda t: ((self.je_speicher.get(t) or {}).get(inv) or (0.0, 0.0))[0] or 0.0  # noqa: E731
            entl = lambda t: ((self.je_speicher.get(t) or {}).get(inv) or (0.0, 0.0))[1] or 0.0  # noqa: E731
            kap, eta = self.basis_je_speicher.get(inv, (None, 95.0))
        beginn = _beginn(tag, kap, entl, self._frueheste(tag), self.erster_netzladetag)
        ab, rest = self._ketten.get((inv, beginn), (beginn, 0.0))
        if ab > tag:            # ein früherer Tag als der gerechnete: die Kette ab ihrem Beginn
            ab, rest = beginn, 0.0
        tage = [ab + timedelta(days=i) for i in range((tag - ab).days)]
        rest = netzstrom_bestand(((nl(t), entl(t)) for t in tage), wirkungsgrad_prozent=eta, kapazitaet_kwh=kap,
                                 anfang_kwh=rest)
        self._ketten[(inv, beginn)] = (tag, rest)
        return rest

    def _teile(self, tag: date):
        """Die Teile je Speicher des Tages (``netzladung_tage.teile_aus``) mit dem Bestand je Speicher — ``None``, wenn ein
        Speicher mit Netzladung keine Entladung trägt (dann teilt der Tag wie bei einem Speicher)."""
        from backend.services.monats_fakten.netzladung_tage import teile_aus

        werte = self.je_speicher.get(tag) or {}
        if not werte or len(self.basis_je_speicher) < 2:
            return None
        return teile_aus(werte, self.basis_je_speicher, {inv: self.bestand_vor(tag, inv) for inv in werte})

    def anwenden(self, tag: date, bilanz: TagesBilanz) -> TagesBilanz:
        """Die Tagesbilanz mit der Netzladung des Tages und dem Bestand zu seinem Beginn (``mit_netzladung``); bei mehreren
        Speichern je Speicher (Nachtrag N2). Ein Tag ohne Zählerwert zählt 0 Netzladung, wenn ein Bestand da ist."""
        if self._entladung.get(tag, 0.0) != bilanz.speicher_entladung_kwh:     # ein schon gerechneter Tag ändert sich
            self._ketten = {k: v for k, v in self._ketten.items() if v[0] <= tag}
        self._entladung[tag] = bilanz.speicher_entladung_kwh
        self._letzter = tag
        nl = self.netzladung_je_tag.get(tag)
        teile = self._teile(tag)
        if teile:
            b = mit_netzladung(bilanz, sum(t.netzladung_kwh for t in teile),
                               netz_im_speicher_kwh=sum(t.netz_im_speicher_kwh for t in teile), speicher_teile=teile)
        else:
            vortag = self.bestand_vor(tag)
            if nl is None and vortag <= 0:
                self._rest, self._rest_je = 0.0, {}
                return bilanz
            b = mit_netzladung(bilanz, nl or 0.0, wirkungsgrad_prozent=self.wirkungsgrad_prozent,
                               netz_im_speicher_kwh=vortag, kapazitaet_kwh=self.kapazitaet_kwh)
        self._rest, self._rest_je = b.netzstrom_rest_kwh, dict(b.netzstrom_rest_je_speicher)
        return b

    def vorlaufen(self, tage: list[tuple[date, TagesBilanz]]) -> None:
        """Die Vortage (aufsteigend) nur für die Entladung je Tag durchrechnen."""
        for tag, bilanz in tage:
            self.anwenden(tag, bilanz)

    def _kreise(self) -> list:
        kreise = [(_ANLAGE, self.kapazitaet_kwh, lambda t: self._entladung.get(t, 0.0))]
        for inv, (kap, _eta) in (self.basis_je_speicher.items() if len(self.basis_je_speicher) > 1 else ()):
            kreise.append((inv, kap, lambda t, i=inv: ((self.je_speicher.get(t) or {}).get(i) or (0.0, 0.0))[1] or 0.0))
        return kreise

    def ohne_kapazitaet(self) -> bool:
        """Nachtrag N4 (Laufzeit): ein Speicher (bzw. die Anlage) ohne gepflegte Kapazität — seine Kette beginnt am ersten Tag
        mit Netzladung, der Rückblick reicht immer bis dorthin (``lade_netzstrom_kette`` liest ihn in einem Schritt)."""
        return not all(kap for _inv, kap, _e in self._kreise())

    def _kapazitaet_entladen(self, von: date, ab: date) -> bool:
        """Ob in ``[ab, von)`` jeder Speicher (bzw. die Anlage) seine Kapazität entladen hat — dann beginnt die Kette jedes
        gezeigten Tags im geladenen Rückblick."""
        tage = [ab + timedelta(days=i) for i in range((von - ab).days)]
        return all(kap and sum(e(t) for t in tage) >= kap for _inv, kap, e in self._kreise())


async def _erste_tage(db, anlage, speicher_invs, bis: date) -> tuple[Optional[date], Optional[date]]:
    """``(erster Tag mit Wert, erster Tag mit Netzladung > 0)`` des Netzlade-Zählers bis ``bis`` — über die Geschichte der
    Anlage (``speicher_netzladung_je_tag``) ab zwei Tagen vor dem frühesten Stand, den ein Weg des Bereichs-Lesers finden kann
    (N-831, ``bereichs_leser.fruehester_stand``; ein Tag davor hat keinen Wert, dasselbe Ergebnis wie ab dem ersten Tag der
    Anlage), je Anlage und Anfrage (Sitzung ``db.info``) einmal gelesen."""
    from sqlalchemy import func, select

    from backend.models.tages_energie_profil import TagesZusammenfassung
    from backend.services.monats_fakten.netzladung_tage import NL_FELD, speicher_netzladung_je_tag
    from backend.services.snapshot.bereichs_leser import BEGINN_UNBEKANNT, fruehester_stand

    gemerkt = db.info.setdefault("netzstrom_erste_tage", {})
    schluessel = (anlage.id, tuple(sorted(i.id for i in speicher_invs)), bis)
    if schluessel in gemerkt:
        return gemerkt[schluessel]
    erster_tag = (await db.execute(select(func.min(TagesZusammenfassung.datum)).where(
        TagesZusammenfassung.anlage_id == anlage.id))).scalar_one_or_none()
    ab = min(erster_tag, bis) if erster_tag else None
    if ab is not None:
        beginn = await fruehester_stand(db, anlage, {str(i.id): i for i in speicher_invs}, NL_FELD, bis)
        if beginn is None:
            ab = None
        elif beginn is not BEGINN_UNBEKANNT:
            ab = max(ab, (beginn - timedelta(days=2)).date())
    je_tag = await speicher_netzladung_je_tag(db, anlage, speicher_invs, ab, bis) if ab is not None else {}
    erste = (min(je_tag) if je_tag else None, min((t for t, w in je_tag.items() if w > 0), default=None))
    gemerkt[schluessel] = erste
    return erste


async def lade_netzstrom_kette(db, anlage, speicher_invs, von: date, bis: date) -> Optional[NetzstromKette]:
    """Die Kette für ``[von, bis]``, schon über den Rückblick vor ``von`` gelaufen (Modul-Docstring) — ``None`` ohne
    Speicher mit Werten des Netzlade-Zählers bis ``bis`` (dann rechnet jede Sicht wie bisher). η und Kapazität aus den
    Speichern des Zeitraums (``aggregiere_speicher_basis``: Σ nutzbare Kapazität, kleinster Wirkungsgrad). Der heutige Tag
    hat in den Tagesfenstern keinen rechten Rand — seine Netzladung kommt aus derselben Tages-Umschaltstelle wie
    *Cockpit → Tag* (``tages_eingaenge``)."""
    from backend.services.energie_profil.tage_werte import baue_tage_werte
    from backend.services.monats_fakten.netzladung_tage import speicher_je_geraet_je_tag, speicher_netzladung_je_tag

    if not speicher_invs:
        return None
    heute = date.today()
    erster_wert, erste_nl = await _erste_tage(db, anlage, speicher_invs, bis)
    if erster_wert is None:
        return None
    kapazitaet, eta = aggregiere_speicher_basis(speicher_invs)
    basis = {str(i.id): aggregiere_speicher_basis([i]) for i in speicher_invs}
    kette = NetzstromKette(netzladung_je_tag={}, wirkungsgrad_prozent=eta, kapazitaet_kwh=kapazitaet,
                           basis_je_speicher=basis, erster_netzladetag=erste_nl)
    # Rückblick: so weit, bis jeder Speicher seine Kapazität entladen hat oder der erste Tag mit Netzladung erreicht ist.
    ab, vorlauf = von, []
    if erste_nl is not None and erste_nl < von:
        # ohne Kapazität endet der Rückblick erst am ersten Netzladetag — gleich dorthin (dieselben Tage, ein Lesen)
        tage = (von - erste_nl).days if kette.ohne_kapazitaet() else VORLAUF_TAGE
        while True:
            neu_ab = max(erste_nl, von - timedelta(days=tage))
            vorlauf = await baue_tage_werte(db, anlage, neu_ab, ab - timedelta(days=1), _nur_entladung=True) + vorlauf
            for t, b in vorlauf:
                kette._entladung[t] = b.speicher_entladung_kwh
            if len(speicher_invs) > 1:
                kette.je_speicher.update(await speicher_je_geraet_je_tag(db, anlage, speicher_invs, neu_ab, ab - timedelta(days=1)))
            ab = neu_ab
            if ab <= erste_nl or kette._kapazitaet_entladen(von, ab):
                break
            tage *= 2
    kette.frueheste = ab
    je_tag = await speicher_netzladung_je_tag(db, anlage, speicher_invs, ab, bis)
    # Nur mit Werten des Zählers in den Vortagen (sonst trüge jede Anlage ohne Zähler einen Tagesabruf je Anfrage; ein am
    # selben Tag zugeordneter Zähler zählt ab dem Folgetag).
    if von <= heute <= bis and heute not in je_tag:
        wert = await _netzladung_heute(db, anlage, heute)
        if wert is not None:
            je_tag[heute] = wert
    kette.netzladung_je_tag = je_tag
    if len(speicher_invs) > 1:
        kette.je_speicher.update(await speicher_je_geraet_je_tag(db, anlage, speicher_invs, von, bis))
        # H65 = A (Abschnitt 4a): der heutige Tag hat im Bereichs-Leser keinen rechten Rand — die Teile je Speicher kommen
        # aus denselben Quellen wie Live «Auf einen Blick», damit Tag und Live dieselbe Teilung zeigen.
        if heute in je_tag and heute not in kette.je_speicher and von <= heute <= bis:
            heute_je = await _speicher_heute_je(db, anlage, heute)
            if heute_je:
                kette.je_speicher[heute] = heute_je
    kette._entladung.clear()
    kette._ketten.clear()
    kette.vorlaufen(vorlauf)
    return kette


async def netzstrom_der_tage(db, anlage, speicher_invs, von: date, bis: date) -> Optional[float]:
    """Nachtrag N3 (R2, Entscheid Master 27.11.2026): der Netzstrom über den Speicher eines Zeitraums ohne Abschluss als
    **Σ der Tages-Teilungen** — dieselbe Kette und dieselben Tagesbilanzen wie die Tagesliste (``baue_tage_werte``).
    ``None`` ohne Kette oder ohne einen Tag mit Teilung."""
    from backend.services.energie_profil.tage_werte import baue_tage_werte

    if bis < von:
        return None
    kette = await lade_netzstrom_kette(db, anlage, speicher_invs, von, bis)
    if kette is None:
        return None
    werte = [kette.anwenden(t, b).netzstrom_ueber_speicher_kwh
             for t, b in await baue_tage_werte(db, anlage, von, bis, _nur_bilanzen=True)]
    werte = [w for w in werte if w is not None]
    return sum(werte) if werte else None


async def _netzladung_heute(db, anlage, tag: date) -> Optional[float]:
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.energie_profil.kanal_stunden import tages_eingaenge

    invs = (await db.execute(select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()
    eingaenge = await tages_eingaenge(db, anlage, {str(i.id): i for i in invs}, tag)
    return eingaenge.detail.werte.get("speicher_ladung_netz_kwh")


async def _netzladung_heute_je(db, anlage, tag: date) -> dict:
    """Nachtrag N2: die Netzladung des Tages je Speicher (``werte_je_inv`` derselben Tages-Umschaltstelle)."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.energie_profil.kanal_stunden import tages_eingaenge

    invs = (await db.execute(select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()
    eingaenge = await tages_eingaenge(db, anlage, {str(i.id): i for i in invs}, tag)
    return dict(eingaenge.detail.werte_je_inv.get("speicher_ladung_netz_kwh") or {})


async def _speicher_heute_je(db, anlage, tag: date) -> dict:
    """H65 = A: am laufenden Tag je Speicher mit Netzlade-Wert ``(Netzladung, Entladung)`` — die Netzladung aus der
    Tages-Umschaltstelle (``_netzladung_heute_je``, wie Live), die Entladung aus den Tages-kWh von Live
    (``batterie_<id>_entladung``, ``LivePowerService.heute_kwh``). ``{}`` ohne Netzladung je Speicher."""
    from backend.services.live_power_service import get_live_power_service

    nl = await _netzladung_heute_je(db, anlage, tag)
    if not nl:
        return {}
    kwh = await get_live_power_service().heute_kwh(anlage, db)
    return {inv: (wert, kwh.get(f"batterie_{inv}_entladung")) for inv, wert in nl.items()}


@dataclass(frozen=True)
class NetzstromTag:
    """Die Eingänge der Teilung für EINEN Tag (Live «Auf einen Blick», heute und gestern)."""

    netzladung_kwh: float
    netz_im_speicher_vortag_kwh: float
    wirkungsgrad_prozent: float
    kapazitaet_kwh: Optional[float]
    #: Nachtrag N2 (die Teilung gilt je Speicher): bei mehreren Speichern je Speicher die Netzladung des Tages, der
    #: Netzstrom vom Vortag und ``(Kapazität, η)`` — die Entladung je Speicher bringt der Leser (Live: ``batterie_<id>``).
    netzladung_je_speicher: dict = field(default_factory=dict)
    rest_vortag_je_speicher: dict = field(default_factory=dict)
    basis_je_speicher: dict = field(default_factory=dict)

    def teile(self, entladung_je_speicher: dict):
        """Die Teile je Speicher mit der Entladung je Speicher ``{inv: kWh}`` (``netzladung_tage.teile_aus``) — ``None``
        bei einem Speicher oder ohne Entladung eines Speichers mit Netzladung."""
        from backend.services.monats_fakten.netzladung_tage import teile_aus

        if len(self.basis_je_speicher) < 2 or not self.netzladung_je_speicher:
            return None
        return teile_aus({inv: (nl, entladung_je_speicher.get(inv)) for inv, nl in self.netzladung_je_speicher.items()},
                         self.basis_je_speicher, self.rest_vortag_je_speicher)


#: Live fragt alle paar Sekunden — je (Anlage, Tag) gemerkt: der heutige Tag fünf Minuten, ein vergangener bis zum
#: nächsten Tag (die Kette des Vortags ändert sich nur, wenn ein Tag neu gebildet wird).
_GEMERKT: dict[tuple[int, date], tuple[float, Optional[NetzstromTag]]] = {}
_MERKEN_HEUTE_S = 300.0


async def netzstrom_fuer_tag(db, anlage, tag: date) -> Optional[NetzstromTag]:
    """Netzladung des Tages und Netzstrom vom Vortag — dieselbe Kette wie *Cockpit → Tag* (``baue_tage_werte``);
    ``None`` ohne Speicher mit Netzlade-Zähler oder ohne Wert des Tages."""
    import time

    from sqlalchemy import select

    from backend.models.investition import Investition

    jetzt = time.monotonic()
    schluessel = (anlage.id, tag)
    alt = _GEMERKT.get(schluessel)
    if alt is not None and (tag < date.today() or jetzt - alt[0] < _MERKEN_HEUTE_S):
        return alt[1]
    speicher = [i for i in (await db.execute(select(Investition).where(
        Investition.anlage_id == anlage.id, Investition.typ == "speicher"))).scalars().all() if i.ist_aktiv_an(tag)]
    kette = await lade_netzstrom_kette(db, anlage, speicher, tag, tag)
    ergebnis: Optional[NetzstromTag] = None
    if kette is not None and (tag in kette.netzladung_je_tag or kette.bestand_vor(tag) > 0):
        # Nachtrag N3 (R3): der Bestand zu Beginn des Tages aus seiner eigenen Kette (wie jede Sicht); bei mehreren
        # Speichern die Netzladung je Speicher (heute aus derselben Umschaltstelle wie *Cockpit → Tag*) und der Bestand je
        # Speicher.
        je = ({inv: nl for inv, (nl, _e) in (kette.je_speicher.get(tag) or {}).items()}
              or (await _netzladung_heute_je(db, anlage, tag) if len(kette.basis_je_speicher) > 1 else {}))
        ergebnis = NetzstromTag(netzladung_kwh=kette.netzladung_je_tag.get(tag) or 0.0,
                                netz_im_speicher_vortag_kwh=kette.bestand_vor(tag),
                                wirkungsgrad_prozent=kette.wirkungsgrad_prozent, kapazitaet_kwh=kette.kapazitaet_kwh,
                                netzladung_je_speicher=je,
                                rest_vortag_je_speicher={inv: kette.bestand_vor(tag, inv) for inv in je},
                                basis_je_speicher=kette.basis_je_speicher)
    if len(_GEMERKT) > 256:
        _GEMERKT.clear()
    _GEMERKT[schluessel] = (jetzt, ergebnis)
    return ergebnis
