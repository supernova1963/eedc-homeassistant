"""#263 K-2, S3+S4: den Modus-Strom summieren, ausweisen und die JAZ sperren.

Fortsetzung von `test_263_k2_betriebsmodus_lesen_mitschreiben.py` (S1+S2). Dort
entsteht die Stundenspur, hier wird sie zu Monatsgrößen und zu dem, was der
Anwender sieht.

⚠ **Ehrlich zur Belegbarkeit — unverändert seit S1:** Es gibt **kein Testgerät
im Zugriff.** Alles hier ist gegen Fixtures und eine echte SQLite-Instanz
abgenommen, nicht gegen echte MELCloud-Daten.

---

**Die vier Wächter, auf die es ankommt:**

1. `test_feldnamen_folgen_dem_kanon` — die drei Feldnamen sind an
   `AUFGETEILTE_MODI` gebunden. Eine siebte Betriebsart kostet damit **einen
   Eintrag im Kanon**, und dieser Test sagt sofort, was dazu fehlt. Ohne ihn
   wäre „eine spätere Betriebsart kostet ein Feld, keine Migration“
   (Konzept §3.1, Folge 4) eine Behauptung.
   ⭐ **1b (N-347, 13.09.2026):** dieselbe Frage für die **gemessenen**
   Betriebsart-Zähler (`BETRIEBSART_*`), gegen `MESSBARE_MODI` statt gegen
   `AUFGETEILTE_MODI` — andere Familie, andere Menge, und der Unterschied ist
   selbst gewächtert. Bis dahin hielt **keine** Probe diese Tabellen; der
   Kommentar an ihnen behauptete eine unter dem Namen einer Datei, die es nie
   gab.
2. `test_teilmengen_werden_nirgends_addiert` — baumweit: keine Bilanz-Read-Site
   summiert Heiz- und Kühlstrom zum Gesamtverbrauch dazu (Konzept §9).
3. `test_keine_jaz_stelle_rechnet_mit_abgeleiteter_waerme` — die sieben Stellen
   aus §3.5, funktions-granular.
4. `test_gemessen_schlaegt_abgeleitet` — die Quellen-Hierarchie, nicht eine
   Sonderregel, schützt eine gemessene Heizwärme.

Konzept: `docs/KONZEPT-263-klima-split.md` §3.1 · §3.2 · §3.4 · §3.5 · §4.
"""

from __future__ import annotations

import dataclasses
import re
from datetime import date
from pathlib import Path

import pytest

from backend.core.berechnungen import (
    ModusStunde,
    abgeleitete_heizwaerme_kwh,
    falte_modus_split_tag,
    heiz_effizienz_gepflegt,
    heizwaerme_ist_abgeleitet,
    summiere_modus_split,
    teilmengen_passen,
    unbekannte_modi,
    waermepumpe_kwh_je_investition,
)
from backend.core.betriebsmodus import (
    AUFGETEILTE_MODI,
    AUS,
    BETRIEBSART_LABEL,
    BETRIEBSART_NUTZENERGIE_FELD,
    BETRIEBSART_STROM_FELD,
    BETRIEBSMODUS_KANON,
    ENTFEUCHTEN,
    HEIZEN,
    KUEHLEN,
    LUEFTEN,
    MESSBARE_MODI,
    MODUS_ABDECKUNG_FELD,
    MODUS_SPLIT_FELDER,
    MODUS_STROM_FELD,
    UNBESTIMMT,
    WARMWASSER,
)

BACKEND = Path(__file__).resolve().parents[1]


# ============================================================================
# Wächter 1 — die Feldnamen folgen dem Kanon (Schärfung ①)
# ============================================================================

def test_feldnamen_folgen_dem_kanon():
    """Für jeden aufgeteilten Modus genau ein Feld, und der Name ist gebunden.

    **Das ist der Wächter, der die Zukunftsaussage trägt.** Wer eine siebte
    Betriebsart in `AUFGETEILTE_MODI` aufnimmt, bekommt hier sofort gesagt,
    dass ihr Feld fehlt — statt dass die Aufteilung sie still verschluckt.
    """
    assert set(MODUS_STROM_FELD) == set(AUFGETEILTE_MODI), (
        "Jeder Modus in AUFGETEILTE_MODI braucht genau ein Strom-Feld und "
        "umgekehrt — sonst fällt eine Betriebsart still in „nicht aufgeteilt“."
    )
    for modus, feld in MODUS_STROM_FELD.items():
        assert feld == f"modus_strom_{modus}_kwh", (
            f"Feldname {feld!r} folgt nicht der Konvention "
            f"`modus_strom_<modus>_kwh` für {modus!r}."
        )
    assert set(MODUS_SPLIT_FELDER) == set(MODUS_STROM_FELD.values()) | {
        MODUS_ABDECKUNG_FELD
    }


def test_die_feldnamen_kollidieren_nicht_mit_der_getrennten_strommessung():
    """E-G: `strom_heizen_kwh` behält **eine** Bedeutung.

    Der Grund für eigene Namen: drei Stellen schließen aus der Anwesenheit von
    `strom_heizen_kwh` auf die getrennte Strommessung (zwei physische Zähler).
    Trüge der Modus-Split denselben Namen, kippten sie mit — und die
    Klimaanlage bekäme ein `cop_heizen` aus abgeleiteter Wärme.
    """
    assert "strom_heizen_kwh" not in MODUS_SPLIT_FELDER
    assert "strom_warmwasser_kwh" not in MODUS_SPLIT_FELDER


# ============================================================================
# Wächter 1b — dieselbe Frage für die GEMESSENEN Betriebsart-Zähler (N-347)
# ============================================================================
#
# ⛔ **Der Kommentar an den Tabellen behauptete bis zum 29.08.2026 eine Probe,
# die es nie gab** — unter dem Namen einer Datei (`test_263_betriebsart_felder.py`),
# die nicht existiert. Der Verweis ist mit `1dd6c384` auf die Wahrheit gesetzt
# worden, die Lücke blieb: **keine Testdatei hielt `BETRIEBSART_STROM_FELD` oder
# `BETRIEBSART_NUTZENERGIE_FELD` gegen irgendeine Kanon-Menge** (N-347).
#
# ⚠ **Die Nachbar-Probe darüber abzuschreiben wäre falsch gewesen, und das ist
# der ganze Grund, warum der Fund einen eigenen Bau brauchte.** Sie prüft gegen
# `AUFGETEILTE_MODI` — drei Modi **inklusive Warmwasser**. Diese Tabellen führen
# **vier ohne Warmwasser**. Die beiden Mengen beantworten verschiedene Fragen
# (`betriebsmodus.py:75-81`), und `warmwasser` fehlt hier **bewusst** (N-336,
# 27.08.): Ein `betriebsart_strom_warmwasser_kwh` wäre der zweite Weg zu
# `strom_warmwasser_kwh` — Teilmenge gegen Summand, die Zweideutigkeit, an der
# ein Tester schon zwei Felder addiert hat (T89667 #62).
#
# ⭐ **Die Referenzmenge ist `MESSBARE_MODI`, und sie ist es nicht per Analogie,
# sondern weil der Baum sie so benutzt:** `field_definitions.py::_betriebsart_felder`
# erzeugt beide Feldfamilien in zwei Schleifen **über `MESSBARE_MODI`**,
# `berechnungen/betriebsart_gemessen.py:124` fragt über `MESSBARE_MODI`, und
# `test_263_innengeraete.py:99-102` indiziert beide Tabellen mit ihr.
#
# ⚑ **Eine Richtung ist schon laut, die andere still — nur die stille braucht
# einen Wächter.** Fehlt ein Modus aus `MESSBARE_MODI` in einer Tabelle,
# scheitert `_betriebsart_felder()` mit `KeyError` beim Import. Steht dort ein
# Schlüssel **zu viel**, entsteht ein totes Feld, das nie angeboten wird — und
# das merkt heute niemand.

#: Modi des Kanons, die **bewusst keinen** Betriebsart-Zähler bekommen — je mit
#: dem Grund, der die Entscheidung trägt. Wer den Kanon erweitert, trägt den
#: neuen Wert hier ODER in `MESSBARE_MODI` ein; genau diese Wahl ist die
#: Entscheidung, die ``test_jeder_kanon_wert_ist_eingeordnet`` einfordert.
_OHNE_BETRIEBSART_ZAEHLER: dict[str, str] = {
    WARMWASSER: "N-336: `strom_warmwasser_kwh` gibt es schon — Summand statt "
                "Teilmenge, ein zweiter Weg zu derselben Zahl",
    AUS: "kein Betrieb, also keine Betriebsart",
    UNBESTIMMT: "kein Signal, also nichts zu messen",
}


def test_die_betriebsart_tabellen_folgen_den_messbaren_modi():
    """**N-347** — beide Tabellen sind exakt an `MESSBARE_MODI` gebunden.

    Der stille Fall, gegen den das hier steht: ein Schlüssel **zu viel**. Er
    erzeugt ein Feld, das `_betriebsart_felder()` nie anbietet — eine tote
    Zeile in der Zuordnungs-Registry, die niemand bemerkt, weil nichts
    abstürzt.
    """
    for name, tabelle in (
        ("BETRIEBSART_STROM_FELD", BETRIEBSART_STROM_FELD),
        ("BETRIEBSART_NUTZENERGIE_FELD", BETRIEBSART_NUTZENERGIE_FELD),
        ("BETRIEBSART_LABEL", BETRIEBSART_LABEL),
    ):
        assert set(tabelle) == set(MESSBARE_MODI), (
            f"{name} ist nicht mehr deckungsgleich mit MESSBARE_MODI: "
            f"zu viel {sorted(set(tabelle) - set(MESSBARE_MODI))}, "
            f"fehlt {sorted(set(MESSBARE_MODI) - set(tabelle))}. "
            "Ein Schlüssel zu viel ist ein Feld, das nie angeboten wird; "
            "einer zu wenig lässt `_betriebsart_felder()` beim Import fallen."
        )


def test_die_betriebsart_feldnamen_folgen_ihrer_konvention():
    """Die Namen sind gebunden — wie bei `MODUS_STROM_FELD`, nur andere Familie.

    ⚠ `nutzenergie` und nicht `waerme`: im Kühlbetrieb ist die abgegebene
    Größe **Kälte**. Ein Feldname, der etwas anderes behauptet als er trägt,
    ist die Klasse, an der `heizenergie_kwh` schon einmal missverstanden wurde
    (#120).
    """
    for modus, feld in BETRIEBSART_STROM_FELD.items():
        assert feld == f"betriebsart_strom_{modus}_kwh", (
            f"{feld!r} folgt nicht `betriebsart_strom_<modus>_kwh` für {modus!r}."
        )
    for modus, feld in BETRIEBSART_NUTZENERGIE_FELD.items():
        assert feld == f"betriebsart_nutzenergie_{modus}_kwh", (
            f"{feld!r} folgt nicht `betriebsart_nutzenergie_<modus>_kwh` "
            f"für {modus!r}."
        )


