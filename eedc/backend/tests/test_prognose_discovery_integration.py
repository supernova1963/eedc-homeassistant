"""Erkennung über die Integration statt über den Namen (Burkard #401, 31.08.2026).

**Der Fall des Melders.** Burkard hat seine Home-Assistant-Instanz auf Englisch
angelegt. Seine sechs SFML-Entitäten heißen ``sensor.none_expected_daily_
production``, ``sensor.none_forecast_today_remaining`` und so fort — sie fielen
durch die **Präfix**-Liste (kein ``sensor.solar_forecast_ml_``, kein
``sensor.prognose_``) **und** durch die **Suffix**-Liste (kein deutsches
``prognose_heute``). eedc fand null Rollen und sagte es nicht; er half sich mit
sechs Template-Sensoren, die seine Werte unter den gesuchten Namen spiegeln.

**Was hier geprüft wird** — die vier Lagen aus dem Bau-Auftrag, dazu die
Gegenprobe:

* Gernots Instanz (deutsch, gemischte Präfixe) findet weiterhin **alle** Rollen,
  jetzt über die ``unique_id``.
* Burkards Fall (englisch, ``sensor.none_*``) wird gefunden — er war vorher
  vollständig unsichtbar.
* Ein **vorangestellter Bereich** (``sensor.technik_solar_forecast_ml_…``)
  bricht die Erkennung nicht mehr; er bricht den Präfix, nicht die Integration.
* Fällt die Registry aus, trägt der **Anzeigename**; fällt auch der aus, trägt
  das **alte Muster**. ⛔ Der Rückfall ist der Kern der Zusage „niemand wird
  schlechter gestellt" — ohne ihn wäre der Bau eine Verschlechterung für jede
  HA-Version, die eine Stufe nicht liefert.
* **Gegenprobe:** Eine Entität einer *fremden* Integration mit passendem Namen
  wird **nicht** eingesammelt. Eine Mengenabgrenzung, die nur einschließt und
  nie ausschließt, ist keine.

Schwesterdateien: ``test_prognose_discovery_sfml.py`` (das Stundenprofil-Attribut
derselben Discovery), ``test_prognose_quelle_konsistenz.py`` (was der Live-Block
aus der gewählten Quelle macht) und ``test_solcast_tagesprofile_357.py`` (der
Solcast-Pfad, dessen Entity-Auflösung hier mitgeprüft wird).
"""

from __future__ import annotations

import httpx
import pytest

import backend.services.ha_integration_aufloeser as aufl
import backend.services.prognose_discovery as disc

# ── Testgerüst ───────────────────────────────────────────────────────────────


class _FakeResp:
    status_code = 200

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, payload):
        self._payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get(self, *args, **kwargs):
        return _FakeResp(self._payload)


class _FakeHA:
    is_available = True
    api_url = "http://ha.local/api"
    token = "tok"


def _stelle_ha(monkeypatch, states, *, menge=None, registry=None):
    """Stellt HA nach: States über REST, Menge und Registry über den Auflöser.

    ``menge``/``registry`` auf ``None`` heißt **„HA beantwortet das nicht"** —
    genau die Lage, in der die Kaskade eine Stufe tiefer greifen muss.
    """
    monkeypatch.setattr(
        "backend.services.ha_state_service.get_ha_state_service", lambda: _FakeHA()
    )
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: _FakeClient(states))

    async def _menge(domain):
        return menge

    async def _registry():
        return registry

    monkeypatch.setattr(aufl, "integration_entity_ids", _menge)
    monkeypatch.setattr(aufl, "entity_registry_unique_ids", _registry)
    disc.invalidate_cache()


def _sensor(entity_id, *, name="", state="1.0", unit="kWh", attrs=None):
    a = {"friendly_name": name, "unit_of_measurement": unit}
    a.update(attrs or {})
    return {"entity_id": entity_id, "state": state, "attributes": a}


# ── Gernots Instanz: deutsch, gemischte Präfixe ──────────────────────────────
# Entity-IDs und unique_ids am 2026-08-31 an der echten Instanz gemessen
# (`integration_entities` + `config/entity_registry/list`), nicht erfunden.

_ENTRY = "01KTBDJH6DE1NHV9K7P5788Y5F"

_GERNOT_STATES = [
    _sensor("sensor.prognose_heute", name="Prognose (heute)"),
    _sensor("sensor.prognose_heute_rest", name="Prognose (heute Rest)"),
    _sensor("sensor.prognose_morgen", name="Prognose (morgen)"),
    _sensor("sensor.prognose_ubermorgen", name="Prognose Übermorgen"),
    _sensor("sensor.solar_forecast_ml_prognose_nachste_stunde",
            name="Prognose Nächste Stunde"),
    _sensor("sensor.solar_forecast_ml_o_genauigkeit_30_tage",
            name="Ø Genauigkeit 30 Tage", unit="%"),
    _sensor("sensor.planungsprognose_p10_blend", name="Planungsprognose (P10-Blend)"),
    _sensor("sensor.solar_forecast_ml_evcc_solar_prognose",
            name="evcc Solar-Prognose", attrs={"forecast": [{"value": 1}]}),
]

_GERNOT_MENGE = {s["entity_id"] for s in _GERNOT_STATES}

