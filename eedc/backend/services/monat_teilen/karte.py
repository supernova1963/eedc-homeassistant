"""Monatskarte — ``MonatsInhalt`` als Bild, Hochformat 1080 × 1350, hell oder dunkel (Bauplan 6.12.2026, Abschnitt 6).

**Zwei Schritte.** ``plane_karte`` ist rein: aus dem Inhalt und einer Breitenmessung ``mass(text, schnitt, groesse)`` entsteht
ein ``KartenPlan`` — jedes Element mit Lage, Schrift und Farb-Schlüssel, die Zeilenumbrüche und die Entscheidung, wie viele
Gerätezeilen passen. ``zeichne_karte`` liest nur diesen Plan und malt ihn mit Pillow. Im Betrieb misst DejaVu Sans
(``ImageFont.getlength``), im Test eine feste Breite je Zeichen — der Plan ist ohne Pixelvergleich prüfbar.

**Keine Regel und keine Zahl entsteht hier.** Titel, Werte und Gerätezeilen kommen fertig aus ``inhalt.py`` (eine Quelle für
Text und Bild); die Karte setzt nur, was dort steht. Nur im Bild gibt es «Vergleich: energy.raunet.eu» unter der
Community-Zeile und «+ n weitere Geräte», wenn nicht alle Gerätezeilen passen (n zählt Geräte, ``GeraeteZeile.geraete``).

**Maße aus dem Mockup** (Version 6, ``Hoch.dc.html``): Ränder 64/64/48, Blockabstand 26, Zeilenhöhe = Schriftgröße × CSS-
``line-height`` («normal» bei DejaVu ≈ 1,17). Farben nur aus ``farben.py``.

**Schrift:** fester Pfad DejaVu Sans; fehlt sie, ``SchriftFehlt`` — nie ein Rückfall auf eine Schrift ohne €, Ø, ä, ß.
"""

from __future__ import annotations

import io
import math
import os
from dataclasses import dataclass
from typing import Callable, Literal, Optional, Sequence, Union

from backend.core.zahlenformat import fmt_anzahl
from backend.services.monat_teilen.farben import ROLLEN_FARBEN, THEMEN
from backend.services.monat_teilen.inhalt import GeraeteZeile, Kennzahl, MonatsInhalt
from backend.services.monat_teilen.text import HINWEIS_TEXT

# ── Schrift ─────────────────────────────────────────────────────────────────────────────────────────────────────────

SCHRIFT_PFAD = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SCHRIFT_PFAD_FETT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SCHRIFT_FEHLT_TEXT = ("Das Bild braucht die Schrift DejaVu Sans, sie fehlt auf diesem System. "
                      "Den Monatstext kannst du trotzdem kopieren.")
REGULAER, FETT = "regulaer", "fett"

#: ``mass(text, schnitt, groesse)`` → Breite in px.
Mass = Callable[[str, str, int], float]

# ── Maße (px; Bauplan 6.1, Mockup ``Hoch.dc.html``) ─────────────────────────────────────────────────────────────────

BREITE, HOEHE = 1080, 1350
RAND_OBEN, RAND_SEITE, RAND_UNTEN = 64, 64, 48
INHALT_BREITE = BREITE - 2 * RAND_SEITE          # 952
RECHTS = BREITE - RAND_SEITE                     # 1016
BLOCK_ABSTAND = 26

#: DejaVu Sans: Ascender 1901, Descender 483 je 2048 Einheiten (gemessen über ``getmetrics`` bei 2048 px, regulär und fett
#: gleich). Der Browser rundet Ascent und Descent je Größe auf ganze Pixel; ``line-height: normal`` ist ihre Summe, die
#: Grundlinie liegt um den gerundeten Ascent unter der Oberkante des Inhalts. So rechnet auch die Karte — mit gerundeten
#: Plan-Werten (26/29/32 …) liefe sie bis zum Geräteblock um 7 px gegen das Mockup.
ASCENT, DESCENT = 1901 / 2048, 483 / 2048


def _px(wert: float) -> int:
    """Auf ganze Pixel gerundet wie der Browser (halb aufwärts)."""
    return math.floor(wert + 0.5)


