"""«Ein Sensor je Feld», Teil 2d (Entscheid des Masters nach Teil 2c, H19 endgültig) — Proben mit Sprengsatz.

**Regel:** ein Tag bleibt ganz stehen (``TagBleibtEingefroren`` bzw. ``tag_bleibt``), wenn ein eingefrorenes Feld für seine
eingefrorenen Stunden nichts im Kanal und in den Ständen hat UND die Tageszeile für sein Ziel einen Wert trägt (``is not None``;
0,0 ist ein Wert). Trägt die Tageszeile für das Feld keinen Wert, hält es den Tag nicht: der Tag wird neu gebildet, das Feld
bleibt ohne Wert (``snapshot/eingefroren._mit_tageswert``).

**Welt** (``test_ein_sensor_je_feld_proben.welt``): Wallbox ``inv:2:ladung_kwh`` eingefroren bis T1 = 29.10. 10:00, Wärmepumpe
``sensor.wp`` 0,8 kWh/h (Tag 19,2). Für den 28.10. werden Kanalzeilen und Stände der Wallbox vor T1 gelöscht (wie
``test_rueckhalt_tag_bleibt``) — das Feld hat für seine eingefrorenen Stunden nichts Gespeichertes. Home Assistant berichtigt
danach die Wärmepumpe ab 28.10. 12:00 um +5 kWh: ein neu gebildeter Tag zeigt sie mit 24,2 (= Home Assistant), ein gehaltener
weiter mit 19,2.

1. **Tag ohne Tageswert des haltenden Felds** (Tageszeile ohne ``wallbox_2``, Art ``bestand``, Sicht über die Route
   ``/api/energie-profil/<a>/tage``): neu gebildet — Wärmepumpe 24,2, Wallbox «—». Sprengsatz «Tag bleibt ganz»
   (``_mit_tageswert`` gibt jeden Schlüssel zurück) ⇒ Wärmepumpe 19,2.
2. **Tag mit Tageswert** (31,68 und 0,0): bleibt — Wallbox wie gespeichert, Wärmepumpe 19,2. Sprengsatz «Tag wird gebildet»
   (``_mit_tageswert`` gibt nichts zurück) ⇒ Wallbox ohne Wert.
3. **Summe der Teile** (Art ``bestand``): am neu gebildeten Tag je Kategorie Σ Stunden (``pv_kw``, ``wallbox_kw``,
   ``waermepumpe_kw``) = Σ der Komponenten der Tageszeile. Die Welt hat keine PV (in der Art ``kanal`` trägt die Tageszeile
   keine Komponenten und keine Stundenmengen — die Sicht liest dort den Kanal); ``pv_kw`` am eingefrorenen PV-Feld belegt die
   Messung an der Lab-Kopie (Bericht Teil 2d). Sprengsatz «nur Tageswert halten» (der vor H19 erwogene Weg, im Test
   nachgestellt: der Tag wird gebildet, danach steht der frühere Tageswert der Wallbox wieder in ``komponenten_kwh``) ⇒ Σ
   ``wallbox_kw`` ≠ ``wallbox_2``.

**Seit Teil 2f** hält zusätzlich die letzte Sperre am Schreibpunkt (H20, ``eingefroren.sperre_vor_t1``) jeden gespeicherten
Tageswert vor T1; die Sprengsätze 2 und 3 nehmen sie mit zurück (``test_ein_sensor_je_feld_proben.ohne_sperre_h20``), damit sie
den Filter H19 treffen.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.

Schwesterdateien: test_ein_sensor_je_feld_2b.py, test_ein_sensor_je_feld_proben.py (``test_rueckhalt_tag_bleibt``).
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from sqlalchemy import text

import backend.tests.test_ein_sensor_je_feld_proben as E
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_ein_sensor_je_feld_2b import route_tag
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

D28 = E.D28


async def _lage(db, monkeypatch, tmp_path, art: str, wallbox):
    """Die Welt, am 28.10. ohne Gespeichertes der Wallbox vor T1, die Tageszeile mit ``wallbox`` als Wert der Wallbox
    (``None`` ⇒ ohne Schlüssel), die Wärmepumpe in Home Assistant ab 28.10. 12:00 um +5 kWh berichtigt."""
    w = await E.welt(db, monkeypatch, art, tmp_path)
    await w.db.execute(text("delete from _bak_kanal_statistik where start_ts < :t and kanal_id in (select id from kanal where "
                            "key=:k)"), {"t": P.ep(E.T1), "k": E.KEY})
    await w.db.execute(text("delete from _bak_sensor_snapshots where sensor_key=:k and zeitpunkt <= '2026-10-29 10:00:00.000000'"),
                       {"k": E.KEY})
    roh = (await w.db.execute(text("select komponenten_kwh from _bak_tages_zusammenfassung where anlage_id=:a and datum=:d"),
                              {"a": w.a.id, "d": D28.isoformat()})).scalar_one()
    k = (json.loads(roh) if isinstance(roh, str) else roh) or {}
    assert k.get("wallbox_2") == 31.68 and k.get("waermepumpe_4") == 19.2, k
    k.pop("wallbox_2")
    if wallbox is not None:
        k["wallbox_2"] = wallbox
    await w.db.execute(text("update _bak_tages_zusammenfassung set komponenten_kwh=:k where anlage_id=:a and datum=:d"),
                       {"k": json.dumps(k), "a": w.a.id, "d": D28.isoformat()})
    await w.db.commit()
    with w.svc._engine.begin() as c:
        c.execute(text("update statistics set sum = sum + 5.0, state = state + 5.0 where metadata_id = :m and start_ts >= :t"),
                  {"m": w.mids[E.WP], "t": P.ep(datetime(2026, 10, 28, 12))})
    await E.zurueck(w)
    return w


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_tag_bleibt_ganz"])
async def test_1_ohne_tageswert_wird_der_tag_neu_gebildet(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    import backend.services.snapshot.eingefroren as EF

    w = await _lage(db, monkeypatch, tmp_path, "bestand", None)
    vor = await route_tag(w, D28)
    assert vor == {"waermepumpe_4": 19.2}, vor
    if sprengsatz:
        async def alle(_db, _anlage, _anlage_id, _datum, keys):
            return keys
        monkeypatch.setattr(EF, "_mit_tageswert", alle)
    await E.nachtlauf(w, D28)
    nach = await route_tag(w, D28)
    if sprengsatz:
        print("2d-Probe 1, Sprengsatz «Tag bleibt ganz»: 28.10.", nach)
        assert nach.get("waermepumpe_4") != 24.2
        return
    assert nach.get("waermepumpe_4") == 24.2                 # Nachbarfeld = Home Assistant
    assert nach.get("wallbox_2") is None                     # das Feld bleibt «—»


@pytest.mark.parametrize("wert", [31.68, 0.0], ids=["tageswert", "tageswert_null"])
@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_tag_wird_gebildet"])
async def test_2_mit_tageswert_bleibt_der_tag(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz, wert):  # noqa: F811
    import backend.services.snapshot.eingefroren as EF

    w = await _lage(db, monkeypatch, tmp_path, "bestand", wert)
    vor = await route_tag(w, D28)
    assert vor == {"waermepumpe_4": 19.2, "wallbox_2": wert}, vor
    if sprengsatz:
        async def keine(*_a, **_k):
            return []
        monkeypatch.setattr(EF, "_mit_tageswert", keine)
        E.ohne_sperre_h20(monkeypatch)
    await E.nachtlauf(w, D28)
    nach = await route_tag(w, D28)
    if sprengsatz:
        print(f"2d-Probe 2 ({wert}), Sprengsatz «Tag wird gebildet»: 28.10.", nach)
        assert nach.get("wallbox_2") != wert
        return
    assert nach == vor == {"waermepumpe_4": 19.2, "wallbox_2": wert}


async def _summen(w, d) -> tuple[dict, dict]:
    """Je Kategorie Σ Stunden (Stundenzeilen) und Σ der Komponenten der Tageszeile (Präfix ``pv_``, ``wallbox_``, ``waermepumpe_``)."""
    stunden = (await w.db.execute(text("select sum(coalesce(pv_kw,0)), sum(coalesce(wallbox_kw,0)), sum(coalesce(waermepumpe_kw,0)), "
                                       "count(*) from tages_energie_profil where anlage_id=:a and datum=:d"),
                                  {"a": w.a.id, "d": d.isoformat()})).one()
    k = await E.tageszeile(w, d)
    await w.db.rollback()
    assert stunden[3] == 24, stunden
    teile = {p: P.r3(sum(v for kk, v in k.items() if kk.startswith(p + "_") and v is not None)) for p in ("pv", "wallbox", "waermepumpe")}
    return {"pv": P.r3(stunden[0]), "wallbox": P.r3(stunden[1]), "waermepumpe": P.r3(stunden[2])}, teile


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_nur_tageswert"])
async def test_3_summe_der_teile_am_neu_gebildeten_tag(db, monkeypatch, stehende_uhr, tmp_path, sprengsatz):  # noqa: F811
    import backend.services.snapshot.eingefroren as EF

    w = await _lage(db, monkeypatch, tmp_path, "bestand", 31.68 if sprengsatz else None)
    if sprengsatz:              # der Tag wird gebildet, danach trägt die Tageszeile wieder den früheren Tageswert der Wallbox
        async def keine(*_a, **_k):
            return []
        monkeypatch.setattr(EF, "_mit_tageswert", keine)
        E.ohne_sperre_h20(monkeypatch)
    await E.nachtlauf(w, D28)
    if sprengsatz:
        await w.db.execute(text("update tages_zusammenfassung set komponenten_kwh = json_set(komponenten_kwh, '$.wallbox_2', 31.68) "
                                "where anlage_id=:a and datum=:d"), {"a": w.a.id, "d": D28.isoformat()})
        await w.db.commit()
    stunden, teile = await _summen(w, D28)
    if sprengsatz:
        print("2d-Probe 3, Sprengsatz «nur Tageswert»: Stunden", stunden, "Teile", teile)
        assert stunden != teile
        return
    assert teile == {"pv": 0, "wallbox": 0, "waermepumpe": 24.2}, teile
    assert stunden == teile
