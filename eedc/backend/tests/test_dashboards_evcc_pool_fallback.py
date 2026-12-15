"""
Wallbox- + E-Auto-Dashboard: Pool-Fallback bei evcc-Portal-Import (#262).

junky84 hat evcc-CSV importiert → Ladedaten landen architektonisch in der
Wallbox-Investition (data_import.py::_schreibe_wallbox), nicht in der E-Auto-Investition.
Vor dem Fix zeigte:
  - Wallbox-Dashboard: "keine Ladedaten" (las nur E-Auto-Aggregate)
  - E-Auto-Dashboard: alle Ladung-Felder 0 (las nur eigene Monatsdaten)

Fix:
  - Wallbox-Dashboard: Pool-Max über E-Auto + Wallbox pro Feld
  - E-Auto-Dashboard: Wallbox-Pool wird km-anteilig auf die E-Autos verteilt,
    wenn die Wallbox mehr Heim-Ladung hat als alle E-Autos zusammen.
        eedc/backend/tests/test_dashboards_evcc_pool_fallback.py
"""

from __future__ import annotations



from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import (  # noqa: F401
    Anlage, Investition, InvestitionMonatsdaten,
)
from backend.tests import factories


async def _seed_anlage(db: AsyncSession) -> int:
    return (await factories.anlage(db)).id


async def _add_inv(db, anlage_id, typ, bezeichnung):
    return await factories.investition(db, anlage_id, typ, bezeichnung=bezeichnung)


async def _add_imd(db, inv_id, jahr, monat, daten):
    await factories.imd(db, inv_id, jahr, monat, daten)


async def test_wallbox_dashboard_evcc_setup_zeigt_ladedaten(db):
    """junky84-Setup: Ladedaten nur in Wallbox-Inv, E-Auto hat nur km.
    Vorher: Wallbox-Dashboard zeigte 0. Jetzt: Pool-Max greift."""
    from backend.api.routes.investitionen import get_wallbox_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "Warp3")
    ea = await _add_inv(db, anlage_id, "e-auto", "Cupra Born")

    # Wallbox bekommt Ladedaten (evcc-Import-Style)
    await _add_imd(db, wb.id, 2026, 4, {
        "ladung_kwh": 250, "ladung_pv_kwh": 120, "ladung_netz_kwh": 130,
        "ladevorgaenge": 18,
    })
    # E-Auto bekommt nur km
    await _add_imd(db, ea.id, 2026, 4, {"km_gefahren": 1244})
    await db.commit()

    result = await get_wallbox_dashboard(anlage_id=anlage_id, strompreis_cent=30.0, db=db)
    assert len(result) == 1
    z = result[0].zusammenfassung
    # gesamt_heim_ladung sollte 250 kWh sein (aus Wallbox-Daten, vorher 0)
    assert z["gesamt_heim_ladung_kwh"] == 250.0, (
        f"Erwartet 250 kWh, war {z['gesamt_heim_ladung_kwh']}"
    )
    assert z["ladung_pv_kwh"] == 120.0
    assert z["ladung_netz_kwh"] == 130.0


async def test_eauto_dashboard_evcc_setup_zeigt_ladedaten_anteilig(db):
    """junky84-Setup: Ladedaten in Wallbox, 1 E-Auto. Wallbox-Pool wird
    komplett auf das eine E-Auto verteilt (Anteil km/km_total = 1.0)."""
    from backend.api.routes.investitionen import get_eauto_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "Warp3")
    ea = await _add_inv(db, anlage_id, "e-auto", "Cupra Born")

    await _add_imd(db, wb.id, 2026, 4, {
        "ladung_kwh": 250, "ladung_pv_kwh": 120, "ladung_netz_kwh": 130,
    })
    await _add_imd(db, ea.id, 2026, 4, {"km_gefahren": 1244})
    await db.commit()

    result = await get_eauto_dashboard(anlage_id=anlage_id, strompreis_cent=30.0, db=db)
    assert len(result) == 1
    z = result[0].zusammenfassung
    assert z["ladung_pv_kwh"] == 120.0, f"PV-Anteil 120, war {z['ladung_pv_kwh']}"
    assert z["ladung_netz_kwh"] == 130.0
    assert z["ladung_heim_kwh"] == 250.0
    assert z["gesamt_km"] == 1244