def metrik(groesse: int) -> tuple[int, int]:
    """(Ascent, Descent) einer Schriftgröße in ganzen Pixeln."""
    return _px(groesse * ASCENT), _px(groesse * DESCENT)


def normal(groesse: int) -> int:
    """CSS ``line-height: normal`` einer Schriftgröße (22 → 25, 23 → 26, 24 → 28, 25 → 29, 30 → 35)."""
    return sum(metrik(groesse))


UEBERZEILE = "MONATSBILANZ PV-ANLAGE"
UEBERZEILE_GROESSE, UEBERZEILE_SPERRUNG = 22, 2
UEBERZEILE_HOEHE = normal(UEBERZEILE_GROESSE)                  # 25
KOPF_ABSTAND = 10
MONAT_GROESSE = 80
MONAT_HOEHE = MONAT_GROESSE * 1.05                             # 84
KWP_GROESSE, KWP_LUECKE = 30, 10
KWP_HOEHE = normal(KWP_GROESSE)                                # 35

KACHEL_RADIUS = 20
KACHEL_ABSTAND_INNEN = 6                         # Beschriftung → Wert
RASTER_LUECKE = 18
RASTER_SPALTE = (INHALT_BREITE - RASTER_LUECKE) // 2   # 467

COMMUNITY_GROESSE = 22
COMMUNITY_HOEHE = COMMUNITY_GROESSE * 1.3                      # 28,6
VERGLEICH_VOR, VERGLEICH_ADRESSE = "Vergleich: ", "energy.raunet.eu"

LINIE_DICKE, LINIE_LUFT = 2, 22
GERAET_GROESSE, GERAET_LUECKE = 24, 12
GERAET_ZEILE = GERAET_GROESSE * 1.35                           # 32,4
TITEL_SPALTE, SPALTEN_LUECKE = 240, 20
WERT_SPALTE = INHALT_BREITE - TITEL_SPALTE - SPALTEN_LUECKE   # 692
TRENNER = " · "

EURO_GROESSE, HINWEIS_GROESSE = 24, 22
FUSS_ZEILE = normal(EURO_GROESSE)                              # 28
FUSS_LUECKE, FUSS_GESTAPELT_LUECKE = 24, 8
EURO_VOR = "Monatsergebnis: "


@dataclass(frozen=True)
class KachelMass:
    """Innenabstände (oben, rechts, unten, links) und Schrift einer Kachel; Zeilenhöhen als Faktor der Schriftgröße."""

    innen: tuple[int, int, int, int]
    beschriftung: int
    punkt: int
    punkt_luecke: int
    wert: int
    einheit: int
    wert_zeilenfaktor: float

    @property
    def beschriftung_hoehe(self) -> int:
        return normal(self.beschriftung)

    @property
    def wert_hoehe(self) -> float:
        return self.wert * self.wert_zeilenfaktor

    @property
    def hoehe(self) -> float:
        oben, _, unten, _ = self.innen
        return oben + self.beschriftung_hoehe + KACHEL_ABSTAND_INNEN + self.wert_hoehe + unten


PV_KACHEL = KachelMass((26, 32, 24, 32), 25, 20, 14, 92, 38, 1.05)        # Höhe 181,6
RASTER_KACHEL = KachelMass((20, 28, 18, 28), 23, 18, 12, 56, 27, 1.1)     # Höhe 131,6


# ── Plan ────────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Text:
    """Eine Textzeile: links bei ``x``, in der Zeile ``oben`` … ``oben + hoehe`` senkrecht mittig gesetzt.

    ``ton`` ist ein Schlüssel aus ``farben.THEMEN``. ``linie_von`` (Schnitt, Größe): die Schrift, deren Metrik die Grundlinie
    setzt — Wert und Einheit einer Kachel teilen sie."""

    x: float
    oben: float
    hoehe: float
    text: str
    schnitt: str
    groesse: int
    ton: str
    sperrung: float = 0
    linie_von: Optional[tuple[str, int]] = None


@dataclass(frozen=True)
class Flaeche:
    """Kachel (Radius 20) oder Linie (Radius 0) — ``ton`` aus ``farben.THEMEN``."""

    x0: float
    y0: float
    x1: float
    y1: float
    radius: int
    ton: str