_GERNOT_REGISTRY = {
    "sensor.prognose_heute": f"{_ENTRY}_ml_expected_daily_production",
    "sensor.prognose_heute_rest": f"{_ENTRY}_ml_forecast_remaining",
    "sensor.prognose_morgen": f"{_ENTRY}_ml_forecast_tomorrow",
    "sensor.prognose_ubermorgen": f"{_ENTRY}_ml_forecast_day_after_tomorrow",
    "sensor.solar_forecast_ml_prognose_nachste_stunde": f"{_ENTRY}_ml_next_hour_forecast",
    "sensor.solar_forecast_ml_o_genauigkeit_30_tage": f"{_ENTRY}_ml_avg_accuracy_30d",
    "sensor.planungsprognose_p10_blend": f"{_ENTRY}_ml_conservative_planning_forecast",
    "sensor.solar_forecast_ml_evcc_solar_prognose": f"{_ENTRY}_ml_evcc_forecast",
}

_ALLE_SFML_ROLLEN = {r for _s, r in disc.SFML_PATTERNS}


async def test_gernot_alle_rollen_ueber_unique_id(monkeypatch):
    """Die bestehende (deutsche) Instanz verliert nichts — sie gewinnt den Weg."""
    _stelle_ha(monkeypatch, _GERNOT_STATES,
               menge=_GERNOT_MENGE, registry=_GERNOT_REGISTRY)

    res = await disc.discover_prognose_sensoren("sfml")

    assert set(res.sensoren) == _ALLE_SFML_ROLLEN
    assert res.menge_quelle == "integration_entities"
    assert res.rolle_quelle == "unique_id"
    # Und die Zuordnung stimmt, nicht nur die Anzahl: `_rest` darf nicht auf
    # `heute_kwh` fallen — das war der Grund für die Sortierung im alten
    # Verfahren und muss im neuen genauso halten.
    assert res.sensoren["heute_kwh"].entity_id == "sensor.prognose_heute"
    assert res.sensoren["heute_rest_kwh"].entity_id == "sensor.prognose_heute_rest"
    assert all(s.stufe == "unique_id" for s in res.sensoren.values())


# ── Burkards Fall: englische Instanz, `sensor.none_*` ────────────────────────

_BURKARD_STATES = [
    _sensor("sensor.none_expected_daily_production", name="Expected Daily Production"),
    _sensor("sensor.none_forecast_today_remaining", name="Forecast Today Remaining"),
    _sensor("sensor.none_forecast_tomorrow", name="Forecast Tomorrow"),
    _sensor("sensor.none_energy", name="Energy"),
    _sensor("sensor.solar_forecast_ml_next_hour_forecast", name="Next Hour Forecast"),
    _sensor("sensor.solar_forecast_ml_none", name="None"),
]

_BURKARD_MENGE = {s["entity_id"] for s in _BURKARD_STATES}

_BURKARD_REGISTRY = {
    "sensor.none_expected_daily_production": "01ABC_ml_expected_daily_production",
    "sensor.none_forecast_today_remaining": "01ABC_ml_forecast_remaining",
    "sensor.none_forecast_tomorrow": "01ABC_ml_forecast_tomorrow",
    "sensor.none_energy": "01ABC_ml_forecast_day_after_tomorrow",
    "sensor.solar_forecast_ml_next_hour_forecast": "01ABC_ml_next_hour_forecast",
    "sensor.solar_forecast_ml_none": "01ABC_ml_avg_accuracy_30d",
}


async def test_burkard_englische_instanz_wird_gefunden(monkeypatch):
    """Der gemeldete Fall: vorher null Rollen, jetzt sechs — über die unique_id.

    ⚑ Zwei seiner Entity-IDs (`none_energy`, `ml_none`) tragen **gar keinen**
    Namen; aus der ID ist ihre Rolle nicht zu gewinnen. Genau sie belegen, dass
    die `unique_id` und nicht der Name die tragende Stufe ist.
    """
    _stelle_ha(monkeypatch, _BURKARD_STATES,
               menge=_BURKARD_MENGE, registry=_BURKARD_REGISTRY)

    res = await disc.discover_prognose_sensoren("sfml")

    assert res.sensoren["heute_kwh"].entity_id == "sensor.none_expected_daily_production"
    assert res.sensoren["heute_rest_kwh"].entity_id == "sensor.none_forecast_today_remaining"
    assert res.sensoren["morgen_kwh"].entity_id == "sensor.none_forecast_tomorrow"
    assert res.sensoren["uebermorgen_kwh"].entity_id == "sensor.none_energy"
    assert res.sensoren["genauigkeit_30d"].entity_id == "sensor.solar_forecast_ml_none"
    assert res.rolle_quelle == "unique_id"


