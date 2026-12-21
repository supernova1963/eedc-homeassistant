"""Reste eines gelöschten Geräts räumen, die ohne Wiedervergabe der Nummer sichtbar wären (N-883, 21.12.2026).

Seit N-883 kommt eine Geräte-Nummer nach dem Löschen nicht wieder (``core/nummernvergabe.py``). Liegen bleibende
Werte unter der alten Nummer schaden dann nur noch dort, wo ein Leser sie ohne Gerät zeigt — gemessen an
Arbeitskopien (Messung «Reste nach dem Löschen», Fälle A3/A4):

- **PVGIS-Modulwerte** (``pvgis_prognosen.module_monatswerte[<id>]``): die gespeicherte Prognose listete das gelöschte
  Modul als «Modul <id>, 0,0 kWp» weiter; trägt die Prognose nur noch fremde Schlüssel, fand das SOLL kein Modul und
  lieferte «kein Maßstab» statt des Anlagen-SOLL (``pvgis_soll.soll_fuer_monat``, Modulweg).
- **MQTT-Zählerstände** (``mqtt_energy_snapshots`` ``inv/<id>/…``, ``mqtt_live_snapshots`` ``inv:<id>:…``) und der
  **MQTT-Speicher** des laufenden Prozesses: «heute je Komponente» der Live-Ansicht trug den unübersetzten Schlüssel
  des gelöschten Geräts bis zum Neustart.

Was hier bewusst NICHT geräumt wird (Entscheid Master 21.12.2026): die Tageswerte in den Tages-JSON, die Vermerke in
``settings`` (``korrektur_lauf:*``, ``mqtt_export.zuletzt_publiziert``) und die Provenance — ohne Wiedervergabe liest
sie kein Leser einem anderen Gerät zu. Die Leser von PVGIS und MQTT filtern zusätzlich auf heutige Geräte
(``pvgis_soll.lade_soll_quelle``, ``pvgis.get_aktive_prognose``, ``mqtt_energy_history_service._compute_deltas``) und
decken so den Altbestand, ohne ihn zu schreiben.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified


async def raeume_geraet(db: AsyncSession, anlage_id: int, investition_id: int) -> dict[str, int]:
    """Räumt PVGIS-Modulwerte, MQTT-Snapshots und MQTT-Speicher des Geräts. Gibt die Zahlen je Ablage zurück."""
    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot
    from backend.models.mqtt_live_snapshot import MqttLiveSnapshot
    from backend.models.pvgis_prognose import PVGISPrognose
    from backend.services.mqtt_inbound_service import get_mqtt_inbound_service

    inv = int(investition_id)
    schluessel = str(inv)
    prognosen = 0
    for prognose in (await db.execute(
        select(PVGISPrognose).where(PVGISPrognose.anlage_id == anlage_id)
    )).scalars().all():
        werte = prognose.module_monatswerte
        if isinstance(werte, dict) and schluessel in werte:
            prognose.module_monatswerte = {k: v for k, v in werte.items() if k != schluessel}
            flag_modified(prognose, "module_monatswerte")
            prognosen += 1

    energie = (await db.execute(delete(MqttEnergySnapshot).where(
        MqttEnergySnapshot.anlage_id == anlage_id,
        MqttEnergySnapshot.energy_key.startswith(f"inv/{inv}/", autoescape=True),
    ))).rowcount or 0
    live = (await db.execute(delete(MqttLiveSnapshot).where(
        MqttLiveSnapshot.anlage_id == anlage_id,
        MqttLiveSnapshot.component_key.startswith(f"inv:{inv}:", autoescape=True),
    ))).rowcount or 0

    speicher = 0
    svc = get_mqtt_inbound_service()
    if svc is not None:
        speicher = svc.cache.clear_investition(anlage_id, inv)
    return {"pvgis_prognosen": prognosen, "mqtt_energie": energie, "mqtt_live": live, "mqtt_speicher": speicher}
