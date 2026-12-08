"""Gemessener Verbrauch je Betriebsart — Gerät oder Innengeräte (#263).

**Wozu diese Datei.** Seit der Konzept-Fassung vom 2026-08-21 kann eine
Split-Klimaanlage ihren Verbrauch je Betriebsart **gemessen** mitbringen, statt
ihn eedc aus dem Betriebsmodus ableiten zu lassen: vier Zähler (Heizen ·
Kühlen · Lüften · Entfeuchten), am Gerät oder je Innengerät. Wer sie in Home
Assistant nicht direkt bekommt, baut sie sich mit einem **Utility Meter** und
einem Tarif je Betriebsart.

**Die eine Regel, und sie steht nur hier** (ADR-001 — eine Auflösung ist eine
Formel, kein Routen-Detail). Seit N-845 (7.12.2026) steht hier auch die
Zusammenführung mit der Ableitung aus dem Betriebsmodus: **der Zähler ersetzt
seine Betriebsart, die Ableitung bleibt** ({@link modus_strom_zeile}). Die
Auflösung je Feld:

1. **Das Gerätefeld gewinnt.** Wer den ganzen Verbrauch einer Betriebsart an
   einem Zähler hat, hat die vollständigere Zahl — die Innengeräte sind dann
   die Aufschlüsselung, nicht die Summe.
2. **Sonst die Summe der Innengeräte.**
3. **Sonst nichts** (``None``, nicht ``0.0``): „kein Zähler" und „Zähler stand
   auf null" sind verschiedene Aussagen. Ein ``0.0`` an dieser Stelle
   verdrängte die abgeleitete Aufteilung und ersetzte sie durch eine Null —
   die F-42-Klasse.

⛔ **Gerätefeld und Innengeräte werden NIE addiert.** Beide beschreiben
dieselbe Menge auf verschiedenen Ebenen; sie zu summieren wäre die
Doppelzählungs-Klasse, die uns beim BKW, beim Speicher und beim
Wallbox/E-Auto-Pool je einmal getroffen hat.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from backend.core.betriebsmodus import (
    BETRIEBSART_NUTZENERGIE_FELD,
    BETRIEBSART_STROM_FELD,
    ENTFEUCHTEN,
    HEIZEN,
    KUEHLEN,
    LUEFTEN,
    MESSBARE_MODI,
    MODUS_ABDECKUNG_FELD,
    MODUS_STROM_FELD,
    WARMWASSER,
)
from backend.core.berechnungen.waerme_verteilung import HERKUNFT_ABGELEITET, HERKUNFT_GEMESSEN, falte_herkunft
from backend.core.field_definitions import basis_feld_key

__all__ = [
    "MODI_OHNE_BEWERTETE_NUTZENERGIE",
    "betriebsart_strom_kwh",
    "betriebsart_strom_felder_belegt",
    "betriebsart_nutzenergie_kwh",
    "funktionsfremd_abzug_kwh",
    "gemessene_teile",
    "geraetefeld_oder_innengeraete",
    "hat_gemessene_betriebsart",
    "herkunft_je_betriebsart",
    "ModusStromZeile",
    "abgeleiteter_heizstrom_kwh",
    "ableitung_neben_zaehlern",
    "aufteilung_gespeichert",
    "modus_strom_zeile",
    "NutzenergieOhneKennzahl",
    "summanden_gelten",
    "nutzenergie_ohne_kennzahl_kwh",
]


#: Die Betriebsarten **ohne bewertete Nutzenergie** — Kühlen · Lüften ·
#: Entfeuchten (SOLL §3.2a/**E4**). Ihr Strom ist der Nenner-Abzug einer
#: Arbeitszahl ({@link ModusStromZeile.funktionsfremd_kwh}) und — auf der
#: Zuordnungs-Ebene — der Teil der Betriebsart-Zähler, der **neben** den
#: Summanden-Achsen steht statt darin (W-16).
#:
#: ⛔ **Sie stehen als Liste hier und nicht dreimal ausgeschrieben.** Bis zum
#: 15.09.2026 gab es nur die Summe; mit R-1 fragt auch die Beitragsschicht des
#: Tages nach **genau diesen drei**, und eine zweite Aufzählung daneben wäre die
#: Bauform, an der W-14 entstanden ist.
MODI_OHNE_BEWERTETE_NUTZENERGIE: tuple[str, ...] = (KUEHLEN, LUEFTEN, ENTFEUCHTEN)

#: Die Betriebsarten, die der aus dem Betriebsmodus **abgeleitete** Split trägt (N-336) — Lüften und Entfeuchten gibt er
#: nicht her (F7: sie erscheinen nur mit Zähler).
_ABGELEITETE_MODI: tuple[str, ...] = (HEIZEN, WARMWASSER, KUEHLEN)


def _aufgeloest(daten: Optional[dict], basis_feld: str) -> Optional[float]:
    """Gerätefeld, sonst Σ Innengeräte, sonst ``None`` — siehe Modul-Kopf."""
    if not isinstance(daten, dict):
        return None

    direkt = daten.get(basis_feld)
    if direkt is not None:
        try:
            return float(direkt)
        except (TypeError, ValueError):
            return None

    summe = 0.0
    gefunden = False
    for key, wert in daten.items():
        if wert is None or key == basis_feld:
            continue
        if basis_feld_key(key) != basis_feld:
            continue
        try:
            summe += float(wert)
        except (TypeError, ValueError):
            continue
        gefunden = True
    return summe if gefunden else None


def geraetefeld_oder_innengeraete(
    daten: Optional[dict], basis_feld: str,
) -> Optional[float]:
    """Die Auflösungsregel für **ein** Feld, das es auch je Innengerät gibt.

    Öffentlicher Name für {@link _aufgeloest} — für Leser, die dieselbe Frage an
    **anderen** Daten stellen als an einer IMD-Zeile: der Tagespfad
    (``snapshot/aggregator.py::get_tagesdetail_kwh``) und der Bereichs-Leser
    fragen sie an den Tages-Diffs der Zähler (Konzept Wärme/Klima §8,
    Bauschnitt 6 — die Kälte je Tag). Die Regel selbst bleibt damit hier und
    nur hier: Gerätefeld, sonst Σ Innengeräte, sonst ``None``, **nie addiert**.
    """
    return _aufgeloest(daten, basis_feld)


def betriebsart_strom_kwh(daten: Optional[dict], modus: str) -> Optional[float]:
    """Gemessener **Strom**verbrauch dieser Betriebsart, oder ``None``."""
    feld = BETRIEBSART_STROM_FELD.get(modus)
    return _aufgeloest(daten, feld) if feld else None


def betriebsart_nutzenergie_kwh(daten: Optional[dict], modus: str) -> Optional[float]:
    """Gemessene **abgegebene Nutzenergie** dieser Betriebsart, oder ``None``."""
    feld = BETRIEBSART_NUTZENERGIE_FELD.get(modus)
    return _aufgeloest(daten, feld) if feld else None


def betriebsart_strom_felder_belegt(
    kandidaten, ist_belegt, *, modi=MESSBARE_MODI,
) -> list[str]:
    """Die Betriebsart-Strom-**Feldnamen**, die für dieses Gerät einen Zähler
    tragen — Gerätefeld schlägt Innengeräte, je Betriebsart (K2 auf der
    **Zuordnungs**-Ebene).

    ⭐ **Warum das hierher gehört und nicht in die Beitragsschicht** (R-1,
    15.09.2026): Es ist dieselbe Regel, die {@link _aufgeloest} auf der
    **Werte**-Ebene anwendet — *Gerätefeld, sonst Σ Innengeräte, nie beides*.
    Der Tag fragt sie an der Zuordnung (*„ist ein Zähler da?"*), der Monat an der
    Zeile (*„steht ein Wert?"*); die Regel steht deshalb einmal hier und nicht
    zweimal (F-56).

    Args:
        kandidaten: alle Feldnamen, die dieses Gerät tragen **kann** — inklusive
            der Innengerät-Kopien mit ``-<id>``-Suffix
            (``snapshot/keys.zaehler_feld_kandidaten``).
        ist_belegt: ``feld -> bool`` — trägt dieses Feld einen Zähler?
        modi: welche Betriebsarten gefragt sind. Default **alle messbaren**
            (K3 Regel 4: sie sind zusammen die Menge). Die Summanden-Lage fragt
            nur nach {@link MODI_OHNE_BEWERTETE_NUTZENERGIE} — dort steht
            ``betriebsart_strom_heizen_kwh`` **in** ``strom_heizen_kwh``, und
            beide zu nehmen wäre Doppelzählung (W-16/W-16b).

    Returns:
        Sortierte Feldnamen; leer, wenn kein Betriebsart-Zähler zugeordnet ist.
    """
    treffer: list[str] = []
    for modus in modi:
        basis = BETRIEBSART_STROM_FELD.get(modus)
        if not basis:
            continue
        if ist_belegt(basis):
            treffer.append(basis)
            continue
        treffer.extend(sorted(
            k for k in kandidaten
            if k != basis and basis_feld_key(k) == basis and ist_belegt(k)
        ))
    return treffer


def hat_gemessene_betriebsart(daten: Optional[dict]) -> bool:
    """Bringt diese Zeile **irgendeinen** gemessenen Betriebsart-Strom mit?

    Seit N-845 heißt ``True`` nur noch «mindestens ein Zähler» (``ModusStromZeile.gemessen``): welche Betriebsart er
    ersetzt, entscheidet {@link modus_strom_zeile} je Betriebsart; die übrigen bleiben aus dem Betriebsmodus.

    ⚠ Bewusst nur der **Strom**: die Nutzenergie ist eine andere Größe und
    verdrängt keine Stromaufteilung.
    """
    return any(
        betriebsart_strom_kwh(daten, modus) is not None for modus in MESSBARE_MODI
    )


@dataclass(frozen=True)
class ModusStromZeile:
    """Die Betriebsart-Aufteilung **einer** IMD-Zeile — mit ihrer Herkunft.

    ``gemessen`` sagt «mindestens ein Betriebsart-Zähler»; ``gemessene_modi``
    nennt, welche Betriebsart gemessen ist — die übrigen kommen seit N-845 aus
    dem Betriebsmodus (der Zähler ersetzt seine Betriebsart, die Ableitung
    bleibt; {@link modus_strom_zeile}).

    ⭐ **Die zwei Wege können verschieden viel — und zwar in BEIDE Richtungen.**
    Die Zeile bildet ab, was ein **Zähler** hergibt: vier Betriebsarten
    (``MESSBARE_MODI``). Der aus dem Modus-Signal *abgeleitete* Split kann
    dagegen Heizen, **Warmwasser** und Kühlen (``AUFGETEILTE_MODI``).

    * ``lueften_kwh``/``entfeuchten_kwh`` bleiben im abgeleiteten Zweig 0 — ein
      Modus-Signal gibt sie nicht her.
    * ``warmwasser_kwh`` kommt im **gemessenen** Zweig nur aus dem Summanden
      ``strom_warmwasser_kwh`` — einen Betriebsart-Zähler dafür gibt es nicht
      (Begründung bei ``MESSBARE_MODI``); ohne getrennte Strommessung bleibt es
      dort 0 (N-766, s. {@link summanden_gelten}).

    **Beides ist keine Lücke, sondern die Aussage:** jeder Weg trägt, was er
    wissen kann. ⚠ Bis zum 27.08.2026 stand hier *„nur Heizen und Kühlen …
    belegt durch D11"* — richtig für die Split-Klimaanlage, für die #263
    geschrieben ist, und unhaltbar als Satz über die ganze Fläche (N-336).

    Bis zum 26.08.2026 las auch der **gemessene** Zweig nur zwei der vier
    Felder. Wer einen Lüftungs- oder Entfeuchtungs-Zähler zuordnete, sah seine
    Kilowattstunden **nirgends** — sie fielen stumm unter „nicht aufgeteilt",
    obwohl die Registry das Feld anbietet und der Anwender es gepflegt hat.
    Das ist die P-6-Falle: ein Angebot, das niemand einlösen kann.
    """

    heizen_kwh: float
    kuehlen_kwh: float
    #: **Mindestens ein Betriebsart-Zähler** trägt einen Wert in der Zeile (N-845, F6: die Bedeutung bleibt — Tore und
    #: K3-Stufe lesen sie unverändert). Seit N-845 heißt das nicht mehr «alles gemessen»: welche Betriebsart gemessen
    #: ist, sagt {@link ist_gemessen}.
    gemessen: bool

    def ist_gemessen(self, modus: str) -> bool:
        """Kommt der Wert dieser Betriebsart aus einem **Zähler** (sonst aus dem Betriebsmodus abgeleitet)? — N-845.

        ``gemessene_modi`` nennt die Betriebsarten mit Zählerwert; fehlt die Angabe (eine Übergabeform, die nur
        ``gemessen`` kennt), gilt wie bis N-845 «alles oder nichts» nach ``gemessen``.
        """
        if self.gemessene_modi is None:
            return self.gemessen
        return modus in self.gemessene_modi

    def _gemessen_kwh(self, modus: str, wert: float) -> float:
        return wert if self.ist_gemessen(modus) else 0.0

    @property
    def funktionsfremd_gemessen_kwh(self) -> float:
        """Der **gemessene** Teil von Kühlen · Lüften · Entfeuchten (N-845, F9) — was in der Stufe «fein» im Nenner steht
        (W-16: ein Zähler steht *neben* den Summanden; ein abgeleiteter Teil verteilt sie nur)."""
        je_modus = {
            KUEHLEN: self._gemessen_kwh(KUEHLEN, self.kuehlen_kwh),
            LUEFTEN: self._gemessen_kwh(LUEFTEN, self.lueften_kwh),
            ENTFEUCHTEN: self._gemessen_kwh(ENTFEUCHTEN, self.entfeuchten_kwh),
        }
        return sum(je_modus[m] for m in MODI_OHNE_BEWERTETE_NUTZENERGIE)

    @property
    def hat_aufteilung(self) -> bool:
        """Trägt die Zeile überhaupt eine Aufteilung — gemessen oder abgeleitet?"""
        return self.gemessen or self.abdeckung_h > 0

    @property
    def gemessene_summe_kwh(self) -> float:
        """Σ **aller** Betriebsart-Ströme dieser Zeile — die Menge in K3-Stufe 4.

        ⚠ **Nur im gemessenen Zweig eine Menge.** Im abgeleiteten Zweig
        *verteilt* der Split eine Menge, die schon woanders steht; ihn hier zu
        summieren gäbe sie ein zweites Mal (W-16b). Der einzige Aufrufer
        ({@link backend.core.field_definitions.wp_strom_aufteilung}) fragt
        deshalb vorher ``gemessen``.

        ⭐ **Warum sie neben ``funktionsfremd_kwh`` steht und nicht darin.** Jene
        Eigenschaft beantwortet *„welcher Teil hat keine bewertete
        Nutzenergie?"* (E4, der Nenner-Abzug); diese beantwortet *„wie viel hat
        das Gerät insgesamt verbraucht?"* (K1/R-1). Zwei Fragen, zwei Namen —
        sie zu einer zu falten wäre die F-56-Form.

        ⭐ **N-845 (W7): nur die gemessenen Teile.** Steht neben einem Zähler eine abgeleitete Betriebsart in der Zeile,
        ist sie eine Verteilung des Stroms und keine Menge daneben — sie mitzuzählen ließe Menge, Kosten und CO₂ um den
        abgeleiteten Teil wachsen.
        """
        return (
            self._gemessen_kwh(HEIZEN, self.heizen_kwh)
            + self._gemessen_kwh(WARMWASSER, self.warmwasser_kwh)
            + self.funktionsfremd_gemessen_kwh
        )

    @property
    def funktionsfremd_kwh(self) -> float:
        """Strom in Funktionen **ohne bewertete Nutzenergie** — der JAZ-Nenner-Abzug.

        ⭐ **Die eine Stelle, die sagt, was „funktionsfremd" heißt** (ADR-001:
        eine Auflösung ist eine Formel, kein Routen-Detail). Bis zum 26.08.2026
        stand dafür an vier Aufrufern der Kühlstrom **direkt** — der Docstring
        von ``arbeitszahl`` nannte ihn ausdrücklich *„heute der Kühlbetrieb"*,
        und genau dieses „heute" tritt hier ein.

        **Warum Lüften und Entfeuchten dazugehören:** Sie sind nach Konzept
        §2.3/**E4** *erfassbar, aber keine bewertete Funktion* — sie erzeugen
        keine Wärme, die in einem Wärmemengenzähler landet. Stünde ihr Strom im
        Nenner, drückte er die Arbeitszahl aus demselben Grund wie der
        Kühlstrom vor W-14: **ein Kategorienfehler, kein Messfehler.**

        ⛔ **`warmwasser_kwh` gehört NICHT dazu — das ist die Falle von N-336.**
        Warmwasser sieht in dieser Zeile aus wie Kühlen, Lüften und Entfeuchten:
        eine Betriebsart neben dem Heizen. Es ist aber die einzige davon, die
        eine **bewertete Nutzenergie** erzeugt — sie steht in ``warmwasser_kwh``
        und geht über ``waerme_gesamt_kwh`` in den **Zähler** desselben
        Quotienten ein. Zöge man ihren Strom aus dem Nenner, stünde die
        Warmwasser-Wärme oben und ihr Strom nirgends: **die Arbeitszahl jeder
        Brauchwasser-Wärmepumpe stiege ohne einen einzigen neuen Messwert.**

        ⭐ Die Trennlinie ist damit nicht *„Heizen gegen den Rest"*, sondern die
        des SOLL §3.2a: **hat diese Funktion ein Q?** Heizen und Warmwasser
        haben eins, Kühlen hat eins (Kälte, nur selten gemessen — s.
        ``arbeitszahl_kuehlen``), Lüften und Entfeuchten haben keins.

        ⚠ **Abgezogen, nicht gesperrt.** Die Mengen bleiben unverändert in
        allen Bilanzen und Kosten; es ändert sich allein der Nenner der
        Kennzahl.
        """
        je_modus = {
            KUEHLEN: self.kuehlen_kwh,
            LUEFTEN: self.lueften_kwh,
            ENTFEUCHTEN: self.entfeuchten_kwh,
        }
        return sum(je_modus[m] for m in MODI_OHNE_BEWERTETE_NUTZENERGIE)

    #: Stunden mit gültigem Modus-Signal, aus der Zeile übernommen.
    abdeckung_h: float = 0.0

    #: Nur im **gemessenen** Zweig belegt — der abgeleitete Split kennt sie
    #: nicht (s. Klassen-Docstring).
    lueften_kwh: float = 0.0
    entfeuchten_kwh: float = 0.0

    #: Abgeleitet aus dem Modus (N-336) ODER gemessen aus dem Summanden
    #: ``strom_warmwasser_kwh`` (N-766, nur bei getrennter Strommessung, s.
    #: {@link summanden_gelten}). Einen Betriebsart-Zähler für Warmwasser gibt
    #: es nicht; die *Arbeitszahl Warmwasser* liest ihren Nenner weiter direkt
    #: aus ``strom_warmwasser_kwh`` — eine andere Frage.
    warmwasser_kwh: float = 0.0

    #: N-845 (F6): die Betriebsarten mit **Zählerwert** in der Zeile. ``None`` = Übergabeform ohne Angabe (dann «alles
    #: oder nichts» nach ``gemessen``, {@link ist_gemessen}). Für Menge (W7), Nenner-Abzug (F9) und das Etikett je
    #: Betriebsart ({@link herkunft_je_betriebsart}, N-845 Schnitt 2).
    gemessene_modi: Optional[frozenset] = None


def summanden_gelten(params: Optional[dict]) -> bool:
    """Sind ``strom_heizen_kwh``/``strom_warmwasser_kwh`` dieses Geräts **Summanden** (N-766)?

    Das Kennzeichen ``getrennte_strommessung`` — dieselbe Frage, die
    ``field_definitions/wp_strom.py::wp_strom_aufteilung`` vor der K3-Stufe und
    ``waerme_verteilung.verteile_geraet_strom`` vor der Summanden-Familie stellt.
    Ohne Kennzeichen sind die Felder keine Summanden (ein alter Wert in der
    Zeile nach dem Abschalten) und gehen nicht in die Betriebsart-Aufteilung.
    """
    return bool((params or {}).get("getrennte_strommessung"))


def _summand(daten: dict, feld: str) -> Optional[float]:
    wert = daten.get(feld)
    if wert is None:
        return None
    try:
        return float(wert)
    except (TypeError, ValueError):
        return None


def _zaehler_je_betriebsart(
    daten: dict, betriebsart: dict[str, Optional[float]], summanden_zaehlen: bool,
) -> dict[str, float]:
    """Je Betriebsart der **Zählerwert** der Zeile (``is not None``; 0,0 ist eine Messung) — leer ohne jeden
    Betriebsart-Zähler.

    ``betriebsart``: die vier Betriebsart-Zähler, vom Aufrufer über ``betriebsart_strom_kwh`` gelesen (Gerätefeld, sonst
    Σ Innengeräte; Reihenfolge ``MESSBARE_MODI``). ⭐ **N-766 (Summanden-Tor, unverändert, F4):** mit
    getrennter Strommessung (``summanden_zaehlen``) und **mindestens einem** Betriebsart-Zählerwert in der Zeile zählen
    ``strom_heizen_kwh`` (falls kein Heizen-Zähler) und ``strom_warmwasser_kwh`` als Zähler mit. Ohne Betriebsart-Zähler
    bleiben die Summanden draußen — die Lage «getrennte Strommessung + Modus, kein Kühl-Zähler» rechnet wie bisher.
    """
    zaehler: dict[str, float] = {m: w for m, w in betriebsart.items() if w is not None}
    if not zaehler:
        return {}
    if summanden_zaehlen:
        if HEIZEN not in zaehler and (heizen := _summand(daten, "strom_heizen_kwh")) is not None:
            zaehler[HEIZEN] = heizen
        if (warmwasser := _summand(daten, "strom_warmwasser_kwh")) is not None:
            zaehler[WARMWASSER] = warmwasser
    return zaehler


def _zeile_aus(werte: dict[str, float], *, zaehler: dict[str, float], abdeckung: float) -> ModusStromZeile:
    return ModusStromZeile(
        heizen_kwh=werte.get(HEIZEN, 0.0),
        kuehlen_kwh=werte.get(KUEHLEN, 0.0),
        lueften_kwh=werte.get(LUEFTEN, 0.0),
        entfeuchten_kwh=werte.get(ENTFEUCHTEN, 0.0),
        warmwasser_kwh=werte.get(WARMWASSER, 0.0),
        gemessen=bool(zaehler),
        abdeckung_h=abdeckung,
        gemessene_modi=frozenset(zaehler),
    )


def gemessene_teile(daten: Optional[dict], *, summanden_zaehlen: bool = False) -> ModusStromZeile:
    """Nur die **Zähler** einer Zeile, ohne jede Ableitung — der Zweig, den es bis N-845 «gemessen» hieß.

    Gebraucht von ``field_definitions.wp_strom_aufteilung`` (Menge, K3-Stufe, feine Summe): sie fragen nach Messungen,
    nie nach der Ableitung (W7), und dürfen {@link modus_strom_zeile} nicht rufen — die braucht für den Deckel die Menge
    der Zeile von ihnen.
    """
    daten = daten if isinstance(daten, dict) else {}
    betriebsart = {modus: betriebsart_strom_kwh(daten, modus) for modus in MESSBARE_MODI}
    zaehler = _zaehler_je_betriebsart(daten, betriebsart, summanden_zaehlen)
    return _zeile_aus(dict(zaehler), zaehler=zaehler, abdeckung=_zahl(daten.get(MODUS_ABDECKUNG_FELD)))


def _strom_der_zeile(daten: dict, summanden_zaehlen: bool) -> float:
    """Die Menge der Zeile, wenn der Aufrufer sie nicht nennt — dieselbe Vorrangkette wie überall (K1/K3,
    ``wp_strom_aufteilung``), mit dem Kennzeichen, das ``summanden_zaehlen`` trägt."""
    from backend.core.field_definitions.wp_strom import wp_strom_aufteilung

    return wp_strom_aufteilung(daten, {"getrennte_strommessung": summanden_zaehlen}).menge_kwh


def _abgeleitet_gedeckelt(abgeleitet: dict[str, float], frei_kwh: float) -> dict[str, float]:
    """Deckel (F3): Σ abgeleitet ≤ ``frei_kwh`` — darüber anteilig gekürzt, nie verworfen."""
    summe = sum(abgeleitet.values())
    if summe <= frei_kwh or summe <= 0:
        return abgeleitet
    faktor = frei_kwh / summe
    return {m: v * faktor for m, v in abgeleitet.items()}


def modus_strom_zeile(
    daten: Optional[dict], *, summanden_zaehlen: bool = False, strom_kwh: Optional[float] = None,
) -> ModusStromZeile:
    """**Der Zähler ersetzt seine Betriebsart, die Ableitung bleibt** (N-845, Gegenentwurf Punkt 1; bis dahin «gemessen
    schlägt abgeleitet, ganz oder gar nicht je Zeile», F-56).

    Je Gerät und Zeile (ein Tag, ein Monat ohne Abschluss, eine gespeicherte Monatszeile):

    * **(a)** Eine Betriebsart mit Zählerwert (``is not None``; Gerätefeld, sonst Σ Innengeräte) zeigt den Zählerwert —
      ihre Ableitung wird nicht gelesen. Summanden zählen als Zähler nur über das Tor von N-766
      ({@link _zaehler_je_betriebsart}).
    * **(b)** Heizen, Warmwasser und Kühlen ohne Zählerwert zeigen den abgeleiteten Wert der Zeile (``modus_strom_*``),
      unverändert wie ohne Zähler. Lüften und Entfeuchten erscheinen nur mit Zähler (F7).
    * **(c)** Deckel: Σ abgeleitet ≤ max(0, Strom der Zeile − Σ Zähler); darüber anteilig gekürzt. Zählerwerte werden nie
      verändert.
    * **(d)** Nicht aufgeteilt = Strom − Σ Zähler − Σ abgeleitet (bilden die Leser aus den Teilmengen).
    * **(e)** Übersteigen die Zähler **allein** den Strom, bleibt für die Ableitung nichts frei (Deckel auf
      max(0, …)): die Zeile zeigt nur die Zähler, der Widerspruch bleibt dem Leser sichtbar. Eine eigene Toleranz
      braucht die Zeile dafür nicht — bis N-845 Schnitt 2 stand hier ein Zweig «Zähler > Strom + 0,5 kWh ⇒ keine
      Ableitung», der dieselben Zahlen lieferte wie der Deckel (Nachmessung B6); am **Tag** prüft
      ``tages_stapel._beitrag_mit_zaehler`` die Toleranz gegen den Tagesstrom.

    ``strom_kwh``: der Strom der Zeile, wie der Aufrufer ihn als Bezug liest (Tag: der Tagesstrom des Geräts; Monat: die
    K3-Menge). Ohne Angabe die Menge der Zeile selbst ({@link _strom_der_zeile}). Gebraucht nur, wenn neben einem
    Zähler eine Ableitung steht.

    Ohne jeden Betriebsart-Zähler unverändert der abgeleitete Zweig (``gemessen=False``). ``gemessen`` heißt weiter
    «mindestens ein Betriebsart-Zähler» (F6); welche Betriebsart gemessen ist, nennt ``gemessene_modi``.

    HA-Kompatibilität: der gemessene Teil ist der Zuwachs des Sensors, wie Home Assistant ihn zeigt — kein Quellwert
    wird verteilt, ersetzt oder gekürzt. Nachvollziehbarkeit: «Kühlen = mein Zähler. Heizen und Warmwasser = dieselben
    Zahlen wie ohne Zähler, zusammen höchstens Strom minus Zähler.»

    Die Regel steht **nur hier** (F-56: eine Weiche, die an zwei Stellen nachgebaut wird, driftet) — Monats-Fakten,
    Tagesstapel, Stunden, HA-/MQTT-Export und Daten-Checker rufen sie.
    """
    daten = daten if isinstance(daten, dict) else {}
    abdeckung = _zahl(daten.get(MODUS_ABDECKUNG_FELD))
    # Die vier Betriebsart-Zähler liest die Weiche selbst (`feld_auswertungen`: Leser je Feld), in der Reihenfolge von
    # `MESSBARE_MODI`; der Helfer wendet nur noch das Summanden-Tor an.
    betriebsart = {
        HEIZEN: betriebsart_strom_kwh(daten, HEIZEN),
        KUEHLEN: betriebsart_strom_kwh(daten, KUEHLEN),
        LUEFTEN: betriebsart_strom_kwh(daten, LUEFTEN),
        ENTFEUCHTEN: betriebsart_strom_kwh(daten, ENTFEUCHTEN),
    }
    zaehler = _zaehler_je_betriebsart(daten, betriebsart, summanden_zaehlen)
    if not zaehler:
        return ModusStromZeile(
            heizen_kwh=_zahl(daten.get(MODUS_STROM_FELD[HEIZEN])),
            kuehlen_kwh=_zahl(daten.get(MODUS_STROM_FELD[KUEHLEN])),
            # N-336: Warmwasser abgeleitet aus dem Modus. Altmonate tragen das Feld nicht — dort bleibt der Anteil in
            # der Restmenge, und das ist die Wahrheit: eedc hat ihn damals nicht mitgeschrieben. **Kein Nachrechnen
            # der Historie.**
            warmwasser_kwh=_zahl(daten.get(MODUS_STROM_FELD[WARMWASSER])),
            gemessen=False,
            abdeckung_h=abdeckung,
            gemessene_modi=frozenset(),
        )
    abgeleitet = {m: _zahl(daten.get(MODUS_STROM_FELD[m])) for m in _ABGELEITETE_MODI if m not in zaehler}
    if sum(abgeleitet.values()) > 0:
        strom = _strom_der_zeile(daten, summanden_zaehlen) if strom_kwh is None else float(strom_kwh)
        # (c) und (e): liegen die Zähler allein über dem Strom, ist nichts frei — die Ableitung fällt auf 0.
        abgeleitet = _abgeleitet_gedeckelt(abgeleitet, max(0.0, strom - sum(zaehler.values())))
    return _zeile_aus({**abgeleitet, **zaehler}, zaehler=zaehler, abdeckung=abdeckung)


def herkunft_je_betriebsart(zeile: ModusStromZeile) -> dict[str, str]:
    """Die Herkunft **je Betriebsart** einer Zeile (N-845, Schnitt 2, F6): ``gemessen`` für jede Betriebsart mit
    Zählerwert (auch 0,0 — der Zähler ist da), ``abgeleitet`` für jede aus dem Betriebsmodus mit einem Wert über 0.

    Eine abgeleitete Betriebsart **ohne** Menge fehlt: ein Etikett «Aus dem Betriebsmodus: Warmwasser» an einer
    Klimaanlage ohne Warmwasser wäre eine Aussage über eine Größe, die es nicht gibt. Die Marken sind die Konstanten
    aus ``core/berechnungen/waerme_verteilung.py``; die Faltung über Geräte, Monate und Jahr steht dort
    (``falte_herkunft``). ``gemessen`` der Zeile bleibt «mindestens ein Zähler» (Tore, K3-Stufe).
    """
    werte = {
        HEIZEN: zeile.heizen_kwh, WARMWASSER: zeile.warmwasser_kwh, KUEHLEN: zeile.kuehlen_kwh,
        LUEFTEN: zeile.lueften_kwh, ENTFEUCHTEN: zeile.entfeuchten_kwh,
    }
    herkunft: dict[str, str] = {}
    for modus, wert in werte.items():
        if zeile.ist_gemessen(modus) and (zeile.gemessene_modi is not None or wert > 0):
            herkunft[modus] = HERKUNFT_GEMESSEN
        elif not zeile.ist_gemessen(modus) and wert > 0:
            herkunft[modus] = HERKUNFT_ABGELEITET
    return falte_herkunft(herkunft)


def aufteilung_gespeichert(daten: Optional[dict]) -> bool:
    """Trägt diese Monatszeile eine Aufteilung, die eedc beim Lesen **nicht** nachträgt? (G1, N-845)

    Eine gespeicherte Ableitung (Abdeckungs-Stunden des Abschlusses oder ``modus_strom_*``-Felder neben einem Zähler).
    Eine Zeile **nur** mit Zählern trägt keine — bis N-845 galt sie als gespeichert (K2: «gemessen schlägt abgeleitet»);
    seither trägt eedc ihr die Ableitung der übrigen Betriebsarten beim Lesen nach wie jeder Zeile ohne Zähler
    ({@link ableitung_neben_zaehlern}). Kein gespeicherter Wert ändert sich.
    """
    daten = daten if isinstance(daten, dict) else {}
    if _zahl(daten.get(MODUS_ABDECKUNG_FELD)) > 0:
        return True
    return hat_gemessene_betriebsart(daten) and any(daten.get(f) is not None for f in MODUS_STROM_FELD.values())


def ableitung_neben_zaehlern(
    daten: Optional[dict], *, heizen_kwh: float, warmwasser_kwh: float, kuehlen_kwh: float, abdeckung_h: float,
    summanden_zaehlen: bool = False, strom_kwh: Optional[float] = None,
) -> ModusStromZeile:
    """Der **nachgetragene** Teil einer Zeile mit Zählern und ohne gespeicherte Aufteilung (G1, N-845): was
    {@link modus_strom_zeile} mit dem Split des Monats mehr zeigt als die Zähler allein — die abgeleiteten Betriebsarten
    (nach Deckel), die gemessenen mit 0. ``gemessen=False``: die Leser addieren ihn wie einen Nachtrag ohne Zähler
    (Nenner-Abzug, Abdeckung); die Zähler selbst stehen schon in der Faltung der Zeile."""
    daten = daten if isinstance(daten, dict) else {}
    gemessen = gemessene_teile(daten, summanden_zaehlen=summanden_zaehlen)
    zeile = modus_strom_zeile(
        {**daten, MODUS_STROM_FELD[HEIZEN]: heizen_kwh, MODUS_STROM_FELD[WARMWASSER]: warmwasser_kwh,
         MODUS_STROM_FELD[KUEHLEN]: kuehlen_kwh, MODUS_ABDECKUNG_FELD: abdeckung_h},
        summanden_zaehlen=summanden_zaehlen, strom_kwh=strom_kwh,
    )
    return ModusStromZeile(
        heizen_kwh=zeile.heizen_kwh - gemessen.heizen_kwh,
        kuehlen_kwh=zeile.kuehlen_kwh - gemessen.kuehlen_kwh,
        warmwasser_kwh=zeile.warmwasser_kwh - gemessen.warmwasser_kwh,
        gemessen=False,
        abdeckung_h=abdeckung_h,
        gemessene_modi=frozenset(),
    )


def abgeleiteter_heizstrom_kwh(
    daten: Optional[dict], *, summanden_zaehlen: bool = False, strom_kwh: Optional[float] = None,
) -> float:
    """Der Heizstrom einer Zeile, aus dem eedc eine Heizwärme ableiten darf (Abschluss und Kanal-Monat) — der
    abgeleitete Heizen-Wert nach {@link modus_strom_zeile}, **0,0, wenn Heizen einen Zähler hat** (N-845, Gegenentwurf
    Punkt 5: die abgeleitete Heizwärme entsteht nur aus abgeleitetem Heizstrom)."""
    zeile = modus_strom_zeile(daten, summanden_zaehlen=summanden_zaehlen, strom_kwh=strom_kwh)
    return 0.0 if zeile.ist_gemessen(HEIZEN) else zeile.heizen_kwh


def _zahl(wert) -> float:
    try:
        return float(wert or 0)
    except (TypeError, ValueError):
        return 0.0


def funktionsfremd_abzug_kwh(zeile: ModusStromZeile, *, hat_split: bool) -> float:
    """Was vom Nenner einer Arbeitszahl abgezogen werden **darf** — SOLL-§9-E7.

    ⭐ **Die Regel in einem Satz: abgezogen wird nur, was im Nenner steht.**
    Ein Abzug ist nur dann eine *Abgrenzung*, wenn die abgezogene Menge im
    Nenner **enthalten** ist. Steht sie nicht darin, ist er keine Präzisierung,
    sondern eine **Kürzung** — dieselbe Kategorie wie ADR-002/P4 („keine
    erfundene Menge"), nur mit umgekehrtem Vorzeichen.

    ⛔ **Zwei Fragen, zwei Namen — deshalb steht das hier und nicht in**
    {@link ModusStromZeile.funktionsfremd_kwh}. Jene Eigenschaft ist die
    *Definition* (*„welche Betriebsarten haben keine bewertete Nutzenergie?"* —
    Kühlen · Lüften · Entfeuchten, W-14/E4); diese Funktion ist die
    *Abzugsregel* (*„welcher Teil davon steckt überhaupt im Nenner?"*). Beide
    in eine Zahl zu falten hieße, eine Mengen-Aussage von einer
    Kennzahl-Entscheidung abhängig zu machen — die Aufteilung, die Restmenge
    und die Betriebsart-Balken lesen weiterhin die Definition und dürfen sich
    nicht mitverändern (K1: die Mengen bleiben unberührt).

    **Die vier Lagen, an der Additionsseite abgelesen** (`wp_strom_aufteilung`,
    `field_definitions.py` — sie trifft dieselbe Unterscheidung bereits, und
    Option A stellt nur die Symmetrie her, die dort schon steht):

    | Zweig | im Nenner enthalten? | Abzug |
    | --- | --- | --- |
    | **ohne** getrennte Strommessung | ja — ``stromverbrauch_kwh`` ist der Zählerstand des ganzen Geräts | ganz (**W-14**) |
    | F5, Stufe **„gesamt"** (ein Gesamtzähler ist zugeordnet bzw. gepflegt) | ja — der Nenner **ist** der Gesamtzähler (K1), und der trägt den Kühlstrom wie in Zeile 1 | **ganz** |
    | F5, Stufe **„fein"**, **mit gemessenem** Betriebsart-Zähler | ja — die Menge addiert ihn zu den Achsen (**W-16**) | ganz (**W-16b**) |
    | F5, Stufe **„fein"**, **abgeleiteter** Split | **nein** — der Split *verteilt* ``strom_heizen_kwh + strom_warmwasser_kwh``, er stellt nichts daneben | **0** |

    ⭐ **Die zweite Zeile hieß bis zum 14.09.2026 „feine Achse unvollständig"**
    und die vierte „**und vollständiger** feiner Achse". Seit WK-16d entscheidet
    nicht mehr die Vollständigkeit der Achse, sondern ob ein Gesamtzähler da
    ist — er ist dann die Menge (K1), auch neben zwei gepflegten Achsen. Die
    Regel hier ist unverändert: *abgezogen wird, was im Nenner steht*; nur die
    Lage, in der das zutrifft, ist häufiger geworden.

    ⭐ **Warum der dritte Fall keine Ausnahme, sondern derselbe Grundsatz ist**
    (SOLL §4.1, *„Ergänzung zu E7"*, Entscheid Gernot 12.09.2026 — Option A):
    E7 begründet an der **Kategorie**, dass eine *Verteilung* kein Nenner sein
    darf — *„eine Verteilung erbt jede Unschärfe ihres Schlüssels, eine Messung
    nicht."* Diese Begründung sagt nichts darüber, dass sie nur auf der
    Divisionsseite gälte: Ein Abzug nach der alten Bauform machte aus dem
    Nenner **Messung − Verteilung**, und das ist keine Messung mehr.

    ⚠ **Gemessen (Fixture ``test_n445_kuehlstrom_im_f5_heizstrom.py``,
    12.09.2026):** Dieselbe Anlage — Heizen 750 kWh Strom auf 3000 kWh Wärme,
    Warmwasser 200 auf 600, Kühlanteil 100 — zeigte **3,79** mit Kühlzähler
    (Handbuch Fall B) und **4,24** mit Betriebsmodus-Sensor. Ein Erfassungsweg
    *verbesserte* die Kennzahl um 12 %; das ist SOLL §3.3/**S1** in seiner
    Kern-Verletzung. Im Sommer stand *„nur Kühlbetrieb in diesem Zeitraum"*
    neben einer *Arbeitszahl Warmwasser 3,0* aus derselben Zeile.

    ⛔ **Die Funktions-Arbeitszahlen bleiben unberührt** (E7): Ihr Nenner ist
    der gemessene F5-Zähler, und dort wird ohnehin nichts abgezogen
    ({@link waermepumpe_kennzahl.arbeitszahl_je_funktion}).

    ⛔ **Die vierte Zeile ist seit dem 13.09.2026 da, und sie hat die Bedeutung
    des Arguments korrigiert (N-462).** ``hat_split`` hieß bis dahin faktisch
    „das Kennzeichen ``getrennte_strommessung`` ist gesetzt". Seit Etappe 3
    (26.08.2026) trägt der Bezug in der F5-Lücke aber den **Gesamtzähler** — und
    mit dem Kennzeichen als Kriterium zeigte dasselbe Gerät mit denselben
    Zählern **3,0 statt 3,75**, 20 % schlechter, allein weil ein Schalter
    gesetzt war, der in dieser Lage nichts misst. Genau die S1-Verletzung, gegen
    die E7 gebaut wurde, mit umgekehrtem Vorzeichen. **Die Tabelle oben ist an
    der Additionsseite abgelesen** — ändert sich die, muss die Abzugsseite
    mitziehen (Klasse **N-450**: dieselben *Eingänge*, nicht nur derselbe Layer).

    ⛔ **Dasselbe Wort, zwei Fragen — nicht verwechseln.** ``hat_split`` an
    {@link waermepumpe_kennzahl.arbeitszahl_je_funktion} und
    ``ImdTypBeitrag.wp_hat_split`` bleiben das **Kennzeichen**: Dort lautet die
    Frage *liegt der Strom getrennt je Funktion vor?*, und deren Antwort ist
    unverändert nein, sobald ein feiner Zähler fehlt. Hier lautet sie *ist der
    Nenner die feine Summe?*. Zwei Bedeutungen unter einem Namen sind die
    F-56-Falle; deshalb steht sie ausgeschrieben hier.

    Args:
        zeile: die aufgelöste Betriebsart-Zeile dieses Geräts.
        hat_split: **ist der Nenner dieser Zeile die feine Summe?** Also die
            Stufe, die {@link
            backend.core.field_definitions.wp_strom_aufteilung} gewählt hat —
            nicht das Kennzeichen. Die Aufrufer holen sie aus
            ``field_definitions.nenner_ist_feine_summe`` bzw. direkt aus
            ``wp_strom_aufteilung(...).stufe`` (Monatszeile) und aus
            ``aggregator.get_wp_strom_stufe_je_investition`` (Tag).
            ⛔ **Je Gerät, nie anlagenweit** — eine Anlage darf ein F5-Gerät
            neben einem nicht-F5-Gerät haben, und die Regel entscheidet für
            jedes einzeln (K2: *„je Gerät, ganz oder gar nicht"*).

    Returns:
        Die kWh, die vom Nenner abgezogen werden dürfen.
    """
    if hat_split:
        # N-845 (F9, Gegenentwurf Punkt 10): in der Stufe «fein» steht nur der **gemessene** Teil im Nenner (W-16) —
        # ein abgeleiteter Teil verteilt die Summanden. Ohne Zähler ist er 0 (wie bisher), mit lauter Zählern die ganze
        # funktionsfremde Menge (W-16b, wie bisher).
        return zeile.funktionsfremd_gemessen_kwh
    return zeile.funktionsfremd_kwh


@dataclass(frozen=True)
class NutzenergieOhneKennzahl:
    """Die gemessene **Nutzenergie** der beiden Betriebsarten ohne Kennzahl (E4).

    ⭐ **Warum es diese Klasse gibt und nicht einfach zwei ``get``-Aufrufe:**
    Lüften und Entfeuchten bekommen nach **E4** bewusst keine Arbeitszahl — sie
    erzeugen keine Nutzenergie, die eedc bewerten könnte. *Erfassen* lässt sie
    sich trotzdem, und seit dem 26.08.2026 steht je Betriebsart ein
    Nutzenergie-Feld in der Registry. Bis zum 14.09.2026 hat sie **niemand
    gelesen** (N-398): vier zuordenbare Felder, vier Zähler, kein Ort, an dem
    ihre Zahl erschien.

    ⚠ **Menge ja, Kennzahl nein — und das ist keine halbe Lösung, sondern E4.**
    Die beiden Zeilen stehen als *Mengen* neben „Strom Lüften"/„Strom
    Entfeuchten"; ein Quotient aus ihnen wäre eine Effizienz-Aussage über einen
    Vorgang, dessen Nutzen eedc nicht kennt.

    ⛔ **Heizen und Kühlen stehen hier NICHT.** Für sie gibt es je einen
    eigenen, älteren Weg, und ein dritter Ort für dieselbe Menge wäre die
    W-3-Klasse: Die Nutzenergie **Heizen** ist Heizwärme und trägt **D1**
    ({@link backend.core.berechnungen.waermepumpe_kennzahl.heizwaerme_kwh}), die
    Nutzenergie **Kühlen** ist die Kältemenge und trägt die *Arbeitszahl Kühlen*
    ({@link backend.core.berechnungen.waermepumpe_kennzahl.arbeitszahl_kuehlen}).
    """

    lueften_kwh: float = 0.0
    entfeuchten_kwh: float = 0.0
    #: Liegt für **mindestens eine** der beiden ein Wert vor? `is not None`,
    #: nicht truthy: eine gemessene 0 ist eine Messung (CLAUDE.md, F-42).
    gemessen: bool = False


def nutzenergie_ohne_kennzahl_kwh(daten: Optional[dict]) -> NutzenergieOhneKennzahl:
    """Nutzenergie **Lüften** und **Entfeuchten** einer Zeile (E4, N-398).

    Gerätefeld schlägt Σ Innengeräte wie bei jedem Betriebsart-Feld — die Regel
    steht in {@link _aufgeloest} und nur dort.
    """
    lueften = betriebsart_nutzenergie_kwh(daten, LUEFTEN)
    entfeuchten = betriebsart_nutzenergie_kwh(daten, ENTFEUCHTEN)
    return NutzenergieOhneKennzahl(
        lueften_kwh=lueften or 0.0,
        entfeuchten_kwh=entfeuchten or 0.0,
        gemessen=lueften is not None or entfeuchten is not None,
    )
