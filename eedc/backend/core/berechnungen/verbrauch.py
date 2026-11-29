"""Kanonische Verbrauchs-Kennzahlen (Eigenverbrauch / Autarkie / Quoten).

Single Source of Truth für die Eigenverbrauchs-/Autarkie-Formel. Die Formel war
bisher an mehreren Stellen dupliziert (cockpit/uebersicht.py, daten_checker.py,
Monatsdaten-Schreibpfad). HA-Export las stattdessen die berechneten
Legacy-Felder aus `Monatsdaten` (`eigenverbrauch_kwh` etc.) — die bei
IMD-basierten Setups leer bleiben, weil moderne Quellen in
`InvestitionMonatsdaten` schreiben. Folge: Eigenverbrauchsquote 2,2 % statt
~40 % (#304).

Definition (deckungsgleich mit cockpit/uebersicht.py + daten_checker.py):
    direktverbrauch = max(0, PV − Einspeisung − Speicher-Ladung)   [nur wenn PV>0]
    eigenverbrauch  = direktverbrauch + Speicher-Entladung + V2H-Entladung
    gesamtverbrauch = eigenverbrauch + Netzbezug

**Speicherverluste sind in keiner der drei Größen enthalten** (Gernots Frage 2026-08-12,
im Zuge einer Rainer-PN): Die Ladung wird abgezogen, die Entladung kommt dazu — gezählt
wird also, was aus dem Speicher wieder *herauskommt*, und die Differenz fällt zwischen
beiden Schritten heraus. An der Prod-Anlage nachgerechnet (Lebenszeit): PV 42.311 −
Einspeisung 25.681 − Ladung 7.675 = Direktverbrauch 8.955; + Entladung 6.461 =
Eigenverbrauch 15.416. Die 1.214 kWh Verlust (η ≈ 84 %) stehen in keiner der Zahlen.
Deshalb ist ``gesamtverbrauch_kwh`` das, was **im Haus ankam** — und darf „Hausverbrauch"
heißen.

**Warum die Netzladung hier nicht vorkommt, obwohl es sie gibt** (``SpeicherFakten.
netzladung_kwh``): Sie steckt bereits in ``speicher_ladung_kwh`` und im ``netzbezug_kwh``.
Der aus dem Netz geladene Strom wird damit einmal zu viel vom Direktverbrauch abgezogen
**und** ist einmal zu viel im Netzbezug — im ``gesamtverbrauch`` heben sich beide exakt
auf. Übrig bleibt allein, dass der ``eigenverbrauch`` um die Ladeverluste des Netzanteils
(``netzladung × (1 − η)``) zu **niedrig** liegt; die Abweichung ist konservativ und klein.
Eine Doppelzählung entsteht nicht — der wiederkehrende Verdacht ist damit an dieser Stelle
geprüft und widerlegt, nicht übersehen.

V2H (Vehicle-to-Home, E-Auto entlädt ins Haus) wird wie eine zweite Batterie
behandelt — voll als Eigenverbrauch gezählt, analog zur stationären
Speicher-Entladung (unabhängig von der Ladequelle). So bleibt die Autobatterie
gleichgestellt mit der Hausbatterie (#304-Definitionsentscheidung). Default 0.

WICHTIG: Diese Funktion rechnet nur die Formel. Das *Sourcing* (PV + Speicher
IMD-first aus `InvestitionMonatsdaten`, Einspeisung/Netzbezug als Zählerwerte
aus `Monatsdaten`) bleibt Aufgabe des Aufrufers — siehe ADR-001
(core/berechnungen). Die übrigen Leser (Aussichten, PDF) auf diesen Helper
umzustellen ist eine eigene Etappe (#304, nach v3.34).
"""

from __future__ import annotations

from dataclasses import dataclass

from typing import Optional, Sequence

from backend.core.berechnungen.kennzahlen import (
    autarkie_prozent,
    eigenverbrauchsquote_prozent,
)
from backend.core.berechnungen.speicher_wirtschaftlichkeit import (
    teile_entladung_nach_herkunft,
    teile_je_speicher,
    teilung_vorgegeben,
)