def test_jeder_kanon_wert_ist_eingeordnet():
    """**Die Klausel, die die Fund-Folge trägt: „eine fünfte Betriebsart".**

    Eine Maschine kann nicht entscheiden, ob ein neuer Kanon-Wert einen eigenen
    Zähler verdient — das ist eine Modell-Entscheidung. Was sie kann: verlangen,
    dass die Entscheidung **getroffen und hingeschrieben** wird. Jeder Wert des
    Kanons steht deshalb entweder in `MESSBARE_MODI` oder mit Grund in
    `_OHNE_BETRIEBSART_ZAEHLER`.

    ⛔ Ohne diese Klausel bliebe genau der Fall still, den der Fund nennt: Wer
    eine fünfte Betriebsart in den Kanon aufnimmt, bekommt hier kein Feld — und
    keinen Hinweis darauf.
    """
    eingeordnet = set(MESSBARE_MODI) | set(_OHNE_BETRIEBSART_ZAEHLER)
    offen = [m for m in BETRIEBSMODUS_KANON if m not in eingeordnet]
    assert not offen, (
        f"Diese Kanon-Werte sind nicht eingeordnet: {offen}. Entscheide je "
        "Wert: eigener Betriebsart-Zähler (⇒ MESSBARE_MODI, dazu ein Eintrag "
        "in BETRIEBSART_STROM_FELD, BETRIEBSART_NUTZENERGIE_FELD, "
        "BETRIEBSART_LABEL und _BETRIEBSART_CSV) — oder bewusst keiner "
        "(⇒ _OHNE_BETRIEBSART_ZAEHLER, mit Grund)."
    )


def test_ein_messbarer_modus_steht_auch_im_kanon():
    """Die Gegenrichtung: kein Zähler für eine Betriebsart, die es nicht gibt."""
    unbekannt = [m for m in MESSBARE_MODI if m not in BETRIEBSMODUS_KANON]
    assert not unbekannt, (
        f"MESSBARE_MODI führt Werte außerhalb des Kanons: {unbekannt}. "
        "Ein Zähler für eine Betriebsart, die `normalisiere_betriebsmodus` "
        "nie liefert, ist ein Feld ohne Weg zu einem Wert."
    )


def test_die_beiden_mengen_bleiben_verschieden_und_das_ist_die_aussage():
    """⛔ Die Gegenprobe zum Prüfer darüber — sie hält die **falsche** Referenz fern.

    Der naheliegende „Aufräum"-Griff wäre, beide Familien auf **eine** Menge zu
    ziehen. Genau das ist der Fehler, vor dem `betriebsmodus.py:75-81` warnt:
    *„Wer die eine Menge aus der anderen ableiten will, macht aus zwei Fragen
    eine."* Diese Probe hält fest, dass sie sich in **beide** Richtungen
    unterscheiden — Warmwasser nur links, Lüften und Entfeuchten nur rechts.
    Ohne sie wäre der Prüfer darüber grün zu bekommen, indem man `MESSBARE_MODI`
    an `AUFGETEILTE_MODI` angleicht.
    """
    assert WARMWASSER in AUFGETEILTE_MODI and WARMWASSER not in MESSBARE_MODI, (
        "Warmwasser ist ableitbar, bekommt aber bewusst keinen eigenen "
        "Betriebsart-Zähler (N-336) — sonst stünde neben dem Summanden "
        "`strom_warmwasser_kwh` eine gleichnamige Teilmenge."
    )
    assert {LUEFTEN, ENTFEUCHTEN} <= set(MESSBARE_MODI), (
        "Lüften und Entfeuchten sind messbar, auch wenn ein Modus-Signal sie "
        "nicht aufteilen kann — ein Utility-Meter je Tarif kann es."
    )
    assert not ({LUEFTEN, ENTFEUCHTEN} & AUFGETEILTE_MODI)


# ============================================================================
# Die Faltung — Vorzeichen, Verweildauer, Normierung
# ============================================================================

def test_der_leistungspfad_ist_negativ_und_wird_als_betrag_gezaehlt():
    """Die Vorzeichen-Falle: `komponenten` führt die WP negativ, `komponenten_kwh` positiv.

    `live_tagesverlauf_service` schreibt für alles mit `seite: "senke"` ein
    `-abs(...)`. Wer das durchreicht, bekommt eine negative Aufteilung.
    """
    split = falte_modus_split_tag([
        ModusStunde(kwh=-1.5, modus=HEIZEN),
        ModusStunde(kwh=-2.5, modus=KUEHLEN),
    ])
    assert split.teilmenge_kwh(HEIZEN) == pytest.approx(1.5)
    assert split.teilmenge_kwh(KUEHLEN) == pytest.approx(2.5)
    assert split.aufgeteilt_kwh == pytest.approx(4.0)


def test_das_volle_kanon_dict_kommt_zurueck_nicht_nur_zwei_skalare():
    """Schärfung ②: K-1 (SEER) ist damit ein Lesevorgang, kein Umbau."""
    split = falte_modus_split_tag([
        ModusStunde(kwh=-1.0, modus=HEIZEN),
        ModusStunde(kwh=-2.0, modus=LUEFTEN),
        ModusStunde(kwh=-0.1, modus=AUS),
        ModusStunde(kwh=-0.4, modus=UNBESTIMMT),
    ])
    assert split.kwh_je_modus[LUEFTEN] == pytest.approx(2.0)
    assert split.kwh_je_modus[AUS] == pytest.approx(0.1)
    assert split.kwh_je_modus[UNBESTIMMT] == pytest.approx(0.4)
    # Aber nur Heizen/Kühlen gelten als „aufgeteilt“.
    assert split.aufgeteilt_kwh == pytest.approx(1.0)
    assert split.erfasst_kwh == pytest.approx(3.5)
    assert unbekannte_modi(split) == set()


def test_ohne_signal_zaehlt_die_stunde_nicht_zur_abdeckung():
    """`None` heißt „nicht hingesehen“ — und ist nicht `unbestimmt`.

    Der Unterschied ist der ganze Zweck von `modus_abdeckung_h`: er trennt
    „das Gerät lief in einer anderen Betriebsart“ von „eedc hat nicht
    gemessen“ (Konzept §3.3).
    """
    split = falte_modus_split_tag([
        ModusStunde(kwh=-1.0, modus=HEIZEN),
        ModusStunde(kwh=-3.0, modus=None),
        ModusStunde(kwh=-0.5, modus=UNBESTIMMT),
    ])
    assert split.abdeckung_h == 2.0          # heizen + unbestimmt
    assert split.aufgeteilt_kwh == pytest.approx(1.0)


def test_eine_stunde_ohne_menge_zaehlt_trotzdem_zur_abdeckung():
    """Das Gerät stand — auch das ist eine Messung, keine Lücke."""
    split = falte_modus_split_tag([ModusStunde(kwh=0.0, modus=AUS)])
    assert split.abdeckung_h == 1.0
    assert split.ist_leer is False


def test_die_normierung_zieht_auf_die_zaehlersumme():
    """E-H: Form vom Leistungspfad, Menge vom Zählerpfad (Präzedenz v3.45.5)."""
    stunden = [ModusStunde(kwh=-1.0, modus=HEIZEN), ModusStunde(kwh=-3.0, modus=KUEHLEN)]
    roh = falte_modus_split_tag(stunden)
    assert roh.aufgeteilt_kwh == pytest.approx(4.0)

    normiert = falte_modus_split_tag(stunden, tages_kwh=8.0)
    assert normiert.aufgeteilt_kwh == pytest.approx(8.0)
    # Das VERHÄLTNIS bleibt — normiert wird das Niveau, nicht die Aufteilung.
    assert normiert.teilmenge_kwh(HEIZEN) == pytest.approx(2.0)
    assert normiert.teilmenge_kwh(KUEHLEN) == pytest.approx(6.0)


def test_ohne_zaehlersumme_gilt_die_rohsumme():
    """Die Normierung ist **opportunistisch** — an der Demo-Box gemessen ist
    `komponenten_kwh` über alle Tageszeilen NULL. Fehlt sie, darf nichts
    schiefgehen; die Invariante fängt den Rest."""
    split = falte_modus_split_tag(
        [ModusStunde(kwh=-2.0, modus=HEIZEN)], tages_kwh=None
    )
    assert split.teilmenge_kwh(HEIZEN) == pytest.approx(2.0)


def test_unbeobachtete_stunden_werden_nicht_hochgerechnet():
    """Konzept §4: Der Rest ist „nicht aufgeteilt“, keine Extrapolation.

    Drei Stunden, nur eine mit Signal. Die Aufteilung darf **nicht** so tun,
    als gälte das Verhältnis für den ganzen Tag.
    """
    split = falte_modus_split_tag(
        [
            ModusStunde(kwh=-1.0, modus=HEIZEN),
            ModusStunde(kwh=-1.0, modus=None),
            ModusStunde(kwh=-1.0, modus=None),
        ],
        tages_kwh=3.0,
    )
    assert split.teilmenge_kwh(HEIZEN) == pytest.approx(1.0)
    # 2 kWh bleiben unzugeordnet — sie erscheinen als „nicht aufgeteilt“.
    assert 3.0 - split.aufgeteilt_kwh == pytest.approx(2.0)


def test_die_normierung_ist_tagesweise_nicht_monatsweise():
    """Ein Tag ohne Zählerspur darf nicht mit dem Faktor eines anderen skaliert werden."""
    mit_zaehler = falte_modus_split_tag(
        [ModusStunde(kwh=-1.0, modus=HEIZEN)], tages_kwh=10.0
    )
    ohne_zaehler = falte_modus_split_tag([ModusStunde(kwh=-1.0, modus=HEIZEN)])
    monat = summiere_modus_split([mit_zaehler, ohne_zaehler])
    assert monat.teilmenge_kwh(HEIZEN) == pytest.approx(11.0)
    assert monat.abdeckung_h == 2.0


# ============================================================================
# N-846 — «Die Leistung teilt nur auf, was sie trägt» (E1–E5, U1–U8)
# ============================================================================

def test_n846_nur_fremde_funktions_leistung_teilt_nichts_auf():
    """Lage des Melders (5.12.2026): 24 Stunden, alle mit Betriebsart, gespeichert ist nur «Leistung Kühlen» (eine
    Warmwasser-Stunde 0,012 kWh, sonst 0,0). Bis N-846 trug der Tag 31,40 kWh Warmwasser (Faktor 2 691); jetzt trägt
    keine Stunde ⇒ keine Teilmenge, Abdeckung 0, Bezug = Tagesstrom (E5/U5: der ganze Strom „nicht aufgeteilt“).
    Gegenprobe im selben Test: dieselben Mengen als «Leistung gesamt» (getragen) ⇒ die alte Zahl 31,40."""
    stunden = [ModusStunde(kwh=0.012 if h == 9 else 0.0, modus=WARMWASSER if h == 9 else HEIZEN, stunde=h,
                           getragen=False) for h in range(24)]
    split = falte_modus_split_tag(stunden, tages_kwh=31.40)
    assert split.kwh_je_modus == {} and split.abdeckung_h == 0 and split.ist_leer
    assert split.bezug_kwh == pytest.approx(31.40)
    gegen = falte_modus_split_tag([dataclasses.replace(s, getragen=True) for s in stunden], tages_kwh=31.40)
    assert gegen.teilmenge_kwh(WARMWASSER) == pytest.approx(31.40) and gegen.abdeckung_h == 24


