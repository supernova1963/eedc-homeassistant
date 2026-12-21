"""
HA MQTT Sync Service.

Single Source of Truth für den MQTT-Outbound-Pfad (eedc-Ergebnisse → Home
Assistant). Bündelt die Broker-Konfigurations-Auflösung und das Publizieren der
Anlage-Sensoren, das zuvor in `scheduler.mqtt_auto_publish_job` und der
manuellen `/ha/export/mqtt/publish`-Route dupliziert war (#655).
"""

import asyncio
import os
from typing import Optional, Any

from backend.services.mqtt_client import MQTTClient, MQTTConfig
from backend.services.mqtt_broker_settings import (
    abgewaehlte_sensoren,
    resolve_broker_config,
    ZULETZT_FELD,
    schreibe_export_settings,
    zuletzt_publizierte_sensoren,
)
from backend.services.ha_sensors_export import SensorValue, get_sensor_definition


def resolve_mqtt_config(
    host: Optional[str] = None,
    port: Optional[int] = None,
    username: Optional[str] = None,
    password: Optional[str] = None,
) -> MQTTConfig:
    """Löst die MQTT-Broker-Konfiguration konsistent auf.

    Pro Feld: expliziter Override → Umgebungsvariable → kanonischer Default.

    Wichtig (#655): Ein leeres Config-Objekt aus dem Frontend (alle Felder None)
    fällt damit auf die ENV-Werte zurück. Vorher zog die manuelle Publish-Route
    den Pydantic-Default `core-mosquitto` und zielte so auf einen anderen Broker
    als der ENV-basierte Auto-Publish — ein Broker-Mismatch, der „erfolgreich
    publiziert, aber in HA nichts sichtbar" verursachte.
    """
    return MQTTConfig(
        host=host or os.environ.get("MQTT_HOST", "core-mosquitto"),
        port=port or int(os.environ.get("MQTT_PORT", "1883")),
        username=username if username is not None else (os.environ.get("MQTT_USER") or None),
        password=password if password is not None else (os.environ.get("MQTT_PASSWORD") or None),
    )


def _get_mqtt_config_from_env() -> MQTTConfig:
    """Lädt MQTT-Konfiguration aus Umgebungsvariablen."""
    return resolve_mqtt_config()


async def belegte_sensor_eintraege(
    db,
    anlage,
    nur_schluessel: Optional[set[str]] = None,
) -> list:
    """Alle Sensor-Stellen, die diese Anlage auf dem Broker belegen KANN.

    Liefert Tripel ``(definition, anlage_id, investition_id)`` fuer
    ``MQTTClient.remove_sensors``. ``nur_schluessel`` schraenkt auf bestimmte
    Sensor-Definitionen ein (Abwahl); ohne Angabe ist es die volle Belegung.

    ⛔ **Warum das Kreuzprodukt und keine Typ-Fallunterscheidung (#400):** Der
    Publisher entscheidet ueber ``calculate_investition_sensors``, welche
    Definitionen ein Geraet traegt — Waermepumpen-Sensoren nur an Waermepumpen
    usw. Baute das Entfernen dieselbe Zuordnung ein zweites Mal nach, waere sie
    eine **Kopie**, die bei der naechsten Typ-Erweiterung still veraltet und
    Topics stehen laesst. Ein leeres Retained-Payload auf ein nie benutztes Topic
    ist folgenlos; eine vergessene Stelle nicht. **Wir raeumen lieber eine Adresse
    zu viel als eine zu wenig.**

    ⚠ Das ist genau die Klasse, an der die alte Entfernen-Route scheiterte: sie
    zaehlte drei Sensorlisten von Hand auf (``ANLAGE + PROGNOSE + PREIS``) und
    erfasste damit 34 der 38 anlagenweiten Definitionen — vier blieben liegen,
    dazu **saemtliche 18** geraetebezogenen, die seit dem 27.08. publiziert
    werden.
    ⛔ Hier stand bis zum 28.08.2026 „verlor damit 10 anlagenweite
    Definitionen". Die Zahl war falsch und stammte aus einer Schaetzung
    anlagenweiter Definitionen (44 statt 38); am lebenden Code nachgezaehlt
    (``get_all_sensor_definitions()``: 57 = 39 anlagenweit + 18
    geraetebezogen) sind es vier. Aufgefallen beim Schreiben des
    CHANGELOG-Eintrags zu v4.0.33, weil die Zahl dort in einen Anwendertext
    gewandert waere.
    """
    from backend.models.investition import Investition
    from backend.services.ha_sensors_export import get_all_sensor_definitions
    from sqlalchemy import select

    definitionen = [
        d for d in get_all_sensor_definitions()
        if nur_schluessel is None or d.key in nur_schluessel
    ]
    if not definitionen:
        return []

    eintraege = [(d, anlage.id, None) for d in definitionen]

    inv_ids = list(
        (
            await db.execute(
                select(Investition.id).where(Investition.anlage_id == anlage.id)
            )
        ).scalars().all()
    )
    for inv_id in inv_ids:
        eintraege.extend((d, anlage.id, inv_id) for d in definitionen)

    return eintraege


