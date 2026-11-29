"""«Ein Sensor je Feld», Abschnitt 2n — **Leser und Sichten** (Funde der dritten Nachmessung M4, M7 (b), M8 und H36 = a).
Proben mit Sprengsatz.

* **M4** ein Stand-Feld, dessen Monatswert eine Zählerdifferenz ist (Kilometer, Ladevorgänge), auf «Keine» mit «bleiben»: der
  laufende Monat (*Cockpit → Monat/Jahr*) und der Vorschlag «gespeichert» zeigen die Summe des Kanals bis zur Grenze — dieselbe
  Zahl wie ``/tage-werte`` (``kanal/feld_leser.kanal_monatszeitraeume``). Der Stand eines Gaszählers ist keine Differenz: kein
  Vorschlag «gespeichert» (sein Monatswert ist der Stand, #377).
* **M7 (b)** beginnen die gespeicherten Werte erst im Monat, nennt die Beschreibung des Vorschlags den ersten Tag.
* **M8** das Diagnose-Paket zeigt die frühere Quelle einer eingefrorenen Zeile (``vorher.frueher``) — Token bleiben geschwärzt.
* **H36 = a** Herbstnacht, Wechsel auf «Keine» in der ERSTEN 02:xx-Stunde: das E-Auto zählt ab der Stunde, bis zu der die Wallbox
  wirklich zählt (``feld_bis_grenze.eauto_spannen``, ``keine.ZAEHLT_BIS``) — alle 25 Stunden genau einmal.

Welten: ``test_ein_sensor_je_feld_2l.welt`` (Wallbox 1,32 kWh/h, E-Auto 5 1,5), hier ergänzt um Kilometer (10 km/h) am E-Auto und
Ladevorgänge (0,25/h) an der Wallbox; ``test_ein_sensor_je_feld_keine.welt`` (Gaszähler, Kanal ab 29.10. 23:00). Läuft mit
``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``; die Herbstnacht ist nur in Berlin eine Umstellung.

Schwesterdateien: test_ein_sensor_je_feld_2m.py, test_ein_sensor_je_feld_2l.py, test_ein_sensor_je_feld_2j.py.
"""

from __future__ import annotations

import json
from datetime import date, datetime

import pytest
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2j as J
import backend.tests.test_ein_sensor_je_feld_2l as L
import backend.tests.test_ein_sensor_je_feld_keine as K
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

WB_FID, WB_KEY = L.WB_FID, L.WB_KEY
KM, LV = "sensor.km", "sensor.ladevorgaenge"
#: Feld → (Feld-ID, sensor_key, Investition, Sensor, Rate je Stunde)
STAND = {"km_gefahren": ("inv_energy_5_km_gefahren", "inv:5:km_gefahren", 5, KM, 10.0),
         "ladevorgaenge": ("inv_energy_2_ladevorgaenge", "inv:2:ladevorgaenge", 2, LV, 0.25)}
N01 = date(2026, 11, 1)


async def welt_stand(db, monkeypatch):
    """``L.welt`` (Wechsel 01.11. 10:20) mit Kilometer-Sensor am E-Auto 5 und Ladevorgänge-Sensor an der Wallbox — dieselbe
    Welt, die zwei Sensoren kommen vor dem ersten Lauf in die Zuordnung."""
    echt = P.betrieb_bis
    erst = {"ja": True}

    async def _mit_stand(w, von, bis, **kw):
        if erst.pop("ja", False):
            a = await P.anlage(w)
            inv = a.sensor_mapping["investitionen"]
            inv["2"]["felder"]["ladevorgaenge"] = {"strategie": "sensor", "sensor_id": LV}
            inv["5"]["felder"]["km_gefahren"] = {"strategie": "sensor", "sensor_id": KM}
            q = a.sensor_mapping.setdefault("quellen", {})      # wie an der Kopie: Stand-Felder mit ``quellen``-Eintrag
            for fid, _k, _i, sensor, _r in STAND.values():
                q[fid] = {"quelle": "ha_app", "entity_id": sensor}
            flag_modified(a, "sensor_mapping")
            await w.db.commit()
            v = P.ep(P.START) - 5 * P.STUNDE
            for eid, (_f, _k, _i, _s, rate) in ((KM, STAND["km_gefahren"]), (LV, STAND["ladevorgaenge"])):
                w.serien[eid] = (v, lambda _e, r=rate: r)
                w.mids[eid] = _sensor(w, eid)
            P.frisch(w)
        return await echt(w, von, bis, **kw)
    monkeypatch.setattr(P, "betrieb_bis", _mit_stand)
    w = await L.welt(db, monkeypatch)
    monkeypatch.setattr(P, "betrieb_bis", echt)
    return w


