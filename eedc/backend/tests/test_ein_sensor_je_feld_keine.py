"""«Ein Sensor je Feld», Abschnitt 2h — **der Wechsel auf «Keine» ist ein Quellenwechsel** (K1, Entscheid Gernot 25.11.2026),
Teil 1: Frage, Zeile, Auswahl der Felder mit Datum. Proben mit Sprengsatz.

**Regel:** hat ein Feld eigene Werte, fragt der Wechsel auf «Keine» «Bisherige Werte bleiben» / «Daten vor der Änderung
löschen» (ohne Grund 422). «löschen» = ``feld_loeschen`` wie bei jedem Wechsel. «bleiben» verzeichnet die Zeile «Quelle
gewechselt» mit ``vorher`` Art ``eingefroren`` (frühere Quelle unter ``frueher``), ``nachher`` «keine», ``ab_ts`` = Stunde des
Wechsels (**die Grenze**); die Kanal-Quellen werden Nicht-Spiegel (``zuordnung_wechsel/keine.py``). Bis zur Grenze bleibt das
Feld in der Auswahl der Felder (``snapshot/feld_bis_grenze.py``) und liest nur Gespeichertes — die Tage davor zeigen vor = nach,
auch nach «Tag neu aggregieren». Nach der Grenze fehlt das Feld wie bisher nach «Keine» (0 nach der Grenze ist Abschnitt 2i).

**Welt** (Helfer aus ``test_sensorwechsel_wegb_loeschen_proben.py``, P): PV-Modul 1 ``sensor.alt`` 0,6 kWh/h, Wallbox 2
``sensor.wb`` 1,32, PV-Modul 3 ``sensor.pv_kontrolle`` 2,0 (ohne bei ``einzig``), Wärmepumpe 4 ``sensor.wp`` 0,8, Netzbezug
``sensor.netz_bezug`` 0,9, Gaszähler 9 (Sonstiges, Stand-Feld ``zaehlerstand``) ``sensor.gas`` 0,5 je Stunde. Betrieb ab 27.10. mit
Stunden- und Nachtläufen bis 01.11. 10:00; danach werden die Kanalzeilen vor 29.10. 23:00 gelöscht und 27.–29.10. neu gebildet
⇒ **27./28.10. sind Tageszeilen-Tage** (die Route liest die Tageszeile), **ab 30.10. Kanal-Tage** (der 29.10. ist ein
Artefakt der Welt: die erste verbliebene Kanalzeile 29.10. 23:00 gilt als Beginn der Statistik und trägt ihr ganzes ``sum`` —
er wird nicht geprüft). «Keine» am 01.11. 10:20 über
die Feld-Route, danach Stunden- und Nachtläufe bis 03.11. 03:00. Sicht über die Routen ``/api/energie-profil/<a>/tage`` und
``…/monat``.

**Sprengsatz «Grenze fehlt in der Auswahl»** (``feld_bis_grenze.mapping_am_tag`` und ``felder_bis_grenze`` ohne Wirkung) ⇒ das
Feld fehlt an Kanal-Tagen vor der Grenze («—»), und «Tag neu aggregieren» eines Tageszeilen-Tags nimmt ihm den Wert (die
Sperre H20 sieht ein Mengen-Feld ohne Ziel der Auswahl nicht). Stand-Feld: die Route liest nur die Tageszeile, die Werkbank
behält ``komponenten_starts`` eines leeren Laufs und der Nachtlauf hält den Tag über H20 — dort nimmt der Sprengsatz H20 mit
zurück, und der Nachtlauf nimmt dem Tag den Wert.

Die Datei liest keine Wanduhr (stehende Uhr) und hat keine Zeitumstellung im Zeitraum der Welt; sie läuft mit
``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.

Schwesterdateien: test_ein_sensor_je_feld_proben.py (Einzug), test_sensorwechsel_s3b_abfrage.py (Abfrage).
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

from backend.tests.welt_feld_keine import (  # noqa: F401 — Welt-Helfer (Test-Index Stufe 3)
    D28,
    D30,
    D31,
    ENDE,
    FELDARTEN,
    GEPRUEFT,
    GRENZE,
    JETZT,
    N01,
    WB,
    WB_NEU,
    WECHSEL,
    _keine_sperre,
    grenze_fehlt,
    monat,
    nach_dem_update,
    nur_grenze_fehlt,
    pruefen,
    quellen,
    setzen,
    sicht,
    tag_neu,
    welt,
    zeilen,
)


# ── Je Feldart: «Keine» mit «bleiben» ⇒ Tage vor dem Wechsel vor = nach ─────────────────────────────────────────────────


@pytest.mark.parametrize("feldart", list(FELDARTEN))
async def test_bleiben_tage_vor_dem_wechsel_wie_vorher(db, monkeypatch, stehende_uhr, feldart):  # noqa: F811
    """Kanal-Tag (30./31.10.) und Tageszeilen-Tag (28./29.10.) zeigen vor = nach — auch nach «Tag neu aggregieren» beider;
    Oktober in der Monatssicht unverändert. Sprengsatz «Grenze fehlt» ⇒ der Kanal-Tag zeigt «—», «Tag neu aggregieren» des
    Tageszeilen-Tags nimmt dem Feld den Wert."""
    fid, key, zeig, soll = FELDARTEN[feldart]
    w = await welt(db, monkeypatch, einzig=feldart == "pv_einzig")
    await nach_dem_update(w)
    vorher, okt_vorher = await sicht(w, zeig), await monat(w)
    assert [vorher[d] for d in GEPRUEFT] == [soll] * 3, vorher

    p = await pruefen(w, fid, {"quelle": "keine"})
    assert p["grund_erforderlich"] is True and p["werte_bis"] == "2026-11-01T10:00:00" and p["bleiben_satz"], p
    assert (await setzen(w, fid, {"quelle": "keine"}))["fehler"] == 422
    r = await setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})
    assert r["gespeichert"] is True and r["korrektur"] == [], r
    assert (await zeilen(w, key))[-1:] == [("2026-11-01 11:00", "eingefroren", "ha", "keine", "fortsetzung", True)]
    if feldart != "stand" or (await quellen(w, key)):
        assert all(f == "eingefroren" and s.startswith("eingefroren:") for f, s in await quellen(w, key)), await quellen(w, key)

    await P.betrieb_bis(w, GRENZE, ENDE)
    P.UHR.stelle(JETZT)
    nach = await sicht(w, zeig)
    print(f"2h {feldart}: vorher {vorher} · nach {nach}")
    assert [nach[d] for d in GEPRUEFT] == [vorher[d] for d in GEPRUEFT], (vorher, nach)
    for d in (D28, D31):
        erg = await tag_neu(w, d)
        # Abschnitt 2o (M10): seit 2k antwortet ein gehaltener Tag ohne «fehler», mit ``status = gehalten`` — auch das ist kein
        # Neu-Aufbau.
        assert "fehler" not in erg and erg.get("status", "ok") == "ok", erg
    await P.aggregiere(w, JETZT, D28)
    P.UHR.stelle(JETZT)
    neu = await sicht(w, zeig)
    assert [neu[d] for d in GEPRUEFT] == [vorher[d] for d in GEPRUEFT], (vorher, neu)
    okt = await monat(w)
    assert okt == okt_vorher
    if feldart == "stand":
        # Die Tageszeile hält ein Stand-Feld auch über H20 und die Werkbank (``komponenten_starts`` eines leeren Laufs) — der
        # Neu-Aufbau selbst muss den Wert bilden: ohne H20 hält der Nachtlauf 12,0 aus den gespeicherten Ständen.
        with monkeypatch.context() as m:
            m.setattr("backend.services.snapshot.eingefroren._gesperrte_felder", _keine_sperre)
            await P.aggregiere(w, JETZT, D28)
        P.UHR.stelle(JETZT)
        assert (await sicht(w, zeig))[D28] == soll

    with monkeypatch.context() as m:
        nur_grenze_fehlt(m)
        ss = await sicht(w, zeig)
        erg = await tag_neu(w, D28)
        ss28 = (await sicht(w, zeig))[D28]
    P.UHR.stelle(JETZT)
    print(f"2h {feldart} Sprengsatz «Grenze fehlt» (H20 aktiv): {ss} · Tag neu 28.10. {str(erg.get('fehler'))[:80]} ⇒ {ss28}")
    if feldart != "stand":
        # Kanal-Tage «—»; die Werkbank nimmt dem Tageszeilen-Tag den Wert — die Sperre H20 sieht ein Feld ohne Ziel nicht.
        assert (ss[D30], ss[D31], ss28) == (None, None, None), (ss, ss28)
        return
    # Stand-Feld: die Route liest nur die Tageszeile, die Werkbank behält ``komponenten_starts`` eines leeren Laufs; der
    # Nachtlauf hält den Tag über H20 — ohne Grenze UND ohne H20 nimmt er dem Tag den Wert.
    assert (ss[D30], ss28) == (12.0, 12.0), (ss, ss28)
    with monkeypatch.context() as m:
        grenze_fehlt(m)
        await P.aggregiere(w, JETZT, D28)
        ss28 = (await sicht(w, zeig))[D28]
    P.UHR.stelle(JETZT)
    print(f"2h stand Sprengsatz «Grenze fehlt» ohne H20: Nachtlauf 28.10. ⇒ {ss28}")
    assert ss28 is None, ss28


# ── «Keine» mit «löschen» ⇒ die Daten des Felds vor dem Wechsel sind weg, jedes andere Feld unverändert ────────────────

ANDERE = ("pv_1", "pv_3", "waermepumpe_4", "netzbezug")


async def zaehlung(w, key: str) -> dict:
    q = lambda sql: w.db.execute(text(sql), {"a": w.a.id, "k": key})  # noqa: E731
    out = {"kanalzeilen": (await q("select count(*) from kanal_statistik s join kanal k on k.id = s.kanal_id where "
                                   "k.anlage_id = :a and k.key = :k")).scalar(),
           "staende": (await q("select count(*) from sensor_snapshots where anlage_id = :a and sensor_key = :k")).scalar(),
           "zeilen": (await q("select count(*) from zuordnung_wechsel where anlage_id = :a and sensor_key = :k")).scalar()}
    await w.db.rollback()
    return out


@pytest.mark.parametrize("variante", ["gebaut", "sprengsatz_ohne_frage"])
async def test_loeschen_nimmt_nur_dieses_feld(db, monkeypatch, stehende_uhr, variante):  # noqa: F811
    """Wallbox auf «Keine» mit «löschen»: Kanalzeilen, Stände und Tageswerte der Wallbox vor dem Wechsel sind weg, keine
    Zeile; PV-Module, Wärmepumpe und Netzbezug zeigen vor = nach. Sprengsatz «ohne Frage» (``frage_noetig`` wie bis 2h: «Keine»
    fragt nicht) ⇒ «löschen» löscht nichts (Messbericht K1.6: 135 Kanalzeilen und 131 Stände blieben)."""
    import backend.services.zuordnung_wechsel.abfrage as AB

    fid, key, zeig, _soll = FELDARTEN["wallbox"]
    w = await welt(db, monkeypatch)
    andere = {k: await sicht(w, k) for k in ANDERE}
    vorher = await zaehlung(w, key)
    if variante != "gebaut":
        alt = AB.frage_noetig
        monkeypatch.setattr(AB, "frage_noetig", lambda n, l: False if (n or {}).get("art") == "keine" else alt(n, l))
    r = await setzen(w, fid, {"quelle": "keine", "grund": "loeschen"})
    nach = await zaehlung(w, key)
    print(f"2h löschen ({variante}): vorher {vorher} · nach {nach} · Antwort {str(r.get('korrektur'))[:200]}")
    if variante != "gebaut":
        assert nach["kanalzeilen"] == vorher["kanalzeilen"] and nach["staende"] == vorher["staende"]
        return
    assert r["korrektur"] and r["korrektur"][0]["art"] == "loeschen", r
    assert nach == {"kanalzeilen": 0, "staende": 0, "zeilen": 0}, nach
    await P.betrieb_bis(w, GRENZE, ENDE)
    P.UHR.stelle(JETZT)
    assert set((await sicht(w, zeig)).values()) == {None}
    for k in ANDERE:
        jetzt = await sicht(w, k)
        assert [jetzt[d] for d in GEPRUEFT] == [andere[k][d] for d in GEPRUEFT], (k, andere[k], jetzt)


# ── Ohne Grund 422 (Probe 1), ohne eigene Werte keine Frage und keine Zeile ──────────────────────────────────────────


@pytest.mark.parametrize("variante", ["gebaut", "sprengsatz_eigene_werte"])
async def test_ohne_eigene_werte_keine_frage_keine_zeile(db, variante):
    """Einspeisung ohne jeden Wert auf «Keine»: keine Frage, keine Zeile. Sprengsatz «eigene Werte nicht geprüft»
    (``quelle.hat_eigene_werte`` immer ja) ⇒ gefragt, ohne Grund 422. Die übrigen Wege (Preset, Gateway-``PUT``,
    Energie-Vorschläge) können «Keine» nicht setzen; sie fragen über dieselbe ``abfrage.pruefe``."""
    from backend.services.zuordnung_wechsel import quelle as Q
    from backend.tests.test_sensorwechsel_s1_verzeichnen import _anlage, _zeilen

    a = await _anlage(db, {"basis": {"netzbezug": {"strategie": "sensor", "sensor_id": "sensor.a"}}}, werte=())
    aid = a.id
    await db.commit()
    if variante != "gebaut":
        async def immer(*_a, **_k):
            return True
        Q.hat_eigene_werte, alt = immer, Q.hat_eigene_werte
    try:
        from fastapi import HTTPException

        from backend.api.routes.datenquellen import QuelleSetRequest, pruefe_feld_quelle, set_feld_quelle

        p = await pruefe_feld_quelle(aid, "basis_energy_einspeisung_kwh", QuelleSetRequest(quelle="keine"), db)
        try:
            r = await set_feld_quelle(aid, "basis_energy_einspeisung_kwh", QuelleSetRequest(quelle="keine"), db)
        except HTTPException as e:
            r = {"fehler": e.status_code}
            await db.rollback()
    finally:
        if variante != "gebaut":
            Q.hat_eigene_werte = alt
    print(f"2h ohne eigene Werte ({variante}): prüfen {p['grund_erforderlich']}/{p['verzeichnet']} · setzen {r}")
    if variante != "gebaut":
        assert (p["grund_erforderlich"], r.get("fehler")) == (True, 422)
        return
    assert (p["grund_erforderlich"], p["verzeichnet"], r["gespeichert"]) == (False, False, True)
    assert await _zeilen(db, aid) == []


# ── A → «Keine» (bleiben) → A bzw. → B: Zeilen und Sicht je Schritt ──────────────────────────────────────────────────

ZWEITER = datetime(2026, 11, 2, 10, 20)
#: Statistik des zweiten Sensors: ab Weltbeginn (T1 vor der Grenze) bzw. erst nach der Grenze (01.11. 20:00).
B_SPAET = datetime(2026, 11, 1, 20)
FOLGEN = {"zurueck_a": (WB, None), "auf_b": (WB_NEU, None), "auf_b_spaet": (WB_NEU, B_SPAET)}


@pytest.mark.parametrize("folge", list(FOLGEN))
async def test_keine_dann_zurueck_oder_neu(db, monkeypatch, stehende_uhr, folge):  # noqa: F811
    """A → «Keine» (bleiben) am 01.11. 10:20, am 02.11. 10:20 → A bzw. → B mit «bleiben»: der Wechsel zurück fragt
    (die letzte Quelle mit Werten ist die Art ``eingefroren``) und ist der Einzug ab T1 des zugeordneten Sensors.
    T1 vor der Grenze (A, B ab Weltbeginn): die Zeile des Einzugs hebt die Zeile «Keine» auf, die Sicht zeigt an jedem Tag den
    zugeordneten Sensor (A 31,68 — die Zeit auf «Keine» kommt aus Home Assistant; B 26,4). T1 nach der Grenze (B ab 01.11.
    20:00): die Zeile «Keine» bleibt, die Tage davor zeigen weiter A (31,68), ab T1 gilt B. Sprengsatz «Wechsel zurück ohne
    Frage» (``frage_noetig`` ohne die Art ``eingefroren``) ⇒ → A ohne Grund geht durch, kein Einzug, die Zeile «Keine» bleibt
    gültig."""
    eid, ab = FOLGEN[folge]
    fid, key, zeig, _soll = FELDARTEN["wallbox"]
    w = await welt(db, monkeypatch, wb_neu_ab=ab)
    schritte = {"vorher": await sicht(w, zeig)}
    r = await setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})
    assert r["gespeichert"], r
    await P.betrieb_bis(w, GRENZE, ZWEITER.replace(minute=0))
    P.UHR.stelle(ZWEITER)
    w.ha_bis(P.ep(ZWEITER.replace(minute=0)) - P.STUNDE)
    schritte["keine"] = await sicht(w, zeig)
    schritte["zeilen_keine"] = await zeilen(w, key)
    p = await pruefen(w, fid, {"quelle": "ha_app", "entity_id": eid})
    assert p["grund_erforderlich"] is True, p
    assert (await setzen(w, fid, {"quelle": "ha_app", "entity_id": eid}))["fehler"] == 422
    r = await setzen(w, fid, {"quelle": "ha_app", "entity_id": eid, "grund": "fortsetzung"})
    assert [x["art"] for x in r["korrektur"]] == ["einzug"], r
    await P.betrieb_bis(w, ZWEITER.replace(minute=0) + timedelta(hours=1), ENDE)
    P.UHR.stelle(JETZT)
    schritte["danach"] = await sicht(w, zeig)
    schritte["zeilen_danach"] = await zeilen(w, key)
    schritte["quellen_danach"] = await quellen(w, key)
    print(f"2h {folge}: " + " · ".join(f"{k} {v}" for k, v in schritte.items()))
    assert [schritte["keine"][d] for d in GEPRUEFT] == [31.68] * 3
    gueltig = [z for z in schritte["zeilen_danach"] if z[5]]
    if ab is None:          # T1 vor der Grenze: alles ab T1 aus Home Assistant, die Zeile «Keine» ist aufgehoben
        rate = 1.32 if eid == WB else 26.4 / 24
        assert all(z[3] != "keine" for z in gueltig), schritte["zeilen_danach"]
        assert [schritte["danach"][d] for d in (D28, D30, D31, N01)] == [P.r3(24 * rate)] * 4, schritte["danach"]
    else:                   # T1 nach der Grenze: die Zeile «Keine» bleibt, davor A
        assert [z[3] for z in gueltig] == ["keine", "ha"], schritte["zeilen_danach"]
        assert [schritte["danach"][d] for d in GEPRUEFT] == [31.68] * 3, schritte["danach"]


async def test_keine_dann_zurueck_sprengsatz_ohne_frage(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Sprengsatz zu ``test_keine_dann_zurueck_oder_neu``: ``letzte_quelle_mit_werten`` packt die Art ``eingefroren`` aus (die
    frühere Quelle A) ⇒ → A fragt nicht, kein Einzug, die Zeile «Keine» bleibt gültig."""
    import backend.services.zuordnung_wechsel.abfrage as AB

    fid, key, zeig, _soll = FELDARTEN["wallbox"]
    w = await welt(db, monkeypatch)
    await setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})
    alt = AB.letzte_quelle_mit_werten

    async def auspacken(db_, aid, k, aktuell):
        q = await alt(db_, aid, k, aktuell)
        return q.get("frueher") if isinstance(q, dict) and q.get("art") == "eingefroren" else q
    monkeypatch.setattr(AB, "letzte_quelle_mit_werten", auspacken)
    p = await pruefen(w, fid, {"quelle": "ha_app", "entity_id": WB})
    r = await setzen(w, fid, {"quelle": "ha_app", "entity_id": WB})
    print(f"2h zurück Sprengsatz: prüfen {p.get('grund_erforderlich')} · setzen {r.get('korrektur')} · {await zeilen(w, key)}")
    assert p["grund_erforderlich"] is False and r["korrektur"] == []
    assert [z[3] for z in await zeilen(w, key) if z[5]][:1] == ["keine"]