def test_n846_modus_stunde_ohne_leistungswert_rechnet_nicht_hoch():
    """E1/E3: eine Stunde mit Betriebsart ohne gespeicherten Wert (``kwh`` None) ist nicht getragen — der Tag wird nicht
    nach oben normiert (Heizen 1, nicht 10), der Rest 9 steht unter „nicht aufgeteilt“; nach unten immer (Heizen 4 bei
    Tagesstrom 2 ⇒ 2). Gegenprobe: dieselbe Stunde mit gemessenen 0,0 trägt ⇒ voll getragener Tag, Heizen 10 (wie bisher)."""
    ohne = falte_modus_split_tag([ModusStunde(kwh=1.0, modus=HEIZEN), ModusStunde(kwh=None, modus=WARMWASSER)],
                                 tages_kwh=10.0)
    assert ohne.teilmenge_kwh(HEIZEN) == pytest.approx(1.0) and ohne.abdeckung_h == 1
    assert ohne.bezug_kwh - ohne.aufgeteilt_kwh == pytest.approx(9.0)
    abwaerts = falte_modus_split_tag([ModusStunde(kwh=4.0, modus=HEIZEN), ModusStunde(kwh=None, modus=WARMWASSER)],
                                     tages_kwh=2.0)
    assert abwaerts.teilmenge_kwh(HEIZEN) == pytest.approx(2.0)
    voll = falte_modus_split_tag([ModusStunde(kwh=1.0, modus=HEIZEN), ModusStunde(kwh=0.0, modus=WARMWASSER)],
                                 tages_kwh=10.0)
    assert voll.teilmenge_kwh(HEIZEN) == pytest.approx(10.0) and voll.abdeckung_h == 2
    # U6: ohne Tagesmenge keine Normierung, Bezug = Summe der gezählten Stunden.
    assert falte_modus_split_tag([ModusStunde(kwh=1.0, modus=HEIZEN), ModusStunde(kwh=None, modus=WARMWASSER)]
                                 ).bezug_kwh == pytest.approx(1.0)


def test_n846_nicht_getragene_stunde_steht_nicht_im_nenner_und_nicht_im_bezug():
    """E2/U6 (Korrektur-Runde 3, NM-7): eine nicht getragene Stunde MIT Menge (fremde Funktion, 2,0) zählt weder in den
    Nenner (Tagesstrom 1,0 ⇒ Faktor 1,0 ÷ 2,0, Heizen 1,0 — im Nenner wären es 0,5) noch ohne Tagesmenge in den Bezug
    (2,0, nicht 4,0). Gegenprobe: dieselbe Stunde getragen ⇒ Nenner 4,0, Heizen 0,5, Bezug ohne Tagesmenge 4,0."""
    nicht = [ModusStunde(kwh=2.0, modus=HEIZEN), ModusStunde(kwh=2.0, modus=WARMWASSER, getragen=False)]
    assert falte_modus_split_tag(nicht, tages_kwh=1.0).teilmenge_kwh(HEIZEN) == pytest.approx(1.0)
    assert falte_modus_split_tag(nicht).bezug_kwh == pytest.approx(2.0)
    getragen = [ModusStunde(kwh=2.0, modus=HEIZEN), ModusStunde(kwh=2.0, modus=WARMWASSER)]
    assert falte_modus_split_tag(getragen, tages_kwh=1.0).teilmenge_kwh(HEIZEN) == pytest.approx(0.5)
    assert falte_modus_split_tag(getragen).bezug_kwh == pytest.approx(4.0)


def test_n846_leistung_traegt_stunde_nach_der_art_des_schluessels():
    """E1 am Schlüssel: «Leistung gesamt» trägt jede Betriebsart (auch Aus — U2), ein Funktions-Schlüssel nur seine
    eigene; 0,0 ist eine Messung; die ID ist exakt (``waermepumpe_41`` ist nicht Gerät 4)."""
    from backend.core.berechnungen import leistung_traegt_stunde as traegt

    assert traegt({"waermepumpe_4": -0.0}, "4", AUS) is True
    assert traegt({"waermepumpe_4_heizen": -1.0}, "4", HEIZEN) is True
    assert traegt({"waermepumpe_4_kuehlen": -0.012}, "4", WARMWASSER) is False      # fremde Funktion
    assert traegt({"waermepumpe_4_heizen": -1.0}, "4", AUS) is False                  # U2: Aus nur über gesamt
    assert traegt({"waermepumpe_41": -1.0, "pv_1": 2.0}, "4", HEIZEN) is False
    assert traegt(None, "4", HEIZEN) is False


async def test_n846_befund_geraetegenau_nur_die_kanal_tage_des_geraets(monkeypatch):
    """N2-4 (Befund gerätegenau): am Kanal-Tag fällt nur das Gerät heraus, dessen Split der abgeleitete Kanal trägt
    (``splits`` des Tages); ein zweites Gerät ohne Zeilen am selben Kanal-Tag bleibt genannt, ein Tag ohne Kanal bleibt für
    beide. Reine Rechnung (die Kanal-Tage gestellt)."""
    from backend.core.berechnungen.modus_split import ModusSplit
    from backend.services.daten_checker.datenquelle.leistung_traegt import _ohne_kanal_tage
    from backend.services.energie_profil import kanal_stunden
    from backend.services.energie_profil.kanal_stunden import WpModusTag

    d1, d2 = date(2026, 11, 2), date(2026, 11, 3)

    async def gestellt(_db, _aid, von, bis, _strom):
        assert (von, bis) == (d1, d2)
        return {d1: WpModusTag(gemessen_je_inv={}, splits={"4": ModusSplit(kwh_je_modus={}, abdeckung_h=0.0)})}

    monkeypatch.setattr(kanal_stunden, "wp_modus_der_kanal_tage", gestellt)
    funde = {"4": {HEIZEN: {d1, d2}}, "9": {HEIZEN: {d1}, WARMWASSER: {d2}}}
    assert await _ohne_kanal_tage(None, 1, funde) == {"4": {HEIZEN: {d2}}, "9": {HEIZEN: {d1}, WARMWASSER: {d2}}}


async def test_n846_lader_trennt_getragene_stunden_und_u5_im_monat(db):
    """Der Lader setzt ``getragen`` aus der Art des Schlüssels (U7). Tag 1: nur «Leistung Heizen» — die Heizen-Stunde
    trägt (1,0), die Aus-Stunde nicht (U2) ⇒ kein Hochrechnen auf den Tagesstrom 4 (Heizen bleibt 1). Tag 2: keine
    getragene Stunde (nur «Leistung Kühlen» in einer Warmwasser-Stunde), Tagesstrom 6 ⇒ als Tag keine Aufteilung, im Monat
    zählt er zum Bezug (U5): Monat Heizen 1, Bezug 10, „nicht aufgeteilt“ 9. Gegenprobe im selben Test: Tag 1 mit «Leistung
    gesamt» an beiden Stunden ⇒ voll getragen, Heizen normiert auf 4."""
    from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
    from backend.services.energie_profil import lade_modus_split_monat, lade_modus_split_tag
    from backend.services.energie_profil.modus_split_monat import lade_tage_ohne_leistung

    anlage, inv = await _anlage_mit_klima(db)
    i = inv.id

    async def tag(d, zeilen, tages_kwh):
        for stunde, (modus, komp) in enumerate(zeilen):
            db.add(TagesEnergieProfil(anlage_id=anlage.id, datum=d, stunde=stunde, komponenten=komp,
                                      betriebsmodus_je_wp={str(i): modus}))
        db.add(TagesZusammenfassung(anlage_id=anlage.id, datum=d, komponenten_kwh={f"waermepumpe_{i}": tages_kwh}))
        await db.commit()

    d1, d2 = date(2025, 6, 10), date(2025, 6, 11)
    await tag(d1, [(HEIZEN, {f"waermepumpe_{i}_heizen": -1.0}), (AUS, {f"waermepumpe_{i}_heizen": -0.0})], 4.0)
    await tag(d2, [(WARMWASSER, {f"waermepumpe_{i}_kuehlen": -0.5})], 6.0)
    # NM-7: ein dritter Tag (Juli) mit Heizen UND Warmwasser ohne Leistung — der Befund zählt Tage als Vereinigung über die
    # Betriebsarten (2 Tage, nicht 1 + 2 = 3).
    d3 = date(2025, 7, 1)
    await tag(d3, [(HEIZEN, {f"waermepumpe_{i}_kuehlen": -0.1}), (WARMWASSER, {f"waermepumpe_{i}_kuehlen": -0.1})], 2.0)
    tag1 = (await lade_modus_split_tag(db, anlage.id, d1))[str(i)]
    assert tag1.teilmenge_kwh(HEIZEN) == pytest.approx(1.0) and tag1.abdeckung_h == 1
    assert await lade_modus_split_tag(db, anlage.id, d2) == {}
    monat = (await lade_modus_split_monat(db, anlage.id, 2025, 6))[str(i)]
    assert monat.teilmenge_kwh(HEIZEN) == pytest.approx(1.0)
    assert monat.bezug_kwh == pytest.approx(10.0) and monat.bezug_kwh - monat.aufgeteilt_kwh == pytest.approx(9.0)
    assert await lade_tage_ohne_leistung(db, anlage.id) == {str(i): {WARMWASSER: {d2, d3}, HEIZEN: {d3}}}
    # E7: der Daten-Checker nennt Gerät, Betriebsart und Tage und springt zum Feld «Leistung gesamt».
    from types import SimpleNamespace

    from backend.services.daten_checker.datenquelle.leistung_traegt import LeistungTraegtChecks
    from unittest.mock import patch

    from backend.services.daten_checker.datenquelle import leistung_traegt as lt_modul

    def uhr(heute):          # der Befund liest «heute» wie die anderen Befunde über ``date.today()``
        return patch.object(lt_modul, "date", type("Uhr", (date,), {"today": classmethod(lambda cls: heute)}))

    pruefe = LeistungTraegtChecks._check_modus_ohne_leistung
    stub = SimpleNamespace(id=anlage.id, investitionen=[inv])
    with uhr(d3):            # Prüfzeitraum 02.06. … 01.07.2025: alle drei Tage im Fenster
        (befund,) = await pruefe(SimpleNamespace(db=db), stub)
    assert befund.code == "klima_modus_ohne_leistung" and befund.schwere == "info" and befund.investition_id == i
    assert befund.meldung.startswith(f"{inv.bezeichnung}: an 2 Tagen Stunden mit Heizen und Warmwasser ohne gespeicherte")
    assert befund.ziel.bereich == "datenquellen" and befund.ziel.params == {"geraet": i, "feld": "leistung_w"}
    assert befund.werte["tage"] == 2 and befund.werte["erster_tag"] == "2025-06-11"
    assert befund.werte["tage_je_betriebsart"] == {HEIZEN: 1, WARMWASSER: 2}
    assert befund.details.endswith("Geprüft werden die letzten 30 Tage.")
    # Korrektur-Runde 5: der Befund prüft die letzten 30 Tage — am 30.07.2025 liegt der 01.07. noch im Fenster (genannt),
    # der 11.06. davor nicht mehr; am 31.07. fällt auch der 01.07. heraus (kein Befund).
    with uhr(date(2025, 7, 30)):
        (spaeter,) = await pruefe(SimpleNamespace(db=db), stub)
    assert spaeter.werte["tage"] == 1 and spaeter.werte["erster_tag"] == "2025-07-01"
    assert spaeter.werte["tage_je_betriebsart"] == {HEIZEN: 1, WARMWASSER: 1}
    with uhr(date(2025, 7, 31)):
        assert await pruefe(SimpleNamespace(db=db), stub) == []
    # Gegenprobe: «Leistung gesamt» trägt Tag 1 ganz.
    from sqlalchemy import update
    await db.execute(update(TagesEnergieProfil).where(TagesEnergieProfil.datum == d1, TagesEnergieProfil.stunde == 0)
                     .values(komponenten={f"waermepumpe_{i}": -1.0}))
    await db.execute(update(TagesEnergieProfil).where(TagesEnergieProfil.datum == d1, TagesEnergieProfil.stunde == 1)
                     .values(komponenten={f"waermepumpe_{i}": -0.0}))
    await db.commit()
    voll = (await lade_modus_split_tag(db, anlage.id, d1))[str(i)]
    assert voll.teilmenge_kwh(HEIZEN) == pytest.approx(4.0) and voll.abdeckung_h == 2
    # … und ohne Stunde ohne Leistung kein Befund.
    await db.execute(update(TagesEnergieProfil).where(TagesEnergieProfil.datum.in_([d2, d3]))
                     .values(komponenten={f"waermepumpe_{i}": -0.5}))
    await db.commit()
    with uhr(d3):
        assert await pruefe(SimpleNamespace(db=db), stub) == []