async def entferne_anlage_sensoren(
    db,
    anlage,
    mqtt_config: MQTTConfig,
    *,
    mit_monatsdaten: bool = False,
    frist_s: Optional[float] = None,
) -> Optional[dict]:
    """Nimmt alle MQTT-Sensoren einer Anlage aus Home Assistant zurueck — der EINE Weg
    fuer «MQTT-Sensoren entfernen» (``DELETE /api/ha/export/mqtt/remove/{id}``) und
    «Anlage loeschen» (``DELETE /api/anlagen/{id}``, 4.12.2026).

    Heutige Belegung (``belegte_sensor_eintraege``) plus Bestand unter dem Praefix der
    Anlage (``verwaiste_topics``). ``mit_monatsdaten`` nimmt zusaetzlich die retained
    finalen Monatsdaten mit — nur beim Loeschen der Anlage; der Knopf «Sensoren
    entfernen» laesst sie liegen (Lab 21.09.2026). ``frist_s`` begrenzt die Arbeit am
    Broker (nicht die Datenbank-Abfrage davor): ein Broker, der nicht antwortet, haelt
    aiomqtt je Verbindung bis zu ``keepalive`` (60 s) fest — beim Loeschen einer Anlage
    soll das den Anwender nicht warten lassen.

    Returns:
        ``None``, wenn aiomqtt fehlt; sonst das Ergebnis von ``remove_sensors``
        (``sensoren``, ``topics``, ``altlast_topics``, ``fehler``).
    """
    client = MQTTClient(mqtt_config)
    if not client.is_available:
        return None
    eintraege = await belegte_sensor_eintraege(db, anlage)
    return await _mit_frist(client.remove_sensors(
        eintraege, anlage_id_bestand=anlage.id, mit_monatsdaten=mit_monatsdaten,
    ), frist_s)


async def entferne_sensoren_nach_anlagen_nummer(
    anlage_id: int,
    mqtt_config: MQTTConfig,
    *,
    frist_s: Optional[float] = None,
) -> Optional[dict]:
    """Nimmt alles zurueck, was unter der Nummer einer **nicht mehr bestehenden** Anlage
    auf dem Broker liegt (4.12.2026): Discovery ``eedc_<id>_*``, Zustands-, Attribut- und
    Monats-Topics unter ``eedc/anlage/<id>/``. Ohne Anlage gibt es keine Belegung — es
    bleibt die bestandsgetriebene Haelfte von ``remove_sensors`` (``verwaiste_topics``),
    derselbe Weg wie «Sensoren entfernen». Fuer Reste einer Anlage, die geloescht wurde,
    als der Broker nicht erreichbar war oder bevor «Anlage loeschen» die Sensoren
    mitnahm.

    Returns: wie ``entferne_anlage_sensoren``; ``sensoren`` ist hier immer 0, die Zahl
    steht in ``topics``.
    """
    client = MQTTClient(mqtt_config)
    if not client.is_available:
        return None
    return await _mit_frist(client.remove_sensors(
        [], anlage_id_bestand=anlage_id, mit_monatsdaten=True,
    ), frist_s)


