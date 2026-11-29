"""«Ein Sensor je Feld», Teil 2b (Entscheide des Masters nach der Nachmessung, H15/H16) — Proben mit Sprengsatz.

**H15 — Snapshot-Rückfall:** Welt aus ``test_ein_sensor_je_feld_update.py`` (Art ``bestand``: die Route liest die Tageszeile),
Wallbox A → B ohne Zeile (Altbestand 4.3.2), Update ⇒ Wallbox eingefroren bis T1 = 29.10. 10:00. Dazu eine gültige
Zeile «Quelle gewechselt» an der Wärmepumpe von ``sensor.wp_weg`` (Home Assistant führt ihn nicht) ⇒ ``lts_tagestabelle`` liefert für den 28.10.
``None``, der Tag fällt auf den Snapshot-Pfad. Der Kanal der Wallbox ist am 28.10. vollständig, die Stände ab 06:00 bis zum Ende des Fensters fehlen.
Soll über die Route ``/api/energie-profil/<a>/tage``: 28.10. Wallbox vor = nach dem Neu-Aufbau = 31,68 (24 × 1,32). Sprengsatz:
der Snapshot-Pfad liest das eingefrorene Feld nur aus den Ständen (``eingefroren.snapshot_slots`` aus) ⇒ ≠ 31,68.

**H16 — Einzüge einer Anlage in zwei Phasen, nie zwei zugleich:** Wallbox und PV je Tausch ohne Zeile, Update, ein Stundenlauf
(``offene_anstossen``). Soll: kein Tag wird neu gebildet, solange ein Einzugs-Feld der Anlage Phase 1 vor sich hat; höchstens ein
Einzug zugleich. Sprengsatz je: der Lauf je Feld wie vor H16 (Einzug, dann seine Tage) ⇒ ein Tag vor dem Einfrieren des anderen
Felds; ohne Sperre ⇒ zwei Einzüge zugleich.

Schwesterdateien: test_ein_sensor_je_feld_update.py (Datenlagen), test_ein_sensor_je_feld_lagen.py, …_proben.py.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text

import backend.tests.test_ein_sensor_je_feld_lagen as L
import backend.tests.test_ein_sensor_je_feld_proben as E
import backend.tests.test_ein_sensor_je_feld_update as U
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

D28 = date(2026, 10, 28)
PV_KEY = "inv:1:pv_erzeugung_kwh"


async def route_tag(w, d: date) -> dict:
    """Die Route ``/api/energie-profil/<a>/tage`` für einen Tag (``komponenten_kwh``)."""
    from backend.api.routes.energie_profil.tage import get_tages_zusammenfassungen

    P.frisch(w)
    r = await get_tages_zusammenfassungen(w.a.id, von=d, bis=d, db=w.db)
    await w.db.rollback()
    P.frisch(w)
    return {k: P.r3(v) for k, v in ((r[0].komponenten_kwh or {}) if r else {}).items()}


async def _wp_zeile_ohne_ha(w) -> None:
    """Die Wärmepumpe (Investition 4) bekommt ihren Stromzähler ``sensor.wp`` und eine gültige Zeile «Quelle gewechselt», deren
    frühere Entität ``sensor.wp_weg`` Home Assistant nicht führt ⇒ der HA-Pfad trägt den 28.10. nicht (``_plan_anwenden``)."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.zuordnung_wechsel import ZuordnungWechsel as Z

    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": E.WP}}}
    flag_modified(a, "sensor_mapping")
    w.db.add(Z(anlage_id=w.a.id, sensor_key="inv:4:stromverbrauch_kwh", erklaert_ts=datetime(2026, 10, 28, 11, 30),
               ab_ts=datetime(2026, 10, 28, 12), vorher={"art": "ha", "entity_id": "sensor.wp_weg"},
               nachher={"art": "ha", "entity_id": E.WP}, grund="fortsetzung", herkunft="wechsel"))
    await w.db.commit()
    P.frisch(w)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_nur_staende"])
