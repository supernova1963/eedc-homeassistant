"""N-555 Stufe 2 — Messung je Auto (Konzept Heimladung/Fahrverbrauch, Fassung 7.1, §4).

Gernots Modell vom 24.09.2026: *„Wallbox = Summe aller Ladungen; wer eine eigene Messung hat,
trägt sie; der Rest der Wallbox geht an die privaten Autos ohne eigene Messung; Gast und
Dienstwagen haben für den Haushalt keine Ersparnis gegenüber dem Verbrenner."*

Die Proben sind nach den Bau-Schnitten gegliedert (S2-1 … S2-8). Jede trägt einen Sprengsatz
im Baubericht (`~/.claude/plans/opus-berichte/N555-S2-BAU.md`).

Schwesterdateien: test_n555_fahrverbrauch_bleibt_fahrverbrauch.py (Stufe 1 — Regel 1, 2-Ü, 4,
5, 6, 10), test_emob_write_canonical_felder.py (Heim-Felder im Formular),
test_daten_checker_emob_pool_pflege.py (Regel 7).
"""

from __future__ import annotations

from datetime import date

import pytest

from backend.api.routes.datenquellen import get_datenquellen_felder
from backend.models.anlage import Anlage
from backend.models.investition import Investition
# Import registriert das Modell in `Base.metadata` — der `/felder`-Handler fragt die
# Gateway-Zeilen ab, die Tabelle muss in der Test-DB existieren.
from backend.models.mqtt_gateway_mapping import MqttGatewayMapping  # noqa: F401


# ═════════════════════════════════════════════════════════════════════════════
# S2-1 — Feld und Flächen (Regel 8, E5)
# ═════════════════════════════════════════════════════════════════════════════

async def _anlage(db, *geraete, sensor_mapping=None):
    """Anlage + Geräte ``(typ, bezeichnung, dienstlich)``; gibt ``(anlage, [inv…])``."""
    a = Anlage(anlagenname="S2", leistung_kwp=10.0, sensor_mapping=sensor_mapping or {})
    db.add(a)
    await db.flush()
    invs = []
    for typ, bez, dienstlich in geraete:
        inv = Investition(
            anlage_id=a.id, typ=typ, bezeichnung=bez, anschaffungsdatum=date(2024, 1, 1),
            parameter={"ist_dienstlich": True} if dienstlich else {},
        )
        db.add(inv)
        await db.flush()
        invs.append(inv)
    await db.commit()
    return a, invs


def _flach(resp) -> dict:
    return {f["id"]: f for g in resp["gruppen"] for f in g["felder"]}


@pytest.mark.asyncio
async def test_s2_1_alte_ladung_gesamt_zuordnung_erscheint_als_heim_gesamt(db):
    """Messung aus dem Auftrag: der alte Assistenten-Slot `felder.ladung_kwh` am E-Auto.

    Bis Stufe 2 stand `ladung_kwh` nicht in der E-Auto-Registry — eine alte Zuordnung dort
    war auf der Datenquellen-Fläche **unsichtbar und unlöschbar** (gemessen an HEAD
    `5f821b6b`: keine Zeile, `quellen` leer). Mit dem Registry-Eintrag erscheint sie als
    „Heim: gesamt", belegt (Regel 8: „Was ab dann wirkt, obwohl es bisher ohne Wirkung war").
    """
    a, (wb, ea) = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "Auto", False))
    a.sensor_mapping = {"investitionen": {str(ea.id): {"felder": {
        "ladung_kwh": {"strategie": "sensor", "sensor_id": "sensor.alt_ladung_gesamt"}}}}}
    await db.commit()
    felder = _flach(await get_datenquellen_felder(a.id, db))
    f = felder[f"inv_energy_{ea.id}_ladung_kwh"]
    assert f["label"] == "Heim: gesamt"
    assert f["ha_entity"] == "sensor.alt_ladung_gesamt"
    assert f["bedarf"] == "optional"          # neben der privaten Wallbox NICHT verdrängt


@pytest.mark.asyncio
async def test_s2_1_heim_felder_neben_privater_wallbox_nicht_inaktiv(db):
    """Regel 8: jedem E-Auto angeboten — auf der Fläche nicht mehr „inaktiv (keine_wallbox)".

    ⚑ E-14 (15.12.2026): «Heim: PV»/«Heim: Netz» am privaten Auto stehen ohne Zuordnung nicht mehr auf der Fläche; die
    Probe gilt seitdem für «Heim: gesamt»."""
    a, (wb, ea) = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "Auto", False))
    felder = _flach(await get_datenquellen_felder(a.id, db))
    assert felder[f"inv_energy_{ea.id}_ladung_kwh"]["bedarf"] != "inaktiv"
    for feld in ("ladung_pv_kwh", "ladung_netz_kwh"):
        assert f"inv_energy_{ea.id}_{feld}" not in felder, feld


@pytest.mark.asyncio
async def test_s2_1_dienstwagen_neben_dienstlicher_wallbox_inaktiv_mit_grund(db):
    """Regel 3 auf der Fläche: inaktiv mit Begründung — ein privates Auto daneben nicht."""
    a, (wb, dw, ea) = await _anlage(
        db, ("wallbox", "WB dienstlich", True), ("e-auto", "Dienstwagen", True),
        ("e-auto", "Privat", False),
    )
    felder = _flach(await get_datenquellen_felder(a.id, db))
    for feld in ("ladung_pv_kwh", "ladung_netz_kwh", "ladung_kwh"):
        f = felder[f"inv_energy_{dw.id}_{feld}"]
        assert f["bedarf"] == "inaktiv" and f["bedarf_grund"] == "keine_dienstliche_wallbox", feld
    # E-14 (15.12.2026): am privaten Auto daneben nur noch «Heim: gesamt» (PV/Netz ohne Zuordnung nicht auf der Fläche).
    assert felder[f"inv_energy_{ea.id}_ladung_kwh"]["bedarf"] != "inaktiv"
    assert f"inv_energy_{ea.id}_ladung_pv_kwh" not in felder


@pytest.mark.asyncio
async def test_s2_1_csv_vorlage_traegt_heim_gesamt_neben_wallbox(db):
    """Regel 8: „Heim: gesamt" in der CSV-Vorlage — auch neben einer Wallbox. E-14 (15.12.2026): «Heim: PV/Netz» des
    privaten Autos nicht mehr."""
    from backend.api.routes.import_export.csv_operations import get_csv_template_info

    a, _ = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "Auto", False))
    info = await get_csv_template_info(a.id, db)
    spalten = info["spalten"] if isinstance(info, dict) else info.spalten
    assert "Auto_Ladung_Heim_kWh" in spalten
    assert "Auto_Ladung_PV_kWh" not in spalten and "Auto_Ladung_Netz_kWh" not in spalten


@pytest.mark.asyncio
async def test_a2_heim_felder_nur_ohne_werte_neben_privater_wallbox_mit_daten_ausgeblendet(db):
    """A2 Punkt 1 (Entscheid Gernot 5.12.2026): Monatsabschluss-Formular und CSV-Vorlage bieten «Heim: gesamt/PV/Netz»
    einem privaten E-Auto nicht mehr an, das in keinem Monat einen Wert und keinen Zähler daran hat, wenn eine private
    Wallbox Lade-Daten trägt. Es behalten sie: ein Auto mit Wert (auch 0), mit Sensor, ein Dienstwagen; ein Auto neben nur
    einer dienstlichen Wallbox; ein Auto ohne Wallbox — und solange die private Wallbox keine Daten hat.

    ⚑ E-14 (15.12.2026) schärft das für «Heim: PV»/«Heim: Netz» am privaten Auto: die Vorlage bietet sie nie an, das
    Formular nur in einem Monat mit Wert im Feld oder solange das Feld eine Zuordnung trägt (``Sensor``). Bis dahin verglich
    die Probe alle drei Felder zwischen Formular und Vorlage; seitdem «Heim: gesamt» (E-5) und die beiden Felder je Fläche."""
    from backend.api.routes.import_export.csv_operations import get_csv_template_info
    from backend.api.routes.monatsabschluss.views import get_monatsabschluss
    from backend.models.investition import InvestitionMonatsdaten

    heim = {"ladung_kwh", "ladung_pv_kwh", "ladung_netz_kwh"}
    suffix = {"ladung_kwh": "Ladung_Heim_kWh", "ladung_pv_kwh": "Ladung_PV_kWh", "ladung_netz_kwh": "Ladung_Netz_kWh"}
    alle, gesamt, gesamt_pv = set(heim), {"ladung_kwh"}, {"ladung_kwh", "ladung_pv_kwh"}

    async def angebot(a, monat: int = 10) -> tuple[dict, dict]:
        r = await get_monatsabschluss(a.id, 2026, monat, db)
        form = {i.bezeichnung: {f.feld for f in i.felder} & heim for i in r.investitionen if i.typ == "e-auto"}
        spalten = (await get_csv_template_info(a.id, db)).spalten
        vorlage = {b: {f for f, suf in suffix.items() if f"{b}_{suf}" in spalten} for b in form}
        # E-5: «Heim: gesamt» — eine Antwort für beide Flächen.
        assert {b: "ladung_kwh" in v for b, v in form.items()} == {b: "ladung_kwh" in v for b, v in vorlage.items()}
        return form, vorlage

    def wert(inv, **daten):
        db.add(InvestitionMonatsdaten(investition_id=inv.id, jahr=2026, monat=9, verbrauch_daten=daten))

    a, (wb, ohne, null, sensor, dw) = await _anlage(
        db, ("wallbox", "WB", False), ("e-auto", "Ohne", False), ("e-auto", "Null", False),
        ("e-auto", "Sensor", False), ("e-auto", "Dienst", True),
    )
    a.sensor_mapping = {"investitionen": {str(sensor.id): {"felder": {
        "ladung_pv_kwh": {"strategie": "sensor", "sensor_id": "sensor.auto_pv"}}}}}
    wert(null, ladung_netz_kwh=0.0, km_gefahren=100)
    await db.commit()
    # Die private Wallbox ohne Daten: alle behalten «Heim: gesamt»; «Heim: PV» nur mit Zuordnung, der Dienstwagen alle drei.
    assert await angebot(a) == (
        {"Ohne": gesamt, "Null": gesamt, "Sensor": gesamt_pv, "Dienst": alle},
        {"Ohne": gesamt, "Null": gesamt, "Sensor": gesamt, "Dienst": alle},
    )
    # Der Monat mit gespeichertem Wert zeigt das Feld (berichtigen und leeren muss gehen) — nur das mit Wert.
    form_sept, _ = await angebot(a, monat=9)
    assert form_sept["Null"] == {"ladung_kwh", "ladung_netz_kwh"}
    wert(wb, ladung_kwh=120.0)
    await db.commit()
    assert await angebot(a) == (
        {"Ohne": set(), "Null": gesamt, "Sensor": gesamt_pv, "Dienst": alle},
        {"Ohne": set(), "Null": gesamt, "Sensor": gesamt, "Dienst": alle},
    )

    b, (wbd, priv) = await _anlage(db, ("wallbox", "WB dienstlich", True), ("e-auto", "Privat", False))
    wert(wbd, ladung_kwh=80.0)
    c, (solo,) = await _anlage(db, ("e-auto", "Solo", False))
    await db.commit()
    assert await angebot(b) == ({"Privat": gesamt}, {"Privat": gesamt})
    assert await angebot(c) == ({"Solo": gesamt}, {"Solo": gesamt})


