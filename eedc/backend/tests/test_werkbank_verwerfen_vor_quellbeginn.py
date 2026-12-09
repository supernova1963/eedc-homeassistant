"""Werkbank «Werte vor dem Sensorbeginn verwerfen» (HA-Bauform S3, E-S3-5; Bauplan §7, Entscheid S3-E2).

Proben am selbst gesäten Datenstand (In-Memory-DB, keine HA nötig): ein Feld mit Sensortausch (zwei ``kanal_quelle``),
Kanalzeilen über den Tausch, Stunden- und Tageszeilen davor und danach, ein Monat mit Abschluss.

* **Vorschau schreibt nichts** und nennt Quellen (``statistic_id``, ``gueltig_ab``), Kanalzeilen, Bestandstage, Monate mit
  Abschluss und die Tage, die danach keinen Wert mehr haben — Zahlen gegen den Seed nachgerechnet.
* **Ausführung feldgenau in beiden Schichten:** Kanalzeilen vor ``t`` weg, ab ``t`` unverändert; ``kanal_quelle`` bleibt,
  die ältere trägt ``verworfen_ts``; in Stunden-/Tageszeilen nur die Schlüssel dieses Feldes (alle übrigen Spalten
  bitgleich); Monate mit Abschluss unberührt; Provenance ``verworfen:werkbank``; Aktivität in derselben Sitzung.
* **Idempotent:** zweiter Lauf 0/0, Vorschau «Nichts zu verwerfen».
* **Gerätefeld:** nur der ``komponenten_kwh``-Eintrag des Geräts; der Leistungspfad ``komponenten`` bleibt (⛔ H-3, Option B
  im Bericht); ein zweites Feld desselben Eintrags wird genannt.
* **Eingaben** (Zeitpunkt, Quellenzahl, Art, Schlüssel) und die lesende Auswahl-Route; Migration ``verworfen_ts``.

Schwesterdateien: test_werkbank_verwerfen_kommt_nicht_zurueck.py (H-2: Startlauf, Stände-Nachfüllen, Konsistenzlauf,
Stundenlauf), test_repair_orchestrator.py, test_kanal_nachfuellen.py.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm.attributes import flag_modified

from backend.models.activity_log import ActivityLog
from backend.models.anlage import Anlage
from backend.models.data_provenance_log import DataProvenanceLog
from backend.models.investition import Investition
from backend.models.kanal import Kanal, KanalQuelle, KanalStatistik
from backend.models.monatsdaten import Monatsdaten
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.services import verwerfen_vor_quellbeginn as vq
from backend.services.repair_orchestrator import (
    RepairOperationRequest,
    RepairOperationType,
    _reset_state_for_tests,
    execute,
    plan,
)

T0 = datetime(2026, 4, 1, 0)        # Beginn des alten Sensors
TW = datetime(2026, 4, 21, 0)       # Beginn des neuen Sensors (Sensortausch)
ENDE = datetime(2026, 4, 24, 0)
BESTAND_TAGE = (date(2026, 3, 30), date(2026, 3, 31), date(2026, 4, 5), date(2026, 4, 20), date(2026, 4, 21),
                date(2026, 4, 22))
GELEERT = (date(2026, 4, 5), date(2026, 4, 20))       # vor t, kein Abschluss
OP = RepairOperationType.VERWERFEN_VOR_QUELLBEGINN


def _ts(dt: datetime) -> int:
    return int(dt.timestamp())


def _s(sid: str) -> dict:
    return {"strategie": "sensor", "sensor_id": sid}


@pytest.fixture(autouse=True)
def _leer(monkeypatch):
    _reset_state_for_tests()
    # Sensorwechsel S3: die Werkbank läuft über den Dienst der Korrektur, der fragt, ob Home Assistant eingerichtet ist —
    # diese Proben sind Standalone (ohne HA wie bisher); eine API-Verbindung, die eine andere Probe am Dienst des Prozesses
    # hinterlassen hat, gilt hier nicht (gemessen in der vollen Suite 17.11.2026).
    monkeypatch.setattr("backend.services.zuordnung_wechsel.korrektur.ha_eingerichtet", lambda: False)


async def _kanal(db, aid, key, quellen, *, art="sum", zeilen=True) -> Kanal:
    k = Kanal(anlage_id=aid, key=key, art=art, einheit="kWh")
    db.add(k)
    await db.flush()
    for ab, sid in quellen:
        db.add(KanalQuelle(kanal_id=k.id, gueltig_ab=_ts(ab), familie="spiegel", statistic_id=sid, offset=0.0))
    ts, i = _ts(T0) - 3600, 0
    while zeilen and ts < _ts(ENDE):
        db.add(KanalStatistik(kanal_id=k.id, start_ts=ts, sum=i * 0.5, state=i * 0.5, familie="spiegel"))
        ts, i = ts + 3600, i + 1
    return k


async def _saat(db) -> dict:
    a = Anlage(anlagenname="Tausch", leistung_kwp=10.0)
    db.add(a)
    await db.flush()
    pv = Investition(anlage_id=a.id, typ="pv-module", bezeichnung="Süddach", leistung_kwp=10.0,
                     anschaffungsdatum=date(2024, 1, 1))
    sp = Investition(anlage_id=a.id, typ="speicher", bezeichnung="Akku", anschaffungsdatum=date(2024, 1, 1))
    db.add_all([pv, sp])
    await db.flush()
    a.sensor_mapping = {
        "basis": {"einspeisung": _s("sensor.einsp_neu"), "netzbezug": _s("sensor.netz")},
        "investitionen": {
            str(pv.id): {"felder": {"pv_erzeugung_kwh": _s("sensor.pv_neu")}},
            str(sp.id): {"felder": {"ladung_kwh": _s("sensor.lad_neu"), "entladung_kwh": _s("sensor.entl")}},
        },
    }
    flag_modified(a, "sensor_mapping")
    tausch = [(T0, "sensor.einsp_alt"), (TW, "sensor.einsp_neu")]
    await _kanal(db, a.id, "basis:einspeisung", tausch)
    await _kanal(db, a.id, "basis:netzbezug", [(T0, "sensor.netz")])
    await _kanal(db, a.id, f"inv:{pv.id}:pv_erzeugung_kwh", [(T0, "sensor.pv_alt"), (TW, "sensor.pv_neu")])
    await _kanal(db, a.id, f"inv:{sp.id}:ladung_kwh", [(T0, "sensor.lad_alt"), (TW, "sensor.lad_neu")])
    await _kanal(db, a.id, f"inv:{sp.id}:entladung_kwh", [(T0, "sensor.entl")])
    await _kanal(db, a.id, "basis:strompreis", [(T0, "sensor.p_alt"), (TW, "sensor.p_neu")], art="mean")
    for d in BESTAND_TAGE:
        for h in range(24):
            db.add(TagesEnergieProfil(
                anlage_id=a.id, datum=d, stunde=h, pv_kw=2.0, einspeisung_kw=0.7, netzbezug_kw=0.3, verbrauch_kw=1.6,
                batterie_kw=-0.2, temperatur_c=11.0, soc_prozent=50.0, strompreis_cent=30.0,
                komponenten={f"pv_{pv.id}": 2.0, f"batterie_{sp.id}": -0.2, f"soc_{sp.id}": 50.0, "netz": -0.4},
                spannen={"einspeisung": 2, "pv": 2} if h == 5 else None,
                source_provenance={"einspeisung_kw": {"source": "external:ha_statistics:hourly"}},
            ))
        db.add(TagesZusammenfassung(
            anlage_id=a.id, datum=d, kraftstoffpreis_euro=1.7, pv_prognose_kwh=20.0, verworfen={},
            komponenten_kwh={"einspeisung": 5.0, f"pv_{pv.id}": 10.0, f"batterie_{sp.id}": -1.0},
            source_provenance={"komponenten_kwh.einspeisung": {"source": "external:ha_statistics:daily"}},
        ))
    db.add(Monatsdaten(anlage_id=a.id, jahr=2026, monat=3, einspeisung_kwh=100.0, netzbezug_kwh=50.0))
    await db.commit()
    return {"aid": a.id, "pv": pv.id, "sp": sp.id}


async def _dump(db, tabelle: str) -> dict:
    spalten = [r[1] for r in (await db.execute(text(f"PRAGMA table_info({tabelle})"))).all()
               if r[1] not in ("created_at", "updated_at")]
    return {r[0]: dict(zip(spalten, r)) for r in (await db.execute(
        text(f"SELECT {', '.join(spalten)} FROM {tabelle} ORDER BY id"))).all()} if "id" in spalten else {
        tuple(r[:2]): dict(zip(spalten, r)) for r in (await db.execute(
            text(f"SELECT {', '.join(spalten)} FROM {tabelle} ORDER BY 1, 2"))).all()}


async def _alles(db) -> dict:
    return {t: await _dump(db, t) for t in ("tages_energie_profil", "tages_zusammenfassung", "kanal_statistik",
                                           "kanal_quelle", "activity_log", "data_provenance_log")}


def _md5_ohne(zeile: dict, ohne: set[str]) -> str:
    return hashlib.md5(json.dumps({k: v for k, v in zeile.items() if k not in ohne}, sort_keys=True,
                                  default=str).encode()).hexdigest()


def _req(aid: int, key: str = "basis:einspeisung", zeitpunkt: str = "2026-04-21T00:00") -> RepairOperationRequest:
    return RepairOperationRequest(anlage_id=aid, operation=OP, params={"kanal": key, "zeitpunkt": zeitpunkt})


async def test_vorschau_schreibt_nichts_und_nennt_quellen_tage_und_abschluss(db):
    ids = await _saat(db)
    vorher = await _alles(db)
    p = await plan(_req(ids["aid"]), db)
    assert await _alles(db) == vorher
    stunden = (_ts(TW) - (_ts(T0) - 3600)) // 3600              # 31.03. 23:00 … 20.04. 23:00
    assert p.estimated_changes == {
        "kanalzeilen": stunden, "bestand_tage": 2, "stundenzeilen": 48, "tageszeilen": 2,
        "abschluss_monate": 1, "tage_ohne_werte": 20,
    }
    vor = p.operation_preview
    assert [(q["statistic_id"], q["gueltig_ab"], q["zeilen"]) for q in vor["quellen"]] == [
        ("sensor.einsp_alt", "2026-04-01T00:00", stunden)]
    assert vor["letzter_ganzer_tag"] == "2026-04-20" and vor["abschluss_monate"] == ["2026-03"]
    assert vor["tage_ohne_werte"][0] == "2026-04-01" and vor["tage_ohne_werte"][-1] == "2026-04-20"
    # HA-Bauform S4 E-S4-1: die Kanalzeile 31.03. 23:00 gehört zum Kalendertag 31.03. (bis dahin zum 01.04.) — der
    # Bestandstag 31.03. (Monat mit Abschluss) verliert sie, sein Bestand bleibt.
    assert vor["tage_mit_bestand"] == ["2026-03-31", "2026-04-21"]
    text_ = " ".join(p.warnings)
    for teil in ("sensor.einsp_alt", "sensor.einsp_neu", "21.04.2026 00:00", "01.04.2026 00:00", "03/2026",
                 "lässt sich nicht rückgängig machen", "außer aus einem Vollbackup", "Wetter, Prognose, Preise"):
        assert teil in text_, teil
    from backend.services.verwerfen_vor_quellbeginn import SATZ_RUECKWEG

    assert p.warnings.count(SATZ_RUECKWEG) == 1, p.warnings                      # der Rückweg genau einmal (K4)


async def test_vorschau_nennt_die_tage_nur_aus_dem_kanal_getrennt(db):
    """V-H4-4 (Fund-Päckchen N-750/N-751, 16.10.2026; Verhalten HA-Bauform S4 E-S4-3, S4-R-V4): Tage vor ``t``, die die
    Bilanz-Gruppe nur aus dem Kanal tragen (kein Bestandstag), behalten nach dem Verwerfen eines Bilanz-Feldes ihre
    Tagesbilanz; das Feld gilt dort als nicht erfasst — die Vorschau zählt sie getrennt und sagt es. Seed: Kanal
    01.04.–20.04., Bestandstage davor 05.04. und 20.04. ⇒ 18 Tage."""
    ids = await _saat(db)
    p = await plan(_req(ids["aid"]), db)
    erwartet = [d for d in (date(2026, 4, 1) + timedelta(days=i) for i in range(20)) if d not in BESTAND_TAGE]
    assert p.operation_preview["tage_nur_kanal"] == [d.isoformat() for d in erwartet] and len(erwartet) == 18
    assert ("An 18 Tagen (01.04.2026 … 19.04.2026), die nur die gespeicherten Stundenwerte aus Home Assistant (bzw. die eigene Summe) tragen, gilt das Feld "
            "danach als nicht erfasst — die übrigen Felder des Tages bleiben") in " ".join(p.warnings)
    assert "keine Energiebilanz" not in " ".join(p.warnings)
    assert "tage_nur_kanal" not in p.estimated_changes      # die Zählung der Vorschau-Kacheln bleibt


async def test_ausfuehrung_leert_feldgenau_beide_schichten(db):
    ids = await _saat(db)
    vorher = await _alles(db)
    p = await plan(_req(ids["aid"]), db)
    r = await execute(p.plan_id, db)
    nachher = await _alles(db)
    stunden = (_ts(TW) - (_ts(T0) - 3600)) // 3600
    assert r.actual_changes["kanalzeilen_geloescht"] == stunden
    assert (r.actual_changes["stundenzeilen_geleert"], r.actual_changes["tageszeilen_geleert"]) == (48, 2)

    k = (await db.execute(select(Kanal).where(Kanal.key == "basis:einspeisung"))).scalar_one()
    kz = {key: z for key, z in nachher["kanal_statistik"].items() if key[0] == k.id}
    assert kz and min(key[1] for key in kz) == _ts(TW)                                    # vor t: nichts
    assert all(z == vorher["kanal_statistik"][key] for key, z in nachher["kanal_statistik"].items())  # ab t: gleich
    assert len(vorher["kanal_statistik"]) - len(nachher["kanal_statistik"]) == stunden    # andere Kanäle: unberührt
    qs = (await db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == k.id)
                           .order_by(KanalQuelle.gueltig_ab))).scalars().all()
    assert [q.statistic_id for q in qs] == ["sensor.einsp_alt", "sensor.einsp_neu"]
    assert qs[0].verworfen_ts is not None and qs[1].verworfen_ts is None

    for pk, z in nachher["tages_energie_profil"].items():
        alt = vorher["tages_energie_profil"][pk]
        d = date.fromisoformat(z["datum"])
        if d in GELEERT:
            assert z["einspeisung_kw"] is None
            assert "einspeisung" not in json.loads(z["spannen"] or "{}")
            assert json.loads(z["source_provenance"])["einspeisung_kw"]["source"] == "verworfen:werkbank"
        else:
            assert z == alt
        assert _md5_ohne(z, {"einspeisung_kw", "spannen", "source_provenance"}) == \
            _md5_ohne(alt, {"einspeisung_kw", "spannen", "source_provenance"})
        if d in GELEERT and json.loads(alt["spannen"] or "null"):
            assert json.loads(z["spannen"]) == {"pv": 2}                                   # nur der Achs-Eintrag
    for pk, z in nachher["tages_zusammenfassung"].items():
        alt = vorher["tages_zusammenfassung"][pk]
        kk_alt, kk_neu = json.loads(alt["komponenten_kwh"]), json.loads(z["komponenten_kwh"])
        if date.fromisoformat(z["datum"]) in GELEERT:
            assert kk_neu == {k_: v for k_, v in kk_alt.items() if k_ != "einspeisung"}
            assert "komponenten_kwh.einspeisung" not in json.loads(z["source_provenance"])
        else:
            assert z == alt
        assert _md5_ohne(z, {"komponenten_kwh", "source_provenance"}) == \
            _md5_ohne(alt, {"komponenten_kwh", "source_provenance"})
    audit = (await db.execute(select(DataProvenanceLog).where(DataProvenanceLog.source == "verworfen:werkbank")
                              )).scalars().all()
    assert len(audit) == 48 + 2 + 2                     # 48 Stundenspalten, 2 Spannen-Einträge, 2 Tageswerte
    assert r.actual_changes["audit_log_count"] == len(audit)


async def test_monate_mit_abschluss_bleiben_unberuehrt(db):
    ids = await _saat(db)
    vorher = await _alles(db)
    await execute((await plan(_req(ids["aid"]), db)).plan_id, db)
    nachher = await _alles(db)
    for tabelle in ("tages_energie_profil", "tages_zusammenfassung"):
        maerz = [pk for pk, z in vorher[tabelle].items() if z["datum"].startswith("2026-03")]
        assert maerz and all(nachher[tabelle][pk] == vorher[tabelle][pk] for pk in maerz)


def _ohne_orchestrator_zeilen(alles: dict) -> dict:
    """N-793: die Orchestrator-Zeile je Lauf (erkennbar an `details_json["plan_id"]`) aus dem Stand nehmen."""
    return {**alles, "activity_log": {pk: z for pk, z in alles["activity_log"].items()
                                      if "plan_id" not in json.loads(z["details_json"] or "{}")}}


async def test_zweiter_lauf_aendert_nichts_und_sagt_es(db):
    ids = await _saat(db)
    await execute((await plan(_req(ids["aid"]), db)).plan_id, db)
    await db.flush()                                     # der Roh-Dump (text) flusht nicht von selbst
    stand = await _alles(db)
    p2 = await plan(_req(ids["aid"]), db)
    assert p2.estimated_changes["kanalzeilen"] == 0 and p2.estimated_changes["bestand_tage"] == 0
    assert p2.warnings[0].startswith("Nichts zu verwerfen")
    r2 = await execute(p2.plan_id, db)
    assert (r2.actual_changes["kanalzeilen_geloescht"], r2.actual_changes["felder_geleert"],
            r2.actual_changes["quellen_markiert"]) == (0, 0, 0)
    await db.flush()
    nachher = await _alles(db)
    # kein zweiter Detaileintrag; die Orchestrator-Zeile je Lauf kommt von N-793
    assert _ohne_orchestrator_zeilen(nachher) == _ohne_orchestrator_zeilen(stand)
    neu = [json.loads(z["details_json"]) for pk, z in nachher["activity_log"].items() if pk not in stand["activity_log"]]
    assert [d.get("plan_id") for d in neu] == [str(p2.plan_id)]
    assert sum(1 for z in nachher["activity_log"].values() if "kanal" in json.loads(z["details_json"] or "{}")) == 1


async def test_aktivitaet_in_derselben_sitzung(db):
    ids = await _saat(db)
    p = await plan(_req(ids["aid"]), db)
    await execute(p.plan_id, db)
    log = (await db.execute(select(ActivityLog))).scalars().all()      # dieselbe Sitzung, ohne Commit
    assert len(log) == 2                                 # Detailzeile + Orchestrator-Zeile je Lauf (N-793)
    detail = [z for z in log if (z.details_json or {}).get("kanal") == "basis:einspeisung"]
    orchestrator = [z for z in log if "plan_id" in (z.details_json or {})]
    assert len(detail) == 1 and "Einspeisung" in detail[0].aktion and detail[0].kategorie == "repair"
    assert len(orchestrator) == 1 and orchestrator[0].kategorie == "repair"
    assert orchestrator[0].details_json["plan_id"] == str(p.plan_id)
    assert all(z.anlage_id == ids["aid"] for z in log)


async def test_geraetefeld_leert_nur_den_tageswert_der_leistungspfad_bleibt(db):
    ids = await _saat(db)
    vorher = await _alles(db)
    p = await plan(_req(ids["aid"], f"inv:{ids['pv']}:pv_erzeugung_kwh"), db)
    assert p.operation_preview["bestand_ziele"] == {"spalte": None, "spannen": None,
                                                    "komponenten_kwh": [f"pv_{ids['pv']}"], "pv_aggregat": False}
    assert any("Leistungssensor" in w and "96 Stundenzeilen" in w for w in p.warnings)   # 4 Tage × 24 Stunden
    await execute(p.plan_id, db)
    nachher = await _alles(db)
    assert nachher["tages_energie_profil"] == vorher["tages_energie_profil"]            # H-3 B: Stunde unberührt
    for pk, z in nachher["tages_zusammenfassung"].items():
        if date.fromisoformat(z["datum"]) in GELEERT:
            assert f"pv_{ids['pv']}" not in json.loads(z["komponenten_kwh"])
            assert f"batterie_{ids['sp']}" in json.loads(z["komponenten_kwh"])
        else:
            assert z == vorher["tages_zusammenfassung"][pk]


async def test_eintrag_mit_zweitem_feld_wird_genannt(db):
    ids = await _saat(db)
    p = await plan(_req(ids["aid"], f"inv:{ids['sp']}:ladung_kwh"), db)
    # «Ein Sensor je Feld», Abschnitt 2p (P1, Regel «die Entscheidung trifft nur dieses Feld»): der Eintrag, den auch die
    # Entladung trägt, bleibt stehen (bis 2n: «— er wird als Ganzes geleert»).
    assert p.operation_preview["bestand_ziele"]["komponenten_kwh"] == []
    assert p.operation_preview["bestand_ziele"]["geteilt"] == [f"batterie_{ids['sp']}"]
    assert any("nur einen gemeinsamen Tageswert gespeichert, den auch «Akku · " in w for w in p.warnings), p.warnings
    assert not any("batterie_" in w for w in p.warnings), p.warnings           # 2q: keine Kennung im Satz


@pytest.mark.parametrize("params, fehler", [
    ({"zeitpunkt": "2026-04-21T00:00"}, "params.kanal"),
    ({"kanal": "basis:einspeisung"}, "params.zeitpunkt"),
    ({"kanal": "basis:einspeisung", "zeitpunkt": "21.04.2026"}, "kein Datum"),
    ({"kanal": "basis:einspeisung", "zeitpunkt": "2026-04-21T00:30"}, "vollen Stunde"),
    ({"kanal": "basis:einspeisung", "zeitpunkt": "2026-04-21T01:00"}, "nach dem Beginn des jüngsten"),
    ({"kanal": "basis:einspeisung", "zeitpunkt": "2026-04-01T00:00"}, "nicht nach dem Beginn der ersten"),
    ({"kanal": "basis:netzbezug", "zeitpunkt": "2026-04-10T00:00"}, "nur eine Quelle"),
    ({"kanal": "basis:strompreis", "zeitpunkt": "2026-04-21T00:00"}, "kein Zähler"),
    ({"kanal": "modus:inv:1:heizen", "zeitpunkt": "2026-04-21T00:00"}, "kein zugeordnetes Feld"),
])
async def test_eingaben_werden_geprueft(db, params, fehler):
    from backend.api.routes.repair import create_plan

    ids = await _saat(db)
    with pytest.raises(HTTPException) as e:
        await create_plan(RepairOperationRequest(anlage_id=ids["aid"], operation=OP, params=params), db=db)
    assert e.value.status_code == 400 and fehler in e.value.detail


async def test_unbekannter_kanal_ist_404(db):
    from backend.api.routes.repair import create_plan

    ids = await _saat(db)
    with pytest.raises(HTTPException) as e:
        await create_plan(_req(ids["aid"], "basis:pv_gesamt"), db=db)
    assert e.value.status_code == 404


async def test_auswahl_nennt_nur_felder_mit_sensortausch_und_die_vorbelegung(db):
    from backend.api.routes.repair import kanal_auswahl

    ids = await _saat(db)
    antwort = await kanal_auswahl(anlage_id=ids["aid"], db=db)
    assert [(k["key"], k["vorbelegung"]) for k in antwort.kanaele] == [
        ("basis:einspeisung", "2026-04-21T00:00"),
        (f"inv:{ids['pv']}:pv_erzeugung_kwh", "2026-04-21T00:00"),
        (f"inv:{ids['sp']}:ladung_kwh", "2026-04-21T00:00"),
    ]
    einsp = antwort.kanaele[0]
    assert einsp["label"] == "Anlage · Einspeisung" and einsp["typ"] is None
    assert [q["statistic_id"] for q in einsp["quellen"]] == ["sensor.einsp_alt", "sensor.einsp_neu"]
    assert antwort.kanaele[1]["typ"] == "pv-module" and antwort.kanaele[1]["label"].startswith("Süddach · ")


def test_pv_gesamt_leert_die_aus_dem_anlagenwert_zerlegten_eintraege_nicht_die_geteilte_spalte():
    """``pv_kw`` trägt alle PV-Zähler der Stunde (#406 wählt je Tag) — bleibt; die zerlegten Tageswerte gehen (H-5)."""
    ziele = vq._basis_ziele("pv_gesamt")
    assert (ziele.spalte, ziele.spannen_achse, ziele.pv_aggregat) == (None, None, True)
    assert (vq._basis_ziele("einspeisung").spalte, vq._basis_ziele("einspeisung").spannen_achse) == (
        "einspeisung_kw", "einspeisung")
    assert vq._basis_ziele("netzbezug").spalte == "netzbezug_kw"
    tz = TagesZusammenfassung(komponenten_kwh={"pv_6": 3.0, "pv_7": 4.0, "bkw_9": 1.0},
                              source_provenance={"komponenten_kwh.pv_6": {"abgeleitet": "kwp_anteil"},
                                                 "komponenten_kwh.pv_7": {"source": "x"}})
    assert vq.tz_keys_der_zeile(tz, ziele) == ["pv_6"]


def test_migration_verworfen_ts_legt_die_spalte_einmal_an(tmp_path):
    from backend.core.database import _migrate_kanal_quelle_verworfen_ts

    engine = create_engine(f"sqlite:///{tmp_path}/m.db")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE kanal_quelle (kanal_id INTEGER, gueltig_ab INTEGER, familie VARCHAR(12), "
                          "statistic_id VARCHAR(255), offset FLOAT, PRIMARY KEY (kanal_id, gueltig_ab))"))
        conn.execute(text("INSERT INTO kanal_quelle VALUES (1, 100, 'spiegel', 'sensor.x', 0.0)"))
        _migrate_kanal_quelle_verworfen_ts(conn)
        _migrate_kanal_quelle_verworfen_ts(conn)                   # idempotent
        spalten = [r[1] for r in conn.execute(text("PRAGMA table_info(kanal_quelle)")).all()]
        zeile = conn.execute(text("SELECT verworfen_ts FROM kanal_quelle")).all()
    engine.dispose()
    assert spalten.count("verworfen_ts") == 1 and zeile == [(None,)]