# ============================================================================
# Die Invariante — der eigentliche Schutz
# ============================================================================

def test_teilmengen_passen_erkennt_den_widerspruch():
    split = falte_modus_split_tag([
        ModusStunde(kwh=-6.0, modus=HEIZEN), ModusStunde(kwh=-6.0, modus=KUEHLEN),
    ])
    assert teilmengen_passen(split, 12.0) is True
    assert teilmengen_passen(split, 12.4) is True      # Rundungstoleranz
    assert teilmengen_passen(split, 10.0) is False     # Achse-2-Drift / Handpflege
    assert teilmengen_passen(split, None) is False     # kein Bezug ⇒ keine Teilmenge


# ============================================================================
# Die abgeleitete Wärme — nie aus einem Default
# ============================================================================

@pytest.mark.parametrize(("parameter", "erwartet"), [
    ({"effizienz_modus": "gesamt_jaz", "jaz": 3.5}, 3.5),
    ({"effizienz_modus": "scop", "scop_heizung": 4.5}, 4.5),
    ({"effizienz_modus": "getrennte_cops", "cop_heizung": 3.9}, 3.9),
    ({"jaz": 3.0}, 3.0),                       # Default-Modus ist gesamt_jaz
    ({}, None),                                # NICHTS gepflegt ⇒ keine Aussage
    ({"effizienz_modus": "gesamt_jaz"}, None),
    ({"effizienz_modus": "scop", "scop_heizung": 0}, None),   # 0 ist ungepflegt
    (None, None),
])
def test_die_heiz_effizienz_kommt_nur_aus_gepflegten_werten(parameter, erwartet):
    """Konzept §3.4: **nie aus einem Default.**

    `PARAM_WAERMEPUMPE_DEFAULTS` trägt `jaz: 3.5`. Wer die Defaults anwendet,
    erfindet für jede ungepflegte Wärmepumpe eine Wärmemenge — und damit eine
    Ersparnis, eine CO₂-Zahl und einen Kostenvergleich (die N-258-Klasse).
    """
    assert heiz_effizienz_gepflegt(parameter) == erwartet


def test_ohne_gepflegte_effizienz_gibt_es_keine_waerme_statt_einer_null():
    assert abgeleitete_heizwaerme_kwh(100.0, {}) is None
    assert abgeleitete_heizwaerme_kwh(100.0, {"jaz": 3.5}) == pytest.approx(350.0)
    assert abgeleitete_heizwaerme_kwh(None, {"jaz": 3.5}) is None


def test_der_defaultwert_wird_wirklich_nicht_gezogen():
    """Gegenprobe zum Satz oben — der Default existiert und ist 3,5."""
    from backend.core.investition_parameter import PARAM_WAERMEPUMPE_DEFAULTS

    assert PARAM_WAERMEPUMPE_DEFAULTS["jaz"] == 3.5
    assert heiz_effizienz_gepflegt({}) is None


# ============================================================================
# Die Key-Auflösung — die ID ist kein Präfix
# ============================================================================

def test_die_investitions_id_wird_exakt_getrennt():
    """`waermepumpe_1` und `waermepumpe_12` sind verschiedene Geräte."""
    je_inv = waermepumpe_kwh_je_investition({
        "waermepumpe_1": -2.0,
        "waermepumpe_12": -5.0,
        "waermepumpe_1_heizen": -1.0,     # Suffix-Key derselben Investition
        "waermepumpe_1_warmwasser": -0.5,
        "waermepumpe_gesamt": -99.0,      # keine ID ⇒ fällt heraus
        "pv_3": 4.0,
    })
    assert je_inv == {"1": pytest.approx(3.5), "12": pytest.approx(5.0)}


def test_beide_vorzeichen_welten_ergeben_betraege():
    """Leistungspfad negativ, Zählerpfad positiv — hier kommt beides als Betrag an."""
    assert waermepumpe_kwh_je_investition({"waermepumpe_7": -4.0}) == {"7": 4.0}
    assert waermepumpe_kwh_je_investition({"waermepumpe_7": 4.0}) == {"7": 4.0}


# ============================================================================
# Wächter 2 — die Teilmengen werden nirgends addiert (Konzept §9)
# ============================================================================

def test_teilmengen_werden_nirgends_addiert():
    """Baumweit: keine Stelle addiert eine Teilmenge zu einer Gesamtstrom-Größe.

    Die Teilmengen sind Ausweis, nie Summand (Konzept §3.1). Der Fehler, gegen
    den das gebaut ist, ist real und dokumentiert: bei der Wallbox ergab
    `ladung_kwh + ladung_pv_kwh` einmal 23,24 statt 14
    (`komponenten_beitraege.py`).

    ⚑ **Dieser Wächter war beim ersten Bau STUMM, und die Probe hat es gezeigt.**
    Sprengsatz F setzte `wp.strom_kwh + wp.modus_strom_heizen_kwh` in die
    Cockpit-Antwort — der Test blieb grün, weil er nur Additionen **zweier
    benannter Modus-Felder** suchte. Die reale Gefahr ist aber genau die andere:
    Teilmenge **plus Gesamtgröße**. Er sucht deshalb jetzt nach der Kombination
    aus einem Modus-Feld und einem Gesamtstrom-Bezeichner in derselben Addition.
    """
    felder = list(MODUS_STROM_FELD.values())
    #: Bezeichner, hinter denen der **Gesamt**strom steckt. Ein Modus-Feld in
    #: derselben Addition wie einer von ihnen ist immer eine Doppelzählung.
    gesamt_namen = [
        "stromverbrauch_kwh", "strom_kwh", "wp_strom", "gesamt_strom",
    ]
    #: Wo eine Addition legitim ist — mit Begründung, nicht als Freibrief.
    erlaubt = {
        # Die Faltung selbst: Σ über Stunden und Tage. Das IST die Bildung der
        # Teilmenge, nicht ihre Vermischung mit dem Gesamtwert.
        "core/berechnungen/modus_split.py",
        # Der Schreiber und der Checker summieren die zwei Teilmengen
        # ausdrücklich, um sie GEGEN den Gesamtwert zu prüfen (E-H-Invariante).
        "services/energie_profil/modus_split_schreiben.py",
        "services/daten_checker/monatsdaten.py",
        # Der P10-Akkumulator (`services/monats_fakten/`, seit Vorlage 10 am 19.09.2026
        # ein Paket) addiert Monatswerte derselben Größe über Geräte — der Scan
        # trifft dort keine Zeile (gemessen 19.09.2026 ohne Eintrag: grün), deshalb
        # steht hier bewusst KEIN Eintrag: eine Freistellung ohne Treffer wäre eine
        # Allowlist-Leiche, die eine künftige Stelle still freistellt.
        # Der per-Zeilen-Resolver liest sie nur (`_f(...)`).
        "core/berechnungen/imd_monatsaggregat.py",
    }
    treffer: list[str] = []
    for pfad in BACKEND.rglob("*.py"):
        rel = str(pfad.relative_to(BACKEND))
        if "tests/" in rel or pfad.name.startswith("test_") or rel in erlaubt:
            continue
        text = pfad.read_text(encoding="utf-8")
        if not any(f in text for f in felder):
            continue
        for nr, zeile in enumerate(text.splitlines(), 1):
            nackt = zeile.lstrip()
            if nackt.startswith("#") or nackt.startswith("*"):
                continue
            if "+" not in zeile:
                continue
            if not any(f in zeile for f in felder):
                continue
            # Ein Modus-Feld UND eine Gesamtgröße in derselben Addition.
            if any(g in zeile for g in gesamt_namen):
                treffer.append(f"{rel}:{nr}: {zeile.strip()}")
    assert treffer == [], (
        "Der Modus-Split ist eine TEILMENGE des Gesamtstroms und darf nie zu "
        "ihm addiert werden (Konzept §3.1 — die Wallbox-Doppelzählung):\n"
        + "\n".join(treffer)
    )


# ============================================================================
# Wächter 3 — keine JAZ/COP-Stelle rechnet mit abgeleiteter Wärme (§3.5)
# ============================================================================

#: Die sieben Stellen aus Konzept §3.5, die Wärme durch Strom **teilen**.
#: Jede muss die Herkunft auswerten — über `WpFakten.jaz_belastbar`,
#: `waerme_abgeleitet_kwh` oder direkt `heizwaerme_ist_abgeleitet`.
JAZ_STELLEN: tuple[tuple[str, str], ...] = (
    ("backend/api/routes/cockpit/uebersicht.py", "wp_waerme_abgeleitet"),
    ("backend/api/routes/cockpit/komponenten.py", "jaz_belastbar"),
    ("backend/api/routes/investitionen/dashboard_waermepumpe.py", "waerme_abgeleitet"),   # Vorlage 6: dashboards.py → dashboard_waermepumpe.py
    ("backend/services/pdf/builders/jahresbericht.py", "wp_waerme_abgeleitet"),
    ("backend/api/routes/ha_export/investition_sensoren.py", "waerme_abgeleitet"),   # Vorlage 8 (18.09.2026): ha_export.py → Paket ha_export/
)


@pytest.mark.parametrize(("datei", "marker"), JAZ_STELLEN)
def test_keine_jaz_stelle_rechnet_mit_abgeleiteter_waerme(datei, marker):
    """Konzept §3.5 — die eine Regel, die aus der Ableitung folgt.

    Sie trennt **teilen** von **multiplizieren**: Gaskosten, CO₂ und
    Alternativkosten dürfen die abgeleitete Wärme benutzen (mit Kennzeichnung),
    JAZ und COP nicht — dort käme exakt die gepflegte JAZ heraus, eine Zahl,
    die nichts misst und trotzdem wie eine Messung aussieht.
    """
    text = (BACKEND.parent / datei).read_text(encoding="utf-8")
    assert marker in text, (
        f"{datei} teilt Wärme durch Strom, wertet die Herkunft aber nicht aus. "
        f"Erwartet: {marker!r}. Ohne die Sperre zeigt eine Klimaanlage mit "
        f"gepflegter JAZ genau diese JAZ als „gemessen“ an (Konzept §3.5)."
    )


def test_die_jaz_sperre_haengt_am_wert_nicht_an_der_bauart():
    """Eine Luft-Wasser-WP ohne Wärmemengenzähler fällt unter dieselbe Regel.

    Das ist die K-0c-Linie: die Bewertbarkeit hängt an der **Pflege**, nicht an
    der Bauart. `heizwaerme_ist_abgeleitet` kennt `wp_art` deshalb gar nicht.
    """
    import inspect

    from backend.core.berechnungen import modus_split

    quelle = inspect.getsource(modus_split.heizwaerme_ist_abgeleitet)
    assert "wp_art" not in quelle and "luft_luft" not in quelle