@pytest.mark.asyncio
async def test_e14_heim_pv_netz_topic_flaeche_riegel_und_befund(db):
    """E-14 (15.12.2026) auf einer Anlage: «Heim: PV/Netz» des privaten E-Autos haben kein Topic (``nur_manuell``), stehen
    auf der Fläche nur mit Zuordnung und bieten dort nur «Keine» an (``nur_loesen``); die Route weist eine neue Quelle ab;
    der Daten-Checker nennt die bestehende Zuordnung (``eauto_heim_pv_netz_zuordnung``). Gegenproben: der Dienstwagen behält
    Topic und Zuordnung (E-6), «Heim: gesamt» bleibt, nach «Keine» ist das Feld weg und der Befund still; ohne private
    Wallbox nennt der Befund den Weg über eine neue Wallbox."""
    from fastapi import HTTPException
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle
    from backend.services.daten_checker import DatenChecker
    from backend.services.mqtt_topic_registry import build_expected_topics

    a, (wb, ea, dw) = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "Privat", False), ("e-auto", "Dienst", True))
    topics = await build_expected_topics(db, a, [wb, ea, dw])
    nur_manuell = {t["match_key"][1:]: t["nur_manuell"] for t in topics if t["match_key"][0] == "inv_energy"}
    assert nur_manuell[(str(ea.id), "ladung_pv_kwh")] and nur_manuell[(str(ea.id), "ladung_netz_kwh")]
    assert not nur_manuell[(str(ea.id), "ladung_kwh")] and not nur_manuell[(str(dw.id), "ladung_pv_kwh")]

    async def befunde(anlage_id: int) -> list:
        db.expire_all()
        anlage = (await db.execute(
            select(Anlage).options(selectinload(Anlage.investitionen)).where(Anlage.id == anlage_id))).scalar_one()
        return await DatenChecker(db=db)._check_eauto_heim_pv_netz_zuordnung(anlage)

    def mit_sensor(anlage, inv, feld: str, sensor: str) -> None:
        anlage.sensor_mapping = {
            "investitionen": {str(inv.id): {"felder": {feld: {"strategie": "sensor", "sensor_id": sensor}}}},
            "quellen": {f"inv_energy_{inv.id}_{feld}": {"quelle": "ha_app", "entity_id": sensor}},
        }

    assert await befunde(a.id) == []
    mit_sensor(a, ea, "ladung_pv_kwh", "sensor.auto_pv")          # Bestand von vor E-14
    await db.commit()
    felder = _flach(await get_datenquellen_felder(a.id, db))
    assert "„Keine“" in felder[f"inv_energy_{ea.id}_ladung_pv_kwh"]["nur_loesen"]
    assert f"inv_energy_{ea.id}_ladung_netz_kwh" not in felder
    assert felder[f"inv_energy_{dw.id}_ladung_pv_kwh"]["nur_loesen"] is None
    assert felder[f"inv_energy_{ea.id}_ladung_kwh"]["nur_loesen"] is None
    (b,) = await befunde(a.id)
    assert (b.code, b.investition_id) == ("eauto_heim_pv_netz_zuordnung", ea.id)
    assert "«Heim: PV»" in b.meldung and "«Ladung PV»" in b.details and "zählt weiter" in b.details

    with pytest.raises(HTTPException) as fehler:
        await set_feld_quelle(a.id, f"inv_energy_{ea.id}_ladung_netz_kwh",
                              QuelleSetRequest(quelle="ha_app", entity_id="sensor.auto_netz"), db)
    assert fehler.value.status_code == 400 and "„Keine“" in fehler.value.detail
    await set_feld_quelle(a.id, f"inv_energy_{dw.id}_ladung_pv_kwh",
                          QuelleSetRequest(quelle="ha_app", entity_id="sensor.dienst_pv"), db)   # E-6: Dienstwagen ja
    await set_feld_quelle(a.id, f"inv_energy_{ea.id}_ladung_pv_kwh", QuelleSetRequest(quelle="keine"), db)
    assert await befunde(a.id) == []
    assert f"inv_energy_{ea.id}_ladung_pv_kwh" not in _flach(await get_datenquellen_felder(a.id, db))

    solo_anlage, (solo,) = await _anlage(db, ("e-auto", "Solo", False))
    mit_sensor(solo_anlage, solo, "ladung_netz_kwh", "sensor.solo_netz")
    await db.commit()
    (b,) = await befunde(solo_anlage.id)
    assert "als Komponente «Wallbox» an" in b.details and "«Heim: Netz»" in b.meldung


@pytest.mark.asyncio
async def test_s2_1_mqtt_topic_fuer_heim_gesamt(db):
    """Regel 8: „Heim: gesamt" hat sein MQTT-Topic (der Inbound kannte es schon)."""
    from backend.services.mqtt_topic_registry import build_expected_topics

    a, (wb, ea) = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "Auto", False))
    topics = await build_expected_topics(db, a, [wb, ea])
    eintraege = [t for t in topics if t.get("match_key") == ("inv_energy", str(ea.id), "ladung_kwh")]
    assert eintraege and eintraege[0]["topic"].endswith("/ladung_kwh")
    assert eintraege[0]["bedingung_anlage"] is None   # privates Auto: nichts verdrängt


# ═════════════════════════════════════════════════════════════════════════════
# S2-3 / S2-3b — Regel 0/2/3 in der EINEN Funktion (Konzept 7.2, G1, W-1)
# ═════════════════════════════════════════════════════════════════════════════
#
# Die Proben laufen unmittelbar gegen `entscheide_emob_heimladung` (die eine Stelle,
# Regel 6); die Schicht-Proben weiter unten zeigen, dass dieselben Zahlen über
# `lade_monats_fakten` (Herkunft, „in Betrieb", Anreicherung) ankommen.

from backend.services.eauto_wirtschaftlichkeit import (  # noqa: E402
    ART_GEMESSEN,
    ART_REST,
    ART_SCHAETZUNG,
    entscheide_emob_heimladung,
)

WB_400 = {"ladung_kwh": 400.0, "ladung_pv_kwh": 200.0}  # 200 PV / 200 Netz
A_GEMESSEN = {"km_gefahren": 1000.0, "ladung_pv_kwh": 70.0, "ladung_netz_kwh": 30.0}
DW_HEIM_GESAMT = {"km_gefahren": 1000.0, "ladung_kwh": 150.0}
B_OHNE = {"km_gefahren": 1000.0}
A, B, D, WB = 1, 2, 3, 9


def _e(eautos, wallboxen=(WB_400,), **kw):
    kw.setdefault("wallbox_ids", {WB})
    return entscheide_emob_heimladung(eauto_je_inv=eautos, wallbox_zeilen=list(wallboxen), **kw)


def _pn(a):
    return (pytest.approx(a.pv_kwh), pytest.approx(a.netz_kwh))


def test_s2_3_beispiel_regel_2_und_die_invariante_des_topfs():
    """Konzept Regel 2 (Beispiel) + Regel 3/G1: der Topf ist Σ der privaten Autos.

    Wallbox 400 (200/200), A gemessen 70/30, Dienstwagen „Heim: gesamt" 150 (mit dem
    Wallbox-Anteil 50 % ⇒ 75/75), B ohne Messung ⇒ Rest 150 = 55 PV / 95 Netz an B.
    """
    e = _e({A: A_GEMESSEN, B: B_OHNE}, dienstwagen_je_inv={D: DW_HEIM_GESAMT}, heim_gesamt={D})
    assert (e.pool.pv_kwh, e.pool.netz_kwh) == (pytest.approx(125.0), pytest.approx(125.0))
    assert e.je_auto[A].pv_kwh == pytest.approx(70.0) and e.je_auto[A].art == ART_GEMESSEN
    assert (e.je_auto[B].pv_kwh, e.je_auto[B].netz_kwh) == (pytest.approx(55.0), pytest.approx(95.0))
    assert e.je_auto[B].art == ART_REST
    assert (e.dienstlich_je_inv[D].pv_kwh, e.dienstlich_je_inv[D].netz_kwh) == (
        pytest.approx(75.0), pytest.approx(75.0))
    assert e.wallbox_summe.ladung_kwh == pytest.approx(400.0)
    assert e.rest_nicht_zugeordnet_kwh == pytest.approx(0.0)
    # A 100 + Dienstwagen 150 + B 150 = 400
    assert e.pool.ladung_kwh + 150.0 == pytest.approx(e.wallbox_summe.ladung_kwh)


def test_s2_3_ohne_b_ist_der_rest_nicht_zugeordnet_und_die_wallbox_geht_auf():
    """Wallbox = Topf + nicht zugeordnet + Dienstwagen gemessen (Regel 3, G1)."""
    e = _e({A: A_GEMESSEN}, dienstwagen_je_inv={D: DW_HEIM_GESAMT}, heim_gesamt={D})
    assert e.pool.ladung_kwh == pytest.approx(100.0)
    assert e.rest_nicht_zugeordnet_kwh == pytest.approx(150.0)
    assert (e.rest_pv_kwh, e.rest_netz_kwh) == (pytest.approx(55.0), pytest.approx(95.0))
    dienst = sum(d.pv_kwh + d.netz_kwh for d in e.dienstlich_je_inv.values())
    assert e.pool.ladung_kwh + e.rest_nicht_zugeordnet_kwh + dienst == pytest.approx(400.0)


def test_s2_3_nur_heim_pv_das_andere_zaehlt_als_0():
    e = _e({A: {"km_gefahren": 500.0, "ladung_pv_kwh": 40.0}, B: B_OHNE})
    assert _pn(e.je_auto[A]) == (40.0, 0.0)
    assert e.je_auto[B].ladung_kwh == pytest.approx(360.0)


def test_s2_3_nur_heim_gesamt_wird_mit_dem_wallbox_anteil_geteilt():
    """„Heim: gesamt" (Herkunft ≠ Altwert) neben der Wallbox: PV-Anteil der Wallbox (25 %)."""
    wb = {"ladung_kwh": 400.0, "ladung_pv_kwh": 100.0}
    e = _e({A: {"km_gefahren": 500.0, "ladung_kwh": 80.0}, B: B_OHNE}, wallboxen=(wb,),
           heim_gesamt={A})
    assert _pn(e.je_auto[A]) == (20.0, 60.0)


@pytest.mark.parametrize("wb_pv, a_pv, a_netz", [
    (200.0, 70.0, 30.0),    # Wallbox 50 %, Auto 70 %
    (40.0, 90.0, 10.0),     # Auto PV > Wallbox-PV ⇒ Rest-PV 0
    (390.0, 10.0, 90.0),    # Rest-PV würde Rest übersteigen ⇒ gekappt
])
def test_s2_3_rest_teilung_autos_plus_rest_gleich_wallbox(wb_pv, a_pv, a_netz):
    e = _e({A: {"ladung_pv_kwh": a_pv, "ladung_netz_kwh": a_netz}, B: B_OHNE},
           wallboxen=({"ladung_kwh": 400.0, "ladung_pv_kwh": wb_pv},))
    rest = e.je_auto[B]
    assert 0.0 <= rest.pv_kwh <= rest.ladung_kwh
    assert e.je_auto[A].ladung_kwh + rest.ladung_kwh == pytest.approx(400.0)
    assert rest.pv_kwh == pytest.approx(min(max(0.0, wb_pv - a_pv), 400.0 - a_pv - a_netz))


def test_s2_3_rest_nie_unter_0_wenn_die_autos_die_wallbox_uebersteigen():
    """E2: weiterrechnen, nicht kappen — die Autos behalten ihre Werte, Rest 0."""
    e = _e({A: {"ladung_pv_kwh": 300.0, "ladung_netz_kwh": 200.0}, B: B_OHNE})
    assert e.je_auto[A].ladung_kwh == pytest.approx(500.0)
    assert e.je_auto[B].ladung_kwh == pytest.approx(0.0)
    assert (e.rest_pv_kwh, e.rest_netz_kwh) == (0.0, 0.0)
    assert e.pool.ladung_kwh == pytest.approx(500.0)


def test_s2_3_kein_empfaenger_rest_nicht_zugeordnet():
    e = _e({A: A_GEMESSEN})
    assert e.rest_zugeordnet is False
    assert e.rest_nicht_zugeordnet_kwh == pytest.approx(300.0)
    assert e.pool.ladung_kwh == pytest.approx(100.0), "Gast/Verluste stehen nicht im Topf"


def test_s2_3_empfaenger_mit_0_km_gleich_verteilt():
    """E6: sind die km der Empfänger zusammen 0, wird der Rest gleichmäßig verteilt."""
    e = _e({A: A_GEMESSEN, B: {"km_gefahren": 0.0}, 4: {}})
    assert e.je_auto[B].ladung_kwh == pytest.approx(150.0)
    assert e.je_auto[4].ladung_kwh == pytest.approx(150.0)


def test_s2_3_rest_nach_km():
    e = _e({B: {"km_gefahren": 300.0}, 4: {"km_gefahren": 100.0}})
    assert e.je_auto[B].ladung_kwh == pytest.approx(300.0)
    assert e.je_auto[4].ladung_kwh == pytest.approx(100.0)


def test_s2_3_gemessenes_auto_ohne_km_traegt_seine_menge():
    e = _e({A: {"ladung_pv_kwh": 20.0, "ladung_netz_kwh": 30.0}, B: {"km_gefahren": 800.0}})
    assert _pn(e.je_auto[A]) == (20.0, 30.0)


def test_s2_3_wallbox_leer_schaetzung_fuer_autos_ohne_messung():
    """Regel 2 „Die Wallbox ist leer": Regel 1 — der Fahrverbrauch als Schätzung."""
    e = _e({A: A_GEMESSEN, B: {"km_gefahren": 500.0, "verbrauch_kwh": 90.0}},
           wallboxen=({},), wallbox_in_betrieb=True)
    assert e.wallbox_hat_wert is False
    assert e.je_auto[B].art == ART_SCHAETZUNG
    assert e.je_auto[B].ladung_kwh == pytest.approx(90.0)
    assert e.pool.ladung_kwh == pytest.approx(190.0)


def test_s2_3_wallbox_0_rest_0():
    e = _e({A: A_GEMESSEN, B: {"km_gefahren": 500.0, "verbrauch_kwh": 90.0}},
           wallboxen=({"ladung_kwh": 0.0},))
    assert e.wallbox_hat_wert is True
    assert e.je_auto[B].ladung_kwh == pytest.approx(0.0)
    assert e.pool.ladung_kwh == pytest.approx(100.0)


