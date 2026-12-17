"""Wie viel der Heimladung aus der eigenen Sonne kam — ohne dass es jemand misst.

Single Source of Truth für die **Ableitung** des PV-Anteils einer Heimladung aus
eedcs eigenen Zeitreihen (Fund **N-141 Weg (c)**, ``docs/EMOBILITAET.md`` §4.4).

**Warum es diese Datei gibt.** Eine Wallbox misst ihren PV-Anteil nicht. Sie
zählt Kilowattstunden, nicht deren Herkunft — an Gernots Anlage belegt: der
SMA eCharger liefert einen reinen Ladungszähler, der PV-Anteil daneben ist eine
Rechnung von **evcc**, keine Messung. Wer kein evcc betreibt, hatte bis hierher
gar nichts: ``ladung_pv_kwh`` blieb leer, und der Leser
(``get_emob_pv_netz_kwh``) setzte den PV-Anteil auf **0** — die gesamte
Heimladung galt als Netzstrom. Gleichzeitig las die ROI-**Prognose** einen von
Hand gepflegten ``pv_ladeanteil_prozent`` (Default 60 %). Dieselbe Anlage stand
damit auf **60 % PV in der Prognose und 0 % im IST** (Fund **N-188**).

**Die Idee ist von evcc geborgt, nicht erfunden.** evcc kennt ebenfalls keinen
PV-Sensor an der Wallbox — es kennt PV-Leistung, Netzbezug/Einspeisung und
Ladeleistung und rechnet je Zeitschritt, welcher Teil der Ladung gerade durch
eigenen Strom gedeckt war. Genau das tut ``leite_pv_anteil_ab``, nur mit eedcs
eigenen Stundengrößen.

**Die Regel seit N-569 (Konzept Heimladung/Fahrverbrauch, Anhang E, Entscheid
Master 27.09.2026, Gernot: in 4.0.51):** Der PV-Anteil sagt, wie viel der Ladung
**nicht aus dem Netz** kam — das ist die Größe, die Stromkosten und Ersparnis der
E-Mobilität brauchen. Gespeicherter Eigenstrom ist Eigenstrom; die einzige fremde
Quelle in der Stunde ist der **Netzbezug**. Die Speicher-Entladung wird deshalb
nicht mehr von der PV-Deckung abgezogen.

Gemessen am 2026-09-27 an der Lab-Kopie von Gernots Recorder gegen evcc
(kWh-gewichtet, Fable-Messung):

=====================================  ===========  ==============  ========
Regel                                  15 Blöcke    Anlage          evcc
                                       Jun–Aug 2026 Mai–Sep 2026
=====================================  ===========  ==============  ========
Einspeise-Deckung mit Speicherabzug      76,0 %       79,4 %
**Einspeise-Deckung ohne Speicherabzug** **94,5 %**   **92,6 %**    93,5 %
=====================================  ===========  ==============  ========

*Historie:* Am 2026-08-08 war gegen evcc über Feb–Aug 2026 (963 kWh, evcc 67,9 %)
die Variante **mit** Speicherabzug gewählt worden (64,7 %, −3,2 pp; netzbasiert
73,8 %, netz + Speicherentladung 60,8 %). Speicherladen ins Auto kam in diesem
überwiegend winterlichen Zeitraum kaum vor — den Fall hat die damalige Messung
nicht gesehen (Abnahmeprobe P8 des N-555-Stufe-3-Baus, 27.09.: je Sitzung bis
−61 pp). Feb–Aug ist an der Lab-Kopie nicht neu messbar (sie beginnt 01.05.);
die beiden Zeiträume stehen getrennt.

⚠ **Das Ergebnis ist eine Schätzung und muss als solche gekennzeichnet werden.**
Der Aufrufer trägt es nach der P4-Linie als abgeleitet aus (Muster
„geschätzt (kWp-Anteil)"). Ein gepflegter echter Wert gewinnt **immer** — diese
Rechnung füllt Lücken, sie überschreibt nichts.

⚠ **Die Auflösung begrenzt die Genauigkeit, nicht die Formel.** An Gernots
Anlage meldet der Wallbox-Zähler nur **ganze Kilowattstunden** (218 von 218
Stunden-Deltas ganzzahlig, kleinster Wert 1,000 kWh); ein Zuwachs von 20 kWh
landete am 05.06. vollständig in der Stunde 05:00. Wo ein Zähler so grob meldet,
kann keine noch so feine Rechnung die Stunde richtig treffen — die Ableitung ist
dann über den Monat brauchbar und über die einzelne Stunde nicht. Eine feinere
Eingangsebene (5-Min-Overlays) hilft nur dort, wo der Zähler selbst feiner ist.
"""