async def test_burkard_wurde_vom_alten_verfahren_nicht_gefunden():
    """Der Negativbeweis: das ALTE Verfahren allein findet bei ihm nichts.

    ⚠ Diese Probe fährt bewusst **nur** die letzte Stufe (Präfix + Suffix), also
    genau den Stand vor dem 31.08.2026 — nicht die Kaskade mit abgeschalteten
    oberen Stufen. Ein erster Anlauf tat das und wurde rot: der neu
    hinzugekommene **Namens**-Rückfall findet „Next Hour Forecast" sehr wohl.
    Er hatte recht, und der Bau nicht unrecht — falsch war die Probe, die „ohne
    Registry" mit „wie vorher" verwechselt hat.

    Fiele sie eines Tages grün aus, wäre das kein Fortschritt: dann hätte jemand
    die deutschen Muster um englische ergänzt und damit den nächsten Melder mit
    einer dritten Sprache wieder verloren.
    """
    ergebnis = await aufl.loese_integration_auf(
        domain="solar_forecast_ml",
        praefixe=disc.SFML_PREFIXES,
        unique_kerne={},          # es gab keine unique_id-Stufe
        namens_kerne={},          # und keine Namens-Stufe
        muster=disc.SFML_PATTERNS,
        states=_BURKARD_STATES,
    )

    assert ergebnis.menge_quelle == "praefix"
    # `sensor.none_*` trifft keinen Präfix; nur die beiden mit
    # `sensor.solar_forecast_ml_` sind überhaupt in der Menge, und deren
    # Suffixe sind englisch.
    assert ergebnis.anzahl_entities == 2
    assert ergebnis.treffer == {}


# ── Format-Fall: vorangestellter Bereich ─────────────────────────────────────


async def test_vorangestellter_bereich_bricht_die_erkennung_nicht(monkeypatch):
    """HA erlaubt *Bereich · Gerät · Entität* in wählbarer Reihenfolge.

    Steht der Bereich vorn, bricht der Präfix. Über die Integration ist das
    egal — die Entität gehört ihr, wie auch immer sie heißt.
    """
    states = [
        _sensor("sensor.technik_solar_forecast_ml_prognose_heute",
                name="Technik Prognose (heute)"),
    ]
    _stelle_ha(
        monkeypatch, states,
        menge={"sensor.technik_solar_forecast_ml_prognose_heute"},
        registry={"sensor.technik_solar_forecast_ml_prognose_heute":
                  f"{_ENTRY}_ml_expected_daily_production"},
    )

    res = await disc.discover_prognose_sensoren("sfml")

    assert res.sensoren["heute_kwh"].entity_id == \
        "sensor.technik_solar_forecast_ml_prognose_heute"


# ── Die Rückfälle: niemand wird schlechter gestellt ──────────────────────────


async def test_rueckfall_name_wenn_registry_ausfaellt(monkeypatch):
    """Registry nicht lesbar (alte HA, WS gesperrt) ⇒ der Anzeigename trägt."""
    _stelle_ha(monkeypatch, _GERNOT_STATES, menge=_GERNOT_MENGE, registry=None)

    res = await disc.discover_prognose_sensoren("sfml")

    assert res.sensoren["heute_kwh"].entity_id == "sensor.prognose_heute"
    assert res.sensoren["heute_rest_kwh"].entity_id == "sensor.prognose_heute_rest"
    assert res.sensoren["heute_kwh"].stufe == "name"


async def test_rueckfall_muster_wenn_name_und_registry_ausfallen(monkeypatch):
    """Weder Registry noch Anzeigename ⇒ das alte Entity-ID-Muster trägt.

    Das ist die Zusage aus dem Bau-Auftrag in Reinform: wessen Sensoren heute
    gefunden werden, merkt vom Umbau nichts.
    """
    ohne_namen = [dict(s, attributes={"unit_of_measurement": "kWh"})
                  for s in _GERNOT_STATES]
    _stelle_ha(monkeypatch, ohne_namen, menge=None, registry=None)

    res = await disc.discover_prognose_sensoren("sfml")

    assert res.sensoren["heute_kwh"].entity_id == "sensor.prognose_heute"
    assert res.sensoren["heute_rest_kwh"].entity_id == "sensor.prognose_heute_rest"
    assert res.sensoren["heute_kwh"].stufe == "muster"
    assert res.menge_quelle == "praefix"


# ── Gegenprobe: die Menge muss auch ausschließen ─────────────────────────────


async def test_fremde_integration_mit_passendem_namen_wird_nicht_eingesammelt(monkeypatch):
    """Ein Template-Sensor, der SFML nachahmt, gehört nicht zu SFML.

    Genau diesen Fall gibt es beim Melder wirklich: Burkard hat sich sechs
    Template-Sensoren gebaut, die seine Werte unter den gesuchten Namen
    spiegeln. Nach diesem Bau darf eedc **seine echten** Entitäten nehmen, nicht
    die Spiegel — sonst hätte der Umbau nur die Nachahmung legalisiert.
    """
    echt = "sensor.none_expected_daily_production"
    spiegel = "sensor.prognose_heute"  # sein Template-Sensor, deutscher Name
    states = [
        _sensor(echt, name="Expected Daily Production", state="28.7"),
        _sensor(spiegel, name="Prognose (heute)", state="28.7"),
    ]
    _stelle_ha(
        monkeypatch, states,
        menge={echt},  # nur der echte gehört der Integration
        registry={echt: "01ABC_ml_expected_daily_production"},
    )

    res = await disc.discover_prognose_sensoren("sfml")

    assert res.sensoren["heute_kwh"].entity_id == echt
    assert res.anzahl_entities == 1
    assert all(s.entity_id != spiegel for s in res.sensoren.values())


# ── Solcast: dieselbe Kaskade, eigene Kerne ──────────────────────────────────


