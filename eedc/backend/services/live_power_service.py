"""
Live Power Service - Sammelt aktuelle Leistungswerte aus verfügbaren Quellen.

Datenquellen-Priorität:
  1. MQTT-Inbound Cache (universell, jedes Smarthome)
  2. HA State Service (HA Add-on, sensor_mapping)

MQTT-Inbound überschreibt HA-Werte wo vorhanden.

Sensor-Mapping Struktur (für HA-Modus):
  basis.live: {einspeisung_w: entity_id, netzbezug_w: entity_id}
  investitionen[id].live: {leistung_w: entity_id, soc: entity_id}

MQTT Topic-Struktur (mit sprechenden Namen):
  eedc/{id}_{name}/live/einspeisung_w
  eedc/{id}_{name}/live/netzbezug_w
  eedc/{id}_{name}/live/inv/{id}_{name}/leistung_w
  eedc/{id}_{name}/live/inv/{id}_{name}/soc
"""

import logging
from datetime import date, datetime, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.energie import SONSTIGES_KOMPONENTEN_PREFIX
from backend.core.config import HA_INTEGRATION_AVAILABLE
from backend.core.field_definitions import ist_thema_key, ist_zustand_feld
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.utils.investition_filter import aktiv_jetzt
from backend.services.live_sensor_config import (
    normalize_to_w,
    extract_live_config,
    extract_quellen_live,
)
from backend.services.live_history_service import safe_get_tages_kwh


def _ohne_themen_keys(alle_inv: dict[str, dict]) -> dict[str, dict]:
    """Der Inbound-Cache je Gerät ohne die Themen-Einträge (Themen-Kacheln 4.2.0) — ein Gerät, das **nur**
    Themen-Werte trägt, fehlt ganz, wie ohne Themen. Die Themen liest `betriebsmodus_live.lade_themen_live`."""
    out: dict[str, dict] = {}
    for inv_id, values in alle_inv.items():
        ohne = {k: v for k, v in values.items() if not ist_thema_key(k)}
        if ohne:
            out[inv_id] = ohne
    return out


