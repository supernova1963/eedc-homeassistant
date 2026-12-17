"""Heimlade-Felder — die eine Liste für „Wert oder Quelle" und für „0 ist ein Wert".

SoT der Feldmengen aus dem Konzept Heimladung/Fahrverbrauch (Fassung 7.1, Stufe 1,
Regel 1 und Regel 4). Sie steht hier bei der Feld-Registry, weil beide Fragen **Feldfragen**
sind und von Schichten gestellt werden, die einander nicht importieren dürfen: der
Aufbereitungs-Service (die eine Funktion, ``services/eauto_wirtschaftlichkeit.py``), der
Monatsabschluss (Vorschlag „0 — kein Zuwachs"), der Statistik-Import (eine gespeicherte 0 bleibt
stehen) und der laufende Monat (Quelle zugeordnet?). Eine Liste je Aufrufer wäre die F-56-Klasse.

**Zwei Mengen, weil es zwei Fragen sind:**

* ``HEIMLADE_FELDER`` — *Ist über die Heimladung etwas bekannt?* (Regel 1). Trägt eines dieser
  Felder einen Wert (auch 0) oder, im laufenden Monat, eine Quelle, springt der Fahrverbrauch
  **nicht** ein. Am E-Auto gehört der alte Gesamtwert ``ladung_kwh`` dazu: der
  Zuordnungs-Assistent bis 04.04.2026 bot ihn als „Ladung Gesamt" an, ein MQTT-Topic bildet
  ihn ab, „Aus HA laden" schreibt ihn — er ist eine lebende Quelle (Fable-Runde 6, A1).
* ``HEIMLADE_MENGEN_FELDER`` — *Darf eine 0 vorgeschlagen und stehen gelassen werden?*
  (Regel 4, E1 eng). Gelesen vom Monatsabschluss (eine HA-0 wird als „0 — kein Zuwachs"
  vorgeschlagen) und vom Statistik-Import (eine gespeicherte 0 ist ein Wert und wird nur mit
  „überschreiben" ersetzt). An der Wallbox gehört **„Ladung PV"** dazu (Grundregel Quellentreue,
  CLAUDE.md; Entscheid Gernot 17.12.2026: «Wenn HA als Ergebnis der Abfrage 0 für den Vorschlag ausgibt
  ist es 0.»): liefert Home Assistant im Monat 0, ist der Wert 0, auch wenn der PV-Zähler nur
  stand — eedc zeigt dann 0 %, wie Home Assistant den Zähler führt, statt den Anteil aus der
  Tagesebene abzuleiten (Phase 5, ``services/emob_ladeanteil.py``, nur bei leerem Feld). Wer die
  Ableitung will, leert das Feld. Bis 17.12.2026 stand hier „keine PV-Felder" (N-721, N-879);
  für ``pv_erzeugung_kwh`` gilt die Ausnahme weiter (``monatsabschluss/views.py::
  NULL_KEIN_VORSCHLAG_FELDER``). «Heim: PV» am E-Auto (Restant, E-2) gehört nicht dazu. Die
  Wallbox hat **kein** ``ladung_netz_kwh``-Feld in der Registry (``registry.py``:
  ``ladung_kwh``, ``ladung_pv_kwh``, ``ladevorgaenge``) — deshalb steht es hier nicht
  (Fable-Runde 6, C1).
"""

from __future__ import annotations

from typing import Mapping, Optional

from backend.core.investition_parameter import ist_dienstlich

#: Regel 1: Felder, deren Wert (auch 0) oder Quelle „über die Heimladung ist etwas bekannt" heißt.
HEIMLADE_FELDER: dict[str, tuple[str, ...]] = {
    "wallbox": ("ladung_kwh", "ladung_pv_kwh"),
    "e-auto": ("ladung_pv_kwh", "ladung_netz_kwh", "ladung_kwh"),
}

