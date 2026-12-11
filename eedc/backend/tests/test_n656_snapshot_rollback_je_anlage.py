"""N-656 — Snapshot-Job: ein DB-Fehler bei EINER Anlage nimmt den anderen ihre Stunde nicht mehr.

Alle Anlagen laufen in EINER Sitzung; ``snapshot_anlage`` flusht nur, committet wird am Ende von ``get_session``.
Bis 10.10.2026 stand um den Aufruf ein ``try`` ohne Rollback: scheiterte das Speichern einer Anlage (z. B. „database
is locked"), blieb die Sitzung im Zustand „Rollback ausstehend" — jede folgende Anlage scheiterte, der Commit auch, und
die Stunde fehlte für ALLE Anlagen, auch für die davor geschriebenen (Analyse 10.10., Minimalfall). Mit HA heilt die
Lesekaskade das aus der Statistik; MQTT-Stunden sind Live-Werte und kommen nicht wieder (Entscheid Gernot 10.10.2026:
Rollback dort, wo die Daten nicht wiederherstellbar sind). Jetzt: ein SAVEPOINT je Anlage.

Gehalten wird an drei Anlagen, die mittlere wirft beim Flush eine echte ``IntegrityError`` (Unique-Bedingung von
``sensor_snapshots``):

1. Stundenlauf ``sensor_snapshot_job``: die erste und die dritte Anlage haben ihren Snapshot; der Fehler steht im
   Aktivitätsprotokoll (Kategorie ``scheduler``, ``erfolg`` falsch, Anlage 2).
2. Startlauf ``sensor_snapshot_startup_recovery`` (der einzige Nachtrag der MQTT-Stunden einer Neustart-Lücke): die
   erste und die dritte Anlage haben alle sieben nachgeholten Stunden; er stößt keinen Publish an.

Dazu an derselben Welt der zweite Publish nach dem Stundenlauf (Entscheid Gernot 9./10.12.2026): der Stundenlauf stößt
``mqtt_auto_publish_job`` nach dem Commit seiner Sitzung an und wartet nicht auf ihn.
"""

from __future__ import annotations

import asyncio
import shutil
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.models.activity_log import ActivityLog
from backend.models.anlage import Anlage
from backend.models.sensor_snapshot import SensorSnapshot
from backend.tests import pv_achse_matrix as mx

from backend.tests.hintergrund_aufgaben import hintergrund_abwarten


@pytest.fixture
async def drei_anlagen():
    """``(sitzungen, [id1, id2, id3])`` — Datei-DB (SAVEPOINT wie im Produkt), drei Anlagen ohne Zuordnung."""
    verz = tempfile.mkdtemp(prefix="eedc-n656-")
    engine, db = await mx._neue_db(f"{verz}/x.db")
    await db.close()
    macher = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    @asynccontextmanager
    async def sitzungen():
        # dieselbe Form wie `core.database.get_session`: Commit am Ende, Rollback bei Fehler
        async with macher() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    async with sitzungen() as s:
        anlagen = [Anlage(anlagenname=f"A{i}", leistung_kwp=5.0) for i in (1, 2, 3)]
        s.add_all(anlagen)
        await s.flush()
        ids = [a.id for a in anlagen]
    try:
        yield sitzungen, ids
    finally:
        await engine.dispose()
        shutil.rmtree(verz, ignore_errors=True)


def _falscher_schreiber(kaputt_id: int):
    """Ersatz für ``snapshot_anlage``: schreibt einen Zählerstand und flusht; bei ``kaputt_id`` zweimal denselben
    Schlüssel — der Flush wirft eine echte ``IntegrityError`` in der gemeinsamen Sitzung."""
    async def schreibe(db, anlage, zeitpunkt=None, **_):
        db.add(SensorSnapshot(anlage_id=anlage.id, sensor_key="basis:einspeisung", zeitpunkt=zeitpunkt,
                              wert_kwh=100.0, quelle="mqtt_inbound"))
        if anlage.id == kaputt_id:
            db.add(SensorSnapshot(anlage_id=anlage.id, sensor_key="basis:einspeisung", zeitpunkt=zeitpunkt,
                                  wert_kwh=100.0, quelle="mqtt_inbound"))
        await db.flush()
        return 1
    return schreibe