def test_wpfakten_sperrt_die_jaz_sobald_ein_teil_abgeleitet_ist():
    from backend.services.monats_fakten import WpFakten

    gemessen = WpFakten(strom_kwh=100.0, waerme_kwh=350.0)
    assert gemessen.jaz_belastbar is True

    abgeleitet = WpFakten(strom_kwh=100.0, waerme_kwh=350.0, waerme_abgeleitet_kwh=350.0)
    assert abgeleitet.jaz_belastbar is False


def test_die_marke_wird_aus_der_provenance_gelesen():
    assert heizwaerme_ist_abgeleitet(
        {"verbrauch_daten.heizenergie_kwh": {"abgeleitet": "jaz_modus_split"}}
    ) is True
    assert heizwaerme_ist_abgeleitet(
        {"verbrauch_daten.heizenergie_kwh": {"abgeleitet": "kwp_anteil"}}
    ) is False
    assert heizwaerme_ist_abgeleitet({"verbrauch_daten.heizenergie_kwh": {}}) is False
    assert heizwaerme_ist_abgeleitet(None) is False


def test_die_regel_kennung_ist_importiert_statt_abgeschrieben():
    """Eine Umbenennung darf keine zwei Wahrheiten hinterlassen (Muster: P7/N-141)."""
    from backend.core.berechnungen.modus_split import REGEL_JAZ_MODUS_SPLIT
    from backend.services.provenance import ABGELEITET_JAZ_MODUS

    assert ABGELEITET_JAZ_MODUS is REGEL_JAZ_MODUS_SPLIT
    quelle = (BACKEND / "services" / "provenance.py").read_text(encoding="utf-8")
    assert "ABGELEITET_JAZ_MODUS = REGEL_JAZ_MODUS_SPLIT" in quelle


# ============================================================================
# Nicht-aufgeteilt und die Anzeige-Regeln
# ============================================================================

def test_nicht_aufgeteilt_wird_gerechnet_und_nie_gespeichert():
    """Konzept §3.1, Folge 2 — damit ist es immer vollständig."""
    from backend.services.monats_fakten import WpFakten

    wp = WpFakten(
        strom_kwh=1240.0,
        modus_strom_bezug_kwh=1240.0,   # ein Gerät, alles mit Split
        modus_strom_heizen_kwh=520.0,
        modus_strom_kuehlen_kwh=680.0,
        modus_abdeckung_h=700.0,
    )
    assert wp.modus_nicht_aufgeteilt_kwh == pytest.approx(40.0)
    assert wp.hat_modus_split is True
    # Der Rest ist kein gespeichertes Feld.
    assert "nicht_aufgeteilt" not in " ".join(MODUS_SPLIT_FELDER)


def test_nicht_aufgeteilt_wird_nie_negativ():
    from backend.services.monats_fakten import WpFakten

    wp = WpFakten(
        strom_kwh=10.0, modus_strom_bezug_kwh=10.0,
        modus_strom_heizen_kwh=8.0, modus_strom_kuehlen_kwh=5.0,
    )
    assert wp.modus_nicht_aufgeteilt_kwh == 0.0


def test_ohne_abdeckung_gibt_es_keine_aufteilung_statt_einer_null():
    """ADR-002/P4 — eine 0 hieße „hat nicht geheizt“. Das weiß eedc nicht."""
    from backend.services.monats_fakten import WpFakten

    assert WpFakten(strom_kwh=1000.0).hat_modus_split is False


# ============================================================================
# Lader und Schreibpfad gegen eine echte DB
# ============================================================================

async def _anlage_mit_klima(db, *, parameter: dict | None = None):
    """Anlage + eine Split-Klimaanlage. Gibt (anlage, investition) zurück."""
    from backend.models import Anlage, Investition

    anlage = Anlage(anlagenname="K2-S3", leistung_kwp=10.0,
                    installationsdatum=date(2025, 1, 1))
    db.add(anlage)
    await db.flush()
    inv = Investition(
        anlage_id=anlage.id, typ="waermepumpe", bezeichnung="Klima Wohnzimmer",
        anschaffungsdatum=date(2025, 1, 1), anschaffungskosten_gesamt=6000.0,
        parameter={"wp_art": "luft_luft", **(parameter or {})},
    )
    db.add(inv)
    await db.flush()
    await db.commit()
    return anlage, inv


async def _stunden_schreiben(db, anlage_id, inv_id, tag: date, muster, *, tages_kwh=None):
    """Schreibt Stundenzeilen (Modus + Menge) und optional die Tages-Zählersumme."""
    from backend.models.tages_energie_profil import (
        TagesEnergieProfil, TagesZusammenfassung,
    )

    for stunde, (modus, kwh) in enumerate(muster):
        db.add(TagesEnergieProfil(
            anlage_id=anlage_id, datum=tag, stunde=stunde,
            # ⚠ negativ — der Leistungspfad führt Verbraucher als Senke.
            komponenten={f"waermepumpe_{inv_id}": -kwh} if kwh is not None else None,
            betriebsmodus_je_wp={str(inv_id): modus} if modus else None,
        ))
    if tages_kwh is not None:
        db.add(TagesZusammenfassung(
            anlage_id=anlage_id, datum=tag,
            komponenten_kwh={f"waermepumpe_{inv_id}": tages_kwh},
        ))
    await db.commit()


async def _imd(db, inv_id, jahr, monat, daten: dict):
    from backend.models.investition import InvestitionMonatsdaten

    imd = InvestitionMonatsdaten(
        investition_id=inv_id, jahr=jahr, monat=monat,
        verbrauch_daten=dict(daten), source_provenance={},
    )
    db.add(imd)
    await db.commit()
    return imd


async def test_lader_faltet_die_stundenzeilen_je_monat(db):
    from backend.services.energie_profil import lade_modus_split_monat

    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10), [
        (HEIZEN, 1.0), (HEIZEN, 1.0), (KUEHLEN, 2.0), (None, 5.0),
    ])
    splits = await lade_modus_split_monat(db, anlage.id, 2025, 6)
    split = splits[str(inv.id)]
    assert split.teilmenge_kwh(HEIZEN) == pytest.approx(2.0)
    assert split.teilmenge_kwh(KUEHLEN) == pytest.approx(2.0)
    assert split.abdeckung_h == 3.0


async def test_lader_normiert_auf_die_tages_zaehlersumme(db):
    """Der Zählerpfad kennt die Menge, der Leistungspfad die Form (E-H)."""
    from backend.services.energie_profil import lade_modus_split_monat

    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(
        db, anlage.id, inv.id, date(2025, 6, 10),
        [(HEIZEN, 1.0), (KUEHLEN, 3.0)],
        tages_kwh=8.0,      # Zähler sagt doppelt so viel wie die Leistungs-Σ
    )
    split = (await lade_modus_split_monat(db, anlage.id, 2025, 6))[str(inv.id)]
    assert split.aufgeteilt_kwh == pytest.approx(8.0)
    assert split.teilmenge_kwh(HEIZEN) == pytest.approx(2.0)


async def test_lader_meldet_geraete_ohne_signal_gar_nicht(db):
    """P4: Abwesenheit heißt „keine Aussage“, nicht „null“."""
    from backend.services.energie_profil import lade_modus_split_monat

    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(None, 2.0), (None, 3.0)])
    assert await lade_modus_split_monat(db, anlage.id, 2025, 6) == {}


async def test_schreiber_legt_die_drei_felder_an(db):
    from backend.services.energie_profil.modus_split_schreiben import (
        schreibe_modus_split_monat,
    )

    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10), [
        (HEIZEN, 2.0), (KUEHLEN, 3.0), (AUS, 0.1),
    ])
    imd = await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 10.0})

    ergebnis = await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    await db.refresh(imd)

    assert ergebnis.geschrieben == 1
    assert imd.verbrauch_daten[MODUS_STROM_FELD[HEIZEN]] == pytest.approx(2.0)
    assert imd.verbrauch_daten[MODUS_STROM_FELD[KUEHLEN]] == pytest.approx(3.0)
    assert imd.verbrauch_daten[MODUS_ABDECKUNG_FELD] == pytest.approx(3.0)
    # Der Gesamtwert bleibt unangetastet — er ist die einzige Bilanzgröße.
    assert imd.verbrauch_daten["stromverbrauch_kwh"] == 10.0


async def test_schreiber_ruehrt_strom_heizen_kwh_nicht_an(db):
    """N-281: das Feld der getrennten Strommessung bleibt unberührt (E-G)."""
    from backend.services.energie_profil.modus_split_schreiben import (
        schreibe_modus_split_monat,
    )

    anlage, inv = await _anlage_mit_klima(db, parameter={"getrennte_strommessung": True})
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 2.0), (KUEHLEN, 1.0)])
    imd = await _imd(db, inv.id, 2025, 6, {
        "strom_heizen_kwh": 7.0, "strom_warmwasser_kwh": 3.0,
    })
    await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    await db.refresh(imd)

    assert imd.verbrauch_daten["strom_heizen_kwh"] == 7.0
    assert imd.verbrauch_daten["strom_warmwasser_kwh"] == 3.0
    assert imd.verbrauch_daten[MODUS_STROM_FELD[HEIZEN]] == pytest.approx(2.0)


async def test_schreiber_verwirft_den_widerspruch_statt_zu_kappen(db):
    """E-H: Σ Teilmengen > Gesamt ⇒ gar nichts schreiben, und Altes wegräumen."""
    from backend.services.energie_profil.modus_split_schreiben import (
        schreibe_modus_split_monat,
    )

    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 6.0), (KUEHLEN, 6.0)])
    # Ein zu kleiner Gesamtwert (von Hand gepflegt) plus ein alter Split.
    imd = await _imd(db, inv.id, 2025, 6, {
        "stromverbrauch_kwh": 5.0,
        MODUS_STROM_FELD[HEIZEN]: 3.0,
        MODUS_ABDECKUNG_FELD: 2.0,
    })
    ergebnis = await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    await db.refresh(imd)

    assert ergebnis.geschrieben == 0
    assert ergebnis.widerspruch == [inv.id]
    # Kein gekappter Wert und auch kein Rest von früher.
    for feld in MODUS_SPLIT_FELDER:
        assert feld not in imd.verbrauch_daten
    assert imd.verbrauch_daten["stromverbrauch_kwh"] == 5.0


async def test_die_waerme_wird_nur_mit_gepflegter_jaz_abgeleitet(db):
    from backend.services.energie_profil.modus_split_schreiben import (
        schreibe_modus_split_monat,
    )

    anlage, inv = await _anlage_mit_klima(db, parameter={"jaz": 3.5})
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 10.0)])
    imd = await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 20.0})

    ergebnis = await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    await db.refresh(imd)

    assert ergebnis.waerme_abgeleitet == 1
    assert imd.verbrauch_daten["heizenergie_kwh"] == pytest.approx(35.0)
    assert heizwaerme_ist_abgeleitet(imd.source_provenance) is True


async def test_ohne_jaz_entsteht_keine_waerme_statt_einer_null(db):
    from backend.services.energie_profil.modus_split_schreiben import (
        schreibe_modus_split_monat,
    )

    anlage, inv = await _anlage_mit_klima(db)          # keine JAZ gepflegt
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 10.0)])
    imd = await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 20.0})
    await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    await db.refresh(imd)

    assert "heizenergie_kwh" not in imd.verbrauch_daten