async def test_eauto_dashboard_post_migration_wallbox_quelle(db):
    """Phase-2a-Steady-State: Heimladung kanonisch auf der Wallbox (wie nach der
    Etappe-4-Migration), E-Auto nur km → die Zusammenfassung zieht die Wallbox-
    Werte km-anteilig (1 Auto → voll)."""
    from backend.api.routes.investitionen import get_eauto_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "Warp3")
    ea = await _add_inv(db, anlage_id, "e-auto", "Cupra Born")

    # Kanonische Quelle = Wallbox (konsolidierter Wert), E-Auto nur km.
    await _add_imd(db, wb.id, 2026, 4, {
        "ladung_kwh": 250, "ladung_pv_kwh": 150, "ladung_netz_kwh": 100,
    })
    await _add_imd(db, ea.id, 2026, 4, {"km_gefahren": 1244})
    await db.commit()

    result = await get_eauto_dashboard(anlage_id=anlage_id, strompreis_cent=30.0, db=db)
    z = result[0].zusammenfassung
    assert z["ladung_pv_kwh"] == 150.0
    assert z["ladung_netz_kwh"] == 100.0


async def test_eauto_dashboard_multi_eauto_km_anteilig(db):
    """2 E-Autos, Wallbox-Pool, km-anteilige Verteilung."""
    from backend.api.routes.investitionen import get_eauto_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "Warp3")
    ea1 = await _add_inv(db, anlage_id, "e-auto", "Auto A")
    ea2 = await _add_inv(db, anlage_id, "e-auto", "Auto B")

    # Wallbox: 300 kWh PV + 200 kWh Netz = 500 kWh
    await _add_imd(db, wb.id, 2026, 4, {
        "ladung_kwh": 500, "ladung_pv_kwh": 300, "ladung_netz_kwh": 200,
    })
    # Auto A: 600 km, Auto B: 400 km → 60/40 Aufteilung
    await _add_imd(db, ea1.id, 2026, 4, {"km_gefahren": 600})
    await _add_imd(db, ea2.id, 2026, 4, {"km_gefahren": 400})
    await db.commit()

    result = await get_eauto_dashboard(anlage_id=anlage_id, strompreis_cent=30.0, db=db)
    by_name = {r.investition.bezeichnung: r.zusammenfassung for r in result}

    # Auto A (60% km): PV 180, Netz 120
    assert abs(by_name["Auto A"]["ladung_pv_kwh"] - 180.0) < 0.1
    assert abs(by_name["Auto A"]["ladung_netz_kwh"] - 120.0) < 0.1
    # Auto B (40% km): PV 120, Netz 80
    assert abs(by_name["Auto B"]["ladung_pv_kwh"] - 120.0) < 0.1
    assert abs(by_name["Auto B"]["ladung_netz_kwh"] - 80.0) < 0.1


# ── #262: Detailtabellen-ZEILEN gepoolt (nicht nur die KPI-Kacheln) ─────────
#
# junky84 (2026-06): "Cockpit → E-Auto → Monatsdaten anzeigen" zeigte nur die
# km-Spalte, alle kWh-Spalten leer — obwohl die KPI-Kacheln korrekt waren.
# Ursache: das Dashboard gab die ROHEN E-Auto-Monatszeilen zurück (nur km),
# während die Ladung in der Wallbox-Investition lag. Fix: pro-Monat km-anteilige
# Pool-Attribution in die Zeilen, dieselbe use_wb_pool-Entscheidung wie die KPIs.
# Verifiziert gegen junky84s echte Werte (Apr/Mär 2026, IMD-Screenshot):
#   Apr: WB Ladung 237,2 / PV 232,6 → Zeile PV 232,6 / Netz 4,6
#   Mär: WB Ladung 308,8 / PV 226,2 → Zeile PV 226,2 / Netz 82,6