async def _mit_frist(arbeit, frist_s: Optional[float]) -> dict:
    """Broker-Arbeit mit optionaler Frist (s. ``entferne_anlage_sensoren``)."""
    if frist_s is None:
        return await arbeit
    try:
        return await asyncio.wait_for(arbeit, timeout=frist_s)
    except asyncio.TimeoutError:
        return {"sensoren": 0, "topics": 0, "altlast_topics": [],
                "fehler": f"Broker antwortet nicht binnen {frist_s:.0f} s"}


#: Frist fuer die Ruecknahme beim Loeschen einer Anlage (s. ``entferne_anlage_sensoren``).
LOESCHEN_FRIST_S = 20.0


async def sensoren_der_geloeschten_anlage_zuruecknehmen(db, anlage) -> None:
    """«Anlage loeschen» (4.12.2026): nimmt ihre MQTT-Sensoren, Zustands- und
    Monats-Topics aus Home Assistant zurueck — sonst blieben die Entitaeten mit dem
    letzten Zustand stehen, der Knopf «MQTT-Sensoren entfernen» ginge danach nicht
    mehr (die Anlage fehlt), und eine neue Anlage gleichen Namens bekaeme
    Entitaets-IDs mit ``_2``.

    Laeuft **vor** dem Loeschen (die Belegung braucht die Komponenten der Anlage) und
    nur, wenn ein Broker eingerichtet ist (``broker_konfiguriert`` oder Export an).
    Scheitert der Broker, wird die Anlage trotzdem geloescht; das
    Aktivitaetsprotokoll sagt dann, dass die Sensoren in Home Assistant stehen
    geblieben sind. Der Eintrag traegt keine ``anlage_id`` — die Zeile gibt es nach
    dem Commit nicht mehr.
    """
    if not await _broker_eingerichtet(db):
        return
    ergebnis = await entferne_anlage_sensoren(
        db, anlage, await resolve_broker_config(db),
        mit_monatsdaten=True, frist_s=LOESCHEN_FRIST_S,
    )
    await _ruecknahme_protokollieren(
        db, ergebnis, f"der Anlage {anlage.anlagenname}", "beim Löschen der Anlage", anlage.id,
    )


async def _broker_eingerichtet(db) -> bool:
    """«Eingerichtet» = Broker konfiguriert oder Export an (Auto-Publish aus heisst nicht «nie publiziert»)."""
    from backend.services.mqtt_broker_settings import broker_konfiguriert, export_aktiviert
    return await broker_konfiguriert(db) or await export_aktiviert(db)


async def sensoren_des_geloeschten_geraets_zuruecknehmen(db, anlage, inv) -> None:
    """«Komponente loeschen» (N-883, 21.12.2026): nimmt die geraetebezogenen MQTT-Sensoren des Geraets aus Home
    Assistant zurueck — derselbe Weg wie beim Loeschen der Anlage (``remove_sensors`` ueber eine Verbindung, Frist
    ``LOESCHEN_FRIST_S``), nur mit den Tripeln dieses Geraets und **ohne** ``anlage_id_bestand``: die bestandsgetriebene
    Haelfte raeumte alles unter dem Praefix der Anlage, auch die Sensoren der Geraete, die bleiben.

    Laeuft vor dem Loeschen und nur mit eingerichtetem Broker. Scheitert der Broker, wird das Geraet trotzdem geloescht;
    das Protokoll sagt, dass die Sensoren stehen geblieben sind (der Knopf «MQTT-Sensoren entfernen» der Anlage raeumt
    sie dann ueber den Bestand unter dem Praefix der Anlage). Keine Ablage in ``mqtt_export_reste`` — die fuehrt
    Anlagen-Nummern.
    """
    if not await _broker_eingerichtet(db):
        return
    client = MQTTClient(await resolve_broker_config(db))
    ergebnis = None
    if client.is_available:
        from backend.services.ha_sensors_export import get_all_sensor_definitions
        eintraege = [(d, anlage.id, inv.id) for d in get_all_sensor_definitions()]
        ergebnis = await _mit_frist(client.remove_sensors(eintraege), LOESCHEN_FRIST_S)
    await _ruecknahme_protokollieren(
        db, ergebnis, f"der Komponente {inv.bezeichnung}", "beim Löschen der Komponente", anlage.id,
        reste_ablegen=False, anlage_id=anlage.id,
    )


