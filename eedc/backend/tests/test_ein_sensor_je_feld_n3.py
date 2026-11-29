"""Nachtrag N3 «Ein Sensor je Feld» — Funde R4–R7 und die Texte (Punkt 9) der sechsten Nachmessung (Auftrag
``auftrag-bau-ein-sensor-je-feld-2026-11-24.md``, Block «Nach der sechsten Nachmessung»).

Je Punkt eine Probe, die mit der Regel fällt (Sprengsatz), lauffähig in Berlin, UTC und Auckland:

* R4 — Naht ohne Voraussetzung: der alte Tag gibt nach einem Kanal-Tag ab, was er für die Stunde Vortag 23–24 selbst trägt
  (Slot 0 seiner Stundenzeilen), nie mehr als seinen Tageswert, nie unter 0, kein Vorzeichen-Dreh; ohne eigene Stunde bleibt
  sein Tageswert (Funktion und Route, Tageszeile aus anderer Quelle).
* R5 — ``/stunden`` am alten Tag mit Geräte-Gruppe aus dem Kanal trägt die Randstunde wie ``/tage`` (Σ 29.–31.10. = 44,1).
* R6 — ein Tag, den der Lauf nicht bilden kann, steht mit Grund im Lauf-Zustand; die Protokoll-Zeile zählt nur gebildete Tage.
* R7 — «Werte eines Felds vor einem Zeitpunkt verwerfen» an einem alten Tag lässt den Folgetag nicht leer, wenn der Kanal
  des Felds vor dem Zeitpunkt keine Stunde trägt (Folgetag = Home Assistant: 21,6 / 19,2 / 14,4).
* Punkt 9 — Wortlaut «gespeicherte Stundenwerte», Ordner ``sicherung-sensoruebernahme``, H66.

Schwesterdateien: ``test_teil2u_netzstrom_ueber_speicher.py`` (N3 R1–R3), ``test_ein_sensor_je_feld_2t.py`` (Naht 2t-N),
``test_ein_sensor_je_feld_keine.py`` (Testwelt), ``test_ein_sensor_je_feld_2j.py`` (Werkbank «vor einem Zeitpunkt»).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text

import backend.tests.test_ein_sensor_je_feld_2i as I
import backend.tests.test_ein_sensor_je_feld_2j as J
import backend.tests.test_ein_sensor_je_feld_keine as K
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.services.kanal import tagesnaht as TN
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

D29, D30, D31, N01 = date(2026, 10, 29), date(2026, 10, 30), date(2026, 10, 31), date(2026, 11, 1)


def _alt_ohne_eigene_stunde(w, v, verbraucher, netto=False):
    """Sprengsatz: die Regel vor N3 — die Kanal-Stunde abziehen, Betrag mit ``copysign`` (Vorzeichen-Dreh möglich)."""
    import math

    if verbraucher:
        return round(math.copysign(abs(w) - abs(v), w if w else 1.0), 2)
    return round(w - v, 2)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "kanal_stunde"])
def test_r4_naht_funktion(monkeypatch, sprengsatz):
    """Die vier Zeilen der Nachmessung: Wallbox 0,0 bleibt 0,0 (ohne eigene Stunde unverändert), Wallbox 3,0 mit eigener
    Stunde 11,0 ⇒ 0,0 (nie mehr als der Tageswert), Wärmepumpe −4,0 mit eigener Stunde −6,0 ⇒ 0,0, PV 1,2 mit eigener
    Stunde 2,0 ⇒ 0,0 (nie unter 0). Sprengsatz «kanal_stunde»: die Formel vor N3 ⇒ 8,0 / −2,0 / −0,8."""
    if sprengsatz != "gebaut":
        monkeypatch.setattr(TN, "_ohne_eigene_stunde", _alt_ohne_eigene_stunde)

    def naht(felder):
        return TN.Naht(datum=N01, anfang=True, anfang_eigen=TN.Randstunde({}, felder), tz_rueckwaerts=True)

    erg = [TN.mische_komponenten({"wallbox_2": 3.0}, naht({"wallbox_kw": 11.0}))["wallbox_2"],
           TN.mische_komponenten({"waermepumpe_4": -4.0}, naht({"waermepumpe_kw": 6.0}))["waermepumpe_4"],
           TN.mische_komponenten({"pv_1": 1.2}, naht({"pv_kw": 2.0}))["pv_1"],
           TN.mische_komponenten({"wallbox_2": 0.0}, naht({}))["wallbox_2"]]
    assert erg == ([0.0, 0.0, 0.0, 0.0] if sprengsatz == "gebaut" else [8.0, -2.0, -0.8, 0.0])
    # Das Stundenfeld seiner Art gilt nur, wenn der Schlüssel der einzige seiner Art ist (PV mit zwei Modulen: nicht).
    eigen = TN.Randstunde({}, {"pv_kw": 0.6, "wallbox_kw": 1.32})
    assert TN._eigene_stunde("wallbox_2", {"wallbox_2": 31.68, "pv_1": 1.0}, eigen) == 1.32
    assert TN._eigene_stunde("pv_1", {"pv_1": 14.4, "pv_3": 48.0}, eigen) is None
    # Trägt die eigene Stunde ihrer Art dieselbe Summe wie die Kanal-Stunde (2,0 = 0,6 + 1,4), gilt die Aufteilung des
    # Kanals je Gerät; weicht sie ab (Tageszeile aus anderer Quelle), nicht.
    kanal = TN.Randstunde({"pv_1": 0.6, "pv_3": 1.4}, {})
    gleich = TN.Randstunde({}, {"pv_kw": 2.0})
    assert TN._eigene_stunde("pv_3", {"pv_1": 14.4, "pv_3": 33.6}, gleich, kanal) == 1.4
    assert TN._eigene_stunde("pv_3", {"pv_1": 14.4, "pv_3": 33.6}, TN.Randstunde({}, {"pv_kw": 1.2}), kanal) is None


async def _anfang(w):
    """Lage «anfang» der Nachmessung 6: 31.10. Kanal-Tag, 01.11. Bestandstag danach (Kanal ab 01.11. gelöscht)."""
    from backend.services.kanal import merken

    await P.betrieb_bis(w, K.GRENZE, K.ENDE)
    P.UHR.stelle(K.JETZT)
    await w.db.execute(text("delete from kanal_statistik where start_ts >= :t and kanal_id in (select id from kanal where "
                            "anlage_id=:a)"), {"t": P.ep(datetime(2026, 11, 1)), "a": w.a.id})
    await w.db.commit()
    merken.invalidiere(w.a.id)
    P.frisch(w)
    await P.aggregiere(w, K.JETZT, N01)
    P.UHR.stelle(K.JETZT)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "kanal_stunde"])
async def test_r4_naht_route_tageszeile_aus_anderer_quelle(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Über die Route ``/tage``: am Bestandstag 01.11. nach dem Kanal-Tag 31.10. gibt die Tageszeile ihre eigene Stunde
    31.10. 23–24 ab (Netzbezug 21,6 → 20,7 = Home Assistant). Trägt die Tageszeile die Wallbox aus einer anderen Quelle
    (0,0), bleibt sie 0,0 — kein Vorzeichen-Dreh. Sprengsatz «kanal_stunde» ⇒ 1,32."""
    if sprengsatz != "gebaut":
        monkeypatch.setattr(TN, "_ohne_eigene_stunde", _alt_ohne_eigene_stunde)
    w = await K.welt(db, monkeypatch)
    await _anfang(w)
    netz = (await K.sicht(w, "netzbezug", [D31, N01]))[N01]
    await w.db.execute(text("update tages_zusammenfassung set komponenten_kwh = json_set(komponenten_kwh, '$.wallbox_2', 0.0) "
                            "where anlage_id=:a and datum=:d"), {"a": w.a.id, "d": N01.isoformat()})
    await w.db.commit()
    wb = (await K.sicht(w, "wallbox_2", [D31, N01]))[N01]
    print("N3 R4", sprengsatz, netz, wb)
    assert netz == 20.7 and wb == (0.0 if sprengsatz == "gebaut" else 1.32)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_randstunde"])