def test_s2_3_alter_gesamtwert_neben_wallbox_zaehlt_nicht_ohne_wallbox_schon():
    """Regel 2 Schritt 1 / Regel 8: `ladung_kwh` mit Altwert-Herkunft (nicht in `heim_gesamt`)."""
    neben = _e({A: {"km_gefahren": 500.0, "ladung_kwh": 150.0}})
    assert neben.je_auto[A].art == ART_REST, "keine eigene Messung — A bekommt den Rest"
    assert neben.je_auto[A].ladung_kwh == pytest.approx(400.0)
    ohne = entscheide_emob_heimladung(
        eauto_je_inv={A: {"km_gefahren": 500.0, "ladung_kwh": 150.0}}, wallbox_zeilen=[],
    )
    assert ohne.je_auto[A].art == ART_GEMESSEN
    assert ohne.je_auto[A].ladung_kwh == pytest.approx(150.0)


def test_s2_3_dienstwagen_gemessen_fehlt_im_rest():
    e = _e({B: B_OHNE}, dienstwagen_je_inv={D: {"ladung_pv_kwh": 50.0, "ladung_netz_kwh": 50.0}})
    assert e.je_auto[B].ladung_kwh == pytest.approx(300.0)
    assert e.dienstlich_je_inv[D].gemessen is True
    assert D in e.dienstwagen_gemessen


def test_s2_3_dienstwagen_ohne_messung_schaetzung_ohne_abzug():
    """Regel 3: die Schätzung (Fahrverbrauch, als Netz) wird nie vom Rest abgezogen."""
    e = _e({B: B_OHNE}, dienstwagen_je_inv={D: {"km_gefahren": 900.0, "verbrauch_kwh": 160.0}})
    assert e.je_auto[B].ladung_kwh == pytest.approx(400.0)
    assert (e.dienstlich_je_inv[D].netz_kwh, e.dienstlich_je_inv[D].gemessen) == (160.0, False)
    assert D in e.dienstwagen_ungemessen


def test_s2_3_dienstliche_wallbox_in_betrieb_felder_und_schaetzung_zaehlen_nicht():
    e = _e({B: B_OHNE},
           dienstwagen_je_inv={D: {"ladung_pv_kwh": 50.0, "ladung_netz_kwh": 50.0,
                                   "verbrauch_kwh": 160.0}},
           dienstliche_wallbox_je_inv={7: {"ladung_kwh": 120.0, "ladung_pv_kwh": 20.0}},
           dienstliche_wallbox_in_betrieb=True)
    assert set(e.dienstlich_je_inv) == {7}
    assert e.dienstlich_je_inv[7].netz_kwh == pytest.approx(100.0)
    assert e.je_auto[B].ladung_kwh == pytest.approx(400.0), "nichts vom Rest abgezogen"


def test_s2_3_zwei_private_wallboxen_addiert():
    e = _e({A: A_GEMESSEN, B: B_OHNE},
           wallboxen=({"ladung_kwh": 250.0, "ladung_pv_kwh": 100.0},
                      {"ladung_kwh": 150.0, "ladung_pv_kwh": 100.0}))
    assert e.wallbox_summe.ladung_kwh == pytest.approx(400.0)
    assert e.je_auto[B].ladung_kwh == pytest.approx(300.0)


def test_s2_3_w1_nur_eine_wallbox_ist_das_private_auto():
    """W-1 (Master 26.09., Konzept Regel 2 Schritt 3): weder privates Auto noch Dienstwagen."""
    e = _e({}, wallboxen=({"ladung_kwh": 200.0, "ladung_pv_kwh": 120.0},))
    assert (e.pool.ladung_kwh, e.pool.pv_kwh) == (pytest.approx(200.0), pytest.approx(120.0))
    assert e.rest_nicht_zugeordnet_kwh == pytest.approx(0.0)


def test_s2_3_w1_wallbox_mit_dienstwagen_ohne_privates_auto_bleibt_nicht_zugeordnet():
    e = _e({}, wallboxen=({"ladung_kwh": 200.0, "ladung_pv_kwh": 120.0},),
           dienstwagen_je_inv={D: {"km_gefahren": 500.0, "verbrauch_kwh": 90.0}})
    assert e.pool.ladung_kwh == pytest.approx(0.0)
    assert e.rest_nicht_zugeordnet_kwh == pytest.approx(200.0)
    assert (e.dienstlich_je_inv[D].netz_kwh, e.dienstlich_je_inv[D].gemessen) == (90.0, False)
    # auch ein Dienstwagen ohne Monatszeile ist ein bekannter Nutznießer
    ohne_zeile = _e({}, wallboxen=({"ladung_kwh": 200.0},), dienstwagen_in_betrieb=[D])
    assert ohne_zeile.pool.ladung_kwh == pytest.approx(0.0)


def test_s2_3_privates_auto_ohne_monatszeile_ist_empfaenger_des_rests():
    """`eauto_in_betrieb`: ein Auto in Betrieb ohne Zeile bekommt den Rest (0 km, E6)."""
    e = _e({}, eauto_in_betrieb=[B])
    assert e.je_auto[B].ladung_kwh == pytest.approx(400.0)
    assert e.pool.ladung_kwh == pytest.approx(400.0)


# ── Über die Schicht (Herkunft, „in Betrieb", CO₂) ───────────────────────────

from backend.models.investition import InvestitionMonatsdaten  # noqa: E402
from backend.services.monats_co2 import co2_bilanz_aus_fakt  # noqa: E402
from backend.core.calculations import co2_emob_ersparnis_kg  # noqa: E402
from backend.services.eauto_wirtschaftlichkeit import km_gewichtete_eauto_params  # noqa: E402
from backend.services.monats_fakten import lade_monats_fakten  # noqa: E402

PROV_FORM = {"verbrauch_daten.ladung_kwh": {"source": "manual:form"}}
PROV_ALT = {"verbrauch_daten.ladung_kwh": {"source": "legacy:unknown"}}


async def _r2_anlage(db, *, mit_b=True, prov_d=PROV_FORM):
    a, invs = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "A", False),
                            ("e-auto", "D", True), *([("e-auto", "B", False)] if mit_b else []))
    wb, a_, d = invs[:3]
    db.add(InvestitionMonatsdaten(investition_id=wb.id, jahr=2026, monat=6, verbrauch_daten=WB_400))
    db.add(InvestitionMonatsdaten(investition_id=a_.id, jahr=2026, monat=6, verbrauch_daten=A_GEMESSEN))
    db.add(InvestitionMonatsdaten(investition_id=d.id, jahr=2026, monat=6,
                                  verbrauch_daten=DW_HEIM_GESAMT, source_provenance=prov_d))
    if mit_b:
        db.add(InvestitionMonatsdaten(investition_id=invs[3].id, jahr=2026, monat=6,
                                      verbrauch_daten=B_OHNE))
    await db.commit()
    return a, invs


@pytest.mark.asyncio
async def test_s2_3_schicht_und_co2_rechnen_mit_der_privaten_heimladung(db):
    """G1-Probe des Auftrags: die CO₂-Bilanz sieht E-Mob-Netzladung 125, nicht 200."""
    a, invs = await _r2_anlage(db)
    (fakt,) = [f for f in await lade_monats_fakten(db, a.id) if f.schluessel == (2026, 6)]
    assert fakt.emob.ladung_netz_kwh == pytest.approx(125.0)
    assert fakt.emob.ladung_kwh == pytest.approx(250.0)
    assert fakt.emob.wallbox_summe.ladung_kwh == pytest.approx(400.0)
    params = {i.id: i.parameter for i in invs}
    bilanz = co2_bilanz_aus_fakt(fakt, params)
    vergleich, _ = km_gewichtete_eauto_params(eauto_params_und_km=[
        (params.get(i), km) for i, km in fakt.emob.km_je_fahrzeug.items()
    ])
    benzin = fakt.emob.km / 100 * vergleich
    # N-672: die ganze private Heimladung (Netz 125 + PV) trägt den Strommix; die Gegenprobe ist weiter die
    # Messung der Wallbox mit Gast/Dienstwagen.
    wb = fakt.emob.wallbox_summe
    assert bilanz.co2_emob_kg == pytest.approx(co2_emob_ersparnis_kg(
        benzin, 125.0, fakt.emob.km, emob_pv_ladung_kwh=fakt.emob.ladung_pv_kwh))
    assert bilanz.co2_emob_kg != pytest.approx(co2_emob_ersparnis_kg(
        benzin, wb.netz_kwh, fakt.emob.km, emob_pv_ladung_kwh=wb.pv_kwh))


@pytest.mark.asyncio
async def test_s2_3_schicht_altwert_am_dienstwagen_ist_keine_messung(db):
    """Herkunft `legacy:unknown` ⇒ alter Gesamtwert: neben der Wallbox keine Messung (Regel 8)."""
    a, _ = await _r2_anlage(db, mit_b=False, prov_d=PROV_ALT)
    (fakt,) = [f for f in await lade_monats_fakten(db, a.id) if f.schluessel == (2026, 6)]
    # D trägt nur den alten Gesamtwert ⇒ keine eigene Messung ⇒ nichts vom Rest abgezogen:
    # Rest = 400 − A 100 = 300, ohne Empfänger (A ist gemessen) nicht zugeordnet. Mit
    # Herkunft `manual:form` wären es 150 (s. Beispiel oben).
    assert fakt.emob.dienstwagen_gemessen == frozenset()
    assert fakt.emob.rest_zugeordnet is False
    assert fakt.emob.rest_pv_kwh + fakt.emob.rest_netz_kwh == pytest.approx(300.0)


@pytest.mark.asyncio
async def test_s2_3_schicht_auto_ohne_monatszeile_bekommt_den_rest(db):
    a, invs = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "A", False))
    db.add(InvestitionMonatsdaten(investition_id=invs[0].id, jahr=2026, monat=6, verbrauch_daten=WB_400))
    await db.commit()
    (fakt,) = [f for f in await lade_monats_fakten(db, a.id) if f.schluessel == (2026, 6)]
    assert fakt.emob.ladung_kwh == pytest.approx(400.0)
    assert fakt.emob.je_auto[invs[1].id].art == ART_REST


@pytest.mark.asyncio
async def test_s2_3_nf1_wallbox_hub_kwh_ist_die_wallbox_ersparnis_der_topf(db):
    """NF-1 (Master 26.09.): Kachel = Messung der Wallbox, Ersparnis/Amortisation = Topf."""
    from backend.api.routes.investitionen.dashboard_wallbox import get_wallbox_dashboard
    a, _ = await _r2_anlage(db)
    (karte,) = await get_wallbox_dashboard(anlage_id=a.id, strompreis_cent=None, db=db)
    z = karte.zusammenfassung
    assert z["gesamt_heim_ladung_kwh"] == pytest.approx(400.0)
    assert z["heim_als_extern_kosten_euro"] == pytest.approx(250.0 * 0.50)


# ═════════════════════════════════════════════════════════════════════════════
# S2-4 — Phase 5 je Zeile (Konzept Regel 2 Schritt 2; Fable-Runde 5 #3)
# ═════════════════════════════════════════════════════════════════════════════

from backend.services.emob_ladeanteil import (  # noqa: E402
    braucht_tages_quote,
    reichere_ladezeilen_an,
)


def test_s2_4_auto_zeile_nur_mit_heim_netz_bleibt_unangetastet():
    """Ohne Wallbox: eine Zeile mit nur „Heim: Netz" bekommt keinen erfundenen PV-Anteil."""
    ea, _wb, abgeleitet = reichere_ladezeilen_an(
        eauto_daten=[{"ladung_kwh": 100.0, "ladung_netz_kwh": 100.0}, {"ladung_kwh": 50.0}],
        wallbox_daten=[], quote=0.6,
    )
    assert "ladung_pv_kwh" not in ea[0]
    assert ea[1]["ladung_pv_kwh"] == pytest.approx(30.0), "die Zeile ohne Aufteilung wird abgeleitet"
    assert abgeleitet is True


def test_s2_4_auto_neben_wallbox_wird_nicht_angereichert():
    """Neben einer Wallbox teilt die eine Funktion „Heim: gesamt" mit dem Wallbox-Anteil."""
    ea, wb, _ = reichere_ladezeilen_an(
        eauto_daten=[{"ladung_kwh": 50.0}], wallbox_daten=[{"ladung_kwh": 200.0}], quote=0.6,
    )
    assert "ladung_pv_kwh" not in ea[0]
    assert wb[0]["ladung_pv_kwh"] == pytest.approx(120.0)
    # „in Betrieb" ohne Zeile zählt ebenso
    ea2, _, _ = reichere_ladezeilen_an(
        eauto_daten=[{"ladung_kwh": 50.0}], wallbox_daten=[], quote=0.6, wallbox_in_betrieb=True,
    )
    assert "ladung_pv_kwh" not in ea2[0]


def test_s2_4_die_quote_wird_je_zeile_gebraucht():
    """Ein Auto mit „Heim: PV" daneben sperrt die Quote für das zweite nicht mehr."""
    assert braucht_tages_quote([{"ladung_pv_kwh": 20.0}, {"ladung_kwh": 50.0}]) is True
    assert braucht_tages_quote([{"ladung_pv_kwh": 20.0, "ladung_netz_kwh": 5.0}]) is False


