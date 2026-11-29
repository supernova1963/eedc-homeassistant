"""«Ein Sensor je Feld», Abschnitt 2j — **«Keine» Teil 3: Bestand und Vorschlag** (K1, Entscheide des Masters nach Teil 2i).
Proben mit Sprengsatz.

**H28 = (a):** der Monatsabschluss schlägt ohne Sensor-Vorschlag die gespeicherte Summe des Monats vor — für jedes Feld, dessen
gespeicherte Werte die Monats-Sicht zeigt (``monatsabschluss/views._sicht_zeigt``), nicht nur für Felder mit Zeile «Keine»; nicht
für ein Feld, das ohne Zeile auf «Keine» steht (Bestand). **Bestands-Hinweis:** der Daten-Checker nennt je Feld, das ohne Zeile
auf «Keine» steht und noch Kanalzeilen oder Zählerstände hat, den Befund ``feld_keine_mit_werten`` (Sprung «Werte löschen» in
die vorbelegte Werkbank); der Lösch-Weg wirkt — auch an einem Feld ohne Kanal, das nur Zählerstände trägt (Lab Anlage 1
«PV gesamt»: ``verwerfen_vor_zeitpunkt._kanal_lage``).

**Welt** ``test_ein_sensor_je_feld_keine.py`` (K): Betrieb bis 01.11. 10:00, Kanal ab 29.10. 23:00. Der Bestand entsteht wie vor
K1: die Zuordnung des Felds wird direkt auf «Keine» gesetzt (``quellen``-Eintrag ``keine``), ohne Route, also ohne Zeile.

Läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland`` (stehende Uhr).
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2i as I
import backend.tests.test_ein_sensor_je_feld_keine as K
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

WB_KEY, WB_FID = K.FELDARTEN["wallbox"][1], K.FELDARTEN["wallbox"][0]
CODE = "feld_keine_mit_werten"


async def bestand_auf_keine(w, fid: str, key: str) -> None:
    """Wie vor K1: das Feld direkt auf «Keine» — kein Dialog, keine Zeile."""
    a = await P.anlage(w)
    teile = key.split(":")
    a.sensor_mapping.setdefault("quellen", {})[fid] = {"quelle": "keine"}
    a.sensor_mapping["investitionen"][teile[1]]["felder"][teile[2]] = {"strategie": "keine"}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    P.frisch(w)
    P.UHR.stelle(K.WECHSEL.replace(hour=K.WECHSEL.hour + 1))     # der Bestand ist älter als die laufende Stunde


async def gespeichert(w, key: str) -> tuple[int, int]:
    """(Kanalzeilen, Zählerstände) des Schlüssels."""
    kz = (await w.db.execute(text("select count(*) from kanal_statistik s join kanal k on k.id = s.kanal_id "
                                  "where k.anlage_id = :a and k.key = :k"), {"a": w.a.id, "k": key})).scalar()
    st = (await w.db.execute(text("select count(*) from sensor_snapshots where anlage_id = :a and sensor_key = :k"),
                             {"a": w.a.id, "k": key})).scalar()
    await w.db.rollback()
    return int(kz), int(st)


async def befund(w) -> list:
    from backend.services.daten_checker import DatenChecker

    P.frisch(w)
    res = await DatenChecker(w.db).check_anlage(w.a.id)
    await w.db.rollback()
    return [e for e in res.ergebnisse if e.code == CODE]


async def werkbank_loeschen(w, key: str, zeitpunkt: str) -> dict:
    """Plan und Ausführen der Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen» (``repair_orchestrator``), dann auf den
    Hintergrund-Lauf warten."""
    from backend.services.repair_orchestrator import RepairOperationRequest, RepairOperationType, execute, plan

    P.frisch(w)
    try:
        p = await plan(RepairOperationRequest(anlage_id=w.a.id, operation=RepairOperationType("verwerfen_vor_zeitpunkt"),
                                              params={"kanal": key, "zeitpunkt": zeitpunkt}), w.db)
    except Exception as e:  # noqa: BLE001
        await w.db.rollback()
        return {"fehler": str(e)}
    r = await execute(p.plan_id, w.db)
    await P.laeufe()
    P.frisch(w)
    return {"plan": p.estimated_changes, "aus": r.actual_changes}


async def ohne_kanal(w, key: str) -> None:
    """Lab-Lage «PV gesamt»: das Feld hat keinen Kanal, nur Zählerstände."""
    for sql in ("delete from kanal_statistik where kanal_id in (select id from kanal where anlage_id = :a and key = :k)",
                "delete from kanal_quelle where kanal_id in (select id from kanal where anlage_id = :a and key = :k)",
                "delete from kanal_nachfuellung where kanal_id in (select id from kanal where anlage_id = :a and key = :k)",
                "delete from kanal where anlage_id = :a and key = :k"):
        await w.db.execute(text(sql), {"a": w.a.id, "k": key})
    await w.db.commit()
    P.frisch(w)


# ── Bestands-Hinweis «Feld auf „Keine" mit gespeicherten Werten» ─────────────────────────────────────────────────────


@pytest.mark.parametrize("lage", ["mit_kanal", "nur_staende"])
async def test_bestand_befund_und_loeschweg(db, monkeypatch, stehende_uhr, lage):  # noqa: F811
    """Wallbox ohne Zeile auf «Keine» ⇒ ein Befund mit Sprung in die vorbelegte Werkbank (Feld, volle Stunde jetzt); «Werte
    löschen» dort ⇒ keine Kanalzeile und kein Zählerstand des Felds mehr, der Befund ist weg. ``nur_staende``: ohne Kanal (Lab
    «PV gesamt») — die Werkbank löscht die Zählerstände."""
    w = await K.welt(db, monkeypatch)
    await bestand_auf_keine(w, WB_FID, WB_KEY)
    if lage == "nur_staende":
        await ohne_kanal(w, WB_KEY)
    vor = await gespeichert(w, WB_KEY)
    b = await befund(w)
    print("2j Bestand", lage, vor, [(x.meldung, x.details, x.ziel) for x in b])
    assert len(b) == 1 and b[0].ziel is not None and b[0].ziel.params.get("kanal") == WB_KEY, b
    assert b[0].ziel.params.get("operation") == "verwerfen_vor_zeitpunkt" and "inv:" not in (b[0].meldung + b[0].details)
    assert (vor[0] > 0) == (lage == "mit_kanal") and vor[1] > 0, vor
    r = await werkbank_loeschen(w, WB_KEY, b[0].ziel.params["zeitpunkt"])
    nach = await gespeichert(w, WB_KEY)
    print("2j Bestand löschen", lage, r, nach)
    assert "fehler" not in r and nach == (0, 0), (r, nach)
    assert await befund(w) == []


async def test_bestand_sprengsatz_werkbank_ohne_kanal(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Sprengsatz «Werkbank wie vorher» (``_kanal_lage`` ohne Bestands-Zweig): an einem Feld ohne Kanal antwortet die Werkbank
    «führt eedc keinen Kanal», die Zählerstände bleiben, der Befund bleibt."""
    import backend.services.verwerfen_vor_zeitpunkt as VZ
    from backend.services.kanal import verwerfen as kv

    async def _wie_vorher(db_, anlage, key, t):
        kanal, quellen = await kv.lade_kanal(db_, anlage.id, key)
        return quellen, await kv.vorschau(db_, kanal, quellen, t)
    monkeypatch.setattr(VZ, "_kanal_lage", _wie_vorher)
    w = await K.welt(db, monkeypatch)
    await bestand_auf_keine(w, WB_FID, WB_KEY)
    await ohne_kanal(w, WB_KEY)
    b = await befund(w)
    r = await werkbank_loeschen(w, WB_KEY, b[0].ziel.params["zeitpunkt"])
    print("2j Sprengsatz Werkbank", r, await gespeichert(w, WB_KEY))
    assert "keinen Kanal" in r.get("fehler", ""), r
    assert (await gespeichert(w, WB_KEY))[1] > 0 and len(await befund(w)) == 1


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_zeile_zaehlt_nicht"])
async def test_feld_mit_zeile_keine_ohne_befund(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox mit Zeile «Keine» («bleiben» über die Feld-Route) ⇒ kein Befund — dort hat der Anwender entschieden. Sprengsatz
    «Zeile zählt nicht» (``feld_bis_grenze.grenzen`` leer für ``bestand_felder``) ⇒ ein Befund."""
    import backend.services.snapshot.feld_bis_grenze as G

    w = await K.welt(db, monkeypatch)
    await I.keine_bis_ende(w, WB_FID)
    if sprengsatz:
        echt = G.grenzen

        async def _ohne(db_, anlage_id):
            import inspect
            if any("bestand_felder" == f.function for f in inspect.stack()[1:4]):
                return {}
            return await echt(db_, anlage_id)
        monkeypatch.setattr(G, "grenzen", _ohne)
    b = await befund(w)
    print("2j mit Zeile", sprengsatz, [x.meldung for x in b])
    assert len(b) == (1 if sprengsatz else 0), b


# ── H28: Vorschlag «gespeichert» allgemein, mit Bedingung ───────────────────────────────────────────────────────────


def ohne_ha_vorschlag(m) -> None:
    """Kein Sensor-Vorschlag (Home Assistant liefert für den Monat nichts) — die Lage der Lab-Anlage 1."""
    import backend.api.routes.monatsabschluss.views as V

    async def _leer(*_a, **_k):
        return {}
    m.setattr(V, "lade_ha_statistik_werte", _leer)


async def kanal_summe(w, key: str, j: int, mo: int):
    from backend.services.kanal.feld_leser import kanal_feldwerte

    P.frisch(w)
    v = (await kanal_feldwerte(w.db, w.a.id, [key], datetime(j, mo, 1), datetime(j, mo + 1, 1))).get(key)
    await w.db.rollback()
    return v


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_nur_keine_zeile"])
async def test_vorschlag_gespeichert_allgemein(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox mit Sensor, ohne jeden Wechsel, ohne Sensor-Vorschlag: Oktober schlägt die gespeicherte Summe vor (Konfidenz 85,
    = Monats-Leser je Feld) vor Vorjahr/Durchschnitt. Sprengsatz «nur Felder mit Zeile «Keine»» (Reichweite von 2i) ⇒ kein
    Vorschlag «gespeichert»."""
    import backend.api.routes.monatsabschluss.views as V

    ohne_ha_vorschlag(monkeypatch)
    if sprengsatz:
        from backend.services.snapshot.feld_bis_grenze import felder_bis_grenze, grenzen

        async def _nur_zeile(ctx, key):
            return key in felder_bis_grenze(ctx.anlage.sensor_mapping, await grenzen(ctx.db, ctx.anlage_id))
        monkeypatch.setattr(V, "_sicht_zeigt", _nur_zeile)
    w = await K.welt(db, monkeypatch)
    okt = await I.vorschlaege(w, 2026, 10, 2, "ladung_kwh")
    soll = await kanal_summe(w, WB_KEY, 2026, 10)
    print("2j Vorschlag allgemein", sprengsatz, okt, soll)
    if sprengsatz:
        assert not any(q.startswith("gespeichert") for q, *_r in okt), okt
        return
    # Abschnitt 2p (P6 c): die Werte beginnen am 29.10. — «gespeichert_teil», Konfidenz 20 (bis 2n: «gespeichert», 85)
    assert soll is not None and okt[:1] == [("gespeichert_teil", round(soll, 1), 20)], (okt, soll)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_ohne_bedingung"])
async def test_vorschlag_nicht_fuer_bestand_auf_keine(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox ohne Zeile auf «Keine» (Bestand) mit gespeicherten Oktober-Werten: kein Vorschlag «gespeichert» — die Sicht zeigt
    die Werte nicht. Sprengsatz «ohne Bedingung» (``_sicht_zeigt`` immer wahr) ⇒ Vorschlag «gespeichert»."""
    import backend.api.routes.monatsabschluss.views as V

    ohne_ha_vorschlag(monkeypatch)
    if sprengsatz:
        async def _immer(_ctx, _key):
            return True
        monkeypatch.setattr(V, "_sicht_zeigt", _immer)
    w = await K.welt(db, monkeypatch)
    await bestand_auf_keine(w, WB_FID, WB_KEY)
    okt = await I.vorschlaege(w, 2026, 10, 2, "ladung_kwh")
    print("2j Vorschlag Bestand", sprengsatz, okt)
    assert any(q.startswith("gespeichert") for q, *_r in okt) is sprengsatz, okt      # 2p: auch «gespeichert_teil»
