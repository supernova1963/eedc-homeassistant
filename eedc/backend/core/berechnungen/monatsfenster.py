"""Das gemessene Fenster eines Kalendermonats — wie viele seiner Tage schon vorbei sind.

Reine Mathematik (ADR-001), keine DB/IO.

**Wozu.** Ein abgeschlossener Monat und der laufende Monat sehen in einer
Response gleich aus: beide tragen zwölf Monatsgrößen. Nur ist im laufenden
Monat der **Zähler** jeder Quote angefangen und der **Nenner** vollständig —
und ein Quotient aus beidem sagt nichts über die Anlage, sondern über das
Datum. Am 4. August meldete die SOLL-Erfüllung von Gernots Anlage so **19 %**
(264,8 IST gegen das volle Monats-SOLL von 1.387,9 kWh), obwohl dieselbe
Anlage über Jan–Jul auf **119 %** kam; in der Jahres-Kachel wurden daraus
104 % statt 119 % (gemessen 2026-08-04, Fund N-69).

**Die Wahl.** Es gibt zwei Wege, Zähler und Nenner auf dasselbe Fenster zu
bringen: den Zähler-Zeitraum beschneiden (den laufenden Monat auslassen) oder
den Nenner kürzen. Entscheid Gernot 2026-08-04: **den Nenner kürzen** — sonst
verlöre die Monatssicht ihre einzige Einordnung des PV-Werts bis zum
Monatsabschluss. Das ist dieselbe Doktrin, die
`KONZEPT-UNVOLLSTAENDIGE-WERTE.md` §3 für Quotienten formuliert, in ihrer
ehrlich-machenden statt unterdrückenden Variante — und dieselbe, die die
Speicher-Auslastung (#358 Phase 1) seit dem 2026-08-04 anwendet („die Basis
wächst mit"). Sie stand dort **inline** in der Route; nach dem vierten
ADR-001-Nachtrag ist eine Formel nicht durchgesetzt, solange eine Kopie
danebensteht, deshalb liegt sie jetzt hier und hat zwei Aufrufer.

**Der laufende Tag zählt voll mit.** Er ist die konservative Wahl: ihn
wegzulassen machte den Nenner kleiner und die Quote **höher** — also genau die
Richtung, aus der der Fehler kam. Dieselbe Begründung trägt die
Abdeckungs-Angabe des Connectors („2 von 31 Tagen", #360). Das gilt für Tage
im **Nenner**; die Grundlast-Energie trägt ihre Tage im Zähler und zählt bis zur
letzten vollen Stunde (`tage_bis_volle_stunde`, N-886).

**Ein Monat in der Zukunft hat null Tage.** Anteilig ist sein SOLL dann 0, und
die Anzeige-Sites lassen die Quote weg (sie prüfen `> 0`), statt eine
0-%-Erfüllung für einen Monat zu melden, der noch gar nicht stattgefunden hat.
"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional


@dataclass(frozen=True)
class Monatsfenster:
    """Der gemessene Teil eines Kalendermonats.

    `tage` = 0 (Zukunft) · `tage` < `tage_gesamt` (laufender Monat) ·
    `tage` == `tage_gesamt` (abgeschlossen).
    """

    tage: int
    tage_gesamt: int

    @property
    def ist_angefangen(self) -> bool:
        """True, solange der Monat nicht vollständig vergangen ist."""
        return self.tage < self.tage_gesamt

    @property
    def anteil(self) -> float:
        """Anteil des Monats, der schon gemessen ist (0.0 … 1.0)."""
        return self.tage / self.tage_gesamt if self.tage_gesamt else 0.0


def monatsfenster(jahr: int, monat: int, heute: Optional[date] = None) -> Monatsfenster:
    """Wie viele Tage des Monats (jahr, monat) am Stichtag `heute` vorbei sind.

    `heute` ist ein Parameter und kein `date.today()` im Rumpf, damit Tests die
    Uhr nicht brauchen ([[feedback_tests_ci_hermetisch]]).
    """
    heute = heute or date.today()
    tage_gesamt = monthrange(jahr, monat)[1]
    if (jahr, monat) > (heute.year, heute.month):
        return Monatsfenster(tage=0, tage_gesamt=tage_gesamt)
    if (jahr, monat) < (heute.year, heute.month):
        return Monatsfenster(tage=tage_gesamt, tage_gesamt=tage_gesamt)
    return Monatsfenster(tage=min(heute.day, tage_gesamt), tage_gesamt=tage_gesamt)


def tage_bis_volle_stunde(jahr: int, monat: int, jetzt: datetime) -> float:
    """Wie viele Tage des Monats (jahr, monat) bis zur letzten vollen Stunde vor `jetzt` vergangen sind (Bruchteil).

    Für eine Größe, deren Tage im **Zähler** stehen und die einer Monatsmenge gegenübersteht, die nur bis zur letzten
    vollen Stunde reicht — die Grundlast-Energie des laufenden Monats (`grundlast.berechne_grundlast`, N-886). Dort
    wäre der volle laufende Tag die Richtung des Fehlers: am 1. um 12 Uhr stand die Grundlast für 24 Stunden gegen
    den Verbrauch von 12 Stunden, der Anteil doppelt so hoch. Die Monatsmenge der Sicht reicht bis zur letzten vollen
    Stunde (Kanal- und HA-Stundenzeilen; gemessen 22.12.2026 an der Kopie prod-2026-12-06, Cockpit → Monat).

    Laufender Monat: ``(Tag − 1) + jetzt.hour / 24`` · vergangener Monat: alle Tage · künftiger Monat: 0.
    Das SOLL (Tage im Nenner) zählt weiter über `monatsfenster` mit dem vollen laufenden Tag (oben, N-69).
    `jetzt` ist ein Parameter, damit Tests die Uhr nicht brauchen.
    """
    tage_gesamt = monthrange(jahr, monat)[1]
    if (jahr, monat) > (jetzt.year, jetzt.month):
        return 0.0
    if (jahr, monat) < (jetzt.year, jetzt.month):
        return float(tage_gesamt)
    return (jetzt.day - 1) + jetzt.hour / 24


def monatsfenster_investition(
    jahr: int,
    monat: int,
    *,
    ab: Optional[date] = None,
    bis: Optional[date] = None,
) -> Monatsfenster:
    """Wie viele Tage des Monats eine **Investition** überhaupt gelaufen ist.

    `ab` = Anschaffungsdatum, `bis` = Stilllegungsdatum (beide inklusive,
    beide optional). Ein Monat vollständig vor `ab` oder nach `bis` hat null
    Tage; ein Monat dazwischen hat alle.

    **Warum das eine ZWEITE Funktion ist und nicht ein Parameter von
    `monatsfenster` (F-34, #366).** Beide liefern dieselbe Dataclass und beide
    kürzen denselben Nenner — aber sie beantworten die zwei Fragen, die
    `CLAUDE.md` ausdrücklich getrennt hält: `monatsfenster` fragt *„wie viel
    des Monats ist am Stichtag vergangen"* (Kalender, Fund N-69),
    `monatsfenster_investition` fragt *„wie lange gab es dieses Gerät in
    diesem Monat"* (Stammdaten, `anschaffungsdatum`/`stilllegungsdatum`). Wer
    sie in einen Aufruf legt, hat genau die Vertauschung gebaut, die schon
    zweimal zu Abstürzen geführt hat. Wer beide Kanten braucht, ruft beide und
    nimmt das kleinere Fenster — bewusst am Aufrufer, damit sichtbar bleibt,
    dass zwei Gründe zusammenkommen.

    **Der Anlass** (azywietz-web, 2026-08-17): Seine Anlage lief ab dem
    19.03.2026, die „SOLL/IST pro PV-String"-Sicht stellte dem gemessenen März
    trotzdem das **volle** PVGIS-März-SOLL gegenüber — 175,1 kWh gegen 60,8
    gemessene, Performance Ratio 0,347, während dieselbe Anlage in jedem
    vollen Monat über 1,0 lag. Nicht die Anlage war schwach, der Vergleich war
    schief. Anteilig (13 von 31 Tagen) sind es 73,4 kWh und PR 0,83.

    Zur Gleichverteilungs-Näherung siehe `anteilig` — sie gilt hier genauso
    und ist im Frühjahr die konservative Richtung (das gekürzte SOLL fällt
    eher zu niedrig aus, die Quote also eher zu günstig).
    """
    tage_gesamt = monthrange(jahr, monat)[1]
    erster = date(jahr, monat, 1)
    letzter = date(jahr, monat, tage_gesamt)

    von = max(erster, ab) if ab is not None else erster
    nach = min(letzter, bis) if bis is not None else letzter
    if von > nach:
        return Monatsfenster(tage=0, tage_gesamt=tage_gesamt)
    return Monatsfenster(tage=(nach - von).days + 1, tage_gesamt=tage_gesamt)


def anteilig(wert: Optional[float], fenster: Monatsfenster) -> Optional[float]:
    """Skaliert eine **Monatssumme** auf das gemessene Fenster.

    Nur für Größen sinnvoll, die über den Monat verteilt anfallen — ein SOLL aus
    dem PVGIS-Klimamittel ist so eine. Die Verteilung innerhalb des Monats gilt
    als gleichmäßig: im Hochsommer und Winter trägt das, im März und Oktober
    verschiebt sich der Ertrag innerhalb des Monats spürbar. Die Alternative
    (zwischen den Nachbarmonaten interpolieren) ist ohne zusätzlichen Abruf
    baubar — sie ist bewusst **nicht** gebaut: an der gemessenen Anlage lag der
    Gleichverteilungs-Weg über das Jahr bei 119,8 % gegen 119,2 % aus den
    abgeschlossenen Monaten, also 0,6 Prozentpunkte daneben.

    `None` bleibt `None` — ein fehlendes SOLL wird nicht zu 0.
    """
    if wert is None:
        return None
    return wert * fenster.anteil


def soll_im_laufmonat(
    soll_kwh: float,
    investition: object,
    jahr: int,
    monat: int,
) -> float:
    """Das Monats-SOLL einer Erzeuger-Zeile, auf ihre Laufzeit in diesem Monat gekürzt.

    **F-34 (#366, azywietz-web).** Ein Modul, das am 19.03. in Betrieb ging,
    bekam den **vollen** PVGIS-März gegenübergestellt: 175,1 kWh SOLL gegen
    60,8 gemessene, Performance Ratio 0,347 — während dieselbe Anlage in jedem
    vollen Monat über 1,0 lag. Der Vergleich maß das Inbetriebnahme-Datum,
    nicht die Anlage, und zog das Jahres-PR sichtbar nach unten.

    Der Nenner wird gekürzt, nicht der Monat ausgelassen — derselbe Entscheid
    wie bei N-69 für das obere Monatsende (Gernot, 2026-08-04): sonst verlöre
    der Anschaffungsmonat seine einzige Einordnung. Gleichverteilung innerhalb
    des Monats ist eine Näherung, siehe `anteilig`; im Frühjahr fällt das
    gekürzte SOLL eher zu niedrig aus, die Quote also eher zu günstig.

    ⚠ Bewusst **nur** die Investitions-Kanten (Anschaffung · Stilllegung). Das
    obere Ende des **laufenden** Monats ist die andere Frage und hat mit
    `monatsfenster` ihre eigene Formel — hier zu mischen wäre genau die
    Vertauschung der zwei Datums-Ebenen, vor der `CLAUDE.md` warnt.

    **Zwei Aufrufer, eine Regel (N-616, 04.10.2026):** Komponenten → PV-Strings
    (`api/routes/cockpit/pv_strings.py`, dort bis dahin privat) und der Abschnitt
    „String-Vergleich" des Jahresbericht-PDF. Beide zählen das SOLL einer Zeile
    nur über die Monate, in denen sie einen Wert hat, und kürzen dabei den
    Anschaffungs- bzw. Stilllegungsmonat mit dieser Funktion.
    """
    fenster = monatsfenster_investition(
        jahr,
        monat,
        ab=getattr(investition, "anschaffungsdatum", None),
        bis=getattr(investition, "stilllegungsdatum", None),
    )
    if not fenster.ist_angefangen:
        return soll_kwh
    return anteilig(soll_kwh, fenster) or 0.0


def soll_ist_monat(
    ist_kwh: Optional[float],
    soll_kwh: float,
) -> tuple[Optional[float], Optional[float], Optional[float]]:
    """IST gegen SOLL einer Monatszeile — ``(abweichung_kwh, abweichung_prozent, performance_ratio)``.

    Harte Regel «Zähler und HA-Parität» Nr. 2 b und Nr. 6: hat der Monat kein IST (die Quelle führt für ihn keinen
    Wert), ist jede der drei Größen ``None`` («—»), nie «IST 0 gegen SOLL». Ein IST von 0 ist ein Wert: Abweichung
    ``−SOLL``, Performance Ratio 0. Prozent und Performance Ratio brauchen ein SOLL über 0.

    Aufrufer: `api/routes/cockpit/pv_strings.py` (Block „SOLL/IST pro PV-String“ unter Auswertungen → Prognose) — die
    Monatszeile je String und der Monatsverlauf der Anlage (Σ der Strings, `monatsverlauf`); bis dahin rechnete der
    Client die Abweichung des Monatsverlaufs selbst und nahm einen Monat ohne Wert als 0. Dazu die Anlagen-Summe des
    Jahres (`ist_gesamt_kwh`/`abweichung_gesamt_kwh`): ohne einen String mit Jahreswert kein IST, keine Abweichung.
    Die Laufzeit-Antwort (`/pv-strings-gesamtlaufzeit`; «Alle Jahre» desselben Blocks, Block «Vergleich» im
    Komponenten-Hub der PV-Anlage) nimmt dieselbe Regel je Jahr, je String über die Jahre und für die Anlage.
    """
    if ist_kwh is None:
        return None, None, None
    abweichung = ist_kwh - soll_kwh
    if soll_kwh <= 0:
        return abweichung, None, None
    return abweichung, abweichung / soll_kwh * 100, ist_kwh / soll_kwh