async def _snapshots_je_anlage(sitzungen) -> dict[int, int]:
    async with sitzungen() as s:
        rows = (await s.execute(
            select(SensorSnapshot.anlage_id, func.count()).group_by(SensorSnapshot.anlage_id)
        )).all()
    return {aid: n for aid, n in rows}


async def test_stundenlauf_zweite_anlage_wirft_die_anderen_behalten_ihren_snapshot(drei_anlagen, monkeypatch):
    import backend.core.database as dbmod
    import backend.services.sensor_snapshot_service as sss
    from backend.services import prognose_staende as ps
    from backend.services import scheduler
    from backend.services.kanal import nachfuellen as nf

    sitzungen, (a1, a2, a3) = drei_anlagen
    monkeypatch.setattr(dbmod, "get_session", sitzungen)
    monkeypatch.setattr(sss, "snapshot_anlage", _falscher_schreiber(a2))
    monkeypatch.setattr(nf, "nachfuellen_anstossen", lambda: None)
    monkeypatch.setattr(ps, "_ANSTOSS", None)                   # Prognose-Mitschrift: angestoßen, Wartezeit gestellt
    monkeypatch.setattr(ps, "WARTE_SPANNE_S", (0.0, 0.0))

    await scheduler.sensor_snapshot_job()

    assert await _snapshots_je_anlage(sitzungen) == {a1: 1, a3: 1}
    async with sitzungen() as s:
        fehler = (await s.execute(
            select(ActivityLog.anlage_id).where(
                ActivityLog.kategorie == "scheduler", ActivityLog.erfolg.is_(False),
            )
        )).scalars().all()
    assert a2 in fehler
    await hintergrund_abwarten()          # die gestarteten Hintergrund-Läufe (auch die Mitschrift) vor dem Abbau abwarten (H-A1)


async def test_startlauf_zweite_anlage_wirft_die_anderen_behalten_ihre_stunden(drei_anlagen, monkeypatch):
    import backend.core.database as dbmod
    import backend.services.energie_profil_service as eps
    import backend.services.sensor_snapshot_service as sss
    from backend.services import prognose_staende as ps
    from backend.services import scheduler

    async def null(*_a, **_k):
        return 0

    sitzungen, (a1, a2, a3) = drei_anlagen
    angestossen: list = []
    monkeypatch.setattr(scheduler, "zweiter_publish_anstossen", lambda: angestossen.append(1))
    monkeypatch.setattr(ps, "staende_anstossen", lambda z: angestossen.append(("mitschrift", z)))
    monkeypatch.setattr(scheduler, "mqtt_auto_publish_job", lambda **kw: angestossen.append(kw))
    monkeypatch.setattr(dbmod, "get_session", sitzungen)
    monkeypatch.setattr(sss, "snapshot_anlage", _falscher_schreiber(a2))
    monkeypatch.setattr(sss, "live_snapshot_if_missing", null)
    monkeypatch.setattr(sss, "snapshot_anlage_5min", null)
    monkeypatch.setattr(eps, "aggregate_today_all", null)

    await scheduler.sensor_snapshot_startup_recovery()

    assert await _snapshots_je_anlage(sitzungen) == {a1: 7, a3: 7}
    assert angestossen == [], "der Startlauf stößt weder Publish noch Prognose-Mitschrift an"


