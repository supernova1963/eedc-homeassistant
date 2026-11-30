"""N14 — kein Netzabruf, während eedc die Schreibsperre der Datenbank hält.

**Anlass (Lab rc53, 30.11.2026).** «Wetterreihe nachziehen» (Werkbank-Operation ``wetter_backfill``) schrieb je Monat
und holte danach den nächsten; ab dem zweiten Monat hielt die Sitzung die Schreibsperre über jeden weiteren Abruf.
Winterborn 39 Monate ≈ 10 min, ``busy_timeout`` 30 s — im Journal 6 × «MQTT Energy Snapshot fehlgeschlagen: database
is locked», «Sensor-Snapshot fehlgeschlagen», «Prognose speichern fehlgeschlagen», «Aktivitätsprotokoll konnte nicht
geschrieben werden». Dieselbe Bauart hatten der nächtliche Wetter-Lückenschluss (Funktion und Job über alle Anlagen)
und der CSV-Import mit «Wetterdaten automatisch abrufen».

**Was jede Probe belegt:**

1. *Während jedes Abrufs ist die Datenbank frei* — die Attrappe des Wetterdienstes öffnet eine zweite Verbindung in
   dieselbe Datei und versucht ``BEGIN IMMEDIATE`` ohne Wartezeit. Vor dem Umbau scheitert das ab dem dritten Monat
   (der zweite Abruf läuft noch frei, erst sein Lesen der eigenen Messreihe schreibt die Vormonate weg).
2. *Das Ergebnis ist dasselbe wie vor dem Umbau* — Werte, Herkunft und Zähler stehen als feste Erwartung da; sie
   gelten für den alten wie den neuen Code (der Sprengsatz macht nur Klausel 1 rot).

Ersetzt wird nur der Netzabruf (``wetter.monatswerte.get_wetterdaten_multi``); die eigene Messreihe läuft echt.
Eine Datei-Datenbank mit WAL wie im Betrieb (``core/database.py``) — eine In-Memory-Datenbank kennt keine zweite
Verbindung. Kein Blick auf die echte Uhr: der Stichtag ist gestellt.

Schwesterdateien: ``test_wetter_nachzug_und_checker.py`` (der Nachzug fachlich) · ``test_wetter_lueckenschluss.py``
(der Lückenschluss fachlich) · ``test_wetterreihe_ein_lineal.py`` (der CSV-Import fragt dieselbe Auflösung).
"""
from __future__ import annotations

import csv
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from io import StringIO

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.core.database import Base
from backend.models.anlage import Anlage
from backend.models.monatsdaten import Monatsdaten
from backend.models.tages_energie_profil import TagesEnergieProfil

HEUTE = date(2026, 6, 15)
JAHR = 2026


class _FestesHeute(date):
    @classmethod
    def today(cls) -> date:
        return HEUTE


