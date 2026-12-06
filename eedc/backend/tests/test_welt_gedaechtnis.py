"""Proben zum Gedächtnis der Welt-Vorgeschichte (``welt_gedaechtnis``, Test-Index Stufe 2, Teil C, 1.12.2026).

Was gilt: gleicher Ausgangszustand + gleiche Argumente ⇒ der Endzustand von ``betrieb_bis`` kommt aus der Ablage und ist Spalte für
Spalte gleich dem gerechneten — bis auf die Schreibzeit-Spalten (``welt_gedaechtnis.OHNE_PAARE``/``OHNE_SPALTEN``), die die
erste Rechnung geschrieben hat. Ein Unterschied in Reihe, ersetzter Methode der Welt oder einer Ersetzung im Produktmodul ergibt
einen anderen Schlüssel (kein Treffer). Abgeschaltet (``EEDC_WELT_GEDAECHTNIS=aus``) rechnet jede Welt.

Schwesterdateien: welt_gedaechtnis.py, welt_stundenlauf.py (die Welt).
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import backend.tests.welt_stundenlauf as P
from backend.tests import welt_gedaechtnis as G
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401 — Fixture

BIS = datetime(2026, 10, 27, 3)


async def _neue_db():
    from backend.core.database import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine, async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)()


async def _welt(db, monkeypatch, rate: float = 0.6):
    v = P.ep(P.START) - 5 * P.STUNDE
    return await P.mach_welt(db, monkeypatch, {P.ALT: (v, lambda _e, r=rate: r), P.PVC: (v, lambda _e: 2.0)},
                             {"pv": P.ALT, "pvk": P.PVC}, mqtt=True)


async def _zustand(w, streng: bool) -> tuple:
    return (await G.lies_eedc(w, streng), G.lies_ha(w, streng), dict(w.summe), dict(w.naechste), P.UHR.ts)


def _schreibzeit(tabelle: str, spalte: str) -> bool:
    return spalte in G.OHNE_SPALTEN or (tabelle, spalte) in G.OHNE_PAARE


def _abweichende_spalten(a: list, b: list) -> set[tuple[str, str]]:
    out = set()
    tb = {t: (s, z) for t, s, z in b}
    for t, s, z in a:
        s2, z2 = tb.pop(t, (None, None))
        assert s == s2 and len(z) == len(z2), t
        out |= {(t, sp) for i, sp in enumerate(s) if [r[i] for r in z] != [r[i] for r in z2]}
    assert not tb
    return out


def test_abdruck_einer_funktion_folgt_code_und_huelle():
    def mach(x):
        return lambda _e: x

    assert G._fp(mach(1.0)) == G._fp(mach(1.0))
    assert G._fp(mach(1.0)) != G._fp(mach(2.0))
    assert G._fp(lambda _e: 1.0) != G._fp(lambda _e: 2.0)


def test_ersetzung_im_produktmodul_aendert_den_abdruck(monkeypatch):
    import backend.services.zuordnung_wechsel.korrektur as kr

    vorher = G.patch_abdruck()
    monkeypatch.setattr(kr, "ha_eingerichtet", lambda: False)
    mit = G.patch_abdruck()
    monkeypatch.setattr(kr, "ha_eingerichtet", lambda: True)
    anders = G.patch_abdruck()
    monkeypatch.undo()
    assert len({vorher, mit, anders}) == 3 and G.patch_abdruck() == vorher


def test_ersetzung_im_welt_modul_aendert_den_abdruck(monkeypatch):
    """Ein ersetztes ``lauf_05`` der Welt — auch in einem ``monkeypatch.context()``, den die Fixture nicht kennt — ändert den
    Abdruck, und zwar mit seiner Hülle (Zählerstart 500 gegen 5 000, Messung 5.12.2026 ``g3-*``)."""
    echt = P.lauf_05

    def mach(start: float):
        async def _lauf(w, h):
            assert start > 0          # die Hülle trägt den Zählerstart wie ``_mqtt_laeufe`` in test_ein_sensor_je_feld_n10.py
            await echt(w, h)
        return _lauf

    vorher = G.patch_abdruck()
    with monkeypatch.context() as m:
        m.setattr(P, "lauf_05", mach(500.0))
        mit_500 = G.patch_abdruck()
        m.setattr(P, "lauf_05", mach(5000.0))
        mit_5000 = G.patch_abdruck()
    assert len({vorher, mit_500, mit_5000}) == 3 and G.patch_abdruck() == vorher


async def test_endzustand_aus_dem_gedaechtnis_gleich_dem_gerechneten(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Zwei gleiche Welten: die erste rechnet (und legt ab), die zweite trifft; Endzustand Spalte für Spalte gleich, abweichen
    dürfen nur Schreibzeit-Spalten. Eine dritte Welt im Prüfmodus rechnet und vergleicht selbst."""
    monkeypatch.setenv(G.SCHALTER, "an")
    w1 = await _welt(db, monkeypatch)
    vor = G.zaehler()
    await P.betrieb_bis(w1, P.START, BIS)
    gerechnet = await _zustand(w1, streng=True)
    assert G.zaehler()["gerechnet"] == vor["gerechnet"] + 1
    engine, db2 = await _neue_db()
    try:
        P.UHR.ts = None
        w2 = await _welt(db2, monkeypatch)
        await P.betrieb_bis(w2, P.START, BIS)
        assert G.zaehler()["treffer"] == vor["treffer"] + 1
        geholt = await _zustand(w2, streng=True)
        assert geholt[2:] == gerechnet[2:]
        abw = _abweichende_spalten(gerechnet[0], geholt[0]) | _abweichende_spalten(gerechnet[1], geholt[1])
        assert all(_schreibzeit(t, s) for t, s in abw), abw
    finally:
        await db2.close()
        await engine.dispose()
    engine, db3 = await _neue_db()
    try:
        monkeypatch.setenv(G.SCHALTER, "pruefen")
        P.UHR.ts = None
        w3 = await _welt(db3, monkeypatch)
        await P.betrieb_bis(w3, P.START, BIS)            # rechnet und vergleicht mit der Ablage (Abweichung ⇒ AssertionError)
        assert G.zaehler()["gerechnet"] == vor["gerechnet"] + 2
    finally:
        await db3.close()
        await engine.dispose()


