"""Energie-Bilanz aus stündlichen ``TagesEnergieProfil``-Rows (ADR-001).

Single Source of Truth für die **Σ-über-Stunden**-Bilanz eines beliebigen
Zeitfensters (ein Tag, ein Monat). Die NULL-/Summen-Semantik ist 1:1 die des
Monats-Endpoints ``get_monatsauswertung`` (energie_profil/monat.py): NULL-
Stunden zählen **nicht** als 0, Überschuss/Defizit/Direktverbrauch nur wenn
PV **und** Verbrauch vorhanden, Batterie richtungsgetrennt.

Eine **Summe** darf dabei 0 bleiben (additiv, richtungssicher), eine
**Differenz** nicht: ``eigenverbrauch_kwh`` ist ``None``, solange keine
einzige Stunde einen PV-Wert trug — sonst entsteht aus gemessener
Einspeisung ohne PV-Zähler ein negativer Eigenverbrauch. Regel und
Begründung: ``docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md``; Träger ist
``pv_erfasst``.

Eine Summe darf 0 bleiben — **behaupten** darf sie es nicht. Deshalb trägt
jede der vier Achsen ihr eigenes ``*_erfasst``-Flag (``pv`` · ``verbrauch`` ·
``einspeisung`` · ``netzbezug``). Der Layer liefert weiterhin Zahl **und**
Träger; ob daraus „0" oder „—" wird, entscheidet die anzeigende Schicht
(``services/energie_profil/tage_werte.py``) — dieselbe Arbeitsteilung wie seit
jeher bei der PV. Bis 15.08.2026 gab es den Träger nur dort, und die Netz-Seite
lieferte 0.0 ohne jede Unterscheidung (T89667 #162).

Damit gilt für jedes additive Feld die Invariante

    Σ ( bilanz_aus_stundenrows(tag_n) )  ==  bilanz_aus_stundenrows(ganzer_monat)

per Konstruktion — die der Symmetrie-Test
``test_tage_werte_symmetrie`` gegen den bestehenden Monats-Endpoint absichert
([[feedback_aggregator_symmetrie]]). Die Tages-Werte-Embed-Sicht (IA v4 E3,
Cockpit/Monat) speist sich daraus, statt die Aggregat-Logik im Frontend zu
duplizieren ([[feedback_aggregations_drift]]).

DB-frei: nimmt eine Iterable beliebiger Objekte mit den Attributen
``pv_kw``/``verbrauch_kw``/``einspeisung_kw``/``netzbezug_kw``/``batterie_kw``/
``waermepumpe_kw`` (duck-typed → ORM-Rows wie Test-Stubs).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Iterable, Optional, Protocol

from backend.core.berechnungen.kennzahlen import (
    autarkie_prozent,
    eigenverbrauchsquote_prozent,
)
from backend.core.berechnungen.spannen import spanne_roh
from backend.core.berechnungen.verbrauch import berechne_verbrauchs_kennzahlen


def _eigenverbrauch_kwh(
    *, pv_kwh: float, einspeisung_kwh: float, netzbezug_kwh: float,
    speicher_ladung_kwh: float, speicher_entladung_kwh: float,
    v2h_entladung_kwh: float = 0.0,
) -> float:
    """Eigenverbrauch eines Zeitfensters — **die eine Formel** (N-635, 05.10.2026).

    Direktverbrauch + Speicher-Entladung, gebildet von
    ``verbrauch.berechne_verbrauchs_kennzahlen`` (ADR-001: eine Formel an einem
    Ort). Dieselbe Formel rechnet der Monat (Monats-Fakten) und das
    HA-Energie-Dashboard (``src/data/energy.ts::computeConsumptionSingle``:
    ``used_solar`` + ``used_battery``). Bis 05.10.2026 stand hier für Tag und
    Monat-aus-Tagen ``PV − Einspeisung`` — das zählt die Speicher-**Ladung** als
    Eigenverbrauch statt der **Entladung**: ΔSoC und Ladeverlust landeten im
    Eigenverbrauch, der Tag lag dann über seinem Gesamtverbrauch (Matrix-Form
    M02: 12,0 statt 11,0 kWh bei 11,0 kWh Gesamtverbrauch). Ohne Speicher sind
    beide Formeln gleich.

    #110: ``v2h_entladung_kwh`` (Rückspeisung des E-Autos ins Haus) ist der eigene
    Summand des Monats (`verbrauch.py`: Direktverbrauch + Entladung + V2H) — Default 0.
    """
    return berechne_verbrauchs_kennzahlen(
        pv_erzeugung_kwh=pv_kwh,
        einspeisung_kwh=einspeisung_kwh,
        netzbezug_kwh=netzbezug_kwh,
        speicher_ladung_kwh=speicher_ladung_kwh,
        speicher_entladung_kwh=speicher_entladung_kwh,
        v2h_entladung_kwh=v2h_entladung_kwh,
    ).eigenverbrauch_kwh


class _StundenRow(Protocol):
    pv_kw: Optional[float]
    verbrauch_kw: Optional[float]
    einspeisung_kw: Optional[float]
    netzbezug_kw: Optional[float]
    batterie_kw: Optional[float]
    waermepumpe_kw: Optional[float]


@dataclass
class TagesBilanz:
    """Σ-über-Stunden-Bilanz eines Zeitfensters. Alle kWh additiv über Tage."""

    # Additive kWh-Summen (Σ stündlicher kW × 1 h)
    erzeugung_kwh: float            # = Σ pv_kw (registry: erzeugung); 0.0 auch wenn
                                    #   KEINE Stunde einen PV-Wert trug — dafür
                                    #   steht `pv_erfasst`, s. u.
    gesamtverbrauch_kwh: float      # = Σ verbrauch_kw
    einspeisung_kwh: float
    netzbezug_kwh: float
    ueberschuss_kwh: float          # = Σ max(0, pv − verbrauch)
    defizit_kwh: float              # = Σ max(0, verbrauch − pv)
    direktverbrauch_kwh: float      # = Σ min(pv, verbrauch)
    # = Direktverbrauch + Speicher-Entladung (`_eigenverbrauch_kwh`, N-635); ohne
    # Speicher = erzeugung − einspeisung. `None`, wenn keine einzige
    # Stunde einen PV-Wert trug: eine Differenz ohne Minuenden ist keine Zahl,
    # sondern eine Lücke (`docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md`).
    eigenverbrauch_kwh: Optional[float]
    speicher_ladung_kwh: float      # = Σ max(0, −batterie_kw)
    speicher_entladung_kwh: float   # = Σ max(0,  batterie_kw)
    wp_strom_kwh: float             # = Σ waermepumpe_kw
    # Nicht-additive Quoten (%) — None wenn Nenner 0
    autarkie_prozent: Optional[float]
    ev_quote_prozent: Optional[float]
    speicher_effizienz_prozent: Optional[float]
    # Datenqualität
    stunden: int
    # True, sobald EINE Stunde `pv_kw is not None` trug. Trennt „0 kWh
    # gemessen" (Nacht/Schnee/Anlage aus — gültig) von „PV nirgends erfasst"
    # (kein kWh-Zähler je Erzeuger — Lücke). Wer eine PV-abhängige Größe
    # anzeigt, prüft dieses Feld, nicht `erzeugung_kwh > 0`.
    pv_erfasst: bool = False
    # Dieselbe Trennung für die drei übrigen Achsen der Bilanz. Bis 15.08.2026
    # gab es sie nur für die PV — die Netz-Seite konnte „nicht gemessen"
    # überhaupt nicht ausdrücken und lieferte 0.0. Sichtbar geworden an
    # Strikers Januar (T89667 #162): Einspeisung aus der HA-Historie vorhanden,
    # Netzbezug nirgends erfasst, und die Tageszeile behauptete „0 kWh
    # Netzbezug" neben einem korrekten „—" in der PV-Spalte derselben Zeile.
    # Regel und Begründung unverändert `docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md`;
    # Träger statt `> 0`, damit eine gemessene Null eine Aussage bleibt.
    verbrauch_erfasst: bool = False
    einspeisung_erfasst: bool = False
    netzbezug_erfasst: bool = False
    # HA-Bauform E4d (Bauplan §8a, Rest N-585): dieselbe Trennung für den Wärmepumpen-Strom — eine Stunde mit
    # `waermepumpe_kw is not None` trug einen Wert, auch 0. Eine gemessene 0 ist erfasst (F-5): „kein Betrieb", nicht
    # „keine Wärmepumpe" — die Anzeige liest dieses Feld, nicht `wp_strom_kwh > 0`.
    wp_erfasst: bool = False
    #: Etappe 1 «HA-Parität» (Harte Regel Nr. 2 c): der Speicher-Zähler der Richtung führt am Tag eine Zeile — eine 0 ist
    #: dann eine 0, nicht «—». Gesetzt nur von der Kanal-Komposition (``bilanz_zeitraum.komponiere_bilanz_zeitraum``); die
    #: Stundenzeilen tragen keine Marke (eine Anlage ohne Speicher führt dort je Stunde 0,0) — ohne Marke bleibt die alte
    #: Lesart des Lesers (Σ 0 ⇒ «—»).
    speicher_ladung_erfasst: bool = False
    speicher_entladung_erfasst: bool = False
    # **Abdeckung je Achse in Stunden** (N-92, 2026-08-22). `stunden` oben zählt
    # **Rows**, nicht Feld-Abdeckung — und beantwortet damit die Frage nicht, die
    # eine Differenz stellt: *haben beide Summanden dieselbe Grundlage?* Die
    # `*_erfasst`-Flags beantworten nur „mindestens eine Stunde". Dazwischen
    # liegt der Fall, der `eigenverbrauch_kwh` still zu hoch machte: PV über alle
    # 24 Stunden, Einspeisung nur über 18 ⇒ die Differenz ist um die sechs nicht
    # gemessenen Stunden zu gross. Gemessen 22.08.2026: 48 − 18 = 30 kWh statt 24.
    pv_stunden: int = 0
    verbrauch_stunden: int = 0
    einspeisung_stunden: int = 0
    netzbezug_stunden: int = 0
    #: Stunden, in denen **beide** Summanden der jeweiligen Differenz vorlagen.
    #: Nur wenn sie mit **beiden** Einzelabdeckungen übereinstimmen, ruht die
    #: Differenz auf einer gemeinsamen Grundlage.
    pv_und_einspeisung_stunden: int = 0
    verbrauch_und_netzbezug_stunden: int = 0
    #: Zählerlücken wie HA (R7/R9): nach welcher Regel ist diese Bilanz
    #: gerechnet? ``True`` = neue Regel (Tageszeile mit Regelmarke), ``False``
    #: = N-92 (Altbestand ohne Marke, oder Monatsfaltung über rohe Stunden).
    regelmarke: bool = False
    #: Die verworfenen Mengen der Tageszeile (R4) — ``{}`` ohne Befund.
    verworfen: dict = field(default_factory=dict)
    #: #110 V2H-Tageswert (Konzept §2, E1): die Rückspeisung des E-Autos ins Haus, die in Gesamtverbrauch,
    #: Eigenverbrauch und Autarkie dieser Bilanz steckt (`mit_v2h_entladung`). Tagesgröße aus dem Rollup
    #: (`komponenten_kwh["v2h_<id>"]`) — keine Stunde trägt sie. 0.0 = keine V2H gezählt.
    v2h_entladung_kwh: float = 0.0
    #: N-799 E-4: wie Direktverbrauch, Überschuss und Defizit entstanden sind — ``PAARUNG_VOLL`` (jede Zeile als eine
    #: Stunde gepaart), ``PAARUNG_FENSTER`` (mindestens eine gebündelte Zeile aus den Zähler-Mengen ihres Fensters
    #: gerechnet, `_fenster_beitrag`) oder ``PAARUNG_NICHT_RECHENBAR`` (eine gebündelte Zeile, deren Mengen nicht zu
    #: einem gemeinsamen Fenster gehören oder deren Batterie saldiert ist — die drei Größen sind keine Aussage).
    stundenpaarung: str = "voll"
    #: N-799 E-4: Σ der Mindest-Netzladung der Fenster, in denen die Begrenzung griff (Einspeisung + Ladung > PV);
    #: ``None``, wenn sie nirgends griff.
    mindest_netzladung_kwh: Optional[float] = None
    #: Teil 2u: die Netzladung, die der Tag mindestens hatte — Σ je Stunde Ladung + Einspeisung − PV (nicht unter 0) und
    #: die Mindest-Netzladung der Fenster; ``None`` ohne. Auslöser des Befunds «Der Speicher lädt aus dem Netz, ein
    #: Netzlade-Zähler ist nicht zugeordnet» (`speicher_netzladung_ohne_zaehler`).
    netzladung_mindestens_kwh: Optional[float] = None
    #: N-799: die gebündelten Zeilen, die das Kennzeichen tragen — je ``(stunde, n, raster, art)`` der Zeile (Raster wie
    #: ``slot_konvention``, ``None`` = Bestandszeile, backward; art ``fenster``, ``ungleich`` oder ``saldiert``). Der
    #: Leser nennt daraus die Stunden des Fensters und den passenden Satz.
    paarung_zeilen: tuple = ()
    #: Teil 2u «Netzstrom über den Speicher» (Gernot 26.11.2026, `mit_netzladung`): die Netzladung des Tages aus dem
    #: Netzlade-Zähler (``None`` ohne Zähler — eedc kennt dann die Herkunft der Entladung nicht und schätzt nichts) …
    speicher_netzladung_kwh: Optional[float] = None
    #: … der Netz-Anteil der Entladung (kein Eigenverbrauch, kein Beitrag zur Autarkie) …
    netzstrom_ueber_speicher_kwh: Optional[float] = None
    #: … der Netzstrom im Speicher zu Beginn des Tages (aus den Vortagen, `netzstrom_im_speicher.py`) …
    netz_im_speicher_vortag_kwh: float = 0.0
    #: … und am Ende des Tages (Eingang des Folgetags); der Wirkungsgrad, mit dem geteilt wurde.
    netzstrom_rest_kwh: float = 0.0
    speicher_wirkungsgrad_prozent: float = 95.0
    #: Nachtrag N2: bei mehreren Speichern die Eingänge der Teilung je Speicher mit Netzlade-Zähler
    #: (``speicher_wirtschaftlichkeit.SpeicherTeil``; leer bei einem Speicher) — die Teilung gilt je Speicher.
    speicher_teile: tuple = ()
    #: … und der Rest je Speicher am Ende des Tages (``(kennung, kWh)``, Eingang des Folgetags).
    netzstrom_rest_je_speicher: tuple = ()


def gesamtverbrauch_ha_formel_kwh(
    *,
    pv_kwh: float,
    netzbezug_kwh: float,
    einspeisung_kwh: float,
    speicher_entladung_kwh: float,
    speicher_ladung_kwh: float,
    v2h_entladung_kwh: float = 0.0,
) -> float:
    """Tages-Hausverbrauch nach der Formel des HA-Energie-Dashboards (R7/G2).

    ``PV + Netzbezug + Entladung + V2H − Einspeisung − Ladung``, **einmal** auf ≥ 0
    geklemmt (E2: die Stunde klemmt jede Stunde, der Tag rechnet ungeklemmt
    und klemmt einmal). Der Netto-Split je Stunde ist über den Tag algebraisch
    identisch mit Brutto. Bildbarkeit prüft der Aufrufer. V2H (#110) ist eine
    Quelle ins Haus wie die Speicher-Entladung; Default 0.
    """
    return max(0.0, pv_kwh + netzbezug_kwh + speicher_entladung_kwh + v2h_entladung_kwh
               - einspeisung_kwh - speicher_ladung_kwh)


def _autarkie_gekappt(zaehler_kwh: float, gesamt_kwh: float) -> float:
    """Autarkie (Gesamtverbrauch − Netzbezug) ÷ Gesamtverbrauch, **bei 0 gekappt wie in Home Assistant** (Teil 2u,
    Regel 3, Gernot 26.11.2026). Negativ wird sie nur, wo der Speicher mehr geladen hat, als die PV übrig hatte
    (Netzladung ohne Zähler) — bis dahin stand dort z. B. «−13 %». Sonst bitgleich (``max(0.0, x) is x`` für x ≥ 0)."""
    return max(0.0, autarkie_prozent(zaehler_kwh, gesamt_kwh))


def mit_netzladung(
    bilanz: "TagesBilanz",
    netzladung_kwh: Optional[float],
    *,
    wirkungsgrad_prozent: float = 95.0,
    netz_im_speicher_kwh: float = 0.0,
    kapazitaet_kwh: Optional[float] = None,
    speicher_teile: tuple = (),
) -> "TagesBilanz":
    """Teil 2u «Netzstrom über den Speicher» (Regel 2, Gernot 26.11.2026): die Tagesbilanz mit der Netzladung des
    Speichers aus dem Netzlade-Zähler — **Netzstrom aus dem Speicher ist kein Eigenverbrauch und kein Beitrag zur
    Autarkie**, auch nicht am Folgetag (``netz_im_speicher_kwh``: der Netzstrom, der vom Vortag im Speicher steht).

    Rechnet nichts selbst: Eigenverbrauch, Netz-Anteil der Entladung und Rest über
    ``verbrauch.berechne_verbrauchs_kennzahlen`` (dort ``teile_entladung_nach_herkunft``, dieselbe Regel wie die
    Speicher-Wirtschaftlichkeit), aus den **Summen** der Bilanz. Der Gesamtverbrauch bleibt (Regel 1: die Herkunft
    ändert ihn nicht); die Autarkie wird Eigenverbrauch ÷ Gesamtverbrauch, die Quote Eigenverbrauch ÷ PV.

    ``netzladung_kwh is None`` (kein Zähler) ⇒ die Bilanz unverändert. Dieselben Sperren wie bisher: ein
    Eigenverbrauch bzw. eine Autarkie, die die Bilanz nicht trägt (``None``), bleibt ``None``. Idempotent.
    ``speicher_teile`` (Nachtrag N2): bei mehreren Speichern die Teilung je Speicher (``netzladung_kwh`` und
    ``netz_im_speicher_kwh`` sind dann ihre Summen).
    """
    if netzladung_kwh is None:
        return bilanz
    nl = float(netzladung_kwh)
    kz = berechne_verbrauchs_kennzahlen(
        pv_erzeugung_kwh=bilanz.erzeugung_kwh, einspeisung_kwh=bilanz.einspeisung_kwh,
        netzbezug_kwh=bilanz.netzbezug_kwh, speicher_ladung_kwh=bilanz.speicher_ladung_kwh,
        speicher_entladung_kwh=bilanz.speicher_entladung_kwh, v2h_entladung_kwh=bilanz.v2h_entladung_kwh,
        speicher_netzladung_kwh=nl, speicher_wirkungsgrad_prozent=wirkungsgrad_prozent,
        netz_im_speicher_kwh=netz_im_speicher_kwh, speicher_kapazitaet_kwh=kapazitaet_kwh,
        speicher_teile=speicher_teile or None,
    )
    felder = dict(speicher_netzladung_kwh=nl, netzstrom_ueber_speicher_kwh=kz.netzstrom_ueber_speicher_kwh,
                  netz_im_speicher_vortag_kwh=netz_im_speicher_kwh, netzstrom_rest_kwh=kz.netzstrom_rest_kwh,
                  speicher_wirkungsgrad_prozent=wirkungsgrad_prozent, speicher_teile=tuple(speicher_teile),
                  netzstrom_rest_je_speicher=kz.netzstrom_rest_je_speicher)
    if nl <= 0 and netz_im_speicher_kwh <= 0:
        # Zähler zugeordnet, aber nichts aus dem Netz geladen und nichts vom Vortag: die Herkunft ist bekannt (alles PV),
        # die Kennzahlen bleiben bitgleich.
        return dataclasses.replace(bilanz, **felder)
    eigen = kz.eigenverbrauch_kwh if bilanz.eigenverbrauch_kwh is not None else None
    gesamt = bilanz.gesamtverbrauch_kwh
    autarkie = (
        min(100.0, autarkie_prozent(eigen, gesamt))
        if bilanz.autarkie_prozent is not None and eigen is not None and gesamt > 0 else None
    )
    ev_quote = (
        eigenverbrauchsquote_prozent(eigen, bilanz.erzeugung_kwh)
        if bilanz.ev_quote_prozent is not None and eigen is not None and bilanz.erzeugung_kwh > 0 else None
    )
    return dataclasses.replace(bilanz, eigenverbrauch_kwh=eigen, autarkie_prozent=autarkie, ev_quote_prozent=ev_quote,
                               **felder)


def mit_v2h_entladung(bilanz: "TagesBilanz", v2h_entladung_kwh: Optional[float]) -> "TagesBilanz":
    """#110 V2H-Tageswert (Konzept §2, B5): die Tagesbilanz MIT der V2H-Rückspeisung des Tages.

    **Warum eine eigene Funktion und nicht nur ein Parameter von `bilanz_aus_stundenrows`.** An einem Kanal-Tag
    kommen Gesamtverbrauch, Eigenverbrauch und Quoten nicht aus den Stundenzeilen, sondern aus der Kanal-Komposition
    (`kanal/bilanz_leser.mische_bilanz`) — und die kennt kein V2H (Kanal-Klasse „Tagesgröße ohne Kanal", Entscheid O2).
    Der Leser (`energie_profil/tage_werte.py`) wendet diese Funktion deshalb EINMAL nach dem Mischen an; für einen
    Tag ohne Kanal ruft `bilanz_aus_stundenrows(…, v2h_entladung_kwh=…)` sie selbst.

    **Rechnet nichts selbst und nicht additiv:** Gesamtverbrauch über `gesamtverbrauch_ha_formel_kwh`, Eigenverbrauch
    über `_eigenverbrauch_kwh` → `berechne_verbrauchs_kennzahlen(v2h_entladung_kwh=…)`, Autarkie/EV-Quote über den
    Kennzahlen-Layer — jeweils aus den **Summen** der Bilanz (Erzeugung, Netzbezug, Einspeisung, Ladung, Entladung).
    Damit ist sie idempotent (zweimal angewandt = einmal) und mit 0 kWh die Bilanz ohne V2H.

    Dieselben Sperren wie R7 in `bilanz_aus_stundenrows`: Gesamtverbrauch nur ohne Total-Fall (PV, Netzbezug und
    Einspeisung erfasst), Eigenverbrauch nur mit PV und Einspeisung und ohne ``verworfen`` auf pv/einspeisung,
    Autarkie nicht bei ``verworfen`` auf pv/netzbezug/einspeisung/batterie. **Altbestand ohne Regelmarke bleibt
    unverändert** (dort gibt es keinen V2H-Rollup), ``None`` ebenso (der Tag hat keine V2H-Aussage).
    """
    if v2h_entladung_kwh is None or not bilanz.regelmarke:
        return bilanz
    v2h = float(v2h_entladung_kwh)
    verw = bilanz.verworfen or {}
    gesamt: Optional[float] = None
    if bilanz.pv_erfasst and bilanz.netzbezug_erfasst and bilanz.einspeisung_erfasst:
        gesamt = gesamtverbrauch_ha_formel_kwh(
            pv_kwh=bilanz.erzeugung_kwh, netzbezug_kwh=bilanz.netzbezug_kwh,
            einspeisung_kwh=bilanz.einspeisung_kwh,
            speicher_entladung_kwh=bilanz.speicher_entladung_kwh,
            speicher_ladung_kwh=bilanz.speicher_ladung_kwh,
            v2h_entladung_kwh=v2h,
        )
    eigen = (
        _eigenverbrauch_kwh(
            pv_kwh=bilanz.erzeugung_kwh, einspeisung_kwh=bilanz.einspeisung_kwh,
            netzbezug_kwh=bilanz.netzbezug_kwh,
            speicher_ladung_kwh=bilanz.speicher_ladung_kwh,
            speicher_entladung_kwh=bilanz.speicher_entladung_kwh,
            v2h_entladung_kwh=v2h,
        )
        if bilanz.pv_erfasst and bilanz.einspeisung_erfasst
        and "pv" not in verw and "einspeisung" not in verw
        else None
    )
    autarkie = (
        _autarkie_gekappt(gesamt - bilanz.netzbezug_kwh, gesamt)
        if gesamt is not None and gesamt > 0
        and not ({"pv", "netzbezug", "einspeisung", "batterie"} & set(verw))
        else None
    )
    ev_quote = (
        eigenverbrauchsquote_prozent(eigen, bilanz.erzeugung_kwh)
        if bilanz.pv_erfasst and eigen is not None and bilanz.erzeugung_kwh > 0 else None
    )
    return dataclasses.replace(
        bilanz,
        gesamtverbrauch_kwh=gesamt if gesamt is not None else 0.0,
        verbrauch_erfasst=gesamt is not None,
        eigenverbrauch_kwh=eigen,
        autarkie_prozent=autarkie,
        ev_quote_prozent=ev_quote,
        v2h_entladung_kwh=v2h,
    )


@dataclass
class _StundenSummen:
    """Phase 1 von `bilanz_aus_stundenrows` (RF-73): die Σ je Achse über die Stunden — ein Durchlauf über die Zeilen.

    Felder wie die Lokalen der Fassung bis RF-73 (Namen gleich), damit die Formeln der Folgephasen wörtlich bleiben.
    """

    pv_sum: float = 0.0
    pv_erfasst: bool = False
    # Abdeckung je Achse + die beiden Paar-Abdeckungen der Differenzen (N-92).
    pv_n: int = 0
    verbrauch_n: int = 0
    einspeisung_n: int = 0
    netzbezug_n: int = 0
    pv_ein_n: int = 0
    verb_netz_n: int = 0
    verbrauch_erfasst: bool = False
    einspeisung_erfasst: bool = False
    netzbezug_erfasst: bool = False
    verbrauch_sum: float = 0.0
    einspeisung_sum: float = 0.0
    netzbezug_sum: float = 0.0
    ueberschuss_sum: float = 0.0
    defizit_sum: float = 0.0
    direkt_sum: float = 0.0
    batt_lade_sum: float = 0.0
    batt_entlade_sum: float = 0.0
    wp_sum: float = 0.0
    wp_erfasst: bool = False
    n: int = 0
    paarung: str = "voll"
    mindest_netzladung: float = 0.0
    paarung_zeilen: tuple = ()
    #: Teil 2u: Σ je Stunde der Ladung, die die PV der Stunde nicht gedeckt hat (Ladung + Einspeisung − PV).
    netzladung_stunden: float = 0.0


# ── N-799 E-4: gebündelte Zeilen (Erfassungs-Stillstand, Lücken-Bündel) ──────────────────────────────────────────────
#
# Eine Zeile, die auf einer Verbrauchs-Achse mehr als eine reale Stunde trägt, ist keine Stunde: ihre Paarung
# Σ min(PV, Verbrauch) verrechnete die Mengen von n Stunden, als wären sie gleichzeitig angefallen (12.11.2026: 11 Stunden
# Tag als eine Stunde ⇒ Überschuss 0 bei 8,3 kWh Einspeisung). Der Layer rechnet ihren Beitrag deshalb aus den
# Zähler-Mengen des Fensters — eine Rechnung mit bekannter Fehlerrichtung (Überschuss und Defizit höchstens zu hoch,
# Direktverbrauch höchstens zu niedrig: innerhalb des Fensters wird nicht saldiert; Netzladung im Fenster erhöht
# Überschuss und Defizit um denselben Betrag).

PAARUNG_VOLL = "voll"
PAARUNG_FENSTER = "fenster"
PAARUNG_NICHT_RECHENBAR = "nicht_rechenbar"
#: E-4: bis zu dieser Menge (kWh) auf PV oder Verbrauch wird eine gebündelte Zeile gepaart wie eine Stunde — die
#: Paarung ist dort exakt (eine der beiden Seiten ist ≈ 0).
FENSTER_SCHWELLE_KWH = 0.1
_EPS = 1e-9

#: Art einer Zeile in der Paarung.
_STUNDE = "stunde"      # gepaart wie bisher (keine Bündelung, oder unter der Schwelle)
_LEER = "leer"          # Nullzeile eines Stillstands (n = 0): trägt nichts zur Paarung bei
_FENSTER = "fenster"    # Fenster-Rechnung aus den Zähler-Mengen
_NICHT = "ungleich"     # nicht rechenbar: die Mengen gehören nicht zu denselben Stunden (ungleiche n)
_SALDIERT = "saldiert"  # nicht rechenbar: Speicher nur als Saldo, Ladung und Entladung nicht getrennt
#: Ursache «nicht rechenbar» → Kurzname in ``paarung_zeilen`` (der Leser wählt danach den Satz).
URSACHE_UNGLEICH = _NICHT
URSACHE_SALDIERT = _SALDIERT

_RANG = {PAARUNG_VOLL: 0, PAARUNG_FENSTER: 1, PAARUNG_NICHT_RECHENBAR: 2}


def _ladung_entladung(r, batt: Optional[float]) -> Optional[tuple[float, float]]:
    """Ladung und Entladung der Zeile **getrennt** (Kanal-Tag: ``speicher_ladung_kw``/``speicher_entladung_kw`` aus der
    Komposition der Stunde, ``stunden_adapter``). Ohne Speicher in der Zeile ``(0, 0)``; ein Speicher nur als saldierte
    Spalte ``batterie_kw`` (Bestandstag) ⇒ ``None`` — die Fenster-Rechnung braucht beide Richtungen."""
    ladung = getattr(r, "speicher_ladung_kw", None)
    entladung = getattr(r, "speicher_entladung_kw", None)
    if ladung is not None or entladung is not None:
        return float(ladung or 0.0), float(entladung or 0.0)
    return (0.0, 0.0) if batt is None else None


def _paarung_der_zeile(r, pv, verbrauch, einspeisung, netzbezug, batt) -> str:
    """Art der Zeile in der Paarung (E-4, präzisiert in der Korrekturrunde S2). Maßgeblich sind die n (``spanne_roh``)
    der Bilanz-Achsen, die in der Zeile einen Wert tragen:

    * alle 1 ⇒ Stunde · eine 0 ⇒ Nullzeile (trägt nichts bei);
    * **verschieden** ⇒ die Mengen gehören nicht zu einem gemeinsamen Fenster. Ist **nur die PV-Achse** gebündelt
      (Einspeisung, Netzbezug, Batterie mit n = 1 bzw. ohne n — ein Wechselrichter, der nachts keine Zeilen schreibt,
      ein Tageszähler), bleibt die Zeile wie bisher (ohne gebildeten Verbrauch nicht gepaart, kein Kennzeichen): ein
      Zustand der Anlage, kein Erfassungs-Ausfall, und kein tägliches «—». Ist eine andere Bilanz-Achse gebündelt, ist
      die Zeile **nicht rechenbar**, wenn ihre PV über der Schwelle liegt — bei PV ≤ 0,1 kWh (oder ohne PV) wie bisher;
    * **gleich > 1** ⇒ unter der Schwelle (PV oder Verbrauch ≤ 0,1 kWh) gepaart wie eine Stunde, sonst Fenster-Rechnung;
      ohne getrennte Batterie-Richtungen bei einer Batterie-Spalte nicht rechenbar."""
    spannen = getattr(r, "spannen", None)
    if not spannen:
        return _STUNDE
    n_je = {achse: spanne_roh(spannen, achse) for achse, wert in
            (("pv", pv), ("einspeisung", einspeisung), ("netzbezug", netzbezug), ("batterie", batt)) if wert is not None}
    ns = set(n_je.values())
    if 0 in ns:
        return _LEER
    if all(n == 1 for n in ns):
        return _STUNDE
    if len(ns) > 1:
        nur_pv = {a for a, n in n_je.items() if n > 1} == {"pv"}
        return _NICHT if not nur_pv and pv is not None and pv > FENSTER_SCHWELLE_KWH else _STUNDE
    if pv is None or verbrauch is None or pv <= FENSTER_SCHWELLE_KWH or verbrauch <= FENSTER_SCHWELLE_KWH:
        return _STUNDE
    return _FENSTER if _ladung_entladung(r, batt) is not None else _SALDIERT


def _fenster_beitrag(pv: float, verbrauch: float, einspeisung: Optional[float],
                     ladung: float) -> tuple[float, float, float, float]:
    """**Die Fenster-Rechnung** einer gebündelten Zeile (E-4) → ``(Überschuss, Defizit, Direktverbrauch,
    Mindest-Netzladung)``: Überschuss = min(PV, Einspeisung + Ladung) · Direkt = PV − Überschuss · Defizit = Verbrauch −
    Direkt (= Netzbezug + Entladung, solange nicht begrenzt). Mindest-Netzladung = Einspeisung + Ladung − PV, wenn die
    Begrenzung griff (mehr ging ins Netz und in den Speicher, als die PV erzeugte), sonst 0."""
    abfluss = (einspeisung or 0.0) + ladung
    ueberschuss = min(pv, abfluss)
    direkt = pv - ueberschuss
    return ueberschuss, verbrauch - direkt, direkt, max(0.0, abfluss - pv)


def _stunden_summen(rows: Iterable[_StundenRow]) -> _StundenSummen:
    """Phase 1 (RF-73): Σ je Achse mit `None`-Überspringen, Abdeckung je Achse und Paar (N-92), Überschuss/Defizit und
    Direktverbrauch Σ min(PV, V) nur über Stunden mit PV **und** Verbrauch, Batterie richtungsgetrennt.

    Liest die Zeilen genau einmal (``rows`` darf ein Iterator sein). Summiert in der Reihenfolge der Zeilen in Lokale
    und legt sie erst am Ende ab — dieselbe Gleitkomma-Folge wie vor RF-73.
    """
    pv_sum = 0.0
    pv_erfasst = False
    # Abdeckung je Achse + die beiden Paar-Abdeckungen der Differenzen (N-92).
    pv_n = verbrauch_n = einspeisung_n = netzbezug_n = 0
    pv_ein_n = verb_netz_n = 0
    verbrauch_erfasst = False
    einspeisung_erfasst = False
    netzbezug_erfasst = False
    verbrauch_sum = 0.0
    einspeisung_sum = 0.0
    netzbezug_sum = 0.0
    ueberschuss_sum = 0.0
    defizit_sum = 0.0
    direkt_sum = 0.0
    batt_lade_sum = 0.0
    batt_entlade_sum = 0.0
    wp_sum = 0.0
    wp_erfasst = False
    n = 0
    paarung = PAARUNG_VOLL
    mindest_netzladung = 0.0
    paarung_zeilen: list = []
    netzladung_stunden = 0.0

    for r in rows:
        n += 1
        pv = r.pv_kw
        verbrauch = r.verbrauch_kw
        einspeisung = r.einspeisung_kw
        netzbezug = r.netzbezug_kw
        batt = r.batterie_kw
        wp = getattr(r, "waermepumpe_kw", None)

        # NULL überspringt still (statt als 0 zu zählen) — wie get_monatsauswertung.
        if pv is not None:
            pv_sum += pv
            pv_erfasst = True
            pv_n += 1
        if verbrauch is not None:
            verbrauch_sum += verbrauch
            verbrauch_erfasst = True
            verbrauch_n += 1
        if einspeisung is not None:
            einspeisung_sum += einspeisung
            einspeisung_erfasst = True
            einspeisung_n += 1
        if netzbezug is not None:
            netzbezug_sum += netzbezug
            netzbezug_erfasst = True
            netzbezug_n += 1
        if pv is not None and einspeisung is not None:
            pv_ein_n += 1
        if verbrauch is not None and netzbezug is not None:
            verb_netz_n += 1
        if wp is not None:
            wp_sum += wp
            wp_erfasst = True

        art = _paarung_der_zeile(r, pv, verbrauch, einspeisung, netzbezug, batt)
        if art == _STUNDE and pv is not None and verbrauch is not None:
            ueberschuss = pv - verbrauch
            if ueberschuss > 0:
                ueberschuss_sum += ueberschuss
            else:
                defizit_sum += -ueberschuss
            direkt_sum += min(pv, verbrauch)
        elif art in (_FENSTER, _NICHT, _SALDIERT):
            paarung = _bilde_paarung(paarung, art, r, paarung_zeilen)
            if art == _FENSTER:
                u_w, d_w, direkt_w, netzladung_w = _fenster_beitrag(
                    pv, verbrauch, einspeisung, _ladung_entladung(r, batt)[0])
                ueberschuss_sum += u_w
                defizit_sum += d_w
                direkt_sum += direkt_w
                mindest_netzladung += netzladung_w

        if batt is not None:
            if batt < 0:
                batt_lade_sum += -batt
            elif batt > 0:
                batt_entlade_sum += batt
        if art == _STUNDE and netzbezug is not None:
            netzladung_stunden += _netzladung_der_stunde(r, pv, einspeisung, batt)

    return _StundenSummen(
        pv_sum=pv_sum, pv_erfasst=pv_erfasst,
        pv_n=pv_n, verbrauch_n=verbrauch_n, einspeisung_n=einspeisung_n, netzbezug_n=netzbezug_n,
        pv_ein_n=pv_ein_n, verb_netz_n=verb_netz_n,
        verbrauch_erfasst=verbrauch_erfasst, einspeisung_erfasst=einspeisung_erfasst,
        netzbezug_erfasst=netzbezug_erfasst,
        verbrauch_sum=verbrauch_sum, einspeisung_sum=einspeisung_sum, netzbezug_sum=netzbezug_sum,
        ueberschuss_sum=ueberschuss_sum, defizit_sum=defizit_sum, direkt_sum=direkt_sum,
        batt_lade_sum=batt_lade_sum, batt_entlade_sum=batt_entlade_sum,
        wp_sum=wp_sum, wp_erfasst=wp_erfasst, n=n,
        paarung=paarung, mindest_netzladung=mindest_netzladung, paarung_zeilen=tuple(paarung_zeilen),
        netzladung_stunden=netzladung_stunden,
    )


def _netzladung_der_stunde(r, pv, einspeisung, batt) -> float:
    """Teil 2u (Auslöser des Befunds `speicher_netzladung_ohne_zaehler`): die Ladung einer Stunde, die ihre PV nicht
    gedeckt hat — Ladung + Einspeisung − PV, nicht unter 0 (fehlende PV/Einspeisung = 0). Eine Untergrenze der
    Netzladung: Laden und Entladen in derselben Stunde heben sich in der saldierten Spalte auf. Nur Zeilen mit Netzbezug
    zählen (Aufrufer) — eine Tagessummen-Zeile des Kanal-Tags (`bilanz_adapter._ha_bilanz_zeilen`, Ladung allein) ist
    keine Stunde und sagt darüber nichts."""
    lade = _ladung_entladung(r, batt)
    ladung = lade[0] if lade is not None else max(0.0, -batt)
    return max(0.0, ladung + (einspeisung or 0.0) - (pv or 0.0)) if ladung > 0 else 0.0


def _bilde_paarung(paarung: str, art: str, r, zeilen: list) -> str:
    """Das Kennzeichen der Bilanz nach einer gebündelten Zeile (der schwerere Zustand gewinnt) — und die Zeile
    ``(stunde, n, raster, art)`` in ``zeilen`` (n = das größte der Bilanz-Achsen; art = ``fenster`` bzw. die Ursache
    ``URSACHE_UNGLEICH``/``URSACHE_SALDIERT``)."""
    spannen = getattr(r, "spannen", None) or {}
    n = max((spanne_roh(spannen, a) for a in ("pv", "einspeisung", "netzbezug", "batterie")), default=1)
    zeilen.append((getattr(r, "stunde", None), n, getattr(r, "raster", None), art))
    neu = PAARUNG_FENSTER if art == _FENSTER else PAARUNG_NICHT_RECHENBAR
    return neu if _RANG[neu] > _RANG[paarung] else paarung


def _eigenverbrauch_je_regel(
    s: _StundenSummen, *, regelmarke: bool, verw: dict,
) -> tuple[Optional[float], Optional[float]]:
    """Phase 2 (RF-73): Gesamtverbrauch nach HA-Formel (nur R7) und Eigenverbrauch je Regel → ``(gesamtverbrauch_ha, eigenverbrauch)``.

    R7 (Regelmarke): Gesamtverbrauch nur ohne Total-Fall; EV gesperrt bei Total-Fall oder ``verworfen`` auf
    pv/einspeisung. N-92 (Altbestand): EV nur bei gleicher Abdeckung von PV und Einspeisung.
    """
    pv_sum, pv_erfasst, pv_n, pv_ein_n = s.pv_sum, s.pv_erfasst, s.pv_n, s.pv_ein_n
    einspeisung_sum, einspeisung_erfasst, einspeisung_n = s.einspeisung_sum, s.einspeisung_erfasst, s.einspeisung_n
    netzbezug_sum, netzbezug_erfasst = s.netzbezug_sum, s.netzbezug_erfasst
    batt_lade_sum, batt_entlade_sum = s.batt_lade_sum, s.batt_entlade_sum
    # Eigenverbrauch ist eine DIFFERENZ — fehlt die Erzeugung ganz, ist die
    # Richtung des Fehlers unbekannt und der Wert wird unterdrückt statt
    # geraten (`docs/KONZEPT-UNVOLLSTAENDIGE-WERTE.md`). Ohne diese Regel
    # lieferte ein Tag mit gemessener Einspeisung, aber ohne PV-Zähler
    # `0 − 25 = −25 kWh` (Forum kaba-kakao, 2026-08-07): ein physikalisch
    # unmöglicher Wert, den keine Sicht als Lücke erkennen konnte.
    #
    # Träger ist `pv_erfasst`, NICHT `pv_sum > 0`: eine gemessene Null
    # (Nacht, Schnee, Anlage aus) ist ein gültiger Wert und muss 0 bleiben
    # ([[feedback_legacy_felder]] — `is not None` statt `if val`).
    #
    # ⚑ **N-92 (2026-08-22): `pv_erfasst` allein reicht nicht.** Es beantwortet
    # nur „trug IRGENDEINE Stunde einen PV-Wert" und schützt damit den Total-
    # Fall. Die Differenz braucht mehr: **beide Summanden müssen dieselbe
    # Grundlage haben.** Zwei Lagen liefen bis dahin still falsch —
    #   * *Teilabdeckung:* PV 24 h, Einspeisung 18 h ⇒ 48 − 18 = **30 kWh**
    #     statt 24; die Differenz ist um die sechs ungemessenen Stunden zu hoch.
    #   * *Einspeisung nie gemessen:* ⇒ `pv_sum − 0` behauptet, die ganze
    #     Erzeugung sei selbst verbraucht worden. Die Tageszeile schrieb dabei
    #     schon „—" in die Einspeisungs-Spalte und daneben eine EV-Zahl, die
    #     genau diese fehlende Spalte als 0 gelesen hat.
    # Regel: `KONZEPT-UNVOLLSTAENDIGE-WERTE.md` §3 — eine **Differenz** wird
    # **unterdrückt**, nicht beschriftet, weil ihre Fehlerrichtung davon abhängt,
    # *welcher* Summand fehlt. Und §3 Regel 1 wörtlich: „Eine Differenz erbt die
    # Unvollständigkeit jedes Summanden."
    gesamtverbrauch_ha: Optional[float] = None
    if regelmarke:
        # R7: Total-Fall statt Abdeckungsgleichheit.
        if pv_erfasst and netzbezug_erfasst and einspeisung_erfasst:
            gesamtverbrauch_ha = gesamtverbrauch_ha_formel_kwh(
                pv_kwh=pv_sum, netzbezug_kwh=netzbezug_sum,
                einspeisung_kwh=einspeisung_sum,
                speicher_entladung_kwh=batt_entlade_sum,
                speicher_ladung_kwh=batt_lade_sum,
            )
        # ⭐ Vorlage §10: EV einmal bei 0 geklemmt (dieselbe Bauform wie R7
        # für den Gesamtverbrauch). Mehr Einspeisung als PV ist keine Kennzahl,
        # sondern ein Widerspruch der Eingänge (PV-Ausfall bei laufender
        # Einspeisung) — die Quote darf ihn nicht als „−33 %" ausweisen.
        # Die Klemme sitzt seit N-635 in der Layer-Formel selbst.
        eigenverbrauch = (
            _eigenverbrauch_kwh(
                pv_kwh=pv_sum, einspeisung_kwh=einspeisung_sum,
                netzbezug_kwh=netzbezug_sum,
                speicher_ladung_kwh=batt_lade_sum,
                speicher_entladung_kwh=batt_entlade_sum,
            )
            if pv_erfasst and einspeisung_erfasst
            and "pv" not in verw and "einspeisung" not in verw
            else None
        )
    else:
        # N-635: dieselbe Formel auch im Altbestand (N-92-Sperre unverändert).
        # Die Layer-Formel klemmt bei 0 — ein Altbestandstag mit mehr
        # Einspeisung als PV nennt seither 0 statt einer negativen Zahl.
        eigenverbrauch = (
            _eigenverbrauch_kwh(
                pv_kwh=pv_sum, einspeisung_kwh=einspeisung_sum,
                netzbezug_kwh=netzbezug_sum,
                speicher_ladung_kwh=batt_lade_sum,
                speicher_entladung_kwh=batt_entlade_sum,
            )
            if pv_erfasst and pv_n == einspeisung_n == pv_ein_n
            else None
        )
    return gesamtverbrauch_ha, eigenverbrauch


def _autarkie_je_regel(
    s: _StundenSummen, *, regelmarke: bool, verw: dict, gesamtverbrauch_ha: Optional[float],
) -> Optional[float]:
    """Phase 3 (RF-73): Autarkie je Regel — R7 aus dem HA-Gesamtverbrauch mit den ``verworfen``-Sperren, N-92 aus
    Σ Verbrauch nur bei erfasstem Netzbezug und gleicher Abdeckung Verbrauch/Netzbezug."""
    verbrauch_sum, verbrauch_n = s.verbrauch_sum, s.verbrauch_n
    netzbezug_sum, netzbezug_erfasst, netzbezug_n = s.netzbezug_sum, s.netzbezug_erfasst, s.netzbezug_n
    verb_netz_n = s.verb_netz_n
    # Quoten über den SoT (kennzahlen-Layer); None statt 0 wenn Nenner fehlt,
    # damit die UI '—' statt '0 %' zeigt.
    #
    # ⚑ **Die Autarkie ist ebenfalls eine Differenz** (`Verbrauch − Netzbezug`),
    # und sie war bis 2026-08-22 **gar nicht** geschützt — nicht einmal gegen den
    # Total-Fall, den `eigenverbrauch` seit dem 15.08. kennt. Gemessen: Verbrauch
    # über 24 h erfasst, Netzbezug nirgends ⇒ `netzbezug_sum` bleibt 0.0 ⇒
    # **Autarkie 100,0 %**. Das ist exakt Strikers Januar (T89667 #162) eine
    # Kachel weiter: dieselbe Tageszeile zeigte in der Netzbezug-Spalte bereits
    # „—" (die Anzeige liest `netzbezug_erfasst`), daneben aber „100 %
    # Autarkie" — ein Wert, der aus der fehlenden Spalte gerechnet ist.
    # Eine 100 %, die niemand gemessen hat, ist keine Bestleistung, sondern
    # eine Lücke mit Ausrufezeichen.
    if regelmarke:
        autarkie = (
            _autarkie_gekappt(gesamtverbrauch_ha - netzbezug_sum, gesamtverbrauch_ha)
            if gesamtverbrauch_ha is not None and gesamtverbrauch_ha > 0
            and not ({"pv", "netzbezug", "einspeisung", "batterie"} & set(verw))
            else None
        )
    else:
        autarkie = (
            _autarkie_gekappt(verbrauch_sum - netzbezug_sum, verbrauch_sum)
            if verbrauch_sum > 0
            and netzbezug_erfasst
            and verbrauch_n == netzbezug_n == verb_netz_n
            else None
        )
    return autarkie


def _bilanz_aus_summen(
    s: _StundenSummen, *, regelmarke: bool, verw: dict, gesamtverbrauch_ha: Optional[float],
    eigenverbrauch: Optional[float], autarkie: Optional[float],
) -> TagesBilanz:
    """Phase 4 (RF-73): EV-Quote (nur bei ``pv_sum > 0``), Speicher-Effizienz (Ladung > 0,1 kWh), unter R7 der
    Gesamtverbrauch der HA-Formel auf dem Träger ``verbrauch_erfasst`` — und die ``TagesBilanz`` (ohne V2H)."""
    pv_sum, pv_erfasst = s.pv_sum, s.pv_erfasst
    batt_lade_sum, batt_entlade_sum = s.batt_lade_sum, s.batt_entlade_sum
    verbrauch_sum, verbrauch_erfasst = s.verbrauch_sum, s.verbrauch_erfasst
    ev_quote = (
        eigenverbrauchsquote_prozent(eigenverbrauch, pv_sum)
        if pv_erfasst and eigenverbrauch is not None and pv_sum > 0 else None
    )
    speicher_eff = (
        batt_entlade_sum / batt_lade_sum * 100 if batt_lade_sum > 0.1 else None
    )

    if regelmarke:
        # Der Gesamtverbrauch der neuen Regel ist die HA-Formel; getragen wird
        # er über denselben Träger wie bisher (`verbrauch_erfasst`), damit die
        # Anzeige-Schicht („—" statt 0) unverändert entscheidet.
        verbrauch_sum = gesamtverbrauch_ha if gesamtverbrauch_ha is not None else 0.0
        verbrauch_erfasst = gesamtverbrauch_ha is not None

    return TagesBilanz(
        erzeugung_kwh=pv_sum,
        gesamtverbrauch_kwh=verbrauch_sum,
        einspeisung_kwh=s.einspeisung_sum,
        netzbezug_kwh=s.netzbezug_sum,
        ueberschuss_kwh=s.ueberschuss_sum,
        defizit_kwh=s.defizit_sum,
        direktverbrauch_kwh=s.direkt_sum,
        eigenverbrauch_kwh=eigenverbrauch,
        speicher_ladung_kwh=batt_lade_sum,
        speicher_entladung_kwh=batt_entlade_sum,
        wp_strom_kwh=s.wp_sum,
        autarkie_prozent=autarkie,
        ev_quote_prozent=ev_quote,
        speicher_effizienz_prozent=speicher_eff,
        stunden=s.n,
        pv_erfasst=pv_erfasst,
        pv_stunden=s.pv_n,
        verbrauch_stunden=s.verbrauch_n,
        einspeisung_stunden=s.einspeisung_n,
        netzbezug_stunden=s.netzbezug_n,
        pv_und_einspeisung_stunden=s.pv_ein_n,
        verbrauch_und_netzbezug_stunden=s.verb_netz_n,
        verbrauch_erfasst=verbrauch_erfasst,
        einspeisung_erfasst=s.einspeisung_erfasst,
        netzbezug_erfasst=s.netzbezug_erfasst,
        wp_erfasst=s.wp_erfasst,
        regelmarke=regelmarke,
        verworfen=verw,
        stundenpaarung=s.paarung,
        mindest_netzladung_kwh=s.mindest_netzladung if s.mindest_netzladung > _EPS else None,
        netzladung_mindestens_kwh=(
            s.netzladung_stunden + s.mindest_netzladung if s.netzladung_stunden + s.mindest_netzladung > _EPS
            else None),
        paarung_zeilen=s.paarung_zeilen,
    )


def bilanz_aus_stundenrows(
    rows: Iterable[_StundenRow], *, verworfen: Optional[dict] = None,
    v2h_entladung_kwh: Optional[float] = None,
) -> TagesBilanz:
    """Aggregiert stündliche TEP-Rows zur Energie-Bilanz (siehe Modul-Docstring).

    ⭐ **Zählerlücken wie HA (R7, Vorlage Fassung 7).** ``verworfen`` ist die
    Spalte der Tageszeile und zugleich ihre **Regelmarke** (R9):

    * ``None`` (Altbestand, oder eine Faltung ohne Tageszeile) ⇒ **N-92 wie
      bisher**: Differenzen und Quoten nur bei gleicher Abdeckung ihrer
      Summanden. Die Stunden solcher Tage haben die Energie einer Lücke noch
      verloren (E6) — eine Teilabdeckung ist dort ein echter Fehler.
    * ein Dict (auch ``{}``) ⇒ **R7**: jede Stunde trägt, was HA für sie zeigt,
      die Energie einer Lücke steht in der Folgestunde. Mengen = Σ Stunden;
      **Gesamtverbrauch nach HA-Formel** (`gesamtverbrauch_ha_formel_kwh`),
      ``None`` nur im **Total-Fall** (PV, Netzbezug oder Einspeisung hat am Tag
      keinen einzigen Stundenwert; fehlende Batterie = 0). **EV = Direkt-
      verbrauch + Speicher-Entladung** (`_eigenverbrauch_kwh`, N-635) — die
      Formel des Monats und des HA-Energie-Dashboards (``used_solar`` +
      ``used_battery``); „EV = PV − Einspeisung, wie HA" galt nur ohne
      Speicher. Die Batterie trägt dieselbe Regel wie der Gesamtverbrauch
      daneben: fehlende Batterie = 0, ``verworfen.batterie`` sperrt den
      Eigenverbrauch nicht (er sperrt nur die Autarkie). Unterdrückt werden
      nur noch: EV/EV-Quote bei Total-Fall oder ``verworfen`` auf
      pv/einspeisung; Autarkie bei fehlendem Gesamtverbrauch oder
      ``verworfen`` auf pv/netzbezug/einspeisung/batterie. Teilabdeckung wird
      nicht mehr unterdrückt — wie in HA (G3).

    Direktverbrauch, Überschuss und Defizit bleiben in beiden Regeln Σ über die
    Stunden mit (R6-)Verbrauchswert — benannte Teilsummen. **N-799 E-4:** eine Zeile, die
    auf einer Verbrauchs-Achse mehr als eine reale Stunde trägt (Lücken-Bündel, Nachtrag eines
    Erfassungs-Stillstands), geht als Fenster-Rechnung aus ihren Zähler-Mengen ein
    (`_fenster_beitrag`), unter 0,1 kWh PV oder Verbrauch als Stunde. ``nicht_rechenbar``
    (`stundenpaarung`, der Leser zeigt «—»): ungleiche n, wenn nicht nur die PV-Achse gebündelt ist
    und die PV der Zeile über 0,1 kWh liegt, oder eine nur saldierte Batterie bei sonst rechenbarer
    Zeile. Ein reines PV-Bündel (schlafender Wechselrichter) bleibt wie bisher, ohne Kennzeichen.

    ``v2h_entladung_kwh`` (#110): die V2H-Tagesgröße aus dem Rollup — nur mit
    Regelmarke wirksam (`mit_v2h_entladung`, dort die Sperren); ``None`` = keine.

    **Form (RF-73, 5.11.2026):** Orchestrator über vier reine Phasen in dieser Datei (Layer ADR-001: keine Session,
    keine Uhr) — `_stunden_summen` (Σ je Achse, Abdeckung N-92, Überschuss/Defizit, Σ min(PV, V), Batterie
    richtungsgetrennt; ein Durchlauf über ``rows``) · `_eigenverbrauch_je_regel` (R7: Gesamtverbrauch nach HA-Formel
    und EV mit Sperren; N-92: EV nur bei gleicher Abdeckung) · `_autarkie_je_regel` · `_bilanz_aus_summen` (EV-Quote,
    Speicher-Effizienz, R7-Gesamtverbrauch auf ``verbrauch_erfasst``, ``TagesBilanz``); V2H danach über
    `mit_v2h_entladung` nur mit Regelmarke.
    """
    s = _stunden_summen(rows)
    regelmarke = verworfen is not None
    verw = dict(verworfen or {})
    gesamtverbrauch_ha, eigenverbrauch = _eigenverbrauch_je_regel(s, regelmarke=regelmarke, verw=verw)
    autarkie = _autarkie_je_regel(s, regelmarke=regelmarke, verw=verw, gesamtverbrauch_ha=gesamtverbrauch_ha)
    bilanz = _bilanz_aus_summen(
        s, regelmarke=regelmarke, verw=verw, gesamtverbrauch_ha=gesamtverbrauch_ha,
        eigenverbrauch=eigenverbrauch, autarkie=autarkie,
    )
    # #110: V2H im R7-Zweig über die eine Funktion — ohne Regelmarke unverändert.
    return mit_v2h_entladung(bilanz, v2h_entladung_kwh) if regelmarke else bilanz



@dataclass
class MonatsBilanz:
    """Monat aus Tagesbilanzen (R8) — dieselben Felder, die Leser brauchen.

    Mengen sind Σ Tage; ``gesamtverbrauch_kwh`` ist Σ der Tages-Gesamtverbräuche
    (Tage ohne Gesamtverbrauch tragen nichts bei). Quoten aus den Summen.
    """
    erzeugung_kwh: float
    einspeisung_kwh: float
    netzbezug_kwh: float
    gesamtverbrauch_kwh: Optional[float]
    eigenverbrauch_kwh: Optional[float]
    autarkie_prozent: Optional[float]
    ev_quote_prozent: Optional[float]
    speicher_ladung_kwh: float
    speicher_entladung_kwh: float
    direktverbrauch_kwh: float
    ueberschuss_kwh: float
    defizit_kwh: float
    wp_strom_kwh: float
    pv_erfasst: bool
    einspeisung_erfasst: bool
    netzbezug_erfasst: bool
    tage: int
    #: Harte Regel Nr. 2 c: mindestens ein Tag trägt die Speicher-Marke der Richtung (``TagesBilanz``) — auch mit Σ 0.
    speicher_ladung_erfasst: bool = False
    speicher_entladung_erfasst: bool = False
    #: N-799 E-5: Tage, deren Direktverbrauch/Überschuss/Defizit eine Fenster-Rechnung enthält (in den Summen) …
    tage_mit_fenster_rechnung: int = 0
    #: … und Tage, deren drei Größen nicht rechenbar sind (``PAARUNG_NICHT_RECHENBAR`` — NICHT in den drei Summen).
    tage_ohne_stundenpaarung: int = 0
    #: Teil 2u: Σ Netzladung der Tage mit Netzlade-Zähler (``None`` ohne) und der Netz-Anteil der Entladung des Monats.
    speicher_netzladung_kwh: Optional[float] = None
    netzstrom_ueber_speicher_kwh: Optional[float] = None


def monatsbilanz_aus_tagen(tage: Iterable[TagesBilanz]) -> MonatsBilanz:
    """Faltet Tagesbilanzen zum Monat — **R8 symmetrisch** (Vorlage Fassung 7).

    Eingang sind die Tagesbilanzen **so, wie der Tag sie rechnet** (R7 mit
    Regelmarke, N-92 ohne). Mengen = Σ Tage; Verbrauch = Σ Tages-Gesamtverbrauch;
    **EV = die eine Formel aus den Monatssummen** (Direktverbrauch + Entladung,
    `_eigenverbrauch_kwh`, N-635) — so rechnen HA und die Monats-Fakten den
    Monat. Σ Tage = Monat gilt, solange an keinem Tag mehr in den Speicher geht,
    als PV nach der Einspeisung übrig ist (Netzladung): dort klemmt der Tag den
    Direktverbrauch bei 0, der Monat verrechnet die Netzladung mit dem
    PV-Überschuss anderer Tage — die benannte Rest-Abweichung (BERECHNUNGEN
    §Eigenverbrauch). Unterdrückt wird:

    * **EV/EV-Quote**, wenn (a) kein Tag einen PV-Wert hat, (b) kein Tag einen
      Einspeisungs-Wert hat, (c) ein Tag ``verworfen.pv`` oder
      ``verworfen.einspeisung`` trägt, oder (d) ein Tag **ohne** Regelmarke
      (Altbestand) EV ``None`` hat — der E6-Schutz: dessen Stunden haben die
      Lückenenergie verloren.
    * **Autarkie** analog: kein Tag mit Gesamtverbrauch, ``verworfen`` auf
      pv/netzbezug/einspeisung/batterie an einem Tag, oder ein Altbestandstag
      mit Autarkie ``None``.

    ⭐ **Ein Total-Fall-Tag propagiert nicht** — genau wie eine Total-Fall-Stunde
    im Tag nicht (W4). Die Autarkie rechnet über die Tage mit Gesamtverbrauch:
    (Σ GV − Σ Netzbezug dieser Tage) / Σ GV.
    """
    alle_tage = list(tage)
    # „Tage ohne jede Bilanz-Achse zählen nicht" (R8) — eine Tageszeile ohne
    # Stundenwert auf PV, Einspeisung und Netzbezug sagt über EV und Autarkie
    # des Monats nichts. Die additiven Mengen (Speicher, WP) summieren dennoch
    # über ALLE Tage: eine Summe darf keinen Tag verlieren.
    tage = [t for t in alle_tage if t.pv_erfasst or t.einspeisung_erfasst or t.netzbezug_erfasst]
    pv = sum(t.erzeugung_kwh for t in tage)
    einsp = sum(t.einspeisung_kwh for t in tage)
    netz = sum(t.netzbezug_kwh for t in tage)
    gv_tage = [t for t in tage if t.verbrauch_erfasst]
    gv = sum(t.gesamtverbrauch_kwh for t in gv_tage) if gv_tage else None
    pv_erfasst = any(t.pv_erfasst for t in tage)
    einsp_erfasst = any(t.einspeisung_erfasst for t in tage)
    netz_erfasst = any(t.netzbezug_erfasst for t in tage)

    ev_gesperrt = (
        not pv_erfasst or not einsp_erfasst
        or any(("pv" in t.verworfen or "einspeisung" in t.verworfen) for t in tage)
        or any((not t.regelmarke and t.eigenverbrauch_kwh is None) for t in tage)
    )
    # Vorlage §10: einmal bei 0 geklemmt, wie am Tag — ein PV-toter Tag mit
    # laufender Einspeisung drückt den Monat höchstens auf 0, nicht darunter.
    # N-635: dieselbe Formel wie am Tag, aus den Summen derselben Tage, die
    # auch PV und Einspeisung tragen.
    # Teil 2u, Nachtrag N3 (R2, Entscheid Master 27.11.2026): der Monat ohne Abschluss ist die Summe seiner Tage — sein
    # Netzstrom über den Speicher ist Σ der Tages-Teilungen (samt Bestand über Mitternacht und Monatsgrenze), nicht eine
    # neue Teilung der Monatssummen; Σ Netzladung der Tage, die sie tragen.
    nl_tage = [t for t in tage if t.speicher_netzladung_kwh is not None]
    netzladung = sum(t.speicher_netzladung_kwh for t in nl_tage) if nl_tage else None
    netzstrom_tage = sum(t.netzstrom_ueber_speicher_kwh or 0.0 for t in nl_tage) if nl_tage else None
    kz_monat = berechne_verbrauchs_kennzahlen(
        pv_erzeugung_kwh=pv, einspeisung_kwh=einsp, netzbezug_kwh=netz,
        speicher_ladung_kwh=sum(t.speicher_ladung_kwh for t in tage),
        speicher_entladung_kwh=sum(t.speicher_entladung_kwh for t in tage),
        speicher_netzladung_kwh=netzladung,
        speicher_wirkungsgrad_prozent=min((t.speicher_wirkungsgrad_prozent for t in nl_tage), default=95.0),
        netzstrom_ueber_speicher_kwh=netzstrom_tage,
    )
    ev = None if ev_gesperrt else kz_monat.eigenverbrauch_kwh
    mit_netz = netzladung is not None and (netzladung > 0 or (netzstrom_tage or 0.0) > 0)
    aut_gesperrt = (
        gv is None
        or any(({"pv", "netzbezug", "einspeisung", "batterie"} & set(t.verworfen)) for t in tage)
        or any((not t.regelmarke and t.autarkie_prozent is None) for t in tage)
    )
    netz_gv_tage = sum(t.netzbezug_kwh for t in gv_tage)
    autarkie = (
        (min(100.0, autarkie_prozent(ev, gv)) if mit_netz and ev is not None else _autarkie_gekappt(gv - netz_gv_tage, gv))
        if not aut_gesperrt and gv is not None and gv > 0 else None
    )
    ev_quote = (
        eigenverbrauchsquote_prozent(ev, pv) if ev is not None and pv > 0 else None
    )
    # N-799 E-5: die stundengepaarten Größen nur über die Tage, an denen sie eine Aussage sind — ein Tag
    # «nicht rechenbar» trägt nur die Paarung seiner übrigen Stunden und fiele als zu kleine Zahl in die Summe.
    gepaart = [t for t in alle_tage if t.stundenpaarung != PAARUNG_NICHT_RECHENBAR]
    return MonatsBilanz(
        erzeugung_kwh=pv,
        einspeisung_kwh=einsp,
        netzbezug_kwh=netz,
        gesamtverbrauch_kwh=gv,
        eigenverbrauch_kwh=ev,
        autarkie_prozent=autarkie,
        ev_quote_prozent=ev_quote,
        speicher_ladung_kwh=sum(t.speicher_ladung_kwh for t in alle_tage),
        speicher_entladung_kwh=sum(t.speicher_entladung_kwh for t in alle_tage),
        direktverbrauch_kwh=sum(t.direktverbrauch_kwh for t in gepaart),
        ueberschuss_kwh=sum(t.ueberschuss_kwh for t in gepaart),
        defizit_kwh=sum(t.defizit_kwh for t in gepaart),
        wp_strom_kwh=sum(t.wp_strom_kwh for t in alle_tage),
        pv_erfasst=pv_erfasst,
        einspeisung_erfasst=einsp_erfasst,
        netzbezug_erfasst=netz_erfasst,
        tage=len(tage),
        speicher_ladung_erfasst=any(t.speicher_ladung_erfasst for t in alle_tage),
        speicher_entladung_erfasst=any(t.speicher_entladung_erfasst for t in alle_tage),
        tage_mit_fenster_rechnung=sum(1 for t in alle_tage if t.stundenpaarung == PAARUNG_FENSTER),
        tage_ohne_stundenpaarung=len(alle_tage) - len(gepaart),
        speicher_netzladung_kwh=netzladung,
        netzstrom_ueber_speicher_kwh=kz_monat.netzstrom_ueber_speicher_kwh if netzladung is not None else None,
    )
