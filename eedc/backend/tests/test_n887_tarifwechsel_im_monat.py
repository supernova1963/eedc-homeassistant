"""N-887 (GitHub #455): ein Tarif mit anderem Bezugspreis beginnt mitten im Monat.

Der Monat rechnet weiter mit dem Tarif vom Monatsersten (ADR-002/P8). Der Anwender braucht das Feld «Ø Strompreis», einen
Vorschlag dazu und einen Befund, der den Monat nennt — alle drei aus einer Definition (``services/tarifwechsel.py``).
"""

from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from backend.api.routes.monatsabschluss.views import get_monatsabschluss
from backend.models import Anlage, Monatsdaten, Strompreis
from backend.models.strompreis import StrompreisZeitfenster
from backend.models.tages_energie_profil import TagesEnergieProfil
from backend.services.daten_checker import DatenChecker
from backend.services.tarifwechsel import tarifwechsel_im_monat

FELD = "netzbezug_durchschnittspreis_cent"


def _tarif(ab: date, cent: float, bis: date | None = None, **kw) -> Strompreis:
    kw.setdefault("verwendung", "allgemein")
    return Strompreis(gueltig_ab=ab, gueltig_bis=bis, netzbezug_arbeitspreis_cent_kwh=cent,
                      einspeiseverguetung_cent_kwh=8.0, **kw)


ALT = date(2025, 1, 1)
FENSTER = dict(zeitfenster=[StrompreisZeitfenster(von_stunde=22, bis_stunde=6, wochentage="0,1,2,3,4,5,6",
                                                  arbeitspreis_cent_kwh=20.0)])


@pytest.mark.parametrize("fall, tarife, grenzen", [
    ("wechsel zur Monatsmitte", [_tarif(ALT, 31.5), _tarif(date(2026, 11, 16), 40.0)], [1, 16]),
    ("alter Tarif am Vortag beendet", [_tarif(ALT, 31.5, date(2026, 11, 15)), _tarif(date(2026, 11, 16), 40.0)], [1, 16]),
    ("zwei Wechsel", [_tarif(ALT, 31.5), _tarif(date(2026, 11, 10), 40.0), _tarif(date(2026, 11, 20), 35.0)], [1, 10, 20]),
    ("fest zu dynamisch, gleicher Preis", [_tarif(ALT, 30.0), _tarif(date(2026, 11, 16), 30.0, vertragsart="dynamisch")], [1, 16]),
    ("Zeitfenster kommt dazu", [_tarif(ALT, 30.0), _tarif(date(2026, 11, 16), 30.0, **FENSTER)], [1, 16]),
    ("Wechsel am Monatsersten", [_tarif(ALT, 31.5), _tarif(date(2026, 11, 1), 40.0)], None),
    ("gleicher Bezugspreis, anderer Name", [_tarif(ALT, 31.5), _tarif(date(2026, 11, 16), 31.5, tarifname="Neu")], None),
    ("erster Tarif überhaupt", [_tarif(date(2026, 11, 16), 40.0)], None),
    ("nur der Wärmepumpen-Tarif wechselt",
     [_tarif(ALT, 31.5), _tarif(date(2026, 11, 16), 24.0, verwendung="waermepumpe")], None),
    ("anderer Monat", [_tarif(ALT, 31.5), _tarif(date(2026, 10, 16), 40.0)], None),
], ids=lambda x: x if isinstance(x, str) else "")
def test_definition(fall, tarife, grenzen):
    wechsel = tarifwechsel_im_monat(tarife, 2026, 11)
    assert (None if wechsel is None else [a.von.day for a in wechsel.abschnitte]) == grenzen


HEUTE = date(2026, 12, 23)


def _befunde(tarife, monate, heute=HEUTE):
    anlage = SimpleNamespace(strompreise=tarife)
    return [(e.schwere, e.ziel.params["erfassen"], e.ziel.params["feld"])
            for e in DatenChecker(None)._check_tarifwechsel_im_monat(anlage, monate, heute=heute)
            if e.code == "tarifwechsel_im_monat"]