class LivePowerService:
    """Sammelt aktuelle Leistungswerte aus verfügbaren Quellen."""

    def __init__(self):
        from backend.services.live_kwh_cache import LiveKwhCache
        self._kwh_cache = LiveKwhCache()

    def _collect_values(
        self, anlage: Anlage,
        basis_live: dict[str, str],
        inv_live_map: dict[str, dict[str, str]],
        sensor_values: dict[str, Optional[float]],
        basis_invert: dict[str, bool] | None = None,
        inv_invert_map: dict[str, dict[str, bool]] | None = None,
        quellen_basis: dict[str, tuple] | None = None,
        quellen_inv: dict[str, dict[str, tuple]] | None = None,
    ) -> tuple[dict[str, float], dict[str, dict[str, float]]]:
        """
        Sammelt Werte aus HA-Sensoren und MQTT-Inbound (MQTT überschreibt HA).

        `quellen_basis`/`quellen_inv` (C2a): explizite Datenquellen-Zuordnungen —
        für Felder mit Eintrag gilt GENAU die zugeordnete Quelle (kein Merge/
        Fallback); Felder ohne Eintrag bleiben dem heutigen Merge überlassen
        (Read-Through, Regressionsschutz).

        Returns:
            (basis_values, inv_values)
            basis_values: {"einspeisung_w": float, "netzbezug_w": float}
            inv_values: {inv_id: {"leistung_w": float, "soc": float}}
        """
        basis_values: dict[str, float] = {}
        inv_values: dict[str, dict[str, float]] = {}
        _basis_invert = basis_invert or {}
        _inv_invert = inv_invert_map or {}

        # 1. HA-Sensor-Werte (Prio 2). Invert wird NICHT hier angewendet, sondern
        # EINMAL am final aufgelösten Wert (Schritt 2.6) — quellen-unabhängig.
        for key, entity_id in basis_live.items():
            val = sensor_values.get(entity_id)
            if val is not None:
                basis_values[key] = val

        for inv_id, live in inv_live_map.items():
            for key, entity_id in live.items():
                val = sensor_values.get(entity_id)
                if val is not None:
                    if inv_id not in inv_values:
                        inv_values[inv_id] = {}
                    inv_values[inv_id][key] = val

        # 2. MQTT-Inbound-Werte (Prio 1 — überschreibt HA)
        from backend.services.mqtt_inbound_service import get_mqtt_inbound_service
        mqtt_svc = get_mqtt_inbound_service()
        mqtt_basis: dict[str, float] = {}
        mqtt_inv: dict[str, dict[str, float]] = {}
        if mqtt_svc and mqtt_svc.cache.has_data(anlage.id):
            mqtt_basis = mqtt_svc.cache.get_live_basis(anlage.id)
            basis_values.update(mqtt_basis)

            # HA-Bauform §9 (S1-2, Ü8): Zustandsfelder (Betriebsmodus) trägt der Cache als rohen
            # String — sie gehören nicht in die Leistungswerte (Annotation `float` bleibt wahr). Der
            # Modus erreicht die Sichten über `betriebsmodus_live`, nicht über diesen Pfad; ohne den
            # Filter legte auch ein `quellen`-Eintrag (B8-Stempel) den String über
            # `_apply_quellen_overrides` in `inv_values`.
            # Themen-Kacheln (4.2.0, TH-E1): die Themen-Einträge (`thema_<e>`, Text) gehen vorher heraus — so, als gäbe es
            # sie nicht (`_ohne_themen_keys`): Leistungswerte und Energiefluss bleiben bitgleich (P9).
            mqtt_inv = {
                inv_id: {k: v for k, v in values.items() if not ist_zustand_feld(k)}
                for inv_id, values in _ohne_themen_keys(mqtt_svc.cache.get_all_live_inv(anlage.id)).items()
            }
            for inv_id, values in mqtt_inv.items():
                if inv_id not in inv_values:
                    inv_values[inv_id] = {}
                inv_values[inv_id].update(values)

        # 2.5 Explizite Datenquellen-Zuordnungen anwenden (C2a): pro zugeordnetem
        # Feld GENAU die gewählte Quelle, ohne Merge/Fallback. Nur Felder mit
        # Eintrag werden angefasst → Anlagen ohne neue Zuordnung bleiben identisch.
        self._apply_quellen_overrides(basis_values, quellen_basis, sensor_values, mqtt_basis)
        for inv_id, keys in (quellen_inv or {}).items():
            d = inv_values.get(inv_id) or {}
            self._apply_quellen_overrides(d, keys, sensor_values, mqtt_inv.get(inv_id) or {})
            if d:
                inv_values[inv_id] = d
            else:
                inv_values.pop(inv_id, None)

        # 2.6 Vereinheitlichter Invert (Datenquellen-V4-SoT): Vorzeichen-Flip EINMAL
        # am final aufgelösten Wert — quellen-unabhängig, egal ob der Wert aus HA,
        # MQTT-Inbound oder MQTT-Gateway stammt (Gateway invertiert NICHT mehr im
        # Republish-Transform). `_basis_invert`/`_inv_invert` kommen aus
        # `extract_live_config` = Union(Store `sensor_mapping.invertieren`,
        # Legacy `live_invert`). VOR dem netz_kombi-Split (Schritt 3), damit ein
        # invertierter Kombi-Netzsensor mit korrektem Vorzeichen gesplittet wird.
        for key in _basis_invert:
            if basis_values.get(key) is not None:
                basis_values[key] = -basis_values[key]
        for inv_id, keys in _inv_invert.items():
            d = inv_values.get(inv_id)
            if not d:
                continue
            for key in keys:
                if d.get(key) is not None:
                    d[key] = -d[key]

        # 3. Kombinierten Netz-Sensor auflösen (positiv=Bezug, negativ=Einspeisung)
        netz_kombi = basis_values.pop("netz_kombi_w", None)
        if netz_kombi is not None and "einspeisung_w" not in basis_values and "netzbezug_w" not in basis_values:
            if netz_kombi >= 0:
                basis_values["netzbezug_w"] = netz_kombi
                basis_values["einspeisung_w"] = 0.0
            else:
                basis_values["einspeisung_w"] = abs(netz_kombi)
                basis_values["netzbezug_w"] = 0.0

        return basis_values, inv_values

    @staticmethod
    def _resolve_quelle_value(quelle, entity_id, sensor_values, mqtt_val):
        """Wert der EINEN zugeordneten Quelle (C2a) — kein Fallback auf andere Quellen.

        HA (ha_app/ha_connector): der (W-normalisierte) HA-State der Entity.
        MQTT-Inbound/-Gateway: der Inbound-Cache-Wert (Gateway fließt nach dem
        ziel_key-Fix ebenfalls durch den Inbound-Cache). „keine": None (Feld leer).

        Vorzeichen-Invert ist NICHT hier — er ist quellen-unabhängig im
        vereinheitlichten `sensor_mapping.invertieren`-Store und wird als finaler
        Pass in `_collect_values` (Schritt 2.6) angewendet.
        """
        if quelle in ("ha_app", "ha_connector"):
            return sensor_values.get(entity_id) if entity_id else None
        if quelle in ("mqtt_inbound_standard", "mqtt_gateway"):
            return mqtt_val
        return None  # "keine" oder unbekannt → kein Wert

    def _apply_quellen_overrides(self, values, overrides, sensor_values, mqtt_values):
        """Setzt/entfernt je zugeordnetem Feld den Wert der gewählten Quelle (in-place).

        Invert bleibt hier außen vor — er wird quellen-unabhängig im finalen Pass
        (`_collect_values` Schritt 2.6) auf den Endwert angewendet.
        """
        if not overrides:
            return
        for key, tup in overrides.items():
            quelle, entity_id = tup[0], tup[1]
            val = self._resolve_quelle_value(
                quelle, entity_id, sensor_values, mqtt_values.get(key)
            )
            if val is None:
                values.pop(key, None)
            else:
                values[key] = val

    async def _fetch_ha_states(self, db: AsyncSession, entity_ids: set) -> dict:
        """W-normalisierte States einer Entity-Menge über die aktive HA-Verbindung.

        Nutzt den zentralen `resolve_ha_connection` (Supervisor ODER Remote-HA)
        und holt **genau** die gebrauchten Entities über `fetch_selected_states`
        — nicht mehr den Voll-Dump `/api/states`. Dieselbe Begründung wie im
        Supervisor-Pfad (`ha_state_service`): der Dump kostet auf einer
        gewachsenen Instanz Megabytes, und beide Pfade hängen am 5-s-Poll des
        Live-Cockpits. Einen von beiden zu heilen wäre kein Fix gewesen.

        Nur für explizit zugeordnete quellen-HA-Entities (C2a); der alte
        sensor_mapping-Pfad bleibt Supervisor-gebunden.
        """
        if not entity_ids:
            return {}
        from backend.services.ha_connection import resolve_ha_connection
        from backend.services.ha_state_service import fetch_selected_states
        api_url, token, _ = await resolve_ha_connection(db)
        if not api_url or not token:
            return {}
        roh = await fetch_selected_states(api_url, token, list(entity_ids))
        out: dict = {}
        for eid, st in roh.items():
            if not st:
                continue
            attrs = st.get("attributes", {}) or {}
            unit = attrs.get("unit_of_measurement", "")
            try:
                out[eid] = normalize_to_w(float(st.get("state")), unit)
            except (ValueError, TypeError):
                out[eid] = None
        return out

    async def get_live_data(self, anlage: Anlage, db: AsyncSession) -> dict:
        """
        Holt Live-Daten für eine Anlage.

        Quellen: MQTT-Inbound (Prio 1), HA State Service (Prio 2).
        Returns:
            dict mit Komponenten, Gauges, Summen und Metadaten.
        """
        basis_live, inv_live_map, basis_invert, inv_invert_map = extract_live_config(anlage)
        # C2a: explizite Datenquellen-Zuordnungen der Live-Felder (Read-Through).
        quellen_basis, quellen_inv, quellen_ha = extract_quellen_live(anlage)

        # Prüfe ob MQTT-Daten vorliegen (auch ohne sensor_mapping)
        from backend.services.mqtt_inbound_service import get_mqtt_inbound_service
        mqtt_svc = get_mqtt_inbound_service()
        has_mqtt = mqtt_svc and mqtt_svc.cache.has_data(anlage.id)

        if (not basis_live and not inv_live_map and not has_mqtt
                and not quellen_basis and not quellen_inv):
            return self._empty_response(anlage)

        # Investitionen aus DB laden
        result = await db.execute(
            select(Investition).where(
                Investition.anlage_id == anlage.id,
                aktiv_jetzt(),
            )
        )
        investitionen = {str(inv.id): inv for inv in result.scalars().all()}

        # HA-Sensor-Werte abrufen (alte sensor_mapping-Entities + explizit
        # zugeordnete quellen-HA-Entities).
        all_entity_ids: set[str] = set(quellen_ha)
        for eid in basis_live.values():
            if eid:
                all_entity_ids.add(eid)
        for live in inv_live_map.values():
            for eid in live.values():
                if eid:
                    all_entity_ids.add(eid)

        sensor_values: dict[str, Optional[float]] = {}
        if all_entity_ids and HA_INTEGRATION_AVAILABLE:
            from backend.services.ha_state_service import get_ha_state_service
            ha_service = get_ha_state_service()
            # Batch-Abruf: 1 HTTP-Call statt N einzelne
            batch_result = await ha_service.get_sensor_states_batch(list(all_entity_ids))
            for entity_id in all_entity_ids:
                state = batch_result.get(entity_id)
                if state is not None:
                    value, unit = state
                    # Automatische Einheiten-Konvertierung zu W
                    # HA gibt den State in suggested_unit zurück (z.B. kW statt W)
                    sensor_values[entity_id] = normalize_to_w(value, unit)
                else:
                    sensor_values[entity_id] = None

        # C2a: explizit zugeordnete HA-Entities auch OHNE Supervisor lesen
        # (Remote-HA per LL-Token) — additiv. ⛔ Hier stand bis 2026-08-28
        # „Remote dafür = P3": P3 ist abgeschlossen. Der alte sensor_mapping-Pfad
        # bleibt bewusst supervisor-gebunden; für Remote-HA führt der Weg über die
        # Datenquellen-Fläche (`services/ha_connection.resolve_ha_connection`).
        if quellen_ha and not HA_INTEGRATION_AVAILABLE:
            remote = await self._fetch_ha_states(db, quellen_ha)
            for entity_id, val in remote.items():
                if val is not None:
                    sensor_values[entity_id] = val

        # Werte aus HA + MQTT zusammenführen (+ explizite quellen-Overrides, C2a)
        basis_values, inv_values = self._collect_values(
            anlage, basis_live, inv_live_map, sensor_values,
            basis_invert, inv_invert_map,
            quellen_basis, quellen_inv,
        )

        # Der aktuelle Betriebsmodus je Wärmepumpe (#398). Eigener 60-s-Takt im
        # Service — dieser Aufruf kostet nicht je Live-Poll einen HA-Abruf; die
        # Begründung steht in `betriebsmodus_live.py`. Ohne Klimagerät bzw. ohne
        # Zuordnung ist er ein DB-Zugriff und liefert {}.
        from backend.services.betriebsmodus_live import (
            lade_betriebsmodus_aktion_live,
            lade_betriebsmodus_live,
            lade_staende_live,
            lade_zustaende_live,
        )
        modus_map = await lade_betriebsmodus_live(db, anlage)
        # P-433-1 (E6): die gemessene Ruhe aus demselben Abruf — nur Anzeige.
        aktion_map = await lade_betriebsmodus_aktion_live(db, anlage)
        # P-433-2b K1: Ladezustand, Lademodus, Fahrzeug-Ladezustand, Standort — derselbe Takt wie der Modus.
        zustand_map = await lade_zustaende_live(db, anlage)
        # P-433-2b K4: Kilometerstand je E-Auto — derselbe Takt.
        stand_map = await lade_staende_live(db, anlage)

        # Komponenten + Gauges aufbauen
        from backend.services.live_komponenten_builder import build_komponenten
        build_result = build_komponenten(
            anlage, basis_values, inv_values, investitionen, inv_live_map,
            modus_map=modus_map, aktion_map=aktion_map, zustand_map=zustand_map, stand_map=stand_map,
        )
        komponenten = build_result["komponenten"]
        gauges = build_result["gauges"]
        pv_total_w = build_result["pv_total_w"]
        warmwasser_temperatur_c = build_result["warmwasser_temperatur_c"]


        # Tages-kWh berechnen (inv_types durchreichen um DB-Queries zu sparen)
        inv_types = {str(inv.id): inv.typ for inv in investitionen.values()}
        abgabe_keys = frozenset(
            f"{SONSTIGES_KOMPONENTEN_PREFIX}{inv.id}" for inv in investitionen.values()
            if inv.typ == "sonstiges" and isinstance(inv.parameter, dict)
            and inv.parameter.get("kategorie") == "abgabe"
        )
        # N-536: die geladenen Investitionen tragen die Elternschaft, die der
        # Tages-kWh-Pfad für die BKW-Abtretung braucht — mitgeben spart ihm die
        # eigene Query.
        erzeuger_struktur = list(investitionen.values())
        heute_kwh = await safe_get_tages_kwh(
            anlage, db, 0, self._kwh_cache,
            inv_types=inv_types, erzeuger=erzeuger_struktur,
        )
        gestern_kwh = await safe_get_tages_kwh(
            anlage, db, 1, self._kwh_cache,
            inv_types=inv_types, erzeuger=erzeuger_struktur,
        )

        heute_pv = heute_kwh.get("pv")
        heute_einsp = heute_kwh.get("einspeisung")
        heute_bezug = heute_kwh.get("netzbezug")
        # Teil 2u: Netzladung des Speichers und Netzstrom vom Vortag (nur mit Netzlade-Zähler) — dieselbe Kette wie
        # Cockpit → Tag; Autarkie und Quote kommen als Felder, der Client rechnet nicht.
        from backend.services.energie_profil.netzstrom_im_speicher import netzstrom_fuer_tag

        heute_tag = date.today()
        heute_k = self._tages_kennzahlen(heute_kwh, abgabe_keys, await netzstrom_fuer_tag(db, anlage, heute_tag))
        heute_ev, heute_hv = heute_k["eigenverbrauch"], heute_k["gesamtverbrauch"]

        gestern_pv = gestern_kwh.get("pv")
        gestern_einsp = gestern_kwh.get("einspeisung")
        gestern_bezug = gestern_kwh.get("netzbezug")
        gestern_ev, gestern_hv = self._calc_tages_ev_hv(
            gestern_kwh, abgabe_keys, await netzstrom_fuer_tag(db, anlage, heute_tag - timedelta(days=1)))

        # Per-Komponente Heute-kWh für Tooltips im Energiefluss
        heute_pro_komp: dict[str, float] = {}
        for key, val in heute_kwh.items():
            if key in ("pv", "einspeisung", "netzbezug"):
                continue  # Aggregat-Kategorien überspringen
            if val is not None:
                heute_pro_komp[key] = val
        # Netz: Bezug + Einspeisung separat
        if heute_bezug is not None:
            heute_pro_komp["netz_bezug"] = heute_bezug
        if heute_einsp is not None:
            heute_pro_komp["netz_einspeisung"] = heute_einsp
        # Gesamtverbrauch des Hauses (Layer; Teil 2u: ohne Netzladung und Kappung Eigenverbrauch + Netzbezug)
        if heute_hv is not None:
            heute_pro_komp["haushalt"] = heute_hv

        return {
            "anlage_id": anlage.id,
            "anlage_name": anlage.anlagenname,
            "zeitpunkt": datetime.now().isoformat(),
            "verfuegbar": len(komponenten) > 0,
            "komponenten": komponenten,
            "summe_erzeugung_kw": build_result["summe_erzeugung_kw"],
            "summe_verbrauch_kw": build_result["summe_verbrauch_kw"],
            "verbrauch_gesamt_kw": build_result["verbrauch_gesamt_kw"],
            "summe_pv_kw": round(pv_total_w / 1000, 3),
            "gauges": gauges,
            "heute_pv_kwh": heute_pv,
            "heute_einspeisung_kwh": heute_einsp,
            "heute_netzbezug_kwh": heute_bezug,
            "heute_eigenverbrauch_kwh": heute_ev,
            # Teil 2u: Autarkie, Eigenverbrauchsquote und Netzstrom über den Speicher aus dem Layer (Live-Kacheln).
            "heute_autarkie_prozent": heute_k["autarkie_prozent"],
            "heute_eigenverbrauch_quote_prozent": heute_k["eigenverbrauch_quote_prozent"],
            "heute_netzstrom_ueber_speicher_kwh": heute_k["netzstrom_ueber_speicher"],
            "gestern_pv_kwh": gestern_pv,
            "gestern_einspeisung_kwh": gestern_einsp,
            "gestern_netzbezug_kwh": gestern_bezug,
            "gestern_eigenverbrauch_kwh": gestern_ev,
            "heute_kwh_pro_komponente": heute_pro_komp or None,
            "warmwasser_temperatur_c": warmwasser_temperatur_c,
            # #263 — reine Anzeige je Innengerät, ohne Auswertung. `None` statt
            # leerer Liste, wo nichts ankommt: die Fläche zeigt den Block dann
            # gar nicht, statt leere Zeilen zu stellen.
            "innengeraete": build_result.get("innengeraete") or None,
            # P-433-2b K1: Autos ohne live liefernde Wallbox (Hub-Karte E-Auto); `None` ohne solche Autos.
            "fahrzeuge_ohne_wallbox": build_result.get("fahrzeuge_ohne_wallbox") or None,
        }

    def _empty_response(self, anlage: Anlage) -> dict:
        """Leere Antwort wenn keine Live-Sensoren konfiguriert."""
        return {
            "anlage_id": anlage.id,
            "anlage_name": anlage.anlagenname,
            "zeitpunkt": datetime.now().isoformat(),
            "verfuegbar": False,
            "komponenten": [],
            "summe_erzeugung_kw": 0,
            "summe_verbrauch_kw": 0,
            # P-433-1: ohne Sensoren kein Gesamtverbrauch — `None`, keine 0 (P4).
            "verbrauch_gesamt_kw": None,
            "summe_pv_kw": 0,
            "gauges": [],
            "heute_pv_kwh": None,
            "heute_einspeisung_kwh": None,
            "heute_netzbezug_kwh": None,
            "heute_eigenverbrauch_kwh": None,
            "heute_autarkie_prozent": None,
            "heute_eigenverbrauch_quote_prozent": None,
            "heute_netzstrom_ueber_speicher_kwh": None,
            "gestern_pv_kwh": None,
            "gestern_einspeisung_kwh": None,
            "gestern_netzbezug_kwh": None,
            "gestern_eigenverbrauch_kwh": None,
            "heute_kwh_pro_komponente": None,
            "warmwasser_temperatur_c": None,
            "innengeraete": None,
        }

    @staticmethod
    def _calc_tages_ev_hv(
        kwh: dict[str, Optional[float]],
        abgabe_keys: frozenset[str] = frozenset(),
        netzstrom=None,
    ) -> tuple[Optional[float], Optional[float]]:
        """Eigenverbrauch und Gesamtverbrauch des Tages → ``(eigenverbrauch, gesamtverbrauch)`` — die beiden ersten
        Werte von ``_tages_kennzahlen`` (Schnittstelle der Tests und Aufrufer seit #157)."""
        k = LivePowerService._tages_kennzahlen(kwh, abgabe_keys, netzstrom)
        return k["eigenverbrauch"], k["gesamtverbrauch"]

    @staticmethod
    def _tages_kennzahlen(
        kwh: dict[str, Optional[float]],
        abgabe_keys: frozenset[str] = frozenset(),
        netzstrom=None,
    ) -> dict:
        """Eigenverbrauch, Gesamtverbrauch, Autarkie, Eigenverbrauchsquote und Netzstrom über den Speicher aus den
        Tages-kWh — **über den Layer** (``berechne_verbrauchs_kennzahlen``, Teil 2u), nicht daneben.

        **Eine Regel für alle Werte** (KONZEPT-UNVOLLSTAENDIGE-WERTE §3): jeder Wert wird genau dann geliefert, wenn
        **seine eigenen** Summanden vorliegen — Eigenverbrauch braucht PV und Einspeisung, Gesamtverbrauch und
        Autarkie zusätzlich den Netzbezug, die Quote die PV. Eine Lücke wird unterdrückt, nicht als 0 eingesetzt.

        ``netzstrom`` (``netzstrom_im_speicher.NetzstromTag``, ``None`` ohne Netzlade-Zähler): Netzladung des Tages,
        Netzstrom vom Vortag, η, Kapazität — Netzstrom aus dem Speicher ist kein Eigenverbrauch (Regel 2).

        Teil 2u (Gernot 26.11.2026): bis dahin stand hier eine eigene Formel — Gesamtverbrauch = Eigenverbrauch +
        Netzbezug mit der Kappung des Direktverbrauchs bei 0; an einem Tag mit Netzladung zählte die Ladung doppelt
        (Rainer: 19,3 statt 13,3 kWh), und Autarkie und Quote rechnete der Client.
        """
        from backend.core.berechnungen.verbrauch import berechne_verbrauchs_kennzahlen

        pv = kwh.get("pv")
        einsp = kwh.get("einspeisung")
        bezug = kwh.get("netzbezug")
        aus = {"eigenverbrauch": None, "gesamtverbrauch": None, "autarkie_prozent": None,
               "eigenverbrauch_quote_prozent": None, "netzstrom_ueber_speicher": None}
        if pv is None or einsp is None:
            return aus
        # Batterie-Ladung/-Entladung (Keys: batterie_X_ladung, batterie_X_entladung). `is not None` statt `and v`:
        # eine gemessene 0 ist eine Aussage, keine Lücke.
        bat_ladung = sum(v for k, v in kwh.items() if k.endswith("_ladung") and v is not None)
        bat_entladung = sum(v for k, v in kwh.items() if k.endswith("_entladung") and v is not None)
        # §9.2: die Tagesmenge der Abgabe-Geräte (Schlüssel `sonstige_<id>`) ist kein Eigenverbrauch.
        abgabe = sum(v for k, v in kwh.items() if k in abgabe_keys and v is not None)
        kz = berechne_verbrauchs_kennzahlen(
            pv_erzeugung_kwh=pv, einspeisung_kwh=einsp, netzbezug_kwh=bezug or 0.0,
            speicher_ladung_kwh=bat_ladung, speicher_entladung_kwh=bat_entladung, abgabe_dritte_kwh=abgabe,
            **({} if netzstrom is None else dict(
                speicher_netzladung_kwh=netzstrom.netzladung_kwh,
                speicher_wirkungsgrad_prozent=netzstrom.wirkungsgrad_prozent,
                netz_im_speicher_kwh=netzstrom.netz_im_speicher_vortag_kwh,
                speicher_kapazitaet_kwh=netzstrom.kapazitaet_kwh,
                # Nachtrag N2: bei mehreren Speichern je Speicher (Entladung je Speicher aus `batterie_<id>_entladung`).
                speicher_teile=netzstrom.teile({k[len("batterie_"):-len("_entladung")]: v for k, v in kwh.items()
                                                if k.startswith("batterie_") and k.endswith("_entladung")})
                if hasattr(netzstrom, "teile") else None)),
        )
        eigenverbrauch = round(kz.eigenverbrauch_kwh, 1)
        aus["eigenverbrauch"] = eigenverbrauch
        if pv > 0:
            aus["eigenverbrauch_quote_prozent"] = round(kz.eigenverbrauchsquote_prozent, 1)
        if kz.speicher_netzladung_kwh is not None:
            aus["netzstrom_ueber_speicher"] = round(kz.netzstrom_ueber_speicher_kwh, 1)
        if bezug is None:
            return aus
        # Ohne Netzladung und ohne Kappung die Summe wie bisher (bitgleich); sonst der Gesamtverbrauch des Hauses
        # (Regel 1: PV + Netzbezug + Entladung − Einspeisung − Ladung, einmal bei 0 gekappt).
        mit_netz = kz.speicher_netzladung_kwh is not None
        aus["gesamtverbrauch"] = (
            round(kz.gesamtverbrauch_kwh, 1) if (kz.gekappt or mit_netz) else round(eigenverbrauch + bezug, 1))
        if kz.gesamtverbrauch_kwh > 0:
            aus["autarkie_prozent"] = round(kz.autarkie_prozent, 1)
        return aus

    async def get_tagesverlauf(
        self, anlage: Anlage, db: AsyncSession, tage_zurueck: int = 0,
        *, mit_vortagsrand: bool = False,
    ) -> dict:
        """Delegiert an live_tagesverlauf_service.

        Die Signatur ist eine Kopie der des Ziels und muss mit ihr wandern:
        Mit N-382 bekam das Ziel ``mit_vortagsrand``, dieser Wrapper nicht —
        der Aggregator lief seit v4.0.39 bei jeder Anlage mit Stundenkurve in
        einen ``TypeError`` und schrieb keinen Tag mehr (#408, BMeyendriesch).
        ``test_408_wrapper_signatur_folgt_dem_ziel.py`` hält beide zusammen.
        """
        from backend.services.live_tagesverlauf_service import (
            get_tagesverlauf as _get_tv,
        )
        return await _get_tv(
            anlage, db, tage_zurueck, mit_vortagsrand=mit_vortagsrand,
        )


    # ── Individuelles Verbrauchsprofil (delegiert an live_verbrauchsprofil_service) ──

    async def get_verbrauchsprofil(
        self, anlage: Anlage, db: AsyncSession
    ) -> Optional[dict]:
        """Delegiert an live_verbrauchsprofil_service."""
        from backend.services.live_verbrauchsprofil_service import (
            get_verbrauchsprofil as _get_vp,
        )
        return await _get_vp(anlage, db, self._kwh_cache)

    async def heute_kwh(self, anlage: Anlage, db: AsyncSession) -> dict[str, Optional[float]]:
        """Die Tages-kWh von heute aus derselben Quelle und demselben Zwischenspeicher wie «Auf einen Blick» (H65 = A,
        Abschnitt 4a): *Cockpit → Tag* teilt am laufenden Tag die Entladung je Speicher damit wie Live."""
        return await safe_get_tages_kwh(anlage, db, 0, self._kwh_cache)


# Singleton
_live_power_service: Optional[LivePowerService] = None


def get_live_power_service() -> LivePowerService:
    """Gibt die Singleton-Instanz zurück."""
    global _live_power_service
    if _live_power_service is None:
        _live_power_service = LivePowerService()
    return _live_power_service