async def test_r5_stunden_am_alten_tag_mit_geraete_gruppe(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """30.10. der Testwelt (Bilanz Bestand, Wallbox aus dem Kanal, 31.10. Kanal-Tag): ``/stunden`` trägt in Stunde 23 die
    Randstunde 30.10. 23–24, die ``/tage`` dem 30.10. zuzählt — Σ ``/stunden`` 29.–31.10. = Σ ``/tage`` = 44,1 (Home
    Assistant über 49 Stunden). Sprengsatz «ohne_randstunde» ⇒ 43,2."""
    from backend.api.routes.energie_profil.serien import get_stundenwerte
    from backend.services.kanal import merken

    if sprengsatz != "gebaut":
        monkeypatch.setattr(TN, "mit_randstunde_23", lambda d, z, n, e: z)
    w = await K.welt(db, monkeypatch)
    kid = "(select id from kanal where anlage_id = :a and key = 'basis:netzbezug')"
    await w.db.execute(text(f"delete from kanal_statistik where start_ts < :t and kanal_id = {kid}"),
                       {"t": P.ep(datetime(2026, 10, 30, 22)), "a": w.a.id})
    await w.db.execute(text(f"update kanal_nachfuellung set ergebnis = json_set(coalesce(ergebnis, '{{}}'), '$.grund', "
                            f"'probe') where kanal_id = {kid}"), {"a": w.a.id})
    await w.db.commit()
    merken.invalidiere(w.a.id)
    await P.aggregiere(w, K.WECHSEL, D30)
    P.UHR.stelle(K.WECHSEL)
    tage = (await K.sicht(w, "netzbezug", [D29, D30, D31]))
    summe = 0.0
    je_tag = {}
    for d in (D29, D30, D31):
        P.frisch(w)
        merken.invalidiere(w.a.id)
        r = await get_stundenwerte(w.a.id, d, w.db)
        await w.db.rollback()
        je_tag[d] = round(sum(z.netzbezug_kw or 0.0 for z in r.stunden), 3)
        summe += je_tag[d]
    print("N3 R5", sprengsatz, tage, je_tag)
    assert round(sum(v or 0.0 for v in tage.values()), 3) == 44.1
    assert round(summe, 3) == (44.1 if sprengsatz == "gebaut" else 43.2)
    assert je_tag[D30] == (21.6 if sprengsatz == "gebaut" else 20.7)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "still"])
