"""N-883: der Startschritt der Nummernvergabe (``core/nummernvergabe.py::ablage_heben``, läuft in ``init_db``).

Die Ablage «höchste je vergebene Nummer» steigt beim Start auf den höchsten Rest, den die Datenbank unter einer
Anlagen- oder Geräte-Nummer trägt (MQTT-Energie-Schlüssel, Protokoll), auch wenn die Zeile in ``anlagen`` bzw.
``investitionen`` längst fehlt — so kommt nach einem Voll-Rückspiel oder aus dem Bestand vor N-883 keine dieser
Nummern wieder. Sie sinkt nie, und ein zweiter Lauf ändert nichts. Gerechnet auf der geteilten ``db``-Fixture.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update

from backend.core.nummernvergabe import NUMMERN_KEY, ablage_heben, naechste_nummer
from backend.models.activity_log import ActivityLog
from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot
from backend.models.settings import Settings
from backend.tests import factories


async def _heben(db) -> dict[str, int]:
    return await db.run_sync(lambda s: ablage_heben(s.connection()))


async def _ablage(db) -> dict:
    db.expire_all()
    return (await db.execute(select(Settings.value).where(Settings.key == NUMMERN_KEY))).scalar_one()


async def test_n883_startschritt_hebt_auf_den_hoechsten_rest_und_sinkt_nie(db):
    a = await factories.anlage(db)
    inv = await factories.investition(db, a.id, "speicher")
    await db.commit()
    a_id, inv_id = a.id, inv.id
    assert await _heben(db) == {"anlagen": a_id, "investitionen": inv_id}, "ohne Reste: die höchste Nummer der Tabelle"

    # Reste unter Nummern, die es in den Tabellen nicht (mehr) gibt.
    db.add(MqttEnergySnapshot(anlage_id=a_id, timestamp=datetime(2026, 12, 1), energy_key="inv/50/ladung_kwh",
                              value_kwh=1.0))
    db.add(ActivityLog(kategorie="test", aktion="Rest", anlage_id=40))
    await db.commit()
    assert await _heben(db) == {"anlagen": 40, "investitionen": 50}
    assert await _ablage(db) == {"anlagen": 40, "investitionen": 50}
    assert await _heben(db) == {"anlagen": 40, "investitionen": 50}, "idempotent"

    # Die Reste verschwinden: die Ablage bleibt stehen (sinkt nie), die nächste Nummer liegt darüber.
    await db.execute(MqttEnergySnapshot.__table__.delete())
    await db.execute(ActivityLog.__table__.delete())
    await db.commit()
    assert await _heben(db) == {"anlagen": 40, "investitionen": 50}
    assert await naechste_nummer(db, "investitionen") == 51
    assert await naechste_nummer(db, "anlagen") == 41
    await db.commit()
    assert await _ablage(db) == {"anlagen": 41, "investitionen": 51}

    # Gegenprobe: eine kaputte Ablage zählt nicht als Stand — dann gilt nur, was die Datenbank trägt.
    await db.execute(update(Settings).where(Settings.key == NUMMERN_KEY).values(value="kaputt"))
    await db.commit()
    assert await _heben(db) == {"anlagen": a_id, "investitionen": inv_id}