async def test_solcast_ueber_unique_id_ohne_praefix(monkeypatch):
    """Solcast vergibt die unique_id OHNE Config-Entry-Präfix — gemessen.

    Hätte der Auflöser auf ``<entry>_<kern>`` bestanden, wäre Solcast durch
    Stufe 1 gefallen und still auf das Namensmuster zurückgerutscht. ``endswith``
    deckt beide Formen ab.
    """
    states = [
        _sensor("sensor.pv_vorhersage_i_dag", name="PV Vorhersage i dag"),
        _sensor("sensor.pv_vorhersage_i_morgen", name="PV Vorhersage i morgen"),
    ]
    _stelle_ha(
        monkeypatch, states,
        menge={s["entity_id"] for s in states},
        registry={
            "sensor.pv_vorhersage_i_dag": "total_kwh_forecast_today",
            "sensor.pv_vorhersage_i_morgen": "total_kwh_forecast_tomorrow",
        },
    )

    res = await disc.discover_prognose_sensoren("solcast")

    assert res.sensoren["heute_kwh"].entity_id == "sensor.pv_vorhersage_i_dag"
    assert res.sensoren["morgen_kwh"].entity_id == "sensor.pv_vorhersage_i_morgen"
    assert res.rolle_quelle == "unique_id"


# ── Der Status sagt, auf welchem Weg ─────────────────────────────────────────


async def test_status_nennt_menge_und_stufe(monkeypatch):
    """Die Abnahme-Oberfläche (`PrognoseQuellenBefund`) braucht beides.

    Ohne diese Felder sieht ein Melder „4 von 8 gefunden" und weiß nicht, ob
    seine HA die Auskunft verweigert oder ob eedc vier Rollen nicht kennt.
    """
    _stelle_ha(monkeypatch, _GERNOT_STATES,
               menge=_GERNOT_MENGE, registry=_GERNOT_REGISTRY)

    status = await disc.discovery_status("sfml")

    assert status["menge_quelle"] == "integration_entities"
    assert status["rolle_quelle"] == "unique_id"
    assert status["anzahl_entities"] == len(_GERNOT_STATES)
    assert status["anzahl_gefunden"] == status["anzahl_gesamt"]
    assert all(r["stufe"] == "unique_id" for r in status["rollen"])


# ── Der Auflöser selbst: Normalisierung ──────────────────────────────────────


@pytest.mark.parametrize(
    "roh,erwartet",
    [
        ("Prognose (heute Rest)", "prognose_heute_rest"),
        ("Ø Genauigkeit 30 Tage", "genauigkeit_30_tage"),
        ("Prognose Übermorgen", "prognose_ubermorgen"),
        ("evcc Solar-Prognose", "evcc_solar_prognose"),
        ("", ""),
    ],
)
def test_namen_normalisierung(roh, erwartet):
    """Klammern, Ø, Umlaute und Bindestriche dürfen keine Rolle kosten."""
    assert aufl._normalisiere(roh) == erwartet


# ── Der dritte Aufrufer: die zweite Solcast-Erkennung ────────────────────────


async def test_solcast_service_nutzt_denselben_aufloeser(monkeypatch):
    """`solcast_service._resolve_solcast_entities` — der zweite Turm ist weg.

    Bis zum 31.08.2026 hatte Solcast **zwei** getrennte Erkennungen: eine in
    `prognose_discovery.py`, eine hier. Beide mit eigener Suffix-Liste, beide
    sprachgebunden. Sie laufen jetzt über denselben Auflöser; unterschiedlich
    sind nur die logischen Schlüssel (`heute` statt `heute_kwh`).

    ⚠ Und der **Vorfilter** muss halten: `…_verbleibende_leistung_heute` endet
    ebenfalls auf `_heute` und darf nicht als Tages-Total durchgehen.
    """
    import backend.services.solcast_service as solc

    states = [
        _sensor("sensor.pv_vorhersage_i_dag", name="PV Vorhersage i dag"),
        _sensor("sensor.pv_vorhersage_i_morgen", name="PV Vorhersage i morgen"),
        _sensor("sensor.solcast_pv_forecast_prognose_verbleibende_leistung_heute",
                name="Prognose verbleibende Leistung heute"),
        _sensor("sensor.solcast_pv_forecast_prognose_spitzenleistung_heute",
                name="Prognose Spitzenleistung heute", unit="W"),
    ]
    _stelle_ha(
        monkeypatch, states,
        menge={s["entity_id"] for s in states},
        registry={
            "sensor.pv_vorhersage_i_dag": "total_kwh_forecast_today",
            "sensor.pv_vorhersage_i_morgen": "total_kwh_forecast_tomorrow",
            "sensor.solcast_pv_forecast_prognose_verbleibende_leistung_heute":
                "get_remaining_today",
            "sensor.solcast_pv_forecast_prognose_spitzenleistung_heute": "peak_w_today",
        },
    )
    solc._resolved_entities = {}
    solc._resolved_ts = 0.0

    aufgeloest = await solc._resolve_solcast_entities()

    assert aufgeloest["heute"] == "sensor.pv_vorhersage_i_dag"
    assert aufgeloest["morgen"] == "sensor.pv_vorhersage_i_morgen"
    # Weder der Rest-Sensor noch die Spitzenleistung sind Tages-Totale.
    assert set(aufgeloest) == {"heute", "morgen"}