async def test_r6_nicht_gebildeter_tag_steht_mit_grund_im_lauf(monkeypatch, sprengsatz):
    """R6: gibt ``_reparatur_aggregat`` für einen Tag nichts zurück, wirft ``_ein_tag`` mit Grund (der Lauf schreibt ihn unter
    ``fehler``); die Protokoll-Zeile nach dem Lauf zählt nur gebildete Tage. Sprengsatz «still»: der Tag gilt als gebildet."""
    import backend.services.activity_service as A
    import backend.services.repair_orchestrator as RO
    from backend.services.kanal import umgelegte_tage as UT
    from backend.services.zuordnung_wechsel import korrektur_lauf as KL

    class _Sitzung:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def execute(self, *_a, **_k):
            class _R:
                def scalar_one_or_none(self):
                    return object()
            return _R()

        async def flush(self):
            pass

        async def commit(self):
            pass

    async def _nichts(anlage, tag, db):
        return (None if sprengsatz == "gebaut" else object()), "unveraendert:keine_daten"

    async def _nichts_ohne_impl():
        return None, "unveraendert:keine_daten"

    def _nichts_ohne():
        return _nichts_ohne_impl()

    async def _tag_vorher(db, a, t):
        return None, {}

    async def _wetter(*_a, **_k):
        return 0

    async def _kein_kanal_tag(*_a, **_k):     # Nachtrag N4: kein umgelegter Kanal-Tag ⇒ auch nichts aus dem Gespeicherten
        return None

    from backend.services.kanal import umgelegte_tage_bilden as UB
    monkeypatch.setattr(UB, "bilden", _kein_kanal_tag)
    monkeypatch.setattr(RO, "_reparatur_aggregat", _nichts)
    monkeypatch.setattr(KL, "_tag_vorher", _tag_vorher)
    monkeypatch.setattr(KL, "_wetter_und_preis_wie_vorher", _wetter)
    if sprengsatz == "gebaut":
        with pytest.raises(KL.LaufTagNichtGebildet, match="keine_daten"):
            await KL._ein_tag(lambda: _Sitzung(), 6, date(2026, 11, 17), streng=True)
    else:
        assert await KL._ein_tag(lambda: _Sitzung(), 6, date(2026, 11, 17), streng=True) == 0
    # Der Einzug (nicht streng) behält seine Regel «der Tag bleibt».
    monkeypatch.setattr(RO, "_reparatur_aggregat", lambda *_a: _nichts_ohne())
    assert await KL._ein_tag(lambda: _Sitzung(), 6, date(2026, 11, 17)) == 0
    zeilen = []

    async def _log(**k):
        zeilen.append(k)
    monkeypatch.setattr(A, "log_activity", _log)
    await UT.protokoll(None, 6, {"tage": ["2026-11-17", "2026-11-23"], "fehler": [{"tag": "2026-11-17", "grund": "x"}]})
    assert zeilen[0]["aktion"] == "1 Tage neu gebildet" and "nicht gebildet: 17.11.2026" in zeilen[0]["details"]