@dataclass(frozen=True)
class Punkt:
    """Farbpunkt einer Kachel — ``rolle`` ist ein Schlüssel aus ``farben.ROLLEN_FARBEN``."""

    mitte_x: float
    mitte_y: float
    durchmesser: int
    rolle: str


Element = Union[Text, Flaeche, Punkt]


@dataclass(frozen=True)
class KartenPlan:
    elemente: tuple[Element, ...]
    raster_zeilen: int
    geraete_gezeigt: int          # gezeichnete Gerätezeilen
    weitere_geraete: int          # n in «+ n weitere Geräte» (0 = alle gezeigt)
    fuss_gestapelt: bool          # Monatsergebnis und Hinweis untereinander


def plane_karte(inhalt: MonatsInhalt, mass: Mass) -> KartenPlan:
    """Von oben nach unten mit festen Zeilenhöhen (Bauplan 6.3); der Fuß sitzt unten, der Geräteblock nimmt den Platz
    dazwischen, so weit er reicht."""
    el: list[Element] = []
    y = _kopf(el, inhalt, mass, RAND_OBEN)
    y = _kachel(el, inhalt.kennzahlen[0], mass, RAND_SEITE, y + BLOCK_ABSTAND, INHALT_BREITE, PV_KACHEL)
    raster_zeilen = 0
    if len(inhalt.kennzahlen) > 1:
        y, raster_zeilen = _raster(el, inhalt.kennzahlen[1:], mass, y + BLOCK_ABSTAND)
    if inhalt.community is not None:
        y = _community(el, inhalt.community, mass, y + BLOCK_ABSTAND)
    fuss, fuss_hoehe, gestapelt = _fuss(inhalt, mass)
    grenze = HOEHE - RAND_UNTEN - fuss_hoehe - (BLOCK_ABSTAND if fuss_hoehe else 0)
    gezeigt, weitere = _geraete(el, inhalt.geraete, mass, y + BLOCK_ABSTAND, grenze)
    el.extend(fuss)
    return KartenPlan(tuple(el), raster_zeilen, gezeigt, weitere, gestapelt)


def _kopf(el: list[Element], inhalt: MonatsInhalt, mass: Mass, y: float) -> float:
    """Überzeile, Monat, darunter «12,3 kWp · Nordrhein-Westfalen» (entfällt ohne kWp und Region)."""
    el.append(Text(RAND_SEITE, y, UEBERZEILE_HOEHE, UEBERZEILE, REGULAER, UEBERZEILE_GROESSE, "muted",
                   sperrung=UEBERZEILE_SPERRUNG))
    y += UEBERZEILE_HOEHE + KOPF_ABSTAND
    el.append(Text(RAND_SEITE, y, MONAT_HOEHE, inhalt.monat_titel, FETT, MONAT_GROESSE, "fg"))
    y += MONAT_HOEHE
    if inhalt.kwp is None and inhalt.region is None:
        return y
    y += KOPF_ABSTAND
    x: float = RAND_SEITE
    if inhalt.kwp is not None:
        kwp = f"{inhalt.kwp} kWp"
        el.append(Text(x, y, KWP_HOEHE, kwp, FETT, KWP_GROESSE, "fg"))
        x += mass(kwp, FETT, KWP_GROESSE) + KWP_LUECKE
    if inhalt.region is not None:
        region = f"· {inhalt.region}" if inhalt.kwp is not None else inhalt.region
        el.append(Text(x, y, KWP_HOEHE, region, REGULAER, KWP_GROESSE, "muted"))
    return y + KWP_HOEHE