async def test_solcast_vorfilter_haelt_wenn_nur_das_muster_traegt(monkeypatch):
    """Der Vorfilter ist genau dann tragend, wenn die Registry ausfällt.

    ⚠ **Eine erste Fassung dieser Probe war stumpf:** Sie stellte die Registry
    bereit, und dann besetzte Stufe 1 den Schlüssel `heute` längst, bevor die
    Muster-Stufe an `…_verbleibende_leistung_heute` überhaupt herankam — der
    Sprengsatz (Vorfilter entfernt) blieb grün. Ein Prüfer, der die Sicherung
    nicht erreicht, prüft sie nicht.

    Hier steht der Rest-Sensor deshalb **vor** dem Tageswert und die Registry
    fehlt: ohne Vorfilter griffe er sich `heute`, und eedc würde ab da die
    Restmenge als Tagesprognose lesen.
    """
    import backend.services.solcast_service as solc

    states = [
        _sensor("sensor.solcast_pv_forecast_prognose_verbleibende_leistung_heute"),
        _sensor("sensor.solcast_pv_forecast_prognose_heute"),
    ]
    _stelle_ha(monkeypatch, states, menge=None, registry=None)
    solc._resolved_entities = {}
    solc._resolved_ts = 0.0

    aufgeloest = await solc._resolve_solcast_entities()

    assert aufgeloest["heute"] == "sensor.solcast_pv_forecast_prognose_heute"


# ── NoxCast (C2 K2-3): nur die Stufe «Kennung», Flächen und Systeme getrennt ──
# Form aus `noxcast-form-2026-12-09/form.json` (Gernots HA, 9.12.2026): `<ULID>_<kern>`; System-Sensoren ohne
# `config_subentry_id`, Dach-Sensoren mit (eigene ULID, NICHT gleich der Subentry-Kennung). Kein NoxCast-Quelltext gelesen.

_NOX_SYS = "01JNOXSYSTEMAAAAAAAAAAAAAA"
_NOX_SYS2 = "01JNOXSYSTEMBBBBBBBBBBBBBB"
_ECHTE_UNIQUE_IDS = aufl.entity_registry_unique_ids   # vor jedem Patch: liest die Einträge (zweite Lesestelle)


def _nox(eid, kern, state, *, ulid=_NOX_SYS, sub=None, entry=_NOX_SYS, attrs=None):
    a = {"schema_version": 1}
    a.update(attrs or {})
    return _sensor(eid, state=state, attrs=a), eid, {"unique_id": f"{ulid}_{kern}", "config_entry_id": entry,
                                                      "config_subentry_id": sub}


def _nox_welt(*, zusatz=()):
    """Zwei Dach-Sensoren «Prognose heute» VOR den System-Sensoren (Werte verschieden), dazu die fünf System-Kerne und
    zwei Kerne, die eedc nicht liest. Returns ``(states, menge, eintraege)``."""
    hourly = {f"2026-12-09T{h:02d}:00:00+01:00": (0.5 if 8 <= h <= 15 else 0) for h in range(24)}
    teile = [
        _nox("sensor.noxcast_ost_prognose_heute", "energy_today", "3.100", ulid="01JDACHOSTXXXXXXXXXXXXXXXX", sub="sub-ost"),
        _nox("sensor.noxcast_west_prognose_heute", "energy_today", "4.200", ulid="01JDACHWESTXXXXXXXXXXXXXXX", sub="sub-west"),
        _nox("sensor.system_noxcast_prognose_heute", "energy_today", "7.300", attrs={"hourly": hourly, "hours": {"08:00": 1}}),
        _nox("sensor.system_noxcast_erwartung_heute", "energy_expected_today", "6.900"),
        _nox("sensor.system_noxcast_erwartung_rest_heute", "energy_expected_remaining_today", "2.100"),
        _nox("sensor.system_noxcast_prognose_morgen", "energy_tomorrow", "11.400"),
        _nox("sensor.system_noxcast_prognose_ubermorgen", "energy_day_after", "9.000"),
        _nox("sensor.system_noxcast_fehler", "forecast_error", "0.4"),
        _nox("sensor.system_noxcast_ueberschuss_heute", "surplus_today", "1.0"),
        *zusatz,
    ]
    states = [t[0] for t in teile]
    return states, {t[1] for t in teile}, {t[1]: t[2] for t in teile}


def _stelle_nox(monkeypatch, states, *, menge, eintraege, sfml=False):
    """Wie ``_stelle_ha``, aber die Registry über die Einträge (``entity_registry_eintraege``); ``entity_registry_unique_ids``
    ist die echte und liest dieselben Einträge. ``sfml`` legt Gernots SFML-Instanz daneben (Menge je Domäne)."""
    alle = list(states) + (list(_GERNOT_STATES) if sfml else [])
    mengen = {"noxcast": menge, "solar_forecast_ml": _GERNOT_MENGE if sfml else set()}
    _stelle_ha(monkeypatch, alle)

    async def _menge(domain):
        return mengen.get(domain, set())

    async def _eintraege():
        return eintraege

    monkeypatch.setattr(aufl, "integration_entity_ids", _menge)
    monkeypatch.setattr(aufl, "entity_registry_eintraege", _eintraege)
    monkeypatch.setattr(aufl, "entity_registry_unique_ids", _ECHTE_UNIQUE_IDS)
    disc.invalidate_cache()