@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_folgetage"])
@pytest.mark.parametrize("art", ["netzbezug", "waermepumpe", "pv_unter_mehreren"])
async def test_r7_verwerfen_vor_zeitpunkt_folgetag(db, monkeypatch, stehende_uhr, art, sprengsatz):  # noqa: F811
    """R7: Zeitpunkt 28.10. 05:00 an einem Feld auf «Keine» mit «bleiben»; der Kanal trägt vor dem Zeitpunkt keine Stunde
    (er beginnt 29.10.). Der Folgetag 29.10. zeigt danach, was Home Assistant führt (21,6 / 19,2 / 14,4), nicht «—».
    Sprengsatz «ohne_folgetage»: der Lauf bildet nur den Tag des Zeitpunkts ⇒ 29.10. «—»."""
    import backend.services.feld_loeschen as FL

    if sprengsatz != "gebaut":
        async def _keine(*_a, **_k):
            return set()
        monkeypatch.setattr(FL, "_folgetage_ohne_anker", _keine)
    fid, key, zeig, soll = K.FELDARTEN[art]
    w = await K.welt(db, monkeypatch)
    await I.keine_bis_ende(w, fid)
    r = await J.werkbank_loeschen(w, key, "2026-10-28T05:00")
    P.UHR.stelle(K.JETZT)
    nach = await K.sicht(w, zeig, [D29 - timedelta(days=1), D29, D30])
    print("N3 R7", art, sprengsatz, nach, str(r)[:160])
    assert nach[D29] == (soll if sprengsatz == "gebaut" else None)
    assert nach[D30] == soll


def test_texte_n3():
    """Punkt 9: kein «Spiegel»/«Kanal-Deckung» im Befund ``tage_ohne_kanal_deckung`` und in der Werkbank; der Ordner der
    Sicherung heißt ``sicherung-sensoruebernahme``; H66: «fällt … nicht unter 0 %»."""
    import inspect
    from pathlib import Path

    from backend.services.daten_checker import energieprofil as EP
    from backend.services.daten_checker.datenquelle import speicher as SP
    from backend.services.zuordnung_wechsel import einzug

    quelle = inspect.getsource(EP)
    satz = quelle[quelle.index('code="tage_ohne_kanal_deckung"'):][:1400]
    assert "Spiegel" not in satz and "Kanal-Deckung" not in satz and "gespeicherte Stundenwerte aus Home Assistant" in satz
    assert einzug.SICHERUNG_ORDNER == "sicherung-sensoruebernahme"
    assert "nicht unter 0 %" in inspect.getsource(SP) and "höchstens 0 %" not in inspect.getsource(SP)
    repair_ts = (Path(__file__).resolve().parents[2] / "frontend/src/api/repair.ts").read_text(encoding="utf-8")
    assert "HA-Spiegel" not in repair_ts and "„Behaltene Werte löschen“" in repair_ts


# ── Nachtrag N4, Punkt 1 (H69 = Weg (b)): ein umgelegter Kanal-Tag aus den gespeicherten Stundenwerten ───────────────────