@pytest.mark.parametrize("anders", ["reihe", "ha_bis", "aus"])
async def test_anderer_ausgangszustand_trifft_nicht(db, monkeypatch, stehende_uhr, anders):  # noqa: F811
    """Andere Reihe, eine ersetzte ``w.ha_bis`` oder der abgeschaltete Schalter: kein Treffer, es wird gerechnet."""
    monkeypatch.setenv(G.SCHALTER, "an")
    await P.betrieb_bis(await _welt(db, monkeypatch), P.START, BIS)
    engine, db2 = await _neue_db()
    try:
        P.UHR.ts = None
        if anders == "aus":
            monkeypatch.setenv(G.SCHALTER, "aus")
        w2 = await _welt(db2, monkeypatch, rate=0.7 if anders == "reihe" else 0.6)
        if anders == "ha_bis":
            echt = w2.ha_bis
            w2.ha_bis = lambda bis: echt(bis)
        vor = G.zaehler()
        await P.betrieb_bis(w2, P.START, BIS)
        assert G.zaehler()["treffer"] == vor["treffer"]
        assert G.zaehler()["gerechnet"] == vor["gerechnet"] + (0 if anders == "aus" else 1)
    finally:
        await db2.close()
        await engine.dispose()


def test_pfad_unter_tmp_path_steht_ohne_den_ordner_im_abdruck():
    """Test-Index Stufe 3, Teil 0: der ``tmp_path`` ist je Test eindeutig und trennte sonst jeden Schlüssel."""
    from pathlib import PosixPath

    G._TMP_ORTE.clear()
    a = G._fp(lambda p=PosixPath("/tmp/pytest-of-x/pytest-7/popen-gw1/test_a0/sicherung"): p)
    b = G._fp(lambda p=PosixPath("/tmp/pytest-of-x/pytest-7/test_b3/sicherung"): p)
    assert a == b
    assert G._TMP_ORTE == {"/tmp/pytest-of-x/pytest-7/popen-gw1/test_a0", "/tmp/pytest-of-x/pytest-7/test_b3"}
    assert G._fp(PosixPath("/data/sicherung")) != G._fp(PosixPath("/data/andere"))