def test_befund_schwere_ziel_und_stille():
    tarife = [_tarif(ALT, 31.5), _tarif(date(2026, 11, 16), 40.0), _tarif(date(2026, 12, 14), 33.0)]
    ohne = Monatsdaten(jahr=2026, monat=11)
    mit = Monatsdaten(jahr=2026, monat=11, netzbezug_durchschnittspreis_cent=36.0)
    dezember = ("info", "2026-12", FELD)
    # vergangener Monat ohne Ø: Warnung; laufender Monat: Auskunft
    assert _befunde(tarife, [ohne]) == [("warning", "2026-11", FELD), dezember]
    # mit eingetragenem Ø verschwindet der Befund
    assert _befunde(tarife, [mit]) == [dezember]
    # der letzte vergangene Monat ist noch nicht erfasst: der Abschluss steht an, keine Warnung
    assert _befunde(tarife, []) == [("info", "2026-11", FELD), dezember]
    # ein älterer Monat ganz ohne Monatszeile bleibt still
    assert _befunde(tarife[:2], [], heute=date(2027, 3, 5)) == []
    assert _befunde([_tarif(ALT, 31.5)], [ohne]) == []


async def _welt(db, *, wp_tarif: bool = False) -> int:
    """November 2026: Tarif 31,5 → 40,0 ct am 16.; je Tag 24 Stunden, bis zum 15. 2 kWh/Tag × 1, danach × 3."""
    anlage = Anlage(anlagenname="Wechsel", leistung_kwp=10.0)
    db.add(anlage)
    await db.flush()
    db.add_all([_tarif(ALT, 31.5, anlage_id=anlage.id), _tarif(date(2026, 11, 16), 40.0, anlage_id=anlage.id)])
    if wp_tarif:
        db.add(_tarif(ALT, 24.0, anlage_id=anlage.id, verwendung="waermepumpe"))
    for n in range(30):
        tag = date(2026, 11, 1) + timedelta(days=n)
        db.add_all(TagesEnergieProfil(anlage_id=anlage.id, datum=tag, stunde=h, netzbezug_kw=0.25 if n < 15 else 0.75)
                   for h in range(24))
    await db.flush()
    return anlage.id


async def _feld(db, anlage_id, monat=11):
    antwort = await get_monatsabschluss(anlage_id=anlage_id, jahr=2026, monat=monat, db=db)
    return next((f for f in antwort.basis_felder if f.feld == FELD), None)


def _nach_tagen(feld):
    return [v for v in feld.vorschlaege if v.beschreibung.startswith("Tarifwechsel")]


@pytest.mark.asyncio
async def test_route_feld_und_vorschlag(db):
    anlage_id = await _welt(db)

    # Monat ohne Wechsel: kein Feld (#392: ein Feld, das nichts bewirken soll, lädt zum Falschausfüllen ein)
    assert await _feld(db, anlage_id, monat=10) is None

    feld = await _feld(db, anlage_id)
    vorschlag, = _nach_tagen(feld)
    # 15 × 6 kWh × 31,5 ct + 15 × 18 kWh × 40 ct, geteilt durch 360 kWh
    assert vorschlag.wert == pytest.approx(37.88, abs=0.005)
    assert vorschlag.vorgabe is False, "angeboten, nicht vorausgefüllt (Entscheid Gernot 23.12.2026)"
    assert "90,0 kWh (01.11.–15.11.) × 31,50 ct" in vorschlag.beschreibung
    assert "270,0 kWh (16.11.–30.11.) × 40,00 ct" in vorschlag.beschreibung

    # Ein Tag ohne Netzbezug: kein Vorschlag, das Feld bleibt
    zeilen = (await db.execute(TagesEnergieProfil.__table__.delete().where(
        TagesEnergieProfil.datum == date(2026, 11, 20)))).rowcount
    assert zeilen == 24
    db.expire_all()
    feld = await _feld(db, anlage_id)
    assert feld is not None and _nach_tagen(feld) == []

    # Ein gespeicherter Ø bleibt auch in einem Monat ohne Wechsel erreichbar
    db.add(Monatsdaten(anlage_id=anlage_id, jahr=2026, monat=10, einspeisung_kwh=1.0, netzbezug_kwh=2.0,
                       netzbezug_durchschnittspreis_cent=36.0))
    await db.flush()
    assert (await _feld(db, anlage_id, monat=10)).aktueller_wert == 36.0


@pytest.mark.asyncio
async def test_route_kein_vorschlag_bei_eigenem_waermepumpen_tarif(db):
    """Der Netzbezug des Hauszählers trägt dann auch Strom, der nicht zum allgemeinen Tarif abgerechnet wird."""
    feld = await _feld(db, await _welt(db, wp_tarif=True))
    assert feld is not None and _nach_tagen(feld) == []