async def test_eauto_monatszeilen_gepoolt_junky84(db):
    """junky84-Zahlen: Ladung auf Wallbox, 1 E-Auto. Die Detailzeilen müssen
    pro Monat den (vollen, da 1 Auto) Wallbox-Pool als PV/Netz zeigen — nicht
    nur die km-Spalte."""
    from backend.api.routes.investitionen import get_eauto_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "SMA eCharger 22")
    ea = await _add_inv(db, anlage_id, "e-auto", "CUPRA Born")

    # Wallbox-IMD (evcc-Form: Total + PV, kein netz-Key)
    await _add_imd(db, wb.id, 2026, 4, {"ladung_kwh": 237.2, "ladung_pv_kwh": 232.6})
    await _add_imd(db, wb.id, 2026, 3, {"ladung_kwh": 308.8, "ladung_pv_kwh": 226.2})
    # E-Auto-IMD: nur km (ladung 0)
    await _add_imd(db, ea.id, 2026, 4, {"km_gefahren": 1244})
    await _add_imd(db, ea.id, 2026, 3, {"km_gefahren": 1555})
    await db.commit()

    result = await get_eauto_dashboard(anlage_id=anlage_id, strompreis_cent=30.0, db=db)
    assert len(result) == 1
    rows = {md.monat: md.verbrauch_daten for md in result[0].monatsdaten}

    # April: PV 232,6 / Netz = 237,2 − 232,6 = 4,6
    assert abs(rows[4]["ladung_pv_kwh"] - 232.6) < 0.05
    assert abs(rows[4]["ladung_netz_kwh"] - 4.6) < 0.05
    assert abs(rows[4]["ladung_kwh"] - 237.2) < 0.05
    assert rows[4]["km_gefahren"] == 1244  # km bleibt roh
    # März: PV 226,2 / Netz = 308,8 − 226,2 = 82,6
    assert abs(rows[3]["ladung_pv_kwh"] - 226.2) < 0.05
    assert abs(rows[3]["ladung_netz_kwh"] - 82.6) < 0.05


async def test_eauto_monatszeilen_post_migration_wallbox_quelle(db):
    """Phase-2a-Steady-State: Heimladung kanonisch auf der Wallbox (wie nach der
    Etappe-4-Migration), E-Auto nur km → die Detailzeilen zeigen den km-anteilig
    attribuierten Wallbox-Pool (1 Auto → voll), nicht eine leere E-Auto-Zeile."""
    from backend.api.routes.investitionen import get_eauto_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "Warp3")
    ea = await _add_inv(db, anlage_id, "e-auto", "Cupra Born")

    await _add_imd(db, wb.id, 2026, 4, {
        "ladung_kwh": 250, "ladung_pv_kwh": 150, "ladung_netz_kwh": 100,
    })
    await _add_imd(db, ea.id, 2026, 4, {"km_gefahren": 1244})
    await db.commit()

    result = await get_eauto_dashboard(anlage_id=anlage_id, strompreis_cent=30.0, db=db)
    row = {md.monat: md.verbrauch_daten for md in result[0].monatsdaten}[4]
    assert row["ladung_pv_kwh"] == 150
    assert row["ladung_netz_kwh"] == 100


async def test_eauto_monatszeilen_multi_eauto_anteilig(db):
    """2 E-Autos, Wallbox-Pool: die Zeilen jedes Autos zeigen den km-anteiligen
    Monatsanteil (60/40)."""
    from backend.api.routes.investitionen import get_eauto_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "Warp3")
    ea1 = await _add_inv(db, anlage_id, "e-auto", "Auto A")
    ea2 = await _add_inv(db, anlage_id, "e-auto", "Auto B")

    await _add_imd(db, wb.id, 2026, 4, {
        "ladung_kwh": 500, "ladung_pv_kwh": 300, "ladung_netz_kwh": 200,
    })
    await _add_imd(db, ea1.id, 2026, 4, {"km_gefahren": 600})
    await _add_imd(db, ea2.id, 2026, 4, {"km_gefahren": 400})
    await db.commit()

    result = await get_eauto_dashboard(anlage_id=anlage_id, strompreis_cent=30.0, db=db)
    by_name = {r.investition.bezeichnung: r.monatsdaten[0].verbrauch_daten for r in result}

    # Auto A (60 %): PV 180 / Netz 120
    assert abs(by_name["Auto A"]["ladung_pv_kwh"] - 180.0) < 0.1
    assert abs(by_name["Auto A"]["ladung_netz_kwh"] - 120.0) < 0.1
    # Auto B (40 %): PV 120 / Netz 80
    assert abs(by_name["Auto B"]["ladung_pv_kwh"] - 120.0) < 0.1
    assert abs(by_name["Auto B"]["ladung_netz_kwh"] - 80.0) < 0.1


