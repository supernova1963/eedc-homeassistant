"""
Daten-Checker — Sensor-Mapping-LTS & MQTT-Topic-Abdeckung (`SensorChecks`).

Reiner Move aus dem früheren Modul `daten_checker.py` (Tier-4 Achse C).
"""

import asyncio
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select

from backend.core.field_definitions.heimladung import HEIMLADE_FELDER
from backend.models.anlage import Anlage

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_block, ziel_datenquelle, ziel_datenquelle_schluessel


#: #425: Die Energie-Felder eines E-Autos, die neben einer Wallbox mit Ladezähler
#: nicht erwartet werden — die Heimlade-Felder (`HEIMLADE_FELDER`, Regel 1) und
#: der Fahrverbrauch. `v2h_entladung_kwh` gehört bewusst nicht dazu.
_EAUTO_FELDER_UNTER_WALLBOX: frozenset[str] = frozenset(
    HEIMLADE_FELDER["e-auto"] + ("verbrauch_kwh",)
)


#: P-433-3 S1: Live-Felder der Wärmepumpe, deren Stundenmittel aus HAs Langzeitstatistik entstehen sollen
#: (Temperatur-Verlauf). Die Warmwasser-Temperatur gehört nicht dazu (Bauplan S1-5: Vorlauf, Rücklauf, Zusatzheizung).
_LTS_MITTEL_FELDER: tuple[str, ...] = ("vorlauf_temperatur_c", "ruecklauf_temperatur_c", "heizstab_leistung_w")


def _ha_live_entities(anlage: Anlage) -> dict[str, dict[str, str]]:
    """``{inv_id: {live_key: entity}}`` so, wie der Mittelwert-Kanal sie aus HA liest (`kanal/schreiber._mean_zuordnung`).

    Grundlage ist die `live`-Zuordnung; eine `quellen`-Zuordnung auf HA ersetzt die Entität, eine auf MQTT oder
    „keine" nimmt das Feld heraus — für dieses Feld gibt es dann keine HA-Langzeitstatistik, nach der zu fragen wäre.
    """
    from backend.services.live_sensor_config import extract_live_config, extract_quellen_live
    from backend.services.snapshot.keys import QUELLE_HA_ENERGY

    _, inv_live_map, _, _ = extract_live_config(anlage)
    _, quellen_inv, _ = extract_quellen_live(anlage)
    out = {inv_id: dict(live) for inv_id, live in inv_live_map.items()}
    for inv_id, keys in quellen_inv.items():
        for key, tup in keys.items():
            quelle, eid = tup[0], tup[1]
            if quelle in QUELLE_HA_ENERGY and eid:
                out.setdefault(inv_id, {})[key] = eid
            else:
                out.get(inv_id, {}).pop(key, None)
    return out


def _meldung_ohne_langzeitstatistik(kat: str, inv, betroffen: list[str]) -> CheckErgebnis:
    """Das INFO je Gerät: welche Sensoren, was fehlt, der Weg in HA."""
    return CheckErgebnis(
        kategorie=kat, schwere=CheckSeverity.INFO.value, code="sensor_ohne_langzeitstatistik",
        meldung=(
            f"„{inv.bezeichnung}“: {len(betroffen)} Sensor(en) ohne Langzeitstatistik — "
            "Live ja, Tagesverlauf nein"
        ),
        details=(
            "Diese Sensoren tragen in Home Assistant kein `state_class: measurement`: "
            f"{'; '.join(betroffen)}. Den aktuellen Wert zeigt eedc trotzdem (Live, Überblick). "
            "Stündliche Mittelwerte für den Tagesverlauf entstehen bei einem Home-Assistant-Sensor aber "
            "nur aus seiner Langzeitstatistik, und die führt HA nur mit diesem `state_class`. "
            "Der Weg: in Home Assistant `state_class: measurement` ergänzen (per `customize`, "
            "HA-Neustart nötig) oder einen Template-Sensor anlegen, der es mitbringt, und ihn hier "
            "zuordnen. Ab dann füllt eedc die Stundenmittel aus der Statistik nach, so weit sie "
            "zurückreicht — Stunden, für die HA keine Statistik geführt hat, bleiben leer. "
            "Kommt der Wert stattdessen über MQTT (Datenquelle „Inbound“ statt des HA-Sensors), "
            "entstehen die Stundenmittel aus der 5-Minuten-Mitschrift von eedc — ab der Zuordnung, "
            "nicht rückwirkend."
        ),
        investition_id=inv.id,
    )


def _pflicht_ohne_eintrag(
    eintraege: list[dict], quellen: dict, vorhandene_typen: set,
) -> set[str]:
    """Feld-IDs, die die Datenquellen-Fläche heute als „pflicht" einstuft.

    Entscheid Gernot 13.10.2026: der MQTT-Check erwartet ein Feld ohne
    gespeicherte Quellenwahl nur, wenn es **Pflicht** ist. Die Antwort gibt
    dieselbe Funktion wie auf der Fläche (`api/routes/datenquellen.py`,
    §2i-6): `stufe_bedarf_ein` — sie kennt die Basis-Felder, die
    ALTERNATIV-Gruppen (ein belegtes Geschwister deckt, N-391) und
    `pflicht_am_geraet` (N-456). Hier steht nur die Eingabe-Zuordnung aus den
    Einträgen von `build_expected_topics`, dieselben Schlüssel wie dort.

    ⚠ **Ein Unterschied zur Fläche, bewusst:** „belegt" ist hier die
    GESPEICHERTE Quellenwahl (`sensor_mapping["quellen"]`, wie der Entscheid
    sie fasst); die Fläche nimmt zusätzlich die 3-Stufen-Auflösung und
    schreibt deren positive Evidenz beim nächsten Aufruf fest. Bis dahin kann
    hier ein Alternativ-Feld als Pflicht gelten, das die Fläche schon gedeckt
    sieht — der Check erwartet dann höchstens, was er vor dem Entscheid auch
    erwartet hat.
    """
    from backend.services.datenquellen_resolver import (
        QUELLE_KEINE, feld_id_aus_match_key,
    )
    from backend.services.datenquellen_validierung import stufe_bedarf_ein

    def _belegt(fid: str) -> bool:
        eintrag = quellen.get(fid)
        return (
            isinstance(eintrag, dict)
            and eintrag.get("quelle", QUELLE_KEINE) != QUELLE_KEINE
        )

    eingabe = []
    for e in eintraege:
        mk = e["match_key"]
        fid = feld_id_aus_match_key(mk)
        eingabe.append({
            "id": fid,
            "feld": e.get("feld", ""),
            "typ": e.get("typ", "basis"),
            "belegt": _belegt(fid),
            "bedarf": e.get("bedarf", "optional"),
            "bedarf_gruppe": e.get("bedarf_gruppe"),
            "bedingung_anlage": e.get("bedingung_anlage"),
            "inv_id": str(mk[1]) if str(mk[0]).startswith("inv_") else None,
            "pflicht_am_geraet": bool(e.get("pflicht_am_geraet")),
        })
    return {
        fid for fid, stufe in stufe_bedarf_ein(eingabe, vorhandene_typen).items()
        if stufe.get("bedarf") == "pflicht"
    }


def _sensor_orte(mapping: dict) -> dict[str, str]:
    """Sensor-Id → Schlüssel ``basis:<key>`` bzw. ``inv:<id>:<feld>`` des Mappings (E4: «Beheben» springt auf das Feld des
    ersten betroffenen Sensors, ``ziele.ziel_datenquelle_schluessel``)."""
    orte: dict[str, str] = {}
    for key, m in (mapping.get("basis") or {}).items():
        if isinstance(m, dict) and m.get("sensor_id"):
            orte.setdefault(m["sensor_id"], f"basis:{key}")
    for inv_id, d in (mapping.get("investitionen") or {}).items():
        for feld, m in ((d.get("felder") or {}).items() if isinstance(d, dict) else ()):
            if isinstance(m, dict) and m.get("sensor_id"):
                orte.setdefault(m["sensor_id"], f"inv:{inv_id}:{feld}")
    return orte