async def test_gemessen_schlaegt_abgeleitet(db):
    """Wächter 4 — und zwar **durch die Quellen-Hierarchie**, nicht durch ein `if`.

    `auto:monatsabschluss` ist AUTO_AGGREGATION (3), eine Handeingabe ist
    MANUAL (1). Der Provenance-Helfer weist den abgeleiteten Wert deshalb ab —
    im Schreibpfad steht dafür bewusst keine Sonderregel (Konzept §3.4,
    Präzedenz ADR-002/P7 bei der PV).
    """
    from backend.services.energie_profil.modus_split_schreiben import (
        schreibe_modus_split_monat,
    )
    from backend.services.provenance import write_json_subkey_with_provenance

    anlage, inv = await _anlage_mit_klima(db, parameter={"jaz": 3.5})
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 10.0)])
    imd = await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 20.0})
    # Ein Wärmemengenzähler-Wert, von Hand gepflegt.
    await write_json_subkey_with_provenance(
        db, imd, "verbrauch_daten", "heizenergie_kwh", 42.0,
        source="manual:form", writer="test",
    )
    await db.commit()

    ergebnis = await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    await db.refresh(imd)

    assert imd.verbrauch_daten["heizenergie_kwh"] == 42.0, (
        "Eine gemessene Heizwärme darf von der Ableitung nicht überschrieben werden."
    )
    assert ergebnis.waerme_abgeleitet == 0
    assert heizwaerme_ist_abgeleitet(imd.source_provenance) is False
    # Die Aufteilung selbst entsteht trotzdem — sie hat keinen Konkurrenten.
    assert imd.verbrauch_daten[MODUS_STROM_FELD[HEIZEN]] == pytest.approx(10.0)


async def test_der_schreiber_ist_idempotent(db):
    from backend.services.energie_profil.modus_split_schreiben import (
        schreibe_modus_split_monat,
    )

    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 2.0), (KUEHLEN, 3.0)])
    imd = await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 10.0})

    await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    erste = dict(imd.verbrauch_daten)
    await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    await db.refresh(imd)
    assert imd.verbrauch_daten == erste


async def test_lader_nimmt_stunden_ohne_signal_in_den_normierungs_nenner(db):
    """Der Fund aus der Instanz-Messung — und der Grund für die Zwei-Schritt-Query.

    Der erste Entwurf filterte in SQL auf `betriebsmodus_je_wp IS NOT NULL`.
    Damit fehlten die Standby-Stunden **auch im Nenner** der Normierung, und
    die erfassten Stunden wurden auf die volle Tagesmenge hochgerechnet:
    `Σ Teilmengen` traf exakt den Gesamtwert, „nicht aufgeteilt“ wurde 0.

    Genau das schließt Entscheid E-H aus — hier ist die Probe dafür.
    """
    from backend.services.energie_profil import lade_modus_split_monat

    anlage, inv = await _anlage_mit_klima(db)
    # 3 kWh beobachtet (Heizen), 1 kWh unbeobachtet. Zähler sagt 8 kWh.
    await _stunden_schreiben(
        db, anlage.id, inv.id, date(2025, 6, 10),
        [(HEIZEN, 3.0), (None, 1.0)],
        tages_kwh=8.0,
    )
    split = (await lade_modus_split_monat(db, anlage.id, 2025, 6))[str(inv.id)]

    # Nenner = 4 kWh (beide Stunden), Faktor 2 ⇒ Heizen 6 kWh.
    assert split.teilmenge_kwh(HEIZEN) == pytest.approx(6.0)
    # 2 kWh bleiben „nicht aufgeteilt“ — nicht 0.
    assert 8.0 - split.aufgeteilt_kwh == pytest.approx(2.0)
    assert split.abdeckung_h == 1.0


# ============================================================================
# E-B — die Kühlhälfte kostet, sie spart nicht
# ============================================================================

def test_kuehlstrom_geht_nicht_in_den_ersparnis_vergleich():
    """Entscheid E-B — und der Fund, der ihn an einer Instanz sichtbar machte.

    Gemessen (Klimaanlage, Juni, Gas ersetzt): 26,4 kWh Heizen · 158,4 kWh
    Kühlen · 92,4 kWh abgeleitete Wärme. Vor diesem Bau stand dort eine
    **Ersparnis von −45,04 €** und **−52 kg CO₂** — die Formel stellte die
    Stromkosten des *Kühlens* gegen die vermiedenen Gaskosten des *Heizens*.

    Das ist kein Rechenfehler, sondern ein Kategorienfehler: Kühlen ersetzt
    keine Heizung. Ohne die Klimaanlage gäbe es schlicht keine Kühlung.
    """
    from backend.services.wp_wirtschaftlichkeit import berechne_wp_ersparnis

    gemeinsam = dict(
        wp_waerme_kwh=92.4,
        wp_strom_kwh=191.2,
        wp_strompreis_cent=30.0,
        wp_parameter={"alter_energietraeger": "gas", "alter_preis_cent_kwh": 12},
    )
    ohne_split = berechne_wp_ersparnis(**gemeinsam)
    mit_split = berechne_wp_ersparnis(**gemeinsam, strom_kuehlen_kwh=158.4)

    # Die Stromkosten sind in beiden Fällen dieselben — sie fallen ja an.
    assert mit_split.wp_kosten_euro == pytest.approx(ohne_split.wp_kosten_euro)
    # Der Kühlanteil wird eigens ausgewiesen.
    assert mit_split.kuehl_kosten_euro == pytest.approx(158.4 * 0.30)
    # Und er hebt die Ersparnis aus dem Negativen.
    assert ohne_split.ersparnis_euro < 0
    assert mit_split.ersparnis_euro > 0
    assert mit_split.ersparnis_euro == pytest.approx(
        ohne_split.ersparnis_euro + 158.4 * 0.30
    )


def test_ohne_split_bleibt_die_ersparnis_unveraendert():
    """Kein Modus erfasst ⇒ Verhalten wie vor #263 K-2 (Default 0.0)."""
    from backend.services.wp_wirtschaftlichkeit import berechne_wp_ersparnis

    args = dict(
        wp_waerme_kwh=17500.0, wp_strom_kwh=4375.0, wp_strompreis_cent=30.0,
        wp_parameter={"alter_energietraeger": "gas", "alter_preis_cent_kwh": 12},
    )
    assert berechne_wp_ersparnis(**args).ersparnis_euro == pytest.approx(
        berechne_wp_ersparnis(**args, strom_kuehlen_kwh=0.0).ersparnis_euro
    )


def test_der_kuehlanteil_kann_den_gesamtstrom_nicht_uebersteigen():
    """Zusicherung für Aufrufer, die ihre Zahlen aus einer anderen Quelle ziehen."""
    from backend.services.wp_wirtschaftlichkeit import berechne_wp_ersparnis

    r = berechne_wp_ersparnis(
        wp_waerme_kwh=100.0, wp_strom_kwh=50.0, wp_strompreis_cent=30.0,
        wp_parameter={"alter_energietraeger": "gas"},
        strom_kuehlen_kwh=9999.0,
    )
    assert r.kuehl_kosten_euro == pytest.approx(50.0 * 0.30)
    r2 = berechne_wp_ersparnis(
        wp_waerme_kwh=100.0, wp_strom_kwh=50.0, wp_strompreis_cent=30.0,
        wp_parameter={"alter_energietraeger": "gas"}, strom_kuehlen_kwh=-5.0,
    )
    assert r2.kuehl_kosten_euro == 0.0


def test_kuehlstrom_geht_nicht_in_die_co2_ersparnis():
    """Dieselbe E-B-Regel für CO₂ — an der Instanz mit −52 kg gemessen.

    Die vermiedene Emission ist „Gas, das nicht verbrannt wurde, minus Strom,
    der dafür geflossen ist". Kühlstrom hat auf der Gas-Seite kein Gegenstück;
    er erzeugt seine eigene Emission, die über den Eigenverbrauch/Netzbezug in
    die Anlagenbilanz eingeht — aber nicht als schlechtere **Heiz**bilanz.
    """
    from backend.core.calculations import co2_wp_ersparnis_kg

    ohne = co2_wp_ersparnis_kg(92.4, 191.2, "gas")
    mit = co2_wp_ersparnis_kg(92.4, 191.2, "gas", strom_kuehlen_kwh=158.4)
    assert ohne < 0
    assert mit > 0
    # Nur der Heizstrom (191,2 − 158,4 = 32,8 kWh) wird gegengerechnet.
    assert mit == pytest.approx(co2_wp_ersparnis_kg(92.4, 32.8, "gas"))


def test_ohne_split_bleibt_die_co2_ersparnis_unveraendert():
    from backend.core.calculations import co2_wp_ersparnis_kg

    assert co2_wp_ersparnis_kg(17500.0, 4375.0, "gas") == pytest.approx(
        co2_wp_ersparnis_kg(17500.0, 4375.0, "gas", strom_kuehlen_kwh=0.0)
    )


def test_nicht_aufgeteilt_bezieht_sich_nur_auf_geraete_mit_split():
    """Zweiter Fund aus der Instanz-Messung — der anlagenweite Bezug.

    Gemessen an einer Anlage mit **zwei** Wärmepumpen: einer Klimaanlage mit
    Modus-Split (191,2 kWh) und einer Luft-Wasser-WP **ohne** Modus-Sensor
    (90 kWh). `Gesamt − Σ Teilmengen` ergab „nicht aufgeteilt 96,4 kWh" — 90
    davon gehörten dem anderen Gerät, das gar keine Aufteilung hat.

    `Gesamt − Σ` ist nur **je Gerät** richtig. Anlagenweit braucht es den
    Strom der Geräte mit Split als Bezug.
    """
    from backend.services.monats_fakten import WpFakten

    wp = WpFakten(
        strom_kwh=281.2,                 # beide Geräte
        modus_strom_bezug_kwh=191.2,     # nur die Klimaanlage
        modus_strom_heizen_kwh=26.4,
        modus_strom_kuehlen_kwh=158.4,
        modus_abdeckung_h=440.0,
    )
    assert wp.modus_nicht_aufgeteilt_kwh == pytest.approx(6.4)


def test_der_bezug_entsteht_nur_bei_erfasster_abdeckung():
    """Ein Monat ohne Modus-Spur trägt nichts zum Bezug bei."""
    from backend.core.berechnungen import imd_typ_beitrag

    class _Inv:
        typ = "waermepumpe"
        parameter: dict = {}

    mit = imd_typ_beitrag(_Inv(), {
        "stromverbrauch_kwh": 100.0,
        MODUS_STROM_FELD[HEIZEN]: 40.0,
        MODUS_ABDECKUNG_FELD: 700.0,
    })
    assert mit.wp_modus_strom_bezug == pytest.approx(100.0)

    ohne = imd_typ_beitrag(_Inv(), {"stromverbrauch_kwh": 100.0})
    assert ohne.wp_modus_strom_bezug == 0.0


# ═══════════════════════════════════════════════════════════════════════════
# F-52 — der Lesepfad für Monate ohne Abschluss (#263, kingcap1)
#
# Der Bestand deckte den Schreibpfad vollständig ab und war deshalb grün,
# während der *laufende* Monat in allen vier Sichten nichts zeigte: die drei
# Felder stehen nur in der IMD-Zeile, und dorthin schreibt allein der von Hand
# gestartete Monatsabschluss. Genau die Lücke, die ein Prüfer nicht sieht, der
# nur das prüft, was gebaut wurde.
# ═══════════════════════════════════════════════════════════════════════════


async def _fakt_wp(db, anlage_id, jahr, monat):
    """Die WP-Fakten EINES Monats aus der Monats-Fakten-Schicht (P10-SoT)."""
    from backend.services.monats_fakten import lade_monats_fakten

    fakten = await lade_monats_fakten(
        db, anlage_id, von=(jahr, monat), bis=(jahr, monat)
    )
    return fakten[0].wp if fakten else None