from dataclasses import dataclass
from typing import Final, Optional

from backend.core.berechnungen.ergebnis import quote

#: Ladung unterhalb dieser Schwelle (kWh je Stunde) gilt als Rauschen und wird
#: übersprungen — sie trägt weder zum PV- noch zum Netz-Anteil bei.
_LADUNG_EPSILON: Final[float] = 0.001

#: Kennzeichen der Bildungsvorschrift. Wandert in die Provenance, damit später
#: unterscheidbar bleibt, WIE ein abgeleiteter Wert entstanden ist.
REGEL_EINSPEISE_DECKUNG: Final[str] = "einspeise_deckung"


def stunde_aus_bilanzwerten(
    *,
    ladung: Optional[float],
    netzbezug: Optional[float],
    einspeisung: Optional[float],
    batterie_spalte: Optional[float],
) -> dict[str, Optional[float]]:
    """Baut eine Eingangs-Stunde aus den Größen, wie der Aggregator sie hält.

    ⚠ **Seit N-569 (Anhang E) wirkt die Speicher-Entladung in der Regel nicht
    mehr** — die Übersetzung bleibt, weil der Eingangsvertrag sie weiter trägt und
    eine spätere Regel sie wieder brauchen könnte; eine Verwechslung ändert heute
    kein Ergebnis mehr.

    **Warum es diese Funktion gibt: wegen genau eines Vorzeichens.**
    ``leite_pv_anteil_ab`` verlangt eine **positive** Speicherentladung. Im
    Aggregator liegt die Batterie aber in der *Spalten-Konvention* vor
    (``batterie_kw_spalte``: **ENTLADUNG positiv, LADUNG negativ**), und daneben
    liegt der Rohwert ``snap_h['batterie_netto']`` mit dem **umgekehrten**
    Vorzeichen. Wer den Rohwert übergibt, bekommt keinen Fehler: der Layer
    klemmt eine negative Entladung mit ``max(0, …)`` auf 0 — die
    Speicherentladung fiele **still** aus der Rechnung, und die Regel wäre
    heimlich eine andere (netzbasiert + Einspeisung statt Einspeise-Deckung,
    an Gernots Anlage +9 pp).

    Das ist die Klasse, an der am 2026-08-08 schon eine Test-Fixture scheiterte
    (F-14): eine Vorzeichen-Konvention, die man nicht sieht, wenn man sie
    verwechselt. Deshalb steht die Übersetzung hier — benannt, mit Proben —
    statt als Ausdruck in der Stundenschleife.

    Args:
        ladung: Heimladung der Stunde (kWh, positiv).
        netzbezug: Netzbezug der Stunde (kWh, positiv).
        einspeisung: Einspeisung der Stunde (kWh, positiv).
        batterie_spalte: Batterie in der **Spalten-Konvention** — Entladung
            positiv. ``None`` = keine Batterie oder kein Wert.

    Returns:
        Das Dict, das ``leite_pv_anteil_ab`` je Stunde erwartet.
    """
    return {
        "ladung": ladung,
        "netzbezug": netzbezug,
        "einspeisung": einspeisung,
        # Nur die Entladung interessiert: eine Stunde, in der der Speicher LÄDT,
        # liefert nichts an die Wallbox. Der Ladeanteil ist bereits im
        # Netzbezug/in der fehlenden Einspeisung enthalten.
        "speicher_entladung": (
            max(0.0, batterie_spalte) if batterie_spalte is not None else None
        ),
    }


