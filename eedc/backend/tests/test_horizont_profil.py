"""Horizontprofil — Lesart, Senden, Einlesen und der Daten-Checker-Befund für alte Uploads (12.12.2026).

Reine Funktionen (``services/horizont_profil.py``) mit kurzen, gebauten Textstücken; keine Testwelt, kein Netz. Die
gemessenen Antworten von PVGIS stehen im Bau-Bericht ``BAU-N871-N872-HORIZONTPROFIL-2026-12-12.md``; hier steht ihre Form.
"""

import json
from types import SimpleNamespace

import pytest

from backend.services import horizont_profil as hp
from backend.services.daten_checker.horizontprofil import HorizontprofilChecks

# Ein Profil in der Achse von PVGIS (0 = Süd): Höhe = 10° im Osten (A = −90), sonst 2°.
_A = [-180 + 7.5 * i for i in range(49)]


def _hoehe_pvgis(a: float) -> float:
    return 10.0 if a == -90 else 2.0


def _pvgis_basic() -> str:
    # Text-Ausgabe von printhorizon: kein Kopf, sechs Spalten (A, H_hor, A_sun Winter, H_sun Winter, A_sun Sommer, H_sun Sommer).
    return "\n".join(f"{a:.1f}\t{_hoehe_pvgis(a):.1f}\t0.0\t0.0\t0.0\t0.0" for a in _A) + "\n"


def _pvgis_csv() -> str:
    kopf = "Latitude (decimal degrees):\t47.268\nA: Azimuth (0 = S, 90 = W, -90 = E) (degree)\nA\tH_hor\n"
    return kopf + "\n".join(f"{a:.1f}\t{_hoehe_pvgis(a):.1f}" for a in _A) + "\n\nPVGIS (c) European Union\n"


def _pvgis_json() -> str:
    return json.dumps({"outputs": {"horizon_profile": [{"A": a, "H_hor": _hoehe_pvgis(a)} for a in _A]}})


def _ab_nord_48() -> list[float]:
    # Dasselbe Profil ab Nord: Osten (A = −90) liegt bei 90° ab Nord = Index 12 im 7,5°-Raster.
    return [10.0 if i == 12 else 2.0 for i in range(48)]


def test_lesart_senden_und_status_der_gespeicherten_liste():
    """N-871: die alte 49er-Antwort (erster = letzter) wird ohne den doppelten Endpunkt gesendet und gelesen; 48 Werte und
    jede andere Liste unverändert. Gegenprobe: 49 Werte mit verschiedenem Anfang und Ende bleiben 49."""
    alt49 = _ab_nord_48() + [2.0]
    assert hp.wirksame_werte(alt49) == _ab_nord_48()
    assert hp.userhorizon_param(alt49) == hp.userhorizon_param(_ab_nord_48())
    assert hp.userhorizon_param(_ab_nord_48()).split(",")[12] == "10.0"
    assert len(hp.userhorizon_param(_ab_nord_48()).split(",")) == 48
    assert hp.userhorizon_param(None) is None and hp.userhorizon_param([]) is None
    # Richtungen in der Lage, in der PVGIS rechnet: 48 Werte → 7,5°-Schritte ab Nord.
    r = hp.richtungen(alt49)
    assert len(r) == 48 and r[1][0] == 7.5 and r[12] == (90.0, 10.0)
    # Gegenprobe: ein 49er ohne gleichen Endpunkt ist keine alte Antwort.
    anders = list(range(49))
    assert len(hp.wirksame_werte(anders)) == 49


