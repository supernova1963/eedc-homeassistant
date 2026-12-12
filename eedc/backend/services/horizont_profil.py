"""Horizontprofil einer Anlage — die eine Stelle für Lesart, Senden und Einlesen (N-871, N-872; 12.12.2026).

**Was gespeichert ist** (``Anlage.horizont_daten``, JSON-Liste von Höhen in Grad): n Werte in gleichmäßigen Richtungen ab
Nord im Uhrzeigersinn, im Abstand 360/n — genau so liest PVGIS den Parameter ``userhorizon`` (Doku der API: «equidistant
directions … starting at north and moving clockwise»; am Verhalten gemessen, Bericht
``MESS-HORIZONTPROFIL-PVGIS-2026-12-12.md``: n Werte im Abstand 360/n, zwischen zwei Punkten linear).

**Seit 12.12.2026 speichert eedc nur zwei Gestalten:**

* ``RASTER_PVGIS`` = 48 Werte (7,5°) — das Raster, in dem PVGIS sein Geländeprofil liefert (Knopf «Geländeprofil von PVGIS
  abrufen», die hochgeladene PVGIS-Ausgabe, jede Datei genau in diesem Raster);
* ``RASTER_FEIN`` = 360 Werte (1°) — jede andere lesbare Datei, linear auf ganze Grad umgerechnet (wie PVGIS zwischen den
  Punkten rechnet; Richtungen der Datei auf ganzen Grad bleiben damit exakt erhalten).

**Bestand vor dem 12.12.2026:**

* Der Abruf speicherte die 49 Punkte der PVGIS-Antwort (−180° … 180°, erster = letzter = Nord). ``wirksame_werte`` lässt den
  doppelten Endpunkt weg — beim Senden, in der Status-Antwort und an der Sonnenbahn; gespeichert bleibt die Liste, wie sie ist
  (kein Umschreiben; Vollbackup und Diagnose-Paket tragen die Zelle unverändert).
* Der Upload verwarf Richtungen unter 0° und danach alle Richtungen (Höhen nach Richtung sortiert, Teilung angenommen). Diese
  Profile sind nicht wiederherstellbar; ``alte_upload_gestalt`` erkennt sie an der Länge (weder 48 noch 360 noch die alte
  49er-Antwort von PVGIS) — Daten-Checker ``horizontprofil_alte_datei``.

Reine Funktionen, kein Netz, keine Datenbank.
"""

from __future__ import annotations

import json
import re
from typing import Optional

RASTER_PVGIS = 48
RASTER_FEIN = 360
MINDEST_PUNKTE = 4
#: Höchstzahl Zeilen einer Datei (ein Profil in 0,1° hätte 3600).
HOECHST_PUNKTE = 3600

FORMAT_TEXT = (
    "Erwartet wird eine Textdatei mit einer Zeile je Richtung: Azimut und Höhe in Grad, Azimut ab Nord (0°) im "
    "Uhrzeigersinn (90° = Ost, 180° = Süd, 270° = West), aufsteigend, Dezimalpunkt; oder eine Höhe je Zeile in "
    "gleichmäßigen Schritten ab Nord (das Format von PVGIS zum Hochladen); oder die Horizont-Ausgabe von PVGIS "
    "unverändert (Text, CSV oder JSON)."
)


class HorizontDateiFehler(ValueError):
    """Die Datei lässt sich nicht eindeutig lesen — die Meldung nennt den Grund und das erwartete Format."""


# ── Lesart der gespeicherten Liste ────────────────────────────────────────────────────────────────────────────────


def _ist_alte_pvgis_antwort(werte: list) -> bool:
    """Die 49 Punkte, die der Abruf bis 12.12.2026 speicherte: −180° … 180° in 7,5°, erster = letzter Punkt (Nord)."""
    return len(werte) == RASTER_PVGIS + 1 and werte[0] == werte[-1]


