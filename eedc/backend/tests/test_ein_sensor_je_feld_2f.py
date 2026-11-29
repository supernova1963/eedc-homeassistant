"""«Ein Sensor je Feld», Teil 2f (Entscheid des Masters nach Teil 2d, Halt H20) — Proben mit Sprengsatz.

**Regel:** kein Neu-Aufbau, gleich aus welchem Anlass, ändert einen gespeicherten Tageswert eines eingefrorenen Felds an einem
Tag, der ganz vor seinem T1 liegt. Der Tagesweg rechnet wie gebaut; vor dem Schreiben vergleicht die letzte Sperre am
Schreibpunkt (``snapshot/eingefroren.sperre_vor_t1``, Hülle um ``aggregate_day``) je eingefrorenem Feld mit gespeichertem
Wert den neuen Wert mit dem gespeicherten; weicht er ab oder fehlt er, bleibt der Tag ganz, wie er war (Tages- und
Stundenzeilen, Stände).

**Welt** (``test_ein_sensor_je_feld_proben.welt``, Art ``bestand`` — die Route ``/api/energie-profil/<a>/tage`` liest die
Tageszeile): Wallbox ``inv:2:ladung_kwh`` eingefroren bis T1 = 29.10. 10:00, Tageszeile 28.10. ``wallbox_2`` 31,68 (24 × 1,32),
Wärmepumpe 19,2. Home Assistant berichtigt die Wärmepumpe ab 28.10. 12:00 um +5 kWh: ein neu gebildeter Tag zeigt sie mit 24,2,
ein gehaltener weiter mit 19,2.

1. **Teildeckung** (Lab-Bild `pv_50` 31.10.): der Kanal der Wallbox trägt am 28.10. nur die erste Stunde (Slot 0). Seit Teil 2t
   (Q2, je Stunde Kanalzeile, sonst Stand-Paar) entsteht der Tag aus Slot 0 und den Ständen — Wallbox 31,68 wie gespeichert, der
   Tag wird gebildet, Wärmepumpe 24,2 (= Home Assistant, wie Probe 3); bis 2s blieb er stehen (19,2).
2. **Bündel nach einer Lücke** (Lab-Bild 15.11.): der Kanal fehlt von 27.10. 00:00 bis 28.10. 22:00; die Zeile 28.10. 22:00
   trägt die Menge der Lücke. Soll: der Tag bleibt (31,68). Sprengsatz ⇒ das Bündel (62,04).
3. **Neu-Aufbau ergibt denselben Wert** (Kanal vollständig): der Tag wird gebildet — Wallbox 31,68, Wärmepumpe 24,2 (= Home
   Assistant). Sprengsatz «Sperre greift immer» ⇒ Wärmepumpe 19,2.
4. **Anlass «Tag neu aggregieren»** (Werkbank, ohne Einzug), Lage wie 2 (seit Teil 2t; bis 2s wie 1): die Werkbank lehnt mit «Behaltene Werte» ab, der Tag
   bleibt (Tages- und Stundenzeilen, Stände des eingefrorenen Felds; die Stände der Wärmepumpe holt die Werkbank vor dem
   Tagesweg aus Home Assistant neu — ``mit_resnap``, kein Schreiber der Tages- und Stundenzeilen). Sprengsatz «ohne Sperre» ⇒ Wallbox 62,04.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.

Schwesterdateien: test_ein_sensor_je_feld_2d.py (H19), test_ein_sensor_je_feld_proben.py (Welt, ``ohne_sperre_h20``).
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import text

import backend.tests.test_ein_sensor_je_feld_proben as E
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_ein_sensor_je_feld_2b import route_tag
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

D28 = E.D28
TEIL = (datetime(2026, 10, 28, 0), E.T1)                  # Kanal ab 28.10. 00:00 bis T1 weg: nur Slot 0 (27.10. 23:00) bleibt
LUECKE = (datetime(2026, 10, 27, 0), datetime(2026, 10, 28, 22))   # Kanal-Lücke, die Zeile 28.10. 22:00 trägt das Bündel


async def _lage(db, monkeypatch, tmp_path, kanal_weg):
    """Die Welt; ``kanal_weg`` = ``(von, bis)``: Kanalzeilen der Wallbox mit ``start_ts`` in ``[von, bis)`` gelöscht (``None``:
    vollständig); Home Assistant berichtigt die Wärmepumpe ab 28.10. 12:00 um +5 kWh."""
    w = await E.welt(db, monkeypatch, "bestand", tmp_path)
    if kanal_weg:
        await w.db.execute(text("delete from _bak_kanal_statistik where start_ts >= :v and start_ts < :b and kanal_id in (select id "
                                "from kanal where key=:k)"), {"v": P.ep(kanal_weg[0]), "b": P.ep(kanal_weg[1]), "k": E.KEY})
        await w.db.commit()
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics set sum = sum + 5.0, state = state + 5.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[E.WP], "t": P.ep(datetime(2026, 10, 28, 12))})
    await E.zurueck(w)
    return w


async def _abzug(w) -> tuple:
    """Stundenzeilen und Stände des 28.10. (Fenster [27.10. 23:00, 28.10. 23:00]) als Mengen."""
    stunden = (await w.db.execute(text("select stunde, wallbox_kw, waermepumpe_kw, komponenten from tages_energie_profil where "
                                       "anlage_id=:a and datum=:d order by stunde"), {"a": w.a.id, "d": D28.isoformat()})).all()
    staende = (await w.db.execute(text("select sensor_key, zeitpunkt, wert_kwh from sensor_snapshots where anlage_id=:a and "
                                       "zeitpunkt >= '2026-10-27 23:00:00' and zeitpunkt <= '2026-10-28 23:00:00.000000' order by 1, 2"),
                                  {"a": w.a.id})).all()
    await w.db.rollback()
    return [tuple(map(str, r)) for r in stunden], [tuple(map(str, r)) for r in staende]


@pytest.mark.parametrize("lage,bild", [(TEIL, 31.68), (LUECKE, 62.04)], ids=["teildeckung", "buendel"])
@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_ohne_sperre"])
async def test_1_2_gespeicherter_tageswert_bleibt(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz, lage, bild):  # noqa: F811
    w = await _lage(db, monkeypatch, tmp_path, lage)
    vor, abzug_vor = await route_tag(w, D28), await _abzug(w)
    assert vor == {"waermepumpe_4": 19.2, "wallbox_2": 31.68}, vor
    if sprengsatz:
        E.ohne_sperre_h20(monkeypatch)
    await E.nachtlauf(w, D28)
    nach = await route_tag(w, D28)
    if sprengsatz:
        print("2f-Probe 1/2, Sprengsatz «ohne Sperre»: 28.10.", nach)
        assert nach.get("wallbox_2") == bild and nach.get("waermepumpe_4") == 24.2, nach
        return
    if lage == TEIL:            # Teil 2t (Q2): Slot 0 aus dem Kanal, die übrigen aus den Ständen = der gespeicherte Wert
        assert nach == {"waermepumpe_4": 24.2, "wallbox_2": 31.68}, nach        # der Tag wird gebildet (wie Probe 3)
        return
    assert nach == vor
    assert await _abzug(w) == abzug_vor                     # Stunden und Stände des Tags unverändert


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_sperre_immer"])
async def test_3_gleicher_wert_tag_wird_gebildet(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    import backend.services.snapshot.eingefroren as EF

    w = await _lage(db, monkeypatch, tmp_path, None)
    assert await route_tag(w, D28) == {"waermepumpe_4": 19.2, "wallbox_2": 31.68}
    if sprengsatz:
        monkeypatch.setattr(EF, "_abweichend", lambda _z, alt, _ziel: {k: (v, None) for k, v in alt.items()})
    await E.nachtlauf(w, D28)
    nach = await route_tag(w, D28)
    if sprengsatz:
        print("2f-Probe 3, Sprengsatz «Sperre greift immer»: 28.10.", nach)
        assert nach.get("waermepumpe_4") == 19.2, nach
        return
    assert nach == {"waermepumpe_4": 24.2, "wallbox_2": 31.68}     # Nachbarfeld = Home Assistant


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_ohne_sperre"])
async def test_4_tag_neu_aggregieren_haelt_ebenso(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    w = await _lage(db, monkeypatch, tmp_path, LUECKE)      # Teil 2t (Q2): gehalten wird das Bündel, nicht die Teildeckung
    abzug_vor = await _abzug(w)
    if sprengsatz:
        E.ohne_sperre_h20(monkeypatch)
    r = await E.werkbank(w, "reaggregate_day", {"datum": D28.isoformat()})
    nach = await route_tag(w, D28)
    if sprengsatz:
        print("2f-Probe 4, Sprengsatz «ohne Sperre»: 28.10.", nach, r)
        assert nach.get("wallbox_2") == 62.04, nach
        return
    assert "Behaltene Werte" in str(r.get("fehler") or r) and "«WB · Ladung gesamt»" in str(r), r   # 4a (H47): Name statt Kennung
    assert nach == {"waermepumpe_4": 19.2, "wallbox_2": 31.68}
    stunden, staende = await _abzug(w)
    assert stunden == abzug_vor[0]
    # Die Werkbank holt vor dem Tagesweg die Stände des Tags aus Home Assistant neu (``mit_resnap``, außerhalb von
    # ``aggregate_day``): die der Wärmepumpe folgen Home Assistant (+5 kWh), die des eingefrorenen Felds bleiben.
    assert [x for x in staende if x[0] == E.KEY] == [x for x in abzug_vor[1] if x[0] == E.KEY]