@pytest.fixture
async def datei_db(tmp_path):
    """Datei-SQLite mit den Pragmas des Betriebs; liefert ``(sitzungsfabrik, pfad)``."""
    pfad = tmp_path / "n14.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{pfad}")

    @event.listens_for(engine.sync_engine, "connect")
    def _pragmas(dbapi_connection, _record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=30000")
        cur.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    fabrik = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    try:
        yield fabrik, str(pfad)
    finally:
        await engine.dispose()


def _zweiter_schreiber_kommt_durch(pfad: str) -> bool:
    """Kann eine zweite Verbindung JETZT eine Schreib-Transaktion beginnen — ohne zu warten?"""
    con = sqlite3.connect(pfad, timeout=0, isolation_level=None)
    try:
        con.execute("BEGIN IMMEDIATE")
        con.execute("ROLLBACK")
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        con.close()


def _werte(monat: int) -> tuple[float, float, float]:
    return 10.0 * monat + 0.5, 100.0 + monat, monat + 0.3


@pytest.fixture
def wetterdienst(monkeypatch, datei_db):
    """Die Attrappe des Netzabrufs: Bright Sky liefert, März nur das langjährige Mittel; je Abruf die Sperr-Probe."""
    _, pfad = datei_db
    abrufe: list[tuple[int, int, bool]] = []

    async def attrappe(latitude, longitude, jahr, monat, provider="auto", land=None, **kw):  # noqa: ARG001
        abrufe.append((jahr, monat, _zweiter_schreiber_kommt_durch(pfad)))
        ghi, sonne, temp = _werte(monat)
        if monat == 3:
            return {"globalstrahlung_kwh_m2": 88.8, "sonnenstunden": 222.0, "datenquelle": "pvgis-tmy"}
        return {"globalstrahlung_kwh_m2": ghi, "sonnenstunden": sonne,
                "durchschnittstemperatur_c": temp, "datenquelle": "brightsky"}

    monkeypatch.setattr("backend.services.wetter.monatswerte.get_wetterdaten_multi", attrappe)
    monkeypatch.setattr("backend.services.repair_orchestrator.date", _FestesHeute)
    monkeypatch.setattr("backend.services.wetter.luecken.date", _FestesHeute)
    return abrufe


async def _anlage(db, monate: list[int], name: str = "N14") -> Anlage:
    a = Anlage(anlagenname=name, leistung_kwp=10.0, latitude=50.896149, longitude=7.533871,
               standort_land="DE", wetter_provider="auto")
    db.add(a)
    await db.flush()
    for monat in monate:
        db.add(Monatsdaten(anlage_id=a.id, jahr=JAHR, monat=monat, einspeisung_kwh=100.0, netzbezug_kwh=100.0))
    await db.commit()
    return a


async def _messreihe_februar(db, anlage_id: int) -> None:
    """Eigene Temperatur-Messreihe im Februar (5,0 °C) — dort trägt die Ø-Temperatur ``manual:form`` (N-426)."""
    for stunde in range(24):
        db.add(TagesEnergieProfil(anlage_id=anlage_id, datum=date(JAHR, 2, 10), stunde=stunde, temperatur_c=5.0))
    await db.commit()


async def _zeilen(fabrik, anlage_id: int) -> dict[int, tuple]:
    async with fabrik() as db:
        rows = (await db.execute(select(Monatsdaten).where(Monatsdaten.anlage_id == anlage_id))).scalars().all()
        return {
            md.monat: (md.globalstrahlung_kwh_m2, md.sonnenstunden, md.durchschnittstemperatur,
                       {f: (md.source_provenance or {}).get(f, {}).get("source")
                        for f in ("globalstrahlung_kwh_m2", "sonnenstunden", "durchschnittstemperatur")})
            for md in rows
        }


def _gesperrt(abrufe) -> list[str]:
    return [f"{j}-{m:02d}" for j, m, frei in abrufe if not frei]


BS = "external:brightsky"


# ══════════════════════════════════════════════════════════════════════════
# 1 · «Wetterreihe nachziehen» (repair_orchestrator._execute_wetter_backfill)
# ══════════════════════════════════════════════════════════════════════════


async def test_wetterreihe_nachziehen_haelt_keine_sperre_ueber_den_abruf(datei_db, wetterdienst):
    from backend.services.repair_orchestrator import (
        RepairOperationRequest, RepairOperationType, _execute_wetter_backfill,
    )

    fabrik, _ = datei_db
    async with fabrik() as db:
        a = await _anlage(db, [1, 2, 3, 4, 5])
        await _messreihe_februar(db, a.id)
    async with fabrik() as db:
        summary = await _execute_wetter_backfill(
            RepairOperationRequest(anlage_id=a.id, operation=RepairOperationType.WETTER_BACKFILL, params={}), db,
        )

    assert len(wetterdienst) == 5
    assert _gesperrt(wetterdienst) == [], "N14: während eines Netzabrufs hält der Nachzug die Schreibsperre"
    assert summary == {
        "monate_gesamt": 5, "monate_geschrieben": 4, "felder_geschrieben": 12,
        "monate_ohne_messende_quelle": 1, "ohne_messende_quelle": ["2026-03"],
        "je_quelle": {BS: 4}, "fehler": [],
    }
    zeilen = await _zeilen(fabrik, a.id)
    for monat in (1, 4, 5):
        assert zeilen[monat] == (*_werte(monat), {"globalstrahlung_kwh_m2": BS, "sonnenstunden": BS,
                                                   "durchschnittstemperatur": BS})
    assert zeilen[2] == (20.5, 102.0, 5.0, {"globalstrahlung_kwh_m2": BS, "sonnenstunden": BS,
                                             "durchschnittstemperatur": "manual:form"})
    assert zeilen[3] == (None, None, None, {"globalstrahlung_kwh_m2": None, "sonnenstunden": None,
                                             "durchschnittstemperatur": None})


async def test_wetterreihe_nachziehen_ueberschreibt_keinen_wert_der_waehrend_der_abrufe_kam(
    datei_db, wetterdienst, monkeypatch,
):
    """Die Zeile wird vor dem Schreiben neu gelesen. Die Herkunft steht in EINER JSON-Spalte je Zeile
    (``source_provenance``); schriebe der Nachzug den Stand von vor den Abrufen zurück, verlöre die Zeile die Herkunft,
    die ein anderer Schreiber (etwa der Monatsabschluss) während der nun freien Minuten gespeichert hat."""
    from backend.services.repair_orchestrator import (
        RepairOperationRequest, RepairOperationType, _execute_wetter_backfill,
    )

    fabrik, pfad = datei_db
    async with fabrik() as db:
        a = await _anlage(db, [1, 2])

    import backend.services.wetter.monatswerte as mw
    original = mw.get_wetterdaten_multi

    async def mit_fremdem_schreiber(latitude, longitude, jahr, monat, **kw):
        if monat == 2:
            con = sqlite3.connect(pfad, timeout=0)
            con.execute("UPDATE monatsdaten SET netzbezug_kwh=111.0, source_provenance="
                        "'{\"netzbezug_kwh\": {\"source\": \"manual:form\", \"writer\": \"fremd\"}}' WHERE monat=1")
            con.commit()
            con.close()
        return await original(latitude, longitude, jahr, monat, **kw)

    monkeypatch.setattr(mw, "get_wetterdaten_multi", mit_fremdem_schreiber)
    async with fabrik() as db:
        await _execute_wetter_backfill(
            RepairOperationRequest(anlage_id=a.id, operation=RepairOperationType.WETTER_BACKFILL, params={}), db,
        )
        await db.commit()
    async with fabrik() as db:
        md = (await db.execute(select(Monatsdaten).where(Monatsdaten.monat == 1))).scalar_one()
        assert md.netzbezug_kwh == 111.0
        assert md.source_provenance["netzbezug_kwh"]["writer"] == "fremd"
        assert md.source_provenance["globalstrahlung_kwh_m2"]["source"] == BS
        assert md.globalstrahlung_kwh_m2 == 10.5


# ══════════════════════════════════════════════════════════════════════════
# 2 · Nächtlicher Lückenschluss (wetter/luecken.py + scheduler.wetter_luecken_job)
# ══════════════════════════════════════════════════════════════════════════


async def test_lueckenschluss_haelt_keine_sperre_ueber_den_abruf(datei_db, wetterdienst):
    from backend.services.wetter.luecken import schliesse_wetter_luecken

    fabrik, _ = datei_db
    async with fabrik() as db:
        a = await _anlage(db, [1, 2, 3, 4])
    async with fabrik() as db:
        anlage = await db.get(Anlage, a.id)
        ergebnis = await schliesse_wetter_luecken(db, anlage, HEUTE)
        await db.commit()

    assert len(wetterdienst) == 4
    assert _gesperrt(wetterdienst) == [], "N14: während eines Netzabrufs hält der Lückenschluss die Schreibsperre"
    assert (ergebnis.monate_mit_luecke, ergebnis.abrufe, ergebnis.monate_gefuellt, ergebnis.felder_gefuellt,
            ergebnis.ohne_messende_quelle, ergebnis.fehler) == (4, 4, 3, 9, ["2026-03"], [])
    zeilen = await _zeilen(fabrik, a.id)
    for monat in (1, 2, 4):
        assert zeilen[monat] == (*_werte(monat), {"globalstrahlung_kwh_m2": BS, "sonnenstunden": BS,
                                                   "durchschnittstemperatur": BS})
    assert zeilen[3][:3] == (None, None, None)


async def test_lueckenschluss_fuellt_nur_was_nach_den_abrufen_noch_leer_ist(datei_db, wetterdienst, monkeypatch):
    """«Nur Lücken, nie überschreiben»: trägt jemand während der Abrufe einen Wert ein, ist das keine Lücke mehr."""
    from backend.services.wetter.luecken import schliesse_wetter_luecken

    fabrik, pfad = datei_db
    async with fabrik() as db:
        a = await _anlage(db, [1, 2])

    import backend.services.wetter.monatswerte as mw
    original = mw.get_wetterdaten_multi

    async def mit_fremdem_schreiber(latitude, longitude, jahr, monat, **kw):
        if monat == 2:
            con = sqlite3.connect(pfad, timeout=0)
            con.execute("UPDATE monatsdaten SET globalstrahlung_kwh_m2=77.7 WHERE monat=1")
            con.commit()
            con.close()
        return await original(latitude, longitude, jahr, monat, **kw)

    monkeypatch.setattr(mw, "get_wetterdaten_multi", mit_fremdem_schreiber)
    async with fabrik() as db:
        anlage = await db.get(Anlage, a.id)
        ergebnis = await schliesse_wetter_luecken(db, anlage, HEUTE)
        await db.commit()

    zeilen = await _zeilen(fabrik, a.id)
    assert zeilen[1][:3] == (77.7, _werte(1)[1], _werte(1)[2])
    assert ergebnis.felder_gefuellt == 5


async def test_lueckenschluss_job_committet_je_anlage(datei_db, wetterdienst, monkeypatch):
    """Zwei Anlagen mit je EINER Lücke: in der Funktion liegt kein Abruf hinter einem Schreiben — die Sperre über den
    Abruf der zweiten Anlage entstünde nur, wenn der Job die erste Anlage nicht vorher committet."""
    from backend.services.scheduler import wetter_luecken_job

    fabrik, _ = datei_db
    async with fabrik() as db:
        a1 = await _anlage(db, [1], "Erste")
        a2 = await _anlage(db, [2], "Zweite")

    @asynccontextmanager
    async def sitzung():
        async with fabrik() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    monkeypatch.setattr("backend.core.database.get_session", sitzung)
    await wetter_luecken_job()

    assert [(j, m) for j, m, _ in wetterdienst] == [(JAHR, 1), (JAHR, 2)]
    assert _gesperrt(wetterdienst) == [], "N14: der Job hält die Sperre der ersten Anlage über den Abruf der zweiten"
    assert (await _zeilen(fabrik, a1.id))[1][:3] == _werte(1)
    assert (await _zeilen(fabrik, a2.id))[2][:3] == _werte(2)


# ══════════════════════════════════════════════════════════════════════════
# 3 · CSV-Import mit «Wetterdaten automatisch abrufen» (import_export/csv_operations.py)
# ══════════════════════════════════════════════════════════════════════════


class _Upload:
    def __init__(self, text: str) -> None:
        self._data = text.encode("utf-8")

    async def read(self) -> bytes:
        return self._data


def _csv(zeilen: list[list]) -> str:
    out = StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["Jahr", "Monat", "Einspeisung_kWh", "Netzbezug_kWh", "Globalstrahlung_kWh_m2", "Sonnenstunden"])
    for z in zeilen:
        w.writerow(z)
    return out.getvalue()