def wirksame_werte(werte: Optional[list]) -> list[float]:
    """Die Höhen in der Lesart von PVGIS (n Werte gleichmäßig ab Nord) — die alte 49er-Antwort ohne den doppelten Endpunkt."""
    liste = [float(w) for w in (werte or []) if w is not None]
    if _ist_alte_pvgis_antwort(liste):
        return liste[:-1]
    return liste


def richtungen(werte: Optional[list]) -> list[tuple[float, float]]:
    """(Richtung ab Nord im Uhrzeigersinn, Höhe) jedes wirksamen Werts — dieselbe Lage, in der PVGIS rechnet."""
    w = wirksame_werte(werte)
    return [(i * 360 / len(w), h) for i, h in enumerate(w)]


def userhorizon_param(werte: Optional[list]) -> Optional[str]:
    """Der Parameter ``userhorizon`` für PVcalc und seriescalc — ``None`` ohne Profil (dann rechnet PVGIS mit seinem eigenen
    Geländehorizont, ``usehorizon=1``)."""
    w = wirksame_werte(werte)
    if not w:
        return None
    return ",".join(f"{v:.1f}" for v in w)


def alte_upload_gestalt(werte: Optional[list]) -> bool:
    """Ein Profil in einer Gestalt, die eedc seit 12.12.2026 nicht mehr speichert und die auch keine alte PVGIS-Antwort ist —
    also ein Upload aus der Zeit, in der die Richtungen der Datei verworfen wurden."""
    if not isinstance(werte, list) or not werte:
        return False
    n = len(werte)
    return n not in (RASTER_PVGIS, RASTER_FEIN) and not _ist_alte_pvgis_antwort(werte)


# ── Abruf ─────────────────────────────────────────────────────────────────────────────────────────────────────────


def aus_pvgis_profil(punkte: list[dict]) -> list[float]:
    """``outputs.horizon_profile`` von ``printhorizon`` ([{A, H_hor}], A: 0 = Süd, −90 = Ost, 90 = West) → 48 Werte ab Nord."""
    paare = []
    for p in punkte:
        try:
            paare.append((float(p["A"]), float(p["H_hor"])))
        except (KeyError, TypeError, ValueError) as e:
            raise HorizontDateiFehler("PVGIS lieferte einen Punkt ohne Richtung oder Höhe.") from e
    return _auf_raster(_von_pvgis_achse(paare))


# ── Datei ─────────────────────────────────────────────────────────────────────────────────────────────────────────


def lies_datei(inhalt: str, dateiname: Optional[str] = None) -> list[float]:
    """Eine hochgeladene Horizont-Datei → gespeicherte Liste (48 oder 360 Werte ab Nord). Wirft ``HorizontDateiFehler``,
    wenn sich die Datei nicht eindeutig lesen lässt — nie still eine andere Lesart."""
    if dateiname and dateiname.lower().endswith(".hor"):
        raise HorizontDateiFehler(
            "Dateien im Format .hor (PVsyst, Meteonorm und andere) liest eedc nicht: wo dort 0° liegt, ist nicht "
            "einheitlich. " + FORMAT_TEXT)
    text = inhalt.lstrip("﻿").strip()
    if text.startswith("{"):
        return _aus_json(text)
    zeilen = _zahlenzeilen(text)
    spalten = {len(z) for z in zeilen}
    if len(spalten) != 1:
        raise HorizontDateiFehler("Die Zeilen der Datei haben unterschiedlich viele Zahlen. " + FORMAT_TEXT)
    if spalten == {1}:
        return _auf_raster(_gleichmaessig([z[0] for z in zeilen]))
    paare = [(z[0], z[1]) for z in zeilen]
    if _ist_pvgis_ausgabe(text, zeilen):
        return _auf_raster(_von_pvgis_achse(paare))
    return _auf_raster(_ab_nord(paare))


def _aus_json(text: str) -> list[float]:
    try:
        daten = json.loads(text)
        punkte = daten["outputs"]["horizon_profile"]
    except (ValueError, KeyError, TypeError) as e:
        raise HorizontDateiFehler("Die JSON-Datei ist keine Horizont-Ausgabe von PVGIS. " + FORMAT_TEXT) from e
    if not isinstance(punkte, list):
        raise HorizontDateiFehler("Die JSON-Datei ist keine Horizont-Ausgabe von PVGIS. " + FORMAT_TEXT)
    return aus_pvgis_profil(punkte)