async def test_f52_laufender_monat_zeigt_den_split_ohne_abschluss(db):
    """Der Kern: ohne IMD-Zeile trägt die Tagesebene die Aufteilung."""
    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10), [
        (HEIZEN, 2.0), (KUEHLEN, 3.0), (AUS, 1.0),
    ])
    # Bewusst KEINE `_imd(...)` — das ist der reale Zustand des laufenden
    # Monats (IMD-Zeilen entstehen erst durch Abschluss, Import oder Pflege).
    wp = await _fakt_wp(db, anlage.id, 2025, 6)

    assert wp is not None and wp.hat_modus_split
    assert wp.modus_strom_heizen_kwh == pytest.approx(2.0)
    assert wp.modus_strom_kuehlen_kwh == pytest.approx(3.0)
    assert wp.modus_abdeckung_h == pytest.approx(3.0)
    # Der Bezug kommt aus der Tagesebene ⇒ die „Aus"-Stunde erscheint als
    # nicht aufgeteilt, statt still zu verschwinden.
    assert wp.modus_nicht_aufgeteilt_kwh == pytest.approx(1.0)


async def test_f52_gespeicherter_split_schlaegt_den_gerechneten(db):
    """P8-Reihenfolge: wo ein Abschluss lief, gilt SEIN Ergebnis."""
    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 2.0), (KUEHLEN, 3.0)])
    await _imd(db, inv.id, 2025, 6, {
        "stromverbrauch_kwh": 10.0,
        MODUS_STROM_FELD[HEIZEN]: 1.1,
        MODUS_STROM_FELD[KUEHLEN]: 2.2,
        MODUS_ABDECKUNG_FELD: 3.3,
    })
    wp = await _fakt_wp(db, anlage.id, 2025, 6)

    assert wp.modus_strom_heizen_kwh == pytest.approx(1.1)
    assert wp.modus_strom_kuehlen_kwh == pytest.approx(2.2)
    assert wp.modus_abdeckung_h == pytest.approx(3.3)


async def test_f52_invariante_gilt_auch_im_lesepfad(db):
    """Σ Teilmengen > gepflegter Gesamtwert ⇒ GAR KEINE Aufteilung.

    Ohne diese Prüfung käme ein beim Abschluss **verworfener** Split über den
    Lesepfad zurück — `_entferne_split` hinterlässt keine Spur, an der man ihn
    erkennen könnte.
    """
    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 20.0), (KUEHLEN, 14.0)])
    await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 5.0})
    wp = await _fakt_wp(db, anlage.id, 2025, 6)

    assert not wp.hat_modus_split
    assert wp.modus_strom_heizen_kwh == 0.0
    assert wp.modus_abdeckung_h == 0.0


async def test_f52_gepflegter_monatswert_ist_der_bezug(db):
    """Gibt es einen gepflegten Gesamtwert, trägt ER die Zeile „nicht aufgeteilt"."""
    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 2.0), (KUEHLEN, 3.0)])
    await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 12.0})
    wp = await _fakt_wp(db, anlage.id, 2025, 6)

    assert wp.modus_strom_heizen_kwh == pytest.approx(2.0)
    # 12,0 gepflegt − 5,0 aufgeteilt; NICHT 0,0 (das wäre der Tagesebenen-Bezug).
    assert wp.modus_nicht_aufgeteilt_kwh == pytest.approx(7.0)


async def test_f52_stillgelegtes_geraet_bekommt_keine_aufteilung(db):
    """Dieselben drei Achsen wie im Schreibpfad (#153/#155/#236/#308)."""
    anlage, inv = await _anlage_mit_klima(db)
    inv.stilllegungsdatum = date(2025, 5, 31)
    db.add(inv)
    await db.commit()
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 2.0), (KUEHLEN, 3.0)])
    wp = await _fakt_wp(db, anlage.id, 2025, 6)

    assert wp is None or not wp.hat_modus_split


async def test_f52_anlage_ohne_modus_spur_bleibt_unveraendert(db):
    """Wer keinen Modus zugeordnet hat, sieht nichts Neues — und zahlt nichts."""
    anlage, inv = await _anlage_mit_klima(db)
    await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 10.0})
    wp = await _fakt_wp(db, anlage.id, 2025, 6)

    assert not wp.hat_modus_split
    assert wp.strom_kwh == pytest.approx(10.0)


async def test_f52_bezug_wird_mit_normiert(db):
    """Der Bezug folgt der Normierung — sonst wäre „nicht aufgeteilt“ die
    Differenz zweier verschieden skalierter Größen."""
    from backend.core.berechnungen import falte_modus_split_tag, ModusStunde

    split = falte_modus_split_tag(
        [ModusStunde(kwh=1.0, modus=HEIZEN), ModusStunde(kwh=3.0, modus=None)],
        tages_kwh=8.0,     # Zähler = doppelte Leistungs-Σ
    )
    assert split.teilmenge_kwh(HEIZEN) == pytest.approx(2.0)
    assert split.bezug_kwh == pytest.approx(8.0)
    # Ohne Zählerspur gilt die Roh-Summe, inkl. der Stunde ohne Signal.
    roh = falte_modus_split_tag(
        [ModusStunde(kwh=1.0, modus=HEIZEN), ModusStunde(kwh=3.0, modus=None)]
    )
    assert roh.bezug_kwh == pytest.approx(4.0)


async def _modus_sensoren(db, inv):
    """Die zwei HA-Sensoren des Modus-Splits, nach `key` aufgeschlüsselt."""
    from backend.api.routes.ha_export import calculate_investition_sensors

    sensors = await calculate_investition_sensors(db, inv, None)
    return {
        s.definition.key: s.value
        for s in sensors
        if s.definition.key in ("wp_strom_heizen_modus_kwh", "wp_strom_kuehlen_modus_kwh")
    }


async def test_f52_ha_sensoren_tragen_den_monat_ohne_abschluss(db):
    """Die **vierte** Sicht — sie faltet je Investition und geht nicht über die
    Monats-Fakten (P10-Restschuld von `ha_export.py`).

    Ohne eigenen Anschluss blieben genau diese zwei Sensoren stumm, während
    Hub und Cockpit die Aufteilung schon zeigen: zwei Zahlen für dieselbe
    Größe. Deshalb steht die Regel im gemeinsamen Lader und nicht zweimal.
    """
    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10), [
        (HEIZEN, 2.0), (KUEHLEN, 3.0), (AUS, 1.0),
    ])
    werte = await _modus_sensoren(db, inv)

    assert werte.get("wp_strom_heizen_modus_kwh") == pytest.approx(2.0)
    assert werte.get("wp_strom_kuehlen_modus_kwh") == pytest.approx(3.0)


async def test_f52_ha_sensoren_zaehlen_einen_abschluss_nicht_doppelt(db):
    """Gespeichert schlägt gerechnet — sonst stünde der Monat zweimal drin."""
    anlage, inv = await _anlage_mit_klima(db)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10),
                             [(HEIZEN, 2.0), (KUEHLEN, 3.0)])
    await _imd(db, inv.id, 2025, 6, {
        "stromverbrauch_kwh": 10.0,
        MODUS_STROM_FELD[HEIZEN]: 2.0,
        MODUS_STROM_FELD[KUEHLEN]: 3.0,
        MODUS_ABDECKUNG_FELD: 2.0,
    })
    werte = await _modus_sensoren(db, inv)

    # Genau einmal 2,0 / 3,0 — nicht 4,0 / 6,0.
    assert werte.get("wp_strom_heizen_modus_kwh") == pytest.approx(2.0)
    assert werte.get("wp_strom_kuehlen_modus_kwh") == pytest.approx(3.0)


async def test_f52_ha_sensoren_bleiben_ohne_modus_stumm(db):
    """Ohne erfasste Stunde kein Sensorwert — eine 0 lebt in HA-Statistik weiter."""
    anlage, inv = await _anlage_mit_klima(db)
    await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 10.0})
    werte = await _modus_sensoren(db, inv)

    assert werte.get("wp_strom_heizen_modus_kwh") is None
    assert werte.get("wp_strom_kuehlen_modus_kwh") is None


# ═══════════════════════════════════════════════════════════════════════════
# N-845 — «Der Zähler ersetzt seine Betriebsart, die Ableitung bleibt» an der
# Monatszeile: G1 (Nachtrag beim Lesen neben einem Zähler) und der Abschluss
# (Split auch neben Zählern, Heizwärme nur ohne Heizen-Zähler). Dieselbe Welt
# (`_anlage_mit_klima`, Luft-Wasser per `parameter`), eine Welt je Test.
# ═══════════════════════════════════════════════════════════════════════════

_LW_JAZ = {"wp_art": "luft_wasser", "jaz": 3.0}


async def test_n845_g1_zeile_nur_mit_zaehler_bekommt_die_ableitung_beim_lesen(db):
    """G1: eine Monatszeile nur mit «Strom Kühlbetrieb» 2,0 (Strom 30) trägt keine gespeicherte Aufteilung — Monats-Fakten
    und HA-Sensoren tragen den Split der Stundenzeilen nach, nach der Regel: Heizen 10 und Warmwasser 5 aus dem Modus,
    Kühlen = Zähler 2 (nie dazu die abgeleiteten 3), Rest 30 − 17 = 13. Die gespeicherte Zeile bleibt Wort für Wort.
    Gegenprobe im selben Test: eine gespeicherte Aufteilung daneben (Heizen 4, Abdeckung 1 h) gilt — kein Nachtrag."""
    anlage, inv = await _anlage_mit_klima(db, parameter=_LW_JAZ)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10), [
        (HEIZEN, 10.0), (WARMWASSER, 5.0), (KUEHLEN, 3.0), (None, 2.0),
    ])
    gespeichert = {"stromverbrauch_kwh": 30.0, BETRIEBSART_STROM_FELD[KUEHLEN]: 2.0}
    imd = await _imd(db, inv.id, 2025, 6, gespeichert)
    wp = await _fakt_wp(db, anlage.id, 2025, 6)
    assert (wp.modus_strom_heizen_kwh, wp.modus_strom_warmwasser_kwh, wp.modus_strom_kuehlen_kwh) == (
        pytest.approx(10.0), pytest.approx(5.0), pytest.approx(2.0))
    assert wp.modus_nicht_aufgeteilt_kwh == pytest.approx(13.0)
    assert wp.modus_gemessen is True and wp.modus_abdeckung_h == pytest.approx(3.0)
    werte = await _modus_sensoren(db, inv)
    assert werte.get("wp_strom_heizen_modus_kwh") == pytest.approx(10.0)
    assert werte.get("wp_strom_kuehlen_modus_kwh") == pytest.approx(2.0)
    await db.refresh(imd)
    assert imd.verbrauch_daten == gespeichert, "kein gespeicherter Wert ändert sich"
    # N-845 Schnitt 2: der Nachtrag ist aus dem Betriebsmodus — Monats-Fakten nennen Heizen und Warmwasser «abgeleitet»,
    # Kühlen «gemessen». Über zwei Monate (Mai: Zeile nur mit «Strom Heizbetrieb» 5, ohne Stundenwerte) ist Heizen in
    # den HA-Sensoren «teils gemessen, teils abgeleitet»: Mai aus dem Zähler, Juni aus dem Nachtrag.
    assert wp.modus_herkunft == {"heizen": "abgeleitet", "warmwasser": "abgeleitet", "kuehlen": "gemessen"}
    await _imd(db, inv.id, 2025, 5, {"stromverbrauch_kwh": 20.0, BETRIEBSART_STROM_FELD[HEIZEN]: 5.0})
    from backend.api.routes.ha_export import calculate_investition_sensors
    attr = {s.definition.key: s.zusatz_attribute.get("herkunft") for s in await calculate_investition_sensors(db, inv, None)}
    assert attr["wp_strom_heizen_modus_kwh"] == "teils gemessen, teils abgeleitet"
    assert attr["wp_strom_kuehlen_modus_kwh"] == "gemessen"
    # Gegenprobe: gespeichert schlägt gerechnet, auch neben einem Zähler.
    from backend.services.provenance import write_json_subkey_with_provenance
    for feld, wert in ((MODUS_STROM_FELD[HEIZEN], 4.0), (MODUS_ABDECKUNG_FELD, 1.0)):
        await write_json_subkey_with_provenance(db, imd, "verbrauch_daten", feld, wert, source="manual:form", writer="test")
    await db.commit()
    wp = await _fakt_wp(db, anlage.id, 2025, 6)
    assert (wp.modus_strom_heizen_kwh, wp.modus_strom_warmwasser_kwh, wp.modus_strom_kuehlen_kwh) == (
        pytest.approx(4.0), 0.0, pytest.approx(2.0))