# ═════════════════════════════════════════════════════════════════════════════
# S2-5 — die `km > 0`-Tore sind gefallen (Konzept Regel 2, E6)
# ═════════════════════════════════════════════════════════════════════════════
#
# Ein Auto mit eigener Messung, das im Zeitraum nicht gefahren ist (0 km), trägt seine
# Stromrechnung. Differenzprobe je Sicht: dieselbe Anlage einmal mit 100 kWh Netzladung
# am Auto (Wallbox 100, alles Netz), einmal mit 0 — die Ersparnis muss sich um die
# Stromkosten unterscheiden. Mit einem Tor wären beide gleich.

from backend.models.monatsdaten import Monatsdaten  # noqa: E402
from backend.models.strompreis import Strompreis  # noqa: E402


async def _anlage_ohne_km(db, netz_kwh: float):
    a, invs = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "Steher", False))
    wb, auto = invs
    db.add(InvestitionMonatsdaten(investition_id=wb.id, jahr=2026, monat=6,
                                  verbrauch_daten={"ladung_kwh": netz_kwh, "ladung_pv_kwh": 0.0}))
    db.add(InvestitionMonatsdaten(investition_id=auto.id, jahr=2026, monat=6,
                                  verbrauch_daten={"km_gefahren": 0.0, "ladung_pv_kwh": 0.0,
                                                   "ladung_netz_kwh": netz_kwh}))
    db.add(Monatsdaten(anlage_id=a.id, jahr=2026, monat=6, einspeisung_kwh=100.0,
                       netzbezug_kwh=300.0, pv_erzeugung_kwh=500.0))
    db.add(Strompreis(anlage_id=a.id, verwendung="allgemein", gueltig_ab=date(2024, 1, 1),
                      netzbezug_arbeitspreis_cent_kwh=30.0, einspeiseverguetung_cent_kwh=8.0))
    await db.commit()
    return a, auto


@pytest.mark.asyncio
async def test_s2_5_uebersicht_gemessenes_auto_ohne_km_traegt_seine_stromrechnung(db):
    from backend.api.routes.cockpit.uebersicht import get_cockpit_uebersicht
    a100, _ = await _anlage_ohne_km(db, 100.0)
    a0, _ = await _anlage_ohne_km(db, 0.0)
    mit = await get_cockpit_uebersicht(anlage_id=a100.id, jahr=None, db=db)
    ohne = await get_cockpit_uebersicht(anlage_id=a0.id, jahr=None, db=db)
    assert mit.emob_ersparnis_euro < ohne.emob_ersparnis_euro - 1.0


@pytest.mark.asyncio
async def test_s2_5_t_konto_gemessenes_auto_ohne_km_traegt_seine_stromrechnung(db):
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    a100, _ = await _anlage_ohne_km(db, 100.0)
    res = await get_aktueller_monat(anlage_id=a100.id, jahr=2026, monat=6, db=db)
    zeile = next(f for f in res.investitionen_financials if f.bezeichnung == "Steher")
    assert zeile.ersparnis_euro is not None and zeile.ersparnis_euro < 0


def test_s2_5_monatsanteil_gemessenes_auto_ohne_km():
    """Der Monatsanteil (`emob_heimladung_im_monat` → `je_auto`) kennt kein km-Tor."""
    from backend.services.eauto_wirtschaftlichkeit import build_emob_pool_ctx, emob_heimladung_im_monat
    daten = {(1, 2026, 6): {"km_gefahren": 0.0, "ladung_netz_kwh": 100.0},
             (9, 2026, 6): {"ladung_kwh": 100.0}}
    ctx = build_emob_pool_ctx(daten, {1}, {9})
    assert emob_heimladung_im_monat(ctx, 1, 0.0, 2026, 6, daten[(1, 2026, 6)]) == (0.0, 100.0)


@pytest.mark.asyncio
async def test_s2_5_ha_export_gemessenes_auto_ohne_km_traegt_seine_stromrechnung(db, monkeypatch):
    """HA-Export: `bisherige_eauto_ersparnis` (Phase `alternativkosten_und_co2`) — sie speist
    ROI und Amortisation. Mitgeschnitten an der Phasen-Grenze des Orchestrators."""
    from backend.api.routes.ha_export import anlage_sensoren, calculate_anlage_sensors
    echt = anlage_sensoren.alternativkosten_und_co2
    gesehen: list[float] = []

    def mitschnitt(**kw):
        out = echt(**kw)
        gesehen.append(out["bisherige_eauto_ersparnis"])
        return out

    monkeypatch.setattr(anlage_sensoren, "alternativkosten_und_co2", mitschnitt)
    for netz in (100.0, 0.0):
        a, _ = await _anlage_ohne_km(db, netz)
        await calculate_anlage_sensors(db, a)
    assert gesehen[0] == pytest.approx(-30.0), "100 kWh × 30 ct — die Stromrechnung bleibt"
    assert gesehen[1] == pytest.approx(0.0)


@pytest.mark.asyncio
async def test_s2_5_aussichten_gemessenes_auto_ohne_km_traegt_seine_stromrechnung(db):
    from backend.api.routes.aussichten import get_finanz_prognose
    werte = {}
    for netz in (100.0, 0.0):
        a, _ = await _anlage_ohne_km(db, netz)
        werte[netz] = (await get_finanz_prognose(anlage_id=a.id, monate=12, db=db)).bisherige_ertraege_euro
    assert werte[100.0] < werte[0.0] - 1.0


@pytest.mark.asyncio
async def test_s2_5_leser_nehmen_auch_monate_ohne_zeile_des_autos(db):
    """`monate_des_autos`: der E-Auto-Hub zeigt den Rest, den das Auto ohne eigene Zeile
    bekommt — sonst gingen Topf und Summe der Fahrzeuge auseinander."""
    from backend.api.routes.investitionen.dashboard_eauto import get_eauto_dashboard
    a, invs = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "OhneZeile", False))
    db.add(InvestitionMonatsdaten(investition_id=invs[0].id, jahr=2026, monat=6,
                                  verbrauch_daten=WB_400))
    await db.commit()
    (karte,) = await get_eauto_dashboard(anlage_id=a.id, strompreis_cent=None, db=db)
    assert karte.zusammenfassung["ladung_netz_kwh"] == pytest.approx(200.0)
    assert karte.zusammenfassung["ladung_pv_kwh"] == pytest.approx(200.0)


# ═════════════════════════════════════════════════════════════════════════════
# S2-6 — Daten-Checker Regel 7 (Toleranz max(10 kWh, 10 %), E7)
# ═════════════════════════════════════════════════════════════════════════════

#: Fester Stichtag der Checker-Proben — das Fenster ist die letzten 12 Monate davor
#: (keine Probe liest die echte Uhr, N-167).
CHECK_HEUTE = date(2026, 7, 15)


def _vormonat() -> tuple[int, int]:
    return (2026, 6)


async def _checker(db, anlage_id):
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from backend.services.daten_checker import DatenChecker
    a = (await db.execute(
        select(Anlage).options(selectinload(Anlage.investitionen).selectinload(Investition.monatsdaten))
        .where(Anlage.id == anlage_id)
    )).scalar_one()
    return DatenChecker(db)._check_emob_pool_pflege(a, heute=CHECK_HEUTE)


async def _checker_anlage(db, wb_daten, autos, *, sensor_mapping=None, dienstliche_wallbox=None):
    """``autos`` = [(bez, dienstlich, verbrauch_daten, provenance)]."""
    j, m = _vormonat()
    geraete = [("wallbox", "WB", False)] + [("e-auto", b, d) for b, d, _, _ in autos]
    if dienstliche_wallbox is not None:
        geraete.append(("wallbox", "WB-Firma", True))
    a, invs = await _anlage(db, *geraete)
    if wb_daten is not None:
        db.add(InvestitionMonatsdaten(investition_id=invs[0].id, jahr=j, monat=m, verbrauch_daten=wb_daten))
    for inv, (_b, _d, daten, prov) in zip(invs[1:], autos):
        db.add(InvestitionMonatsdaten(investition_id=inv.id, jahr=j, monat=m,
                                      verbrauch_daten=daten, source_provenance=prov))
    if dienstliche_wallbox is not None:
        db.add(InvestitionMonatsdaten(investition_id=invs[-1].id, jahr=j, monat=m,
                                      verbrauch_daten=dienstliche_wallbox))
    if sensor_mapping is not None:
        a.sensor_mapping = sensor_mapping(invs)
    await db.commit()
    return await _checker(db, a.id)


@pytest.mark.asyncio
async def test_s2_6_autos_mehr_als_die_wallbox_warnt(db):
    erg = await _checker_anlage(db, {"ladung_kwh": 100.0}, [
        ("A", False, {"ladung_pv_kwh": 100.0, "ladung_netz_kwh": 200.0}, None)])
    assert [e.schwere for e in erg] == ["warning"]
    assert "300" in erg[0].details and "100" in erg[0].details
    assert "Steckdose" in erg[0].details and "unterwegs" in erg[0].details


@pytest.mark.asyncio
async def test_s2_6_gemessener_dienstwagen_zaehlt_in_den_ueberschuss(db):
    erg = await _checker_anlage(db, {"ladung_kwh": 100.0}, [
        ("A", False, {"ladung_netz_kwh": 80.0}, None),
        ("D", True, {"ladung_netz_kwh": 80.0, "km_gefahren": 500.0}, None)])
    assert [e.schwere for e in erg] == ["warning"]


@pytest.mark.parametrize("wallbox, autos", [(50.0, 59.0), (400.0, 430.0)])
@pytest.mark.asyncio
async def test_s2_6_ueberschuss_innerhalb_der_toleranz_still(db, wallbox, autos):
    """9 kWh bei 50 (< 10 kWh) und 30 kWh bei 400 (< 10 %) melden nichts."""
    erg = await _checker_anlage(db, {"ladung_kwh": wallbox}, [
        ("A", False, {"ladung_netz_kwh": autos}, None)])
    assert erg == []


@pytest.mark.asyncio
async def test_s2_6_wallbox_leer_still(db):
    erg = await _checker_anlage(db, None, [("A", False, {"ladung_netz_kwh": 300.0}, None)])
    assert erg == []


@pytest.mark.asyncio
async def test_s2_6_reiner_schaetzfall_still(db):
    erg = await _checker_anlage(db, {"ladung_kwh": 100.0}, [
        ("A", False, {"km_gefahren": 800.0, "verbrauch_kwh": 400.0}, None)])
    assert erg == []


@pytest.mark.asyncio
async def test_s2_6_altwert_neben_wallbox_still(db):
    """`ladung_kwh` mit Herkunft `legacy:unknown` ist keine Messung (Regel 8)."""
    erg = await _checker_anlage(db, {"ladung_kwh": 100.0}, [
        ("A", False, {"ladung_kwh": 500.0}, PROV_ALT)])
    assert erg == []
    # Gegenprobe: dieselbe Zahl als „Heim: gesamt" (Herkunft Formular) meldet
    erg2 = await _checker_anlage(db, {"ladung_kwh": 100.0}, [
        ("A", False, {"ladung_kwh": 500.0}, PROV_FORM)])
    assert [e.schwere for e in erg2] == ["warning"]