@dataclass(frozen=True)
class AbgeleiteterLadeAnteil:
    """Aufgeteilte Heimladung eines Zeitraums — abgeleitet, nicht gemessen.

    ``pv_kwh + netz_kwh`` ist die Ladung der **gedeckten** Stunden, nicht
    zwingend die Ladung des ganzen Tages: Stunden ohne vollständige Eingänge
    zählen nicht mit. ``stunden_gedeckt``/``stunden_mit_ladung`` machen das
    sichtbar, statt eine Teilsumme als Ganzes auszugeben (P4).
    """

    pv_kwh: float
    netz_kwh: float
    #: Bildungsvorschrift, siehe ``REGEL_EINSPEISE_DECKUNG``.
    regel: str
    #: Stunden mit Ladung, für die alle Eingänge vorlagen.
    stunden_gedeckt: int
    #: Stunden mit Ladung überhaupt — inklusive der ungedeckten.
    stunden_mit_ladung: int
    #: ⭐ N-569-Ergänzung (Gernot 27.09., Anhang E): **davon aus dem Speicher** —
    #: je Stunde ``min(Speicher-Entladung, PV-Anteil)``, eine **Teilmenge** von
    #: ``pv_kwh`` (PV = Direkt + Speicher), keine dritte Menge. ``None``, wenn in
    #: keiner gedeckten Ladestunde ein Speicherwert vorlag (ohne Speicherzähler:
    #: keine Zeile). Wirkt auf keine Kosten- oder Ersparnisrechnung — Ausweis.
    speicher_kwh: Optional[float] = None

    @property
    def vollstaendig(self) -> bool:
        """Lagen für **jede** Ladestunde alle Eingänge vor?

        Nur dann beschreibt ``pv_kwh + netz_kwh`` die ganze Heimladung des
        Zeitraums. Sonst ist es eine Teilsumme, und der Aufrufer muss das
        ausweisen statt sie stillschweigend als Tageswert zu führen.
        """
        return self.stunden_gedeckt == self.stunden_mit_ladung

    @property
    def ladung_kwh(self) -> float:
        """Die Ladung, über die diese Aufteilung überhaupt eine Aussage macht."""
        return self.pv_kwh + self.netz_kwh


def pv_der_stunde(
    ladung: Optional[float], netzbezug: Optional[float], einspeisung: Optional[float],
) -> Optional[float]:
    """Der PV-Teil der Ladung EINER Stunde nach der Einspeise-Deckung (N-569, Anhang E) — die eine Stundenregel.

    ``None`` heißt: die Stunde trägt keine Aussage — keine Ladung (``≤ _LADUNG_EPSILON``) oder ein fehlender
    Eingang (Netzbezug/Einspeisung nicht erhoben). ``leite_pv_anteil_ab`` faltet damit die Stunden eines Tages; der
    abgeleitete Kanal der HA-Bauform (``services/kanal/abgeleitet.py``, E4c) schreibt damit je Stunde fort — beide
    rufen diese Funktion, keiner rechnet die Regel nach.
    """
    if ladung is None or ladung <= _LADUNG_EPSILON:
        return None
    if netzbezug is None or einspeisung is None:
        return None
    ungedeckt = max(0.0, ladung - max(0.0, netzbezug))
    return min(ladung, ungedeckt + max(0.0, einspeisung))