async def test_noxcast_ueber_die_kennung_ohne_flaechen(monkeypatch):
    """Fünf Kerne ⇒ fünf Rollen, alle aus den System-Sensoren; die Attribute ``hourly``/``schema_version`` je Integration,
    die SFML-Regel ``hours`` greift an NoxCast nicht. Gegenprobe im selben Test: ohne die Prüfung von
    ``config_subentry_id`` (derselbe Auflöser über alle States) trägt der Dach-Sensor «Ost» die Rolle ``heute_kwh``."""
    states, menge, eintraege = _nox_welt()
    # Ein fremder Sensor mit passendem Kern gehört nicht zur Integration.
    states.insert(0, _sensor("sensor.anderes_energy_today", state="99"))
    eintraege["sensor.anderes_energy_today"] = {"unique_id": "x_energy_today", "config_entry_id": "fremd",
                                                "config_subentry_id": None}
    _stelle_nox(monkeypatch, states, menge=menge, eintraege=eintraege)

    res = await disc.discover_prognose_sensoren("noxcast")

    assert res.gefunden and res.grund is None and res.fehler is None
    assert {r: s.entity_id for r, s in res.sensoren.items()} == {
        "heute_kwh": "sensor.system_noxcast_prognose_heute",
        "heute_erwartung_kwh": "sensor.system_noxcast_erwartung_heute",
        "heute_rest_kwh": "sensor.system_noxcast_erwartung_rest_heute",
        "morgen_kwh": "sensor.system_noxcast_prognose_morgen",
        "uebermorgen_kwh": "sensor.system_noxcast_prognose_ubermorgen",
    }
    assert (res.wert("heute_kwh"), res.wert("heute_erwartung_kwh"), res.wert("morgen_kwh")) == (7.3, 6.9, 11.4)
    assert all(s.stufe == "unique_id" for s in res.sensoren.values()) and res.rolle_quelle == "unique_id"
    heute = res.sensoren["heute_kwh"]
    assert set(heute.attribute) == {"hourly", "schema_version"} and len(heute.attribute["hourly"]) == 24
    assert heute.attribut is None, "an NoxCast greift die SFML-Regel «hours» nicht"
    assert res.anzahl_entities == 7, "die zwei Dach-Sensoren nehmen nicht teil"

    # Gegenprobe: ohne die Prüfung von config_subentry_id liest die Stufe «Kennung» den ersten Treffer — die Fläche.
    ohne = await aufl.loese_integration_auf(domain="noxcast", praefixe=[], unique_kerne=disc.NOXCAST_UNIQUE_KERNE,
                                            namens_kerne={}, muster=[], states=states)
    assert ohne.treffer["heute_kwh"].entity_id == "sensor.noxcast_ost_prognose_heute"
    assert ohne.treffer["heute_kwh"].item["state"] == "3.100" != "7.300"     # ein anderer Wert als der des Systems

    # SFML im selben Home Assistant: die Rolle heute_kwh trägt weiter `hours` (die Regel hängt an SFML, nicht am Namen).
    sfml_states = [dict(s) for s in _GERNOT_STATES]
    sfml_states[0] = _sensor("sensor.prognose_heute", name="Prognose (heute)", attrs={"hours": {"08:00": 1.5}})
    _stelle_ha(monkeypatch, sfml_states, menge=_GERNOT_MENGE, registry=_GERNOT_REGISTRY)
    assert (await disc.discover_prognose_sensoren("sfml")).attribut("heute_kwh") == {"08:00": 1.5}