@dataclass
class VerbrauchsKennzahlen:
    """Abgeleitete Energie-Kennzahlen (kWh bzw. %)."""

    pv_erzeugung_kwh: float
    direktverbrauch_kwh: float
    eigenverbrauch_kwh: float
    gesamtverbrauch_kwh: float
    autarkie_prozent: float
    eigenverbrauchsquote_prozent: float
    direktverbrauchsquote_prozent: float
    #: Teil 2u (Gernot 26.11.2026): der Netz-Anteil der Entladung — «Netzstrom über den Speicher». 0 ohne
    #: Netzlade-Zähler (dann kennt eedc die Herkunft nicht und schätzt nichts).
    netzstrom_ueber_speicher_kwh: float = 0.0
    #: Netzbezug ohne die Netzladung des Speichers («Netzbezug direkt»); ``None`` ohne Netzlade-Zähler.
    netzbezug_direkt_kwh: Optional[float] = None
    #: die Netzladung, mit der gerechnet wurde; ``None`` ohne Netzlade-Zähler.
    speicher_netzladung_kwh: Optional[float] = None
    #: Netzstrom, der am Ende des Fensters noch im Speicher steht (Eingang des Folgetags).
    netzstrom_rest_kwh: float = 0.0
    #: Die Kappung bei 0 hat gegriffen (Direktverbrauch oder Eigenverbrauch unter 0) — ohne Netzlade-Zähler ein
    #: Zeichen, dass der Speicher mehr geladen hat, als die PV übrig hatte. Der Rechenweg nennt es.
    gekappt: bool = False
    #: Nachtrag N2: der Rest je Speicher mit Netzlade-Zähler (``(kennung, kWh)``), wenn die Teilung je Speicher lief.
    netzstrom_rest_je_speicher: tuple = ()
    #: Nachtrag N3 (R1): der Zähler der Autarkie — die kWh, die ``autarkie_prozent`` über ``gesamtverbrauch_kwh`` stellt:
    #: der Eigenverbrauch, wo die Kappung nicht greift oder die Herkunft bekannt ist; sonst Gesamt − Netzbezug (nicht
    #: unter 0). Kopf- und Summenzeilen summieren DIESE Zähler (``autarkie_der_summen``), nicht den Eigenverbrauch.
    autarkie_zaehler_kwh: Optional[float] = None