def leite_pv_anteil_ab(
    stunden: list[dict[str, Optional[float]]],
) -> Optional[AbgeleiteterLadeAnteil]:
    """Teilt eine Heimladung in PV- und Netzanteil, ohne dass jemand sie misst.

    Je Stunde gilt die **Einspeise-Deckung** (N-569, Anhang E):

    1. Was die Ladung übersteigt, das gleichzeitig aus dem Netz kam, ist eigener
       Strom — aus der PV oder aus dem Speicher (gespeicherter Eigenstrom)::

           ungedeckt = max(0, ladung − netzbezug)

    2. Was in derselben Stunde eingespeist wurde, hätte stattdessen laden
       können — es belegt zusätzlichen Überschuss. Das fängt die Unschärfe der
       Stundenmittelung auf, in der Bezug und Einspeisung nebeneinander stehen::

           pv = min(ladung, ungedeckt + einspeisung)

    3. Der Rest ist Netzstrom.

    Args:
        stunden: je Stunde ein Dict mit ``ladung``, ``netzbezug``,
            ``einspeisung`` und ``speicher_entladung`` (kWh, nicht-negativ).
            ⚠ ``speicher_entladung`` bleibt im Vertrag (die Aufrufer liefern es),
            wirkt seit N-569 aber nicht mehr: die Entladung ist Eigenstrom.
            ``None`` bedeutet „nicht erhoben"; fehlt eine der vier Größen in
            einer Ladestunde, zählt diese Stunde als **ungedeckt** und geht
            nicht in die Summen ein. Die Schlüssel entsprechen dem Vertrag von
            ``get_hourly_kwh_by_category``.

    Returns:
        Die Aufteilung, oder ``None``, wenn im Zeitraum keine Ladung stattfand
        oder keine einzige Ladestunde gedeckt war. ``None`` heißt „keine
        Aussage" — der Aufrufer darf daraus **nicht** 0 kWh PV machen, das wäre
        genau die Behauptung, die dieser Fund auflöst.
    """
    pv_summe = 0.0
    netz_summe = 0.0
    speicher_summe = 0.0
    speicher_gesehen = False
    gedeckt = 0
    mit_ladung = 0

    for stunde in stunden:
        ladung = stunde.get("ladung")
        if ladung is None or ladung <= _LADUNG_EPSILON:
            continue
        mit_ladung += 1

        netzbezug = stunde.get("netzbezug")
        einspeisung = stunde.get("einspeisung")
        # Netzbezug und Einspeisung MÜSSEN vorliegen — ohne sie ist die Deckung
        # nicht bestimmbar, und ein fehlender Wert als 0 zu lesen hieße, die ganze
        # Stunde dem Eigenstrom gutzuschreiben. Die Speicher-Entladung ist seit
        # N-569 kein Eingang der Rechnung mehr (gespeicherter Eigenstrom ist
        # Eigenstrom, Anhang E) — ⛔ nicht wieder abziehen: das war die Konvention,
        # die Speicherladen ins Auto als Netzstrom zählte (Lab: 76,0 % statt 94,5 %).
        if netzbezug is None or einspeisung is None:
            continue

        # Die Regel der Stunde steht EINMAL (`pv_der_stunde`, HA-Bauform E4c) — der abgeleitete Kanal ruft sie auch.
        pv = pv_der_stunde(ladung, netzbezug, einspeisung)

        pv_summe += pv
        netz_summe += ladung - pv
        gedeckt += 1
        # Davon aus dem Speicher (Anhang E, Ergänzung): „Auto als letzte Last" wie die
        # Einspeise-Deckung — höchstens die Entladung der Stunde, nie mehr als der PV-Teil.
        speicher = stunde.get("speicher_entladung")
        if speicher is not None:
            speicher_gesehen = True
            speicher_summe += min(max(0.0, speicher), pv)

    if mit_ladung == 0 or gedeckt == 0:
        return None

    return AbgeleiteterLadeAnteil(
        pv_kwh=round(pv_summe, 3),
        netz_kwh=round(netz_summe, 3),
        regel=REGEL_EINSPEISE_DECKUNG,
        stunden_gedeckt=gedeckt,
        stunden_mit_ladung=mit_ladung,
        speicher_kwh=round(speicher_summe, 3) if speicher_gesehen else None,
    )