D29, D30, D31 = date(2026, 10, 29), date(2026, 10, 30), date(2026, 10, 31)
#: Die Tage, die der Lauf «umgelegte Tage» in dieser Welt nennt (``test_ein_sensor_je_feld_2t.py`` H63).
N4_LAUFTAGE = {date(2026, 10, 26), D29, D30, D31}


async def _n4_zeilen(w) -> dict:
    """Tages- und Stundenzeilen der Anlage je Tag außerhalb der Lauftage (bis 01.11.) — Spalten ohne Schreibzeit."""
    out = {}
    for tab in ("tages_zusammenfassung", "tages_energie_profil"):
        rows = (await w.db.execute(text(f"select * from {tab} where anlage_id = :a and datum <= '2026-11-01'"),
                                   {"a": w.a.id})).mappings().all()
        for r in rows:
            d = date.fromisoformat(str(r["datum"])[:10])
            if d in N4_LAUFTAGE:
                continue
            out[(tab, d, r.get("stunde"))] = {k: v for k, v in r.items() if k not in ("id", "created_at", "updated_at")}
    await w.db.rollback()
    return out


@pytest.mark.parametrize("sprengsatz", ["gebaut", "schreibt_nicht", "nachbartag"])
async def test_n4_umgelegter_tag_aus_gespeicherten_stunden(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Die Welt der N2-Probe (H63): 30./31.10. sind Kanal-Tage (PV-Modul 1 je 14,4, Netzbezug je 21,6). Ein neues PV-Modul mit
    Anschaffung 01.09., dessen Kanal 31.10. 22:00 beginnt, legt sie um — nach dem Anlegen zeigt jedes Feld «—». Home Assistant
    hat für die Tage keine Werte (wie Lab Anl. 6: der Weg über Home Assistant endet mit ``keine_daten``); der Lauf bildet sie
    aus den gespeicherten Stundenwerten als Bestandstage (Rückwärts-Fenster): 31.10. zeigt dieselben Zahlen wie der Weg über
    Home Assistant (N2: 15,0 · 22,5 — 25 Stunden, H62). Das neue Modul zählt ab seinem ersten gespeicherten Stand
    (Anfangsstand 22:00): 31.10. = Stunde 23–24 aus der Naht = 0,5 (der Weg über Home Assistant zählt dort mit Anfangsstand 0:
    1,0). 30.10. beginnt sein Fenster mit der Stunde 29.10. 23–24, die eedc nicht gespeichert hat ⇒ nicht gebildet, mit Grund
    im Lauf. Kein anderer Tag ändert eine Zeile; das Protokoll nennt das Modul mit Namen. Sprengsatz «schreibt nicht» ⇒ «—»;
    «Nachbartag» (die Stunde 23–24 zusätzlich in Slot 0 des Folgetags, wie ein Kalendertag es täte) ⇒ eine Zeile eines anderen
    Tags ändert sich (die Probe nennt sie; «gebaut» verlangt: keine)."""
    import backend.services.repair_orchestrator as RO
    import backend.tests.test_ein_sensor_je_feld_2t as T
    from backend.services.kanal import umgelegte_tage as UT
    from backend.services.kanal import umgelegte_tage_bilden as UB

    async def _ohne_ha(anlage, tag, db):
        return None, "unveraendert:keine_daten"

    echt_anlegen = UT.lauf_anlegen

    async def _kein_lauf(*_a, **_k):
        return None
    monkeypatch.setattr(RO, "_reparatur_aggregat", _ohne_ha)
    if sprengsatz == "schreibt_nicht":
        monkeypatch.setattr(UB, "_stundenzeilen", lambda *_a, **_k: None)
        monkeypatch.setattr(UB, "_tageszeile", lambda *_a, **_k: None)
    elif sprengsatz == "nachbartag":
        echt_zeilen = UB._stundenzeilen

        def _auch_folgetag(db, anlage_id, tag, zeilen, slots, verloren):
            from backend.models.tages_energie_profil import TagesEnergieProfil
            echt_zeilen(db, anlage_id, tag, zeilen, slots, verloren)
            db.add(TagesEnergieProfil(anlage_id=anlage_id, datum=tag + timedelta(days=1), stunde=0, pv_kw=0.6,
                                      source_provenance={}))
        monkeypatch.setattr(UB, "_stundenzeilen", _auch_folgetag)
    w = await K.welt(db, monkeypatch)
    vorher = {z: await K.sicht(w, z, [D30, D31]) for z in ("pv_1", "netzbezug")}
    assert vorher == {"pv_1": {D30: 14.4, D31: 14.4}, "netzbezug": {D30: 21.6, D31: 21.6}}, vorher
    monkeypatch.setattr(UT, "lauf_anlegen", _kein_lauf)       # erst ohne Lauf: das Gerät ist angelegt, der Lauf fehlt
    await T._n2_neues_geraet(w, monkeypatch)
    P.UHR.stelle(K.WECHSEL + timedelta(hours=3))
    ohne = {z: await K.sicht(w, z, [D30, D31]) for z in ("pv_1", "netzbezug", "pv_5")}
    assert ohne == {z: {D30: None, D31: None} for z in ("pv_1", "netzbezug", "pv_5")}, ohne
    # Die Welt löscht die Kanalzeilen vor 29.10. 23:00 per SQL; ihre Nachfüll-Marken nennen die erste verbliebene Zeile den
    # Beginn der HA-Statistik (Anfangsstand 0), obwohl die Attrappe davor Zeilen führt. Die Marke sagt hier, was stimmt: Home
    # Assistant führt davor Zeilen (Grund) — die Stunde 29.10. 23–24 ist bei eedc nicht gespeichert.
    await w.db.execute(text("update kanal_nachfuellung set ergebnis = json_set(coalesce(ergebnis, '{}'), '$.grund', 'probe') "
                            "where kanal_id in (select id from kanal where anlage_id = :a)"), {"a": w.a.id})
    await w.db.commit()
    zeilen_vorher = await _n4_zeilen(w)
    monkeypatch.setattr(UT, "lauf_anlegen", echt_anlegen)
    P.frisch(w)
    assert await UT.lauf_anlegen(w.db, w.a.id) is not None
    await w.db.commit()
    await P.lauf_05(w, K.WECHSEL.replace(minute=0) + timedelta(hours=4))
    P.UHR.stelle(K.WECHSEL + timedelta(hours=5))
    ist = {z: await K.sicht(w, z, [D30, D31]) for z in ("pv_1", "netzbezug", "pv_5")}
    zeilen_nachher = await _n4_zeilen(w)
    laeufe = (await w.db.execute(text("select value from settings where key like 'korrektur_lauf:%'"))).scalars().all()
    prot = (await w.db.execute(text("select details from activity_log where aktion like '%Tage neu gebildet'"))).scalars().all()
    await w.db.rollback()
    anders = sorted({k[:2] for k in set(zeilen_vorher) | set(zeilen_nachher) if zeilen_vorher.get(k) != zeilen_nachher.get(k)})
    print("N4 Weg (b)", sprengsatz, ist, anders, [str(v)[:300] for v in laeufe], prot)
    if sprengsatz == "schreibt_nicht":
        assert ist["pv_1"] == {D30: None, D31: None} and ist["netzbezug"] == {D30: None, D31: None}, ist
        return
    # 31.10. wie der Weg über Home Assistant (N2); 30.10.: sein Rückwärts-Fenster beginnt mit der Stunde 29.10. 23–24, die eedc
    # nicht gespeichert hat ⇒ nicht gebildet, «—» mit Grund im Lauf (kein Schätzen).
    assert ist == {"pv_1": {D30: None, D31: 15.0}, "netzbezug": {D30: None, D31: 22.5}, "pv_5": {D30: None, D31: 0.5}}, ist
    if sprengsatz == "nachbartag":                              # der Sprengsatz zeigt: die Probe sieht die Zeile des Folgetags
        assert anders == [("tages_energie_profil", date(2026, 11, 1))], anders
        return
    assert not anders, anders
    assert '"gespeichert": [{"tag": "2026-10-31"' in laeufe[0] and '"tag": "2026-10-30", "grund": "LaufTagNichtGebildet' \
        in laeufe[0], laeufe
    assert any("PV neu" in (p or "") and "Kanal" not in (p or "") for p in prot), prot