def berechne_verbrauchs_kennzahlen(
    *,
    pv_erzeugung_kwh: float,
    einspeisung_kwh: float,
    netzbezug_kwh: float,
    speicher_ladung_kwh: float = 0.0,
    speicher_entladung_kwh: float = 0.0,
    v2h_entladung_kwh: float = 0.0,
    abgabe_dritte_kwh: float = 0.0,
    speicher_netzladung_kwh: Optional[float] = None,
    speicher_wirkungsgrad_prozent: float = 95.0,
    netz_im_speicher_kwh: float = 0.0,
    speicher_kapazitaet_kwh: Optional[float] = None,
    speicher_teile: Optional[Sequence] = None,
    netzstrom_ueber_speicher_kwh: Optional[float] = None,
) -> VerbrauchsKennzahlen:
    """Berechnet die kanonischen Verbrauchs-Kennzahlen aus Energiemengen (kWh).

    ``abgabe_dritte_kwh`` (§9.2, 05.09.2026): der **dritte Weg** hinter dem
    Hausanschluss — Energie, die an Dritte abgegeben wird (Mieterstrom,
    Allgemeinstrom, Nachbarhaus), gemessen am Zähler der Übergabestelle. Sie
    ist weder Eigenverbrauch noch Netz-Einspeisung und wird deshalb vom
    Eigenverbrauch abgezogen; ob die kWh aus PV-Überschuss oder Speicher kam,
    ist für die Bilanz gleichgültig. Gemessen an einer nachgestellten Anlage
    (PV 1.000, Einspeisung 200, Abgabe 224): Eigenverbrauch 576 statt 1.024,
    Autarkie 65,8 % statt 77,3 %.

    Alle Eingaben in kWh; None-tolerant (wird als 0 behandelt). Die
    Eigenverbrauchsquote wird auf 100 % gedeckelt (Mess-Toleranz).
    ``v2h_entladung_kwh`` (E-Auto → Haus) wird wie Speicher-Entladung behandelt.

    ``speicher_teile`` (Nachtrag N2, ``speicher_wirtschaftlichkeit.SpeicherTeil``): bei mehreren Speichern die Eingänge je
    Speicher mit Netzlade-Zähler — die Teilung gilt je Speicher (``teile_je_speicher``), Netzladung und Bestand sind ihre
    Summen; ``speicher_netzladung_kwh``, η, Bestand und Kapazität der Anlage gelten dann nicht.

    ``netzstrom_ueber_speicher_kwh`` (Nachtrag N3, R2, Entscheid Master 27.11.2026): die **vorgegebene** Teilung eines
    Zeitraums, der aus Abschnitten besteht — ein Monat ohne Abschluss die Σ der Tages-Teilungen, Jahr und Übersicht die Σ
    ihrer Monate. Dann teilt diese Funktion die Entladung nicht selbst (der Zeitraum ist die Summe seiner Abschnitte);
    sie greift auch ohne Netzladung im Zeitraum (Netzstrom aus einem Bestand davor). ``None`` (Regelfall) = selbst teilen.
    """
    pv = pv_erzeugung_kwh or 0.0
    einspeisung = einspeisung_kwh or 0.0
    netzbezug = netzbezug_kwh or 0.0
    speicher_ladung = speicher_ladung_kwh or 0.0
    speicher_entladung = speicher_entladung_kwh or 0.0
    v2h_entladung = v2h_entladung_kwh or 0.0
    abgabe = abgabe_dritte_kwh or 0.0

    netzladung = speicher_netzladung_kwh
    if speicher_teile:
        netzladung = sum(t.netzladung_kwh for t in speicher_teile)
        netz_im_speicher_kwh = sum(t.netz_im_speicher_kwh for t in speicher_teile)
    vorgegeben = netzstrom_ueber_speicher_kwh
    if netzladung is not None and (netzladung > 0 or netz_im_speicher_kwh > 0 or (vorgegeben or 0.0) > 0):
        return _mit_netzladung(
            pv=pv, einspeisung=einspeisung, netzbezug=netzbezug, speicher_ladung=speicher_ladung,
            speicher_entladung=speicher_entladung, v2h_entladung=v2h_entladung, abgabe=abgabe,
            netzladung=netzladung, wirkungsgrad_prozent=speicher_wirkungsgrad_prozent,
            netz_im_speicher_kwh=netz_im_speicher_kwh, kapazitaet_kwh=speicher_kapazitaet_kwh, teile=speicher_teile,
            vorgegeben=vorgegeben,
        )

    # Ohne Netzladung (kein Zähler oder 0 kWh): die Formel bis 26.11.2026, Zeile für Zeile — bitgleich, solange die
    # Kappung nicht greift.
    direkt_roh = pv - einspeisung - speicher_ladung
    direktverbrauch = max(0.0, direkt_roh) if pv > 0 else 0.0
    # §9.2: der dritte Weg — abgegebene kWh sind kein Eigenverbrauch.
    eigen_roh = direktverbrauch + speicher_entladung + v2h_entladung - abgabe
    eigenverbrauch = max(0.0, eigen_roh)
    gekappt = direkt_roh < 0 or eigen_roh < 0
    autark = eigenverbrauch
    if not gekappt:
        gesamtverbrauch = eigenverbrauch + netzbezug
        autarkie = autarkie_prozent(eigenverbrauch, gesamtverbrauch)
    else:
        # Teil 2u, Regel 1 und 3 (Gernot 26.11.2026): wo die Kappung greift, ist der Gesamtverbrauch die Formel des
        # Hauses — PV + Netzbezug + Entladung (+ V2H) − Einspeisung − Ladung (− Abgabe), einmal bei 0 gekappt — und
        # die Autarkie (Gesamt − Netzbezug) ÷ Gesamt, bei 0 gekappt wie in Home Assistant. Bis dahin stand hier
        # Eigenverbrauch + Netzbezug: die Netzladung zählte doppelt (Live 19,3 statt 13,3 kWh).
        gesamtverbrauch = _gesamtverbrauch_des_hauses(
            pv, netzbezug, speicher_entladung, v2h_entladung, einspeisung, speicher_ladung, abgabe)
        autark = max(0.0, gesamtverbrauch - netzbezug)
        autarkie = max(0.0, autarkie_prozent(gesamtverbrauch - netzbezug, gesamtverbrauch))

    ev_quote = eigenverbrauchsquote_prozent(eigenverbrauch, pv)
    dv_quote = (direktverbrauch / pv * 100) if pv > 0 else 0.0

    return VerbrauchsKennzahlen(
        pv_erzeugung_kwh=pv,
        direktverbrauch_kwh=direktverbrauch,
        eigenverbrauch_kwh=eigenverbrauch,
        gesamtverbrauch_kwh=gesamtverbrauch,
        autarkie_prozent=autarkie,
        eigenverbrauchsquote_prozent=ev_quote,
        direktverbrauchsquote_prozent=dv_quote,
        gekappt=gekappt,
        autarkie_zaehler_kwh=autark,
    )