def _sensor(w, eid: str):
    from backend.tests import ha_lts_helfer as H

    return H.sensor(w.svc, eid, "kWh", has_sum=True)


async def tage_werte(w, von: date, bis: date) -> list:
    from backend.api.routes.energie_profil.tage import get_tage_werte
    from backend.services.kanal import merken

    P.frisch(w)
    merken.invalidiere(w.a.id)
    rows = await get_tage_werte(w.a.id, von, bis, w.db)
    await w.db.rollback()
    return rows


async def aktueller_monat(w):
    from backend.api.routes.aktueller_monat import get_aktueller_monat

    P.frisch(w)
    r = await get_aktueller_monat(w.a.id, 2026, 11, w.db)
    await w.db.rollback()
    return r


async def vorschlaege_mit_text(w, j: int, m: int, inv: int, feld: str) -> list:
    from backend.api.routes.monatsabschluss.views import get_monatsabschluss

    P.frisch(w)
    r = await get_monatsabschluss(w.a.id, j, m, w.db)
    await w.db.rollback()
    for i in r.investitionen:
        if i.id == inv:
            for f in i.felder:
                if f.feld == feld:
                    return [(v.quelle, v.wert, v.beschreibung) for v in f.vorschlaege]
    return []


# ── 1. M4 — Stand-Feld im laufenden Monat und im Vorschlag ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "nur_mengen"])
@pytest.mark.parametrize("feld", list(STAND))
async def test_m4_stand_feld_laufender_monat_und_vorschlag(db, monkeypatch, stehende_uhr, feld, sprengsatz):  # noqa: F811
    """Kilometer bzw. Ladevorgänge auf «Keine» mit «bleiben» (Wechsel 01.11. 10:20, gezählt bis 10:00): der Vorschlag des
    Novembers ist «gespeichert» = Summe bis 10:00 (= HA bis 10:00); bei Kilometern zeigt der laufende Monat dieselbe Zahl wie
    Σ ``/tage-werte`` (``eauto_km``), der Verbrauch je 100 km hat wieder einen Wert. Sprengsatz «nur Mengen» (Stand 2m:
    der Feld-Leser nimmt nur Mengen-Kanäle) ⇒ kein Vorschlag «gespeichert», ``emob_km`` «—»."""
    import backend.services.kanal.feld_leser as FL

    if sprengsatz == "nur_mengen":
        monkeypatch.setattr(FL, "_monatswert_ist_differenz", lambda _k: False)
    fid, key, inv, sensor, rate = STAND[feld]
    w = await welt_stand(db, monkeypatch)
    r = await K.setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    await P.betrieb_bis(w, K.GRENZE, K.ENDE)
    P.UHR.stelle(K.JETZT)
    ha = P.r3(w.ha_summe(sensor, datetime(2026, 11, 1), datetime(2026, 11, 1, 10)))
    nov = await vorschlaege_mit_text(w, 2026, 11, inv, feld)
    print("2n M4", feld, sprengsatz, ha, nov)
    if feld == "km_gefahren":
        tw = await tage_werte(w, N01, K.ENDE.date())
        summe = P.r3(sum(t.eauto_km or 0 for t in tw))
        am = await aktueller_monat(w)
        print("2n M4 km", [t.eauto_km for t in tw], am.emob_km, am.emob_verbrauch_100km)
        assert summe == ha == 100.0, (summe, ha)
        if sprengsatz == "nur_mengen":
            assert am.emob_km is None and not any(q == "gespeichert" for q, *_r in nov), (am.emob_km, nov)
            return
        assert am.emob_km == summe and am.emob_verbrauch_100km is not None, (am.emob_km, am.emob_verbrauch_100km)
    if sprengsatz == "nur_mengen":
        assert not any(q == "gespeichert" for q, *_r in nov), nov
        return
    assert nov[:1] == [("gespeichert", round(ha, 1), "Summe der von eedc gespeicherten Werte dieses Monats")], (nov, ha)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "jeder_stand"])