async def _ruecknahme_protokollieren(db, ergebnis: Optional[dict], wessen: str, anlass: str, nummer: int,
                                     *, reste_ablegen: bool = True, anlage_id: Optional[int] = None) -> None:
    """Ein Protokoll-Eintrag je Ruecknahme; ``anlage_id=None`` — die Zeile gibt es nach dem Commit nicht mehr. Blieben
    die Sensoren stehen, kommt die Nummer in die Ablage der Reste (``mqtt_export_reste``) — der Daten-Checker nennt sie
    dann mit der Aktion «MQTT-Sensoren gelöschter Anlagen entfernen», ohne selbst am Broker zu lauschen.
    ``reste_ablegen=False`` (Geraet, N-883): ohne Ablage; die Anlage besteht weiter und steht im Eintrag (``anlage_id``)."""
    from backend.services.activity_service import log_activity
    from backend.services.mqtt_export_reste import ablegen_nach_loeschen

    fehler = "MQTT-Bibliothek fehlt" if ergebnis is None else ergebnis["fehler"]
    if fehler:
        details = (f"Die MQTT-Sensoren {wessen} sind in Home Assistant stehen "
                   f"geblieben — der Broker war nicht erreichbar ({fehler}).")
    else:
        details = (f"{ergebnis['sensoren']} Sensorstellen / {ergebnis['topics']} Topics {wessen} "
                   f"aus Home Assistant entfernt.")
    aktion = "stehen geblieben" if fehler else "entfernt"
    if fehler and reste_ablegen:
        await ablegen_nach_loeschen(db, nummer)
    await log_activity(
        kategorie="ha_export", aktion=f"MQTT-Sensoren {anlass} {aktion}",
        erfolg=not fehler, details=details, anlage_id=anlage_id, db=db,
    )