def _gesamtverbrauch_des_hauses(pv, netzbezug, entladung, v2h, einspeisung, ladung, abgabe) -> float:
    """Regel 1 (Gernot 26.11.2026): was das Haus verbraucht hat — PV + Netzbezug + Entladung + V2H − Einspeisung −
    Ladung − Abgabe an Dritte, einmal bei 0 gekappt. Dieselbe Formel wie der Tag (`tagesbilanz.
    gesamtverbrauch_ha_formel_kwh`, dort ohne Abgabe, die die Stunden nicht kennen) und Home Assistant."""
    return max(0.0, pv + netzbezug + entladung + v2h - einspeisung - ladung - abgabe)


def _mit_netzladung(
    *, pv, einspeisung, netzbezug, speicher_ladung, speicher_entladung, v2h_entladung, abgabe,
    netzladung, wirkungsgrad_prozent, netz_im_speicher_kwh, kapazitaet_kwh, teile=None, vorgegeben=None,
) -> VerbrauchsKennzahlen:
    """Regel 2 (Gernot 26.11.2026): **Netzstrom aus dem Speicher ist kein Eigenverbrauch und kein Beitrag zur
    Autarkie** — mit zugeordnetem Netzlade-Zähler.

        PV in den Speicher = Ladung − Netzladung (nicht unter 0)
        Direktverbrauch    = PV − Einspeisung − PV in den Speicher (nicht unter 0)
        Entladung          = PV-Anteil + Netz-Anteil (`teile_entladung_nach_herkunft`: Netzstrom zuerst, mit η)
        Eigenverbrauch     = Direktverbrauch + PV-Anteil der Entladung + V2H − Abgabe
        Gesamtverbrauch    = PV + Netzbezug + Entladung + V2H − Einspeisung − Ladung − Abgabe (Regel 1)
        Autarkie           = Eigenverbrauch ÷ Gesamtverbrauch;  Eigenverbrauchsquote = Eigenverbrauch ÷ PV

    Damit gilt Eigenverbrauch + Netzbezug direkt (Netzbezug − Netzladung) + Netzstrom über den Speicher =
    Gesamtverbrauch (Prüfsumme des Rechenwegs, solange keine Kappung greift).

    ``vorgegeben`` (Nachtrag N3, R2): die Teilung des Zeitraums als Σ seiner Abschnitte (``netzstrom_ueber_speicher_kwh``
    des Aufrufers) — Netz-Anteil = sie (höchstens die Entladung), PV-Anteil = der Rest der Entladung, kein Rest."""
    pv_in_speicher = max(0.0, speicher_ladung - netzladung)
    direkt_roh = pv - einspeisung - pv_in_speicher
    direktverbrauch = max(0.0, direkt_roh) if pv > 0 else 0.0
    # Nachtrag N2: bei mehreren Speichern je Speicher (Netzstrom nur aus dem, der aus dem Netz geladen wurde).
    if vorgegeben is not None:
        teilung = teilung_vorgegeben(speicher_entladung, vorgegeben)
    else:
        teilung = teile_je_speicher(speicher_entladung, teile) if teile else teile_entladung_nach_herkunft(
            entladung_kwh=speicher_entladung, ladung_netz_kwh=netzladung, wirkungsgrad_prozent=wirkungsgrad_prozent,
            netz_im_speicher_kwh=netz_im_speicher_kwh, kapazitaet_kwh=kapazitaet_kwh,
        )
    eigen_roh = direktverbrauch + teilung.pv_anteil_kwh + v2h_entladung - abgabe
    eigenverbrauch = max(0.0, eigen_roh)
    gesamtverbrauch = _gesamtverbrauch_des_hauses(
        pv, netzbezug, speicher_entladung, v2h_entladung, einspeisung, speicher_ladung, abgabe)
    return VerbrauchsKennzahlen(
        pv_erzeugung_kwh=pv,
        direktverbrauch_kwh=direktverbrauch,
        eigenverbrauch_kwh=eigenverbrauch,
        gesamtverbrauch_kwh=gesamtverbrauch,
        autarkie_prozent=min(100.0, autarkie_prozent(eigenverbrauch, gesamtverbrauch)),
        eigenverbrauchsquote_prozent=eigenverbrauchsquote_prozent(eigenverbrauch, pv),
        direktverbrauchsquote_prozent=(direktverbrauch / pv * 100) if pv > 0 else 0.0,
        netzstrom_ueber_speicher_kwh=teilung.netz_anteil_kwh,
        netzbezug_direkt_kwh=netzbezug - netzladung,
        speicher_netzladung_kwh=netzladung,
        netzstrom_rest_kwh=teilung.netz_rest_kwh,
        gekappt=direkt_roh < 0 or eigen_roh < 0,
        netzstrom_rest_je_speicher=getattr(teilung, "rest_je_speicher", ()),
        autarkie_zaehler_kwh=eigenverbrauch,
    )