async def test_h15_snapshot_rueckfall_liest_den_kanal(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    from backend.services.snapshot import eingefroren, lts_aggregator

    w = await U.altbestand(db, monkeypatch, tmp_path, "bestand", serien={**U.SERIEN, E.WP: (E.HIST, lambda _e: 0.8)})
    await U.update(w)
    assert (await U.stand(w))["laeufe"] == [("fertig", "update")]
    vor = await route_tag(w, D28)
    assert vor.get("wallbox_2") == 31.68
    await _wp_zeile_ohne_ha(w)
    await w.db.execute(text("delete from sensor_snapshots where sensor_key=:k and zeitpunkt>=:v and zeitpunkt<=:b"),
                       {"k": U.KEY, "v": "2026-10-28 06:00:00", "b": "2026-10-29 00:30:00"})
    await w.db.commit()
    gesehen = []
    echt = lts_aggregator.lts_tagestabelle

    async def merkt(*a, **k):
        t = await echt(*a, **k)
        gesehen.append(t is None)
        return t
    monkeypatch.setattr(lts_aggregator, "lts_tagestabelle", merkt)
    if sprengsatz:
        async def nur_staende(_db, _anlage, _datum, _ef, staende):
            return staende
        monkeypatch.setattr(eingefroren, "snapshot_slots", nur_staende)
        E.ohne_sperre_h20(monkeypatch)
    id_vor = await L.abfrage(w, "select id from tages_zusammenfassung where datum=:d", d=D28.isoformat())
    await E.nachtlauf(w, D28)
    nach = await route_tag(w, D28)
    assert gesehen and gesehen[-1] is True                    # der Tag fiel auf den Snapshot-Pfad
    # Abschnitt 2k (N6): der Tag wird NEU GEBILDET (neue Tageszeile) — ohne H15 hielte die Sperre H20 ihn nur fest, und die Probe
    # bliebe mit dem Sprengsatz im Produktcode («snapshot_slots nur Stände», H20 aktiv) grün (zweite Nachmessung Nr. 9).
    assert sprengsatz or await L.abfrage(w, "select id from tages_zusammenfassung where datum=:d", d=D28.isoformat()) != id_vor
    if sprengsatz:
        print("H15-Sprengsatz wallbox_2 28.10.:", nach.get("wallbox_2"))
        assert nach.get("wallbox_2") != 31.68
        return
    assert nach.get("wallbox_2") == vor.get("wallbox_2") == 31.68


async def _zwei_felder(db, monkeypatch, tmp_path):
    """Wallbox A → B und PV ``E.PV`` → ``sensor.pv_neu`` (Statistik ab 30.10. 10:00) je ohne Zeile, dann das Update."""
    serien = {**U.SERIEN, "sensor.pv_neu": (P.ep(datetime(2026, 10, 30, 10)), lambda _e: 0.5)}

    async def pv_tausch(w):
        await U.tausch_wie_432(w, "sensor.pv_neu", key=PV_KEY, feld=("1", "pv_erzeugung_kwh"), faktor=1.0)

    w = await U.altbestand(db, monkeypatch, tmp_path, "kanal", serien=serien, nach=pv_tausch)
    return w


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_je_feld"])
async def test_h16_kein_tag_vor_dem_einfrieren_aller_felder(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    from backend.services.zuordnung_wechsel import einzug_anlage, korrektur_lauf

    w = await _zwei_felder(db, monkeypatch, tmp_path)
    beobachtet = []
    echt_tag = korrektur_lauf._ein_tag

    async def tag(sitzungen, anlage_id, d):
        async with sitzungen() as s:
            offen = [z for _l, z in await einzug_anlage._einzuege(lambda: _ctx(s), anlage_id)
                     if not (z.get("fuellen") or {}).get("erledigt")]
        beobachtet.append((d, len(offen)))
        return await echt_tag(sitzungen, anlage_id, d)
    monkeypatch.setattr(korrektur_lauf, "_ein_tag", tag)
    if sprengsatz:              # wie vor H16: je Lauf der Einzug, dann gleich seine Tage
        async def je_feld(sitzungen, anlage_id):
            async with einzug_anlage._sperre():
                await _je_feld(sitzungen, anlage_id)

        async def _je_feld(sitzungen, anlage_id):
            for lauf, z in await einzug_anlage._einzuege(sitzungen, anlage_id):
                if (z.get("fuellen") or {}).get("erledigt"):
                    continue
                await korrektur_lauf._nachlauf(sitzungen, lauf, z)
                z2 = [x for lf, x in await einzug_anlage._einzuege(sitzungen, anlage_id) if lf == lauf]
                for d in (z2[0].get("tage") or [])[:1] if z2 else []:
                    await korrektur_lauf._ein_tag(sitzungen, anlage_id, date.fromisoformat(d))
        monkeypatch.setattr(einzug_anlage, "anlage_lauf", je_feld)
    erg = await U.update(w, stunden=1)
    assert erg["laeufe"] == 2
    assert beobachtet, "kein Tag neu gebildet"
    if sprengsatz:
        assert max(n for _d, n in beobachtet) >= 1
        return
    assert max(n for _d, n in beobachtet) == 0
    assert (await U.stand(w))["laeufe"] == [("fertig", "update"), ("fertig", "update")]


class _ctx:
    """Eine vorhandene Sitzung als Kontext (ohne Commit)."""

    def __init__(self, s):
        self.s = s

    async def __aenter__(self):
        return self.s

    async def __aexit__(self, *_a):
        return False


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_ohne_sperre"])
async def test_h16_nie_zwei_einzuege_zugleich(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    import asyncio

    from backend.services.zuordnung_wechsel import einzug, einzug_anlage, korrektur_lauf

    w = await _zwei_felder(db, monkeypatch, tmp_path)
    jetzt, hoechst = [0], [0]
    echt = einzug.nachlauf

    async def zaehlt(*a, **k):
        from backend.services.zuordnung_wechsel.korrektur import KorrekturNichtStartbar

        jetzt[0] += 1
        hoechst[0] = max(hoechst[0], jetzt[0])
        try:
            await asyncio.sleep(0.05)
            if sprengsatz:      # nur zählen — zwei Einzüge auf der EINEN Verbindung der Probe mischten ihre Anweisungen
                raise KorrekturNichtStartbar("Probe")
            return await echt(*a, **k)
        finally:
            jetzt[0] -= 1
    monkeypatch.setattr(einzug, "nachlauf", zaehlt)
    if sprengsatz:              # ohne die Sperre: jede Aufgabe des Anstoßes führt die Anlage für sich
        monkeypatch.setattr(einzug_anlage, "_sperre", lambda: asyncio.Lock())
    from backend.services.zuordnung_wechsel.einzug_update import migriere
    async with w.sitzungen() as s:
        await migriere(s)
        await s.commit()
    P.frisch(w)
    P.UHR.stelle(U.NACH)
    w.ha_bis(P.ep(U.NACH) - P.STUNDE)
    await korrektur_lauf.offene_anstossen(sitzungen=w.sitzungen)
    for _ in range(50):
        offen = [t for t in list(korrektur_lauf._AUFGABEN.values()) if not t.done()]
        if not offen:
            break
        await asyncio.gather(*offen, return_exceptions=True)
    P.frisch(w)
    if sprengsatz:
        assert hoechst[0] == 2
        return
    assert hoechst[0] == 1
    assert (await U.stand(w))["laeufe"] == [("fertig", "update"), ("fertig", "update")]