def pv_anteil_prozent(
    pv_kwh: Optional[float],
    ladung_kwh: Optional[float],
    *,
    faktor: float = 100.0,
    stellen: Optional[int] = None,
    gedeckelt: bool = False,
) -> Optional[float]:
    """PV-Anteil einer Ladung = PV-Teil ÷ Ladung × ``faktor`` — die **eine** Funktion dafür (Päckchen Z1b, 9.11.2026).

    Die Quote zweier Mengen (gemessen oder aus der Schätzung gespeichert) — anders als ``leite_pv_anteil_ab``
    (Schätzung aus der Netzbilanz je Stunde) keine Ableitung. Vor Z1b stand sie sechsmal inline (``pv / ladung``):
    Cockpit-Übersicht (E-Mobilität), HA-Export ``e_auto_pv_anteil_prozent``, Heimlade-Phasen (Wallbox-Monatsanteil),
    Kanal-Gruppenquote ``GruppeZeitraum.quote``, Pool des aktuellen Monats; dazu die Kopfzahl «PV-Anteil heute»
    (P-433-2b K4, K4-4, Halt H1 — bis Z1b ``pv_anteil_gemessen_prozent``).

    ``None`` («keine Aussage», nie 0 %): ein Operand fehlt oder ``ladung_kwh ≤ 0``. Mit ``gedeckelt=True`` (die Tages-
    Quoten zweier Zähler: Kopfkachel *Cockpit → Tag* und Wallbox-Zeile «PV-Anteil heute») zusätzlich bei ``pv_kwh < 0``;
    ein PV-Teil ≥ Ladung ergibt dort **100 %** (bzw. 1), ohne Toleranz und ohne Leerwert — der Überhang ist die
    Auflösung zweier Zähler (gemessen 14.11.2026: 1–4 Wh bei 0,01–0,03 kWh Ladung), der gelieferte Wert wird nicht
    angezweifelt (N-801, Entscheid Gernot 14.11.2026; hebt E-K4-5 «Zähler-Drift ⇒ keine Zahl» auf).

    ``faktor`` 100 (Prozent) oder 1 (Anteil 0…1). ``stellen``: ``None`` ungerundet, ``0`` ganze Zahl (``int``),
    ``n > 0`` ``round(wert, n)``. Klemmung auf 0…1 (Kanal-Gruppenquote) bleibt beim Aufrufer.

    ⚠ Eine weitere Quote gemessener Mengen steht außerhalb: ``monats_fakten/ableitungen.ist_pv_ladeanteil_prozent``
    (Σ PV ÷ Σ Ladung mit PV-Wert in den Monats-Fakten, N-878/E-11b — der Ort der Monatsgrößen, ADR-002/P10) — nicht
    Teil von Z1b. ``api/routes/investitionen/dashboard_wallbox.py`` (``wb_pv_anteil``) ruft seit N-878 diese Funktion.
    """
    if pv_kwh is None or ladung_kwh is None or ladung_kwh <= 0:
        return None
    if gedeckelt:
        if pv_kwh < 0:
            return None
        pv_kwh = min(pv_kwh, ladung_kwh)
    wert = quote(pv_kwh, ladung_kwh, faktor)
    if wert is None or stellen is None:
        return wert
    return int(round(wert)) if stellen == 0 else round(wert, stellen)


def bezug_pv_anteil_prozent(bezug_pv_kwh: Optional[float], bezug_netz_kwh: Optional[float]) -> Optional[float]:
    """PV-Anteil eines Verbrauchers = PV-Bezug ÷ (PV-Bezug + Netz-Bezug) × 100 (Päckchen Z-Client, 9.11.2026).

    Die Kachel «PV-Anteil» je Sonstiges-Verbraucher (Cockpit Monat/Jahr) und — seit Päckchen DD (10.11.2026) — das
    HA-Attribut ``pv_anteil_prozent`` am Sensor ``sonstiges_verbrauch_monat_kwh`` (``ha_export/geraete_fenster.py``;
    bis dahin teilte es durch den Verbrauch). Ein fehlender Teil zählt 0; ohne Bezug (Summe ≤ 0) ``None``. Über
    ``pv_anteil_prozent`` — dieselbe Quote, der Nenner ist hier die Summe der zwei Teile.
    """
    pv = bezug_pv_kwh or 0.0
    return pv_anteil_prozent(pv, pv + (bezug_netz_kwh or 0.0))


def netzladung_als_rest_kwh(ladung_kwh: float, pv_kwh: float) -> float:
    """Netz-Anteil einer Ladung als Rest: ``max(0, Ladung − PV)`` (Nachtrag N8, 28.11.2026).

    Dieselbe Regel wie der Import (``api/routes/data_import.py::_wallbox_verbrauch``, #262). Einziger Aufrufer:
    ``services/emob_netz_rest.py`` — die Netz-Ladung einer Wallbox-Monatszeile folgt «Ladung» und «Ladung PV», weil das
    Formular der Wallbox kein Netz-Feld hat. PV über der Ladung ergibt 0, nicht eine negative Netz-Ladung.
    """
    return max(0.0, ladung_kwh - pv_kwh)