async def test_noxcast_nicht_erkannt_mit_grund(monkeypatch, caplog):
    """Andere Form (``schema_version`` ≠ 1 oder fehlt, an einem der gelesenen Sensoren ``NOXCAST_GELESEN``; seit C3 K3-1
    auch «Erwartung Rest heute») · zwei Systeme · Registry nicht lesbar — je «nicht erkannt» mit Grund (Log ``info``);
    SFML wird im selben Home Assistant ohne Registry weiter über den Namen erkannt (der Rückfall für SFML und Solcast
    bleibt). Gegenproben: eine andere ``schema_version`` an «Prognose übermorgen» (Form nicht abgerufen, nicht geprüft),
    die Liste vor K3-1 lässt den Rest ungeprüft, und zwei Dach-Flächen desselben Systems ⇒ erkannt."""
    import logging

    caplog.set_level(logging.INFO, logger=disc.__name__)

    def lage(**aendern):
        states, menge, eintraege = _nox_welt()
        for eid, attrs in aendern.items():
            s = next(x for x in states if x["entity_id"] == f"sensor.system_noxcast_{eid}")
            s["attributes"] = {k: v for k, v in {**s["attributes"], **attrs}.items() if v is not None}
        return states, menge, eintraege

    for aendern, grund in (({"prognose_morgen": {"schema_version": 2}}, disc.GRUND_SCHEMA),
                           ({"erwartung_heute": {"schema_version": None}}, disc.GRUND_SCHEMA),
                           ({"prognose_heute": {"schema_version": True}}, disc.GRUND_SCHEMA),
                           ({"erwartung_rest_heute": {"schema_version": 2}}, disc.GRUND_SCHEMA),     # seit C3 K3-1
                           ({"prognose_ubermorgen": {"schema_version": 2}}, None)):         # Gegenprobe: nicht geprüft
        states, menge, eintraege = lage(**aendern)
        _stelle_nox(monkeypatch, states, menge=menge, eintraege=eintraege)
        res = await disc.discover_prognose_sensoren("noxcast")
        assert (res.gefunden, res.grund) == (grund is None, grund), aendern
        assert res.sensoren == {} or grund is None
    # Gegenprobe zur Liste: ohne «Erwartung Rest heute» in NOXCAST_GELESEN (Stand C2) bliebe die andere Form unbemerkt.
    states, menge, eintraege = lage(erwartung_rest_heute={"schema_version": 2})
    with monkeypatch.context() as m:
        m.setattr(disc, "NOXCAST_GELESEN", ("heute_erwartung_kwh", "morgen_kwh", "heute_kwh"))
        _stelle_nox(m, states, menge=menge, eintraege=eintraege)
        assert (await disc.discover_prognose_sensoren("noxcast")).gefunden
    disc.invalidate_cache()

    # Zwei Systeme: ein zweiter Eintrag mit eigenem Gesamt-Sensor ⇒ nicht erkannt, auch wenn er nach dem ersten steht.
    zweites = _nox("sensor.zweites_noxcast_prognose_morgen", "energy_tomorrow", "5.0", ulid=_NOX_SYS2, entry=_NOX_SYS2)
    states, menge, eintraege = _nox_welt(zusatz=[zweites])
    _stelle_nox(monkeypatch, states, menge=menge, eintraege=eintraege)
    res = await disc.discover_prognose_sensoren("noxcast")
    assert (res.gefunden, res.grund, res.sensoren) == (False, disc.GRUND_MEHRERE, {})
    # Gegenprobe: eine zweite Fläche am selben System (anderes Subentry, gleicher Eintrag) ⇒ erkannt.
    flaeche = _nox("sensor.noxcast_sued_prognose_morgen", "energy_tomorrow", "5.0", ulid="01JDACHSUEDXXXXXXXXXXXXXXX",
                   sub="sub-sued")
    states, menge, eintraege = _nox_welt(zusatz=[flaeche])
    _stelle_nox(monkeypatch, states, menge=menge, eintraege=eintraege)
    res = await disc.discover_prognose_sensoren("noxcast")
    assert res.gefunden and res.grund is None and res.wert("morgen_kwh") == 11.4

    # Registry nicht lesbar ⇒ NoxCast nicht erkannt (kein Rückfall bis zur Lab-Messung); SFML daneben über den Namen.
    states, menge, _ = _nox_welt()
    _stelle_nox(monkeypatch, states, menge=menge, eintraege=None, sfml=True)
    res = await disc.discover_prognose_sensoren("noxcast")
    assert (res.gefunden, res.grund, res.sensoren) == (False, disc.GRUND_REGISTRY, {})
    sfml = await disc.discover_prognose_sensoren("sfml")
    assert sfml.gefunden and sfml.sensoren["heute_kwh"].stufe == "name"
    assert [r.getMessage() for r in caplog.records if "nicht erkannt" in r.getMessage()] == [
        f"Prognose-Discovery noxcast: nicht erkannt — {g}"
        for g in (disc.GRUND_SCHEMA,) * 4 + (disc.GRUND_MEHRERE, disc.GRUND_REGISTRY)]
    assert all(r.levelno == logging.INFO for r in caplog.records if "nicht erkannt" in r.getMessage())


