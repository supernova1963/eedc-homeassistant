"""Nachtrag N8 (28.11.2026): die Netz-Ladung einer Wallbox-Monatszeile folgt «Ladung» und «Ladung PV».

Das Formular der Wallbox kennt kein Netz-Feld; eine gespeicherte ``ladung_netz_kwh`` blieb beim Speichern stehen, und
*Cockpit → Monat* (PV + Netz, ``get_emob_pv_netz_kwh``) zeigte eine andere Ladung als das Wallbox-Dashboard. Der
Baustein ``services/emob_netz_rest.py`` zieht sie an vier Schreibwegen als Rest nach — je Fall eine Zahl.

Schwesterdateien: ``test_monatsabschluss_sonstige_loeschen.py`` (Wizard-Speichern), ``test_n578_wp_gesamtwert.py``
(Formular «Monatsdaten», ``_save_investitionen_monatsdaten``), ``test_import_writer.py`` (Import-Schreiber),
``test_emob_ladeanteil.py`` (Leser der Aufteilung).
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import BackgroundTasks
from sqlalchemy import select

from backend.api.routes.ha_statistics_import import _schreibe_geraetewerte
from backend.api.routes.monatsabschluss.wizard import (
    FeldWert,
    InvestitionWerte,
    MonatsabschlussInput,
    save_monatsabschluss,
)
from backend.api.routes.monatsdaten import _save_investitionen_monatsdaten
from backend.core.berechnungen.pv_anteil_ladung import netzladung_als_rest_kwh
from backend.core.field_definitions import get_emob_pv_netz_kwh
from backend.models import Anlage, Investition, InvestitionMonatsdaten
from backend.services.import_writer import upsert_investition_monatsdaten_with_provenance

JAHR, MONAT = 2025, 11


async def _geraet(db, typ: str = "wallbox", zeile: dict | None = None) -> tuple[Anlage, Investition]:
    anlage = Anlage(anlagenname="N8", leistung_kwp=10.0)
    db.add(anlage)
    await db.flush()
    inv = Investition(anlage_id=anlage.id, typ=typ, bezeichnung=typ, anschaffungsdatum=date(2024, 1, 1))
    db.add(inv)
    await db.flush()
    if zeile is not None:
        db.add(InvestitionMonatsdaten(investition_id=inv.id, jahr=JAHR, monat=MONAT, verbrauch_daten=dict(zeile)))
    await db.commit()
    return anlage, inv


async def _zeile(db, inv_id: int) -> dict:
    imd = (await db.execute(
        select(InvestitionMonatsdaten).where(InvestitionMonatsdaten.investition_id == inv_id)
    )).scalar_one()
    await db.refresh(imd)
    return dict(imd.verbrauch_daten or {})


async def _abschluss(db, anlage: Anlage, inv: Investition, **felder: float) -> None:
    daten = MonatsabschlussInput(
        einspeisung_kwh=50.0, netzbezug_kwh=100.0,
        investitionen=[InvestitionWerte(
            investition_id=inv.id, felder=[FeldWert(feld=k, wert=v) for k, v in felder.items()],
        )],
    )
    res = await save_monatsabschluss(
        anlage_id=anlage.id, jahr=JAHR, monat=MONAT, daten=daten, background_tasks=BackgroundTasks(), db=db,
    )
    assert res.success


_PROD_11_2025 = {"ladung_kwh": 115.0, "ladung_pv_kwh": 40.0, "ladung_netz_kwh": 75.0}


def test_rest_ist_nie_negativ():
    assert netzladung_als_rest_kwh(164.9, 40.0) == pytest.approx(124.9)
    assert netzladung_als_rest_kwh(30.0, 40.0) == 0.0


async def test_monatsabschluss_zieht_netz_nach(db):
    """Produktiv-Kopie 11/2025: 115,0 / 40,0 / 75,0, gespeichert 164,9 ⇒ Netz 124,9; Cockpit-Leser 40,0 + 124,9."""
    anlage, inv = await _geraet(db, zeile=_PROD_11_2025)
    await _abschluss(db, anlage, inv, ladung_kwh=164.9, ladung_pv_kwh=40.0)
    z = await _zeile(db, inv.id)
    assert z["ladung_netz_kwh"] == pytest.approx(124.9)
    pv, netz = get_emob_pv_netz_kwh(z)
    assert (pv, netz) == (pytest.approx(40.0), pytest.approx(124.9))
    assert pv + netz == pytest.approx(z["ladung_kwh"])


async def test_formular_monatsdaten_zieht_netz_nach(db):
    _, inv = await _geraet(db, zeile=_PROD_11_2025)
    await _save_investitionen_monatsdaten(db, {str(inv.id): {"ladung_kwh": 164.9, "ladung_pv_kwh": 40.0}}, JAHR, MONAT)
    await db.commit()
    z = await _zeile(db, inv.id)
    assert z["ladung_netz_kwh"] == pytest.approx(124.9)
    pv, netz = get_emob_pv_netz_kwh(z)
    assert (pv, netz) == (pytest.approx(40.0), pytest.approx(124.9))
    assert pv + netz == pytest.approx(z["ladung_kwh"])


async def test_statistik_import_ueberschreibt_ladung(db):
    """«überschreiben» gesetzt; ``netzbezug_eigener_tarif_kwh`` bleibt, wie er ist."""
    _, inv = await _geraet(db, zeile={**_PROD_11_2025, "netzbezug_eigener_tarif_kwh": 12.0})
    await _schreibe_geraetewerte(db, inv.id, "wallbox", JAHR, MONAT, {"ladung_kwh": 164.9}, True)
    await db.commit()
    z = await _zeile(db, inv.id)
    assert z["ladung_netz_kwh"] == pytest.approx(124.9)
    assert z["netzbezug_eigener_tarif_kwh"] == 12.0


async def test_import_schreiber_ueberschreibt_ladung(db):
    _, inv = await _geraet(db, zeile=_PROD_11_2025)
    await upsert_investition_monatsdaten_with_provenance(
        db, investition_id=inv.id, jahr=JAHR, monat=MONAT, verbrauch_daten={"ladung_kwh": 164.9},
        source="manual:csv_import", writer="test_n8", ueberschreiben=True,
    )
    await db.commit()
    assert (await _zeile(db, inv.id))["ladung_netz_kwh"] == pytest.approx(124.9)


async def test_erneutes_speichern_heilt_bestandszeile(db):
    """Produktiv-Kopie 03/2026: 239,8 / 82,1 / 83,33, unverändert gespeichert ⇒ Netz 157,7."""
    anlage, inv = await _geraet(db, zeile={"ladung_kwh": 239.8, "ladung_pv_kwh": 82.1, "ladung_netz_kwh": 83.33})
    await _abschluss(db, anlage, inv, ladung_kwh=239.8, ladung_pv_kwh=82.1)
    assert (await _zeile(db, inv.id))["ladung_netz_kwh"] == pytest.approx(157.7)


async def test_pv_geleert_leert_netz(db):
    _, inv = await _geraet(db, zeile=_PROD_11_2025)
    await _save_investitionen_monatsdaten(db, {str(inv.id): {"ladung_kwh": 164.9, "ladung_pv_kwh": None}}, JAHR, MONAT)
    await db.commit()
    z = await _zeile(db, inv.id)
    assert z.get("ladung_netz_kwh") is None
    assert get_emob_pv_netz_kwh(z) == (0.0, pytest.approx(164.9))


async def test_pv_ueber_ladung_ergibt_netz_null(db):
    anlage, inv = await _geraet(db, zeile=_PROD_11_2025)
    await _abschluss(db, anlage, inv, ladung_kwh=30.0)
    assert (await _zeile(db, inv.id))["ladung_netz_kwh"] == 0.0


async def test_ohne_gespeicherte_netz_zahl_kein_schluessel(db):
    anlage, inv = await _geraet(db, zeile={"ladung_kwh": 115.0, "ladung_pv_kwh": 40.0})
    await _abschluss(db, anlage, inv, ladung_kwh=164.9, ladung_pv_kwh=40.0)
    z = await _zeile(db, inv.id)
    assert "ladung_netz_kwh" not in z
    assert z["ladung_kwh"] == 164.9


async def test_eigene_netz_zahl_bleibt_wie_geliefert(db):
    _, inv = await _geraet(db, zeile=_PROD_11_2025)
    await upsert_investition_monatsdaten_with_provenance(
        db, investition_id=inv.id, jahr=JAHR, monat=MONAT,
        verbrauch_daten={"ladung_kwh": 164.9, "ladung_pv_kwh": 40.0, "ladung_netz_kwh": 100.0},
        source="manual:csv_import", writer="test_n8", ueberschreiben=True,
    )
    await db.commit()
    assert (await _zeile(db, inv.id))["ladung_netz_kwh"] == 100.0


async def test_e_auto_zeile_bleibt_unberuehrt(db):
    anlage, inv = await _geraet(db, typ="e-auto", zeile={**_PROD_11_2025, "km_gefahren": 800.0})
    await _abschluss(db, anlage, inv, km_gefahren=800.0, ladung_kwh=164.9, ladung_pv_kwh=40.0)
    assert (await _zeile(db, inv.id))["ladung_netz_kwh"] == 75.0