@pytest.mark.parametrize("inhalt,name", [
    (_pvgis_basic(), "horizon.txt"), (_pvgis_csv(), "horizon.csv"), (_pvgis_json(), "horizon.json"),
    ("\n".join(f"{h:.1f}" for h in _ab_nord_48()) + "\n", "upload.txt"),
])
def test_upload_pvgis_ausgaben_und_upload_format_ergeben_das_abgerufene_profil(inhalt, name):
    """N-872: die Horizont-Ausgabe von PVGIS (Achse 0 = Süd; Text, CSV, JSON) und das Upload-Format von PVGIS (eine Höhe je
    Zeile ab Nord) ergeben dieselben 48 Werte wie der Abruf. Gegenprobe im nächsten Test: Achse nicht umgerechnet."""
    assert hp.lies_datei(inhalt, name) == _ab_nord_48()
    assert hp.aus_pvgis_profil(json.loads(_pvgis_json())["outputs"]["horizon_profile"]) == _ab_nord_48()


def test_upload_azimut_hoehe_ab_nord_linear_und_ablehnungen():
    """«Azimut Höhe» ab Nord in eigenen Richtungen: linear auf 1° (360 Werte), die Richtungen der Datei bleiben, wo sie
    stehen. Mehrdeutiges wird mit Meldung abgelehnt, nie still anders gelesen."""
    werte = hp.lies_datei("# Az El\n0 0\n90 20\n180 10\n270 0\n", "eigen.txt")
    assert len(werte) == 360
    assert (werte[0], werte[45], werte[90], werte[135], werte[180], werte[270], werte[315]) == (0, 10, 20, 15, 10, 0, 0)
    # Gegenprobe zur PVGIS-Achse: «90 20» als PVGIS-Ausgabe gelesen (90 = West) läge bei 270° ab Nord, nicht bei 90°.
    gedreht = hp._auf_raster(hp._von_pvgis_achse([(-180, 0), (-90, 0), (0, 10), (90, 20)]))
    assert (gedreht[90], gedreht[270]) == (0, 20) and werte[90] == 20
    # Semikolon mit Dezimalkomma geht.
    assert len(hp.lies_datei("0;1,5\n90;2,5\n180;3\n270;0,5\n")) == 360
    for inhalt, name, grund in [
        ("0,5\n1,5\n2,5\n3,5\n", None, "Dezimalpunkt"),
        ("-90 5\n0 3\n90 5\n180 1\n", None, "unter 0°"),
        ("0 1\n180 2\n90 3\n270 4\n", None, "steigen nicht"),
        ("0 1\n90 2\n180 3\n270 4\n360 5\n", None, "zwei verschiedene Höhen"),
        ("0 1\n90 2\n", None, "Zu wenige"),
        ("0 1 2\n90 2\n180 3\n270 4\n", None, "unterschiedlich viele"),
        ("0 1\n90 2\n180 3\n270 4\n", "profil.hor", ".hor"),
        ('{"outputs": {}}', None, "keine Horizont-Ausgabe"),
    ]:
        with pytest.raises(hp.HorizontDateiFehler) as e:
            hp.lies_datei(inhalt, name)
        assert grund in str(e.value) and "Azimut ab Nord (0°)" in str(e.value), (inhalt, str(e.value))


def test_befund_alte_datei_trifft_nur_alte_uploads():
    """Daten-Checker ``horizontprofil_alte_datei``: trifft ein Profil in einer Gestalt, die eedc seit 12.12.2026 nicht mehr
    speichert (alter Upload, hier 25 Punkte), nicht den neuen Upload (48 bzw. 360), nicht den alten Abruf (49, erster =
    letzter), nicht ohne Profil. Gegenprobe: ein 49er mit verschiedenem Anfang und Ende ist ein alter Upload."""
    pruefer = HorizontprofilChecks()

    def befund(werte):
        return pruefer._check_horizontprofil_alte_datei(SimpleNamespace(horizont_daten=werte))

    alt25 = [float(i % 7) for i in range(25)]
    [e] = befund(alt25)
    assert e.code == "horizontprofil_alte_datei" and e.werte == {"punkte": 25}
    assert e.ziel is not None and "25 Punkte" in e.details
    for neu in (hp.lies_datei(_pvgis_basic()), hp.lies_datei("0 0\n90 20\n180 10\n270 0\n"), _ab_nord_48() + [2.0], None, []):
        assert befund(neu) == [], neu
    assert len(befund([1.0] + [2.0] * 48)) == 1