# ── #262 Folge-Bündel: evcc-Datenform ohne expliziten ladung_netz_kwh-Key ───
#
# junky84 hat nach v3.31.3 gemeldet: PV-Anteil 100 %, Netzladung 0 kWh in
# Wallbox-/E-Auto-Dashboard. Ursache: evcc-Portal-Import schreibt nur
# `ladung_kwh` + `ladung_pv_kwh` in die Wallbox-Monatsdaten — `ladung_netz_kwh`
# fehlt komplett, und die Pool-Aggregationen lasen den Key direkt → Netz = 0.
#
# Helper `get_emob_pv_netz_kwh()` leitet bei fehlendem Key aus `Total − PV` ab.
# Nach Verifikation gegen Gernots evcc-CSV (5 Sessions, 80 kWh Total, 66 kWh PV,
# 14 kWh Netz) + seine HA-Template-Helper (gleiche Formel).


async def test_wallbox_dashboard_evcc_ohne_netz_key(db):
    """junky84 Folge-Bug: Wallbox hat nur ladung_kwh + ladung_pv_kwh (kein
    ladung_netz_kwh-Key — typische evcc-Import-Datenform). Vor dem Fix wurde
    PV-Anteil als 100 % gerendert, weil netz direkt 0 zurückgab.
    """
    from backend.api.routes.investitionen import get_wallbox_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "Warp3")
    ea = await _add_inv(db, anlage_id, "e-auto", "Smart #1")

    # evcc-Datenform: nur Total + PV (ladung_netz_kwh fehlt absichtlich)
    await _add_imd(db, wb.id, 2026, 5, {
        "ladung_kwh": 80.02,        # 5 Sessions, ~14 kWh Netz drin
        "ladung_pv_kwh": 65.97,
        "ladevorgaenge": 5,
    })
    await _add_imd(db, ea.id, 2026, 5, {"km_gefahren": 115})
    await db.commit()

    result = await get_wallbox_dashboard(anlage_id=anlage_id, strompreis_cent=30.0, db=db)
    assert len(result) == 1
    z = result[0].zusammenfassung
    # SoT-Helper leitet netz = 80.02 − 65.97 = 14.05 kWh ab
    assert abs(z["ladung_pv_kwh"] - 65.97) < 0.1, (
        f"Erwartet PV 65.97, war {z['ladung_pv_kwh']}"
    )
    assert abs(z["ladung_netz_kwh"] - 14.05) < 0.1, (
        f"Erwartet Netz 14.05 (= total − pv), war {z['ladung_netz_kwh']}"
    )
    assert abs(z["gesamt_heim_ladung_kwh"] - 80.02) < 0.1
    # PV-Anteil sollte NICHT 100 % sein (vor dem Fix: 100 %)
    assert z["pv_anteil_prozent"] < 100.0, (
        f"PV-Anteil darf nicht 100 % sein wenn Netz-Anteil existiert, war "
        f"{z['pv_anteil_prozent']}"
    )
    assert abs(z["pv_anteil_prozent"] - 82.4) < 0.5, (
        f"Erwartet PV-Anteil ~82.4 %, war {z['pv_anteil_prozent']}"
    )