def _kachel(el: list[Element], k: Kennzahl, mass: Mass, x: float, y: float, breite: float, m: KachelMass) -> float:
    """Kachel mit Farbpunkt und Beschriftung, darunter Wert (fett) und Einheit auf derselben Grundlinie; Lücke dazwischen =
    ein Leerzeichen der Wert-Schrift (wie im Mockup). Gibt die Unterkante zurück."""
    oben, _, _, links = m.innen
    el.append(Flaeche(x, y, x + breite, y + m.hoehe, KACHEL_RADIUS, "tile"))
    zeile = y + oben
    el.append(Punkt(x + links + m.punkt / 2, zeile + m.beschriftung_hoehe / 2, m.punkt, k.rolle))
    el.append(Text(x + links + m.punkt + m.punkt_luecke, zeile, m.beschriftung_hoehe, k.titel, REGULAER,
                   m.beschriftung, "muted"))
    zeile += m.beschriftung_hoehe + KACHEL_ABSTAND_INNEN
    el.append(Text(x + links, zeile, m.wert_hoehe, k.wert, FETT, m.wert, "fg"))
    einheit_x = x + links + mass(f"{k.wert} ", FETT, m.wert)
    el.append(Text(einheit_x, zeile, m.wert_hoehe, k.einheit, REGULAER, m.einheit, "muted", linie_von=(FETT, m.wert)))
    return y + m.hoehe