#: Nachtrag N3 (R1): die Rundungsfuge der Monatsantworten — Eigenverbrauch, Gesamtverbrauch und Netzbezug stehen dort je
#: auf 2 Stellen gerundet, Gesamt − Netzbezug weicht vom Eigenverbrauch also um höchstens 0,01 kWh ab, wo die Kappung
#: nicht greift; die Monatsreihe rundet auf 1 Stelle (höchstens 0,15 kWh).
RUNDUNG_MONATSANTWORT_KWH = 0.011
RUNDUNG_MONATSREIHE_KWH = 0.151


def autarkie_zaehler_kwh(
    eigenverbrauch_kwh: Optional[float],
    gesamtverbrauch_kwh: Optional[float],
    netzbezug_kwh: Optional[float],
    *,
    herkunft_bekannt: bool = False,
    rundung_kwh: float = 0.0,
) -> Optional[float]:
    """Nachtrag N3 (R1): der Zähler der Autarkie eines Abschnitts (Monat, Jahr) aus seinen veröffentlichten Größen — der
    Wert, den ``berechne_verbrauchs_kennzahlen`` als ``autarkie_zaehler_kwh`` führt, wenn der Abschnitt ihn nicht trägt.

    * Herkunft bekannt (Netzlade-Zähler, Netzstrom über den Speicher ausgewiesen): der Eigenverbrauch (Regel 2).
    * Sonst der Eigenverbrauch, solange er Gesamt − Netzbezug nicht übersteigt (keine Kappung; ``rundung_kwh`` ist die
      Rundungsfuge der Antwort), und Gesamt − Netzbezug (nicht unter 0), wo die Kappung greift (Regel 3, wie HA).

    ``None``, wenn Eigenverbrauch oder Gesamtverbrauch fehlt."""
    if eigenverbrauch_kwh is None or gesamtverbrauch_kwh is None:
        return None
    if herkunft_bekannt or netzbezug_kwh is None:
        return eigenverbrauch_kwh
    autark = gesamtverbrauch_kwh - netzbezug_kwh
    return eigenverbrauch_kwh if eigenverbrauch_kwh <= autark + rundung_kwh else max(0.0, autark)


def autarkie_der_summen(zaehler_kwh: Optional[float], gesamtverbrauch_kwh: Optional[float]) -> Optional[float]:
    """Nachtrag N3 (R1): die Autarkie einer Kopf-, Summen- oder Übersichtszeile = Σ Autarkie-Zähler ÷ Σ Gesamtverbrauch
    der Abschnitte (``autarkie_prozent``), zwischen 0 und 100 % — dieselbe Regel wie der einzelne Abschnitt, so dass kein
    Kopf seinen Monaten widerspricht. ``None`` ohne Zähler oder ohne Gesamtverbrauch > 0."""
    if zaehler_kwh is None or gesamtverbrauch_kwh is None or gesamtverbrauch_kwh <= 0:
        return None
    return min(100.0, max(0.0, autarkie_prozent(zaehler_kwh, gesamtverbrauch_kwh)))


def quote_der_summen(eigenverbrauch_kwh: Optional[float], pv_kwh: Optional[float]) -> Optional[float]:
    """Nachtrag N3 (R1): die Eigenverbrauchsquote einer Kopf- oder Summenzeile = Σ Eigenverbrauch ÷ Σ PV, auf 100 %
    gekappt wie jeder Monat (``eigenverbrauchsquote_prozent``). ``None`` ohne PV > 0."""
    if eigenverbrauch_kwh is None or pv_kwh is None or pv_kwh <= 0:
        return None
    return eigenverbrauchsquote_prozent(eigenverbrauch_kwh, pv_kwh)