def test_migration_ohne_tabelle_tut_nichts(tmp_path):
    from backend.core.database import _migrate_kanal_quelle_verworfen_ts

    engine = create_engine(f"sqlite:///{tmp_path}/leer.db")
    with engine.begin() as conn:
        _migrate_kanal_quelle_verworfen_ts(conn)
        assert conn.execute(text("SELECT name FROM sqlite_master WHERE name = 'kanal_quelle'")).all() == []
    engine.dispose()


def test_tagesgrenzen_aus_dem_zeitpunkt():
    """Der Kanal-Tag, in dem t liegt, ist nicht ganz vor t; der Tag davor endet spätestens bei t — seit HA-Bauform S4
    E-S4-1 im Kalendertag (``fenster.kalendertag_der_stunde``/``tagesfenster``). Der Bestandstag von t
    (``abgeleitet.tag_der_stunde``, Fenster ``[Vortag 23:00, 23:00)``) ist ein anderer, wenn t auf 23:00 fällt."""
    from backend.core.berechnungen.slot_konvention import tagesfenster_start_ts
    from backend.services.kanal.abgeleitet import tag_der_stunde
    from backend.services.kanal.fenster import kalendertag_der_stunde, tagesfenster

    for t in (TW, TW + timedelta(hours=14), TW - timedelta(hours=1)):
        tag_t = kalendertag_der_stunde(_ts(t))
        assert tagesfenster(tag_t)[0] <= _ts(t) < tagesfenster(tag_t)[1]
        assert tagesfenster(tag_t - timedelta(days=1))[1] <= _ts(t)
        tag_b = tag_der_stunde(_ts(t))
        von_b, bis_b = (x + 3600 for x in tagesfenster_start_ts(tag_b))
        assert von_b <= _ts(t) < bis_b
    assert kalendertag_der_stunde(_ts(TW - timedelta(hours=1))) == (TW - timedelta(hours=1)).date()
    assert tag_der_stunde(_ts(TW - timedelta(hours=1))) == TW.date()     # TW = 00:00 ⇒ 23:00 des Vortags