async def test_stundenlauf_stoesst_den_zweiten_publish_nach_dem_commit_an(drei_anlagen, monkeypatch):
    """Takt 60: der Stundenlauf stößt den Publish-Job genau einmal an (``protokoll_bei_erfolg=False``), NACH dem Commit
    seiner Sitzung, und endet, bevor der Publish endet; läuft der vorige noch, entfällt der zweite. Gegenproben im selben
    Test: Anstoß in der Sitzung ⇒ die Reihenfolge zeigt ihn vor dem Commit · ein abgewarteter Publish hinge (die Aufgabe
    endet nicht ohne ``halt``) · Takt 5 und Takt 120 in einer ungeraden Stunde ⇒ kein Anstoß.
    Dazu die Prognose-Mitschrift («App: Prognose-Seiten» C2, F-7): jeder Lauf stößt sie genau einmal an, mit der eben
    geschriebenen Stunde, nach dem Commit seiner Sitzung (gestellt — ihre Aufgabe prüft ``test_prognose_staende.py``)."""
    import backend.core.database as dbmod
    import backend.services.kanal.schreiber as ksch
    import backend.services.sensor_snapshot_service as sss
    from backend.core.config import settings as app_settings
    from backend.services import prognose_staende as ps
    from backend.services import scheduler
    from backend.services.kanal import nachfuellen as nf
    from backend.services.zuordnung_wechsel import korrektur_lauf as kl

    sitzungen, ids = drei_anlagen
    reihenfolge: list = []
    mitschrift: list = []
    gesehen: list = []
    halt = asyncio.Event()
    uhr = {"jetzt": datetime(2026, 12, 10, 12, 5)}

    class _Uhr(datetime):
        @classmethod
        def now(cls, tz=None):  # noqa: D102
            return uhr["jetzt"]

    @asynccontextmanager
    async def mit_marke():
        async with sitzungen() as s:
            yield s
        reihenfolge.append("commit")

    def spion(**kw):
        reihenfolge.append(("anstoss", kw))

        async def lauf():
            gesehen.append(await _snapshots_je_anlage(sitzungen))
            await halt.wait()
        return lauf()

    monkeypatch.setattr(dbmod, "get_session", mit_marke)
    monkeypatch.setattr(sss, "snapshot_anlage", _falscher_schreiber(kaputt_id=-1))
    monkeypatch.setattr(nf, "nachfuellen_anstossen", lambda: None)
    monkeypatch.setattr(kl, "offene_anstossen", lambda: None)
    monkeypatch.setattr(scheduler, "datetime", _Uhr)
    monkeypatch.setattr(scheduler, "mqtt_auto_publish_job", spion)
    monkeypatch.setattr(scheduler, "_ZWEITER_PUBLISH", None)
    monkeypatch.setattr(app_settings, "mqtt_publish_interval", 60)
    monkeypatch.setattr(ps, "staende_anstossen", lambda z: mitschrift.append((z, list(reihenfolge))))

    anstoss = ("anstoss", {"protokoll_bei_erfolg": False})
    await asyncio.wait_for(scheduler.sensor_snapshot_job(), 10)
    aufgabe = scheduler._ZWEITER_PUBLISH
    assert reihenfolge == ["commit", anstoss]
    assert mitschrift == [(datetime(2026, 12, 10, 12), ["commit", anstoss])], "Mitschrift: einmal, nach dem Commit"
    assert aufgabe is not None and not aufgabe.done(), "der Stundenlauf endet, bevor der Publish endet"
    with pytest.raises(asyncio.TimeoutError):           # Gegenprobe: abgewartet hinge der Stundenlauf hier
        await asyncio.wait_for(asyncio.shield(aufgabe), 0.05)

    reihenfolge.clear()                                    # läuft der vorige Publish noch, entfällt der zweite
    uhr["jetzt"] = datetime(2026, 12, 10, 13, 5)
    await scheduler.sensor_snapshot_job()
    assert reihenfolge == ["commit"] and scheduler._ZWEITER_PUBLISH is aufgabe
    halt.set()
    await aufgabe
    assert gesehen == [{i: 1 for i in ids}], "der Publish sieht die geschriebene Stunde"

    for takt, jetzt in ((5, datetime(2026, 12, 10, 14, 5)), (120, datetime(2026, 12, 10, 15, 5))):
        reihenfolge.clear()                                # Gegenproben: kein zweiter Publish
        uhr["jetzt"] = jetzt
        monkeypatch.setattr(app_settings, "mqtt_publish_interval", takt)
        await scheduler.sensor_snapshot_job()
        assert reihenfolge == ["commit"], f"Takt {takt}: {reihenfolge}"

    reihenfolge.clear()                                    # Gegenprobe: Anstoß in der Sitzung ⇒ vor dem Commit
    uhr["jetzt"] = datetime(2026, 12, 10, 16, 5)
    monkeypatch.setattr(app_settings, "mqtt_publish_interval", 60)
    echt = ksch.schreibe_kanaele_im_stundenlauf

    async def in_der_sitzung(db, anlage, zeitpunkt):
        scheduler.zweiter_publish_anstossen()
        return await echt(db, anlage, zeitpunkt)

    monkeypatch.setattr(ksch, "schreibe_kanaele_im_stundenlauf", in_der_sitzung)
    await scheduler.sensor_snapshot_job()
    assert reihenfolge[0] == anstoss and reihenfolge != ["commit", anstoss]
    await scheduler._ZWEITER_PUBLISH
    assert [z.hour for z, _ in mitschrift] == [12, 13, 14, 15, 16] and all("commit" in r for _, r in mitschrift)