def test_lauf_kennung_im_sicherungsnamen_zaehlt_im_vergleich_nicht():
    """Nachtlauf 6.12.2026: der Name der Sicherung trägt ``uuid4().hex[:12]`` des Laufs; nur dieser Namensteil fällt aus dem
    Vergleich — ein anderer Unterschied in derselben Zelle bleibt eine Abweichung (Gegenprobe)."""
    def zeile(name: str, rest: str = "fertig") -> list:
        wert = f'{{"sicherung": "//tmp/eedc-tests-x/sicherung-sensoruebernahme/{name}.zip", "status": "{rest}"}}'
        return [("settings", ["value"], [(wert,)])]

    gleich = G.ohne_lauf_kennung(zeile("1-inv_2_ladung_kwh-e131df7365ef"))
    assert G._abweichungen(gleich, G.ohne_lauf_kennung(zeile("1-inv_2_ladung_kwh-9012c5fdf025")), "eedc") == []
    for anders in (zeile("2-inv_2_ladung_kwh-9012c5fdf025"), zeile("1-inv_3_ladung_kwh-9012c5fdf025"),
                   zeile("1-inv_2_ladung_kwh-9012c5fdf025", "laeuft"), zeile("1-inv_2_ladung_kwh-20261101-110500")):
        assert G._abweichungen(gleich, G.ohne_lauf_kennung(anders), "eedc") == ["eedc.settings.value"]


def test_inhalt_der_tmp_ordner_gehoert_in_den_schluessel(tmp_path):
    for name in ("eins", "zwei"):
        (tmp_path / name / "s").mkdir(parents=True)
        (tmp_path / name / "s" / "a.zip").write_bytes(b"x")
    eins, zwei = str(tmp_path / "eins"), str(tmp_path / "zwei")
    assert G.ordner_abdruck([eins]) == G.ordner_abdruck([zwei])
    (tmp_path / "zwei" / "s" / "a.zip").write_bytes(b"y")
    assert G.ordner_abdruck([eins]) != G.ordner_abdruck([zwei])


async def test_sitzungs_merker_gehoert_zum_endzustand(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Entscheid Master H-0a (1.12.2026): ein Merker, den die Rechnung in ``db.info`` setzt (wie ``eedc_n10_ha_beginn``), steht
    nach einem Treffer wieder da; fehlt er in einer späteren Rechnung, meldet der Prüfmodus die Abweichung."""
    echt = P._betrieb_bis_rechnen

    class _Schalter:                     # der Abdruck sieht nur die Identität — derselbe Schlüssel mit und ohne Merker
        merker = True
    schalter = _Schalter()

    async def mit_merker(w, *a, **k):
        await echt(w, *a, **k)
        if schalter.merker:
            w.db.info["probe_merker"] = {("sensor.x", 1): 1793264400}
    monkeypatch.setenv(G.SCHALTER, "an")
    monkeypatch.setattr(P, "_betrieb_bis_rechnen", mit_merker)
    await P.betrieb_bis(await _welt(db, monkeypatch), P.START, BIS)
    engine, db2 = await _neue_db()
    try:
        P.UHR.ts = None
        w2 = await _welt(db2, monkeypatch)
        vor = G.zaehler()
        await P.betrieb_bis(w2, P.START, BIS)
        assert G.zaehler()["treffer"] == vor["treffer"] + 1
        assert w2.db.info["probe_merker"] == {("sensor.x", 1): 1793264400}
    finally:
        await db2.close()
        await engine.dispose()
    engine, db3 = await _neue_db()
    try:
        monkeypatch.setenv(G.SCHALTER, "pruefen")
        schalter.merker = False                                       # dieselbe Rechnung ohne den Merker
        P.UHR.ts = None
        with pytest.raises(AssertionError, match="probe_merker"):
            await P.betrieb_bis(await _welt(db3, monkeypatch), P.START, BIS)
    finally:
        await db3.close()
        await engine.dispose()


def test_sitzungsgebundener_merker_wird_nicht_kopiert():
    class Zeile:
        _sa_instance_state = object()

    assert G.info_kopie({"gut": {1: 2}}) == ([("gut", G._merker_kopie({1: 2}))], None)
    assert G.info_kopie({"gut": {}, "orm": [Zeile()]}) == ([], "'orm'")