# ── Bestand: ein Feld, das ohne Zeile auf «Keine» steht, verhält sich wie vor dem Bau ────────────────────────────────


@pytest.mark.parametrize("variante", ["gebaut", "sprengsatz_regel_ohne_zeile"])
async def test_bestand_ohne_zeile_wie_vorher(db, monkeypatch, stehende_uhr, variante):  # noqa: F811
    """Wallbox ohne Zeile auf «Keine» (Mapping von Hand, wie die Bestandsfelder der Kopien, Messbericht K1.3): Kanal-Tage «—»,
    der Tageszeilen-Tag zeigt seinen gespeicherten Wert, bis «Tag neu aggregieren» ihn nimmt — wie vor dem Bau. Sprengsatz
    «Regel ohne Zeile» (``feld_bis_grenze.grenzen`` erfindet eine Zeile mit Grenze 01.11. 11:00) ⇒ die Kanal-Tage zeigen
    31,68."""
    import backend.services.snapshot.feld_bis_grenze as G
    from backend.services.zuordnung_wechsel.zeitpunkt import Wechsel

    fid, key, zeig, _soll = FELDARTEN["wallbox"]
    w = await welt(db, monkeypatch)
    a = await P.anlage(w)
    a.sensor_mapping["quellen"] = {**(a.sensor_mapping.get("quellen") or {}), fid: {"quelle": "keine"}}
    a.sensor_mapping["investitionen"]["2"]["felder"]["ladung_kwh"] = {"strategie": "keine"}
    flag_modified(a, "sensor_mapping")
    await w.db.commit()
    if variante != "gebaut":
        erfunden = Wechsel(key, GRENZE, {"art": "eingefroren", "frueher": {"art": "ha", "entity_id": WB}}, {"art": "keine"},
                           "fortsetzung", None, WECHSEL, 999)

        async def mit_zeile(_db, _aid):
            return {key: [erfunden]}
        monkeypatch.setattr(G, "grenzen", mit_zeile)
    s1 = await sicht(w, zeig)
    erg = await tag_neu(w, D28)
    s2 = await sicht(w, zeig)
    print(f"2h Bestand ({variante}): {s1} · Tag neu 28.10. {str(erg.get('fehler'))[:60]} ⇒ {s2[D28]}")
    if variante != "gebaut":
        assert (s1[D30], s1[D31]) == (31.68, 31.68), s1
        return
    assert (s1[D28], s1[D30], s1[D31], s2[D28]) == (31.68, None, None, None), (s1, s2)
