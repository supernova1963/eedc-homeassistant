"""Gespeicherter Monatswert gegen den Wert der Quelle (Sensorwechsel U3 a, Rechenweg G2) — die Regel hinter dem
Daten-Checker-Befund ``monatswert_ueberholt``.

**Regel.** Ein gespeicherter Monatswert «passt nicht mehr zur Quelle», wenn beide da sind und um mindestens
``MONATSWERT_TOLERANZ_KWH`` auseinanderliegen — dieselbe Schwelle wie die Import-Vorschau «Monatsdaten aus HA-Statistik
laden» (``api/routes/ha_statistics.py``: «abweichend» ab 1 kWh). Darunter ist es Rundung (an der Produktiv-Kopie im Monat des
Wechsels 242,9 gespeichert gegen 242,871 aus dem Kanal). Reine Funktion, keine Datenbank.

**Monatsabschluss gegen Home Assistant (N-881 Teil 3, ``md_weicht_von_ha_ab``).** Ein gespeicherter Monatswert weicht vom
Wert ab, den Home Assistant heute für den Monat führt, wenn beide um mindestens ``MONATSWERT_HA_SCHWELLE_KWH`` **und** um
mindestens ``MONATSWERT_HA_SCHWELLE_ANTEIL`` des größeren Betrags auseinanderliegen — dieselbe Toleranz wie der Vergleich der
Tage mit Home Assistant (``daten_checker/datenquelle/quellen.py::DRIFT_SCHWELLE_KWH``/``DRIFT_SCHWELLE_ANTEIL``). Für Zähler
ohne Energie-Einheit (km, Ladevorgänge, Starts, Betriebsstunden) gilt dieselbe relative Schwelle mit der absoluten Untergrenze
``MONATSWERT_HA_UNTERGRENZE_OHNE_KWH`` in der Einheit des Felds (die Drift-Regel kennt nur kWh).

Schwesterdateien: ``services/daten_checker/datenquelle/monatswert.py`` (Erzeuger), ``…/datenquelle/monatswert_ha.py``
(Erzeuger ``md_weicht_von_ha_ab``).
"""

from __future__ import annotations

from typing import Optional

#: Ab dieser Abweichung (kWh) gilt ein gespeicherter Monatswert als überholt (Toleranz der Import-Vorschau).
MONATSWERT_TOLERANZ_KWH = 1.0


def abweichung_kwh(gespeichert: Optional[float], quelle: Optional[float]) -> Optional[float]:
    """``quelle − gespeichert`` — ``None``, wenn einer fehlt."""
    if gespeichert is None or quelle is None:
        return None
    return float(quelle) - float(gespeichert)


def monatswert_weicht_ab(gespeichert: Optional[float], quelle: Optional[float],
                         toleranz_kwh: float = MONATSWERT_TOLERANZ_KWH) -> bool:
    """Liegen gespeicherter Wert und Wert der Quelle um mindestens ``toleranz_kwh`` auseinander? Fehlt einer: nein."""
    d = abweichung_kwh(gespeichert, quelle)
    return d is not None and abs(d) >= toleranz_kwh


#: N-881 Teil 3: absolute Schwelle in kWh (wie ``DRIFT_SCHWELLE_KWH``).
MONATSWERT_HA_SCHWELLE_KWH = 2.0
#: N-881 Teil 3: relative Schwelle — Anteil am größeren Betrag (wie ``DRIFT_SCHWELLE_ANTEIL``).
MONATSWERT_HA_SCHWELLE_ANTEIL = 0.05
#: N-881 Teil 3: absolute Untergrenze für Zähler ohne Energie-Einheit, in der Einheit des Felds (2 km, 2 Ladevorgänge,
#: 2 Starts, 2 Betriebsstunden) — Vorschlag der Bau-Sitzung, die Drift-Regel hat keine.
MONATSWERT_HA_UNTERGRENZE_OHNE_KWH = 2.0


def monatswert_weicht_von_ha_ab(gespeichert: Optional[float], ha: Optional[float], *, energie: bool = True) -> bool:
    """Weicht der gespeicherte Monatswert vom Wert aus Home Assistant ab (absolute **und** relative Schwelle)? ``energie``:
    das Feld zählt kWh (sonst gilt ``MONATSWERT_HA_UNTERGRENZE_OHNE_KWH``). Fehlt einer: nein."""
    d = abweichung_kwh(gespeichert, ha)
    if d is None:
        return False
    grenze = MONATSWERT_HA_SCHWELLE_KWH if energie else MONATSWERT_HA_UNTERGRENZE_OHNE_KWH
    groesser = max(abs(float(gespeichert)), abs(float(ha)))
    return abs(d) >= grenze and groesser > 0 and abs(d) / groesser >= MONATSWERT_HA_SCHWELLE_ANTEIL


__all__ = ["MONATSWERT_HA_SCHWELLE_ANTEIL", "MONATSWERT_HA_SCHWELLE_KWH", "MONATSWERT_HA_UNTERGRENZE_OHNE_KWH",
           "MONATSWERT_TOLERANZ_KWH", "abweichung_kwh", "monatswert_weicht_ab", "monatswert_weicht_von_ha_ab"]