async def test_n845_abschluss_schreibt_den_split_neben_zaehlern_und_die_waerme_nur_ohne_heizen_zaehler(db):
    """Punkt 5: der Abschluss schreibt den Split auch neben einem Kühl-Zähler (auf dem ganzen Strom, Heizen 10) und leitet
    die Heizwärme daraus ab (10 × JAZ 3 = 30). Mit Heizen-Zähler (8 kWh) schreibt er den Split weiter, leitet aber keine
    Heizwärme ab — der abgeleitete Heizstrom wird dort nicht gezeigt. Der gelesene Monat: Heizen = Zähler 8."""
    from backend.services.energie_profil.modus_split_schreiben import schreibe_modus_split_monat

    anlage, inv = await _anlage_mit_klima(db, parameter=_LW_JAZ)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10), [(HEIZEN, 10.0), (None, 5.0)])
    imd = await _imd(db, inv.id, 2025, 6, {"stromverbrauch_kwh": 15.0, BETRIEBSART_STROM_FELD[KUEHLEN]: 0.0})
    erg = await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
    await db.commit()
    await db.refresh(imd)
    assert erg.geschrieben == 1 and erg.waerme_abgeleitet == 1
    assert imd.verbrauch_daten[MODUS_STROM_FELD[HEIZEN]] == pytest.approx(10.0)
    assert imd.verbrauch_daten["heizenergie_kwh"] == pytest.approx(30.0)
    assert imd.verbrauch_daten[BETRIEBSART_STROM_FELD[KUEHLEN]] == 0.0

    anlage2, inv2 = await _anlage_mit_klima(db, parameter=_LW_JAZ)
    await _stunden_schreiben(db, anlage2.id, inv2.id, date(2025, 6, 10), [(HEIZEN, 10.0), (None, 5.0)])
    imd2 = await _imd(db, inv2.id, 2025, 6, {"stromverbrauch_kwh": 15.0, BETRIEBSART_STROM_FELD[HEIZEN]: 8.0})
    erg2 = await schreibe_modus_split_monat(db, anlage2.id, 2025, 6)
    await db.commit()
    await db.refresh(imd2)
    assert erg2.geschrieben == 1 and erg2.waerme_abgeleitet == 0
    assert "heizenergie_kwh" not in imd2.verbrauch_daten
    wp = await _fakt_wp(db, anlage2.id, 2025, 6)
    assert wp.modus_strom_heizen_kwh == pytest.approx(8.0)


async def test_n846_b4_gedeckter_monat_neben_zaehler_zeigt_und_speichert_wie_seine_tage(db):
    """N-846 Teil B (B4, «der Abschluss speichert, was er zeigt»): ein vergangener Monat, dessen WP-Gruppe die Kanäle
    decken, ein Gerät ohne abgeleiteten Kanal, nur der Kühl-Zähler 2,0 in der Kanal-Zeile (Strom 30). Stundenzeilen Heizen
    10 / Warmwasser 5 / Kühlen 3.
    (1) *Cockpit → Monat* (``zeilen_mit_split_der_stundenzeilen``): die Zeile bekommt den Split der Stundenzeilen — bis
        N-846 galt sie als «gespeichert» (Zähler ⇒ 0/0); Gegenprobe: eine Zeile mit gespeicherter Abdeckung bleibt, wie sie ist.
    (2) Monats-Fakten (``_falte_wp_kanal``): die Zeile nur mit Zähler ist nicht «gespeichert» und geht in den G1-Nachtrag;
        Gegenprobe: eine Kanal-Zeile mit Abdeckung ist gespeichert.
    (3) «Speichern & abschließen» (``schreibe_modus_split_monat``): speichert neben dem Zähler den Split der
        Stundenzeilen (Heizen 10, Warmwasser 5, Abdeckung 3) — bis N-846 nichts; Gegenprobe: hat das Gerät einen
        abgeleiteten Kanal, gilt (wie bisher) nur der Kanal."""
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch

    from backend.services.energie_profil.modus_split_monat import zeilen_mit_split_der_stundenzeilen
    from backend.services.energie_profil.modus_split_schreiben import schreibe_modus_split_monat
    from backend.services.monats_fakten.laden import _falte_wp_kanal

    anlage, inv = await _anlage_mit_klima(db, parameter=_LW_JAZ)
    await _stunden_schreiben(db, anlage.id, inv.id, date(2025, 6, 10), [
        (HEIZEN, 10.0), (WARMWASSER, 5.0), (KUEHLEN, 3.0), (None, 2.0),
    ])
    zaehler = {"stromverbrauch_kwh": 30.0, BETRIEBSART_STROM_FELD[KUEHLEN]: 2.0}
    z = SimpleNamespace(kanal=True, abgeleitet=frozenset(), zeilen={inv.id: dict(zaehler)})
    zeilen = await zeilen_mit_split_der_stundenzeilen(db, anlage.id, (2025, 6), z, inv_by_id={inv.id: inv})
    assert (zeilen[inv.id][MODUS_STROM_FELD[HEIZEN]], zeilen[inv.id][MODUS_STROM_FELD[WARMWASSER]],
            zeilen[inv.id][MODUS_ABDECKUNG_FELD]) == (pytest.approx(10.0), pytest.approx(5.0), 3.0)
    gespeichert = {**zaehler, MODUS_STROM_FELD[HEIZEN]: 4.0, MODUS_ABDECKUNG_FELD: 1.0}
    z_alt = SimpleNamespace(kanal=True, abgeleitet=frozenset(), zeilen={inv.id: dict(gespeichert)})
    assert (await zeilen_mit_split_der_stundenzeilen(db, anlage.id, (2025, 6), z_alt, inv_by_id={inv.id: inv})
            )[inv.id] == gespeichert

    je_monat, zaehler_zeilen = {}, {}
    _falte_wp_kanal({}, {(2025, 6): z}, {inv.id: inv}, je_monat, {}, offen=lambda _m: True,
                    wp_zaehler_zeilen=zaehler_zeilen)
    assert je_monat[(2025, 6)][str(inv.id)][0] is False and str(inv.id) in zaehler_zeilen[(2025, 6)]
    je_monat2, zaehler_zeilen2 = {}, {}
    _falte_wp_kanal({}, {(2025, 6): z_alt}, {inv.id: inv}, je_monat2, {}, offen=lambda _m: True,
                    wp_zaehler_zeilen=zaehler_zeilen2)
    assert je_monat2[(2025, 6)][str(inv.id)][0] is True and zaehler_zeilen2 == {}

    imd = await _imd(db, inv.id, 2025, 6, zaehler)
    with patch("backend.services.kanal.wp_leser.wp_monate", new=AsyncMock(return_value={(2025, 6): z})):
        await schreibe_modus_split_monat(db, anlage.id, 2025, 6)
        await db.commit()
    await db.refresh(imd)
    d = imd.verbrauch_daten
    assert (d[MODUS_STROM_FELD[HEIZEN]], d[MODUS_STROM_FELD[WARMWASSER]], d[MODUS_ABDECKUNG_FELD]) == (10.0, 5.0, 3.0)
    assert d[BETRIEBSART_STROM_FELD[KUEHLEN]] == 2.0
    wp = await _fakt_wp(db, anlage.id, 2025, 6)
    assert (wp.modus_strom_heizen_kwh, wp.modus_strom_warmwasser_kwh, wp.modus_strom_kuehlen_kwh) == (
        pytest.approx(10.0), pytest.approx(5.0), pytest.approx(2.0))
    anlage2, inv2 = await _anlage_mit_klima(db, parameter=_LW_JAZ)
    await _stunden_schreiben(db, anlage2.id, inv2.id, date(2025, 6, 10), [(HEIZEN, 10.0), (None, 2.0)])
    imd2 = await _imd(db, inv2.id, 2025, 6, {**zaehler, MODUS_STROM_FELD[HEIZEN]: 4.0, MODUS_ABDECKUNG_FELD: 1.0})
    z2 = SimpleNamespace(kanal=True, abgeleitet=frozenset({inv2.id}), zeilen={inv2.id: dict(zaehler)})
    with patch("backend.services.kanal.wp_leser.wp_monate", new=AsyncMock(return_value={(2025, 6): z2})):
        await schreibe_modus_split_monat(db, anlage2.id, 2025, 6)
        await db.commit()
    await db.refresh(imd2)
    # Der Kanal-Split ist leer (keine Mitschrift-Zeile) ⇒ nichts geschrieben; die Stundenzeilen tragen das Gerät (Heizen 10
    # getragen) ⇒ H-A entfernt nichts — die gespeicherte Aufteilung bleibt (Gegenprobe zu «keine getragene Stunde»).
    assert imd2.verbrauch_daten[MODUS_STROM_FELD[HEIZEN]] == 4.0


def test_n845_kanal_monat_heizwaerme_nur_aus_abgeleitetem_heizstrom():
    """Zwilling des Abschlusses im Kanal-Monat (`monats_fakten/bau.wp_kanal_zeile`, Nachmessung B3 xv): Kanal-Zeile mit
    Heizen-Zähler 30, deckendem abgeleitetem Kanal (Heizen 50), gepflegter JAZ 3, kein Wärmezähler ⇒ keine abgeleitete
    Heizwärme (der abgeleitete Heizstrom wird neben dem Zähler nicht gezeigt). Gegenprobe: statt des Heizen- ein
    Kühl-Zähler 5 ⇒ Heizen bleibt abgeleitet, Heizwärme 50 × 3 = 150 (wie der Abschluss)."""
    from types import SimpleNamespace

    from backend.services.monats_fakten.bau import wp_kanal_zeile

    inv = SimpleNamespace(parameter={"wp_art": "luft_wasser", "jaz": 3.0})
    basis = {"stromverbrauch_kwh": 100.0, MODUS_STROM_FELD[HEIZEN]: 50.0, MODUS_ABDECKUNG_FELD: 10.0}
    mit_heizen, _ = wp_kanal_zeile(inv, {**basis, BETRIEBSART_STROM_FELD[HEIZEN]: 30.0})
    assert "heizenergie_kwh" not in mit_heizen
    mit_kuehlen, herkunft = wp_kanal_zeile(inv, {**basis, BETRIEBSART_STROM_FELD[KUEHLEN]: 5.0})
    assert mit_kuehlen["heizenergie_kwh"] == pytest.approx(150.0)
    assert herkunft["verbrauch_daten.heizenergie_kwh"]["abgeleitet"]