async def publish_anlage_sensors(
    db,
    anlage,
    mqtt_config: Optional[MQTTConfig] = None,
    *,
    skip_jitter: bool = False,
) -> dict:
    """Berechnet + publiziert alle HA-Export-Sensoren einer Anlage via MQTT Discovery.

    ``skip_jitter`` (N-531): der Publish-Knopf übergibt ``True`` (der Anwender wartet); der Scheduler-Job
    lässt den Default — er läuft per CronTrigger bei allen Installationen zur selben Minute, und der
    Open-Meteo-Jitter (bis 30 s, einmal je Stunde bei kaltem Cache) ist dort die Lastverteilung.

    Der eine Outbound-Pfad für Auto-Publish (Scheduler) UND die manuelle Route.
    Beide meldeten zuvor „erfolg=True, 0 Sensoren" über den nicht existenten Key
    `published` — hier liefern wir die realen `success`/`failed`-Zahlen, damit
    Logs/Activity die Wahrheit zeigen.

    Returns:
        dict mit:
          available: bool   — aiomqtt verfügbar
          no_data: bool     — keine Sensoren (keine Monatsdaten)
          total/success/failed: int
          errors: list[str] — Stichprobe der Fehlergründe (für aussagekräftige Logs)
    """
    # Lazy-Import: die beiden Rechner liegen im Route-Modul; ein Top-Level-
    # Import erzeugte einen Zyklus (die Route importiert diesen Service).
    from backend.api.routes.ha_export import (
        calculate_anlage_sensors,
        calculate_investition_sensors,
        _load_emob_pool_ctx,
    )

    # B7-5: Broker aus der EINEN Wahrheit (DB-Broker-Block → ENV → Default) statt
    # nur ENV — Export und Inbound/Gateway teilen sich denselben Broker (§2g, #655).
    client = MQTTClient(mqtt_config or await resolve_broker_config(db))
    if not client.is_available:
        return {"available": False, "no_data": False, "total": 0, "success": 0, "failed": 0, "errors": []}

    # ── Die Abwahl des Anwenders (#400) ──────────────────────────────────────
    #
    # ⛔ **Warum der Filter HIER sitzt und nirgends sonst:** Dies ist der einzige
    # Outbound-Pfad (Auto-Publish UND manuelle Route), und er publiziert die
    # Discovery bei **jedem** Lauf neu. Ein Filter irgendwo davor — in der
    # Oberflaeche, in der Route, in der Berechnung — wuerde vom naechsten
    # Auto-Publish-Takt ueberholt: der abgewaehlte Sensor waere binnen Minuten
    # wieder in HA. *Wer einen Dauer-Publisher filtern will, filtert im
    # Publisher.*
    #
    # Abgewaehlt wird je Sensor-**Definition** — derselbe Schluessel gilt
    # anlagenweit und an jeder Investition, die ihn traegt.
    abgewaehlt = await abgewaehlte_sensoren(db)

    def _behalten(werte):
        if not abgewaehlt:
            return werte
        return [sv for sv in werte if sv.definition.key not in abgewaehlt]

    # ── B5/X-3: Ein Sensor, der seinen Wert verliert, bleibt sonst stehen ────
    #
    # ⛔ **Gemessen 05.09.2026:** Die Rechner liefern nur Sensoren MIT Wert,
    # `publish_all_sensors` publiziert genau diese Liste, alle drei Topics mit
    # `retain=True`, und die Discovery setzt kein `expire_after`. Verliert ein
    # Sensor seinen Wert — die Arbeitszahl nach einem Fremdanteil-Eintrag, die
    # Ersparnis nach „nichts ersetzt", die Modus-Sensoren nach dem Entfernen
    # der Quelle, der Speicher-Wirkungsgrad über 100 % — dann bleibt in Home
    # Assistant der **letzte Wert stehen**, und HA schreibt ihn stündlich
    # weiter in seine Langzeitstatistik. Der Kommentar zum Entscheid vom
    # 17.08. („`value` bleibt ungesetzt ⇒ der Sensor meldet `unknown`")
    # beschrieb einen Pfad, den es nicht gab.
    #
    # Deshalb merkt sich der Job je Gerät, was er zuletzt publiziert hat, und
    # leert beim nächsten Lauf, was nicht mehr geliefert wird (Zustand
    # „unbekannt" — `publish_sensor_value` mit `value=None`). Abgewählte
    # Sensoren (#400) nimmt die Abwahl-Route zurück; sie werden hier nicht
    # geleert.
    zuletzt = await zuletzt_publizierte_sensoren(db)
    jetzt: dict[str, list[str]] = {}
    geleert: list[str] = []

    async def _nachziehen(inv_id, geliefert):
        schluessel = f"a{anlage.id}" if inv_id is None else f"i{inv_id}"
        keys = [sv.definition.key for sv in geliefert]
        jetzt[schluessel] = keys
        for key in zuletzt.get(schluessel, []):
            if key in keys or key in abgewaehlt:
                continue
            definition = get_sensor_definition(key)
            if definition is None:
                continue
            await client.publish_sensor_value(
                SensorValue(definition=definition, value=None), anlage.id, inv_id
            )
            geleert.append(key)

    async def _merken():
        # Ohne DB-Kontext gibt es kein Gedächtnis — dieselbe Regel wie bei der
        # Abwahl (`abgewaehlte_sensoren(None)` → alles exportieren).
        if db is None:
            return
        if any(jetzt.get(k) != zuletzt.get(k) for k in jetzt):
            await schreibe_export_settings(db, **{ZULETZT_FELD: {**zuletzt, **jetzt}})

    # S3: der Fenster-Kontext entsteht EINMAL in der Anlagen-Rechnung und geht
    # an jedes Geraet weiter — nicht je Geraet neu (s. `calculate_anlage_sensors`).
    _kontext: dict = {}
    sensor_values = _behalten(await calculate_anlage_sensors(
        db, anlage, skip_jitter=skip_jitter, kontext_out=_kontext,
    ))
    if not sensor_values:
        await _nachziehen(None, [])
        await _merken()
        return {"available": True, "no_data": True, "total": 0, "success": 0, "failed": 0,
                "errors": [], "geleert": geleert}

    result = await client.publish_all_sensors(sensor_values, anlage.id, anlage.anlagenname)
    await _nachziehen(None, sensor_values)
    gesamt = dict(result)
    gesamt.setdefault("total", len(sensor_values))

    # ── Die Geräte-Sensoren, und warum sie hier bis 2026-08-27 fehlten ────────
    #
    # ⛔ **Gemessen am 27.08.:** Dieser Pfad ist der EINZIGE MQTT-Publisher, und
    # er kannte nur `calculate_anlage_sensors` (39 Sensoren). Alles, was je
    # GERÄT entsteht — 6 Wärmepumpen-, 4 E-Auto- und 4 Investitions-Sensoren je
    # Komponente — existierte ausschließlich im REST-Export. Für eine Add-on-
    # Installation, die über MQTT-Discovery angebunden ist, gab es sie nicht.
    #
    # ⭐ **Der Apparat dafür war vollständig gebaut und wurde nie gerufen:**
    # `publish_all_sensors` nimmt seit jeher `investition_id`/`investition_name`
    # und legt darunter ein eigenes HA-Gerät an (`mqtt_client.py:146-149`).
    # Dieselbe Klasse wie N-333 (`get_zustand_states_batch`, null Aufrufer) —
    # eine gebaute Hälfte ohne Anschluss.
    #
    # ⚠ **`docs/SENSOR-REFERENZ.md` sagt es dem Anwender seit v4.0 zu:**
    # „Zusätzlich erscheinen **pro Komponente** … eigene Sensoren … jeweils
    # unter einem eigenen HA-Gerät." Der Anschluss macht die Zusage wahr; er
    # erfindet sie nicht.
    #
    # ⚠ **Sichtbare Folge:** In HA erscheinen bei bestehenden Installationen
    # erstmals Geräte-Entitäten. Das ist ein Zuwachs, kein Umbau — bestehende
    # Entitäten und ihre Langzeitstatistik bleiben unberührt.
    from backend.api.routes.strompreise import lade_tarife_fuer_anlage
    from backend.models.investition import Investition
    from sqlalchemy import select

    inv_result = await db.execute(
        select(Investition).where(Investition.anlage_id == anlage.id).order_by(Investition.id)
    )
    investitionen = list(inv_result.scalars().all())
    if investitionen:
        # N-693 (12.10.2026): dieselbe Tarifzeile wie der REST-Export (`ha_export/sensoren.py::get_all_sensors`) —
        # über den SoT mit `verwendung`-Filter und Stichtag heute. Hier stand eine Handquery „jüngster Eintrag",
        # ohne Verwendung, ohne `gueltig_ab <= heute`, ohne `gueltig_bis` (die Form vor N-200): für Monate vor dem
        # ersten Tarif rechnete HA damit mit einem WP-, Wallbox- oder künftigen Tarif. Den Ersatzpreis dieser Monate
        # bestimmt seit N-693 ohnehin nicht mehr die übergebene Zeile, sondern die Monats-Fakten-Regel.
        strompreis = (await lade_tarife_fuer_anlage(db, anlage.id))["allgemein"]
        emob_ctx = await _load_emob_pool_ctx(db, investitionen)

        from backend.services.betriebsmodus_live import lade_betriebsmodus_live
        modus_map = await lade_betriebsmodus_live(db, anlage)

        # Die Geräte-Fenster teilen sich den Überschuss (10.12.2026), wie im REST-Export: erst alle Geräte rechnen, dann
        # verteilen, dann abwählen und senden — die Abwahl wirkt nicht auf die Verteilung.
        from backend.services.ha_export_fenster import FensterVerteilung

        verteilung = FensterVerteilung(_kontext.get("fenster"))
        gerechnet = [(inv, await calculate_investition_sensors(
            db, inv, strompreis, emob_ctx, modus_map,
            fenster_ctx=_kontext.get("fenster"),
            verteilung=verteilung,
        )) for inv in investitionen]
        verteilung.aufloesen()

        for inv, inv_werte in gerechnet:
            inv_values = _behalten(inv_werte)
            if not inv_values:
                await _nachziehen(inv.id, [])
                continue
            inv_result_pub = await client.publish_all_sensors(
                inv_values, anlage.id, anlage.anlagenname, inv.id, inv.bezeichnung
            )
            await _nachziehen(inv.id, inv_values)
            for schluessel in ("total", "success", "failed"):
                gesamt[schluessel] = gesamt.get(schluessel, 0) + inv_result_pub.get(schluessel, 0)
            # Fehlergründe bleiben eine Stichprobe (wie im Anlagen-Zweig) —
            # ein Log, das jeden Fehler einzeln nennt, ist bei 100 Sensoren
            # keins mehr.
            for fehler in inv_result_pub.get("errors", []):
                if len(gesamt.setdefault("errors", [])) < 3:
                    gesamt["errors"].append(fehler)

    await _merken()
    return {
        "available": True,
        "no_data": False,
        "total": gesamt.get("total", len(sensor_values)),
        "success": gesamt.get("success", 0),
        "failed": gesamt.get("failed", 0),
        "errors": gesamt.get("errors", []),
        "geleert": geleert,
    }