async def test_m4_zaehlerstand_ist_keine_differenz(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Gaszähler (Stand, #377) auf «Keine» mit «bleiben»: kein Vorschlag «gespeichert» — die Differenz des Monats wäre der
    Verbrauch, nicht die Zahl, die das Feld trägt. Die Bedingung «die Sicht zeigt das Feld» ist hier immer erfüllt, damit nur die
    Regel des Feld-Lesers entscheidet, und die Mitschrift des Monatsend-Stands fehlt (sonst steht der Vorschlag «Zählerstand» und
    kein weiterer kommt dazu). Sprengsatz «jeder Stand» ⇒ Vorschlag «gespeichert» (die Differenz 5,0)."""
    import backend.api.routes.monatsabschluss.views as V
    import backend.services.kanal.feld_leser as FL

    async def _immer(_ctx, _key):
        return True

    async def _ohne_mitschrift(*_a, **_k):
        return {}
    monkeypatch.setattr(V, "_sicht_zeigt", _immer)
    monkeypatch.setattr(V, "lade_zaehler_ende", _ohne_mitschrift)    # ohne Vorschlag «Zählerstand» (Mitschrift fehlt)
    if sprengsatz == "jeder_stand":
        monkeypatch.setattr(FL, "_monatswert_ist_differenz", lambda _k: True)
    from sqlalchemy import text

    fid, key, _zeig, _soll = K.FELDARTEN["stand"]
    w = await K.welt(db, monkeypatch)
    await w.db.execute(text("update investitionen set parameter = :p where id = 9"),       # wie an der Kopie: Kategorie Zähler
                       {"p": json.dumps({"kategorie": "zaehler", "zaehler_einheit": "m³"})})
    await w.db.commit()
    r = await K.setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    await P.betrieb_bis(w, K.GRENZE, K.ENDE)
    P.UHR.stelle(K.JETZT)
    nov = await vorschlaege_mit_text(w, 2026, 11, 9, "zaehlerstand")
    print("2n M4 Gas", sprengsatz, nov)
    assert any(q == "gespeichert" for q, *_r in nov) is (sprengsatz == "jeder_stand"), nov


# ── 2. M7 (b) — Beschreibung nennt den ersten Tag ───────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_ersten_tag"])
async def test_m7b_beschreibung_nennt_den_ersten_tag(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox ohne Sensor-Vorschlag (HA liefert für den Monat nichts): im Oktober beginnen die gespeicherten Werte erst mit der
    ersten Kanalzeile (29.10. 23:00) — die Beschreibung nennt den Tag, an dem die Summe beginnt; im November (Kanal ab
    Monatsbeginn) nicht. Der Wert bleibt. Sprengsatz «ohne ersten Tag» (Stand 2m: ``gedeckt_von`` nicht gelesen) ⇒ Oktober ohne
    Tag."""
    J.ohne_ha_vorschlag(monkeypatch)
    if sprengsatz == "ohne_ersten_tag":
        import backend.services.kanal.feld_leser as FL

        roh = FL.kanal_monatszeitraeume

        async def _ohne_von(*a, **k):
            import dataclasses
            return {kk: dataclasses.replace(z, gedeckt_von=z.von) for kk, z in (await roh(*a, **k)).items()}
        monkeypatch.setattr(FL, "kanal_monatszeitraeume", _ohne_von)
    w = await K.welt(db, monkeypatch)
    okt = await vorschlaege_mit_text(w, 2026, 10, 2, "ladung_kwh")
    nov = await vorschlaege_mit_text(w, 2026, 11, 2, "ladung_kwh")
    soll = await J.kanal_summe(w, WB_KEY, 2026, 10)
    print("2n M7b", sprengsatz, okt[:1], nov[:1], soll)
    # Abschnitt 2p (P6 c): beginnt die Summe im Monat, heißt der Vorschlag «gespeichert_teil» (bis 2n: «gespeichert»)
    assert okt[0][:2] == ("gespeichert" if sprengsatz == "ohne_ersten_tag" else "gespeichert_teil", round(soll, 1)), okt
    assert nov[0][2] == "Summe der von eedc gespeicherten Werte dieses Monats", nov
    if sprengsatz == "ohne_ersten_tag":
        assert okt[0][2] == "Summe der von eedc gespeicherten Werte dieses Monats", okt
        return
    tag = K.KANAL_AB          # die erste gespeicherte Stunde [29.10. 23:00, 30.10. 00:00) gehört zum 29.10.
    assert okt[0][2] == f"Summe der von eedc gespeicherten Werte dieses Monats, ab {tag:%d.%m.}", (okt, tag)


# ── 3. M8 — das Diagnose-Paket zeigt die frühere Quelle ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "frueher_geschwaerzt"])
async def test_m8_paket_zeigt_die_fruehere_quelle(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Die Zeile «Keine» trägt ``vorher`` = eingefroren mit ``frueher`` = {art ha, entity_id}: das Register des Pakets lässt die
    frühere Quelle stehen; ein Schlüsselwort darunter (``token``) bleibt geschwärzt. Sprengsatz «frueher geschwärzt»
    (Register Stand 2m) ⇒ Marke ``⟨ersetzt:dict:2⟩``."""
    import dataclasses

    from sqlalchemy import select

    from backend.models.zuordnung_wechsel import ZuordnungWechsel
    from backend.services.diagnose_paket import register as R
    from backend.services.diagnose_paket.bereinigung import filtere_json

    spalte = R.REGISTER["zuordnung_wechsel"].spalten["vorher"]
    if sprengsatz == "frueher_geschwaerzt":
        spalte = dataclasses.replace(spalte, oberschluessel=spalte.oberschluessel - {"frueher"})
    w = await K.welt(db, monkeypatch)
    fid, key, _zeig, _soll = K.FELDARTEN["wallbox"]
    assert (await K.setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})).get("gespeichert") is True
    row = (await w.db.execute(select(ZuordnungWechsel).where(ZuordnungWechsel.sensor_key == key))).scalars().first()
    vorher = dict(row.vorher)
    await w.db.rollback()
    aus = filtere_json(spalte, json.dumps(vorher))
    aus = json.loads(aus) if isinstance(aus, str) else aus
    mit_token = filtere_json(spalte, json.dumps({**vorher, "frueher": {**vorher["frueher"], "token": "geheim"}}))
    mit_token = json.loads(mit_token) if isinstance(mit_token, str) else mit_token
    print("2n M8", sprengsatz, vorher, aus, mit_token)
    if sprengsatz == "frueher_geschwaerzt":
        assert isinstance(aus["frueher"], str) and "ersetzt" in aus["frueher"], aus
        return
    assert aus == vorher and aus["frueher"] == {"art": "ha", "entity_id": K.WB}, aus
    assert mit_token["frueher"]["token"] != "geheim" and mit_token["frueher"]["entity_id"] == K.WB, mit_token


# ── 4. H36 = a — Herbstnacht, Wechsel in der ersten 02:xx-Stunde ───────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", ["gebaut", "grenze_minus_eine_stunde"])
async def test_h36_herbstnacht_erste_stunde(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wechsel 25.10. 02:20 (Berlin: erste, Sommerzeit-02:xx-Stunde): die Wallbox zählt bis 02:00 Sommerzeit (2,64 = HA), das
    E-Auto ab dort — 23 Stunden, 34,5; zusammen alle 25 Stunden. Die Zeile «Keine» trägt ``zaehlt_bis`` (die Grenze 03:00
    Winterzeit liegt zwei Stunden danach). In UTC/Auckland ein gewöhnlicher Tag: Wallbox 2,64, E-Auto 33,0, kein Vermerk.
    Sprengsatz «Grenze − 1 h» (Stand 2m: E-Auto ab ``ab_ts`` − 1 h) ⇒ Berlin E-Auto 33,0 (die Stunde des Wechsels zählt nirgends)."""
    import backend.services.snapshot.feld_bis_grenze as G
    from backend.services.zuordnung_wechsel.keine import ZAEHLT_BIS

    if sprengsatz == "grenze_minus_eine_stunde":
        monkeypatch.setattr(G, "eauto_spannen", G.null_spannen)
    wechsel = datetime(2026, 10, 25, 2, 20)
    w = await L.welt(db, monkeypatch, datetime(2026, 10, 21), wechsel)
    p = await K.pruefen(w, WB_FID, {"quelle": "keine"})
    await L.keine(w, datetime(2026, 10, 27, 3), datetime(2026, 10, 27, 3, 20))
    d = wechsel.date()
    wb = (await K.sicht(w, "wallbox_2", [d]))[d]
    ea = (await K.sicht(w, "eauto_5", [d]))[d]
    st = [x for x in await L.stunden(w, d) if x is not None]
    zeile = [z for z in await _keine_zeilen(w) if z]
    n_tag = L._stunden_des_tags(d, 0, 2 ** 40)
    ha_wb = w.ha_summe(K.WB, datetime.combine(d, datetime.min.time()), datetime.fromisoformat(p["werte_bis"]))
    print("2n H36", sprengsatz, n_tag, p["werte_bis"], wb, ea, st, zeile)
    assert wb == P.r3(ha_wb) == 2.64 and p["werte_bis"] == "2026-10-25T02:00:00", (wb, ha_wb, p)
    if n_tag == 25:
        assert zeile and zeile[0].get(ZAEHLT_BIS) == P.ep(datetime(2026, 10, 25, 2)), zeile
        if sprengsatz == "grenze_minus_eine_stunde":
            assert ea == 33.0, ea
            return
        assert ea == 34.5 and P.r3(sum(st)) == P.r3(wb + ea) and st[-1] == 1.5, (ea, st)
        return
    assert not any(ZAEHLT_BIS in z for z in zeile), zeile
    assert ea == 33.0 and P.r3(sum(st)) == P.r3(wb + ea), (ea, st)


async def _keine_zeilen(w) -> list:
    from sqlalchemy import select

    from backend.models.zuordnung_wechsel import ZuordnungWechsel

    rows = (await w.db.execute(select(ZuordnungWechsel).where(ZuordnungWechsel.sensor_key == WB_KEY))).scalars().all()
    out = [r.nachher for r in rows if (r.nachher or {}).get("art") == "keine"]
    await w.db.rollback()
    return out



@pytest.mark.parametrize("sprengsatz", ["gebaut", "ruecksprung_zaehlt"])
async def test_m4_ruecksprung_im_monat_keine_aussage(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Ladevorgänge eines Zählers, der zum Monatsbeginn zurückspringt («Ladevorgänge im Monat»; Nachbau: 18 → 0 am 01.11.): im
    November steht ein Rücksprung in den gespeicherten Ständen — der Feld-Leser antwortet nicht (keine erfundene Summe), der
    Vorschlag «gespeichert» fehlt. Ohne Rücksprung (Oktober der Welt) antwortet er. Sprengsatz «Rücksprung zählt» (die
    Rücksprung-Bedingung ausgebaut) ⇒ eine negative Summe."""
    from sqlalchemy import text

    import backend.services.kanal.feld_leser as FL

    if sprengsatz == "ruecksprung_zaehlt":
        echt = all

        def _immer_wahr(it):
            liste = list(it)
            return echt(liste) if not liste or not isinstance(liste[0], bool) else True
        monkeypatch.setattr(FL, "all", _immer_wahr, raising=False)
    fid, key, inv, sensor, rate = STAND["ladevorgaenge"]
    w = await welt_stand(db, monkeypatch)
    # Rücksprung: ab der Stunde 01.11. 00:00 zählt der Zähler neu ab 0 (Stände ab dort um den Stand davor gesenkt).
    kid = (await w.db.execute(text("select id from kanal where anlage_id = :a and key = :k"), {"a": w.a.id, "k": key})).scalar()
    stand = (await w.db.execute(text("select state from kanal_statistik where kanal_id = :k and start_ts = :t"),
                                {"k": kid, "t": P.ep(datetime(2026, 10, 31, 23))})).scalar()
    await w.db.execute(text("update kanal_statistik set state = state - :s where kanal_id = :k and start_ts >= :t"),
                       {"s": stand, "k": kid, "t": P.ep(datetime(2026, 11, 1))})
    await w.db.commit()
    P.frisch(w)
    nov = await FL.kanal_monatszeitraeume(w.db, w.a.id, [key], datetime(2026, 11, 1), datetime(2026, 11, 2))
    okt = await FL.kanal_monatszeitraeume(w.db, w.a.id, [key], datetime(2026, 10, 30), datetime(2026, 10, 31))
    await w.db.rollback()
    print("2n M4 Rücksprung", sprengsatz, stand, nov, okt)
    assert okt.get(key) is not None and okt[key].delta == P.r3(24 * rate), okt
    if sprengsatz == "ruecksprung_zaehlt":
        assert nov.get(key) is not None and nov[key].delta < 0, nov
        return
    assert key not in nov, nov