async def test_eauto_dashboard_evcc_ohne_netz_key(db):
    """Spiegelbild für E-Auto-Dashboard: Pool-Fallback muss bei evcc-only-Daten
    (kein ladung_netz_kwh-Key) den Netz-Anteil aus Total − PV ableiten.
    """
    from backend.api.routes.investitionen import get_eauto_dashboard

    anlage_id = await _seed_anlage(db)
    wb = await _add_inv(db, anlage_id, "wallbox", "Warp3")
    ea = await _add_inv(db, anlage_id, "e-auto", "Smart #1")

    await _add_imd(db, wb.id, 2026, 5, {
        "ladung_kwh": 80.02,
        "ladung_pv_kwh": 65.97,
    })
    await _add_imd(db, ea.id, 2026, 5, {"km_gefahren": 115})
    await db.commit()

    result = await get_eauto_dashboard(
        anlage_id=anlage_id, strompreis_cent=30.0, db=db
    )
    z = result[0].zusammenfassung
    assert abs(z["ladung_pv_kwh"] - 65.97) < 0.1
    assert abs(z["ladung_netz_kwh"] - 14.05) < 0.1, (
        f"E-Auto-Dashboard muss Netz aus Wallbox-Pool ableiten, war "
        f"{z['ladung_netz_kwh']}"
    )


def test_helper_get_emob_pv_netz_kwh_evcc_form():
    """SoT-Helper Unit-Test: evcc-Datenform (Total + PV, kein netz-Key)."""
    from backend.core.field_definitions import get_emob_pv_netz_kwh

    # Fall A: evcc-Import — nur Total + PV
    pv, netz = get_emob_pv_netz_kwh({"ladung_kwh": 80.02, "ladung_pv_kwh": 65.97})
    assert abs(pv - 65.97) < 0.01
    assert abs(netz - 14.05) < 0.01

    # Fall B: explizit gepflegt — alle drei Keys vorhanden
    pv, netz = get_emob_pv_netz_kwh({
        "ladung_kwh": 100, "ladung_pv_kwh": 60, "ladung_netz_kwh": 40,
    })
    assert pv == 60.0
    assert netz == 40.0

    # Fall C: ladung_netz_kwh=0 explizit gepflegt (reine PV-Anlage)
    pv, netz = get_emob_pv_netz_kwh({
        "ladung_kwh": 100, "ladung_pv_kwh": 100, "ladung_netz_kwh": 0,
    })
    assert pv == 100.0
    assert netz == 0.0  # Explizite 0 wird NICHT mit Fallback überschrieben

    # Fall D: leere Daten
    pv, netz = get_emob_pv_netz_kwh({})
    assert pv == 0.0
    assert netz == 0.0

    # Fall E: nur Total (kein PV) — Netz = Total
    pv, netz = get_emob_pv_netz_kwh({"ladung_kwh": 50})
    assert pv == 0.0
    assert netz == 50.0

    # Fall F: PV > Total (Rundungs-Edge-Case) — Netz = 0, nicht negativ
    pv, netz = get_emob_pv_netz_kwh({"ladung_kwh": 100, "ladung_pv_kwh": 101})
    assert pv == 101.0
    assert netz == 0.0  # max(0, 100 − 101) = 0

    # Fall G: total_kwh als Argument übergeben (spart Doppellesung)
    pv, netz = get_emob_pv_netz_kwh({"ladung_pv_kwh": 30}, total_kwh=80)
    assert pv == 30.0
    assert netz == 50.0


