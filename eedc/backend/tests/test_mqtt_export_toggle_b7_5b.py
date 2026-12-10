"""B7-5b — Export-Toggle (Auto-Publish) als DB-Einstellung.

Datenquellen-V4 §2g: EIN Broker, zwei Richtungen. Die Export-Richtung war bis
hierher ausschließlich ENV-gesteuert (`MQTT_AUTO_PUBLISH`/`MQTT_ENABLED`) und für
Standalone-Nutzer damit unerreichbar. Jetzt: DB-Toggle (`mqtt_export`), ENV nur
noch Fallback für Bestandsinstallationen.

Der riskante Teil ist der **Scheduler**: der Job wurde früher nur registriert,
wenn die ENV-Flags beim Boot passten. Ein DB-Toggle hätte so erst nach einem
Neustart gewirkt. Jetzt wird der Job immer registriert und prüft zur Laufzeit —
diese Tests pinnen „läuft" und „skippt".
"""

from contextlib import asynccontextmanager

import pytest
from sqlalchemy import select

from backend.core.config import settings as app_settings
from backend.models.anlage import Anlage
from backend.models.settings import Settings as SettingsModel
from backend.services.mqtt_broker_settings import (
    MQTT_EXPORT_SETTINGS_KEY,
    MQTT_SETTINGS_KEY,
    auto_publish_aktiv,
    broker_aktiviert,
    export_aktiviert,
    import_aktiviert,
)


async def _setze(db, key: str, value: dict) -> None:
    row = (
        await db.execute(select(SettingsModel).where(SettingsModel.key == key))
    ).scalar_one_or_none()
    if row:
        row.value = value
    else:
        db.add(SettingsModel(key=key, value=value))
    await db.commit()


# ── export_aktiviert: DB vor ENV ────────────────────────────────────────────

async def test_db_toggle_schlaegt_env(db, monkeypatch):
    """Der DB-Toggle ist die Wahrheit — auch gegen ein aktives ENV-Flag."""
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", True, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", True, raising=False)

    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": False})
    assert await export_aktiviert(db) is False

    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": True})
    assert await export_aktiviert(db) is True


async def test_db_toggle_an_trotz_env_aus(db, monkeypatch):
    """Standalone-Fall: ohne ENV-Flags war der Export bisher gar nicht aktivierbar."""
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", False, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)

    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": True})
    assert await export_aktiviert(db) is True


# ── Export-Default: HA-Verbindung + Broker (B7-5d) ──────────────────────────
# Gernot 2026-07-16: „Besteht eine Verbindung zu HA (Supervisor oder remote mit
# LL-Token), dann ist das Publishen der Autodiscovery-Topics und der Werte
# Pflicht." Ohne HA nimmt niemand die Discovery-Entitäten auf → aus.

@pytest.mark.parametrize("kind", ["ha_app", "ha_connector"])
async def test_default_export_an_bei_ha_und_broker(db, monkeypatch, kind):
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", False, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)
    await _ha_verbindung(monkeypatch, kind)
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": False, "host": "nas", "port": 1883})

    assert await export_aktiviert(db) is True


async def test_default_export_aus_ohne_ha(db, monkeypatch):
    """Ohne HA gibt es keinen Empfänger für die Discovery-Entitäten."""
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)
    await _ha_verbindung(monkeypatch, None)
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": True, "host": "nas", "port": 1883})

    assert await export_aktiviert(db) is False


async def test_default_export_aus_ohne_broker(db, monkeypatch):
    """HA da, aber gar kein Broker hinterlegt → nichts zu publizieren."""
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)
    await _ha_verbindung(monkeypatch, "ha_app")

    assert await export_aktiviert(db) is False


async def test_addon_mqtt_env_zaehlt_als_broker(db, monkeypatch):
    """M-B-Entscheid (2026-06-10) bleibt inhaltlich: im Add-on ist Supervisor da,
    und MQTT_ENABLED erfüllt „Broker hinterlegt" → Export an. Nur der Weg dahin
    ist jetzt die Default-Regel statt eines ENV-Sonderfalls."""
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", False, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", True, raising=False)
    await _ha_verbindung(monkeypatch, "ha_app")

    assert await export_aktiviert(db) is True


async def test_db_eintrag_ohne_enabled_faellt_auf_default(db, monkeypatch):
    """Ein Eintrag ohne `enabled`-Schlüssel ist keine Aussage → Default entscheidet."""
    await _ha_verbindung(monkeypatch, "ha_app")
    await _setze(db, MQTT_SETTINGS_KEY, {"host": "nas"})
    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {})

    assert await export_aktiviert(db) is True