#: HA-Bauform S4 E-S4-1 (Kalendertag): je Zeitpunkt der letzte betroffene Tag und der erste, der Kanal-Tag bleibt. Mit
#: ``t`` = 00:00 verliert der 21.04. nur den Anker (die Zeile 20.04. 23:00); mit ``t`` = 23:00 verliert der 20.04. seine
#: Zeilen 00…22 und den Anker, der 21.04. behält seinen Anker (die Zeile 20.04. 23:00 liegt nicht vor ``t``).
_VORSCHAU_GRENZE = {"2026-04-21T00:00": (date(2026, 4, 21), date(2026, 4, 22)),
                    "2026-04-20T23:00": (date(2026, 4, 20), date(2026, 4, 21))}


@pytest.mark.parametrize("zeitpunkt", sorted(_VORSCHAU_GRENZE))
async def test_tage_der_vorschau_sind_danach_bestandstage_der_lese_schicht(db, zeitpunkt):
    """Was die Vorschau «danach ohne Wert» bzw. «verliert die Kanalzeilen» nennt, ist danach für die Quellenwahl der
    Bilanz-Gruppe (``bilanz_quellenwahl_tag``, dieselbe Lese-Schicht wie die Sichten): seit HA-Bauform S4 E-S4-3 (S4-R-V4,
    verworfen heißt bewusst leer) bleiben die Tage GANZ vor ``t`` Kanal-Tage ohne das Feld (es fehlt im Bedarf); nur der
    Tag mit ``t`` (Zeilen vor seinem Ende, Anker verworfen) wird Bestandstag wegen des Felds; der Tag danach bleibt
    Kanal-Tag (``_VORSCHAU_GRENZE``)."""
    from backend.services.kanal.bilanz_quellenwahl import bilanz_benoetigte_kanaele
    from backend.services.kanal.bilanz_quellenwahl import bilanz_quellenwahl_tag

    ids = await _saat(db)
    jetzt = _ts(ENDE)
    letzter, bleibt = _VORSCHAU_GRENZE[zeitpunkt]

    async def wahl(tag: date) -> str:
        return (await bilanz_quellenwahl_tag(db, ids["aid"], tag, jetzt=jetzt)).quelle

    p = await plan(_req(ids["aid"], zeitpunkt=zeitpunkt), db)
    betroffen = [date.fromisoformat(d) for d in p.operation_preview["tage_ohne_werte"] +
                 p.operation_preview["tage_mit_bestand"]]
    assert max(betroffen) == letzter and bleibt not in betroffen
    vorher = {d: await wahl(d) for d in betroffen}
    # Vorher Kanal-Tage — bis auf den 31.03.: er trägt nur die erste Zeile des Seeds (23:00), der Anker davor fehlt.
    assert vorher.pop(date(2026, 3, 31)) == "bestand" and set(vorher.values()) == {"kanal"}
    assert await wahl(bleibt) == "kanal"
    await execute(p.plan_id, db)
    gruende = {d: await bilanz_quellenwahl_tag(db, ids["aid"], d, jetzt=jetzt) for d in betroffen}
    assert gruende[letzter].quelle == "bestand" and set(gruende[letzter].gruende) == {"basis:einspeisung"}
    assert gruende[date(2026, 3, 31)].quelle == "bestand"                 # weiter ohne Anker der übrigen Kanäle
    ganz_davor = [d for d in betroffen if d not in (letzter, date(2026, 3, 31))]
    assert ganz_davor and {gruende[d].quelle for d in ganz_davor} == {"kanal"}
    for d in ganz_davor:
        assert "basis:einspeisung" not in await bilanz_benoetigte_kanaele(db, ids["aid"], d)
    # Benannte Grenze der Regel: der 31.03. liegt vor dem ersten ``gueltig_ab`` (01.04. 00:00) — dort gilt keine Quelle, die
    # Regel greift nicht (S3-R1 wie vor dem Verwerfen); er war und bleibt Bestandstag.
    for d in (letzter, date(2026, 3, 31)):
        assert "basis:einspeisung" in await bilanz_benoetigte_kanaele(db, ids["aid"], d)
    assert await wahl(bleibt) == "kanal"