async def test_csv_import_holt_das_wetter_ohne_sperre(datei_db, wetterdienst):
    from backend.api.routes.import_export.csv_operations import import_csv

    fabrik, _ = datei_db
    async with fabrik() as db:
        a = await _anlage(db, [5])   # Mai liegt schon vor — ohne Haken übersprungen, also auch nicht gefragt
    datei = _csv([
        [JAHR, 1, "500", "200", "", ""],
        [JAHR, 2, "510", "210", "", ""],
        [JAHR, 3, "abc", "220", "", ""],        # Zeile scheitert vor dem Wetter — wird nicht gefragt
        [JAHR, 4, "530", "230", "123,4", ""],   # Zelle gefüllt — kein Abruf
        [JAHR, 5, "540", "240", "", ""],
        [JAHR, 6, "550", "250", "", ""],
    ])
    async with fabrik() as db:
        ergebnis = await import_csv(anlage_id=a.id, file=_Upload(datei), ueberschreiben=False, auto_wetter=True, db=db)
        await db.commit()

    assert [(j, m) for j, m, _ in wetterdienst] == [(JAHR, 1), (JAHR, 2), (JAHR, 6)]
    assert _gesperrt(wetterdienst) == [], "N14: der CSV-Import hält die Sperre über den Wetterabruf"
    assert (ergebnis.importiert, ergebnis.uebersprungen, len(ergebnis.fehler)) == (4, 1, 1)
    zeilen = await _zeilen(fabrik, a.id)
    assert zeilen[1][:2] == _werte(1)[:2] and zeilen[2][:2] == _werte(2)[:2] and zeilen[6][:2] == _werte(6)[:2]
    assert zeilen[4][:2] == (123.4, None)
    assert 3 not in zeilen and zeilen[5][:2] == (None, None)
