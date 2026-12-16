"""«Ein Sensor je Feld», Teil 2s — Proben mit Sprengsatz zu den Entscheiden des Masters vom 26.11.2026 (Auftrag
`auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Blöcke «Nach der fünften Nachmessung» und «Nach Teil 2r»).

* **Q1 — der Monat eines Wechsels auf «Keine» ist die Summe seiner Tage** (``kanal/geraete_leser._monat_aus_tagen``,
  ``_ohne_sensor``; ``energie_profil/monats_aus_tagen._monat_eines_wechsels``): geht ein E-Auto- oder Wallbox-Feld mitten im
  Monat auf «Keine», ist *Cockpit → Monat* (Ladung, PV + Netz) = Σ der Tage (``/tage``) = ``/monat``, *Cockpit → Jahr* trägt
  denselben Monat. Drei Lagen: E-Auto mitten im Monat, Wallbox misst weiter · Wallbox mitten im Monat, ein zweites Auto mit
  Zähler · E-Auto mit Zähler, Wallbox mitten im Monat (stimmte schon vorher).
* **H59 = B — gelöschte Zeit eines E-Auto-Felds** (``kanal/bilanz_adapter.geloeschte_eauto_felder``,
  ``kanal/bilanz_adapter.BewusstLeer.geloescht``, ``geraete_leser._Bedarf.ohne_aufteilung``): in der Zeit, in der ein Feld keine
  Werte hat, weil der Anwender sie gelöscht hat, zählt das E-Auto wie ohne dieses Feld — an Kanal-Tagen und am neu gebildeten
  Tag, nach «Keine» und vor der ersten Statistik-Stunde eines neuen Sensors; ohne PV/Netz-Aufteilung, wo der abgeleitete
  Anteil nicht geführt wird.
* **H60 = B — «andere Werte bleiben gleich»** in ``feld_loeschen_geteilt`` heißt gleich auf die gespeicherte Genauigkeit
  (``_gleich``), nicht die Drift-Schwelle.
* **H61 = A — die Werkbank-Form «Werte vor dem Sensorbeginn verwerfen» ohne behaltene Werte** legt für die Tage mit
  gemeinsamem Tageswert denselben Lauf an (``verwerfen_vor_quellbeginn._geteilt_lauf``).
* **Q5 — «Monate ab T1»**: liegt der erste eigene Wert des Felds in einem späteren Monat als T1, nennt die Prüf-Antwort die
  Monate ab T1.

Läufe in echter Zeit (Unix-Stunden), stehende Uhr; läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.
Schwesterdateien: test_ein_sensor_je_feld_2r.py, test_ein_sensor_je_feld_2q.py, test_ein_sensor_je_feld_abschnitt3.py.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_2q as Q
import backend.tests.test_ein_sensor_je_feld_2r as R
import backend.tests.welt_feld_keine as K
import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

STD = 3600
EA, EA2 = "sensor.ea", "sensor.ea2"
#: Stimmige Welt: Wallbox und E-Autos messen dieselbe Ladung (ein Auto 1,32/h; zwei Autos 0,8 + 0,52), × 1,0 … 1,4 je Stunde.
EINSP = "sensor.einsp"
RATE = {K.WB: 1.32, K.PV: 0.6, K.NB: 0.9, K.PVK: 2.0, EINSP: 0.2}


def _fid(i: int) -> str:
    return f"inv_energy_{i}_ladung_kwh"


def _ts(d: int, h: int = 0, mi: int = 0) -> int:
    return Q._ts(2026, 11, d, h, mi)


# ── Q1: der Monat eines Wechsels auf «Keine» ist die Summe seiner Tage ───────────────────────────────────────────────

async def _welt_q1(db, mp, start: int, autos: dict[int, tuple[str, float]]):
    """Wallbox 2 (``sensor.wb``), E-Autos mit eigenem Zähler (``autos``: Investition → (Entity, Rate)), Netzbezug."""
    from backend.models.investition import Investition

    import backend.tests.test_ein_sensor_je_feld_2k as ZK

    ZK._ganzes_nachfuellen(mp)
    v = start - 5 * STD
    raten = {**RATE, **{e: r for e, r in autos.values()}}
    serien = {e: (v, (lambda e_, r=r: round(r * Q._var(e_), 6))) for e, r in raten.items()}
    w = await P.mach_welt(db, mp, serien, {"wb": K.WB, "pv": K.PV, "pvk": K.PVK}, mqtt=False)
    a = await P.anlage(w)
    inv = a.sensor_mapping["investitionen"]
    for i, (e, _r) in autos.items():
        db.add(Investition(id=i, anlage_id=w.a.id, typ="e-auto", bezeichnung=f"Auto {i}", parameter={},
                           anschaffungsdatum=date(2024, 1, 1)))
        inv[str(i)] = {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": e}}}
    a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": K.NB}
    a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": EINSP}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    mp.setattr("backend.core.database.get_session", w.sitzungen)
    mp.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    return w


#: Lage → (Autos, {Investition: (Tag im November) des Wechsels auf «Keine» 10:20}). Die Welt läuft vom 28.10. bis 01.12. 03:00
#: (Welt der Nachmessung 5; ihr erster Tag liegt im Oktober); gelesen wird der abgeschlossene November.
LAGEN_Q1 = {
    "eauto_mitte_wallbox_misst": ({5: (EA, 1.32)}, {5: 5}),
    "zwei_autos_wallbox_mitte": ({5: (EA, 0.8), 6: (EA2, 0.52)}, {5: 5, 2: 10}),
    "eauto_misst_wallbox_mitte": ({5: (EA, 1.32)}, {2: 5}),
}


def _sprengsatz_q1(m, art: str) -> None:
    import backend.services.energie_profil.monats_aus_tagen as MT
    import backend.services.kanal.geraete_leser as GL
    import backend.services.snapshot.feld_bis_grenze as G

    if art == "monat_ohne_tage":                     # der Monat rechnet für sich (Stand 2r)
        async def _keiner(*_a, **_k):
            return None
        m.setattr(GL, "_monat_aus_tagen", _keiner)
    elif art == "auto_mit_messung":                  # H50 nur ganz nach der Grenze (Stand 2r) — auch die Ladeblöcke
        alt = G.ohne_sensor_im_zeitraum
        m.setattr(G, "ohne_sensor_im_zeitraum", lambda g, z, t, **_k: alt(g, z, t))
    elif art == "ladebloecke_messen":                # die Ladeblöcke der Autos gelten im Monat eines Wechsels (Stand 2r)
        async def _nein(*_a, **_k):
            return False
        m.setattr(MT, "_monat_eines_wechsels", _nein)


FAELLE_Q1 = [(lage, "gebaut") for lage in LAGEN_Q1] + [
    ("eauto_mitte_wallbox_misst", "auto_mit_messung"), ("eauto_mitte_wallbox_misst", "ladebloecke_messen"),
    ("zwei_autos_wallbox_mitte", "monat_ohne_tage"), ("eauto_misst_wallbox_mitte", "ladebloecke_messen")]


async def _cockpit(w, monat: int):
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    from backend.api.routes.cockpit.jahr import get_cockpit_jahr

    P.frisch(w)
    x = await get_aktueller_monat(w.a.id, 2026, monat, w.db)
    await w.db.rollback()
    P.frisch(w)
    cj = await get_cockpit_jahr(w.a.id, 2026, w.db)
    await w.db.rollback()
    cj = cj if isinstance(cj, dict) else cj.model_dump()
    jahr = next((m.get("emob_ladung_kwh") for m in cj["monate"] if m.get("monat") == monat), None)
    return x.emob_ladung_kwh, x.emob_ladung_pv_kwh, x.emob_ladung_netz_kwh, jahr


@pytest.mark.parametrize("lage, sprengsatz", FAELLE_Q1)
async def test_q1_monat_ist_summe_der_tage(db, monkeypatch, stehende_uhr, lage, sprengsatz):  # noqa: F811
    """*Cockpit → Monat* November = Σ der Tage der E-Mob-Komponenten = ``/monat``; PV + Netz = Ladung; *Cockpit → Jahr* trägt
    denselben Monat. Sprengsätze: «Monat ohne Tage» (der Monat rechnet für sich) ⇒ zwei Autos 449,28-Klasse (zu klein) ·
    «Auto mit Messung» (H50 nur ganz nach der Grenze) und «Ladeblöcke messen» ⇒ das Auto trägt nur seine Werte bis zum Wechsel
    (Ladeblöcke: in der Lage «E-Auto misst» eine Stunde weniger als die Tage)."""
    autos, keine = LAGEN_Q1[lage]
    if sprengsatz != "gebaut":
        _sprengsatz_q1(monkeypatch, sprengsatz)
    s, e = Q._ts(2026, 10, 28), Q._ts(2026, 12, 1, 3)
    w = await _welt_q1(db, monkeypatch, s, autos)
    await Q._fahre(w, s, e, sorted((_ts(d, 10, 20), _fid(i)) for i, d in keine.items()))
    P.UHR.ts = float(e + 1200)
    tage = [date(2026, 11, d) for d in range(1, 31)]
    keys = ["wallbox_2"] + [f"eauto_{i}" for i in autos]
    je = [await K.sicht(w, k, tage) for k in keys]
    summe = P.r3(sum(v or 0.0 for s_ in je for v in s_.values()))
    mon = await K.monat(w, 2026, 11)
    km = P.r3(sum(k["kwh"] or 0.0 for k in (mon.get("komponenten") or [])
                  if str(k.get("key", "")).startswith(("wallbox_", "eauto_"))))
    ladung, pv, netz, jahr = await _cockpit(w, 11)
    print("2s Q1", lage, sprengsatz, summe, km, ladung, pv, netz, jahr)
    assert summe > 0 and abs(km - summe) < 0.02, (km, summe)
    if sprengsatz != "gebaut":
        assert ladung is None or ladung < summe - 1.0 or (lage == "eauto_misst_wallbox_mitte" and ladung < summe - 0.5), \
            (ladung, summe)
        return
    assert ladung is not None and abs(ladung - summe) < 0.02, (ladung, summe)
    assert abs((pv or 0.0) + (netz or 0.0) - ladung) < 0.02, (pv, netz, ladung)
    assert jahr is not None and abs(jahr - ladung) < 0.02, (jahr, ladung)


def test_q1_regel_teilweise():
    """Die Regel rein: ``teilweise`` macht ein E-Auto-Feld schon im Monat seines Wechsels «ohne Sensor»; ohne bleibt es H50
    (nur ganz nach der Grenze); die Wallbox nie. ``schneidet_regel_null`` sieht keine leere Spanne."""
    from types import SimpleNamespace

    from backend.services.snapshot.feld_bis_grenze import ohne_sensor_im_zeitraum, schneidet_regel_null

    def zeile(ab: datetime, wid: int = 1, art: str = "keine"):
        return SimpleNamespace(id=wid, ab_ts=ab, aufgehoben_durch=None, vorher={"art": "eingefroren"}, nachher={"art": art})
    g = {"inv:5:ladung_kwh": [zeile(datetime(2026, 11, 5, 11))], "inv:2:ladung_kwh": [zeile(datetime(2026, 11, 5, 11))]}
    typen = {"5": "e-auto", "2": "wallbox"}
    nov, okt, dez = (Q._ts(2026, 11, 1), Q._ts(2026, 12, 1)), (Q._ts(2026, 10, 1), Q._ts(2026, 11, 1)), \
        (Q._ts(2026, 12, 1), Q._ts(2027, 1, 1))
    assert ohne_sensor_im_zeitraum(g, nov, typen) == frozenset()
    assert ohne_sensor_im_zeitraum(g, nov, typen, teilweise=True) == frozenset({"inv:5:ladung_kwh"})
    assert ohne_sensor_im_zeitraum(g, okt, typen, teilweise=True) == frozenset()
    assert ohne_sensor_im_zeitraum(g, dez, typen) == frozenset({"inv:5:ladung_kwh"})
    leer = [zeile(datetime(2026, 11, 5, 11)), SimpleNamespace(id=2, ab_ts=datetime(2026, 11, 5, 11), aufgehoben_durch=None,
                                                              vorher={"art": "ha"}, nachher={"art": "ha"})]
    assert not schneidet_regel_null(leer, *nov)
    km = {"inv:5:km_gefahren": [zeile(datetime(2026, 11, 5, 11))]}
    assert ohne_sensor_im_zeitraum(km, nov, typen, teilweise=True) == frozenset()     # Kilometer tragen bis zum Wechsel


# ── H59 = B: gelöschte Zeit eines E-Auto-Felds ───────────────────────────────────────────────────────────────────────

#: Klasse → (Felder {feld: (Entity, Rate)}, gelöschtes Feld, Soll in der gelöschten Zeit). Welt der 2r-Proben: 27./28.10.
#: Tageszeilen-Tage, ab 30.10. Kanal-Tage, Löschen am 01.11. 10:20.
KLASSEN_H59 = {
    "netz_neben_gesamt": ({"ladung_kwh": ("sensor.x_g", 1.1), "ladung_netz_kwh": ("sensor.x_n", 0.6)}, "ladung_netz_kwh",
                          26.4),
    "gesamt_neben_fahrverbrauch": ({"ladung_kwh": ("sensor.x_g", 1.1), "verbrauch_kwh": ("sensor.x_v", 0.9)}, "ladung_kwh",
                                   21.6),
}
#: Parameter des Geräts je Klasse. «netz_neben_gesamt» ist ein Dienstwagen: seit E-14 (Stufe 1, dddeda4e8) nimmt die Route an
#: «Heim: PV/Netz» des privaten E-Autos nur noch «Keine» an — den Schritt «Heim: Netz auf einen neuen Sensor» gibt es dort
#: nicht mehr; der Dienstwagen behält die Felder (E-6), und dort gilt H59 weiter (Entscheid Master 16.12.2026).
PARAMS_H59 = {"netz_neben_gesamt": {"ist_dienstlich": True}}
TAGE_H59 = [R.D27, K.D28, K.D30, K.D31]


def _sprengsatz_h59(m, art: str) -> None:
    import backend.services.kanal.bilanz_adapter as BA
    import backend.services.kanal.geraete_leser as GL

    if art == "auswahl_wie_heute":                   # die Auswahl nimmt ein Feld auch in seiner gelöschten Zeit (Stand 2r)
        async def _keine(*_a, **_k):
            return frozenset()
        m.setattr(BA, "geloeschte_eauto_felder", _keine)
    elif art == "aufteilung_verlangt":               # der abgeleitete Anteil wird auch in der gelöschten Zeit verlangt
        m.setattr(GL, "_mit_geloeschtem_feld", lambda *_a, **_k: frozenset())


async def _neuer_sensor(w) -> None:
    """Ein neuer HA-Sensor mit Statistik ab der Stunde des Wechsels (0,6/h)."""
    from backend.tests import ha_lts_helfer as H

    w.serien["sensor.x_neu"] = (P.ep(K.WECHSEL.replace(minute=0)), lambda _e: 0.6)
    w.mids["sensor.x_neu"] = H.sensor(w.svc, "sensor.x_neu", "kWh", has_sum=True)
    w.ha_bis(P.ep(K.WECHSEL.replace(minute=0)) - P.STUNDE)


FAELLE_H59 = [(k, n, "gebaut") for k in KLASSEN_H59 for n in ("keine", "ha")] + [
    ("netz_neben_gesamt", "keine", "aufteilung_verlangt"), ("netz_neben_gesamt", "ha", "auswahl_wie_heute"),
    ("gesamt_neben_fahrverbrauch", "ha", "auswahl_wie_heute")]


@pytest.mark.parametrize("klasse, nach, sprengsatz", FAELLE_H59)
async def test_h59_geloeschte_zeit_zaehlt_wie_ohne_feld(db, monkeypatch, stehende_uhr, klasse, nach, sprengsatz):  # noqa: F811
    """«Daten vor der Änderung löschen» an einem E-Auto-Feld («Keine» bzw. ein neuer HA-Sensor): danach zeigen die
    Tageszeilen-Tage (neu gebildet) und die Kanal-Tage der gelöschten Zeit, was das Gerät ohne dieses Feld misst («Heim: Netz»
    gelöscht ⇒ Ladung gesamt 26,4; «Ladung gesamt» gelöscht ⇒ Fahrverbrauch 21,6). Sprengsätze: «Auswahl wie heute» ⇒ «—» am
    neu gebildeten Tag und an Kanal-Tagen; «Aufteilung verlangt» ⇒ die E-Mob-Gruppe der Kanal-Tage fällt auf den Bestand."""
    felder, fa, soll = KLASSEN_H59[klasse]
    monkeypatch.setitem(R.KLASSEN, "h59_" + klasse,
                        ("e-auto", PARAMS_H59.get(klasse, {}), felder, fa, "eauto_7", None, soll))
    if sprengsatz != "gebaut":
        _sprengsatz_h59(monkeypatch, sprengsatz)
    w = await R.welt(db, monkeypatch, "h59_" + klasse)
    if nach == "ha":
        await _neuer_sensor(w)
    body = {"quelle": "keine", "grund": "loeschen"} if nach == "keine" else {"quelle": "ha_app", "entity_id": "sensor.x_neu",
                                                                              "grund": "loeschen"}
    r = await K.setzen(w, f"inv_energy_7_{fa}", body)
    assert r.get("gespeichert") is True, r
    P.UHR.stelle(K.WECHSEL.replace(hour=K.WECHSEL.hour + 1))
    nach_s = await K.sicht(w, "eauto_7", TAGE_H59)
    print("2s H59", klasse, nach, sprengsatz, nach_s)
    if sprengsatz == "aufteilung_verlangt":
        # Seit N9 P1 (``feld_loeschen.tage_neu``) bildet der Lauf nach dem Löschen auch diese Kanal-Tage neu; ihre Tageszeile
        # trägt dann ``eauto_7`` 26,4, und die Sicht zeigt im Bestand dieselbe Zahl. Der Sprengsatz nimmt deshalb nicht die Zahl
        # weg, sondern die Kanal-Wahl: die E-Mob-Gruppe fällt auf den Bestand (Entscheid Master H-N10-3, 28.11.2026).
        wahl = await _emob_wahl(w, (K.D30, K.D31))
        assert all(q == "bestand" and "kein_kanal" in g.values() for q, g in wahl.values()), wahl
        return
    if sprengsatz != "gebaut":
        assert any(v is None for v in nach_s.values()), nach_s
        return
    assert nach_s == {d: soll for d in TAGE_H59}, nach_s
    assert all(q == "kanal" for q, _g in (await _emob_wahl(w, (K.D30, K.D31))).values())


async def _emob_wahl(w, tage) -> dict:
    """Die Wahl der E-Mob-Gruppe je Tag (``kanal_stundentag``): ``{tag: (Quelle, Gründe)}``."""
    from backend.services.kanal import merken
    from backend.services.kanal.stunden_leser import GRUPPE_EMOB, kanal_stundentag

    merken.invalidiere(w.a.id)
    out = {}
    for d in tage:
        x = (await kanal_stundentag(w.db, w.a.id, d)).wahlen.get(GRUPPE_EMOB)
        out[d] = (None, {}) if x is None else (x.quelle, dict(x.gruende or {}))
    await w.db.rollback()
    return out


# ── H60 = B: gleich auf die gespeicherte Genauigkeit ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("a, b, gleich", [
    (1.23, 1.23, True), (1.2, 1.21, False), (5.0, 5.004, False), (21.6, 21.6000000000001, True), (0.0, 0.0, True),
    (None, None, True), (None, 0.0, False), (14.4, 15.9, False), (100.0, 101.9, False), (-4.8, -4.8, True),
])
def test_h60_gleich_auf_die_gespeicherte_genauigkeit(a, b, gleich):
    """Gleich auf die feinere gespeicherte Stelle der beiden Werte (höchstens sechs): 1,2 gegen 1,21 und 100 gegen 101,9 sind
    verschieden — die Drift-Schwelle (2 kWh und 5 %) nähme beide als gleich (Sprengsatz in der Parametrierung)."""
    from backend.services.daten_checker.datenquelle.quellen import DRIFT_SCHWELLE_ANTEIL, DRIFT_SCHWELLE_KWH
    from backend.services.feld_loeschen_geteilt import _gleich

    assert _gleich(a, b) is gleich
    if a is not None and b is not None and not gleich:
        d, g = abs(a - b), max(abs(a), abs(b))
        drift_gleich = not (d >= DRIFT_SCHWELLE_KWH and d >= DRIFT_SCHWELLE_ANTEIL * g)
        if (a, b) in ((1.2, 1.21), (100.0, 101.9), (5.0, 5.004), (14.4, 15.9)):
            assert drift_gleich, (a, b)              # die Drift-Schwelle hätte den Tag übernommen


# ── H61 = A: die Werkbank-Form ohne behaltene Werte legt denselben Lauf an ───────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_lauf"])
async def test_h61_werkbank_ohne_behaltene_werte_bildet_geteilte_tage(db, monkeypatch, sprengsatz):
    """Werkbank «Werte vor dem Sensorbeginn verwerfen» am Speicher-Feld «Ladung» (zwei Quellen, keine Zeile): die Vorschau
    sagt, dass eedc die Tage mit dem gemeinsamen Tageswert neu bildet; die Ausführung legt den Lauf an (``geteilt`` = die Tage
    vor dem Zeitpunkt mit dem gemeinsamen Eintrag, wie jeder Lösch-Weg — auch im Monat mit Abschluss), und der Lauf zählt jeden
    dieser Tage in seinem Ergebnis. Sprengsatz «ohne Lauf» (Stand 2r)
    ⇒ kein Lauf."""
    import asyncio

    import backend.services.verwerfen_vor_quellbeginn as vq
    import backend.tests.test_werkbank_verwerfen_vor_quellbeginn as WB
    from backend.services.repair_orchestrator import execute, plan
    from backend.services.zuordnung_wechsel import korrektur_lauf

    monkeypatch.setattr("backend.services.zuordnung_wechsel.korrektur.ha_eingerichtet", lambda: False)
    if sprengsatz == "ohne_lauf":
        async def _keiner(*_a, **_k):
            return None
        monkeypatch.setattr(vq, "_geteilt_lauf", _keiner)
    WB._reset_state_for_tests()
    ids = await WB._saat(db)
    p = await plan(WB._req(ids["aid"], f"inv:{ids['sp']}:ladung_kwh"), db)
    assert any("eedc bildet diese Tage danach im Hintergrund neu" in x for x in p.warnings), p.warnings
    assert not any("bleiben stehen, wie sie sind" in x for x in p.warnings), p.warnings
    r = await execute(p.plan_id, db)
    lauf = r.operation_summary.get("lauf")
    print("2s H61", sprengsatz, r.operation_summary)
    if sprengsatz == "ohne_lauf":
        assert lauf is None, r.operation_summary
        return
    assert lauf, r.operation_summary
    aufgabe = korrektur_lauf._AUFGABEN.get(lauf)
    if aufgabe is not None:
        await asyncio.wait_for(aufgabe, timeout=60)
    db.expire_all()
    z = await korrektur_lauf.stand(db, lauf)
    assert z is not None and z.get("status") == "fertig", z
    g = z["geteilt"]
    soll = [d.isoformat() for d in WB.BESTAND_TAGE if d < date(2026, 4, 21)]
    assert g["tage"] == soll, g
    assert len(g["neu"]) + len(g["ohne_wert"]) + len(g["andere"]) == len(soll), g


# ── Q5: «Monate ab T1», wenn der erste eigene Wert später liegt ──────────────────────────────────────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "monate_ab_erstem_wert"])
async def test_q5_monate_ab_t1(db, monkeypatch, sprengsatz):
    """Der neue Sensor führt Statistik seit 25.10. (T1), eedc hat Werte des Felds erst ab 09.11.: die Prüf-Antwort nennt die
    gespeicherten Monate ab T1 — Oktober und November. Sprengsatz «Monate ab dem ersten eigenen Wert» (09.11.) ⇒ nur November."""
    import backend.services.feld_loeschen as FL
    import backend.tests.test_ein_sensor_je_feld_abschnitt3 as A3
    from backend.tests.test_sensorwechsel_u2a1_proben import Lab
    from backend.tests.test_sensorwechsel_u2b_proben import T1, U1030, _bis_zur_umstellung, _pruefen, _welt

    lab = Lab(T1, vorgeschichte=True, schnitt=T1)
    lab.neu = lab._reihe(lambda e: 0.2 if e < lab.e1 else (0.7 if e == lab.e1 else 0.5), P.ep(datetime(2026, 10, 25)))
    if sprengsatz != "gebaut":
        alt = FL.gespeicherte_monate
        erster = T1 - timedelta(hours=30)

        async def _ab_erstem_wert(db_, anlage_id, _von, bis):
            return await alt(db_, anlage_id, erster, bis)
        monkeypatch.setattr(FL, "gespeicherte_monate", _ab_erstem_wert)
    w = await _welt(db, monkeypatch, lab)
    await A3._monate(w, (2026, 10), (2026, 11))
    await _bis_zur_umstellung(w, U1030, vorlauf=30)
    b = (await _pruefen(w, monkeypatch, U1030))["bleiben"]
    print("2s Q5", sprengsatz, b.get("lage"), b.get("seit"), b.get("monate"))
    assert datetime.fromisoformat(b["seit"]) < datetime(2026, 11, 1), b
    if sprengsatz != "gebaut":
        assert b["monate"] == ["2026-11"], b
        return
    assert b["monate"] == ["2026-10", "2026-11"], b