# ── auto_publish_aktiv: Verbindung UND Richtung ─────────────────────────────

@pytest.mark.parametrize(
    "imp, export, erwartet",
    [
        (True, True, True),
        (True, False, False),
        # B7-5c: „nur Export" MUSS publizieren — das ist der Default der HA App
        # (Import über HA-Sensoren, MQTT nur zum Publizieren). Hing der Export am
        # Import-Schalter, wäre genau dieser Zustand unmöglich.
        (False, True, True),
        (False, False, False),
    ],
)
async def test_auto_publish_haengt_nur_an_der_export_richtung(db, monkeypatch, imp, export, erwartet):
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", False, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": imp, "host": "h", "port": 1883})
    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": export})

    assert await auto_publish_aktiv(db) is erwartet


# ── B7-5c: Richtungen getrennt + Default-Regel ──────────────────────────────

@pytest.mark.parametrize(
    "imp, export, erwartet",
    [(False, False, False), (True, False, True), (False, True, True), (True, True, True)],
)
async def test_broker_aktiviert_ist_mindestens_eine_richtung(db, monkeypatch, imp, export, erwartet):
    """Die Verbindung hat keinen eigenen Schalter — sie gilt als genutzt, sobald
    eine Richtung an ist (sonst wären widersprüchliche Zustände klickbar)."""
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", False, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": imp, "host": "h", "port": 1883})
    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": export})

    assert await broker_aktiviert(db) is erwartet


async def _ha_verbindung(monkeypatch, kind):
    """Patcht die HA-Verbindungs-Auflösung (Supervisor/Connector/keine)."""
    async def fake(_db):
        return ("http://ha/api", "tok", kind) if kind else (None, None, None)

    monkeypatch.setattr(
        "backend.services.ha_connection.resolve_ha_connection", fake, raising=False
    )


@pytest.mark.parametrize("kind", ["ha_app", "ha_connector"])
async def test_default_import_aus_wenn_ha_vorhanden(db, monkeypatch, kind):
    """Gernot-Weiche 2026-07-16: HA App ODER HA Connector → Import per Default AUS,
    damit die Fläche nur HA-Sensor + Keine anbietet. Schlägt sogar ein aktives
    ENV-Flag — dort war MQTT_ENABLED immer schon der Export-Schalter (M-B)."""
    monkeypatch.setattr(app_settings, "mqtt_enabled", True, raising=False)
    await _ha_verbindung(monkeypatch, kind)

    assert await import_aktiviert(db) is False


async def test_default_import_an_wenn_gar_keine_ha(db, monkeypatch):
    """Ohne HA ist MQTT der einzige Weg → Import an (F2: „Standalone ohne HA → nur MQTT")."""
    monkeypatch.setattr(app_settings, "mqtt_enabled", True, raising=False)
    await _ha_verbindung(monkeypatch, None)

    assert await import_aktiviert(db) is True


async def test_expliziter_eintrag_schlaegt_die_default_regel(db, monkeypatch):
    """Der Ausnahmefall, den Gernot benannt hat: HA App, aber ein Gerät hängt nicht
    in HA → Nutzer schaltet den Import an. Das muss halten."""
    await _ha_verbindung(monkeypatch, "ha_app")
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": True, "host": "h", "port": 1883})

    assert await import_aktiviert(db) is True


# ── Scheduler: Registrierung entkoppelt, Aktiv-Check im Job ─────────────────

async def test_job_immer_registriert_auch_ohne_env(monkeypatch):
    """Kern von B7-5b: die Registrierung darf NICHT mehr an der Einstellung hängen,
    sonst wirkt der DB-Toggle erst nach einem Neustart."""
    from backend.services.scheduler import EEDCScheduler

    monkeypatch.setattr(app_settings, "mqtt_auto_publish", False, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)

    scheduler = EEDCScheduler()
    assert scheduler.start(), "Scheduler-Start fehlgeschlagen (APScheduler fehlt?)"
    try:
        assert scheduler._scheduler.get_job("mqtt_auto_publish") is not None, (
            "Job muss immer registriert sein — der Aktiv-Check läuft im Job"
        )
    finally:
        scheduler._scheduler.shutdown(wait=False)