async def test_noxcast_status_und_waehlbarkeit(monkeypatch):
    """C3 K3-1: der Status nennt für NoxCast die fünf NoxCast-Rollen (bis C3 nahm ``discovery_status("noxcast")`` die
    Solcast-Muster) und den Grund, wenn NoxCast nicht erkannt ist; die Route ``/prognose-quellen/status`` trägt je Quelle
    ``waehlbar`` nach ``prognose_router.quelle_waehlbar``. Gegenproben im selben Test: die Solcast-Muster gäben dreizehn
    Rollen ohne «Erwartung heute»; NoxCast ohne Erkennung oder ohne Home Assistant ist nicht wählbar; Solcast ohne
    Home Assistant nur mit dem API-Schlüssel der Anlage."""
    from types import SimpleNamespace

    from fastapi import HTTPException

    from backend.api.routes import prognosen
    from backend.services.prognose_router import ZULAESSIGE_PROGNOSEQUELLEN, quelle_waehlbar

    states, menge, eintraege = _nox_welt()
    _stelle_nox(monkeypatch, states, menge=menge, eintraege=eintraege)
    status = await disc.discovery_status("noxcast")
    assert [r["rolle"] for r in status["rollen"]] == [
        "heute_kwh", "heute_erwartung_kwh", "heute_rest_kwh", "morgen_kwh", "uebermorgen_kwh"]
    assert [r["label"] for r in status["rollen"]][:2] == ["Prognose heute", "Erwartung heute"]
    assert status["gefunden"] and status["anzahl_gefunden"] == status["anzahl_gesamt"] == 5
    assert status["fehlend_wesentlich"] == [] and status["grund"] is None and status["grund_text"] is None
    assert [r["wesentlich"] for r in status["rollen"]] == [True, True, True, True, False]
    alt = [rolle for _s, rolle in disc.SOLCAST_PATTERNS]
    assert len(alt) == 13 and "heute_erwartung_kwh" not in alt       # Gegenprobe: so stand es vor K3-1

    class _Db:
        def __init__(self, anlage):
            self.anlage = anlage

        async def get(self, _modell, _id):
            return self.anlage

    route = await prognosen.get_prognose_quellen_status(anlage_id=None, db=None)
    assert set(route) == {"sfml", "solcast", "noxcast"}
    assert {q: e["waehlbar"] for q, e in route.items()} == {"sfml": False, "solcast": True, "noxcast": True}
    assert route["noxcast"]["rollen"] == status["rollen"]

    # NoxCast mit anderer Form: nicht erkannt, mit Grund, nicht wählbar.
    states[2]["attributes"]["schema_version"] = 2              # «Prognose heute» des Systems
    _stelle_nox(monkeypatch, states, menge=menge, eintraege=eintraege)
    route = await prognosen.get_prognose_quellen_status(anlage_id=None, db=None)
    assert (route["noxcast"]["gefunden"], route["noxcast"]["grund"], route["noxcast"]["waehlbar"]) == (
        False, disc.GRUND_SCHEMA, False)
    # «App: Prognose-Seiten» C5 (Lesedurchgang Punkt 2): der Grund kommt auch in Anwender-Sprache — derselbe Text wie im
    # Daten-Checker (``GRUND_TEXT``), das Kürzel bleibt im Feld ``grund``.
    assert route["noxcast"]["grund_text"] == "NoxCast liefert seine Werte in einer Form, die eedc nicht lesen kann"
    assert route["sfml"]["grund_text"] is None
    assert route["noxcast"]["anzahl_gefunden"] == 0 and route["sfml"]["grund"] is None

    # Ohne Home Assistant: keine Quelle des Home Assistant wählbar; Solcast nur mit dem Schlüssel der Anlage.
    monkeypatch.setattr("backend.services.ha_state_service.get_ha_state_service",
                        lambda: SimpleNamespace(is_available=False))
    disc.invalidate_cache()
    mit = SimpleNamespace(sensor_mapping={"solcast_config": {"api_key": "x"}})
    for anlage, solcast in ((None, False), (SimpleNamespace(sensor_mapping={}), False), (mit, True)):
        route = await prognosen.get_prognose_quellen_status(anlage_id=None if anlage is None else 7, db=_Db(anlage))
        assert {q: e["waehlbar"] for q, e in route.items()} == {"sfml": False, "solcast": solcast, "noxcast": False}
    with pytest.raises(HTTPException) as fehlt:
        await prognosen.get_prognose_quellen_status(anlage_id=99, db=_Db(None))
    assert fehlt.value.status_code == 404
    disc.invalidate_cache()

    # Die Regel selbst: eedc immer; Erkennung ohne Home Assistant zählt nicht; ein fremder Wert nie.
    assert ZULAESSIGE_PROGNOSEQUELLEN == ("eedc", "solcast", "sfml", "noxcast")
    assert quelle_waehlbar("eedc", ha_erreichbar=False)
    assert not quelle_waehlbar("noxcast", ha_erreichbar=False, erkannt=True)
    assert not quelle_waehlbar("noxcast", ha_erreichbar=True, erkannt=False)
    assert not quelle_waehlbar("foo", ha_erreichbar=True, erkannt=True)


async def test_registry_eine_abfrage_zwei_lesestellen(monkeypatch):
    """Die Registry wird EINMAL über WebSocket gefragt; ``entity_registry_unique_ids`` behält seine Form
    (``entity_id → unique_id``), ``entity_registry_eintraege`` liest denselben Zwischenspeicher mit den zwei Kennungen
    (fehlt ein Feld — ältere HA —, steht ``None``)."""
    import json

    import websockets

    verbindungen = []

    class _WS:
        def __init__(self):
            self.antworten = [{"type": "auth_required"}, {"type": "auth_ok"}, {"id": 1, "success": True, "result": [
                {"entity_id": "sensor.a", "unique_id": "01X_energy_today", "config_entry_id": "01X",
                 "config_subentry_id": "sub"},
                {"entity_id": "sensor.b", "unique_id": None},
            ]}]

        async def recv(self):
            return json.dumps(self.antworten.pop(0))

        async def send(self, _text):
            return None

        async def close(self):
            return None

    async def _verbinde(*_a, **_k):
        verbindungen.append(1)
        return _WS()

    monkeypatch.setattr("backend.services.ha_state_service.get_ha_state_service", lambda: _FakeHA())
    monkeypatch.setattr(websockets, "connect", _verbinde)
    aufl.invalidate_cache()
    try:
        assert await aufl.entity_registry_unique_ids() == {"sensor.a": "01X_energy_today", "sensor.b": ""}
        assert await aufl.entity_registry_eintraege() == {
            "sensor.a": {"unique_id": "01X_energy_today", "config_entry_id": "01X", "config_subentry_id": "sub"},
            "sensor.b": {"unique_id": "", "config_entry_id": None, "config_subentry_id": None}}
        assert len(verbindungen) == 1
    finally:
        aufl.invalidate_cache()