_ZAHL = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)$")


def _zahlen(zeile: str) -> Optional[list[float]]:
    """Die Zahlen einer Zeile oder ``None``, wenn sie keine reine Zahlenzeile ist. Trenner: Leerraum, Tabulator, Komma;
    mit Semikolon als Trenner ist das Komma der Dezimaltrenner."""
    if ";" in zeile:
        teile = [t.strip().replace(",", ".") for t in zeile.split(";")]
    else:
        teile = re.split(r"[\s,]+", zeile.strip())
    teile = [t for t in teile if t != ""]
    if not teile or not all(_ZAHL.match(t) for t in teile):
        return None
    return [float(t) for t in teile]


def _zahlenzeilen(text: str) -> list[list[float]]:
    """Die Zahlenzeilen als ein zusammenhängender Block; Kopf- und Fußzeilen (Text, ``#``-Kommentare) davor und danach."""
    zeilen: list[list[float]] = []
    nach_block = False
    for roh in text.splitlines():
        zeile = roh.strip()
        if not zeile or zeile.startswith("#"):
            nach_block = nach_block or bool(zeilen)
            continue
        zahlen = _zahlen(zeile)
        if zahlen is None:
            nach_block = nach_block or bool(zeilen)
            continue
        if nach_block:
            raise HorizontDateiFehler(
                "Zwischen den Zahlenzeilen steht eine Zeile, die eedc nicht lesen kann. " + FORMAT_TEXT)
        zeilen.append(zahlen)
    if len(zeilen) < MINDEST_PUNKTE:
        raise HorizontDateiFehler(
            f"Zu wenige Datenpunkte ({len(zeilen)}), mindestens {MINDEST_PUNKTE} erwartet. " + FORMAT_TEXT)
    if len(zeilen) > HOECHST_PUNKTE:
        raise HorizontDateiFehler(f"Zu viele Datenpunkte ({len(zeilen)}), höchstens {HOECHST_PUNKTE}. " + FORMAT_TEXT)
    if _komma_mehrdeutig(text):
        raise HorizontDateiFehler(
            "Die Datei trennt mit einem Komma, ohne Dezimalpunkt — «1,5» kann eine Zahl mit Dezimalkomma oder zwei Zahlen "
            "sein. Bitte Leerzeichen, Tabulator oder Semikolon als Trenner verwenden. " + FORMAT_TEXT)
    return zeilen


_KOMMA_PAAR = re.compile(r"^\s*\d+,\d\s*$")


def _komma_mehrdeutig(text: str) -> bool:
    """Jede Zahlenzeile hat die Form «Zahl,Ziffer» — Dezimalkomma einer Spalte oder zwei Spalten ist nicht entscheidbar."""
    daten = [z for z in text.splitlines() if z.strip() and _zahlen(z.strip()) is not None]
    return bool(daten) and all(_KOMMA_PAAR.match(z) for z in daten)


def _ist_pvgis_ausgabe(text: str, zeilen: list[list[float]]) -> bool:
    """Die Horizont-Ausgabe von PVGIS (Achse 0 = Süd): die CSV nennt ihre Achse selbst («0 = S»); die Text-Ausgabe hat
    keinen Kopf, aber genau sechs Spalten (Richtung, Höhe, Sonnenstand am 21.12. und 21.6.) und Richtungen von −180° bis 180°."""
    if "0 = S" in text:
        return True
    azimute = [z[0] for z in zeilen]
    return len(zeilen[0]) == 6 and min(azimute) == -180 and max(azimute) == 180