#: Regel 4 (E1 eng): Mengenfelder der Heimladung, bei denen eine gemessene 0 ein Wert ist — an der Wallbox auch
#: «Ladung PV» (Grundregel Quellentreue, 17.12.2026).
HEIMLADE_MENGEN_FELDER: dict[str, tuple[str, ...]] = {
    "wallbox": ("ladung_kwh", "ladung_pv_kwh"),
    "e-auto": ("ladung_netz_kwh", "ladung_kwh"),
}


#: E-14 (Entscheid Gernot 13./14./15.12.2026, Fachregeln «E-Mobilität»): «Heim: PV» und «Heim: Netz» am **privaten**
#: E-Auto sind keine Eingabefelder mehr — kein Sensor, kein MQTT-Topic, nicht im Monatsabschluss, nicht in der
#: CSV-Vorlage, kein Ziel im Custom-Import. Woher der Strom kam, weiß nur die Ladeseite (E-1); den PV-Teil führt die Wallbox
#: («Ladung PV»). Gespeicherte Werte bleiben gültig; eine bestehende Zuordnung zählt weiter, bis der Anwender sie auf
#: «Keine» stellt (der Daten-Checker nennt sie, ``eauto_heim_pv_netz_zuordnung``); ein Dienstwagen behält die Felder (E-6).
EAUTO_PV_NETZ_FELDER: tuple[str, ...] = ("ladung_pv_kwh", "ladung_netz_kwh")

#: Der Satz an einer verbliebenen Zuordnung dieser Felder — Zuordnungs-Fläche (die Zeile bietet nur «Keine» an) und Riegel
#: der Route ``datenquellen._quelle_zulaessig``.
PV_NETZ_NUR_LOESEN_TEXT = (
    "Kein Eingabefeld mehr am privaten E-Auto: den PV-Teil der Heimladung führt die Wallbox („Ladung PV“). "
    "Die Zuordnung zählt weiter, bis du „Keine“ wählst."
)


def pv_netz_ohne_eingabe(typ: Optional[str], parameter, feld: str, anlage_investitionen=None) -> bool:
    """Ist ``feld`` am Gerät (``typ``, ``parameter``) «Heim: PV»/«Heim: Netz» eines **privaten** E-Autos (E-14)?

    Die eine Antwort für Zuordnungs-Fläche, Topic-Liste, Riegel der Route, Monatsabschluss-Formular, CSV-Vorlage,
    Custom-Import und Daten-Checker. ``parameter`` darf das Parameter-Dict oder die Investition selbst sein
    (``ist_dienstlich``).

    ``anlage_investitionen`` (die Geräte der Anlage, wo der Aufrufer sie hat) wertet die Regel heute **nicht** aus: E-14
    gilt wörtlich für jedes private Auto, auch ohne Wallbox (der PV-Teil wird dann abgeleitet). Die offene Frage an Gernot
    (Master 15.12.2026) ist «ohne private Wallbox behält das Auto die Felder» — die Antwort «ja» wäre hier EINE Zeile vor
    dem ``return``: ``if anlage_investitionen is not None and not any(i.typ == "wallbox" and not ist_dienstlich(i) for i in
    anlage_investitionen): return False``.
    """
    if typ != "e-auto" or feld not in EAUTO_PV_NETZ_FELDER:
        return False
    return not ist_dienstlich(parameter)


def ist_heimlade_feld(typ: Optional[str], feld: str) -> bool:
    """Gehört ``feld`` am Gerätetyp ``typ`` zu den Heimlade-Feldern (Regel 1)?"""
    return feld in HEIMLADE_FELDER.get(typ or "", ())


def ist_heimlade_mengen_feld(typ: Optional[str], feld: str) -> bool:
    """Ist ``feld`` am Gerätetyp ``typ`` ein Heimlade-Mengenfeld, bei dem 0 zählt (Regel 4)?"""
    return feld in HEIMLADE_MENGEN_FELDER.get(typ or "", ())


