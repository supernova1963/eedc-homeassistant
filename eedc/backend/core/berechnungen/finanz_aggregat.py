"""Finanz-Aggregat: Einspeise-Erlös + EV-/BKW-Ersparnis über die Read-Sites.

Single Source of Truth für die **finanzielle** Monats-Aggregation der
Netto-Ertrags-Kachel (Cockpit, Jahres-/Anlagenbericht-PDF, HA-Export). Die
Formel war an jeder Read-Site dupliziert — und driftete: einige Sites
rechneten `Σ(Eigenverbrauch) × Ø-Netzbezugspreis`, andere
`Σ(eigenverbrauch_m × flexpreis_m)`. Bei Flex-Tarifen (Tibber/aWATTar/EPEX)
laufen beide auseinander, sobald Preis UND EV/Netzbezug-Split monatlich
variieren (rilmor-mhrs #326: Sommer-EV fällt aus der netzbezug-Gewichtung).

Dieser Helper rechnet **ausschließlich per-Monat** und summiert:

    ev_ersparnis   = Σ( eigenverbrauch_ohne_verluste_m × netzbezug_preis_cent_m / 100 )
    bkw_ersparnis  = Σ( bkw_rest_eigenverbrauch_m × ev_preis_cent_m / 100 )   (P9: nur Monate ohne erfasste BKW-Erzeugung)
    einspeise_erloes = Σ einspeise_erloes_euro(...)   (§51-bereinigt)

- Eigenverbrauch pro Monat über den kanonischen `berechne_verbrauchs_kennzahlen`
  (inkl. Speicher- + V2H-Entladung). **Bewertet** wird er ohne die Wandlungsverluste
  des Monats, wenn der Messpunkt-Vertrag hält (N-588, ADR-002/**P15**,
  ``pv_verteilung.eigenverbrauch_ohne_verluste_kwh``) — nur der ``ev``-Posten: der
  BKW-Rest ist eine AC-Messung am Gerät, kein String, und bleibt.
- `bkw_eigenverbrauch_kwh` ist **kein Zusatzposten**, sondern der Ersatzträger
  für BKW-Monate ohne erfasste Erzeugung — sonst zählte derselbe Fluss zweimal
  (ADR-002/**P9**, `bkw_finanz_beitrag` entscheidet das je Zeile, s. u.).
- Einspeise-Erlös pro Monat über `einspeise_erloes_euro` (§51 EEG-Abzug).
- `netzbezug_preis_cent` ist der bereits **aufgelöste** Monatspreis
  (`aufgeloester_monatspreis`: gepflegt → gemessen → Zeitfenster → Stamm) — die
  Auflösung bleibt beim Caller, weil sie die Datenbank braucht (ADR-001: Layer
  DB-frei). `netzbezug_preis_herkunft` sagt, welche Stufe gegriffen hat.

WICHTIG zu „Sonstige": Der Helper kennt KEINE Investition und filtert NICHT.
Die Sichtbarkeitsregel (``aktiv`` + Laufzeit-Fenster Anschaffung→Stilllegung)
gilt für Finanzpositionen genauso wie für alles andere — der Caller übergibt das
bereits gefilterte ``sonstige_netto_euro`` als Skalar
(siehe `aggregiere_sonstige_je_monat`, [[feedback_keine_erfundenen_ausnahmeregeln]]).

`netto_ertrag_euro` ist die **naive** Summe aller vier Komponenten. Sites mit
Zusatz-Logik (z. B. Cockpit zieht den USt-Eigenverbrauch ab) nutzen die
Einzel-Komponenten und bauen ihren Netto-Ertrag selbst zusammen.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

from backend.core.berechnungen.einspeise_erloes import einspeise_erloes_euro
from backend.core.berechnungen.pv_verteilung import eigenverbrauch_ohne_verluste_kwh
from backend.core.berechnungen.verbrauch import berechne_verbrauchs_kennzahlen


@dataclass
class FinanzMonatsZeile:
    """Neutrale Monats-Zeile für die Finanz-Aggregation (keine ORM-Objekte).

    Energiemengen in kWh, Preise in ct/kWh. ``netzbezug_preis_cent`` ist der
    bereits aufgelöste Monats-Flexpreis (Caller ruft
    ``resolve_netzbezug_preis_cent``). Alle Felder None-tolerant über Defaults.

    **Kontrakt der beiden BKW-Eingänge (ADR-002/P9).** ``pv_erzeugung_kwh`` ist
    die Erzeugung **hinter dem Hauszähler** — PV-Module *und* Balkonkraftwerke;
    aus ihr leitet der Helper den Eigenverbrauch ab.
    ``bkw_eigenverbrauch_kwh`` trägt deshalb **ausschließlich** den gemessenen
    Eigenverbrauch solcher BKW-Monate, deren Erzeugung NICHT in
    ``pv_erzeugung_kwh`` steckt. Die Aufteilung entscheidet je (BKW, Monat)
    ``bkw_finanz_beitrag`` — sie hier selbst zu treffen ist der Fehler, den
    diese Aufteilung abstellt (jede der vier Read-Sites hatte ihn anders
    getroffen, #326-Inventur).
    """

    einspeisung_kwh: float = 0.0
    netzbezug_kwh: float = 0.0
    pv_erzeugung_kwh: float = 0.0
    speicher_ladung_kwh: float = 0.0
    speicher_entladung_kwh: float = 0.0
    v2h_entladung_kwh: float = 0.0
    #: §9.2 — an Dritte abgegebene kWh (vom Eigenverbrauch abgezogen, Layer).
    abgabe_dritte_kwh: float = 0.0
    bkw_eigenverbrauch_kwh: float = 0.0
    netzbezug_preis_cent: float = 0.0
    #: Teil 2u (Regel 5): Netzladung, Wirkungsgrad und Netzstrom vom Vortag — die Ersparnis bewertet denselben
    #: Eigenverbrauch wie die Energie-Seite (``berechne_verbrauchs_kennzahlen``). ``None`` ⇒ bitgleich.
    speicher_netzladung_kwh: Optional[float] = None
    speicher_wirkungsgrad_prozent: float = 95.0
    netz_im_speicher_kwh: float = 0.0
    #: Nachtrag N2: die Teilung je Speicher (``SpeicherTeil``), bei mehreren Speichern.
    speicher_teile: tuple = ()
    #: Der Preis, mit dem die **Eigenverbrauchs-Ersparnis** bewertet wird —
    #: ``None`` ⇒ es gilt ``netzbezug_preis_cent`` (das bisherige Verhalten).
    #:
    #: ⭐ **Warum das ein eigener Preis ist** (SOLL Flex-Tarife **A-2**,
    #: 17.09.2026): *Gewichtet wird mit der Menge, die bewertet wird.* Die
    #: EV-Ersparnis bewertet **vermiedenen** Bezug; der fällt mittags an (PV),
    #: der tatsächliche Bezug abends und nachts. Bei einem dynamischen Tarif
    #: bewertet ein bezugsgewichteter Ø die vermiedene Menge deshalb
    #: systematisch **zu hoch** — in den Slots, in denen der Bezug vermieden
    #: wurde, gibt es gar keine gemessene Bezugsmenge, die ihn gewichten könnte.
    #:
    #: Und nach **P-1** gilt: Eine Bezugs*abrechnung* sagt nichts über den
    #: Eigenverbrauch. Für diese Größe gibt es auch auf Monatsebene keine
    #: externe Wahrheit — der abgerechnete Ø ist hier Rückfall, nicht Vorrang.
    ev_preis_cent: Optional[float] = None
    #: Woher dieser Preis stammt (``gepflegt`` · ``gemessen`` · ``zeitfenster``
    #: · ``stamm``, SoT `services/strompreis_aggregator`). ⚠ Die Zahl allein
    #: sagt nicht, ob sie eine Messung, eine Abrechnung oder ein Stammwert ist
    #: — und genau das muss eine Sicht aussprechen können (P4).
    netzbezug_preis_herkunft: Optional[str] = None
    einspeiseverguetung_cent: float = 0.0
    neg_preis_kwh: Optional[float] = None
    #: N-588: die Wandlungsverluste des Monats (Kanal-Leser, ``ErzeugungFakten.wandlungsverluste_kwh``) und der
    #: Messpunkt-Vertrag (``verluste_grund``). ``None`` ⇒ kein Abzug (F3), der Eigenverbrauch bleibt bitgleich.
    wandlungsverluste_kwh: Optional[float] = None
    verluste_grund: Optional[str] = None
    #: N-770 (30.10.2026): der PV-Anteil der Wärmepumpe P = S − N (gemessener Netzbezug zum WP-Tarif) und der Preis des
    #: eigenen WP-Tarifs — ``bewerte_eigenverbrauch`` bewertet P zum WP-Tarif, den Rest zum EV-Preis. ``None`` ⇒ alles zum
    #: EV-Preis (bitgleich wie bis dahin). Gebildet in ``monats_fakten.tarif.komponenten_anteile``.
    wp_pv_kwh: Optional[float] = None
    wp_tarif_cent: Optional[float] = None


@dataclass(frozen=True)
class EigenverbrauchBewertung:
    """Die Eigenverbrauchs-Ersparnis einer Zeile — Betrag und der Teil, der zum WP-Tarif bewertet wurde (N-770)."""

    euro: float
    #: angesetzter PV-Anteil der Wärmepumpe (kWh, auf den bewerteten Eigenverbrauch begrenzt); 0 ohne WP-Anteil
    wp_tarif_kwh: float = 0.0


def bewerte_eigenverbrauch(
    ev_kwh: float,
    ev_preis_cent: float,
    wp_pv_kwh: Optional[float] = None,
    wp_tarif_cent: Optional[float] = None,
) -> EigenverbrauchBewertung:
    """Die EINE Formel der Eigenverbrauchs-Ersparnis (N-770 E2: bis dahin auch in *Cockpit → Monat* inline).

    Ohne WP-Anteil ``ev_kwh × ev_preis / 100`` (bitgleich wie bis dahin). Mit gemessenem Netzbezug zum WP-Tarif
    (Bauplan §1): der PV-Anteil der Wärmepumpe P — auf ``[0, ev_kwh]`` begrenzt — ersetzt Strom zum **WP-Tarif**, nicht
    zum Haushaltspreis: ``(EV − P) × ev_preis / 100 + P × wp_tarif / 100``. Die Grundmenge bleibt der Eigenverbrauch ohne
    Wandlungsverluste (P15)."""
    if wp_pv_kwh is None or wp_tarif_cent is None:
        return EigenverbrauchBewertung(ev_kwh * ev_preis_cent / 100)
    p = max(0.0, min(wp_pv_kwh, ev_kwh))
    return EigenverbrauchBewertung((ev_kwh - p) * ev_preis_cent / 100 + p * wp_tarif_cent / 100, p)


@dataclass
class FinanzAggregat:
    """Aggregiertes Finanz-Ergebnis über alle Monatszeilen."""

    einspeise_erloes_euro: float
    ev_ersparnis_euro: float
    bkw_ersparnis_euro: float
    sonstige_netto_euro: float
    #: Konzept §9 Weg 2: Σ der gepflegten Erlöse von Erzeugern mit **eigenem**
    #: Einspeisetarif. Sie stehen NEBEN ``einspeise_erloes_euro``, nicht darin:
    #: dieser Posten bewertet den Anlagenzähler mit dem EINEN Satz der Anlage,
    #: jener trägt einen Betrag, den Home Assistant ausgerechnet hat.
    erzeuger_erloes_euro: float
    netto_ertrag_euro: float
    eigenverbrauch_kwh: float
    nicht_vergueteter_erloes_euro: float
    nicht_verguetete_kwh: float
    hat_neg_preis_daten: bool
    #: N-588: Σ des bewerteten Eigenverbrauchs (``eigenverbrauch_kwh`` ohne die bewertbaren Wandlungsverluste) — die
    #: Menge hinter ``ev_ersparnis_euro`` und der Eingang der USt (F4). Ohne Verluste = ``eigenverbrauch_kwh``.
    eigenverbrauch_ohne_verluste_kwh: float = 0.0
    #: N-588: Σ der abgezogenen Wandlungsverluste (0, wo der Messpunkt-Vertrag nicht hält oder keine gemessen sind).
    wandlungsverluste_kwh: float = 0.0
    #: N-770: Σ des PV-Anteils der Wärmepumpe, der zum WP-Tarif statt zum EV-Preis bewertet wurde (0 ohne Messung).
    ev_wp_tarif_kwh: float = 0.0


def ev_preis_der_zeile(z: FinanzMonatsZeile) -> float:
    """Der Preis, mit dem die Eigenverbrauchs-Ersparnis dieser Zeile bewertet wird (ct/kWh).

    ``ev_preis_cent`` (A-2: EV-gewichtet), sonst der Bezugspreis der Zeile. Eine
    Funktion statt eines Ausdrucks, weil seit N-672 (11.10.2026) ein zweiter Leser
    denselben Preis braucht: die E-Auto-Ersparnis belastet die PV-Ladung mit genau
    dem Preis, zu dem sie hier gutgeschrieben wird — eine kWh ist einmal Geld.
    """
    return z.ev_preis_cent if z.ev_preis_cent is not None else z.netzbezug_preis_cent


def berechne_finanz_aggregat(
    zeilen: Iterable[FinanzMonatsZeile],
    *,
    sonstige_netto_euro: float = 0.0,
    erzeuger_erloes_euro: float = 0.0,
) -> FinanzAggregat:
    """Aggregiert Einspeise-Erlös + EV-/BKW-Ersparnis per-Monat über alle Zeilen.

    Args:
        zeilen: pro Monat eine ``FinanzMonatsZeile`` (bereits gefiltert auf
            sichtbare/aktive Monate durch den Caller).
        sonstige_netto_euro: bereits aggregiertes Sonstige-Netto (Erträge −
            Ausgaben) über die sichtbaren Monate; fließt 1:1 in ``netto_ertrag``.
        erzeuger_erloes_euro: Σ der gepflegten Einspeise-Erlöse einzelner
            Erzeuger (Konzept §9 Weg 2). ⚠ **Kein Abzug von** ``einspeise``:
            zwei Vergütungssätze bedeuten zwei Messungen, im Anlagen-Zähler
            steht ohnehin nur die zum Anlagentarif vergütete Menge. Wer beides
            in denselben Zähler schreibt, hat ein Erfassungs-, kein
            Rechenproblem — und das kann eedc nicht sehen.

    Returns:
        FinanzAggregat mit den Einzel-Komponenten + naivem ``netto_ertrag_euro``
        (= Σ aller fünf Komponenten) + §51-Diagnose + ``hat_neg_preis_daten``
        (True, sobald **eine** Zeile ``neg_preis_kwh is not None`` hat).
    """
    einspeise = 0.0
    ev = 0.0
    bkw = 0.0
    ev_kwh = 0.0
    ev_ohne_verluste_kwh = 0.0
    nicht_verg_erloes = 0.0
    nicht_verg_kwh = 0.0
    hat_neg = False
    ev_wp_kwh = 0.0

    for z in zeilen:
        kz = berechne_verbrauchs_kennzahlen(
            pv_erzeugung_kwh=z.pv_erzeugung_kwh,
            einspeisung_kwh=z.einspeisung_kwh,
            netzbezug_kwh=z.netzbezug_kwh,
            speicher_ladung_kwh=z.speicher_ladung_kwh,
            speicher_entladung_kwh=z.speicher_entladung_kwh,
            v2h_entladung_kwh=z.v2h_entladung_kwh,
            abgabe_dritte_kwh=z.abgabe_dritte_kwh,
            speicher_netzladung_kwh=z.speicher_netzladung_kwh,
            speicher_wirkungsgrad_prozent=z.speicher_wirkungsgrad_prozent,
            netz_im_speicher_kwh=z.netz_im_speicher_kwh,
            speicher_teile=z.speicher_teile or None,
        )
        ev_kwh += kz.eigenverbrauch_kwh
        # N-588 (P15): bewertet wird der Eigenverbrauch ohne die Wandlungsverluste,
        # wenn der Messpunkt-Vertrag hält — sonst bitgleich.
        ev_bewertet = eigenverbrauch_ohne_verluste_kwh(
            kz.eigenverbrauch_kwh, z.wandlungsverluste_kwh, z.verluste_grund
        )
        ev_ohne_verluste_kwh += ev_bewertet
        # A-2: der EV-gewichtete Preis, wenn der Aufrufer ihn kennt — sonst
        # unverändert der Bezugspreis.
        ev_preis = ev_preis_der_zeile(z)
        # N-770: der PV-Anteil der Wärmepumpe zum WP-Tarif, wenn gemessen — sonst bitgleich `ev_bewertet × ev_preis`.
        ev += (_bew := bewerte_eigenverbrauch(ev_bewertet, ev_preis, z.wp_pv_kwh, z.wp_tarif_cent)).euro
        ev_wp_kwh += _bew.wp_tarif_kwh
        # Nur der Rest-Eigenverbrauch aus BKW-Monaten OHNE erfasste Erzeugung
        # (P9-Kontrakt der Zeile) — mit Erzeugung steckt er bereits in `ev`.
        # Er ist dieselbe Größe wie `ev` und trägt deshalb denselben Preis.
        bkw += (z.bkw_eigenverbrauch_kwh or 0.0) * ev_preis / 100

        erloes = einspeise_erloes_euro(
            einspeisung_kwh=z.einspeisung_kwh or 0.0,
            neg_preis_kwh=z.neg_preis_kwh,
            verguetung_ct_kwh=z.einspeiseverguetung_cent,
        )
        einspeise += erloes.erloes_euro
        nicht_verg_erloes += erloes.nicht_vergueteter_erloes_euro
        nicht_verg_kwh += erloes.nicht_verguetete_kwh
        if z.neg_preis_kwh is not None:
            hat_neg = True

    netto = einspeise + ev + bkw + sonstige_netto_euro + erzeuger_erloes_euro

    return FinanzAggregat(
        einspeise_erloes_euro=einspeise,
        ev_ersparnis_euro=ev,
        bkw_ersparnis_euro=bkw,
        sonstige_netto_euro=sonstige_netto_euro,
        erzeuger_erloes_euro=erzeuger_erloes_euro,
        netto_ertrag_euro=netto,
        eigenverbrauch_kwh=ev_kwh,
        nicht_vergueteter_erloes_euro=nicht_verg_erloes,
        nicht_verguetete_kwh=nicht_verg_kwh,
        hat_neg_preis_daten=hat_neg,
        eigenverbrauch_ohne_verluste_kwh=ev_ohne_verluste_kwh,
        wandlungsverluste_kwh=ev_kwh - ev_ohne_verluste_kwh,
        ev_wp_tarif_kwh=ev_wp_kwh,
    )