def _von_pvgis_achse(paare: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """PVGIS-Achse (0 = Süd, −90 = Ost, 90 = West, ±180 = Nord) → ab Nord im Uhrzeigersinn; −180° und 180° sind beide Nord."""
    if any(not -180 <= a <= 180 for a, _ in paare):
        raise HorizontDateiFehler("Eine Richtung der PVGIS-Ausgabe liegt außerhalb von −180° bis 180°. " + FORMAT_TEXT)
    return _ohne_doppelte([((a + 180) % 360, h) for a, h in paare])


def _ab_nord(paare: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """«Azimut Höhe» ab Nord im Uhrzeigersinn; 360° ist Nord. Richtungen unter 0° sind mehrdeutig (0 = Süd wie bei PVGIS
    oder 0 = Nord) — abgelehnt, ebenso eine nicht aufsteigende Folge (etwa eine Spalte mit Dezimalkomma)."""
    if any(a < 0 for a, _ in paare):
        raise HorizontDateiFehler(
            "Die Datei hat Richtungen unter 0°. eedc liest Richtungen nur ab Nord (0° bis 360°) oder die "
            "unveränderte Ausgabe von PVGIS. " + FORMAT_TEXT)
    if any(a > 360 for a, _ in paare):
        raise HorizontDateiFehler("Die Datei hat Richtungen über 360°. " + FORMAT_TEXT)
    azimute = [a for a, _ in paare]
    if any(b <= a for a, b in zip(azimute, azimute[1:])):
        raise HorizontDateiFehler("Die Richtungen der Datei steigen nicht von Zeile zu Zeile an. " + FORMAT_TEXT)
    return _ohne_doppelte([(a % 360, h) for a, h in paare])


def _ohne_doppelte(paare: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Eine Richtung zweimal (Nord als 0° und 360° bzw. −180° und 180°) nur mit derselben Höhe; sortiert nach Richtung."""
    je: dict[float, float] = {}
    for a, h in paare:
        if a in je and je[a] != h:
            raise HorizontDateiFehler(f"Für die Richtung {a:g}° stehen zwei verschiedene Höhen in der Datei. " + FORMAT_TEXT)
        je[a] = h
    return sorted(je.items())


def _gleichmaessig(hoehen: list[float]) -> list[tuple[float, float]]:
    """Eine Höhe je Zeile: n Werte gleichmäßig ab Nord im Abstand 360/n (das Format von PVGIS zum Hochladen)."""
    return [(i * 360 / len(hoehen), h) for i, h in enumerate(hoehen)]


def _hoehe(h: float) -> float:
    """Höhen unter 0° zählen als 0°, über 90° als 90° (wie bisher)."""
    return round(max(0.0, min(90.0, h)), 2)


def _auf_raster(paare: list[tuple[float, float]]) -> list[float]:
    """Punkte (Richtung ab Nord, Höhe) → gespeicherte Liste: liegen sie genau im 7,5°- oder 1°-Raster, so wie sie sind;
    sonst linear auf 1° umgerechnet, über Nord hinweg geschlossen (so rechnet PVGIS zwischen zwei Punkten)."""
    if len(paare) < MINDEST_PUNKTE:
        raise HorizontDateiFehler(
            f"Zu wenige Richtungen ({len(paare)}), mindestens {MINDEST_PUNKTE} erwartet. " + FORMAT_TEXT)
    azimute = [a for a, _ in paare]
    for n in (RASTER_PVGIS, RASTER_FEIN):
        if azimute == [i * 360 / n for i in range(n)]:
            return [_hoehe(h) for _, h in paare]
    return [_hoehe(_linear(paare, g)) for g in range(RASTER_FEIN)]


def _linear(paare: list[tuple[float, float]], az: float) -> float:
    """Höhe in Richtung ``az`` zwischen den beiden Nachbarpunkten, linear, im Kreis geschlossen."""
    for (a0, h0), (a1, h1) in zip(paare, paare[1:] + [(paare[0][0] + 360, paare[0][1])]):
        for versatz in (0, 360):
            x = az + versatz
            if a0 <= x <= a1:
                return h0 if a1 == a0 else h0 + (h1 - h0) * (x - a0) / (a1 - a0)
    return paare[0][1]  # nicht erreichbar: die Strecken decken den Kreis
