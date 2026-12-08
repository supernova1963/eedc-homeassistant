"""Aufteilung des Wärmepumpen-Stroms nach Betriebsmodus (#263 K-2, S3).

**Was hier passiert.** Eine Split-Klimaanlage heizt und kühlt über *denselben*
Zähler. Seit S2 trägt jede Stundenzeile den Modus (``TagesEnergieProfil.
betriebsmodus_je_wp``) neben der Menge (``komponenten["waermepumpe_<id>"]``).
Diese Datei faltet beides zu ``Stunde × Modus × kWh`` — mehr braucht die
Aufteilung nicht.

**Reine Funktionen, kein I/O** (ADR-001). Die Stundenzeilen holt
``services/energie_profil/modus_split_monat.py``.

---

**Drei Eigenschaften, die keine Geschmacksfrage sind:**

1. **Das volle Kanon-Dict, nicht drei Skalare.** Gespeichert werden nur die
   Teilmengen aus ``AUFGETEILTE_MODI`` (``heizen``, ``warmwasser``,
   ``kuehlen``), aber die Faltung liefert **jede** Kanon-Klasse. Die Kühl-Kennzahl braucht die Kühl-kWh und
   ``abdeckung_h`` als Zeitbasis und ist damit ein *Lesevorgang* statt eines
   Umbaus an dieser Stelle. Der Unterschied kostet heute nichts. ⚠ Hier stand
   „K-1 (SEER)“; die Maßnahme ist seit dem 26.08.2026 erledigt — als
   ``arbeitszahl_kuehlen`` und ausdrücklich **nicht** unter dem Namen SEER.

2. **Zwei Vorzeichen-Welten, und sie sind gegenläufig.** Der Stunden-Wert aus
   ``TagesEnergieProfil.komponenten`` kommt aus dem **Leistungs**-Pfad und ist
   für eine Wärmepumpe **negativ** (``live_tagesverlauf_service`` schreibt
   ``-abs(...)`` für alles mit ``seite: "senke"``). Die Tages-kWh aus
   ``TagesZusammenfassung.komponenten_kwh`` kommt aus dem **Zähler**-Pfad und
   ist **positiv** (``summe_waermepumpe_kwh``: „immer ≥ 0"). Wer das
   verwechselt, bekommt eine Aufteilung mit dem falschen Vorzeichen oder eine
   Normierung, die das Ergebnis spiegelt. Diese Datei rechnet durchgehend mit
   **Beträgen** und dokumentiert das an jedem Eingang.

3. **Die Leistung teilt nur auf, was sie trägt (N-846, 8.12.2026).** Eine
   Stunde mit Betriebsart ist *getragen*, wenn für sie die Leistung des Geräts
   in dieser Betriebsart gespeichert ist: «Leistung gesamt»
   (``waermepumpe_<id>``) oder das Leistungsfeld genau dieser Betriebsart
   (``waermepumpe_<id>_heizen`` für eine Heizen-Stunde …); ein gespeicherter
   Wert 0,0 ist eine Messung. Fehlt der Wert oder liegt nur die Leistung einer
   **anderen** Betriebsart vor, ist die Stunde nicht getragen: sie trägt zu
   keiner Teilmenge bei, steht nicht im Nenner der Normierung und zählt nicht
   als erfasst (``ModusStunde.ist_getragen``, gesetzt vom Lader über
   {@link leistung_traegt_stunde}). Betriebsarten ohne eigenes Leistungsfeld
   (Aus, Unbestimmt, Lüften, Entfeuchten) trägt nur «Leistung gesamt».
   *Grund an der Kategorie:* die Leistung einer Funktion sagt nichts über den
   Strom einer anderen Funktion; «Leistung gesamt» sagt es für alle.

4. **Normiert wird nur, wo der Leistungspfad den Tag trägt; geschützt wird
   durch die Invariante.** Wo der Zählerpfad eine Tages-kWh für dieses Gerät
   hat, ist sie der Bezug des Tages. Ist **jede** Stunde mit Betriebsart
   getragen, wird die Stundenform darauf normiert — Präzedenz v3.45.5
   (Live-Tagesverlauf: *„nur die Kurvenform fällt auf den Leistungssensor
   zurück, die Stunden-Energie bleibt zählertreu"*), nach oben und nach unten.
   Fehlt eine Stunde, gilt Faktor = min(1, Tagesmenge ÷ Summe): nach unten
   immer (eine Teilmenge übersteigt den Zähler nie), nach oben nie; was die
   Teilmengen nicht erreichen, steht unter *„nicht aufgeteilt"*. Die
   Tagesmenge ist **nicht garantiert vorhanden**: ``get_komponenten_tageskwh``
   sagt selbst, dass Investitionen ohne gemappten Counter gar nicht im Dict
   erscheinen. Wo sie fehlt, gilt die Summe der gezählten Stunden — und was die
   Teilmengen-Invariante dann hält, ist allein die Regel im Schreibpfad:
   **Σ Teilmengen > Gesamtwert ⇒ gar nicht schreiben**, nicht kappen.

**Was hier NICHT passiert:** nichts wird hochgerechnet. Stunden ohne
Modus-Signal und Stunden, die die Leistung nicht trägt, tragen zu keiner
Teilmenge bei; ihre Energie erscheint beim Anwender als *„nicht aufgeteilt" =
Gesamt − Σ Teilmengen* (Konzept §4) und wird nie gespeichert (§3.1, Folge 2).
Hochgezogen auf die Tagesmenge wird nur ein Tag, dessen Leistung jede
Betriebsart-Stunde beschreibt — dort verteilt die Normierung die gemessene
Tagesmenge nach der gemessenen Form, sie erfindet keine Stunde.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence

from backend.core.berechnungen.energie import WAERMEPUMPE_KOMPONENTEN_PREFIXE
from backend.core.betriebsmodus import AUFGETEILTE_MODI, BETRIEBSMODUS_KANON

#: Kennung der Ableitungs-Regel „Heizwärme aus modus-aufgeteiltem Strom × JAZ".
#:
#: Sie steht **hier im Layer** und nicht in `services/provenance.py`, weil die
#: Regel hier definiert ist — `provenance` importiert sie (`ABGELEITET_JAZ_MODUS`),
#: genau wie es das für `REGEL_EINSPEISE_DECKUNG` schon tut. Abgeschrieben statt
#: importiert hinterließe eine Umbenennung zwei Wahrheiten, und die Lesestellen
#: fänden je nach Herkunft die eine Hälfte nicht.
REGEL_JAZ_MODUS_SPLIT: str = "jaz_modus_split"

#: Kennung der zweiten Ableitungs-Regel: „Wärme aus Strom × gepflegter JAZ" als
#: **Vorschlag im Monatsabschluss** (B1, 05.09.2026 — SOLL Wärme/Klima §6, F2–F5).
#: Derselbe Rechenweg wie der Modus-Split, aber ohne Stunden-Signal: der Anwender
#: übernimmt den Vorschlag, der Client meldet die Marke beim Speichern zurück
#: (`abgeleiteteMarke`). Bis dahin trug der übernommene Vorschlag `manual:form`
#: ohne Marke — und sah im Lesepfad aus wie eine Messung (dietmar1968, 889 kWh:
#: 254 × 3,5, daraus eine „Arbeitszahl" und eine Gas-Ersparnis).
REGEL_JAZ_VORSCHLAG: str = "jaz_vorschlag"

#: Beide Regeln machen dasselbe mit der Wärme: sie ist eine Schätzung, darf
#: multipliziert werden (Ersparnis, CO₂ — mit Kennzeichnung), nie geteilt.
ABLEITUNGS_REGELN_WAERME: frozenset[str] = frozenset({
    REGEL_JAZ_MODUS_SPLIT, REGEL_JAZ_VORSCHLAG,
})

#: Provenance-Schlüssel der Heizwärme in `InvestitionMonatsdaten`.
PROVENANCE_KEY_HEIZENERGIE: str = "verbrauch_daten.heizenergie_kwh"
#: … und der Warmwasser-Wärme — seit B1 kann auch sie abgeleitet sein.
PROVENANCE_KEY_WARMWASSER: str = "verbrauch_daten.warmwasser_kwh"


def heizwaerme_ist_abgeleitet(source_provenance: Optional[dict]) -> bool:
    """Trägt die gespeicherte Heizwärme dieser Zeile die Ableitungs-Marke?

    **Das ist die Weiche für Konzept §3.5.** Eine abgeleitete Wärme darf
    multipliziert werden (Gaskosten, CO₂, Alternativkosten), aber nie durch den
    Strom geteilt: dort käme exakt die gepflegte JAZ heraus — eine Zahl, die
    nichts misst und trotzdem wie eine Messung aussieht.

    Bewusst **eine** Funktion und kein `if` an sieben Stellen: die Herkunft
    hängt am Wert, nicht an der Bauart des Geräts (eine Luft-Wasser-WP ohne
    Wärmemengenzähler fällt unter dieselbe Regel, eine Klimaanlage **mit**
    Zähler ist gemessen wie jede andere).
    """
    return _waerme_ist_abgeleitet(source_provenance, PROVENANCE_KEY_HEIZENERGIE)


def warmwasser_ist_abgeleitet(source_provenance: Optional[dict]) -> bool:
    """Trägt die gespeicherte Warmwasser-Wärme dieser Zeile eine Ableitungs-Marke?

    Dieselbe Weiche wie `heizwaerme_ist_abgeleitet`, für die zweite Wärmegröße.
    Bis B1 (05.09.2026) konnte nur die Heizwärme abgeleitet sein (der Modus-Split
    schreibt nur sie); der Vorschlag im Monatsabschluss kann seit B1 auch die
    Warmwasser-Wärme aus `strom_warmwasser_kwh × JAZ` schätzen — und dann muss
    der Lesepfad sie genauso aus dem Nenner-Zähler der Arbeitszahl halten.
    """
    return _waerme_ist_abgeleitet(source_provenance, PROVENANCE_KEY_WARMWASSER)


def _waerme_ist_abgeleitet(source_provenance: Optional[dict], key: str) -> bool:
    if not source_provenance:
        return False
    eintrag = source_provenance.get(key)
    if not isinstance(eintrag, dict):
        return False
    return eintrag.get("abgeleitet") in ABLEITUNGS_REGELN_WAERME


@dataclass(frozen=True)
class ModusStunde:
    """Eine Stunde **eines** Geräts: wie viel Energie, in welchem Modus.

    ``kwh`` ist der **Betrag** der Stundenenergie (kWh). Der Aufrufer nimmt
    dafür ``abs()`` auf den Komponenten-Wert — der ist im Leistungspfad negativ
    (s. Modul-Kopf, Punkt 2).

    ``modus`` ist ein Kanon-Wert oder ``None``. ``None`` heißt **„nicht
    hingesehen"** (kein Sensor, HA-Ausfall, Tag vor der Zuordnung) und ist
    ausdrücklich nicht dasselbe wie ``"unbestimmt"`` (= „hingesehen, Seite
    nicht zuordenbar"). Nur ``None`` fehlt in der Abdeckung.
    """

    kwh: Optional[float] = None
    modus: Optional[str] = None
    #: Der Slot dieser Stunde (0–23, Rückwärts-Raster wie die Tageszeile) —
    #: ``None``, wo der Aufrufer ihn nicht braucht. Die Tagesfaltung ignoriert
    #: ihn; der Tag-Verlauf (Bauschnitt 5) braucht ihn, um die Menge wieder
    #: auf ihre Stunde zu legen.
    stunde: Optional[int] = None
    #: N-846 (Modul-Kopf, Punkt 3): trägt die gespeicherte Leistung diese Stunde? Der Lader der Stundenzeilen setzt es
    #: aus der Art des Schlüssels ({@link leistung_traegt_stunde}). ``None`` = aus der Menge: ein Wert (auch 0,0) trägt,
    #: keiner trägt nicht — so bleiben Erzeuger, die die Art nicht kennen (Kanal-Stunden, reine Rechnungen), wie sie sind.
    getragen: Optional[bool] = None

    @property
    def ist_getragen(self) -> bool:
        """Trägt die gespeicherte Leistung diese Stunde (N-846, E1)?"""
        return self.kwh is not None if self.getragen is None else self.getragen


def leistung_traegt_stunde(komponenten: Optional[dict], inv_id: str, modus: Optional[str]) -> bool:
    """N-846 (E1): trägt die gespeicherte Leistung einer Stundenzeile (``TagesEnergieProfil.komponenten``) die Stunde des
    Geräts ``inv_id`` in der Betriebsart ``modus``?

    Ja, wenn für die Stunde «Leistung gesamt» (``waermepumpe_<id>``) oder das Leistungsfeld genau dieser Betriebsart
    (``waermepumpe_<id>_<modus>``) mit einem Zahlenwert gespeichert ist — 0,0 ist eine Messung (das Gerät stand). Nein ohne
    Wert oder mit nur der Leistung einer anderen Betriebsart. Die ID wird exakt verglichen (``waermepumpe_1`` ist nicht
    ``waermepumpe_12``), wie in ``energie.waermepumpe_kwh_je_investition``.
    """
    if not komponenten:
        return False
    gesamt = f"{WAERMEPUMPE_KOMPONENTEN_PREFIXE[0]}{inv_id}"
    passend = {gesamt} if not modus else {gesamt, f"{gesamt}_{modus}"}
    return any(isinstance(wert, (int, float)) and str(key) in passend for key, wert in komponenten.items())


@dataclass(frozen=True)
class ModusSplit:
    """Das Ergebnis der Faltung für **ein** Gerät über einen Zeitraum."""

    #: kWh je Kanon-Modus — **alle Klassen des Kanons**, auch die, die nie
    #: gespeichert werden (s. Modul-Kopf, Punkt 1). Modi ohne Stunde fehlen.
    #: ⚠ Hier stand „alle sechs Klassen"; seit N-336 sind es sieben. Eine Zahl
    #: im Text altert mit jeder Kanon-Änderung — die Menge selbst nicht.
    kwh_je_modus: dict[str, float] = field(default_factory=dict)

    #: Stunden mit gültigem Modus-Signal (auch ``unbestimmt``/``aus`` zählen —
    #: eedc hat hingesehen), deren Leistung gespeichert ist (N-846: eine Stunde,
    #: die die Leistung nicht trägt, ist nicht erfasst). Das Qualitätsmaß, nicht die Menge.
    #:
    #: ⚑ **Hier stand bis zum Bau ein zweites Feld ``stunden_ohne_signal``.** Es
    #: ist wieder raus, weil eine eigene Probe gezeigt hat, dass es im echten
    #: Pfad **strukturell immer 0** wäre: der Lader filtert Stundenzeilen ohne
    #: Modus-Spur schon in SQL weg, sie erreichen die Faltung nie. Ein Feld, das
    #: nur in einer Fixture einen Wert hat, wird später als Messwert gelesen —
    #: und die Aussage trägt ``abdeckung_h`` ohnehin (3 von 720 Stunden sagt
    #: alles, was „eedc hat kaum hingesehen“ heißen soll).
    abdeckung_h: float = 0.0

    #: Die **volle** Energiemenge des Zeitraums für dieses Gerät — die
    #: Tagesmenge des Zählerpfads, wo es sie gab, sonst die Summe der gezählten
    #: Stunden des Leistungspfads (N-846: ohne die Stunden, die die Leistung
    #: nicht trägt). ``None``, wenn der Zeitraum gar keine Menge trug.
    #:
    #: ⚑ **Wozu, wenn es doch ``erfasst_kwh`` gibt** (F-52): ``erfasst_kwh``
    #: zählt nur Stunden **mit** Modus-Signal. Die Zeile „nicht aufgeteilt"
    #: soll aber ausdrücklich auch die Stunden tragen, in denen eedc *nicht
    #: hingesehen* hat (Konzept §4). Der Unterschied ist genau ``bezug_kwh −
    #: erfasst_kwh``.
    #:
    #: ⚠ **Der Schreibpfad benutzt dieses Feld nicht** und darf es nicht: dort
    #: ist der Bezug der **gepflegte Monatswert** aus der Zeile, gegen den die
    #: Invariante prüft (zwei Pfade ⇒ möglicher Widerspruch). Hier gibt es nur
    #: einen Pfad — für den *laufenden* Monat existiert keine Monatszeile, und
    #: ohne Bezug bliebe „nicht aufgeteilt" stumm bei 0.
    bezug_kwh: Optional[float] = None

    @property
    def aufgeteilt_kwh(self) -> float:
        """Σ der Modi, für die es eine gespeicherte Teilmenge gibt."""
        return sum(self.kwh_je_modus.get(m, 0.0) for m in AUFGETEILTE_MODI)

    @property
    def erfasst_kwh(self) -> float:
        """Σ **aller** Stunden mit Modus-Signal — inkl. Lüften, Aus, Unbestimmt."""
        return sum(self.kwh_je_modus.values())

    def teilmenge_kwh(self, modus: str) -> float:
        """kWh eines einzelnen Modus (0.0, wenn er im Zeitraum nicht vorkam)."""
        return self.kwh_je_modus.get(modus, 0.0)

    @property
    def ist_leer(self) -> bool:
        """Keine einzige Stunde mit Modus-Signal — es gibt nichts auszuweisen."""
        return self.abdeckung_h <= 0


def falte_modus_split_tag(
    stunden: Sequence[ModusStunde],
    *,
    tages_kwh: Optional[float] = None,
) -> ModusSplit:
    """Faltet die Stunden **eines Tages** für ein Gerät.

    Args:
        stunden: die Stundenzeilen des Tages für dieses Gerät. Reihenfolge und
            Vollständigkeit sind egal — fehlende Stunden sind schlicht nicht
            dabei.
        tages_kwh: die zählerbasierte Tagesmenge dieses Geräts, **als Betrag**.
            Ist sie vorhanden (> 0), ist sie der Bezug des Tages, und die
            Stundenform wird nach der Regel des Modul-Kopfs (Punkt 4) darauf
            normiert. ``None`` oder 0 ⇒ keine Normierung, Bezug ist die Summe
            der gezählten Stunden.

    Returns:
        Den ``ModusSplit`` dieses Tages.

    Die Regel «Die Leistung teilt nur auf, was sie trägt» (N-846, Entscheide der
    Fachverantwortung Wärme/Klima 8.12.2026, E1–E5):

    * **getragen** (E1): ``ModusStunde.ist_getragen``; eine Stunde **ohne**
      Betriebsart zählt wie bisher nur in den Nenner (U1);
    * **nicht getragen** (E2): keine Teilmenge, nicht im Nenner, nicht in der
      Abdeckung;
    * **Normierung** (E3): nach oben nur, wenn jede Stunde mit Betriebsart
      getragen ist; sonst ``min(1, Tagesmenge ÷ Summe)``;
    * **Bezug** (E4): die Tagesmenge — was die Teilmengen nicht erreichen, ist
      *„nicht aufgeteilt"*; ohne Tagesmenge die Summe der gezählten Stunden (U6);
    * **keine getragene Stunde** (E5/U5): keine Teilmenge, Abdeckung 0 — der Tag
      zeigt keine Aufteilung (``ist_leer``), sein Bezug zählt im Monat zu
      *„nicht aufgeteilt"*.

    ⚠ Die Normierung skaliert **alle** Modi mit demselben Faktor. Sie verändert
    also die Aufteilung nicht, nur ihr Niveau — genau das ist gewollt: der
    Leistungspfad kennt die *Form* am besten, der Zählerpfad die *Menge*.
    """
    kwh_je_modus: dict[str, float] = {}
    abdeckung = 0.0
    nenner = 0.0
    traegt_den_tag = True

    for eintrag in stunden:
        # `or 0.0` ist hier korrekt und nicht die 0-Werte-Falle: eine getragene
        # Stunde mit 0,0 trägt zur Summe nichts bei, bleibt aber für die
        # Abdeckung eine erfasste Stunde (das Gerät stand — auch das ist eine Messung).
        menge = abs(float(eintrag.kwh or 0.0))
        if eintrag.modus is None:
            # U1: sie zählt weiter in den Nenner der Normierung, aber zu keiner
            # Teilmenge und nicht zur Abdeckung.
            nenner += menge
            continue
        if not eintrag.ist_getragen:
            # E2: die Leistung trägt die Stunde nicht — keine Teilmenge, nicht im
            # Nenner, nicht erfasst; der Tag wird nicht nach oben normiert (E3).
            traegt_den_tag = False
            continue
        nenner += menge
        abdeckung += 1.0
        kwh_je_modus[eintrag.modus] = kwh_je_modus.get(eintrag.modus, 0.0) + menge

    ziel = abs(float(tages_kwh)) if tages_kwh is not None else 0.0
    if ziel <= 0:
        # U6: ohne Tagesmenge keine Normierung, Bezug = Summe der gezählten Stunden.
        return ModusSplit(kwh_je_modus=kwh_je_modus, abdeckung_h=abdeckung,
                          bezug_kwh=nenner if nenner > 0 else None)
    if nenner > 0:
        faktor = ziel / nenner
        if not traegt_den_tag:
            faktor = min(1.0, faktor)        # E3: nach unten immer, nach oben nie
        kwh_je_modus = {m: v * faktor for m, v in kwh_je_modus.items()}
    # E4: der Bezug ist die Tagesmenge — „nicht aufgeteilt" ist die Differenz
    # zweier gleich normierter Größen, und was die Teilmengen nicht erreichen, steht dort.
    return ModusSplit(
        kwh_je_modus=kwh_je_modus, abdeckung_h=abdeckung, bezug_kwh=ziel
    )


#: Die Betriebsarten, für die der abgeleitete Kanal „Strom je Betriebsart" eine Menge führt (HA-Bauform E4d). Heizen,
#: Warmwasser und Kühlen sind die Teilmengen, die der Monatsabschluss speichert (``AUFGETEILTE_MODI``); Lüften und
#: Entfeuchten werden **erfasst, nicht bewertet** (Konzept Wärme/Klima §5.4) — kein Leser faltet sie in eine Zahl, sie
#: stehen im Rest des Monats wie bisher (D11). ``aus`` und ``unbestimmt`` haben keine Menge: ihr Strom ist Rest.
MODUS_STROM_ERFASST: tuple[str, ...] = ("heizen", "warmwasser", "kuehlen", "lueften", "entfeuchten")
#: Schlüssel des Rests in {@link modus_strom_der_stunde}: Strom der Stunde ohne Betriebsart-Aussage (keine Mitschrift,
#: ``aus``/``unbestimmt``, unvollständig belegte Stunde, Zählerlücke).
MODUS_STROM_REST: str = "rest"


def modus_strom_der_stunde(
    strom_kwh: Optional[float], anteile: Optional[dict[str, float]], *, stunde_eindeutig: bool = True,
) -> tuple[dict[str, float], float]:
    """Der Strom EINER Stunde je Betriebsart — die Regel des abgeleiteten Kanals (HA-Bauform E4d, Bauplan §8a).

    ``Strom der Stunde × Anteil der Betriebsart`` aus der Mitschrift (HA-Bauform E1: Verweildauer je Kanon-Modus als
    Bruchteil der Stunde). Was keinen Anteil einer erfassten Betriebsart trägt, ist Rest (K5, *nicht aufgeteilt*):
    eine Stunde ohne Mitschrift („nicht hingesehen"), die Anteile von ``aus``/``unbestimmt``, ein unvollständig belegter
    Rest der Stunde. ⚠ Nichts wird hochgerechnet — dieselbe Zusicherung wie {@link falte_modus_split_tag}.

    Args:
        strom_kwh: die Menge der Stunde (K3 — der Aufrufer fragt ``wp_strom_aufteilung``), ``None`` = keine.
        anteile: ``{modus: anteil}`` der Mitschrift dieser Stunde, ``None`` = keine Mitschrift-Zeile.
        stunde_eindeutig: ``False``, wenn die Menge mehr als diese eine Stunde trägt (Zählerlücke: der Zuwachs der
            fehlenden Stunden steht in dieser Zeile) — dann gibt es keine Betriebsart-Aussage über sie, alles ist Rest.

    Returns:
        ``({modus: kWh} für MODUS_STROM_ERFASST, rest_kWh)``; Σ = ``strom_kwh`` (bzw. 0). Die Abdeckung (Stunden mit
        Signal) zählt der Aufrufer an der Mitschrift, nicht an der Menge — wie ``ModusSplit.abdeckung_h``.

    ⭐ **Gleich der Bestands-Faltung, wo die Stunde einen Modus hat.** ``falte_modus_split_tag`` legt die ganze Menge
    der Stunde auf ihren Gewinner; mit Anteil 1,0 ist das dieselbe Zahl. In einer Wechselstunde (zwei Modi in einer
    Stunde) teilt der Kanal nach Verweildauer, der Bestand gibt alles dem länger gelaufenen — die Abweichung je Stunde
    ist höchstens die Menge dieser Stunde (Gleichheitsprobe ``test_kanal_modus_strom.py``).
    """
    menge = max(0.0, float(strom_kwh or 0.0))
    je = {m: 0.0 for m in MODUS_STROM_ERFASST}
    if not stunde_eindeutig or not anteile:
        return je, menge
    belegt = 0.0
    for m in MODUS_STROM_ERFASST:
        a = max(0.0, float(anteile.get(m) or 0.0))
        je[m] = menge * a
        belegt += je[m]
    return je, max(0.0, menge - belegt)


def summiere_modus_split(splits: Iterable[ModusSplit]) -> ModusSplit:
    """Addiert Tages-Splits zu einem Zeitraum-Split (Σ über Tage ist assoziativ).

    Bewusst getrennt von {@link falte_modus_split_tag}: die **Normierung ist
    tagesweise**, weil die Zählersumme tagesweise vorliegt. Ein Monat, den man
    in einem Rutsch faltet, würde einen Tag ohne Zählerspur mit dem Faktor
    eines anderen Tages skalieren.
    """
    kwh_je_modus: dict[str, float] = {}
    abdeckung = 0.0
    # ``None`` bleibt ``None``, solange KEIN Tag einen Bezug hatte — „keine
    # Aussage" statt einer 0, die wie eine Messung aussieht (ADR-002/P4).
    bezug: Optional[float] = None
    for split in splits:
        abdeckung += split.abdeckung_h
        if split.bezug_kwh is not None:
            bezug = (bezug or 0.0) + split.bezug_kwh
        for modus, wert in split.kwh_je_modus.items():
            kwh_je_modus[modus] = kwh_je_modus.get(modus, 0.0) + wert
    return ModusSplit(
        kwh_je_modus=kwh_je_modus, abdeckung_h=abdeckung, bezug_kwh=bezug
    )


def teilmengen_passen(
    split: ModusSplit,
    gesamt_kwh: Optional[float],
    *,
    toleranz_kwh: float = 0.5,
) -> bool:
    """Hält die Teilmengen-Invariante ``Σ Teilmengen ≤ Gesamt``? (Konzept §9)

    **Das ist der eigentliche Schutz dieses Bauteils, nicht die Normierung**
    (Modul-Kopf, Punkt 3). Der Stunden- und der Monats-Wert stammen aus zwei
    verschiedenen Pfaden; genau dieses Paar lag bei der Wallbox schon einmal um
    Faktor ≈ 2 auseinander (#356, Achse-2-Drift). Dazu kommt der ganz normale
    Fall, dass jemand den Monatswert kleiner von Hand pflegt.

    ``toleranz_kwh`` fängt Rundung ab, nicht Drift: eine halbe Kilowattstunde
    über einen Monat ist Rechengenauigkeit, alles darüber ist ein Widerspruch,
    der nicht gespeichert werden darf.

    ``gesamt_kwh is None`` ⇒ ``False``: ohne Gesamtwert gibt es nichts, wovon
    die Teilmenge eine Teilmenge wäre.
    """
    if gesamt_kwh is None:
        return False
    return split.aufgeteilt_kwh <= float(gesamt_kwh) + toleranz_kwh


def heiz_effizienz_gepflegt(parameter: Optional[dict]) -> Optional[float]:
    """Der **gepflegte** Heiz-Wirkungsgrad einer Wärmepumpe — oder ``None``.

    Aus ihm entsteht die abgeleitete Heizwärme (``strom × faktor``, Konzept
    §3.4). Welcher Parameter gilt, sagt ``effizienz_modus``:

    ==================  ==========================
    ``gesamt_jaz``      ``jaz``
    ``scop``            ``scop_heizung``
    ``getrennte_cops``  ``cop_heizung``
    ==================  ==========================

    ⚠ **Nie aus einem Default.** ``PARAM_WAERMEPUMPE_DEFAULTS`` trägt
    ``jaz: 3.5`` — wer die Defaults anwendet, erfindet für **jede** ungepflegte
    Wärmepumpe eine Wärmemenge und damit eine Ersparnis, eine CO₂-Zahl und
    einen Kostenvergleich. Genau das verbietet Konzept §3.4 („nur wenn die JAZ
    gepflegt ist"), und genau das ist die N-258-Klasse. Deshalb liest diese
    Funktion **roh** aus ``parameter`` und liefert ``None``, wenn dort nichts
    steht.

    Unplausible Werte (``≤ 0``) gelten als ungepflegt: ein Faktor 0 machte aus
    jedem Heizbetrieb 0 kWh Wärme, was schlimmer ist als keine Angabe.

    ⚑ Es gibt im Baum vier weitere Stellen, die dieselbe Fallunterscheidung von
    Hand machen (``vorschlag_service``, ``daten_checker/stammdaten``,
    ``investitionen/roi``, ``core/calculations``). Sie hier mit umzustellen
    wäre eine Auftragsausweitung — der Befund ist als Nebenfund notiert.
    """
    params = parameter or {}
    modus = params.get("effizienz_modus") or "gesamt_jaz"
    schluessel = {
        "gesamt_jaz": "jaz",
        "scop": "scop_heizung",
        "getrennte_cops": "cop_heizung",
    }.get(modus)
    if schluessel is None:
        return None
    wert = params.get(schluessel)
    if wert is None:
        return None
    try:
        faktor = float(wert)
    except (TypeError, ValueError):
        return None
    return faktor if faktor > 0 else None


def abgeleitete_heizwaerme_kwh(
    strom_heizen_kwh: Optional[float], parameter: Optional[dict]
) -> Optional[float]:
    """``strom_heizen × Heiz-Effizienz`` — oder ``None``, wenn eines von beiden fehlt.

    **Die Umkehrung einer Rechnung, die eedc seit jeher macht.**
    ``core/calculations.py`` teilt eine *geschätzte Jahres-Wärme* durch die JAZ,
    um auf den Strom zu kommen. Die Richtung hier ist die genauere: der Strom
    ist gemessen und monatsgenau, die Jahresschätzung war geraten.

    ``None`` heißt „keine Aussage" und ist nicht 0 — ohne gepflegte Effizienz
    weiß eedc die Wärmemenge schlicht nicht (ADR-002/P4).
    """
    if strom_heizen_kwh is None:
        return None
    faktor = heiz_effizienz_gepflegt(parameter)
    if faktor is None:
        return None
    return float(strom_heizen_kwh) * faktor


def unbekannte_modi(split: ModusSplit) -> set[str]:
    """Modi im Ergebnis, die nicht zum Kanon gehören — für den Wächter.

    Leer im Normalfall. Nicht leer heißt: irgendwo hat jemand einen Rohwert
    durchgereicht, statt ihn über ``normalisiere_betriebsmodus`` zu schicken.
    """
    return set(split.kwh_je_modus) - set(BETRIEBSMODUS_KANON)


def abdeckung_ueber_geraete(bisher_h: float, weiteres_geraet_h: float) -> float:
    """Modus-Abdeckung **mehrerer Geräte** desselben Zeitraums zusammenführen (**W-17**).

    ⛔ **Eine Menge ist additiv, ein Zeitraum nicht** (SOLL §2.3). Bis zum
    26.08.2026 summierten drei Stellen ``abdeckung_h`` über die *Geräte* einer
    Anlage — bei zwei Wärmepumpen mit je 18 erfassten Stunden stand dort **36
    Stunden an einem Tag**. Gemeldet hat es dietmar1968 (T89667 #210) an seiner
    Tagesansicht; im Monat hatte dieselbe Rechnung 372 von 624 möglichen
    Stunden ausgewiesen und war damit plausibel genug, um monatelang
    unbemerkt zu bleiben.

    ⭐ *Eine Kennzahl ohne erkennbare Obergrenze verbirgt ihren eigenen
    Kategorienfehler.* Der Tag hat den Fehler nur deshalb sichtbar gemacht,
    weil jeder Leser seine Obergrenze kennt.

    **Warum das Maximum und nicht die Vereinigung.** Exakt wäre die Vereinigung
    der erfassten Stunden über alle Geräte — sie ist aus den je Gerät bereits
    verdichteten Summen aber **nicht mehr rekonstruierbar**: In
    ``abdeckung_h`` steht eine Anzahl, keine Stundenliste. Das Maximum ist die
    **Untergrenze** dieser Vereinigung (mindestens so viele Stunden wurden
    beobachtet) und überschreitet den Zeitraum nie. Zwischen einer Zahl, die zu
    klein sein kann, und einer, die einen Tag mit 36 Stunden behauptet, ist die
    Wahl keine Geschmacksfrage.

    ⚠ **Über die ZEIT bleibt es eine Summe.** Diese Funktion gilt ausschließlich
    für die Achse *Gerät*. ``summiere_modus_split`` (über Tage),
    ``investitionen/dashboard_waermepumpe.py``/``ha_export/investition_sensoren.py`` (über Monate **eines** Geräts) und
    ``JahrAggregat.tsx`` (über Monate) addieren weiterhin — und das ist richtig,
    ein Jahr hat 8760 Stunden. Wer diese Funktion dorthin trägt, baut den
    Fehler in der Gegenrichtung ein.

    Args:
        bisher_h: die bereits zusammengeführte Abdeckung des Zeitraums.
        weiteres_geraet_h: die Abdeckung **eines weiteren Geräts** im **selben**
            Zeitraum.

    Returns:
        Die Abdeckung des Zeitraums über beide.
    """
    return max(float(bisher_h or 0.0), float(weiteres_geraet_h or 0.0))