def _raster(el: list[Element], kacheln: Sequence[Kennzahl], mass: Mass, y: float) -> tuple[float, int]:
    """Zwei Spalten; bei ungerader Zahl nimmt die erste Kachel die volle Breite (ohne Speicher: Eigenverbrauch)."""
    schritt = RASTER_KACHEL.hoehe + RASTER_LUECKE
    zeilen = 0
    if len(kacheln) % 2 == 1:
        _kachel(el, kacheln[0], mass, RAND_SEITE, y, INHALT_BREITE, RASTER_KACHEL)
        kacheln, y, zeilen = kacheln[1:], y + schritt, 1
    for i, k in enumerate(kacheln):
        reihe, spalte = divmod(i, 2)
        _kachel(el, k, mass, RAND_SEITE + spalte * (RASTER_SPALTE + RASTER_LUECKE), y + reihe * schritt,
                RASTER_SPALTE, RASTER_KACHEL)
    zeilen += (len(kacheln) + 1) // 2
    unten = y + ((len(kacheln) + 1) // 2) * schritt - RASTER_LUECKE
    return unten, zeilen


def _community(el: list[Element], satz: str, mass: Mass, y: float) -> float:
    """Der Satz aus dem Inhalt, darunter «Vergleich: energy.raunet.eu» (nur im Bild)."""
    el.append(Text(RAND_SEITE, y, COMMUNITY_HOEHE, satz, REGULAER, COMMUNITY_GROESSE, "muted"))
    y += COMMUNITY_HOEHE
    el.append(Text(RAND_SEITE, y, COMMUNITY_HOEHE, VERGLEICH_VOR, REGULAER, COMMUNITY_GROESSE, "muted"))
    x = RAND_SEITE + mass(VERGLEICH_VOR, REGULAER, COMMUNITY_GROESSE)
    el.append(Text(x, y, COMMUNITY_HOEHE, VERGLEICH_ADRESSE, FETT, COMMUNITY_GROESSE, "fg"))
    return y + COMMUNITY_HOEHE


# ── Gerätezeilen (Bauplan 6.3) ──────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class GesetzteZeile:
    titel: tuple[str, ...]
    werte: tuple[str, ...]

    @property
    def hoehe(self) -> float:
        return max(len(self.titel), len(self.werte)) * GERAET_ZEILE


def _woerter(titel: str) -> list[str]:
    """Wörter eines Titels; eine Klammer («(2 Geräte)») und ein Gedankenstrich bleiben am Wort davor bzw. zusammen."""
    woerter: list[str] = []
    offen = False
    for w in titel.split():
        if woerter and (offen or w in ("–", "-", "·")):
            woerter[-1] = f"{woerter[-1]} {w}"
        else:
            woerter.append(w)
        offen = (offen or w.startswith("(")) and not w.endswith(")")
    return woerter


def _hart_teilen(wort: str, breite: float, messen: Callable[[str], float]) -> list[str]:
    """Ein Wort, das allein breiter ist als die Spalte, nach Zeichen geteilt."""
    stuecke = [""]
    for zeichen in wort:
        if stuecke[-1] and messen(stuecke[-1] + zeichen) > breite:
            stuecke.append("")
        stuecke[-1] += zeichen
    return stuecke


def _umbrechen(woerter: Sequence[str], breite: float, messen: Callable[[str], float]) -> list[str]:
    """Wörter zeilenweise füllen, solange die Zeile in die Spalte passt."""
    zeilen: list[str] = []
    aktuell = ""
    for wort in woerter:
        kandidat = f"{aktuell} {wort}" if aktuell else wort
        if messen(kandidat) <= breite:
            aktuell = kandidat
            continue
        if aktuell:
            zeilen.append(aktuell)
        stuecke = _hart_teilen(wort, breite, messen) if messen(wort) > breite else [wort]
        zeilen.extend(stuecke[:-1])
        aktuell = stuecke[-1]
    if aktuell:
        zeilen.append(aktuell)
    return zeilen


def _titel_zeilen(titel: str, messen: Callable[[str], float]) -> list[str]:
    """Der Titel, gefüllt in die Beschriftungsspalte — so wenige Zeilen wie möglich (jede gesparte Zeile lässt ein Gerät mehr
    auf die Karte; Entscheid Master 6.12.2026). «(2 Geräte)» bleibt zusammen, ein Gedankenstrich am Wort davor; ein Wort,
    das allein breiter ist als die Spalte, wird nach Zeichen geteilt."""
    return _umbrechen(_woerter(titel), TITEL_SPALTE, messen)


def _wert_zeilen(teile: Sequence[str], messen: Callable[[str], float]) -> list[str]:
    """Teile mit « · » füllen, solange die Zeile in die Wertspalte passt; ein zu langer Teil bricht an Leerzeichen um."""
    zeilen: list[str] = []
    aktuell = ""
    for teil in teile:
        kandidat = f"{aktuell}{TRENNER}{teil}" if aktuell else teil
        if messen(kandidat) <= WERT_SPALTE:
            aktuell = kandidat
            continue
        if aktuell:
            zeilen.append(aktuell)
        stuecke = _umbrechen(teil.split(), WERT_SPALTE, messen)
        zeilen.extend(stuecke[:-1])
        aktuell = stuecke[-1] if stuecke else ""
    if aktuell:
        zeilen.append(aktuell)
    return zeilen


def setze_zeile(zeile: GeraeteZeile, mass: Mass) -> GesetzteZeile:
    """Eine Gerätezeile umgebrochen: Titel fett in 240 px, Werte in 692 px."""
    return GesetzteZeile(
        titel=tuple(_titel_zeilen(zeile.titel, lambda t: mass(t, FETT, GERAET_GROESSE))),
        werte=tuple(_wert_zeilen(zeile.teile, lambda t: mass(t, REGULAER, GERAET_GROESSE))),
    )


def wie_viele_passen(hoehen: Sequence[float], platz: float) -> int:
    """Alle, wenn sie samt Lücken passen; sonst die meisten, die zusammen mit der Schlusszeile «+ n …» Platz finden."""
    if sum(hoehen) + GERAET_LUECKE * (len(hoehen) - 1) <= platz:
        return len(hoehen)
    belegt, k = 0, 0
    for h in hoehen:
        if belegt + h + GERAET_LUECKE + GERAET_ZEILE > platz:
            break
        belegt += h + GERAET_LUECKE
        k += 1
    return k


def weitere_text(n: int) -> str:
    """«+ 1 weiteres Gerät» · «+ 3 weitere Geräte»."""
    return f"+ {fmt_anzahl(n, 'weiteres Gerät', 'weitere Geräte')}"


def _geraete(el: list[Element], zeilen: Sequence[GeraeteZeile], mass: Mass, y: float, grenze: float) -> tuple[int, int]:
    """Linie, dann so viele Gerätezeilen, wie bis ``grenze`` passen; der Rest als «+ n weitere Geräte»."""
    if not zeilen:
        return 0, 0
    el.append(Flaeche(RAND_SEITE, y, RECHTS, y + LINIE_DICKE, 0, "linie"))
    y += LINIE_DICKE + LINIE_LUFT
    gesetzt = [setze_zeile(z, mass) for z in zeilen]
    k = wie_viele_passen([g.hoehe for g in gesetzt], grenze - y)
    wert_x = RAND_SEITE + TITEL_SPALTE + SPALTEN_LUECKE
    for g in gesetzt[:k]:
        for i, t in enumerate(g.titel):
            el.append(Text(RAND_SEITE, y + i * GERAET_ZEILE, GERAET_ZEILE, t, FETT, GERAET_GROESSE, "fg"))
        for i, t in enumerate(g.werte):
            el.append(Text(wert_x, y + i * GERAET_ZEILE, GERAET_ZEILE, t, REGULAER, GERAET_GROESSE, "muted"))
        y += g.hoehe + GERAET_LUECKE
    weitere = sum(z.geraete for z in zeilen[k:])
    if k < len(zeilen):
        el.append(Text(RAND_SEITE, y, GERAET_ZEILE, weitere_text(weitere), REGULAER, GERAET_GROESSE, "muted"))
    return k, weitere


# ── Fuß ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

Stueck = tuple[str, str, str]   # (Text, Schnitt, Ton)


def _fuss_stuecke(inhalt: MonatsInhalt) -> tuple[list[Stueck], list[Stueck]]:
    """Links «Monatsergebnis: 242,89 €» (Betrag fett), rechts «Erstellt mit eedc – …» (eedc fett) — je leer, wenn aus."""
    euro = [(EURO_VOR, REGULAER, "fg"), (inhalt.euro, FETT, "fg")] if inhalt.euro is not None else []
    vor, marke, nach = HINWEIS_TEXT.partition("eedc")
    hinweis = [(vor, REGULAER, "muted"), (marke, FETT, "fg"), (nach, REGULAER, "muted")] if inhalt.hinweis else []
    return euro, hinweis


def _reihe(stuecke: Sequence[Stueck], x: float, y: float, groesse: int, mass: Mass) -> list[Element]:
    el: list[Element] = []
    for text, schnitt, ton in stuecke:
        el.append(Text(x, y, FUSS_ZEILE, text, schnitt, groesse, ton))
        x += mass(text, schnitt, groesse)
    return el


def _fuss(inhalt: MonatsInhalt, mass: Mass) -> tuple[list[Element], int, bool]:
    """(Elemente, Höhe, gestapelt): eine Zeile, wenn beides nebeneinander passt (Ergebnis links, Hinweis rechtsbündig),
    sonst untereinander und linksbündig."""
    euro, hinweis = _fuss_stuecke(inhalt)
    breite_euro = sum(mass(t, s, EURO_GROESSE) for t, s, _ in euro)
    breite_hinweis = sum(mass(t, s, HINWEIS_GROESSE) for t, s, _ in hinweis)
    if not euro and not hinweis:
        return [], 0, False
    gestapelt = bool(euro and hinweis) and breite_euro + FUSS_LUECKE + breite_hinweis > INHALT_BREITE
    hoehe = FUSS_ZEILE * 2 + FUSS_GESTAPELT_LUECKE if gestapelt else FUSS_ZEILE
    oben = HOEHE - RAND_UNTEN - hoehe
    el = _reihe(euro, RAND_SEITE, oben, EURO_GROESSE, mass)
    if gestapelt:
        el += _reihe(hinweis, RAND_SEITE, oben + FUSS_ZEILE + FUSS_GESTAPELT_LUECKE, HINWEIS_GROESSE, mass)
    else:
        el += _reihe(hinweis, RECHTS - breite_hinweis, oben, HINWEIS_GROESSE, mass)
    return el, hoehe, gestapelt


# ── Zeichnen ────────────────────────────────────────────────────────────────────────────────────────────────────────


class SchriftFehlt(Exception):
    """DejaVu Sans fehlt — die Bild-Route antwortet 503 mit ``SCHRIFT_FEHLT_TEXT``."""


class Schriften:
    """DejaVu Sans regulär und fett, je Größe einmal geladen (je Bild ein eigenes Objekt — kein geteilter Zustand
    zwischen Threads)."""

    def __init__(self, pfade: dict[str, str]):
        self._pfade = pfade
        self._ablage: dict[tuple[str, int], object] = {}
        for schnitt in pfade:
            self.schrift(schnitt, GERAET_GROESSE)   # prüft beide Dateien sofort

    def schrift(self, schnitt: str, groesse: int):
        from PIL import ImageFont

        schluessel = (schnitt, groesse)
        if schluessel not in self._ablage:
            pfad = self._pfade[schnitt]
            if not os.path.isfile(pfad):   # Pillow suchte sonst nach dem Dateinamen in anderen Ordnern — der Pfad ist fest
                raise SchriftFehlt(SCHRIFT_FEHLT_TEXT)
            try:
                self._ablage[schluessel] = ImageFont.truetype(pfad, groesse)
            except OSError as fehler:
                raise SchriftFehlt(SCHRIFT_FEHLT_TEXT) from fehler
        return self._ablage[schluessel]

    def mass(self, text: str, schnitt: str, groesse: int) -> float:
        return self.schrift(schnitt, groesse).getlength(text)


def lade_schriften() -> Schriften:
    """Fester Pfad (``fonts-dejavu-core`` im Add-on-Image und im Standalone-Image); ``SchriftFehlt``, wenn eine Datei fehlt."""
    return Schriften({REGULAER: SCHRIFT_PFAD, FETT: SCHRIFT_PFAD_FETT})


#: Überabtastung für glatte Kanten an Kacheln und Punkten (Pillow zeichnet Formen ohne Kantenglättung).
GLATT = 4


def _glatte_form(bild, box: tuple[int, int, int, int], radius: float, farbe: str) -> None:
    """Abgerundetes Rechteck bzw. Kreis (``radius`` = halbe Breite) mit geglätteter Kante."""
    from PIL import Image, ImageDraw

    x0, y0, x1, y1 = box
    breite, hoehe = x1 - x0, y1 - y0
    maske = Image.new("L", (breite * GLATT, hoehe * GLATT), 0)
    ImageDraw.Draw(maske).rounded_rectangle((0, 0, breite * GLATT - 1, hoehe * GLATT - 1), radius=radius * GLATT,
                                            fill=255)
    bild.paste(farbe, (x0, y0), maske.resize((breite, hoehe), Image.Resampling.LANCZOS))


def _zeichne_text(zeichner, e: Text, schriften: Schriften, farbe: str) -> None:
    """Grundlinie = Oberkante + (Zeilenhöhe − (Ascent + Descent)) / 2 + Ascent der Schrift aus ``linie_von``."""
    schrift = schriften.schrift(e.schnitt, e.groesse)
    oben_mass, unten_mass = metrik((e.linie_von or (e.schnitt, e.groesse))[1])
    grundlinie = e.oben + (e.hoehe - (oben_mass + unten_mass)) / 2 + oben_mass
    if not e.sperrung:
        zeichner.text((e.x, grundlinie), e.text, font=schrift, fill=farbe, anchor="ls")
        return
    x = e.x
    for zeichen in e.text:
        zeichner.text((x, grundlinie), zeichen, font=schrift, fill=farbe, anchor="ls")
        x += schrift.getlength(zeichen) + e.sperrung


def _zeichne(bild, zeichner, e: Element, schriften: Schriften, toene: dict[str, str]) -> None:
    if isinstance(e, Text):
        _zeichne_text(zeichner, e, schriften, toene[e.ton])
    elif isinstance(e, Punkt):
        r = e.durchmesser / 2
        box = (round(e.mitte_x - r), round(e.mitte_y - r), round(e.mitte_x + r), round(e.mitte_y + r))
        _glatte_form(bild, box, r, ROLLEN_FARBEN[e.rolle][1])
    elif e.radius:
        _glatte_form(bild, (round(e.x0), round(e.y0), round(e.x1), round(e.y1)), e.radius, toene[e.ton])
    else:
        zeichner.rectangle((e.x0, e.y0, e.x1 - 1, e.y1 - 1), fill=toene[e.ton])


def zeichne_karte(inhalt: MonatsInhalt, thema: Literal["hell", "dunkel"]) -> bytes:
    """Die Monatskarte als PNG (RGB, 1080 × 1350). Wirft ``SchriftFehlt``, wenn DejaVu Sans fehlt."""
    from PIL import Image, ImageDraw

    schriften = lade_schriften()
    plan = plane_karte(inhalt, schriften.mass)
    toene = THEMEN[thema]
    bild = Image.new("RGB", (BREITE, HOEHE), toene["bg"])
    zeichner = ImageDraw.Draw(bild)
    for e in plan.elemente:
        _zeichne(bild, zeichner, e, schriften, toene)
    puffer = io.BytesIO()
    bild.save(puffer, format="PNG")
    return puffer.getvalue()
