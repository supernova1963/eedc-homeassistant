"""«App: Prognose-Seiten» C2 (K2-1, K2-2, K2-4, K2-5) — die Mitschrift der Prognose-Stände in der geteilten Welt ``welt_stundenlauf``.

EIN Test, EINE Welt (CLAUDE.md «Testkosten»): die vorhandene Welt mit zwei Stellgrößen im Test — Koordinaten an der Welt-Anlage
(ohne sie gibt der Kanon ``None``) und ein gestelltes Wetter an ``solar_forecast_service.get_solar_prognose`` (wie
``test_prognose_kanon.py``), dessen Tagesertrag mit der Stunde der Uhr wächst, damit Stände verschiedener Stunden verschieden sind.
Die Uhr ist die der Welt (``P.UHR``), nie ``datetime.now()`` im Testmodul.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401 — Fixture

#: Wetter-Lage: ``normal`` · ``aus`` (Abruf scheitert) · ``null`` (alle Stunden 0) · ``klein`` (Tagessumme unter 0,05 kWh) ·
#: ``anders`` (doppelt — für den zweiten Schreibversuch derselben Stunde).
WETTER = {"lage": "normal"}


def _tag(datum_iso: str, kwp: float, faktor: float):
    roh = [max(0.0, 1.0 - abs(h - 13) / 5.0) if 8 <= h <= 18 else 0.0 for h in range(24)]
    summe = {"null": 0.0, "klein": 0.04}.get(WETTER["lage"], kwp * faktor * (2.0 if WETTER["lage"] == "anders" else 1.0))
    st = [summe * r / sum(roh) for r in roh]
    return SimpleNamespace(datum=datum_iso, pv_ertrag_kwh=round(sum(st), 3), stunden_kw=st, stunden_bewoelkung=[0.0] * 24,
                           stunden_niederschlag=[0.0] * 24, stunden_wetter_code=[0] * 24)


async def _wetter(**kw):
    if WETTER["lage"] == "aus":
        return None
    jetzt = datetime.fromtimestamp(P.UHR.ts)                  # die Uhr der Welt
    return SimpleNamespace(tageswerte=[_tag((jetzt.date() + timedelta(days=i)).isoformat(), kw["kwp"], 1.0 + 0.1 * jetzt.hour)
                                       for i in range(kw.get("days", 4))])


_SPALTEN = ("quelle, stand_tag, stunde, zieltag, kwh, ist_bis_grenze_kwh, grenze_slot, soll_bis_grenze_kwh, modell_tag_kwh, "
            "rest_modell_kwh, faktor, stundenprofil IS NULL AS ohne_profil")


async def _zeilen(w, anlage_id=None, **wo):
    wo = {"anlage_id": w.a.id if anlage_id is None else anlage_id, **wo}
    bed = " AND ".join(f"{k} = :{k}" for k in wo)
    return (await w.db.execute(text(f"SELECT {_SPALTEN} FROM prognose_staende WHERE {bed} "
                                    f"ORDER BY stand_tag, stunde, quelle, zieltag"), {k: str(v) for k, v in wo.items()})).all()


async def _kanon(w, tag):
    from backend.services.prognose_kanon import KANON_MIN_DAYS, kanon_tagesprognose

    k = await kanon_tagesprognose(w.db, await P.anlage(w), days=KANON_MIN_DAYS, skip_jitter=True, heute=tag)
    await w.db.commit()
    return k


async def test_mitschrift_der_prognose_staende_in_der_welt(db, monkeypatch, stehende_uhr, caplog):  # noqa: F811
    import backend.services.solar_forecast_service as sfs
    from backend.api.routes.anlagen import delete_anlage
    from backend.api.routes.energie_profil.repair import delete_rohdaten
    from backend.services import prognose_staende as ps
    from backend.services import scheduler

    v = P.ep(P.START) - 5 * P.STUNDE
    w = await P.mach_welt(db, monkeypatch, {P.ALT: (v, lambda e: 0.6), P.PVC: (v, lambda e: 0.4)},
                          {"pv": P.ALT, "pvk": P.PVC}, mqtt=False)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)

    async def _ohne_boerse(*_a, **_k):
        return None
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", _ohne_boerse)
    monkeypatch.setattr(ps, "WARTE_SPANNE_S", (0.0, 0.0))
    monkeypatch.setattr(ps, "_ANSTOSS", None)
    monkeypatch.setattr(sfs, "get_solar_prognose", _wetter)
    WETTER["lage"] = "normal"
    await db.execute(text("UPDATE anlagen SET latitude = 48.8, longitude = 9.2 WHERE id = :a"), {"a": w.a.id})
    await db.commit()
    P.frisch(w)
    tag1, tag2 = P.START.date(), P.START.date() + timedelta(days=1)

    async def stand(h: datetime) -> None:
        await P.lauf_05(w, h)
        aufgabe = ps.staende_anstossen(h)
        assert aufgabe is not None and ps.staende_anstossen(h) is None, "höchstens ein Schreiber zur Zeit"
        await aufgabe
        P.frisch(w)

    kanon = {}
    for s in (0, 1, 6, 7, 8, 9, 23):
        await stand(P.START + timedelta(hours=s))
        if s in (0, 9):
            kanon[s] = await _kanon(w, tag1)

    # Zusatzfelder des eedc-Stands = Felder des Kanon-Laufs an derselben Uhr und demselben Datenstand (09:05, mit Grenze).
    k = kanon[9]
    z9 = {(r.quelle, r.zieltag): r for r in await _zeilen(w, stand_tag=tag1, stunde=9)}
    assert len(z9) == 4
    e9 = z9[("eedc", str(tag1))]
    assert k.ist_bisher_bis_slot is not None
    assert (e9.kwh, e9.ist_bis_grenze_kwh, e9.grenze_slot, e9.soll_bis_grenze_kwh, e9.rest_modell_kwh, e9.faktor) == (
        k.heute_rollend_kwh, k.ist_bisher_kwh, k.ist_bisher_bis_slot, k.soll_bisher_kwh, k.rest_modell_kwh, k.nachfuehr_faktor)
    assert e9.modell_tag_kwh == round(sum(k.tage[0].profil.stunden_kwh), 2)
    assert z9[("eedc", str(tag2))].kwh == k.tage[1].eedc_kwh
    assert (z9[("openmeteo", str(tag1))].kwh, z9[("openmeteo", str(tag2))].kwh) == (k.tage[0].om_kwh, k.tage[1].om_kwh)
    assert all(r[5:11] == (None,) * 6 for key, r in z9.items() if key != ("eedc", str(tag1))), "Zusatzfelder nur an eedc heute"
    # Ohne Messung am Tag (00:05): der Kanon liefert Ist 0,0 ohne Grenze — die Zeile trägt NULL; Ist, Grenze, Soll gemeinsam leer.
    e0 = (await _zeilen(w, stand_tag=tag1, stunde=0, quelle="eedc", zieltag=tag1))[0]
    assert (kanon[0].ist_bisher_kwh, kanon[0].ist_bisher_bis_slot) == (0.0, None)      # Gegenprobe: der Kanon nennt 0,0
    assert (e0.ist_bis_grenze_kwh, e0.grenze_slot, e0.soll_bis_grenze_kwh) == (None, None, None)
    assert e0.modell_tag_kwh is not None and e0.faktor == kanon[0].nachfuehr_faktor
    assert all((r.ist_bis_grenze_kwh is None) == (r.grenze_slot is None) == (r.soll_bis_grenze_kwh is None)
               for r in await _zeilen(w))

    # Profil (SQL-NULL geprüft): nur für den laufenden Tag, am ersten Stand und an den Ständen 6, 7, 8.
    mit = sorted((r.stunde, r.quelle) for r in await _zeilen(w, stand_tag=tag1) if not r.ohne_profil)
    assert mit == [(s, q) for s in (0, 6, 7, 8) for q in ("eedc", "openmeteo")], mit
    assert len(await _zeilen(w, stand_tag=tag1)) == 7 * 4

    # Eindeutigkeit: ein zweiter Schreibversuch derselben Stunde mit anderem Wetter wird verworfen, der erste Stand gilt.
    vorher = await _zeilen(w, stand_tag=tag1, stunde=23)
    WETTER["lage"] = "anders"
    assert await ps.schreiber_lauf(P.START + timedelta(hours=23)) == {w.a.id: 0}
    assert await _zeilen(w, stand_tag=tag1, stunde=23) == vorher
    with pytest.raises(IntegrityError):          # Gegenprobe: ohne ON CONFLICT trifft derselbe Schlüssel den Primärschlüssel
        async with w.sitzungen() as s2:
            await s2.execute(text("INSERT INTO prognose_staende (anlage_id, quelle, stand_tag, stunde, zieltag, kwh, erstellt_am) "
                                  "VALUES (:a, 'eedc', :t, 23, :t, 1.0, :t)"), {"a": w.a.id, "t": str(tag1)})

    # Kein Wert ⇒ keine Zeile: Wetter in allen Stunden 0 (der Kanon gibt nichts) · Abruf scheitert.
    for h, lage in ((0, "null"), (1, "aus")):
        WETTER["lage"] = lage
        await stand(P.START + timedelta(days=1, hours=h))
        assert await _zeilen(w, stand_tag=tag2, stunde=h) == [], lage
    # Eine gelieferte 0,0 ist ein Wert (Tagessumme 0,04 kWh mit Stundenreihe ⇒ der Kanon rundet auf 0,0).
    WETTER["lage"] = "klein"
    await stand(P.START + timedelta(days=1, hours=2))
    z2 = await _zeilen(w, stand_tag=tag2, stunde=2)
    nullen = [(r.quelle, r.zieltag) for r in z2 if r.kwh == 0.0]
    assert sorted(nullen) == [("eedc", str(tag2)), ("openmeteo", str(tag2)), ("openmeteo", str(tag2 + timedelta(days=1)))], z2
    assert len(z2) == 4 and len([r for r in z2 if r.kwh]) == 4 - len(nullen)   # Gegenprobe: mit «if wert» fehlten sie
    WETTER["lage"] = "normal"

    # «Morgen» (K2-2) = letzter Stand im Fenster 6–8; Gegenprobe: der erste Stand im Fenster trägt einen anderen Wert.
    async with w.sitzungen() as s2:
        for q in ("eedc", "openmeteo"):
            m = await ps.stand_morgen(s2, w.a.id, q, tag1)
            erster = (await _zeilen(w, stand_tag=tag1, stunde=6, quelle=q, zieltag=tag1))[0]
            assert (m.stunde, m.zieltag) == (8, tag1) and m.stundenprofil is not None and m.kwh != erster.kwh, q
        assert await ps.stand_morgen(s2, w.a.id, "openmeteo", tag2) is None, "Stände am Tag, keiner im Fenster ⇒ kein Wert"
        # «Vortag» (K2-5) = letzter Stand des Vortags; Gegenprobe: der Stand des Zieltags selbst trägt einen anderen Wert.
        vt = await ps.stand_vortag(s2, w.a.id, "openmeteo", tag2)
        selbst = (await _zeilen(w, stand_tag=tag2, stunde=2, quelle="openmeteo", zieltag=tag2))[0]
        assert (vt.stand_tag, vt.stunde) == (tag1, 23) and vt.kwh != selbst.kwh
        assert await ps.stand_vortag(s2, w.a.id, "openmeteo", tag1) is None, "kein Stand am Vortag ⇒ kein Wert"

    # Uhr nach der Wartezeit in der Folgestunde ⇒ kein Stand; Gegenprobe: in der Stunde des Anstoßes entsteht er.
    h3 = P.START + timedelta(days=1, hours=3)
    P.UHR.stelle(h3 + timedelta(hours=1, seconds=1))
    assert await ps.schreiber_lauf(h3) == {} and await _zeilen(w, stand_tag=tag2, stunde=3) == []
    P.UHR.stelle(h3 + timedelta(minutes=20))
    assert await ps.schreiber_lauf(h3) == {w.a.id: 4}

    # Ein Fehler des Schreibers erreicht den Anstoß nicht und steht höchstens einmal je Tag im Aktivitäts-Protokoll.
    echt = ps.sammeln

    async def kaputt(*_a, **_k):
        raise RuntimeError("gestellter Fehler")
    monkeypatch.setattr(ps, "sammeln", kaputt)
    caplog.set_level(logging.WARNING, logger=ps.__name__)
    for h in (4, 5):
        P.UHR.stelle(P.START + timedelta(days=1, hours=h, minutes=5))
        aufgabe = ps.staende_anstossen(P.START + timedelta(days=1, hours=h))
        await aufgabe
        assert aufgabe.exception() is None
    monkeypatch.setattr(ps, "sammeln", echt)
    assert len([r for r in caplog.records if r.name == ps.__name__ and "fehlgeschlagen" in r.getMessage()]) == 2  # zwei im Log …
    protokoll = (await db.execute(text("SELECT details, erfolg FROM activity_log WHERE aktion = :a"),
                                  {"a": ps.AKTION_FEHLER})).all()
    assert protokoll == [("RuntimeError: gestellter Fehler", 0)]                            # … ein Eintrag im Protokoll

    # K2-4: aggregate_day und «Rohdaten löschen» lassen alle Stände stehen.
    alle = await _zeilen(w)
    await P.aggregiere(w, P.START + timedelta(days=1, hours=6, minutes=15), tag1)
    await delete_rohdaten(w.a.id, w.db)
    await w.db.commit()
    P.frisch(w)
    assert await _zeilen(w) == alle

    # Aufräumen über den Job «API-Cache Cleanup»: 401 Tage alt fällt, 400 bleibt; scheitert das andere Aufräumen, läuft dieses;
    # keine Zeile im Aktivitäts-Protokoll.
    async def l2_kaputt():
        raise RuntimeError("gestellter Fehler im Wetter-Zwischenspeicher")
    monkeypatch.setattr("backend.services.wetter.cache.cleanup_l2_cache", l2_kaputt)
    async with w.sitzungen() as s2:
        for alter in (401, 400):
            t = tag2 - timedelta(days=alter)
            await ps.schreiben(s2, w.a.id, t, 12, [ps.Stand("eedc", t, 1.0)])
    n_protokoll = (await db.execute(text("SELECT COUNT(*) FROM activity_log"))).scalar_one()
    await scheduler.api_cache_cleanup_job()
    assert [r.stand_tag for r in await _zeilen(w, stunde=12)] == [str(tag2 - timedelta(days=400))]
    assert (await db.execute(text("SELECT COUNT(*) FROM activity_log"))).scalar_one() == n_protokoll

    # Anlage löschen nimmt die Stände mit — nur mit eingeschaltetem Fremdschlüssel (in der Test-Datenbank aus, conftest).
    # Gegenprobe: ohne ihn bleiben die Stände einer gelöschten Anlage stehen.
    from backend.models.anlage import Anlage

    db.add(Anlage(id=99, anlagenname="Gegenprobe", leistung_kwp=1.0))
    await db.commit()
    async with w.sitzungen() as s2:
        await ps.schreiben(s2, 99, tag2, 12, [ps.Stand("eedc", tag2, 1.0)])
    assert (await db.execute(text("PRAGMA foreign_keys"))).scalar_one() == 0
    await db.execute(text("DELETE FROM anlagen WHERE id = 99"))
    await db.commit()
    assert len(await _zeilen(w, anlage_id=99)) == 1
    await db.execute(text("PRAGMA foreign_keys = ON"))
    assert (await db.execute(text("PRAGMA foreign_keys"))).scalar_one() == 1
    assert len(await _zeilen(w)) > 0
    await delete_anlage(w.a.id, w.db)
    await w.db.commit()
    P.frisch(w)
    assert await _zeilen(w) == []