async def _job_laeuft(db, monkeypatch) -> bool:
    """Führt den Job aus und meldet, ob er bis zum Publish durchlief.

    Der Job holt sich seine Session selbst über `get_session()` — ohne diesen
    Patch liefe er an der Test-DB vorbei und die Skip-Tests wären grün, ohne
    irgendetwas zu beweisen. Die `anlage` ist nötig, damit „läuft" überhaupt zu
    einem Publish-Aufruf führt.
    """
    from backend.services import scheduler as sched_mod

    db.add(Anlage(anlagenname="Test", leistung_kwp=10.0))
    await db.commit()

    @asynccontextmanager
    async def fake_session():
        yield db

    monkeypatch.setattr("backend.core.database.get_session", fake_session, raising=False)

    aufrufe: list[int] = []

    async def fake_publish(_db, anlage):
        aufrufe.append(anlage.id)
        return {"available": True, "no_data": False, "success": 1, "failed": 0, "errors": []}

    monkeypatch.setattr(
        "backend.services.ha_mqtt_sync.publish_anlage_sensors", fake_publish, raising=False
    )
    await sched_mod.mqtt_auto_publish_job()
    return bool(aufrufe)


async def test_job_skippt_bei_export_aus(db, monkeypatch):
    """Der Toggle wirkt zur Laufzeit — ohne Neustart."""
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", True, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", True, raising=False)
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": True, "host": "h", "port": 1883})
    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": False})

    assert await _job_laeuft(db, monkeypatch) is False


async def test_job_publiziert_bei_nur_export(db, monkeypatch):
    """„nur Export" = der Default-Zustand der HA App (Import über HA-Sensoren,
    MQTT ausschließlich zum Publizieren). Der Job MUSS hier laufen — hinge er am
    Import-Schalter, wäre genau dieser Zustand tot (B7-5c, Gernot-Korrektur)."""
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", True, raising=False)
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": False, "host": "h", "port": 1883})
    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": True})

    assert await _job_laeuft(db, monkeypatch) is True