@dataclass
class _LtsKontext:
    """Was die Befund-Phase von ``SensorChecks._check_sensor_mapping_lts`` braucht (RF-66, Bauform RF-1).

    Die drei Sensor-Listen ``(sensor_id, label)`` aus ``_lts_sensoren_sammeln`` und die Antwort von HAs
    Langzeitstatistik: ``missing`` (kein ``statistics_meta``-Eintrag) und ``ohne_sum`` (Eintrag ohne Summen-Spalte).
    """

    kat: CheckKategorie
    kwh_sensors: list[tuple[str, str]]
    counter_sensors: list[tuple[str, str]]
    stand_sensors: list[tuple[str, str]]
    missing: set[str] = field(default_factory=set)
    ohne_sum: set[str] = field(default_factory=set)
    orte: dict[str, str] = field(default_factory=dict)  # E4: Sensor-Id → Mapping-Schlüssel (`_sensor_orte`)


class SensorChecks:
    """Prüfungen für Sensor-Mapping-LTS-Verfügbarkeit und MQTT-Topics."""

    async def _eautos_unter_wallbox(
        self, anlage: Anlage, mqtt_zaehler: Optional[set[str]],
        investitionen: list,
    ) -> set[str]:
        """IDs (als str, wie im `match_key`) der E-Autos, deren Ladung heute eine
        Wallbox mit Ladezähler deckt (#425) — leer, wenn keine das tut.

        Die Regel ist anlagenweit (`wallbox_deckt_ladung_ab`): deckt eine Wallbox,
        gilt das für jedes E-Auto der Anlage, wie im Tages-/Stundenpfad.

        ``investitionen``: alle Investitionen der Anlage — der Aufrufer lädt sie
        einmal und liest daraus auch die Gerätefrage (N-746).
        """
        from backend.services.snapshot.keys import (
            extract_quellen_energy, feld_hat_zaehler,
        )
        from backend.services.snapshot.komponenten_beitraege import (
            wallbox_deckt_ladung_ab,
        )
        from backend.services.snapshot.reader import (
            MQTT_AKTIV_TAGE, mqtt_zaehler_keys,
        )

        if not any(i.typ == "e-auto" for i in investitionen):
            return set()
        if mqtt_zaehler is None:
            mqtt_zaehler = await mqtt_zaehler_keys(
                self.db, anlage.id,
                seit=datetime.now() - timedelta(days=MQTT_AKTIV_TAGE),
            )
        from backend.services.snapshot.feld_bis_grenze import mapping_des_tags
        from backend.services.snapshot.keys import quellen_aus_mapping

        # K1 2i: die Zuordnung des heutigen Tags — ohne «vor Beginn» (N10: die Topic-Erwartung bleibt bei der Zuordnung von heute)
        sensor_mapping = await mapping_des_tags(self.db, anlage, date.today(), vor_beginn=False)
        inv_map = sensor_mapping.get("investitionen", {}) or {}
        quellen_energy = quellen_aus_mapping(sensor_mapping)
        if not wallbox_deckt_ladung_ab(
            investitionen, sensor_mapping,
            ist_verfuegbar=lambda inv, feld: feld_hat_zaehler(
                ((inv_map.get(str(inv.id)) or {}).get("felder") or {}).get(feld),
                f"inv:{inv.id}:{feld}", quellen_energy, mqtt_zaehler,
            ),
            datum=date.today(),
        ):
            return set()
        return {str(i.id) for i in investitionen if i.typ == "e-auto"}

    # ─── MQTT-Topic-Abdeckung (Issue #134) ───────────────────────────────

    async def _check_mqtt_topic_abdeckung(
        self, anlage: Anlage, mqtt_zaehler: Optional[set[str]] = None,
    ) -> list[CheckErgebnis]:
        """
        Prüft ob die erwarteten MQTT-Inbound-Topics tatsächlich ankommen.

        Issue #134: Schließt die Lücke zwischen dynamischer Konsumenten-Seite
        (Erwartungsliste aus `field_definitions.py`) und statisch hartkodierter
        Publisher-Seite (HA-Automationen). Wenn ein Topic erwartet, aber nie
        empfangen wird oder veraltete Werte trägt, ist die Publisher-Seite
        gegen die Konsumenten-Seite gedriftet.

        Erwartet wird seit dem Entscheid vom 13.10.2026 nur, was belegt (auf
        MQTT-Inbound oder Gateway zugeordnet) oder ohne Eintrag Pflicht ist —
        die Filterkette steht unten, eine Stufe je Begründung.

        Args:
            mqtt_zaehler: `sensor_key`s mit angekommenen MQTT-Zählerständen
                (`snapshot/reader.mqtt_zaehler_keys`, Fenster `MQTT_AKTIV_TAGE`)
                — dieselbe Menge, die `_check_energieprofil_abdeckung` bekommt;
                der Orchestrator erhebt sie einmal. ``None`` ⇒ hier erheben.
                Gebraucht nur für die Wallbox-Regel (#425).
        """
        from backend.services.mqtt_inbound_service import get_mqtt_inbound_service
        from backend.services.mqtt_topic_registry import build_expected_topics
        from backend.services.datenquellen_resolver import (
            erwartet_inbound_topic, feld_id_aus_match_key,
        )
        from backend.core.field_definitions.bedingungen import (
            anlage_typen_mit_kontext, groesse_gibt_es_am_geraet,
        )
        from backend.models.investition import Investition
        from backend.models.settings import Settings as SettingsModel
        from backend.utils.investition_filter import aktiv_jetzt

        kat = CheckKategorie.MQTT_TOPIC_ABDECKUNG
        ergebnisse: list[CheckErgebnis] = []

        service = get_mqtt_inbound_service()
        # N-849: Der Dienst hält `_running` auch, während er den Broker nicht
        # erreicht (Reconnect-Schleife); ob die Verbindung lebt, sagt
        # `cache.verbunden`. Ohne Verbindung kann kein Topic ankommen — dann gilt
        # dieser Befund, nicht „Topics erwartet, nie empfangen“ (falsche Ursache).
        if service is None or not service._running or not service.cache.verbunden:
            # Kategorie nur anzeigen, wenn der Nutzer MQTT-Inbound bewusst
            # aktiviert hat. Sonst stiller Skip — wer MQTT nicht nutzt, soll
            # die Kategorie gar nicht erst sehen.
            result = await self.db.execute(
                select(SettingsModel).where(SettingsModel.key == "mqtt_inbound")
            )
            setting = result.scalar_one_or_none()
            inbound_enabled_in_settings = bool(
                setting and setting.value and setting.value.get("enabled")
            )
            if not inbound_enabled_in_settings:
                self._nicht_ausfuehrbar_merken("MQTT-Topic-Abdeckung", "MQTT-Import aus")
                return []
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.INFO, code="mqtt_subscriber_laeuft_nicht",
                meldung="MQTT-Inbound aktiviert, aber nicht mit dem Broker verbunden",
                details=(
                    "eedc ist nicht mit dem Broker verbunden — er ist nicht "
                    "erreichbar, lehnt die Verbindung ab, oder die Zugangsdaten "
                    "stimmen nicht. Prüfe Broker-Adresse und "
                    "Zugangsdaten der MQTT-Broker-Verbindung, oder "
                    "schalte dort „Daten über MQTT empfangen“ ab, wenn du keine "
                    "Live-Daten via MQTT brauchst."
                ),
                ziel=ziel_block("integration", "mqtt-broker"),
            ))
            return ergebnisse

        # `nur_manuell`-Felder sind kein erwartetes Topic — sie sind bewusst
        # nicht zuordenbar; als „nie empfangen" gemeldet wären sie eine Lücke,
        # die niemand schließen kann (dieselbe Begründung wie bei den
        # Preis-Slots in `_basis_preis_eintraege`).
        # Ebenso `ohne_leser` (N-780): ein Energie-Topic, das eedc annimmt, aber
        # nicht verarbeitet — auch bei gesetzter MQTT-Quelle (Bestand) nicht
        # anmahnen, sonst fordert der Check ein Topic, das niemand liest.
        #
        # `zustand`-Felder ebenso (#263 K-2): Der MQTT-Inbound-Parser ist
        # `float(payload)` — ein Betriebsmodus kann über MQTT gar nicht
        # ankommen, und die Fläche bietet ihn dort auch nicht an. Als „nie
        # empfangen" gemeldet stünde hier ein Dauer-Hinweis auf ein Topic, auf
        # das niemand publizieren soll. Sie tragen deshalb schon in der
        # Registry ein leeres `topic`.
        #
        # Und drittens (F-50, #389): Felder, deren Quelle der Anwender bewusst
        # auf „Keine" oder einen HA-Sensor gesetzt hat. Die Erwartungsliste
        # kommt aus der Felder-Registry und kannte die Zuordnung bis v4.0.22
        # gar nicht — vier auf „Keine" gestellte Felder standen deshalb
        # dauerhaft als „erwartet, nie empfangen" in den Warnungen.
        # Begründung je Quelle in `erwartet_inbound_topic` (Gateway bleibt
        # bewusst drin: sein Re-Publish landet im selben Cache).
        quellen = (anlage.sensor_mapping or {}).get("quellen") or {}
        if not isinstance(quellen, dict):
            quellen = {}
        #
        # Und viertens (#425 gruaGit): die Energie-Felder eines E-Autos, dessen
        # Ladung eine Wallbox mit Ladezähler in Betrieb deckt. Dort zählt die
        # Wallbox (Konzept Regel 6, N-555) — der Tages-/Stundenpfad nimmt diese
        # Felder am Auto gar nicht, und `_check_energieprofil_abdeckung`
        # überspringt das Auto aus demselben Grund. Dieselbe Regel, dieselbe
        # Funktion wie die Beitragsschicht (`wallbox_deckt_ladung_ab`), mit
        # derselben Zählerfrage (`feld_hat_zaehler`: HA-Sensor oder angekommene
        # MQTT-Stände). `v2h_entladung_kwh` bleibt bei einem V2H-fähigen Auto
        # erwartet: die Rückspeisung misst keine Wallbox. (Ohne `v2h_faehig`
        # nimmt sie die fünfte Stufe heraus.)
        investitionen = list((await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id)
        )).scalars().all())
        eauto_ohne_energie = await self._eautos_unter_wallbox(
            anlage, mqtt_zaehler, investitionen,
        )
        #
        # Und fünftens (N-746): Größen, die es an diesem Gerät nicht gibt. Die
        # Energie-Liste kommt aus `get_alle_felder_fuer_investition` — bewusst
        # ohne Bedingungsfilter, weil die Datenquellen-Fläche und die
        # Migrationen alle Felder brauchen; die Aufrufer werten `bedingung`
        # selbst aus. Ungefiltert stand hier am E-Auto ohne „V2H-fähig"
        # `v2h_entladung_kwh`, am Speicher ohne Netzladung `ladung_netz_kwh`,
        # an der WP ohne getrennte Strommessung `strom_heizen_kwh` und
        # `strom_warmwasser_kwh` dauerhaft als „erwartet, nie empfangen" —
        # Topics, auf die niemand publizieren soll. Dieselbe Frage wie der
        # Monatsdaten-Check und die Beitragsschicht: `groesse_gibt_es_am_geraet`,
        # die HARTE Sorte. Erweiterte Felder (untypisch, nicht unmöglich, z. B.
        # die Betriebsart-Felder an einer Nicht-Luft-Luft-WP) lässt diese Stufe
        # stehen; sie sind nie Pflicht und fallen ohne Eintrag in der sechsten.
        # Gestellt für beide Investitions-Listen; die Live-Liste kommt schon
        # gerätegefiltert (`get_live_felder_fuer_investition` wirft
        # URTEIL_NEIN heraus), und der Helfer kennt ihre Keys nicht (fail-open)
        # — dort ist die Frage heute ein No-op.
        inv_parameter = {str(i.id): i.parameter for i in investitionen}
        #
        # Und sechstens (Entscheid Gernot 13.10.2026): erwartet wird ein Feld
        # nur, wenn es BELEGT ist — eine gespeicherte Quellenwahl, die nicht
        # „Keine"/HA ist (also MQTT-Inbound oder Gateway; die anderen nimmt
        # schon `erwartet_inbound_topic` heraus) — oder wenn es ohne Eintrag
        # PFLICHT ist, nach derselben Einstufung wie die Datenquellen-Fläche
        # (`_pflicht_ohne_eintrag`). Bis dahin galt „ohne Eintrag ⇒ erwartet"
        # für jedes Feld: eine Luft-Wasser-WP trug die acht Betriebsart-Felder
        # (erweitert, optional), ein E-Auto ohne Wallbox seine optionalen
        # Lade-Felder dauerhaft als „erwartet, nie empfangen". Folge, bewusst
        # mitgenommen: ein optionales, nie zugeordnetes Feld meldet der Check
        # nicht mehr — der #134-Zweck gilt für Pflicht und Belegtes.
        # Die Investitionen wie in `build_expected_topics` (`aktiv_jetzt`),
        # einmal geladen und durchgereicht: dieselbe Liste für die Topics und
        # für die Typenmenge (`bedingung_anlage`).
        aktive = list((await self.db.execute(
            select(Investition).where(
                Investition.anlage_id == anlage.id, aktiv_jetzt(),
            )
        )).scalars().all())
        topics = await build_expected_topics(self.db, anlage, investitionen=aktive)
        pflicht = _pflicht_ohne_eintrag(
            topics, quellen, anlage_typen_mit_kontext(aktive),
        )
        erwartet = [
            e for e in topics
            if not e.get("nur_manuell") and not e.get("zustand") and not e.get("ohne_leser")
            and erwartet_inbound_topic(quellen, feld_id_aus_match_key(e["match_key"]))
            and (
                feld_id_aus_match_key(e["match_key"]) in quellen
                or feld_id_aus_match_key(e["match_key"]) in pflicht
            )
            and not (
                e["match_key"][0] == "inv_energy"
                and e["match_key"][1] in eauto_ohne_energie
                and e["match_key"][2] in _EAUTO_FELDER_UNTER_WALLBOX
            )
            and not (
                e["match_key"][0] in ("inv_energy", "inv_live")
                and not groesse_gibt_es_am_geraet(
                    e["typ"], e["feld"], inv_parameter.get(e["match_key"][1]),
                )
            )
        ]
        if not erwartet:
            return ergebnisse

        live_data = service.cache.get_all_live_raw().get(anlage.id, {})
        energy_data = service.cache.get_all_energy_raw().get(anlage.id, {})
        basis_live: dict = live_data.get("basis", {})
        inv_live: dict = live_data.get("inv", {})

        now = datetime.now()
        # Schwellwerte: live ≤ 2 min (sensorgetrieben), energy ≤ 10 min
        # (alle-5-Pattern + Puffer). Oberhalb gilt der Wert als veraltet.
        LIVE_MAX_AGE = timedelta(minutes=2)
        ENERGY_MAX_AGE = timedelta(minutes=10)

        nie_empfangen: list[str] = []
        veraltet: list[tuple[str, int]] = []  # (topic, alter_minuten)
        geraete_nie: list[int] = []  # E4: Gerät des ersten Topics je Befund (Sprung auf das Gerät)
        geraete_alt: list[int] = []

        for entry in erwartet:
            mk = entry["match_key"]
            kategorie = entry["kategorie"]
            threshold = LIVE_MAX_AGE if kategorie == "live" else ENERGY_MAX_AGE

            ts: Optional[datetime] = None
            kind = mk[0]
            if kind == "basis_live":
                pair = basis_live.get(mk[1])
                if pair:
                    _, ts = pair
            elif kind == "basis_energy":
                pair = energy_data.get(mk[1])
                if pair:
                    _, ts = pair
            elif kind == "inv_live":
                pair = inv_live.get(mk[1], {}).get(mk[2])
                if pair:
                    _, ts = pair
            elif kind == "inv_energy":
                pair = energy_data.get(f"inv/{mk[1]}/{mk[2]}")
                if pair:
                    _, ts = pair

            inv_id = [int(mk[1])] if kind in ("inv_live", "inv_energy") and str(mk[1]).isdigit() else []
            if ts is None:
                nie_empfangen.append(entry["topic"])
                geraete_nie += inv_id
            elif now - ts > threshold:
                age_min = int((now - ts).total_seconds() // 60)
                veraltet.append((entry["topic"], age_min))
                geraete_alt += inv_id

        if nie_empfangen:
            # Voller Topic-Pfad statt nur des letzten Segments (#389): „leistung_w"
            # gibt es an jedem Gerät — erst der Pfad sagt, an welchem. Der Melder
            # konnte die Warnung ohne ihn nicht auf ein Gerät zurückführen.
            beispiele = ", ".join(nie_empfangen[:6])
            if len(nie_empfangen) > 6:
                beispiele += f" (+{len(nie_empfangen) - 6} weitere)"
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="mqtt_topics_nie_empfangen",
                meldung=f"{len(nie_empfangen)} MQTT-Topic(s) erwartet, nie empfangen",
                details=(
                    "Der Subscriber läuft, aber für diese Topics liefert noch "
                    "keine Quelle Daten. Mögliche Ursachen: Publisher-Automation "
                    "(HA-Automation, ioBroker, Node-RED) noch nicht eingerichtet, "
                    "oder Investitions-IDs nach Re-Import nicht in der Automation "
                    "nachgezogen. Felder, die du nicht über MQTT lieferst, stellst "
                    "du in den Datenquellen auf „Keine“ — dann "
                    "erwartet eedc sie hier nicht mehr. Optionale Felder "
                    "erwartet eedc hier nur, wenn du ihnen dort MQTT oder das "
                    "Gateway als Quelle zugeordnet hast. "
                    "Wenn du keine Live-Daten via MQTT brauchst, "
                    "kannst du „Daten über MQTT empfangen“ in der "
                    "MQTT-Broker-Verbindung abschalten. "
                    f"Betroffen: {beispiele}"
                ),
                ziel=ziel_datenquelle(geraet=geraete_nie[0] if geraete_nie else None),
            ))

        if veraltet:
            beispiele = "; ".join(
                f"{t} (vor {a} min)" for t, a in veraltet[:5]
            )
            if len(veraltet) > 5:
                beispiele += f" (+{len(veraltet) - 5} weitere)"
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="mqtt_topics_veraltet",
                meldung=f"{len(veraltet)} MQTT-Topic(s) mit veralteten Werten",
                details=(
                    "Live-Topics sollten innerhalb 2 min, Energy-Topics innerhalb "
                    "10 min aktualisiert werden. Mögliche Ursache: "
                    "Publisher-Automation läuft nicht oder hat ihre Quelle "
                    "verloren. Wenn du keine Live-Daten via MQTT brauchst, "
                    "kannst du „Daten über MQTT empfangen“ in der "
                    "MQTT-Broker-Verbindung abschalten. "
                    f"Betroffen: {beispiele}"
                ),
                ziel=ziel_datenquelle(geraet=geraete_alt[0] if geraete_alt else None),
            ))

        if not nie_empfangen and not veraltet:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="mqtt_ok",
                meldung=f"Alle {len(erwartet)} erwarteten MQTT-Topics aktuell empfangen",
            ))

        return ergebnisse

    # ─── Sensor-Mapping LTS-Verfügbarkeit (v3.24.1) ──────────────────────

    async def _check_sensor_mapping_lts(self, anlage: Anlage) -> list[CheckErgebnis]:
        """
        Prüft ob die im Sensor-Mapping verwendeten Sensoren in HA's Long-Term-
        Statistics-Tabelle landen.

        Sensoren ohne `state_class` fehlen dort und liefern für kWh-basierte
        Monatswerte und Vollbackfill keine Daten — der Energy-Filter im Wizard
        wurde in v3.24.1 aufgeweicht (damit z.B. Nibe-Roh-Counter ohne Metadaten
        für WP-Starts auswählbar sind), und damit kann ein Nutzer auch
        versehentlich einen LTS-losen Sensor in ein kWh-Feld eintragen. Diese
        Kategorie macht das sichtbar:

        - **kWh-Feld + nicht in LTS** → WARNING (Korrektur-Werkzeuge wirken nicht)
        - **Counter-Feld + nicht in LTS** → WARNING (Korrektur-Werkzeuge wirken nicht;
          jeder Aussetzer permanent verloren, einzelne Stunden können fehlen)
        - **Stand-Feld + nicht in LTS** → WARNING (eigener Text, s. u.)
        - **kWh-/Counter-Feld + in LTS, aber OHNE Summen-Spalte** → WARNING
          (`state_class: measurement` statt `total_increasing`; die Aggregation
          kann daraus keine Deltas bilden — s. u.)
        - **Stand-Feld ohne Summen-Spalte** → **kein Befund**, s. u.
        - **kWh-Feld + LTS-Eintrag mit Summen-Spalte** → OK

        ⚑ **Der Stand-Zweig ist seit D3 (22.08.2026) getrennt — und er nimmt dem
        Counter-Zweig einen Fall WEG, den dieser falsch beantwortet hat.**
        `zaehlerstand` steht in `KUMULATIVE_COUNTER_FELDER` (`snapshot/keys.py`)
        und lief deshalb durch den **Counter**-Zweig. Der verlangt eine
        Summen-Spalte — ein **Stand** braucht sie nicht: `get_value_at`
        liest ihn mit `als_stand=True` ausschließlich aus `state` und nie aus
        `sum` (F-58, `ha_statistics_service._value_at_wert`). Ein Gas- oder
        Wasserzähler mit `state_class: measurement` funktioniert vollständig
        und bekam trotzdem *„Counter-Sensor ohne Summen-Spalte — Korrektur-
        Werkzeuge wirken nicht"*, samt eines Rats (Verbrauchszähler-Helfer
        anlegen), der für einen Zählerstand die **falsche** Empfehlung ist: Der
        Helfer zählt eine Menge, der Anwender will die Zahl auf seinem Zähler.
        Dieselbe Klasse wie F-60 — eine Meldung, die für ihre eigene Zielgruppe
        nicht stimmt.

        **Was bleibt:** „nicht in LTS" gilt für einen Stand genauso. Ohne
        `statistics_meta`-Zeile liefert `get_value_at` gar nichts
        (`get_metadata` → `None`), und der Zähler bekommt überhaupt keinen
        mitgeschriebenen Stand — der „zweite, stille Fall" aus dem
        v4.0.25-CHANGELOG.

        Geprüft werden nur **Energie-Felder** (Einheit kWh/Wh/MWh) und die
        reinen Counter. Preis-, km-, Anzahl- und Temperatur-Slots sind hier
        nicht zuständig — s. Filter unten.

        Der dritte Fall ist der stille: HA legt auch für `measurement` eine
        `statistics_meta`-Zeile an, nur ohne `sum`. Wer bloß die Existenz prüft,
        meldet OK, während `get_hourly_kwh_deltas_for_day` jede Zeile dieses
        Sensors überspringt und Cockpit/Tag auf 0 bleibt. Betroffen ist vor allem
        die Familie, bei der `state_class` von Hand nachgetragen wird
        (bitShake/Tasmota — Tasmota-Discovery setzt gar keins, HA-Core #104305);
        `measurement` ist dort der bekannte Griff daneben.
        Forum simon42 #89667/44.

        **Phasenform (RF-66, 5.11.2026).** ``_lts_sensoren_sammeln`` sammelt die Sensor-IDs je kWh-, Counter- und
        Stand-Feld (Live-Mappings ignoriert, ``pv_gesamt`` bewusst ohne Präzedenz-Guard, stillgelegte Geräte
        übersprungen, N-310-Adressen aufgelöst); der Orchestrator fragt HAs Langzeitstatistik **einmal** nach
        Summen-Fähigkeit (nicht nur Existenz) und reicht die Antwort in einem ``_LtsKontext`` an ``_lts_befunde``, die
        die Meldungen in fester Reihenfolge bildet (kWh fehlt · Counter fehlt · kWh ohne Summe · Counter ohne Summe ·
        Stand fehlt · Stand OK · kWh OK). Texte und Reihenfolge wie vorher.
        """
        from backend.services.ha_statistics_service import get_ha_statistics_service

        kat = CheckKategorie.SENSOR_MAPPING_LTS
        ergebnisse: list[CheckErgebnis] = []

        mapping = anlage.sensor_mapping or {}
        if not mapping:
            return []

        kwh_sensors, counter_sensors, stand_sensors = self._lts_sensoren_sammeln(anlage, mapping)

        if not kwh_sensors and not counter_sensors and not stand_sensors:
            return []

        ha_service = get_ha_statistics_service()
        if not ha_service.is_available:
            # E5 V3 (Teil B Nr 116 ⇒ 21): keine eigene Zeile mehr — die Lage nennt `betriebsart_standalone` (Datenquelle –
            # aktiver Pfad), die Kopfzeile zählt die Prüfung als nicht ausführbar (V4, Gegenprüfung N3).
            self._nicht_ausfuehrbar_merken("Sensoren gegen die Langzeitstatistik", "Standalone")
            return ergebnisse

        # Summen-fähig statt nur „vorhanden" (2026-07-29): ein Sensor mit
        # `state_class: measurement` steht in `statistics_meta`, hat aber kein
        # `has_sum` — `get_hourly_kwh_deltas_for_day` überspringt ihn dann
        # vollständig. Vorher meldete dieser Check dafür OK, während Cockpit/Tag
        # auf 0 stand (Forum simon42 #89667/44).
        all_sids = list(
            {s for s, _ in kwh_sensors}
            | {s for s, _ in counter_sensors}
            | {s for s, _ in stand_sensors}
        )
        _mit_sum, ohne_sum_sids, missing_sids = await asyncio.to_thread(
            ha_service.filter_summen_faehige_sensor_ids, all_sids
        )
        missing = set(missing_sids)
        ohne_sum = set(ohne_sum_sids)

        ergebnisse.extend(self._lts_befunde(_LtsKontext(
            kat=kat, kwh_sensors=kwh_sensors, counter_sensors=counter_sensors, stand_sensors=stand_sensors,
            missing=missing, ohne_sum=ohne_sum, orte=_sensor_orte(mapping),
        )))
        return ergebnisse

    @staticmethod
    def _lts_sensoren_sammeln(
        anlage: Anlage, mapping: dict,
    ) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
        """Die Sensor-IDs ``(sensor_id, label)`` des Mappings, getrennt nach kWh-, Counter- und Stand-Feld.

        Basis: ``einspeisung``, ``netzbezug``, ``pv_gesamt`` (nur Strategie «sensor»). Investitionen: nur aktive (verwaiste
        Mapping-Einträge bleiben drin), der Feld-Key über ``basis_feld_key`` aufgelöst (N-310); Stand vor Counter
        (D3/F-58), sonst nur Energie-Felder.
        """
        from backend.core.field_definitions import (
            FELD_EINHEITEN, FELD_LABELS, basis_feld_key, einheit_klasse,
            feld_label_fuer_investition, ist_stand_feld,
        )
        from backend.services.sensor_snapshot_service import KUMULATIVE_COUNTER_FELDER

        # Sensor-IDs sammeln, getrennt nach kWh-Feld und Counter-Feld.
        # Live-Mappings (basis.live, inv.live) werden ignoriert — die lesen
        # `state` direkt und brauchen kein LTS.
        counter_fields = {f for fs in KUMULATIVE_COUNTER_FELDER.values() for f in fs}
        kwh_sensors: list[tuple[str, str]] = []      # (sensor_id, label)
        counter_sensors: list[tuple[str, str]] = []
        stand_sensors: list[tuple[str, str]] = []    # Zählerstände (#377/F-58)

        basis = mapping.get("basis") or {}
        # Nur kumulative kWh-Counter prüfen. `strompreis` ist ct/kWh bzw. €/kWh
        # (Live-Preis-Sensor) und braucht kein state_class — wird nur live
        # gelesen, nicht aus LTS aggregiert.
        # (Joachim-PN 2026-05-04: grid_price_monitor wurde fälschlich als
        # fehlender kWh-Sensor gemeldet.)
        #
        # `pv_gesamt` gehört seit 2026-07-29 dazu (N131/M1): der Zählerstand ist
        # über `BASIS_ENERGY_TOPICS` zuordenbar und wird von
        # `aktueller_monat._ha_stats_monatswerte` als `pv_erzeugung_kwh` aus LTS
        # gelesen — ein Sammelzähler ohne state_class liefert dort still nichts.
        # BEWUSST OHNE GUARD „liest die Rechnung ihn diesen Monat überhaupt?":
        # das wäre die Laufzeitfrage, dieser Check beantwortet die
        # Konfigurationsfrage („diesem Feld ist ein Sensor zugeordnet — hat er
        # Langzeitstatistik?"). Die Antwort darauf ist in JEDER Präzedenz-Stufe
        # von `pv_verteilung.resolve_pv_je_modul` dieselbe, und die Stufe kann
        # jeden Monat wechseln (fällt ein String-Sensor aus, ist der
        # Sammelzähler plötzlich die einzige Quelle). Ein Check, der die
        # Präzedenz nachbaut, wäre die zweite Wahrheit neben ihr.
        for key in ("einspeisung", "netzbezug", "pv_gesamt"):
            m = basis.get(key)
            if isinstance(m, dict) and m.get("strategie") == "sensor" and m.get("sensor_id"):
                kwh_sensors.append((m["sensor_id"], f"Basis: {FELD_LABELS.get(key, key)}"))

        # Investitions-Bezeichnungen für aussagekräftige Labels + Lifecycle-Status
        inv_label = {str(i.id): i.bezeichnung for i in (anlage.investitionen or [])}
        heute = date.today()
        inv_aktiv = {str(i.id): i.ist_aktiv_an(heute) for i in (anlage.investitionen or [])}
        # Feld-Label je Typ (R5, ottokar PN 7.11.2026): `feld_label_fuer_investition` — verwaiste Mapping-Einträge
        # (Investition gelöscht) bekommen den Rückfall auf das flache Label.
        inv_obj = {str(i.id): i for i in (anlage.investitionen or [])}

        for inv_id, inv_data in (mapping.get("investitionen") or {}).items():
            if not isinstance(inv_data, dict):
                continue
            # Stillgelegte Investition überspringen (#613 MartyBr, #608-Folge):
            # ein stillgelegter WR braucht seinen alten kWh-Sensor nicht mehr in
            # HA-LTS. Den #608-Sweep (a209f084/1b95ffd8) hat dieser Pfad verpasst,
            # weil er das sensor_mapping-Dict iteriert statt anlage.investitionen.
            # Default True: verwaiste Mapping-Einträge (Inv. gelöscht) weiter melden.
            if not inv_aktiv.get(str(inv_id), True):
                continue
            felder = inv_data.get("felder") or {}
            for feld, m in felder.items():
                if not isinstance(m, dict) or m.get("strategie") != "sensor":
                    continue
                sid = m.get("sensor_id")
                if not sid:
                    continue
                # N-310 — **der Feld-Key kann eine Innengeräte-Adresse tragen**
                # (`betriebsart_strom_kuehlen_kwh-3`, #263). Jede Namens-Tabelle
                # hier führt ihn nur unter dem Basis-Namen; ohne Auflösung
                # liefert `FELD_EINHEITEN` `None`, der Sensor fällt aus dem
                # Energie-Filter und wird **nie** auf `has_sum` geprüft — still,
                # mit einem Label, das den Rohschlüssel zeigt. Wortgleiche
                # Warnung steht seit #263 an `snapshot/keys._is_kumulativ_feld`;
                # `field_definitions` nennt `FELD_EINHEITEN` dort namentlich als
                # Leser, der auflösen muss. Dieser hier tat es als einziger nicht.
                basis = basis_feld_key(feld)
                lbl = f"{inv_label.get(str(inv_id), f'Inv. {inv_id}')}: {feld_label_fuer_investition(inv_obj.get(str(inv_id)), feld)}"
                if ist_stand_feld(basis):
                    # **VOR dem Counter-Zweig**, denn `zaehlerstand` steht in
                    # beiden Mengen — und der Counter-Zweig beantwortet den Fall
                    # falsch (s. Docstring). Über den SoT-Helfer statt über eine
                    # eigene Namensliste: eine zweite handgepflegte Feldliste war
                    # N-259.
                    stand_sensors.append((sid, lbl))
                elif basis in counter_fields:
                    counter_sensors.append((sid, lbl))
                elif einheit_klasse(FELD_EINHEITEN.get(basis)) == "energie":
                    kwh_sensors.append((sid, lbl))
                # sonst: kein Energie-Feld — dieser Check ist nicht zuständig.
                # Die Basis-Ebene zieht diese Grenze seit 2026-05-04 per Whitelist
                # (s. o., Joachim-PN `grid_price_monitor`); auf Investitionsebene
                # fehlte sie, und der Ø-Ladepreis eines Speichers (ct/kWh) wurde
                # als „kWh-Sensor ohne Summen-Spalte" gemeldet — ein Preis-Sensor
                # mit `state_class: measurement` ist aber korrekt konfiguriert und
                # hat naturgemäß kein `has_sum` (Forum simon42 #89667/54, MartyBr).
                # Betrifft ebenso `km_gefahren`, `ladevorgaenge`,
                # `ladung_extern_euro`, `soc`, `warmwasser_temperatur_c`.
                #
                # Einheiten-Filter statt `KUMULATIVE_ZAEHLER_FELDER`: dort fehlen
                # echte kWh-Felder (`ladung_extern_kwh`, `v2h_entladung_kwh`,
                # `verbrauch_sonstig_kwh`), die Zähler-Whitelist würde Deckung
                # VERLIEREN. Gleiche Mechanik wie `_check_sensor_mapping_einheit`.
                # Wächter gegen fehlende `FELD_EINHEITEN`-Einträge:
                # test_daten_checker_lts_summen_spalte.py::test_alle_zaehlerfelder_bleiben_gedeckt

        return kwh_sensors, counter_sensors, stand_sensors

    @staticmethod
    def _lts_befunde(ctx: _LtsKontext) -> list[CheckErgebnis]:
        """Die Meldungen aus HAs Antwort — Summen-fähig statt nur vorhanden; ein Stand braucht keine Summen-Spalte."""
        kat, kwh_sensors, counter_sensors, stand_sensors = ctx.kat, ctx.kwh_sensors, ctx.counter_sensors, ctx.stand_sensors
        missing, ohne_sum = ctx.missing, ctx.ohne_sum
        ergebnisse: list[CheckErgebnis] = []

        kwh_missing = [(sid, lbl) for sid, lbl in kwh_sensors if sid in missing]
        counter_missing = [(sid, lbl) for sid, lbl in counter_sensors if sid in missing]
        kwh_ohne_sum = [(sid, lbl) for sid, lbl in kwh_sensors if sid in ohne_sum]
        counter_ohne_sum = [(sid, lbl) for sid, lbl in counter_sensors if sid in ohne_sum]
        stand_missing = [(sid, lbl) for sid, lbl in stand_sensors if sid in missing]
        # ⛔ **Ein `stand_ohne_sum` gibt es bewusst NICHT.** Ein Stand kommt aus
        # `state`; die Summen-Spalte ist für ihn ohne Bedeutung. Diese Zeile
        # nachzutragen hieße, die Falschmeldung wieder einzubauen, die D3
        # entfernt hat.

        if kwh_missing:
            beispiele = "; ".join(f"{lbl} ({sid})" for sid, lbl in kwh_missing[:5])
            if len(kwh_missing) > 5:
                beispiele += f" (+{len(kwh_missing) - 5} weitere)"
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="kwh_sensoren_nicht_in_lts",
                meldung=f"{len(kwh_missing)} kWh-Sensor(en) nicht in HA-Long-Term-Statistics",
                details=(
                    "Diese Sensoren haben kein state_class — typisch bei Modbus-"
                    "Roh-Werten oder Hersteller-Integrationen ohne Metadaten. "
                    "Folgen: die Korrektur-Werkzeuge der Reparatur-Werkbank "
                    "(Vollbackfill, Verlauf nachrechnen, Per-Tag-Reaggregation) "
                    "wirken auf diese Sensoren nicht — sie lesen alle aus HA's "
                    "LTS. Jeder Aussetzer ist permanent verloren, vergangene "
                    "Monate bleiben leer. Lösung: in Home Assistant unter "
                    "Einstellungen → Geräte & Dienste → Helfer einen "
                    "Verbrauchszähler auf diesen Sensor anlegen, Zurücksetzen "
                    "„nie“ (ohne Zyklus) — der Helfer bringt die nötigen "
                    "Statistik-Angaben mit und behält seinen Namen auch nach "
                    "einem Gerätetausch. Seine Historie beginnt bei null: "
                    "vergangene Monate sammelt Home Assistant nicht nach. "
                    "Alternativ einen anderen Sensor mit "
                    "state_class=total_increasing wählen (oder, wer die YAML "
                    "ohnehin pflegt, state_class per customize ergänzen). "
                    f"Betroffen: {beispiele}"
                ),
                ziel=ziel_datenquelle_schluessel(ctx.orte.get(kwh_missing[0][0], "")),
            ))

        if counter_missing:
            beispiele = "; ".join(f"{lbl} ({sid})" for sid, lbl in counter_missing[:5])
            if len(counter_missing) > 5:
                beispiele += f" (+{len(counter_missing) - 5} weitere)"
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="counter_ohne_state_class",
                meldung=(
                    f"{len(counter_missing)} Counter-Sensor(en) ohne state_class — "
                    "Korrektur-Werkzeuge wirken nicht"
                ),
                details=(
                    "Counter-Felder wie WP-Kompressor-Starts werden über den stündlichen "
                    "Snapshot-Service erfasst. Ohne state_class fehlt aber HA-Long-Term-"
                    "Statistics: damit greifen die Korrektur-Werkzeuge der "
                    "Reparatur-Werkbank nicht (Vollbackfill, Verlauf nachrechnen, "
                    "Per-Tag-Reaggregation lesen alle aus HA's LTS). Jeder Aussetzer "
                    "(HA-/EEDC-Neustart, Polling-Hänger) ist permanent verloren; im "
                    "Normalbetrieb fehlt zusätzlich häufig die letzte Stunde des Tages "
                    "(23–24 Uhr). Empfohlen: in Home Assistant unter Einstellungen → "
                    "Geräte & Dienste → Helfer einen Verbrauchszähler auf diesen "
                    "Sensor anlegen, Zurücksetzen „nie“ (ohne Zyklus) — dann laufen "
                    "alle Reparatur-Werkzeuge auf diesem Zähler. Die Historie des "
                    "Helfers beginnt bei null; Vergangenes sammelt Home Assistant "
                    "nicht nach. Wer die YAML ohnehin pflegt, kann state_class "
                    "stattdessen per customize ergänzen. "
                    f"Betroffen: {beispiele}"
                ),
                ziel=ziel_datenquelle_schluessel(ctx.orte.get(counter_missing[0][0], "")),
            ))

        if kwh_ohne_sum:
            beispiele = "; ".join(f"{lbl} ({sid})" for sid, lbl in kwh_ohne_sum[:5])
            if len(kwh_ohne_sum) > 5:
                beispiele += f" (+{len(kwh_ohne_sum) - 5} weitere)"
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="kwh_ohne_summen_spalte",
                meldung=(
                    f"{len(kwh_ohne_sum)} kWh-Sensor(en) ohne Summen-Spalte — "
                    "Tages- und Stundenwerte bleiben leer"
                ),
                details=(
                    "Diese Sensoren stehen in HA's Langzeitstatistik, aber ohne "
                    "Summen-Spalte: ihr `state_class` ist `measurement` statt "
                    "`total_increasing`. Damit führt HA nur Mittel-/Min-/Max-Werte "
                    "und keine Zählerstände — eedc kann daraus keine Stunden- und "
                    "Tagesdeltas bilden. Die Live-Ansicht ist NICHT betroffen, sie "
                    "rechnet aus den Watt-Sensoren; deshalb sieht man dort Werte, "
                    "während die Tagesansicht im Cockpit und die Stundenwerte auf 0 stehen. "
                    "Lösung: in Home Assistant unter Einstellungen → Geräte & "
                    "Dienste → Helfer einen Verbrauchszähler auf diesen Sensor "
                    "anlegen, Zurücksetzen „nie“ (ohne Zyklus) — er führt die "
                    "Summen-Spalte, die eedc braucht, und der zugeordnete Sensor "
                    "wird dann der Helfer. Seine Historie beginnt bei null: "
                    "Vergangenes sammelt Home Assistant nicht nach. Wer die YAML "
                    "ohnehin pflegt, kann stattdessen `state_class: "
                    "total_increasing` per `customize` setzen (HA-Neustart nötig). "
                    "Danach die Tage über die Reparatur-Werkbank neu berechnen — "
                    "HA sammelt die Summenwerte erst ab der Umstellung. "
                    f"Betroffen: {beispiele}"
                ),
                ziel=ziel_datenquelle_schluessel(ctx.orte.get(kwh_ohne_sum[0][0], "")),
            ))

        if counter_ohne_sum:
            beispiele = "; ".join(f"{lbl} ({sid})" for sid, lbl in counter_ohne_sum[:5])
            if len(counter_ohne_sum) > 5:
                beispiele += f" (+{len(counter_ohne_sum) - 5} weitere)"
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="counter_ohne_summen_spalte",
                meldung=(
                    f"{len(counter_ohne_sum)} Counter-Sensor(en) ohne Summen-Spalte — "
                    "Korrektur-Werkzeuge wirken nicht"
                ),
                details=(
                    "Der laufende Betrieb erfasst diese Counter über den stündlichen "
                    "Snapshot-Service und funktioniert. Ihr `state_class` ist aber "
                    "`measurement` statt `total_increasing`, deshalb führt HA für sie "
                    "keine Summen-Spalte — und alle Korrektur-Werkzeuge lesen genau "
                    "die (Vollbackfill, Verlauf nachrechnen, Per-Tag-Reaggregation). "
                    "Ein Aussetzer lässt sich damit nicht nachholen. Empfohlen: in "
                    "Home Assistant unter Einstellungen → Geräte & Dienste → Helfer "
                    "einen Verbrauchszähler auf diesen Sensor anlegen, Zurücksetzen "
                    "„nie“ (ohne Zyklus) — er führt die Summen-Spalte, die die "
                    "Korrektur-Werkzeuge brauchen, und behält seinen Namen auch nach "
                    "einem Gerätetausch; zugeordnet wird dann der Helfer. Seine "
                    "Historie beginnt bei null: Vergangenes sammelt Home Assistant "
                    "nicht nach. Wer die YAML ohnehin pflegt, kann stattdessen "
                    "`state_class: total_increasing` per `customize` setzen "
                    "(HA-Neustart nötig). "
                    f"Betroffen: {beispiele}"
                ),
                ziel=ziel_datenquelle_schluessel(ctx.orte.get(counter_ohne_sum[0][0], "")),
            ))

        if stand_missing:
            beispiele = "; ".join(f"{lbl} ({sid})" for sid, lbl in stand_missing[:5])
            if len(stand_missing) > 5:
                beispiele += f" (+{len(stand_missing) - 5} weitere)"
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="stand_sensoren_nicht_in_lts",
                meldung=(
                    f"{len(stand_missing)} Zählerstand-Sensor(en) nicht in "
                    "HA-Long-Term-Statistics"
                ),
                details=(
                    "Für diese Sensoren führt Home Assistant keine "
                    "Langzeitstatistik — meist fehlt `state_class`. eedc liest "
                    "den Zählerstand stündlich genau dort, deshalb wird für "
                    "diese Zähler gar kein Stand mitgeschrieben: Anfang, "
                    "Ende und Verbrauch des Zeitraums bleiben leer, und zwar "
                    "ohne dass sonst etwas darauf hinweist. "
                    "Lösung: in Home Assistant unter Einstellungen → Geräte & "
                    "Dienste → Helfer für diesen Sensor `state_class` ergänzen "
                    "(z. B. per `customize`), oder einen Sensor wählen, der sie "
                    "mitbringt. "
                    "Ein Zählerstand ist eine Bestandsgröße — eedc liest ihn aus "
                    "dem Sensor-Zustand und rechnet ihn nicht um. `total_"
                    "increasing` oder ein Verbrauchszähler-Helfer sind dafür "
                    "nicht nötig; `measurement` genügt. Vergangenes sammelt "
                    "Home Assistant nicht nach: die Reihe beginnt ab der "
                    "Umstellung. "
                    f"Betroffen: {beispiele}"
                ),
                ziel=ziel_datenquelle_schluessel(ctx.orte.get(stand_missing[0][0], "")),
            ))

        # E5 V3 (Teil B Nr 122 + 123): eine OK-Zeile für Zählerstand- und kWh-Sensoren; beide Zahlen stehen darin.
        teile = []
        if kwh_sensors and not kwh_missing and not kwh_ohne_sum:
            teile.append(f"{len(kwh_sensors)} kWh-Sensor(en)")
        if stand_sensors and not stand_missing:
            teile.append(f"{len(stand_sensors)} Zählerstand-Sensor(en)")
        if teile:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="stand_sensoren_ok",
                meldung=f"Alle {' und '.join(teile)} in HA-Long-Term-Statistics verfügbar",
                details=(
                    "Für einen Zählerstand wird bewusst keine Summen-Spalte verlangt — er kommt aus dem "
                    "Sensor-Zustand, nicht aus einer Verbrauchssumme."
                ) if stand_sensors and not stand_missing else None,
            ))

        return ergebnisse

    # ─── Sensor ohne Langzeitstatistik: Vorlauf/Rücklauf/Zusatzheizung (P-433-3 S1) ────

    async def _check_sensor_ohne_langzeitstatistik(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Vorlauf-, Rücklauf- oder Zusatzheizungs-Sensor einer Wärmepumpe ohne `state_class: measurement`.

        Live zeigt eedc diese Werte aus dem Sensor-Zustand. Die **Stundenmittel** — der spätere Tagesverlauf der
        Temperaturen — entstehen aber nur aus HAs Langzeitstatistik (Mittelwert-Kanal, rückwirkend nachgefüllt,
        `kanal/nachfuellen.py`), und die führt HA nur für Sensoren mit `state_class: measurement`. Ohne sie bleibt der
        Verlauf leer, ohne dass sonst etwas darauf hinweist (Ü6 der Gegenprüfung P-433-3).

        Eng gefasst: nur aktive Wärmepumpen, nur HA-Zuordnungen (MQTT-Werte haben keine Langzeitstatistik — benannte
        Grenze im Handbuch Wärme & Klima), nur Sensoren, deren State HA liefert. Ohne HA (Standalone) keine Meldung.
        Gelesen wird `state_class` aus dem aktuellen State, derselbe Abruf wie die Einheit im Nachbarn
        `_check_sensor_mapping_einheit`.
        """
        from backend.core.field_definitions import feld_label_fuer_investition
        from backend.models.investition import Investition
        from backend.services.ha_state_service import get_ha_state_service

        kat = CheckKategorie.SENSOR_OHNE_LANGZEITSTATISTIK.value
        heute = date.today()
        inv_live_map = _ha_live_entities(anlage)
        if not inv_live_map:
            return []
        wps = (await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id, Investition.typ == "waermepumpe")
        )).scalars().all()
        slots: list[tuple[object, str, str]] = []
        for inv in wps:
            if not inv.ist_aktiv_an(heute):
                continue
            live = inv_live_map.get(str(inv.id)) or {}
            slots.extend((inv, feld, live[feld]) for feld in _LTS_MITTEL_FELDER if live.get(feld))
        if not slots:
            return []

        ha = get_ha_state_service()
        if not ha.is_available:
            return []
        try:
            klassen = await ha.get_sensor_state_classes([eid for _, _, eid in slots])
        except Exception:  # noqa: BLE001 — HA nicht lesbar: keine Meldung statt einer, die niemand auflösen kann
            return []

        je_geraet: dict[int, tuple[object, list[str]]] = {}
        for inv, feld, eid in slots:
            if eid not in klassen or klassen[eid] == "measurement":
                continue
            je_geraet.setdefault(inv.id, (inv, []))[1].append(f"{feld_label_fuer_investition(inv, feld)} ({eid})")
        return [_meldung_ohne_langzeitstatistik(kat, inv, betroffen) for inv, betroffen in je_geraet.values()]

    # ─── Sensor-Mapping-Einheit: Leistung ↔ Energie (#674 + #200) ────────

    async def _check_sensor_mapping_einheit(self, anlage: Anlage) -> list[CheckErgebnis]:
        """
        Prüft alle gemappten Slots auf Leistung↔Energie-Verwechslung — in BEIDE
        Richtungen, einheiten-getrieben aus `FELD_EINHEITEN` (SoT field_definitions).

        - **Energie-Sensor (kWh) in einem Leistungs-Slot (W)** → ERROR (#674,
          mameier1234): der Zählerstand wird als Momentanleistung gelesen
          (7130 kWh → 7130 W), der live als Residual berechnete Hausverbrauch
          klemmt auf 0. PV/Batterie und der kWh-Tagesverlauf bleiben korrekt,
          deshalb sehen die kWh-Monatschecks (#3/#6) den Fall nicht.
        - **Leistungssensor (W) in einem kWh-Slot** → WARNING (#200): die
          state-Differenz ist eine Leistungs-, keine Energie-Differenz; die
          Laufzeit fällt auf Trapez-Integration zurück (degradiert, nicht null).

        Nur diese eindeutig gefährliche Verwechslung; SoC (%)/Temperatur (°C)/
        Preis (ct/kWh)/km bleiben bewusst außen vor (legitime Einheiten-Varianten
        → Fehlalarm-Risiko). Deterministisch + zeitunabhängig (HA-Einheit statt
        Live-Werte).
        """
        from backend.core.field_definitions import (
            FELD_EINHEITEN, FELD_LABELS, basis_feld_key, einheit_klasse as _klasse, feld_label_fuer_investition,
        )
        from backend.services.live_sensor_config import extract_live_config

        kat = CheckKategorie.SENSOR_MAPPING_EINHEIT

        mapping = anlage.sensor_mapping or {}
        inv_label = {str(i.id): i.bezeichnung for i in (anlage.investitionen or [])}
        inv_obj = {str(i.id): i for i in (anlage.investitionen or [])}

        # Slots sammeln: (entity_id, label, erwartete_klasse) — nur Slots, deren
        # erwartete Einheit (aus FELD_EINHEITEN) Leistung oder Energie ist.
        slots: list[tuple[str, str, str, str]] = []  # E4: dazu der Mapping-Schlüssel (Sprung aufs Feld)

        def _add(eid: Optional[str], schluessel: str, label: str, ort: str) -> None:
            # N-310 — Basis-Key-Auflösung, siehe die ausführliche Begründung in
            # `_check_sensor_mapping_lts`. Hier wiegt sie schwerer als dort: zu
            # den acht kWh-Feldern je Innengerät kommt `leistung_w`, und damit
            # fiel der **#674-ERROR** (kWh-Zähler im Leistungs-Slot ⇒ der live
            # als Residual gerechnete Hausverbrauch klemmt auf 0) für jedes
            # Innengerät aus der Prüfung.
            #
            # ⚠ Gegengeprüft, dass das keinen Fehlalarm baut: `betriebsmodus-3`
            # löst zu `betriebsmodus` auf, dessen Einheit `''` ist ⇒ `_klasse`
            # liefert `None` ⇒ der Zustands-Slot bleibt draußen. Das war vorher
            # nur ZUFÄLLIG richtig (der rohe Key stand gar nicht in der Tabelle);
            # jetzt ist es die Regel aus `ZUSTAND_LIVE_FELDER`, die es trägt.
            erwartet = _klasse(FELD_EINHEITEN.get(basis_feld_key(schluessel)))
            if eid and erwartet:
                slots.append((eid, label, erwartet, ort))

        # Live-Slots (basis + investitionen)
        basis_live, inv_live_map, _, _ = extract_live_config(anlage)
        for key, eid in basis_live.items():
            _add(eid, key, f"{FELD_LABELS.get(basis_feld_key(key), key)} (Live)", f"basis:{key}")
        for inv_id, live in inv_live_map.items():
            name = inv_label.get(str(inv_id), f"Inv. {inv_id}")
            for key, eid in live.items():
                _add(eid, key, f"{name}: {feld_label_fuer_investition(inv_obj.get(str(inv_id)), key)} (Live)",
                     f"inv:{inv_id}:{key}")

        # Basis-Zähler (mapping["basis"][mapping_key] = {strategie, sensor_id})
        for mk, m in (mapping.get("basis") or {}).items():
            if isinstance(m, dict) and m.get("strategie") == "sensor" and m.get("sensor_id"):
                _add(m["sensor_id"], mk, FELD_LABELS.get(mk, mk), f"basis:{mk}")

        # Investitions-Felder (kWh-Zähler etc.)
        for inv_id, inv_data in (mapping.get("investitionen") or {}).items():
            if not isinstance(inv_data, dict):
                continue
            name = inv_label.get(str(inv_id), f"Inv. {inv_id}")
            for feld, m in (inv_data.get("felder") or {}).items():
                if isinstance(m, dict) and m.get("strategie") == "sensor" and m.get("sensor_id"):
                    _add(m["sensor_id"], feld,
                         f"{name}: {feld_label_fuer_investition(inv_obj.get(str(inv_id)), feld)}", f"inv:{inv_id}:{feld}")

        if not slots:
            return []

        from backend.services.ha_state_service import get_ha_state_service
        units = await get_ha_state_service().get_sensor_units([eid for eid, _, _, _ in slots])
        if not units:
            # HA nicht erreichbar (Standalone) → Einheit unbekannt, stiller Skip.
            return []

        ergebnisse: list[CheckErgebnis] = []
        for eid, label, erwartet, ort in slots:
            actual_unit = units.get(eid)
            actual = _klasse(actual_unit)
            # Nur die klare Leistung↔Energie-Verwechslung melden. Unbekannte/
            # andere Einheiten (None) erzeugen keinen Fehlalarm.
            if actual is None or actual == erwartet:
                continue

            if erwartet == "leistung":  # Energie-Sensor im Leistungs-Slot (#674)
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat, schwere=CheckSeverity.ERROR, code="leistungs_slot_energie_sensor",
                    meldung=(
                        f"Leistungs-Slot „{label}\" trägt einen Energie-Sensor "
                        f"(Einheit {actual_unit})"
                    ),
                    details=(
                        "In einen Leistungs-Slot gehört ein Leistungssensor (W/kW), "
                        "kein kWh-Zähler. Der Zählerstand wird sonst als Momentan"
                        "leistung gelesen (z. B. 7130 kWh → 7130 W) — im Live-"
                        "Energiefluss kippt dadurch der berechnete Restverbrauch "
                        f"(klemmt auf 0). Bitte für „{label}\" einen Leistungssensor "
                        f"(W/kW) wählen; aktuell: {eid}."
                    ),
                    ziel=ziel_datenquelle_schluessel(ort),
                ))
            else:  # erwartet == "energie": Leistungssensor im kWh-Slot (#200)
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat, schwere=CheckSeverity.WARNING, code="energie_slot_leistungssensor",
                    meldung=(
                        f"Energie-Slot „{label}\" trägt einen Leistungssensor "
                        f"(Einheit {actual_unit})"
                    ),
                    details=(
                        "In einen Energie-Slot gehört ein kumulativer kWh-Zähler, "
                        "kein Leistungssensor (W/kW). Aus einem Leistungssensor "
                        "lässt sich die Energie nur näherungsweise per Integration "
                        "ableiten (ungenauer, anfällig für Lücken). Bitte für "
                        f"„{label}\" einen kWh-Zähler wählen; aktuell: {eid}."
                    ),
                    ziel=ziel_datenquelle_schluessel(ort),
                ))

        return ergebnisse