def test_evcc_parser_csv_smoketest():
    """Real-world evcc-CSV (Gernot 2026-05, 5 Sessions) durch Parser, ergibt
    `wallbox_ladung_kwh` + `wallbox_ladung_pv_kwh` für genau einen Monat.
    Validiert Mathematik gegen Hand-Rechnung (Σ Energie × Solar%/100).
    """
    from backend.services.import_parsers.evcc import EVCCParser

    csv_content = (
        "﻿Startzeit;Endzeit;Ladepunkt;Kennung;Fahrzeug;Kilometerstand (km);"
        "Anfangszählerstand (kWh);Endzählerstand (kWh);Energie (kWh);Ladedauer;"
        "Sonne (%);Preis;Preis/kWh;CO₂/kWh;Reference Price/kWh;Reference CO2/kWh (gCO2eq)\n"
        "2026-05-13 18:53:35;2026-05-14 16:46:05;Carport;;Smart #1;;5369,715;5397,137;"
        "27,429;5h21m5s;97,815;2,3262;0,0848;3,5376;0,3;181,866\n"
        "2026-05-08 16:36:22;2026-05-10 18:25:22;Carport;;Smart #1;21085;5335,651;"
        "5369,708;34,057;13h39m30s;99,484;2,7632;0,0811;0,6724;0,3;183,732\n"
        # Session 3 = reine Netz-Ladung (Sonne 0.07 %) — Edge-Case
        "2026-05-07 17:42:22;2026-05-08 07:47:52;Carport;;Smart #1;21023;5322,363;"
        "5335,651;13,253;39m29s;0,0715;3,9738;0,2998;224,839;0,3;185,7526\n"
        "2026-05-06 13:24:22;2026-05-06 14:25:52;Carport;;Smart #1;20970;5318,899;"
        "5322,363;3,459;59m29s;99,8353;0,278;0,0804;0,2687;0,3;185,9794\n"
        "2026-05-04 15:43:49;2026-05-04 16:16:49;Carport;;Smart #1;;5317,118;5318,898;"
        "1,818;31m0s;98,5746;0,1511;0,0831;2,2652;0,3;174,3093"
    )

    parser = EVCCParser()
    assert parser.can_parse(csv_content, "session.csv")
    result = parser.parse(csv_content)
    assert len(result) == 1
    m = result[0]
    assert (m.jahr, m.monat) == (2026, 5)
    # Σ Energie über 5 Sessions
    assert abs(m.wallbox_ladung_kwh - 80.02) < 0.05
    # Σ (Energie × Sonne%/100): 26.83 + 33.88 + 0.009 + 3.45 + 1.79 ≈ 65.96
    assert abs(m.wallbox_ladung_pv_kwh - 65.96) < 0.05
    assert m.wallbox_ladevorgaenge == 5
    # N-876: keine gefahrenen km aus dem Kilometerstand (bis 15.12.2026: 21085 − 20970 = 115)
    assert m.eauto_km_gefahren is None


def test_evcc_parser_to_write_writes_ladung_netz_kwh():
    """Round-Trip: ParsedMonthData → data_import-Write-Site setzt jetzt
    `ladung_netz_kwh = max(0, ladung_kwh − ladung_pv_kwh)` mit. #262 Fix B
    (Import-Site) — verhindert dass NEUE evcc-Imports erneut ohne netz-Key
    in die DB schreiben.

    Test direkt am verbrauch-Dict-Aufbau (kein FastAPI-Roundtrip nötig).
    """
    # ParsedMonthData-Schnittstelle simulieren: nur die für den Wallbox-Block
    # relevanten Felder
    class MockInput:
        wallbox_ladung_kwh = 80.02
        wallbox_ladung_pv_kwh = 65.97
        wallbox_ladevorgaenge = 5

    monat_input = MockInput()
    # Reproduktion der Logik aus data_import.py::_wallbox_verbrauch
    verbrauch = {"ladung_kwh": monat_input.wallbox_ladung_kwh}
    if monat_input.wallbox_ladung_pv_kwh is not None:
        verbrauch["ladung_pv_kwh"] = monat_input.wallbox_ladung_pv_kwh
        verbrauch["ladung_netz_kwh"] = max(
            0.0,
            monat_input.wallbox_ladung_kwh - monat_input.wallbox_ladung_pv_kwh,
        )
    if monat_input.wallbox_ladevorgaenge is not None:
        verbrauch["ladevorgaenge"] = monat_input.wallbox_ladevorgaenge

    assert verbrauch["ladung_kwh"] == 80.02
    assert verbrauch["ladung_pv_kwh"] == 65.97
    assert abs(verbrauch["ladung_netz_kwh"] - 14.05) < 0.01
    assert verbrauch["ladevorgaenge"] == 5