async def test_job_publiziert_bei_beiden_an(db, monkeypatch):
    """Gegenprobe zu den Skip-Tests: ohne sie beweisen die nichts (ein Job, der
    immer skippt, bestünde sie auch)."""
    monkeypatch.setattr(app_settings, "mqtt_auto_publish", False, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": True, "host": "h", "port": 1883})
    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": True})

    assert await _job_laeuft(db, monkeypatch) is True


# ── Zweiter Publish nach dem Stundenlauf (Entscheid Gernot 9./10.12.2026) ───
# Der Publish zur vollen Stunde läuft um H:00:05, der Stundenlauf schreibt die abgelaufene Stunde um H:05 — der
# Stundenlauf stößt den Job deshalb noch einmal an, wenn eedc in dieser Stunde zur vollen Stunde veröffentlicht hat.

#: Takt (Minuten) → Stunden je Tag mit zweitem Publish (= zusätzliche Veröffentlichungen je Tag).
_ZWEITE_JE_TAG = {5: 0, 6: 24, 10: 24, 12: 24, 15: 24, 20: 24, 25: 0, 30: 24, 60: 24, 90: 0, 120: 12, 180: 8,
                  240: 6, 480: 3, 720: 2, 1440: 1}


def test_zweiter_publish_faellig_takt_mal_stunde():
    """Tabelle Takt × Stunde; deckungsgleich mit ``publish_takt_trigger``: ein zweiter Publish genau in den Stunden, in
    denen der Takt-Publish um H:00:05 feuert — außer bei Takt 5 (der nächste Takt-Publish kommt um H:10:05)."""
    from datetime import datetime, timedelta

    from apscheduler.triggers.cron import CronTrigger

    from backend.services.scheduler import publish_takt_trigger, zweiter_publish_faellig

    for takt, erwartet in _ZWEITE_JE_TAG.items():
        stunden = [h for h in range(24) if zweiter_publish_faellig(takt, h)]
        assert len(stunden) == erwartet, f"Takt {takt}: {stunden}"
        trig = publish_takt_trigger(takt)
        zur_vollen = []
        for h in range(24 if isinstance(trig, CronTrigger) else 0):     # ein IntervalTrigger hat keine Uhr
            punkt = datetime(2026, 12, 10, h, 0, 5, tzinfo=trig.timezone)
            if trig.get_next_fire_time(None, punkt - timedelta(seconds=10)) == punkt:
                zur_vollen.append(h)
        assert stunden == ([] if takt <= 5 else zur_vollen), f"Takt {takt}: {stunden} gegen Trigger {zur_vollen}"
    assert [h for h in range(24) if zweiter_publish_faellig(120, h)] == list(range(0, 24, 2))
    assert [h for h in range(24) if zweiter_publish_faellig(720, h)] == [0, 12]
    assert [h for h in range(24) if zweiter_publish_faellig(1440, h)] == [0]


async def _welt_fuer_den_job(db, monkeypatch, publish) -> list:
    """Anlage, Export an, Sitzung des Jobs auf die Test-DB, ``publish_anlage_sensors`` ersetzt; die Zeilen, die der Job
    ins Aktivitäts-Protokoll schreiben will, landen in der zurückgegebenen Liste."""
    from backend.services import scheduler as sched_mod

    monkeypatch.setattr(app_settings, "mqtt_auto_publish", False, raising=False)
    monkeypatch.setattr(app_settings, "mqtt_enabled", False, raising=False)
    await _setze(db, MQTT_SETTINGS_KEY, {"enabled": False, "host": "h", "port": 1883})
    await _setze(db, MQTT_EXPORT_SETTINGS_KEY, {"enabled": True})
    db.add(Anlage(anlagenname="Test", leistung_kwp=10.0))
    await db.commit()

    @asynccontextmanager
    async def fake_session():
        yield db

    protokoll: list = []

    async def fake_log(**kw):
        protokoll.append((kw["aktion"], kw["erfolg"]))

    monkeypatch.setattr("backend.core.database.get_session", fake_session, raising=False)
    monkeypatch.setattr("backend.services.ha_mqtt_sync.publish_anlage_sensors", publish, raising=False)
    monkeypatch.setattr(sched_mod, "log_activity", fake_log)
    monkeypatch.setattr(sched_mod, "_PUBLISH_LAEUFT", False)
    return protokoll


async def test_zweiter_lauf_schreibt_nur_bei_fehler_ins_protokoll(db, monkeypatch):
    """F-3: der zweite Lauf (``protokoll_bei_erfolg=False``) schreibt keine Zeile, wenn kein Sensor fehlschlug, sonst die
    Zeile wie der Takt-Lauf; der Takt-Lauf (Aufruf des Zeitplaners ohne Argument) schreibt sie immer."""
    from backend.services import scheduler as sched_mod

    fehl = {"n": 0}

    async def publish(_db, anlage):
        return {"available": True, "no_data": False, "success": 3, "failed": fehl["n"],
                "errors": ["x: Zeitüberschreitung"] if fehl["n"] else []}

    protokoll = await _welt_fuer_den_job(db, monkeypatch, publish)
    await sched_mod.mqtt_auto_publish_job(protokoll_bei_erfolg=False)
    assert protokoll == []
    await sched_mod.mqtt_auto_publish_job()                       # Gegenprobe: der Takt-Lauf schreibt sie
    assert protokoll == [("MQTT Auto-Publish", True)]
    fehl["n"] = 1
    await sched_mod.mqtt_auto_publish_job(protokoll_bei_erfolg=False)
    assert protokoll == [("MQTT Auto-Publish", True), ("MQTT Auto-Publish", False)]


async def test_riegel_hoechstens_ein_publish_lauf(db, monkeypatch):
    """Läuft ein Lauf des Jobs, entfällt der nächste ganz (0 Aufrufe von ``publish_anlage_sensors``); danach — auch nach
    einem Abbruch — ist der Riegel wieder frei."""
    import asyncio

    from backend.services import scheduler as sched_mod

    drin, halt, aufrufe = asyncio.Event(), asyncio.Event(), []

    async def publish(_db, anlage):
        aufrufe.append(anlage.id)
        drin.set()
        await halt.wait()
        return {"available": True, "no_data": False, "success": 1, "failed": 0, "errors": []}

    await _welt_fuer_den_job(db, monkeypatch, publish)
    erster = asyncio.get_running_loop().create_task(sched_mod.mqtt_auto_publish_job())
    await asyncio.wait_for(drin.wait(), 5)
    await asyncio.wait_for(sched_mod.mqtt_auto_publish_job(protokoll_bei_erfolg=False), 5)
    assert aufrufe == [aufrufe[0]], "der zweite Lauf darf nicht publizieren, solange der erste läuft"
    halt.set()
    await erster
    await sched_mod.mqtt_auto_publish_job(protokoll_bei_erfolg=False)
    assert len(aufrufe) == 2, "nach dem Ende des ersten Laufs ist der Riegel frei"

    halt.clear()
    drin.clear()
    abgebrochen = asyncio.get_running_loop().create_task(sched_mod.mqtt_auto_publish_job())
    await asyncio.wait_for(drin.wait(), 5)
    abgebrochen.cancel()
    with pytest.raises(asyncio.CancelledError):
        await abgebrochen
    assert sched_mod._PUBLISH_LAEUFT is False, "nach einem Abbruch ist der Riegel frei"