class HAMqttSyncService:
    """Publiziert EEDC-Ergebnisse nach HA via MQTT."""

    def __init__(self, mqtt_client: Optional[MQTTClient] = None):
        # B7-5: kein Client-Cache mehr. Der Broker kommt jetzt aus den DB-Settings
        # und kann sich zur Laufzeit ändern (Broker-Block) — ein im Konstruktor
        # gebauter Client würde den alten Broker festhalten (das Singleton lebt bis
        # zum Neustart). Injizierter Client (Tests) gewinnt weiterhin.
        self._injected = mqtt_client

    async def _client(self) -> MQTTClient:
        """Broker frisch auflösen: DB-Broker-Block → ENV → Default."""
        if self._injected is not None:
            return self._injected
        from backend.core.database import get_session

        async with get_session() as db:
            return MQTTClient(await resolve_broker_config(db))

    async def publish_final_month_data(
        self,
        anlage_id: int,
        jahr: int,
        monat: int,
        daten: dict[str, Any],
        einheiten: Optional[dict[str, str]] = None,
    ) -> bool:
        """
        Publiziert finale Monatsdaten auf MQTT (retained).

        Args:
            anlage_id: ID der Anlage
            jahr: Jahr
            monat: Monat
            daten: Monatsdaten
            einheiten: Größenart je Feld für die Export-Rundung (N-54)

        Returns:
            True wenn erfolgreich
        """
        client = await self._client()
        return await client.publish_monatsdaten(
            anlage_id=anlage_id,
            jahr=jahr,
            monat=monat,
            daten=daten,
            einheiten=einheiten,
        )


# Singleton-Instanz
_ha_mqtt_sync_service: Optional[HAMqttSyncService] = None


def get_ha_mqtt_sync_service() -> HAMqttSyncService:
    """Gibt die Singleton-Instanz des Services zurück."""
    global _ha_mqtt_sync_service
    if _ha_mqtt_sync_service is None:
        _ha_mqtt_sync_service = HAMqttSyncService()
    return _ha_mqtt_sync_service