def traegt_heimlade_wert(typ: Optional[str], daten: Optional[Mapping]) -> bool:
    """Trägt diese Monatszeile in einem Heimlade-Feld einen Wert — **auch 0**?

    ``is not None`` statt Wahrheitswert: eine gepflegte 0 ist eine Aussage (CLAUDE.md
    §0-Werte prüfen), und genau sie unterscheidet „Wallbox hat nicht geladen" von
    „über die Heimladung ist nichts bekannt".
    """
    if not daten:
        return False
    return any(daten.get(f) is not None for f in HEIMLADE_FELDER.get(typ or "", ()))


# ═════════════════════════════════════════════════════════════════════════════
# N-555 Stufe 2 — „Heim: gesamt" oder alter Gesamtwert? (Regel 8, E5, Fable-Runde 7)
# ═════════════════════════════════════════════════════════════════════════════
#
# „Heim: gesamt" liegt auf dem BESTEHENDEN Schlüssel ``ladung_kwh`` am E-Auto. Derselbe
# Schlüssel trägt im Bestand den **alten Gesamtwert**: die Umbuchungen der Startroutine vom
# 01.05. bis 09.05.2026 (Herkunft ``legacy:unknown``, nicht von echten alten Ladungen zu
# unterscheiden, Regel 5) und Werte ohne jeden Herkunftseintrag. Die Rückbenennung (Stufe 1)
# prüft allein die Herkunft (``migrate_eauto_fahrverbrauch_rueckbenennung.py``), jeder
# persistente Schreibweg stempelt ``verbrauch_daten.ladung_kwh`` (Formular, „Aus HA laden",
# Import, Wiederherstellung). Deshalb entscheidet die **Herkunft zur Lesezeit**, kein
# Bestand wird angefasst:
#
# * Herkunft ``legacy:unknown`` oder keine ⇒ alter Gesamtwert — zählt nur **ohne** Wallbox in
#   Betrieb (wie in Stufe 1).
# * jede andere Herkunft (``manual:form``, ``ha_statistics``, Import, Sicherung) ⇒
#   „Heim: gesamt" — zählt für dieses Auto, auch neben einer Wallbox.
#
# ⚠ Die Antwort wandert als **Menge von Investitions-IDs** zur einen Funktion
# (``entscheide_emob_heimladung(heim_gesamt=…)``), nicht als Marke in der Monatszeile: die
# Zeilen gehen in API-Antworten (E-Auto-Hub-Tabelle) und bleiben an Sessions gebundene
# JSON-Felder — eine Lesezeit-Marke darin wäre ein Leck in beide Richtungen.

#: Der Herkunftsschlüssel, den jeder persistente Schreibweg für ``ladung_kwh`` setzt.
HERKUNFT_LADUNG_KWH = "verbrauch_daten.ladung_kwh"

#: Herkünfte, die den alten Gesamtwert kennzeichnen (Initial-Provenance vom 09.05.2026).
ALTWERT_HERKUNFT: frozenset[str] = frozenset({"legacy:unknown"})


def herkunft_quelle(source_provenance: Optional[Mapping], schluessel: str) -> Optional[str]:
    """Die ``source`` des Herkunftseintrags ``schluessel`` — ``None`` ohne Eintrag."""
    if not source_provenance:
        return None
    eintrag = source_provenance.get(schluessel)
    if eintrag is None:
        return None
    if isinstance(eintrag, Mapping):
        quelle = eintrag.get("source")
        return str(quelle) if quelle else None
    return str(eintrag)


def ist_heim_gesamt(daten: Optional[Mapping], source_provenance: Optional[Mapping]) -> bool:
    """Ist ``ladung_kwh`` dieser E-Auto-Zeile „Heim: gesamt" (und kein alter Gesamtwert)?

    ``True`` nur, wenn die Zeile einen Wert trägt (auch 0) **und** dessen Herkunft weder fehlt
    noch ``legacy:unknown`` ist.
    """
    if not daten or daten.get("ladung_kwh") is None:
        return False
    quelle = herkunft_quelle(source_provenance, HERKUNFT_LADUNG_KWH)
    return quelle is not None and quelle not in ALTWERT_HERKUNFT