@pytest.mark.asyncio
async def test_s2_6_schon_gemeldete_doppel_entity_still(db):
    def mapping(invs):
        return {"investitionen": {
            str(invs[0].id): {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": "sensor.wb"}}},
            str(invs[1].id): {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": "sensor.wb"}}},
        }}
    erg = await _checker_anlage(db, {"ladung_kwh": 100.0}, [
        ("A", False, {"ladung_kwh": 300.0}, PROV_FORM)], sensor_mapping=mapping)
    assert erg == []


@pytest.mark.asyncio
async def test_s2_6_heimladung_am_dienstwagen_fehlt_hinweis(db):
    erg = await _checker_anlage(db, {"ladung_kwh": 300.0}, [
        ("A", False, {"km_gefahren": 800.0}, None),
        ("Firmenwagen", True, {"km_gefahren": 1200.0}, None)])
    assert [e.schwere for e in erg] == ["info"]
    assert "Firmenwagen" in erg[0].meldung
    assert "trägt 0 ein" in erg[0].details


@pytest.mark.asyncio
async def test_s2_6_dienstwagen_mit_0_oder_ohne_fahrt_oder_dienstlicher_wallbox_still(db):
    mit_null = await _checker_anlage(db, {"ladung_kwh": 300.0}, [
        ("Firmenwagen", True, {"km_gefahren": 1200.0, "ladung_netz_kwh": 0.0}, None)])
    assert mit_null == []
    ohne_fahrt = await _checker_anlage(db, {"ladung_kwh": 300.0}, [
        ("Firmenwagen", True, {"km_gefahren": 0.0}, None)])
    assert ohne_fahrt == []
    wallbox_0 = await _checker_anlage(db, {"ladung_kwh": 0.0}, [
        ("Firmenwagen", True, {"km_gefahren": 1200.0}, None)])
    assert wallbox_0 == []
    firma = await _checker_anlage(db, {"ladung_kwh": 300.0}, [
        ("Firmenwagen", True, {"km_gefahren": 1200.0}, None)],
        dienstliche_wallbox={"ladung_kwh": 200.0})
    assert firma == []


# ═════════════════════════════════════════════════════════════════════════════
# S2-7 — Community E3 (das Wallbox-Feld trägt nur die private Ladung)
# ═════════════════════════════════════════════════════════════════════════════

async def _community(db, wb_daten, autos, *, dienstliche_wallbox=None):
    """``autos`` = [(bez, dienstlich, verbrauch_daten, provenance)] — Monat 06/2026."""
    from backend.services.community_service import prepare_community_data
    geraete = [("pv-module", "Dach", False), ("wallbox", "WB", False)]
    geraete += [("e-auto", b, d) for b, d, _, _ in autos]
    if dienstliche_wallbox is not None:
        geraete.append(("wallbox", "WB-Firma", True))
    a, invs = await _anlage(db, *geraete)
    invs[0].leistung_kwp = 10.0
    db.add(Monatsdaten(anlage_id=a.id, jahr=2026, monat=6, einspeisung_kwh=400.0, netzbezug_kwh=100.0))
    db.add(InvestitionMonatsdaten(investition_id=invs[0].id, jahr=2026, monat=6,
                                  verbrauch_daten={"pv_erzeugung_kwh": 1000.0}))
    db.add(InvestitionMonatsdaten(investition_id=invs[1].id, jahr=2026, monat=6, verbrauch_daten=wb_daten))
    for inv, (_b, _d, daten, prov) in zip(invs[2:], autos):
        db.add(InvestitionMonatsdaten(investition_id=inv.id, jahr=2026, monat=6,
                                      verbrauch_daten=daten, source_provenance=prov))
    if dienstliche_wallbox is not None:
        db.add(InvestitionMonatsdaten(investition_id=invs[-1].id, jahr=2026, monat=6,
                                      verbrauch_daten=dienstliche_wallbox))
    await db.commit()
    data = await prepare_community_data(db, a.id)
    return data["monatswerte"][0]


WB_E3 = {"ladung_kwh": 400.0, "ladung_pv_kwh": 200.0, "ladevorgaenge": 20}


@pytest.mark.asyncio
async def test_s2_7_dienstwagen_gemessen_kuerzt_beide_wallbox_felder(db):
    mw = await _community(db, WB_E3, [
        ("A", False, {"km_gefahren": 1000.0}, None),
        ("D", True, {"km_gefahren": 800.0, "ladung_kwh": 150.0}, PROV_FORM)])
    # Dienstwagen „Heim: gesamt" 150 mit dem Wallbox-Anteil 50 % ⇒ 75 PV / 75 Netz
    assert mw["wallbox_ladung_kwh"] == pytest.approx(250.0)
    assert mw["wallbox_ladung_pv_kwh"] == pytest.approx(125.0)
    assert mw["wallbox_ladung_pv_kwh"] <= mw["wallbox_ladung_kwh"], "PV-Anteil ≤ 100 %"
    assert "wallbox_ladevorgaenge" not in mw, "Dienstwagen kann an der Wallbox geladen haben"


@pytest.mark.asyncio
async def test_s2_7_dienstwagen_ohne_messung_wallbox_feld_weg(db):
    mw = await _community(db, WB_E3, [
        ("A", False, {"km_gefahren": 1000.0}, None),
        ("D", True, {"km_gefahren": 800.0, "verbrauch_kwh": 150.0}, None)])
    assert "wallbox_ladung_kwh" not in mw and "wallbox_ladung_pv_kwh" not in mw
    assert "wallbox_ladevorgaenge" not in mw


@pytest.mark.asyncio
async def test_s2_7_kein_dienstwagen_wallbox_ganz(db):
    mw = await _community(db, WB_E3, [("A", False, {"km_gefahren": 1000.0}, None)])
    assert mw["wallbox_ladung_kwh"] == pytest.approx(400.0)
    assert mw["wallbox_ladung_pv_kwh"] == pytest.approx(200.0)
    assert mw["wallbox_ladevorgaenge"] == 20


@pytest.mark.asyncio
async def test_s2_7_rest_kleiner_gleich_0_feld_weg_nie_negativ(db):
    """Schema `ge=0`: ein negativer Wert wiese den ganzen Submit ab."""
    mw = await _community(db, WB_E3, [
        ("D", True, {"km_gefahren": 800.0, "ladung_pv_kwh": 300.0, "ladung_netz_kwh": 200.0}, None)])
    assert "wallbox_ladung_kwh" not in mw and "wallbox_ladung_pv_kwh" not in mw
    assert all(v >= 0 for v in mw.values() if isinstance(v, (int, float)))


@pytest.mark.asyncio
async def test_s2_7_ladevorgaenge_bleiben_bei_dienstlicher_wallbox(db):
    mw = await _community(db, WB_E3, [
        ("A", False, {"km_gefahren": 1000.0}, None),
        ("D", True, {"km_gefahren": 800.0}, None)], dienstliche_wallbox={"ladung_kwh": 100.0})
    assert mw["wallbox_ladung_kwh"] == pytest.approx(400.0)
    assert mw["wallbox_ladevorgaenge"] == 20


@pytest.mark.asyncio
async def test_s2_7_e_auto_seite_nur_private_messwerte_keine_schaetzung(db):
    mw = await _community(db, WB_E3, [
        ("A", False, {"km_gefahren": 1000.0, "verbrauch_kwh": 180.0}, None),
        ("B", False, {"km_gefahren": 500.0, "ladung_pv_kwh": 30.0, "ladung_netz_kwh": 20.0}, None),
        ("D", True, {"km_gefahren": 800.0, "ladung_kwh": 150.0}, PROV_FORM)])
    assert mw["eauto_ladung_gesamt_kwh"] == pytest.approx(50.0), "nur B gemessen, kein Rest, kein Dienstwagen"
    assert mw["eauto_ladung_pv_kwh"] == pytest.approx(30.0)


# ═════════════════════════════════════════════════════════════════════════════
# S2-8 — Regel 8 „in Betrieb" an der letzten Stelle (`live_sensor_config`)
# ═════════════════════════════════════════════════════════════════════════════

def test_s2_8_wallbox_verdraengt_das_auto_nur_wenn_sie_am_tag_in_betrieb_ist():
    from backend.models.investition import Investition as Inv
    from backend.services.live_sensor_config import baue_investitions_serien
    wb = Inv(id=1, typ="wallbox", bezeichnung="WB", anschaffungsdatum=date(2026, 7, 1), aktiv=True)
    ea = Inv(id=2, typ="e-auto", bezeichnung="Auto", anschaffungsdatum=date(2024, 1, 1), aktiv=True)
    live = {"1": {"leistung_w": "sensor.wb_w"}, "2": {"leistung_w": "sensor.auto_w"}}
    invs = {"1": wb, "2": ea}
    vorher, _ = baue_investitions_serien(live, invs, tag=date(2026, 6, 15))
    danach, _ = baue_investitions_serien(live, invs, tag=date(2026, 7, 15))
    assert {s.kategorie for s in vorher} == {"wallbox", "eauto"}, "vor der Anschaffung zählt das Auto"
    assert {s.kategorie for s in danach} == {"wallbox"}
    # ohne Tag (Aufrufer hat schon gefiltert) wie bisher
    ohne, _ = baue_investitions_serien(live, invs)
    assert {s.kategorie for s in ohne} == {"wallbox"}


def test_s2_8_live_pfad_reicht_seinen_tag_durch():
    """Der Live-/Vortags-Pfad baut die Serien für EINEN Tag — er muss ihn übergeben
    (sonst lädt er „heute aktive" Investitionen und die Regel fragt wieder „vorhanden").
    Quelltext-Probe nach dem Muster von `test_serien_aufbau_symmetrie_m1.py`."""
    import inspect
    from backend.services import live_tagesverlauf_service as svc
    src = inspect.getsource(svc)
    assert "baue_investitions_serien(\n        inv_live_map, investitionen, tag=start.date()," in src


def test_s2_7_dienstwagen_in_betrieb_ohne_zeile_ist_ungemessen():
    """Master 26.09.: ein Dienstwagen in Betrieb ohne Monatszeile hat keine eigene Messung."""
    e = _e({A: A_GEMESSEN}, dienstwagen_in_betrieb=[D])
    assert D in e.dienstwagen_ungemessen
    assert D not in e.dienstlich_je_inv, "keine dienstliche Menge (Fahrverbrauch unbekannt)"
    assert e.rest_nicht_zugeordnet_kwh == pytest.approx(300.0), "kein Abzug vom Rest"
    # neben einer dienstlichen Wallbox in Betrieb nicht (dort ist sie die dienstliche Ladung)
    firma = _e({A: A_GEMESSEN}, dienstwagen_in_betrieb=[D],
               dienstliche_wallbox_je_inv={7: {"ladung_kwh": 50.0}}, dienstliche_wallbox_in_betrieb=True)
    assert D not in firma.dienstwagen_ungemessen


@pytest.mark.asyncio
async def test_s2_7_dienstwagen_ohne_zeile_wallbox_feld_weg(db):
    from backend.services.community_service import prepare_community_data
    a, invs = await _anlage(db, ("pv-module", "Dach", False), ("wallbox", "WB", False),
                            ("e-auto", "A", False), ("e-auto", "D", True))
    invs[0].leistung_kwp = 10.0
    db.add(Monatsdaten(anlage_id=a.id, jahr=2026, monat=6, einspeisung_kwh=400.0, netzbezug_kwh=100.0))
    db.add(InvestitionMonatsdaten(investition_id=invs[0].id, jahr=2026, monat=6,
                                  verbrauch_daten={"pv_erzeugung_kwh": 1000.0}))
    db.add(InvestitionMonatsdaten(investition_id=invs[1].id, jahr=2026, monat=6, verbrauch_daten=WB_E3))
    db.add(InvestitionMonatsdaten(investition_id=invs[2].id, jahr=2026, monat=6,
                                  verbrauch_daten={"km_gefahren": 1000.0}))
    await db.commit()  # der Dienstwagen D hat KEINE Monatszeile
    mw = (await prepare_community_data(db, a.id))["monatswerte"][0]
    assert "wallbox_ladung_kwh" not in mw and "wallbox_ladung_pv_kwh" not in mw
    assert "wallbox_ladevorgaenge" not in mw


@pytest.mark.asyncio
async def test_s2_6_dienstwagen_ohne_zeile_hinweis_schweigt(db):
    """E7 sieht denselben Fall: ohne Zeile hat der Dienstwagen 0 km ⇒ „gefahren" ist nicht
    erfüllt, der Hinweis schweigt (Konzept Regel 7: nur wenn der Dienstwagen gefahren ist)."""
    erg = await _checker_anlage(db, {"ladung_kwh": 300.0}, [("A", False, {"km_gefahren": 800.0}, None)])
    assert erg == []
    from sqlalchemy import select
    a_id = (await db.execute(select(Anlage.id).order_by(Anlage.id.desc()))).scalars().first()
    db.add(Investition(anlage_id=a_id, typ="e-auto", bezeichnung="D-ohne-Zeile",
                       anschaffungsdatum=date(2024, 1, 1), parameter={"ist_dienstlich": True}))
    await db.commit()
    assert await _checker(db, a_id) == []


# ═════════════════════════════════════════════════════════════════════════════
# Nachträge der Nachmessung (F1, F2, F4; Master 26.09.)
# ═════════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_f1_wallbox_ersparnis_hoechstens_aus_der_messung_der_wallbox(db):
    """E2-Fall: Autos (300) > Wallbox (100) ⇒ Basis der Wallbox-Ersparnis 100, nicht 300."""
    from backend.api.routes.investitionen.dashboard_wallbox import get_wallbox_dashboard
    a, invs = await _anlage(db, ("wallbox", "WB", False), ("e-auto", "A", False))
    db.add(InvestitionMonatsdaten(investition_id=invs[0].id, jahr=2026, monat=6,
                                  verbrauch_daten={"ladung_kwh": 100.0, "ladung_pv_kwh": 0.0}))
    db.add(InvestitionMonatsdaten(investition_id=invs[1].id, jahr=2026, monat=6,
                                  verbrauch_daten={"ladung_pv_kwh": 0.0, "ladung_netz_kwh": 300.0}))
    await db.commit()
    (karte,) = await get_wallbox_dashboard(anlage_id=a.id, strompreis_cent=None, db=db)
    z = karte.zusammenfassung
    assert z["gesamt_heim_ladung_kwh"] == pytest.approx(100.0)
    assert z["heim_als_extern_kosten_euro"] == pytest.approx(100.0 * 0.50), "Basis 100, nicht 300"


@pytest.mark.asyncio
async def test_f2_community_e_auto_seite_ohne_altwert_neben_wallbox(db):
    alt = await _community(db, WB_E3, [("A", False, {"km_gefahren": 800.0, "ladung_kwh": 80.0}, PROV_ALT)])
    assert "eauto_ladung_gesamt_kwh" not in alt, "Altwert neben Wallbox ist kein Messwert"
    form = await _community(db, WB_E3, [("A", False, {"km_gefahren": 800.0, "ladung_kwh": 80.0}, PROV_FORM)])
    assert form["eauto_ladung_gesamt_kwh"] == pytest.approx(80.0), "„Heim: gesamt“ mit Herkunft zählt"


@pytest.mark.asyncio
async def test_f2_community_altwert_ohne_wallbox_zaehlt(db):
    """Steckerlader: ohne Wallbox zählt der alte Gesamtwert (Regel 2)."""
    from backend.services.community_service import prepare_community_data
    a, invs = await _anlage(db, ("pv-module", "Dach", False), ("e-auto", "A", False))
    invs[0].leistung_kwp = 10.0
    db.add(Monatsdaten(anlage_id=a.id, jahr=2026, monat=6, einspeisung_kwh=400.0, netzbezug_kwh=100.0))
    db.add(InvestitionMonatsdaten(investition_id=invs[0].id, jahr=2026, monat=6,
                                  verbrauch_daten={"pv_erzeugung_kwh": 1000.0}))
    db.add(InvestitionMonatsdaten(investition_id=invs[1].id, jahr=2026, monat=6,
                                  verbrauch_daten={"km_gefahren": 800.0, "ladung_kwh": 80.0},
                                  source_provenance=PROV_ALT))
    await db.commit()
    mw = (await prepare_community_data(db, a.id))["monatswerte"][0]
    assert mw["eauto_ladung_gesamt_kwh"] == pytest.approx(80.0)


def test_f4_null_km_nennt_den_gepflegten_vergleichsverbrauch():
    from backend.services.eauto_wirtschaftlichkeit import berechne_eauto_ersparnis
    erg = berechne_eauto_ersparnis(
        km_gefahren=0.0, ladung_netz_kwh=10.0, ladung_extern_euro=0.0,
        ladung_pv_kwh=0.0, pv_strompreis_cent=30.0,  # N-672: ohne PV-Ladung
        wallbox_strompreis_cent=30.0, eauto_parameter={"vergleich_verbrauch_l_100km": 5.5},
    )
    assert erg.verwendeter_verbrauch_l_100km == pytest.approx(5.5)
    assert erg.ersparnis_euro == pytest.approx(-3.0)


# ═════════════════════════════════════════════════════════════════════════════
# Stufe 2a «E-Mobilität abschließen» (15.12.2026) — Fahrzeugart (E-15, E-16, E-17, E-19)
# ═════════════════════════════════════════════════════════════════════════════

G = 4


def test_2a_gast_vom_rest_abgezogen_nie_empfaenger_und_w1():
    """E-19 Satz 2: «Heim: gesamt» eines Gastfahrzeugs wird vom Rest abgezogen (Wallbox-Anteil 50 % ⇒ 50/50) und steht
    eigens; das private Auto bekommt den Rest. Gegenproben: ohne Zahl wirkungslos; nur ein Gast ⇒ W-1 (die Wallbox ist
    das private Auto, der Gast zählt dafür nicht als Fahrzeug)."""
    e = _e({B: B_OHNE}, gast_je_inv={G: {"ladung_kwh": 100.0}}, heim_gesamt={G})
    assert e.je_auto[B].ladung_kwh == pytest.approx(300.0) and G not in e.je_auto
    assert _pn(e.gast_je_auto[G]) == (pytest.approx(50.0), pytest.approx(50.0))
    assert e.pool.ladung_kwh + e.gast_je_auto[G].ladung_kwh == pytest.approx(e.wallbox_summe.ladung_kwh)
    ohne_zahl = _e({B: B_OHNE}, gast_je_inv={G: {"km_gefahren": 300.0}})
    assert ohne_zahl.gast_je_auto == {} and ohne_zahl.je_auto[B].ladung_kwh == pytest.approx(400.0)
    nur_gast = _e({}, gast_je_inv={G: {"ladung_kwh": 100.0}}, heim_gesamt={G})
    assert nur_gast.pool.ladung_kwh == pytest.approx(300.0) and nur_gast.rest_zugeordnet is True
    assert nur_gast.gast_je_auto[G].ladung_kwh == pytest.approx(100.0)


def test_2a_fahrzeugart_km_des_monats_und_schreib_regel():
    """Die eine Lese-Stelle (E-15/E-16/E-19 Satz 3/4) und die Regel der Schreib-Route."""
    from backend.core.investition_parameter import (
        fahrzeugart, fahrzeugart_fehler, km_des_monats, mit_km_bestaetigt,
    )
    E_, H_, G_ = {}, {"fahrzeugart": "plug_in_hybrid"}, {"fahrzeugart": "gastfahrzeug"}
    assert (fahrzeugart(E_), fahrzeugart({"fahrzeugart": " Plug_In_Hybrid "}), fahrzeugart({"fahrzeugart": "x"})) == (
        "elektroauto", "plug_in_hybrid", "elektroauto")
    assert km_des_monats(E_, {}, 2026, 6) == 0.0, "Elektroauto: fehlender Wert ist 0 (wie am HEAD)"
    assert km_des_monats(H_, {}, 2026, 6) is None, "Hybrid: fehlender Wert ist nicht erfasst"
    assert km_des_monats(H_, {"km_gefahren": 0}, 2026, 6) == 0.0, "eingetragene 0 ist ein Wert"
    assert km_des_monats(H_, {}, 2026, 6, quelle_zugeordnet=True) == 0.0, "laufend: zugeordnete Quelle zählt"
    assert km_des_monats(G_, {"km_gefahren": 300}, 2026, 6) is None, "Gast: nie km"
    offen = {**H_, "km_bestaetigt_ab": "offen"}
    assert km_des_monats(offen, {"km_gefahren": 900}, 2026, 6) is None
    ab_juni = mit_km_bestaetigt(offen, 2026, 6)
    assert ab_juni["km_bestaetigt_ab"] == "2026-06" and offen["km_bestaetigt_ab"] == "offen", "Kopie"
    assert (km_des_monats(ab_juni, {"km_gefahren": 900}, 2026, 5),
            km_des_monats(ab_juni, {"km_gefahren": 900}, 2026, 6)) == (None, 900.0)
    assert fahrzeugart_fehler("e-auto", {**G_, "ist_dienstlich": True}) is not None
    assert fahrzeugart_fehler("e-auto", {"fahrzeugart": "lkw"}) is not None
    assert fahrzeugart_fehler("e-auto", G_) is None and fahrzeugart_fehler("e-auto", {}) is None
    assert fahrzeugart_fehler("wallbox", {"fahrzeugart": "lkw"}) is None

    # E-19 Satz 1/4 (Nachbesserung N1): die km der Rest-Verteilung und des Extern-Anteils kommen aus derselben Regel —
    # ein bestehender Hybrid «offen» mit rohen 1500 km bekommt neben A (1000 km) nichts; nach der Bestätigung teilen
    # beide nach km. Gegenprobe im selben Test: ohne Fahrzeugart (Elektroauto) teilen die rohen km wie vorher.
    from backend.services.eauto_wirtschaftlichkeit import build_emob_pool_ctx, emob_extern_im_monat

    daten = {(1, 2026, 6): {"km_gefahren": 1000}, (2, 2026, 6): {"km_gefahren": 1500},
             (30, 2026, 6): {"ladung_kwh": 200.0, "ladung_pv_kwh": 80.0, "ladung_extern_kwh": 10.0,
                             "ladung_extern_euro": 5.0}}
    for b_param, erwartet_a, erwartet_b, nenner in ((offen, 200.0, 0.0, 1000.0), (ab_juni, 80.0, 120.0, 2500.0),
                                                     ({}, 80.0, 120.0, 2500.0)):
        ctx = build_emob_pool_ctx(daten, {1, 2}, {30}, fahrzeug_je_inv={1: {}, 2: b_param})
        je_auto = ctx.entscheide[(2026, 6)].je_auto
        assert (je_auto[1].ladung_kwh, je_auto[2].ladung_kwh) == pytest.approx((erwartet_a, erwartet_b)), b_param
        assert ctx.eauto_km_by_month[(2026, 6)] == nenner, "Nenner des Extern-Anteils nach derselben Regel"
        assert emob_extern_im_monat(ctx, 1000.0, 2026, 6, {})[0] == pytest.approx(10.0 * 1000.0 / nenner)


@pytest.mark.asyncio
async def test_2a_umstellung_beim_start_und_routen(db, monkeypatch):
    """E-19 Satz 4: die Start-Umstellung (idempotent, nur mit gepflegtem Eigenverbrauch und ohne Fahrzeugart) und die
    Routen — 400 für Gast + Dienstwagen und unbekannte Werte, Bestätigung der km ab dem laufenden Monat."""
    from fastapi import HTTPException

    from backend.api.routes.investitionen import crud
    from backend.api.routes.investitionen.schemas import InvestitionCreate, InvestitionUpdate
    from backend.core.database import _migrate_eauto_fahrzeugart_backfill
    from backend.services import emob_heimlade_quellen

    a, (hyb, bev, gewaehlt) = await _anlage(db, ("e-auto", "Hybrid", False), ("e-auto", "BEV", False),
                                            ("e-auto", "Gewählt", False))
    hyb.parameter = {"eigener_verbrauch_l_100km": 5.5, "elektrischer_fahranteil_prozent": 40}
    gewaehlt.parameter = {"eigener_verbrauch_l_100km": 5.5, "fahrzeugart": "elektroauto"}
    bev.parameter = {"eigener_verbrauch_l_100km": 0}
    await db.commit()
    for _ in range(2):  # idempotent
        await (await db.connection()).run_sync(_migrate_eauto_fahrzeugart_backfill)
        await db.commit()
    for inv in (hyb, bev, gewaehlt):
        await db.refresh(inv)
    assert hyb.parameter == {"eigener_verbrauch_l_100km": 5.5, "elektrischer_fahranteil_prozent": 40,
                             "fahrzeugart": "plug_in_hybrid", "km_bestaetigt_ab": "offen"}, "nichts gelöscht"
    assert bev.parameter == {"eigener_verbrauch_l_100km": 0}
    assert gewaehlt.parameter == {"eigener_verbrauch_l_100km": 5.5, "fahrzeugart": "elektroauto"}

    with pytest.raises(HTTPException) as ex:
        await crud.create_investition(InvestitionCreate(
            anlage_id=a.id, typ="e-auto", bezeichnung="Gast", anschaffungsdatum=date(2024, 1, 1),
            parameter={"fahrzeugart": "gastfahrzeug", "ist_dienstlich": True}), db=db)
    assert ex.value.status_code == 400
    with pytest.raises(HTTPException) as ex:
        await crud.update_investition(bev.id, InvestitionUpdate(parameter={"fahrzeugart": "lkw"}), db=db)
    assert ex.value.status_code == 400
    gast = await crud.create_investition(InvestitionCreate(
        anlage_id=a.id, typ="e-auto", bezeichnung="Gast", anschaffungsdatum=date(2024, 1, 1),
        parameter={"fahrzeugart": "gastfahrzeug"}), db=db)
    assert gast.parameter == {"fahrzeugart": "gastfahrzeug"}
    # Nachbesserung 2b N5: ein E-Auto mit «Eigener Verbrauch» und ohne Fahrzeugart kommt über POST/PUT als Plug-in-Hybrid
    # «offen» herein — dieselbe Regel wie die Start-Umstellung (`fahrzeugart_aus_altbestand`). Gegenproben: mit
    # Fahrzeugart oder mit 0 bleibt alles; ein PUT behält eine gegebene Bestätigung nicht, wenn die Fahrzeugart fehlt — wie
    # der nächste Start es täte.
    alt = await crud.create_investition(InvestitionCreate(
        anlage_id=a.id, typ="e-auto", bezeichnung="Alt", anschaffungsdatum=date(2024, 1, 1),
        parameter={"eigener_verbrauch_l_100km": 6.0}), db=db)
    assert alt.parameter == {"eigener_verbrauch_l_100km": 6.0, "fahrzeugart": "plug_in_hybrid", "km_bestaetigt_ab": "offen"}
    for p_ein in ({"eigener_verbrauch_l_100km": 6.0, "fahrzeugart": "elektroauto"}, {"eigener_verbrauch_l_100km": 0}):
        neu = await crud.create_investition(InvestitionCreate(
            anlage_id=a.id, typ="e-auto", bezeichnung="Neu", anschaffungsdatum=date(2024, 1, 1), parameter=p_ein), db=db)
        assert neu.parameter == p_ein
    for p_ein, erwartet in (({"eigener_verbrauch_l_100km": 4.0},
                             {"eigener_verbrauch_l_100km": 4.0, "fahrzeugart": "plug_in_hybrid", "km_bestaetigt_ab": "offen"}),
                            ({"eigener_verbrauch_l_100km": 0}, {"eigener_verbrauch_l_100km": 0})):
        leer = await crud.create_investition(InvestitionCreate(
            anlage_id=a.id, typ="e-auto", bezeichnung="Put", anschaffungsdatum=date(2024, 1, 1), parameter={}), db=db)
        put = await crud.update_investition(leer.id, InvestitionUpdate(parameter=p_ein), db=db)
        assert put.parameter == erwartet, p_ein
    # B4 (Gernot 15.12.2026: «Gast trägt keine Kosten», E-15): abgewiesen wird ein Gast mit Kosten — beim Anlegen, beim
    # Nachtragen und beim Umstellen auf Gast mit stehenden Kosten; es zählt der Stand NACH dem Schreiben.
    for kosten in ({"anschaffungskosten_gesamt": 5000.0}, {"anschaffungskosten_alternativ": 1.0},
                   {"betriebskosten_jahr": 120.0}):
        with pytest.raises(HTTPException) as ex:
            await crud.create_investition(InvestitionCreate(
                anlage_id=a.id, typ="e-auto", bezeichnung="Gast", anschaffungsdatum=date(2024, 1, 1),
                parameter={"fahrzeugart": "gastfahrzeug"}, **kosten), db=db)
        assert ex.value.status_code == 400 and "Gastfahrzeug trägt keine Kosten" in ex.value.detail
    with pytest.raises(HTTPException) as ex:
        await crud.update_investition(gast.id, InvestitionUpdate(betriebskosten_jahr=120.0), db=db)
    assert ex.value.status_code == 400 and "«Betriebskosten/Jahr (€)»" in ex.value.detail
    gewaehlt.anschaffungskosten_gesamt = 30000.0
    await db.commit()
    with pytest.raises(HTTPException) as ex:
        await crud.update_investition(gewaehlt.id, InvestitionUpdate(parameter={"fahrzeugart": "gastfahrzeug"}), db=db)
    assert ex.value.status_code == 400 and "«Anschaffungskosten (€)»" in ex.value.detail
    umgestellt = await crud.update_investition(gewaehlt.id, InvestitionUpdate(
        parameter={"fahrzeugart": "gastfahrzeug"}, anschaffungskosten_gesamt=None), db=db)
    assert (umgestellt.parameter["fahrzeugart"], umgestellt.anschaffungskosten_gesamt) == ("gastfahrzeug", None)
    dw_kosten = await crud.create_investition(InvestitionCreate(  # Gegenprobe: ein Dienstwagen behält Kosten (E-7)
        anlage_id=a.id, typ="e-auto", bezeichnung="DW", anschaffungsdatum=date(2024, 1, 1),
        parameter={"ist_dienstlich": True}, anschaffungskosten_gesamt=40000.0), db=db)
    assert dw_kosten.anschaffungskosten_gesamt == 40000.0

    monkeypatch.setattr(emob_heimlade_quellen, "laufender_monat", lambda: (2026, 12))
    with pytest.raises(HTTPException) as ex:
        await crud.km_bestaetigen(bev.id, db=db)
    assert ex.value.status_code == 400, "nur bei einem Plug-in-Hybrid"

    # Nachbesserung N2 (E-19 Satz 4 «ändert oder bestätigt»): eine neue Zuordnung von «Gefahrene km» am Hybrid «offen»
    # setzt die Schwelle auf den laufenden Monat; Elektroauto und Gast bleiben unberührt (Gegenprobe), ein Hybrid mit
    # Monat auch (auch bei «Keine»).
    from backend.api.routes.datenquellen import QuelleSetRequest, set_feld_quelle
    from backend.services.datenquellen_resolver import QUELLE_HA_APP, QUELLE_KEINE

    for inv in (bev, gast, hyb):
        await set_feld_quelle(a.id, f"inv_energy_{inv.id}_km_gefahren",
                              QuelleSetRequest(quelle=QUELLE_HA_APP, entity_id=f"sensor.km_{inv.id}"), db)
        await db.refresh(inv)
    assert bev.parameter == {"eigener_verbrauch_l_100km": 0}
    assert gast.parameter == {"fahrzeugart": "gastfahrzeug"}
    assert hyb.parameter["km_bestaetigt_ab"] == "2026-12"
    monkeypatch.setattr(emob_heimlade_quellen, "laufender_monat", lambda: (2027, 1))
    await set_feld_quelle(a.id, f"inv_energy_{hyb.id}_km_gefahren", QuelleSetRequest(quelle=QUELLE_KEINE), db)
    await db.refresh(hyb)
    assert hyb.parameter["km_bestaetigt_ab"] == "2026-12", "mit Monat: keine Wirkung"

    neu = await crud.km_bestaetigen(hyb.id, db=db)
    assert neu.parameter["km_bestaetigt_ab"] == "2027-01", "die Route bestätigt ab dem laufenden Monat"
    assert neu.parameter["elektrischer_fahranteil_prozent"] == 40
    # Stufe 2b: das Formular schickt die beim Öffnen gelesenen Parameter zurück — die Schreib-Route behält die
    # gespeicherte Schwelle (auch ohne den Schlüssel); ohne gespeicherte Schwelle setzt das Formular keine.
    for gesendet in ({**neu.parameter, "km_bestaetigt_ab": "offen"}, {"fahrzeugart": "plug_in_hybrid"}):
        neu = await crud.update_investition(hyb.id, InvestitionUpdate(parameter=gesendet), db=db)
        assert neu.parameter["km_bestaetigt_ab"] == "2027-01", gesendet
    neu = await crud.update_investition(bev.id, InvestitionUpdate(
        parameter={"fahrzeugart": "plug_in_hybrid", "km_bestaetigt_ab": "offen"}), db=db)
    assert "km_bestaetigt_ab" not in neu.parameter, "nur die Route, die Kilometer-Zuordnung und der Start schreiben sie"


async def _welt_2a(db):
    """Wallbox 400 (200 PV), Elektroauto A 1000 km, Plug-in-Hybrid H mit «Heim: gesamt» 50 und Extern 20 kWh/12 € ohne km,
    Gastfahrzeug G mit «Heim: gesamt» 100, Dienstwagen DW mit 800 km und «Heim: gesamt» 0 (40 000 €, Alternative 30 000 €) — Monat 06/2026,
    mit PV, Monatsdaten und Tarif für Cockpit, Hubs, Community, HA-Export, Aussichten und ROI."""
    a, invs = await _anlage(db, ("pv-module", "Dach", False), ("wallbox", "WB", False), ("e-auto", "A", False),
                            ("e-auto", "H", False), ("e-auto", "G", False), ("e-auto", "DW", True))
    pv, wb, ea, h, g, dw = invs
    pv.leistung_kwp = 10.0
    pv.anschaffungskosten_gesamt = 12000.0
    h.parameter = {"fahrzeugart": "plug_in_hybrid"}
    g.parameter = {"fahrzeugart": "gastfahrzeug"}
    # B3/B6: ein Dienstwagen mit Kosten und Jahresfahrleistung, «Heim: gesamt» 0 (E-6) — ROI «nicht bewertet», Kosten
    # bleiben.
    dw.parameter = {"ist_dienstlich": True, "jahresfahrleistung_km": 20000}
    dw.anschaffungskosten_gesamt, dw.anschaffungskosten_alternativ = 40000.0, 30000.0
    db.add(Monatsdaten(anlage_id=a.id, jahr=2026, monat=6, einspeisung_kwh=400.0, netzbezug_kwh=100.0))
    db.add(Strompreis(anlage_id=a.id, verwendung="allgemein", gueltig_ab=date(2024, 1, 1),
                      netzbezug_arbeitspreis_cent_kwh=30.0, einspeiseverguetung_cent_kwh=8.0))
    zeilen = {pv: ({"pv_erzeugung_kwh": 1000.0}, None), wb: (WB_400, None), ea: ({"km_gefahren": 1000.0}, None),
              h: ({"ladung_kwh": 50.0, "ladung_extern_kwh": 20.0, "ladung_extern_euro": 12.0}, PROV_FORM),
              g: ({"ladung_kwh": 100.0}, PROV_FORM), dw: ({"km_gefahren": 800.0, "ladung_kwh": 0.0}, PROV_FORM)}
    imd = {}
    for inv, (daten, prov) in zeilen.items():
        imd[inv.id] = InvestitionMonatsdaten(investition_id=inv.id, jahr=2026, monat=6, verbrauch_daten=daten,
                                             source_provenance=prov)
        db.add(imd[inv.id])
    await db.commit()
    return a, ea, h, g, dw, imd


async def _sichten_2a(db, a):
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    from backend.api.routes.investitionen.dashboard_eauto import get_eauto_dashboard
    from backend.api.routes.investitionen.dashboard_wallbox import get_wallbox_dashboard
    from backend.services.community_service import prepare_community_data

    (fakt,) = [f for f in await lade_monats_fakten(db, a.id) if f.schluessel == (2026, 6)]
    hub = {d.investition.bezeichnung: d.zusammenfassung for d in await get_eauto_dashboard(a.id, None, db)}
    (wbhub,) = await get_wallbox_dashboard(anlage_id=a.id, strompreis_cent=None, db=db)
    monat = await get_aktueller_monat(a.id, 2026, 6, db)
    mw = (await prepare_community_data(db, a.id))["monatswerte"][0]
    return fakt.emob, hub, wbhub.zusammenfassung, monat, mw


async def _weitere_sichten_2a(db, a):
    """B6: Cockpit-Übersicht, Cockpit → Jahr, Nachhaltigkeit, monats_co2, HA-Export (Anlage und Gerät), Aussichten, ROI."""
    from sqlalchemy import select

    from backend.api.routes.aussichten import get_finanz_prognose
    from backend.api.routes.cockpit.nachhaltigkeit import get_nachhaltigkeit
    from backend.api.routes.cockpit.uebersicht import get_cockpit_uebersicht
    from backend.api.routes.ha_export import calculate_anlage_sensors
    from backend.api.routes.ha_export.investition_sensoren import calculate_investition_sensors
    from backend.api.routes.ha_export.sensoren import _load_emob_pool_ctx
    from backend.api.routes.investitionen.roi import get_roi_dashboard
    from backend.models.strompreis import Strompreis as _Sp
    from backend.services.jahres_aggregat import baue_jahr
    from backend.services.monats_co2 import co2_bilanz_aus_fakt

    (fakt,) = [f for f in await lade_monats_fakten(db, a.id) if f.schluessel == (2026, 6)]
    invs = (await db.execute(select(Investition).where(Investition.anlage_id == a.id))).scalars().all()
    ctx = await _load_emob_pool_ctx(db, invs)
    sp = (await db.execute(select(_Sp).where(_Sp.anlage_id == a.id))).scalars().first()
    geraet = {}
    for inv in invs:
        if inv.typ == "e-auto":
            werte = {sv.definition.key: sv.value for sv in await calculate_investition_sensors(db, inv, sp, ctx)}
            geraet[inv.bezeichnung] = werte.get("e_auto_ersparnis_vs_benzin_euro")
    return {
        "ue": await get_cockpit_uebersicht(anlage_id=a.id, jahr=2026, db=db),
        "jahr": (await baue_jahr(db, a.id, 2026, heute=date(2026, 12, 15)))["kopf"],
        "nachhaltigkeit": await get_nachhaltigkeit(anlage_id=a.id, db=db),
        "monats_co2": co2_bilanz_aus_fakt(fakt, {i.id: i.parameter for i in invs if i.typ == "e-auto"}),
        "ha": {sv.definition.key: sv.value for sv in await calculate_anlage_sensors(db, a)},
        "geraet": geraet,
        "aussichten": await get_finanz_prognose(anlage_id=a.id, monate=12, db=db),
        "roi": await get_roi_dashboard(anlage_id=a.id, strompreis_cent=None, einspeiseverguetung_cent=None,
                                       benzinpreis_euro=None, jahr=None, db=db),
    }


@pytest.mark.asyncio
async def test_2a_hybrid_ohne_km_und_gast_ueber_alle_sichten(db):
    """Eine Welt, alle Sichten: der Gast steht eigens (E-17-Felder in Cockpit → Monat und Wallbox-Hub, abgezogen in der
    Community), der Hybrid ohne km behält seine Ladung, hat aber keine Ersparnis und schickt keine km. Gegenproben in
    derselben Welt: Hybrid mit eingetragener 0 rechnet wie ein Elektroauto; ohne Fahrzeugart ist G ein privates Auto."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.services.monats_fakten import emob_ladung_der_co2_bilanz, extern_euro_der_ersparnis

    a, ea, h, g, dw, imd = await _welt_2a(db)
    emob, hub, wb, monat, mw = await _sichten_2a(db, a)
    assert _pn(emob.je_auto[ea.id]) == (pytest.approx(125.0), pytest.approx(125.0))
    assert _pn(emob.je_auto[h.id]) == (pytest.approx(25.0), pytest.approx(25.0)) and g.id not in emob.je_auto
    assert (emob.ladung_kwh, emob.km, emob.km_nicht_erfasst) == (pytest.approx(300.0), 1000.0, frozenset({h.id}))
    assert (emob.gast_pv_kwh, emob.gast_netz_kwh) == (pytest.approx(50.0), pytest.approx(50.0))
    assert (monat.emob_ladung_kwh, monat.emob_gast_kwh, monat.emob_gast_pv_kwh, monat.emob_nicht_zugeordnet_kwh) == (
        pytest.approx(300.0), pytest.approx(100.0), pytest.approx(50.0), pytest.approx(0.0))
    assert monat.emob_ersparnis_euro == pytest.approx(hub["A"]["ersparnis_vs_benzin_euro"]), "nur A trägt Ersparnis"
    assert (hub["H"]["ersparnis_vs_benzin_euro"], hub["H"]["gesamt_km"], hub["H"]["gesamt_ladung_kwh"]) == (
        None, None, pytest.approx(70.0)), "Heim 50 + Extern 20"
    assert (hub["G"]["fahrzeugart"], hub["G"]["ersparnis_vs_benzin_euro"], hub["G"]["gesamt_ladung_kwh"]) == (
        "gastfahrzeug", None, pytest.approx(100.0))
    assert (wb["emob_gast_kwh"], wb["emob_nicht_zugeordnet_kwh"]) == (pytest.approx(100.0), pytest.approx(0.0))
    assert "eauto_km" not in mw, "ein Hybrid ohne erfasste km lädt — Verbrauch je 100 km wäre zu hoch"
    assert (mw["wallbox_ladung_kwh"], mw["wallbox_ladung_pv_kwh"]) == (pytest.approx(300.0), pytest.approx(150.0))
    # B6: dieselbe Welt über die übrigen Sichten. B1 (E-19 Satz 3): das Extern von H (12 €) zieht keine Ersparnis ab —
    # Übersicht = Cockpit → Jahr = Cockpit → Monat = Hub A. B2 (CO₂ wie Geld): H geht nicht in die CO₂-Bilanz der
    # E-Mobilität ein (nur A: 125/125). B3: der Dienstwagen ist im ROI nicht bewertet, seine Kosten bleiben; der HA-Sensor
    # zeigt wie der Hub 0.
    w = await _weitere_sichten_2a(db, a)
    assert extern_euro_der_ersparnis(emob) == pytest.approx(0.0) and emob.extern_euro == pytest.approx(12.0)
    assert w["ue"].emob_ersparnis_euro == pytest.approx(w["jahr"]["emob_ersparnis_euro"]) == pytest.approx(
        monat.emob_ersparnis_euro) == pytest.approx(hub["A"]["ersparnis_vs_benzin_euro"])
    assert emob_ladung_der_co2_bilanz(emob) == (pytest.approx(125.0), pytest.approx(125.0))
    assert w["ue"].co2_emob_kg == pytest.approx(w["nachhaltigkeit"].co2_emob_kg, abs=0.1) == pytest.approx(
        w["monats_co2"].co2_emob_kg, abs=0.1)
    assert w["ha"]["co2_ersparnis_kg"] == pytest.approx(w["ue"].co2_gesamt_kg, abs=0.1)
    assert (w["geraet"]["DW"], hub["DW"]["ersparnis_vs_benzin_euro"]) == (0.0, 0.0)
    assert w["geraet"]["A"] == pytest.approx(hub["A"]["ersparnis_vs_benzin_euro"])
    (dw_zeile,) = [b for b in w["roi"].berechnungen if b.investition_bezeichnung == "DW"]
    assert (dw_zeile.jahres_einsparung, dw_zeile.relevante_kosten, dw_zeile.detail_berechnung["nicht_bewertet"]) == (
        0.0, 10000.0, True)
    assert w["roi"].gesamt_relevante_kosten == pytest.approx(22000.0), "PV 12 000 + Dienstwagen 10 000; Gast ohne Kosten"
    assert w["aussichten"].kapitaleinsatz_euro == pytest.approx(w["roi"].gesamt_kapitaleinsatz)

    imd[h.id].verbrauch_daten = {"ladung_kwh": 50.0, "ladung_extern_kwh": 20.0, "ladung_extern_euro": 12.0,
                                 "km_gefahren": 0.0}
    flag_modified(imd[h.id], "verbrauch_daten")
    g.parameter = {}
    flag_modified(g, "parameter")
    await db.commit()
    emob, hub, wb, monat, mw = await _sichten_2a(db, a)
    assert emob.km_nicht_erfasst == frozenset() and hub["H"]["ersparnis_vs_benzin_euro"] is not None
    assert emob.gast_je_auto == {} and emob.ladung_kwh == pytest.approx(400.0) and mw["eauto_km"] == pytest.approx(1000.0)
    assert monat.emob_gast_kwh == pytest.approx(0.0)
    # Gegenprobe B1/B2: mit eingetragener 0 trägt H sein Extern und seine Ladung wieder — in allen Sichten dieselbe Zahl.
    w = await _weitere_sichten_2a(db, a)
    assert extern_euro_der_ersparnis(emob) == pytest.approx(12.0)
    assert emob_ladung_der_co2_bilanz(emob) == (pytest.approx(emob.ladung_pv_kwh), pytest.approx(emob.ladung_netz_kwh))
    assert w["ue"].emob_ersparnis_euro == pytest.approx(w["jahr"]["emob_ersparnis_euro"]) == pytest.approx(
        monat.emob_ersparnis_euro)
    assert w["ue"].co2_emob_kg == pytest.approx(w["nachhaltigkeit"].co2_emob_kg, abs=0.1)


def test_2b_tag_folgt_monat_und_spalte_gefahren():
    """Stufe 2b: der Tag folgt seinem Monat (``km_des_tages``) und die Spalte «Gefahren» der Tabelle ist «nicht erfasst»
    statt 0, wenn kein Auto im Monat erfasste km hat (Hybrid ohne km, Gast). Gegenproben: Elektroauto mit 0 km daneben,
    bestätigter Hybrid, ein Auto mit km neben dem Hybrid, Elektroauto außer Betrieb, Dienstwagen."""
    from types import SimpleNamespace

    from backend.api.routes.monatsdaten_aggregiert import _eauto_km_der_zeile
    from backend.core.investition_parameter import km_des_tages

    juni = date(2026, 6, 3)
    offen = {"fahrzeugart": "plug_in_hybrid", "km_bestaetigt_ab": "offen"}
    assert km_des_tages(offen, 40.0, juni) is None
    assert km_des_tages({**offen, "km_bestaetigt_ab": "2026-06"}, 40.0, juni) == 40.0
    assert km_des_tages({**offen, "km_bestaetigt_ab": "2026-07"}, 40.0, juni) is None, "vor der Schwelle"
    assert km_des_tages({"fahrzeugart": "gastfahrzeug"}, 40.0, juni) is None
    assert (km_des_tages({}, 40.0, juni), km_des_tages({}, None, juni)) == (40.0, None)

    # Spalte «Gefahren» (Nachbesserung N2): «—» nur, wenn kein privates Auto in Betrieb erfasste km hat — je Auto über
    # `km_des_monats`, beim Hybrid über die Marke des Fakts (`km_nicht_erfasst`).
    class Auto(SimpleNamespace):
        def ist_aktiv_im_monat(self, jahr, monat):
            return self.aktiv

    def auto(i, art, aktiv=True, **p):
        return Auto(id=i, typ="e-auto", parameter={"fahrzeugart": art, **p}, aktiv=aktiv)

    def zeile(autos, km=0.0, nicht=()):
        f = SimpleNamespace(jahr=2026, monat=6, emob=SimpleNamespace(km=km, km_nicht_erfasst=frozenset(nicht)))
        return _eauto_km_der_zeile(f, autos)

    e, h, g = auto(1, "elektroauto"), auto(7, "plug_in_hybrid"), auto(8, "gastfahrzeug")
    assert zeile([h], nicht={7}) is None, "Hybrid ohne km allein"
    assert zeile([g]) is None, "Gast allein"
    assert zeile([h, g], nicht={7}) is None
    assert zeile([e, h, g], nicht={7}) == 0.0, "Elektroauto mit 0 km neben Hybrid ohne km und Gast: 0, nicht «—»"
    assert zeile([e]) == 0.0, "Elektroauto ohne km: 0 wie bisher"
    assert zeile([e, h], km=1000.0, nicht={7}) == 1000.0
    assert zeile([h]) == 0.0, "bestätigter Hybrid mit eingetragener 0"
    assert zeile([auto(1, "elektroauto", aktiv=False), h], nicht={7}) is None, "Elektroauto nicht in Betrieb"
    assert zeile([auto(9, "elektroauto", ist_dienstlich=True), h], nicht={7}) is None, "Dienstwagen zählt nicht"


@pytest.mark.asyncio
async def test_2b_befunde_fahrzeugart(db):
    """Stufe 2b, vier Befunde in der Welt der Stufe 2a (``_welt_2a``) mit Gegenprobe im selben Test: Kilometer eines
    bestehenden Hybrids bestätigen (C1) · Ladung des Hybrids ohne km beim Auto mit km (C2) · Gast ohne Zahl (C3) · Gast
    mit Kosten (C4). Dazu fragt der Stammdaten-Prüfer den Gast nicht nach Fahrleistung, Alternativkosten und Kosten."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.services.daten_checker import DatenChecker

    a, ea, h, g, dw, imd = await _welt_2a(db)

    async def befunde():
        res = await DatenChecker(db).check_anlage(a.id)
        return {(e.code, e.investition_id) for e in res.ergebnisse}, res.ergebnisse

    codes = ("eauto_hybrid_km_bestaetigen", "eauto_ladung_bei_anderem_auto", "eauto_gast_ohne_zahl",
             "eauto_gast_mit_kosten")
    stamm = ("eauto_fahrleistung_fehlt", "eauto_alternativkosten_fehlen", "anschaffungskosten_fehlen")
    vorher, _ = await befunde()
    assert not {c for c, _ in vorher} & set(codes), "Welt 2a: H trägt eine Zahl, G trägt eine Zahl ohne Kosten"
    assert not {(c, i) for c, i in vorher if i == g.id} & {(c, g.id) for c in stamm}, "der Gast wird nicht gefragt"
    assert {("eauto_alternativkosten_fehlen", ea.id), ("anschaffungskosten_fehlen", ea.id)} <= vorher, "Gegenprobe A"

    h.parameter = {"fahrzeugart": "plug_in_hybrid", "km_bestaetigt_ab": "offen"}
    flag_modified(h, "parameter")
    imd[h.id].verbrauch_daten = {"ladung_extern_kwh": 20.0, "ladung_extern_euro": 12.0}
    flag_modified(imd[h.id], "verbrauch_daten")
    imd[g.id].verbrauch_daten = {}
    flag_modified(imd[g.id], "verbrauch_daten")
    g.betriebskosten_jahr = 120.0
    await db.commit()
    nachher, ergebnisse = await befunde()
    assert {("eauto_hybrid_km_bestaetigen", h.id), ("eauto_ladung_bei_anderem_auto", h.id),
            ("eauto_gast_ohne_zahl", g.id), ("eauto_gast_mit_kosten", g.id)} <= nachher
    assert {c for c, _ in nachher} & set(codes) == set(codes)
    text = {e.code: e for e in ergebnisse if e.code in codes}
    assert "„A“" in text["eauto_ladung_bei_anderem_auto"].meldung and "06/2026" in text[
        "eauto_ladung_bei_anderem_auto"].details
    assert "«Betriebskosten/Jahr (€)»" not in text["eauto_gast_mit_kosten"].details and "„Betriebskosten/Jahr (€)“" in text[
        "eauto_gast_mit_kosten"].details
    assert (text["eauto_hybrid_km_bestaetigen"].ziel.anker, text["eauto_gast_mit_kosten"].ziel.anker) == (
        "param_km_bestaetigt_ab", "param_fahrzeugart")
    # Gegenprobe Stammdaten: ohne Fahrzeugart ist G ein privates Auto und wird nach Fahrleistung und Kosten gefragt.
    g.parameter = {}
    flag_modified(g, "parameter")
    await db.commit()
    privat, _ = await befunde()
    assert ("eauto_alternativkosten_fehlen", g.id) in privat and ("eauto_gast_mit_kosten", g.id) not in privat

    # GM-Fall E5c (dienstliche Wallbox): der HA-Sensor «Ersparnis gegen Benzin» entsteht nur am E-Auto mit km > 0 — der
    # Dienstwagen mit 800 km zeigt 0, ohne km keinen Wert; eine dienstliche Wallbox bekommt ihn nie.
    from sqlalchemy import select

    from backend.api.routes.ha_export.investition_sensoren import calculate_investition_sensors
    from backend.api.routes.ha_export.sensoren import _load_emob_pool_ctx
    from backend.models.strompreis import Strompreis as _Sp

    wb_dienst = Investition(anlage_id=a.id, typ="wallbox", bezeichnung="WB dienstlich", anschaffungsdatum=date(2024, 1, 1),
                            parameter={"ist_dienstlich": True})
    db.add(wb_dienst)
    await db.commit()

    async def sensor(inv):
        invs = (await db.execute(select(Investition).where(Investition.anlage_id == a.id))).scalars().all()
        sp = (await db.execute(select(_Sp).where(_Sp.anlage_id == a.id))).scalars().first()
        werte = {sv.definition.key: sv.value
                 for sv in await calculate_investition_sensors(db, inv, sp, await _load_emob_pool_ctx(db, invs))}
        return werte.get("e_auto_ersparnis_vs_benzin_euro", "fehlt")
    assert (await sensor(dw), await sensor(wb_dienst)) == (0.0, "fehlt")
    imd[dw.id].verbrauch_daten = {"km_gefahren": 0.0, "ladung_kwh": 0.0}
    flag_modified(imd[dw.id], "verbrauch_daten")
    await db.commit()
    assert await sensor(dw) == "fehlt", "ohne km kein Sensor"
