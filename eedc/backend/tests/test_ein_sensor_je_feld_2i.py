"""«Ein Sensor je Feld», Abschnitt 2i — **«Keine» Teil 2: ab der Grenze zählt das Feld als 0** (K1, Entscheid Gernot 25.11.2026).
Proben mit Sprengsatz.

**Regel:** ein Feld, das mit «Bisherige Werte bleiben» auf «Keine» gestellt wurde, bleibt in der Auswahl; ab seiner Grenze
(``ab_ts`` der Zeile «Keine») **steht sein Zähler** — die Regel-Null (``snapshot/feld_bis_grenze.null_spannen``). Die beiden
Lese-Schichten geben jeden Stand ab der Grenze als den letzten gespeicherten davor (Kanal: ``kanal/regel_null.py`` über
``kanal/lesen.py``; Stände: ``reader.get_snapshot``); gespeichert wird dafür nichts. Folge: Tag, Stunde, Monat zeigen 0 statt
«—», jede Summe und Ableitung rechnet mit der 0 (einziges PV-Modul ⇒ Autarkie ist eine Zahl), ein Kanal-Tag bleibt Kanal-Tag.
**Wallbox:** bis zur Grenze deckt sie mit ihren Werten, ab dem ersten Tag ganz nach der Grenze gilt «Wallbox ohne Sensor ⇒
der E-Auto-Zähler zählt» (``feld_bis_grenze.PLATZHALTER_NULL`` / ``ohne_sensor``, die Zuordnung des Tags in jedem Aufrufer).

**Welt** wie ``test_ein_sensor_je_feld_keine.py`` (Helfer dort), dazu E-Auto 5 mit eigenem Ladezähler ``sensor.ea`` 1,5 kWh/h
und Einspeisung ``sensor.einsp`` 0,2 kWh/h (damit Eigenverbrauch und Autarkie rechenbar sind). «Keine» am 01.11. 10:20 ⇒
Grenze 01.11. 11:00; Läufe bis 03.11. 03:00. 30./31.10. Kanal-Tage vor der Grenze, 01.11. Tag der Grenze, 02.11. danach.

Sprengsatz «0 fehlt» (``nullsprengsatz``): beide Lese-Schichten ohne Regel-Null ⇒ das Feld ist nach der Grenze «—», die Gruppe
fällt auf die Tageszeile zurück (an Kanal-Tagen ungedeckt) und die Ableitungen des einzigen PV-Moduls werden ``None``.

Läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland`` (stehende Uhr, keine Zeitumstellung im Zeitraum).
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Optional

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.welt_feld_keine as K
import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

EA, EINSP = "sensor.ea", "sensor.einsp"
D30, D31, N01, N02 = K.D30, K.D31, K.N01, K.N02
#: Feldart → (Feld-ID, sensor_key, Komponente, Rate je Stunde). Tag der Grenze (Kanal-Tag, Kalendertag): 10 Stunden × Rate.
FELDARTEN = {k: v[:3] + ({"pv_unter_mehreren": 0.6, "pv_einzig": 0.6, "wallbox": 1.32, "waermepumpe": 0.8,
                          "netzbezug": 0.9, "stand": 0.5}[k],) for k, v in K.FELDARTEN.items()}


async def welt(db, monkeypatch, *, einzig: bool = False):
    """``K.welt`` mit E-Auto 5 (eigener Ladezähler) und Einspeisung."""
    from backend.models.investition import Investition

    v = P.ep(P.START) - 5 * P.STUNDE
    serien = {K.WB: (v, lambda _e: 1.32), K.PV: (v, lambda _e: 0.6), K.WP: (v, lambda _e: 0.8), K.NB: (v, lambda _e: 0.9),
              K.GAS: (v, lambda _e: 0.5), EA: (v, lambda _e: 1.5), EINSP: (v, lambda _e: 0.2)}
    if not einzig:
        serien[K.PVK] = (v, lambda _e: 2.0)
    w = await P.mach_welt(db, monkeypatch, serien, {"wb": K.WB, "pv": K.PV, **({} if einzig else {"pvk": K.PVK})}, mqtt=False)
    if einzig:
        await db.execute(text("delete from investitionen where id = 3"))
    for i, typ, bez in ((4, "waermepumpe", "WP"), (9, "sonstiges", "Gas"), (5, "e-auto", "Auto")):
        db.add(Investition(id=i, anlage_id=w.a.id, typ=typ, bezeichnung=bez, parameter={}, anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    inv = a.sensor_mapping["investitionen"]
    inv["4"] = {"felder": {"stromverbrauch_kwh": {"strategie": "sensor", "sensor_id": K.WP}}}
    inv["9"] = {"felder": {"zaehlerstand": {"strategie": "sensor", "sensor_id": K.GAS}}}
    inv["5"] = {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": EA}}}
    a.sensor_mapping["basis"]["netzbezug"] = {"strategie": "sensor", "sensor_id": K.NB}
    a.sensor_mapping["basis"]["einspeisung"] = {"strategie": "sensor", "sensor_id": EINSP}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    P.frisch(w)
    monkeypatch.setattr("backend.core.database.get_session", w.sitzungen)
    monkeypatch.setattr("backend.services.strompreis_markt_service.fetch_marktpreise", K._ohne_boerse)
    await P.betrieb_bis(w, P.START, K.WECHSEL.replace(minute=0))
    await db.execute(text("delete from kanal_statistik where start_ts < :t"), {"t": P.ep(K.KANAL_AB)})
    await db.commit()
    for d in (date(2026, 10, 27), K.D28, K.D29):
        await P.aggregiere(w, K.WECHSEL - timedelta(minutes=10), d)
    P.UHR.stelle(K.WECHSEL)
    w.ha_bis(P.ep(K.WECHSEL.replace(minute=0)) - P.STUNDE)
    P.frisch(w)
    return w


async def keine_bis_ende(w, fid: str) -> None:
    r = await K.setzen(w, fid, {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    await P.betrieb_bis(w, K.GRENZE, K.ENDE)
    P.UHR.stelle(K.JETZT)


def nullsprengsatz(m) -> None:
    """Sprengsatz «0 fehlt»: beide Lese-Schichten ohne Regel-Null."""
    import backend.services.kanal.regel_null as RN
    import backend.services.snapshot.reader as R

    async def _keine(*_a, **_k):
        return {}

    async def _aussen(*_a, **_k):
        return R._AUSSERHALB
    m.setattr(RN, "spannen_je_kanal", _keine)
    m.setattr(R, "_stand_regel_null", _aussen)


async def tage_werte(w, tage) -> dict:
    from backend.api.routes.energie_profil.tage import get_tage_werte
    from backend.services.kanal import merken

    P.frisch(w)
    merken.invalidiere(w.a.id)
    rows = await get_tage_werte(w.a.id, min(tage), max(tage), w.db)
    await w.db.rollback()
    out = {}
    for r in rows:
        d = r.model_dump() if hasattr(r, "model_dump") else dict(r)
        out[d["datum"] if isinstance(d["datum"], date) else date.fromisoformat(str(d["datum"]))] = d
    return out


#: Feldart → (Stunden-Spalte der Route ``/stundenwerte``, Präfixe der Tages-Komponenten derselben Kategorie).
KATEGORIE = {"pv_unter_mehreren": ("pv_kw", ("pv_",)), "pv_einzig": ("pv_kw", ("pv_",)),
             "wallbox": ("wallbox_kw", ("wallbox_", "eauto_")), "waermepumpe": ("waermepumpe_kw", ("waermepumpe_",)),
             "netzbezug": ("netzbezug_kw", ("netzbezug",))}


async def stunden_und_teile(w, d: date, feldart: str) -> tuple:
    """(Σ der 24 Stunden der Kategorie aus ``/stundenwerte``, Anzahl Stunden mit Wert, Σ der Teile der Kategorie in ``/tage``)."""
    from backend.api.routes.energie_profil.serien import get_stundenwerte
    from backend.api.routes.energie_profil.tage import get_tages_zusammenfassungen
    from backend.services.kanal import merken

    spalte, praefixe = KATEGORIE[feldart]
    P.frisch(w)
    merken.invalidiere(w.a.id)
    r = await get_stundenwerte(w.a.id, d, w.db)
    werte = [getattr(z, spalte) for z in r.stunden if getattr(z, spalte) is not None]
    t = (await get_tages_zusammenfassungen(w.a.id, d, d, w.db))[0]
    await w.db.rollback()
    teile = sum(v for k, v in (t.komponenten_kwh or {}).items() if k.startswith(praefixe) and v is not None)
    return P.r3(sum(werte)), len(werte), P.r3(abs(teile))


async def bilanz_wahl(w, d: date) -> str:
    from backend.services.kanal.bilanz_quellenwahl import bilanz_quellenwahl_tag

    P.frisch(w)
    q = await bilanz_quellenwahl_tag(w.db, w.a.id, d, jetzt=P.ep(K.JETZT))
    await w.db.rollback()
    return q.quelle


# ── 1. Ab der Grenze zählt das Feld als 0 — je Feldart ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_0_fehlt"])
@pytest.mark.parametrize("feldart", list(FELDARTEN))
async def test_nach_der_grenze_zaehlt_das_feld_0(db, monkeypatch, stehende_uhr, feldart, sprengsatz):  # noqa: F811
    """Tag nach der Grenze 0, Tag der Grenze = Summe bis zur Grenze (10 Stunden × Rate), Tage davor wie vorher; Σ Stunden des
    Tags = Tageswert. Sprengsatz «0 fehlt» ⇒ der Tag danach «—»."""
    fid, key, zeig, rate = FELDARTEN[feldart]
    w = await welt(db, monkeypatch, einzig=feldart == "pv_einzig")
    if sprengsatz:
        nullsprengsatz(monkeypatch)
    await keine_bis_ende(w, fid)
    s = await K.sicht(w, zeig, [D30, D31, N01, N02])
    vor = 24 * rate
    print(f"2i {feldart} sprengsatz={sprengsatz}: {s}")
    if sprengsatz:
        assert s[N02] is None, s
        return
    assert s == {D30: P.r3(vor), D31: P.r3(vor), N01: P.r3(10 * rate), N02: 0.0}, s
    if feldart != "stand":
        for d in (N01, N02):
            summe, n, teile = await stunden_und_teile(w, d, feldart)
            print(f"2i {feldart} {d}: Σ Stunden {summe} ({n}), Σ Teile {teile}")
            assert n == 24 and summe == teile, (d, summe, n, teile)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_0_fehlt"])
async def test_einziges_pv_modul_ableitungen_sind_zahlen(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Einziges PV-Modul auf «Keine»: am Tag danach PV 0, Eigenverbrauch 0, Autarkie 0 % — Zahlen, nicht «—»; die Summe der
    Teile (PV-Module) = Erzeugung; Netz und Einspeisung wie vorher. Sprengsatz ⇒ Erzeugung/Autarkie ``None``."""
    w = await welt(db, monkeypatch, einzig=True)
    if sprengsatz:
        nullsprengsatz(monkeypatch)
    await keine_bis_ende(w, FELDARTEN["pv_einzig"][0])
    tw = await tage_werte(w, [D31, N02])
    t = tw[N02]
    print("2i pv_einzig", sprengsatz, {k: t.get(k) for k in ("erzeugung", "eigenverbrauch", "autarkie", "netzbezug",
                                                               "einspeisung", "gesamtverbrauch", "direktverbrauch")})
    if sprengsatz:
        assert t["erzeugung"] is None or t["autarkie"] is None, t
        return
    assert t["erzeugung"] == 0.0 and t["autarkie"] is not None and t["eigenverbrauch"] is not None, t
    assert t["netzbezug"] == P.r3(24 * 0.9) and t["einspeisung"] == P.r3(24 * 0.2), t
    assert tw[D31]["erzeugung"] == P.r3(24 * 0.6) and tw[D31]["autarkie"] is not None, tw[D31]


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_0_fehlt"])
async def test_kanal_tag_bleibt_kanal_tag(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """PV-Modul unter mehreren: am Tag nach der Grenze bleibt die Bilanz-Gruppe Kanal-Tag (das Feld deckt mit 0); Summe der
    PV-Teile = Erzeugung 48,0, Modul 1 mit 0,0. Sprengsatz «0 fehlt» ⇒ das Modul 1 fehlt in ``erzeuger_kwh`` (bis Etappe 1
    «HA-Parität», Lauf 6: Rückfall der Gruppe auf die Tageszeile, ``bestand``)."""
    w = await welt(db, monkeypatch)
    if sprengsatz:
        nullsprengsatz(monkeypatch)
    await keine_bis_ende(w, FELDARTEN["pv_unter_mehreren"][0])
    wahl = await bilanz_wahl(w, N02)
    t = (await tage_werte(w, [N02]))[N02]
    print("2i kanal-tag", sprengsatz, wahl, t["erzeugung"], t["erzeuger_kwh"])
    assert wahl == "kanal" and t["erzeugung"] == 48.0, (wahl, t["erzeugung"])
    # Etappe 1 «HA-Parität», Lauf 6 (Entscheid Master H-b): streng — das Feld deckt mit 0, das Modul 1 steht mit 0,0. Mit dem
    # Sprengsatz bleibt der Tag Kanal-Tag (nach dem Ende einer Quelle kein Rückfall auf die Tageszeile), das Modul 1 fehlt.
    assert t["erzeuger_kwh"] == ({"3": 48.0} if sprengsatz else {"1": 0.0, "3": 48.0}), t["erzeuger_kwh"]


# ── 2. Wallbox: bis zur Grenze ihre Werte, danach zählt der E-Auto-Zähler ─────────────────────────────────────────────


def wallbox_sprengsatz(m, art: str) -> None:
    import backend.services.snapshot.feld_bis_grenze as G

    if art == "nicht_datumsabhaengig":          # die Aufrufer lesen die heutige Zuordnung (Stand 2h)
        async def _heute(_db, anlage, _d):
            return anlage.sensor_mapping or {}
        m.setattr(G, "mapping_des_tags", _heute)
    else:                                       # «Wallbox 0 deckt weiter» (Platzhalter nach der Grenze wie davor)
        m.setattr(G, "ohne_sensor", lambda _cfg: False)


async def tag_detail_emob(w, d: date) -> dict:
    from backend.api.routes.energie_profil.tag import get_tag_detail

    P.frisch(w)
    r = await get_tag_detail(w.a.id, d, w.db)
    await w.db.rollback()
    x = r if isinstance(r, dict) else r.model_dump()
    return {k: v for k, v in (x.get("komponenten") or x.get("komponenten_kwh") or {}).items()
            if k.startswith(("wallbox_", "eauto_"))} or {k: x.get(k) for k in x if "emob" in k or "wallbox" in k}


@pytest.mark.parametrize("sprengsatz", ["gebaut", "nicht_datumsabhaengig", "wallbox_0_deckt"])
async def test_wallbox_vor_der_grenze_ihre_werte_danach_e_auto(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """30./31.10. Wallbox 31,68, E-Auto zählt nicht; 02.11. Wallbox 0, E-Auto 36,0 (24 × 1,5). Sicht ``/tage`` und
    *Cockpit → Tag*. Sprengsätze: «nicht datumsabhängig» ⇒ *Cockpit → Tag* nimmt vor der Grenze das E-Auto dazu;
    «Wallbox 0 deckt weiter» ⇒ nach der Grenze fehlt das E-Auto."""
    w = await welt(db, monkeypatch)
    if sprengsatz != "gebaut":
        wallbox_sprengsatz(monkeypatch, sprengsatz)
    await keine_bis_ende(w, FELDARTEN["wallbox"][0])
    wb = await K.sicht(w, "wallbox_2", [D31, N02])
    ea = await K.sicht(w, "eauto_5", [D31, N02])
    td = {d: (await tag_detail_emob(w, d)).get("emob_ladung_kwh") for d in (D31, N02)}
    fz = await heimlade_zaehler(w, D31)
    print("2i wallbox", sprengsatz, wb, ea, td, fz)
    if sprengsatz == "wallbox_0_deckt":
        assert ea[N02] is None and td[N02] in (None, 0.0), (ea, td)
        return
    if sprengsatz == "nicht_datumsabhaengig":
        assert fz == {}, fz           # vor der Grenze gälte die Wallbox als «ohne Zähler» (Ladeblöcke ohne Auto)
        return
    assert wb == {D31: 31.68, N02: 0.0} and ea == {D31: None, N02: 36.0}, (wb, ea)
    assert P.r3(td[D31]) == 31.68 and P.r3(td[N02]) == 36.0 and fz == {"inv:5:ladung_kwh": 5}, (td, fz)


async def heimlade_zaehler(w, d: date) -> dict:
    """Die Heimlade-Zähler je Auto, die der Ladeblock-Hook an ``d`` liest (``emob_ladebloecke_speicher``): nur, wenn eine
    Wallbox mit Zähler die Ladung abdeckt — ``{sensor_key: inv_id}``."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.emob_ladebloecke_speicher import fahrzeug_zaehler_snapshot

    P.frisch(w)
    a = await P.anlage(w)
    invs = {str(i.id): i for i in (await w.db.execute(select(Investition).where(Investition.anlage_id == a.id))).scalars()}
    r = {k: v[0] for k, v in (await fahrzeug_zaehler_snapshot(w.db, a, invs, d)).items()}
    await w.db.rollback()
    return r


# ── Tag der Grenze als laufender Tag · A → «Keine» → B · Stilllegung ─────────────────────────────────────────────────


async def tag_geschrieben(w, d: date) -> tuple:
    """(Tageszeile vorhanden, ``stunden_verfuegbar``, eingefrorene Felder ohne Gespeichertes = Rückhalt H19)."""
    import backend.services.snapshot.eingefroren as EF

    z = (await w.db.execute(text("select stunden_verfuegbar from tages_zusammenfassung where anlage_id = :a and datum = :d"),
                            {"a": w.a.id, "d": d.isoformat()})).first()
    a = await P.anlage(w)
    halt = await EF.ohne_gespeichertes(w.db, w.a.id, d, a)
    await w.db.rollback()
    return z is not None, (z[0] if z else None), halt


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_tag_bleibt"])
async def test_tag_der_grenze_als_laufender_tag(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """«Keine» an der Wallbox um 10:20, danach Stundenläufe mit Heute-Aggregation bis 16:00: der Tag der Grenze wird weiter
    geschrieben — die Tageszeile entsteht, kein Feld hält den Tag (Zeilen von «Keine» tragen den N3-Vermerk nicht; das Feld
    hat für seine eingefrorenen Stunden Gespeichertes, der Rückhalt H19 greift nicht), die Sicht zeigt die Summe bis zur
    Grenze 13,2. Sprengsatz «Tag bleibt» (``tag_bleibt`` hält) ⇒ keine Tageszeile, Sicht «—»."""
    import backend.services.snapshot.eingefroren as EF

    w = await welt(db, monkeypatch)
    if sprengsatz:
        async def _haelt(*_a, **_k):
            return True
        monkeypatch.setattr(EF, "tag_bleibt", _haelt)
    r = await K.setzen(w, FELDARTEN["wallbox"][0], {"quelle": "keine", "grund": "fortsetzung"})
    assert r.get("gespeichert") is True, r
    await P.betrieb_bis(w, K.GRENZE, datetime(2026, 11, 1, 16), heute=True)
    t = await tag_geschrieben(w, N01)
    s = await K.sicht(w, "wallbox_2", [N01])
    print("2i laufender Tag", sprengsatz, t, s)
    if sprengsatz:
        assert t[0] is False and s[N01] is None, (t, s)
        return
    assert t[0] is True and t[2] == [] and s[N01] == 13.2, (t, s)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_0_fehlt"])
async def test_a_keine_b_nach_der_grenze(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """A → «Keine» (bleiben, 01.11. 10:20) → B mit T1 01.11. 20:00 (Statistik von B ab dann): am 01.11. je Stunde A bis zur
    Grenze, 0 zwischen Grenze und T1, B ab T1 — Σ 17,6 (13,2 + 0 + 4,4). Sprengsatz «0 fehlt» ⇒ die Stunden zwischen Grenze
    und T1 ohne Wert."""
    from backend.api.routes.energie_profil.serien import get_stundenwerte

    w = await K.welt(db, monkeypatch, wb_neu_ab=datetime(2026, 11, 1, 20))
    if sprengsatz:
        nullsprengsatz(monkeypatch)
    assert (await K.setzen(w, K.FELDARTEN["wallbox"][0], {"quelle": "keine", "grund": "fortsetzung"})).get("gespeichert")
    await P.betrieb_bis(w, K.GRENZE, datetime(2026, 11, 2, 10))
    P.UHR.stelle(datetime(2026, 11, 2, 10, 20))
    assert (await K.setzen(w, K.FELDARTEN["wallbox"][0], {"quelle": "ha_app", "entity_id": K.WB_NEU,
                                                                      "grund": "fortsetzung"})
            ).get("gespeichert")
    await P.betrieb_bis(w, datetime(2026, 11, 2, 11), K.ENDE)
    P.UHR.stelle(K.JETZT)
    P.frisch(w)
    st = [z.wallbox_kw for z in (await get_stundenwerte(w.a.id, N01, w.db)).stunden]
    await w.db.rollback()
    tag = await K.sicht(w, "wallbox_2", [N01, N02])
    print("2i A-Keine-B", sprengsatz, st, tag)
    if sprengsatz:
        assert any(x is None for x in st[11:20]) or tag[N01] != 17.6, (st, tag)
        return
    assert st[11:20] == [0.0] * 9 and tag == {N01: 17.6, N02: 26.4}, (st, tag)


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_stilllegung_wirkt_nicht"])
async def test_stilllegung_nach_keine(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """«Keine» am 01.11., die Wallbox wird zum 01.11. stillgelegt: ab dem Tag nach dem Stilllegungsdatum kein Feld mehr
    (``None``, keine 0); davor wie vorher. Sprengsatz «Stilllegung wirkt nicht» (``ist_aktiv_an`` immer wahr) ⇒ 02.11. 0,0."""
    from backend.models.investition import Investition

    w = await K.welt(db, monkeypatch)
    await keine_bis_ende(w, K.FELDARTEN["wallbox"][0])
    await w.db.execute(text("update investitionen set stilllegungsdatum = '2026-11-01' where id = 2"))
    await w.db.commit()
    if sprengsatz:
        monkeypatch.setattr(Investition, "ist_aktiv_an", lambda self, _d: True)
    s = await K.sicht(w, "wallbox_2", [D31, N02])
    print("2i Stilllegung", sprengsatz, s)
    assert s[D31] == 31.68, s
    assert s[N02] == (0.0 if sprengsatz else None), s


# ── 3. Vorschlag im Monatsabschluss: gespeicherte Summe ───────────────────────────────────────────────────────────────


async def vorschlaege(w, j: int, m: int, inv: int, feld: str) -> list:
    from backend.api.routes.monatsabschluss.views import get_monatsabschluss

    P.frisch(w)
    r = await get_monatsabschluss(w.a.id, j, m, w.db)
    await w.db.rollback()
    for i in r.investitionen:
        if i.id == inv:
            for f in i.felder:
                if f.feld == feld:
                    return [(v.quelle, v.wert, v.konfidenz) for v in f.vorschlaege]
    return []


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_ohne_leser"])
async def test_vorschlag_gespeicherte_summe(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox auf «Keine» (bleiben): Oktober schlägt die gespeicherte Summe vor (Konfidenz 85), November die Summe bis zur
    Grenze (01.11. 00–10 Uhr: 13,2); kein Vormonat davor. Sprengsatz «Leser antwortet nicht» ⇒ kein Vorschlag «gespeichert»."""
    import backend.services.kanal.feld_leser as FL

    w = await K.welt(db, monkeypatch)
    await keine_bis_ende(w, K.FELDARTEN["wallbox"][0])
    if sprengsatz:
        async def _nichts(*_a, **_k):
            return {}
        monkeypatch.setattr(FL, "kanal_feldwerte", _nichts)
        monkeypatch.setattr(FL, "kanal_monatszeitraeume", _nichts)     # Abschnitt 2n: der Vorschlag liest den Monats-Leser
    okt, nov = await vorschlaege(w, 2026, 10, 2, "ladung_kwh"), await vorschlaege(w, 2026, 11, 2, "ladung_kwh")
    print("2i Vorschlag", sprengsatz, okt, nov)
    if sprengsatz:
        assert not any(q == "gespeichert" for q, *_r in okt + nov), (okt, nov)
        return
    # Abschnitt 2p (P6 c): der Oktober beginnt erst am 29.10. — «gespeichert_teil», Konfidenz 20 (bis 2n: «gespeichert», 85)
    assert okt and okt[0][0] == "gespeichert_teil" and okt[0][2] == 20 and okt[0][1] > 0, okt
    assert nov[:1] == [("gespeichert", 13.2, 85)], nov


# ── 4. Daten-Checker ohne Fehl-Befund ─────────────────────────────────────────────────────────────────────────────────


async def befunde(w, rest: Optional[dict] = None) -> dict:
    """Warnungen und Fehler je Code (Anzahl). ``rest`` bekommt unter ``ungeprueft`` die Zahl der Kandidat-Tage von «Tageswerte
    fehlen», die über der Abfrage-Grenze des Checkers liegen («Weitere n Tag(e) … noch nicht gegen HA geprüft»)."""
    from backend.services.daten_checker import DatenChecker

    P.frisch(w)
    res = await DatenChecker(w.db).check_anlage(w.a.id)
    await w.db.rollback()
    out: dict = {}
    for e in res.ergebnisse:
        if str(e.schwere).lower().endswith(("warning", "error")):
            out[e.code] = out.get(e.code, 0) + 1
        if rest is not None and e.code == "tageswerte_fehlen_tage":
            m = re.search(r"Weitere (\d+) Tag", e.details or "")
            rest["ungeprueft"] = int(m.group(1)) if m else 0
    return out


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_heutige_zuordnung"])
async def test_checker_ohne_fehl_befund(db, monkeypatch, stehende_uhr, sprengsatz):  # noqa: F811
    """Wallbox auf «Keine» (bleiben) neben einem E-Auto mit eigenem Ladezähler: der Checker meldet weder «Tageswerte fehlen»
    gegen das E-Auto für Tage vor der Grenze noch «Komponente ohne Zähler» — dieselben Warnungen wie vor dem Wechsel, und kein
    neuer Kandidat-Tag für «Tageswerte fehlen».
    Sprengsatz «heutige Zuordnung» (Checker ohne Zuordnung des Tags, Stand 2h) ⇒ das E-Auto gilt an Tagen vor der Grenze als
    versprochen. Seit Abschnitt 4a (die Welt trägt mehr Kandidat-Tage, gemessen 27.11.: vor 40, gebaut 38, Sprengsatz 41) liegen
    diese Tage hinter der Abfrage-Grenze von 45 Tagen; der Sprengsatz zeigt sich daher an der Zahl der noch nicht geprüften Tage,
    nicht an der Zahl der Befunde."""
    import backend.services.snapshot.feld_bis_grenze as G

    w = await welt(db, monkeypatch)
    P.UHR.stelle(K.WECHSEL)
    rest_vor: dict = {}
    vor = await befunde(w, rest_vor)
    await keine_bis_ende(w, FELDARTEN["wallbox"][0])
    if sprengsatz:      # das Versprechen des Checkers ohne die Felder mit Zeile «Keine» — die heutige Zuordnung (Stand 2k)
        def _heute(m):
            ohne = {"basis": {k: c for k, c in (m.get("basis") or {}).items() if not _platzhalter(c)},
                    "investitionen": {i: {**d, "felder": {f: c for f, c in (d.get("felder") or {}).items()
                                                          if not _platzhalter(c)}}
                                      for i, d in (m.get("investitionen") or {}).items()}}
            return {**m, **ohne}
        monkeypatch.setattr(G, "ohne_regel_null", _heute)
        # Abschnitt 4a (H44): seit der HA-Vergleich die Grenzen selbst an die HA-Tagestabelle gibt, nimmt der Sprengsatz sie
        # dort ebenfalls zurück (sonst schützt H44 den Tag allein und der Sprengsatz träfe nicht).
        import backend.services.snapshot.lts_aggregator as LA

        echt = LA.get_komponenten_tageskwh_lts

        async def _ohne_grenzen(*a, grenzen=None, **k):
            return await echt(*a, **k)
        monkeypatch.setattr(LA, "get_komponenten_tageskwh_lts", _ohne_grenzen)
    rest_nach: dict = {}
    nach = await befunde(w, rest_nach)
    codes = ("tageswerte_fehlen_tag", "tageswerte_fehlen_tage", "komponenten_ohne_zaehler")
    print("2i Checker", sprengsatz, {c: vor.get(c) for c in codes}, {c: nach.get(c) for c in codes}, rest_vor, rest_nach)
    if sprengsatz:
        assert nach != vor or rest_nach.get("ungeprueft", 0) > rest_vor.get("ungeprueft", 0), (vor, nach, rest_vor, rest_nach)
        return
    # Nachtrag N7 (Q2, 28.11.2026): der 26.10. (vorher «Tageswerte fehlen» für Netzbezug und WP) hält nach dem Wechsel der
    # behaltene Tageswert der Wallbox ohne Stundenwerte — seit N7 steht er im Vermerk (bis N7 nahm der Savepoint der Sperre den
    # Vermerk zurück) und heißt «WB – Ladung gesamt: der 26.10.2026 wird nicht neu gebildet» (Auskunft, kein Knopf über einen
    # gehaltenen Tag), nicht mehr «Tageswerte fehlen». Alle übrigen Warnungen bleiben dieselben.
    gehalten = {"tageswerte_fehlen_tag", "tageswerte_fehlen_tage"}
    assert nach == {k: v for k, v in vor.items() if k not in gehalten}, (vor, nach)
    assert rest_nach.get("ungeprueft", 0) <= rest_vor.get("ungeprueft", 0), (rest_vor, rest_nach)


def _platzhalter(cfg) -> bool:
    import backend.services.snapshot.feld_bis_grenze as G

    return isinstance(cfg, dict) and str(cfg.get("sensor_id") or "").startswith((G.PLATZHALTER, G.PLATZHALTER_NULL))


# ── 5a. Live-Stände nur bei zugeordneter Quelle ───────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sprengsatz", [False, True], ids=["gebaut", "sprengsatz_zuordnung_nicht_gelesen"])
async def test_live_stand_nicht_fuer_feld_auf_keine(db, monkeypatch, sprengsatz):
    """``snapshot/fallback.live_snapshot_if_missing``: PV gesamt per MQTT, Feld auf «Keine» (Lab A1 `basis:pv_gesamt` hatte so 520
    Stände nach «Keine») ⇒ kein Stand; Netzbezug mit MQTT-Quelle ⇒ ein Stand. Sprengsatz «Zuordnung nicht gelesen» ⇒ zwei."""
    from backend.models.anlage import Anlage
    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot
    import backend.services.snapshot.fallback as F
    from backend.services.snapshot.fallback import live_snapshot_if_missing

    if sprengsatz:
        import backend.services.snapshot.keys as KS
        monkeypatch.setattr(KS, "extract_quellen_energy", lambda _a: {})
    a = Anlage(anlagenname="Live-Probe", leistung_kwp=10.0, sensor_mapping={"quellen": {
        "basis_energy_pv_gesamt_kwh": {"quelle": "keine"}, "basis_energy_netzbezug_kwh": {"quelle": "mqtt_inbound_standard"}}})
    db.add(a)
    await db.flush()
    t = datetime(2026, 11, 20, 12)
    for key, wert in (("pv_gesamt_kwh", 512.0), ("netzbezug_kwh", 90.0)):
        db.add(MqttEnergySnapshot(anlage_id=a.id, timestamp=t - timedelta(minutes=3), energy_key=key, value_kwh=wert))
    await db.commit()
    n = await live_snapshot_if_missing(db, a, t)
    await db.commit()
    keys = sorted(r[0] for r in (await db.execute(text("select sensor_key from sensor_snapshots where anlage_id = :a"),
                                                  {"a": a.id})).all())
    print("2i live", sprengsatz, n, keys, F.__name__)
    assert keys == (["basis:netzbezug", "basis:pv_gesamt"] if sprengsatz else ["basis:netzbezug"]), keys
