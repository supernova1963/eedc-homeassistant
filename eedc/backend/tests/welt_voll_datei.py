"""Welt «volle Datei-Datenbank» — Diagnose-Paket (Auszug, Paket) und Vollbackup (Sichern) auf derselben Datenlage.

Aus ``test_diagnose_paket_auszug.py`` ausgelagert (Vollbackup S1, 7.12.2026, Bauplan MA-10: geteilte Welt statt einer neuen),
dort unverändert beschrieben: Datei-Datenbank (``create_all`` + ``MIGRATIONS_DDL``) mit **zwei** Anlagen; je Register-Tabelle eine
Zeile je Anlagen-Kette, dazu die Speicherformen der Rundreise und die Geheimnisse (``SPRENG``) an jedem Ort, den das Diagnose-
Paket schwärzt. Zeilen werden roh per ``sqlite3`` geschrieben (die Speicherform steht so, wie sie in der Datei liegt). Fixture
``voll_datei_db`` — die Welt des Diagnose-Pakets, wie sie war.

**Ergänzung Vollbackup** (``ergaenze_backup``, Fixture ``voll_backup_welt``, nur dort): Foto beider Anlagen als Bytes (Anlage 1
bisher Text im BLOB — das bleibt für Zeile 100 der Infothek-Dateien als Grenzfall «Text in einer BLOB-Spalte»), je Anlage ein
Infothek-Eintrag mit ``kundennummer`` und ``ticketsystem_url`` in ``parameter``, einem PDF und einem Bild mit Vorschaubild und
einer Geräte-Verknüpfung, ``community_hash_ausstehend``, alle elf ``settings``-Arten (``GEHEIM`` an den Zugangs-Orten), fünf
Dateien im Ordner der Sicherungen der Sensor-Übernahme (zwei passend, eine mit fremder ``info.json``, eine ohne Muster, eine
einer Anlage, die es nicht gibt). Die Diagnose-Tests sehen die Ergänzung nicht.
"""
from __future__ import annotations

import importlib
import io
import json
import pkgutil
import sqlite3
import zipfile
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest
from sqlalchemy import JSON, Boolean, Date, DateTime, Float, Integer, create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import backend.models as _models
from backend.core.database import Base
from backend.services.diagnose_paket import register as reg

for _m in pkgutil.iter_modules(_models.__path__):
    importlib.import_module(f"backend.models.{_m.name}")

ZEIT_MIKRO = "2026-10-03 14:05:06.123456"
SPRENG = "SPRENGSATZ"
#: Einwertung Master S1: eine fremde Oberschlüssel-Zahl bleibt nur in `investitionen.parameter` stehen.
FREMDE_ZAHL = 987654321012
PARAMETER_ZAHL = 987654321013

#: Ketten-IDs je Anlage a ∈ {1, 2}: Gerät 10+a, Kanal 20+a, Tarif 30+a, PVGIS 40+a, sonstige Zeilen 100·a + n.
EIGENE_ID = {"anlagen": lambda a: a, "investitionen": lambda a: 10 + a, "kanal": lambda a: 20 + a,
             "strompreise": lambda a: 30 + a, "pvgis_prognosen": lambda a: 40 + a}
#: Fremdschlüssel → Kette.
KETTE = {"anlage_id": lambda a: a, "investition_id": lambda a: 10 + a, "kanal_id": lambda a: 20 + a,
         "strompreis_id": lambda a: 30 + a, "prognose_id": lambda a: 40 + a, "parent_investition_id": lambda a: None}


def _platzhalter(spalte) -> object:
    typ = spalte.type
    if isinstance(typ, JSON):
        return None if spalte.nullable else "{}"
    if isinstance(typ, Boolean):
        return 1
    if isinstance(typ, Integer):
        return 7
    if isinstance(typ, Float):
        return 1.5
    if isinstance(typ, DateTime):
        return ZEIT_MIKRO
    if isinstance(typ, Date):
        return "2026-10-03"
    return "Wärme"


def _zeile(t: str, a: int, n: int = 0, **werte) -> dict:
    """Eine vollständige Zeile der Tabelle ``t`` für Anlage ``a`` (Platzhalter je Typ, Kette je Fremdschlüssel)."""
    tab = Base.metadata.tables[t]
    out = {}
    for c in tab.columns:
        if c.name in werte:
            out[c.name] = werte[c.name]
        elif c.name == "id":
            out[c.name] = EIGENE_ID[t](a) if t in EIGENE_ID else 100 * a + n
        elif c.name in KETTE:
            out[c.name] = KETTE[c.name](a)
        else:
            out[c.name] = _platzhalter(c)
    return out


def _schreibe(con: sqlite3.Connection, t: str, zeile: dict) -> None:
    namen = ", ".join(f'"{k}"' for k in zeile)
    con.execute(f'INSERT INTO "{t}" ({namen}) VALUES ({", ".join("?" * len(zeile))})', list(zeile.values()))


def _sensor_mapping(a: int) -> str:
    return json.dumps({
        "basis": {"pv": {"strategie": "sensor", "sensor_id": "sensor.pv", "parameter": {"faktor": 2, "notiz": SPRENG}},
                  "live": {"leistung_w": "sensor.pv_w"}},
        "investitionen": {str(10 + a): {"felder": {"x": {"strategie": "sensor", "sensor_id": "sensor.x"}},
                                        "live": {"betriebsmodus": "select.wp_modus"}}},
        "quellen": {"basis_energy_pv": {"quelle": "ha_connector", "entity_id": "sensor.pv"}},
        "invertieren": {"basis_energy_pv": True}, "historie_hinweis": {"felder": [{"id": "f", "label": "Feld"}], "seit": "2026-01-01"},
        "live_sensors": {"pv": "sensor.pv_w"},
        "solcast_config": {"modus": "api", "api_key": f"{SPRENG}-key", "resource_ids": [f"{SPRENG}-res"]},
        "seriennummer": FREMDE_ZAHL, "aktiv": True, "leer": None,
    })


def _connector_config() -> str:
    return json.dumps({
        "connector_id": "fronius", "field_inv_map": {"pv": 11}, "last_fetch": "2026-10-03T12:00:00",
        "meter_snapshots": {"2026-10-03T12:00:00": {"timestamp": "2026-10-03T12:00:00", "pv_erzeugung_kwh": 12.5}},
        "password": f"{SPRENG}-pw", "host": f"{SPRENG}-host", "username": f"{SPRENG}-user",
        "seriennummer": f"{SPRENG}-sn", "cloud_import": [{"quelle": "x", "credentials": {"token": f"{SPRENG}-ci"}}],
        "geraete_id": FREMDE_ZAHL,
    })


def _parameter() -> str:
    return json.dumps({
        "anzahl_module": 20, "ausrichtung_grad": 15, "neigung": 30, "ausrichtung": "Süd", "kwp": 8.0,
        "beschreibung": "Mein Dach", "innengeraete": [{"id": 1, "bezeichnung": "Wohnzimmer"}],
        "oberflaeche_url": f"https://u:{SPRENG}@wallbox.local/", "stamm_seriennummer": f"{SPRENG}-sn",
        "ansprechpartner_email": f"{SPRENG}@example.org", "hersteller": f"{SPRENG}-hersteller", "phasen": 3,
        "fremd_zahl": PARAMETER_ZAHL,
    })


def _details_json() -> str:
    return json.dumps({"plan_id": "p1", "operation": "neu_aggregieren", "params": {"datum": "2026-10-03", "dyn": "frei"},
                       "korrigiert": [{"key": "basis:pv", "ab_ts": 1, "zeilen": 3}], "host": "192.168.1.5",
                       "unbekannt": f"{SPRENG}-dj", "connector_id": "fronius"})


def _provenance() -> str:
    return json.dumps({"einspeisung_kwh": {"source": "manual:form", "writer": f"{SPRENG}@example.org",
                                           "at": "2026-10-03T12:00:00", "input_hash": "abc123", "abgeleitet": "x"}})


def _ketten_zeilen(con: sqlite3.Connection, a: int) -> None:
    """Je ausgezogene Tabelle eine Zeile der Anlage ``a`` (W-7 d iteriert das Register; eine fehlende Tabelle ist rot)."""
    sonder = {
        "anlagen": dict(anlagenname=f"Haus {a} Süd", standort_strasse=f"{SPRENG}-Strasse 5", mastr_id=f"{SPRENG}-mastr",
                        community_hash=f"{SPRENG}-hash", latitude=50.123456, longitude=8.654321,
                        versorger_daten=json.dumps({"strom": {"kundennummer": f"{SPRENG}-kd"}}),
                        sensor_mapping=_sensor_mapping(a), connector_config=_connector_config(),
                        horizont_daten="[1.0, 2.5]", community_auto_share=1),
        "investitionen": dict(typ="pv-module", bezeichnung="Süddach", ausrichtung="Süd", neigung_grad=30.0,
                              parameter=_parameter()),
        "activity_log": dict(details_json=_details_json(), aktion=f"Fehler token={SPRENG}-akt",
                             details=f"kontakt {SPRENG}@example.org"),
        "monatsdaten": dict(jahr=2026, monat=10, notizen="Notiz", source_provenance=_provenance(),
                            geprueft_gegen='{"a": 1, "a": 2}', sonstige_positionen='[{"bezeichnung": "Wartung", "betrag": 5}]'),
        "investition_monatsdaten": dict(verbrauch_daten='{"ladung_kwh": 12.5, "sonstige_positionen": '
                                                        '[{"bezeichnung": "Öl", "typ": "kosten"}]}',
                                        source_provenance=_provenance()),
        "tages_energie_profil": dict(datum="2026-10-03", stunde=a, betriebsmodus_je_wp='{"14": "Heizen"}',
                                     komponenten='{"pv_11": 1.25}', spannen='{"a": ', source_provenance="{}"),
        "tages_zusammenfassung": dict(datum="2026-10-03", komponenten_kwh='{"pv_11": 12.5}', verworfen="null",
                                      nachtrag=None, pv_prognose_stundenprofil="[0.0, 1.5]",
                                      source_provenance=_provenance()),
        "korrekturprofile": dict(bin_definition='{"wetterklassen": ["klar", "bewölkt"], "variante": "v2"}', faktoren=5),
        "kanal_nachfuellung": dict(ergebnis='{"grund": "fertig", "zeilen": 3}'),
        "emob_ladebloecke": dict(stunden='[{"beginn": "2026-10-03 10:00", "kwh": 1.5}]'),
        "pvgis_prognosen": dict(latitude=50.12348, longitude=8.9, monatswerte='[{"monat": 10, "e_m": 120.5}]'),
        "data_provenance_log": dict(row_pk_json=json.dumps({"anlage_id": a, "jahr": 2026, "monat": 10}),
                                    writer=f"{SPRENG}@example.org", input_hash="abc"),
        "kanal_statistik": dict(start_ts=1_700_000_000 + a, familie="spiegel"),
        "kanal_quelle": dict(gueltig_ab=1_700_000_000, familie="spiegel"),
        "strompreis_zeitfenster": dict(wochentage="0,1,2"),
    }
    for t in sorted(reg.REGISTER):
        if t != "migrations":
            _schreibe(con, t, _zeile(t, a, **sonder.get(t, {})))


def _sonderzeilen(con: sqlite3.Connection) -> None:
    """Speicherformen und Grenzfälle in derselben Spalte; NIE-Tabellen mit Geheimnis."""
    _schreibe(con, "activity_log", _zeile("activity_log", 1, 1, anlage_id=None, details_json="null",
                                          aktion="Scheduler: Wetter-Lauf", details=None))
    _schreibe(con, "activity_log", _zeile("activity_log", 1, 2, details_json=None, aktion="ohne json", erfolg=0))
    _schreibe(con, "data_provenance_log", _zeile("data_provenance_log", 1, 1, field_name="__row__",
                                                 row_pk_json=json.dumps({"investition_id": 11, "jahr": 2026, "monat": 9})))
    _schreibe(con, "data_provenance_log", _zeile("data_provenance_log", 1, 2, row_pk_json='{"id": 5}'))
    _schreibe(con, "data_provenance_log", _zeile("data_provenance_log", 1, 3, row_pk_json='{"anlage_id": 10}'))
    for t in ("api_cache", "anlage_foto", "infothek_eintraege", "infothek_dateien", "infothek_investition", "settings"):
        z = _zeile(t, 1) if t != "settings" else {"key": "unbekannt_x", "value": json.dumps({"x": SPRENG}),
                                                    "updated_at": ZEIT_MIKRO}
        for k, v in list(z.items()):
            if isinstance(v, str) and t != "settings":
                z[k] = f"{SPRENG}-{t}"
        _schreibe(con, t, z)
    con.executemany("INSERT INTO migrations (name, applied_at) VALUES (?, ?)",
                    [("etappe_3c_p2_counter_hourly_backward", "2026-05-01T10:00:00.123456"), ("n780_x", ZEIT_MIKRO)])


def baue_voll_datei_db(pfad: Path) -> None:
    eng = create_engine(f"sqlite:///{pfad}")
    Base.metadata.create_all(eng)
    eng.dispose()
    con = sqlite3.connect(pfad)
    con.execute(reg.MIGRATIONS_DDL)
    for a in (1, 2):
        _ketten_zeilen(con, a)
    _sonderzeilen(con)
    con.commit()
    con.close()


class VollDb:
    def __init__(self, pfad: Path, engine):
        self.pfad = pfad
        self.engine = engine
        macher = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        @asynccontextmanager
        async def sitzungen():
            async with macher() as s:
                yield s
                await s.commit()

        self.sitzungen = sitzungen

    def roh(self) -> sqlite3.Connection:
        return sqlite3.connect(self.pfad)


@pytest.fixture
async def voll_datei_db(tmp_path):
    pfad = tmp_path / "voll.db"
    baue_voll_datei_db(pfad)
    engine = create_async_engine(f"sqlite+aiosqlite:///{pfad}")
    try:
        yield VollDb(pfad, engine)
    finally:
        await engine.dispose()


# ─── Ergänzung Vollbackup ────────────────────────────────────────────────────────────────────────────────────────

#: Marke der Zugangsdaten der Ergänzung (darf in keinem Backup-Mitglied stehen).
GEHEIM = "GEHEIM-ZUGANG"
FOTO = b"\xff\xd8\xff\xe0FOTO\x00\x01" * 50
VORSCHAU = b"\x89PNG\r\n\x1a\nVORSCHAU\x00"
PDF = b"%PDF-1.4\n" + bytes(range(256)) * 20

#: Alle elf ``settings``-Arten (Bauplan Fassung 1 §3.2), Präfix-Schlüssel je Anlage.
EINSTELLUNGEN = {
    "mqtt_inbound": {"enabled": True, "host": "broker.local", "port": 1883, "username": "eedc", "password": f"{GEHEIM}-mqtt"},
    "mqtt_export": {"enabled": True, "sensor_paket_stand": 3, "abgewaehlte_sensoren": ["pv_heute"],
                    "zuletzt_publiziert": {"a1": "2026-10-03T12:00:00", "a2": "2026-10-03T12:05:00"}},
    "ha_remote": {"enabled": True, "base_url": "http://ha.local:8123", "token": f"{GEHEIM}-ha"},
    "einstellungen_pin": {"pin_hash": f"{GEHEIM}-pin"},
    "sperre_secret": f"{GEHEIM}-sperre",
    "custom_import_templates": {"Mein Zähler": {"spalten": ["datum", "wert"]}},
    "community_nachsende_lauf": {"stand": "v1", "anlagen": [1, 2], "lauf_erledigt": True},
    "wetter_altbestand_nachzug": {"1": "2026-10-01", "2": "2026-10-02"},
    "mqtt_export_reste": {"stand": "v1", "pruefbar": True, "anlagen": {"9": 3}},
    "korrektur_lauf:lauf-a1": {"anlage_id": 1, "sensor_key": "basis:netzbezug", "status": "fertig", "tage": ["2026-10-03"]},
    "korrektur_lauf:lauf-a2": {"anlage_id": 2, "sensor_key": "basis:pv", "status": "offen", "tage": []},
    "gehaltene_tage:1": {"basis:einspeisung": {"2026-10-03": ["ohne_stunden", 3.0]}},
    "gehaltene_tage:2": {"basis:einspeisung": {"2026-10-04": ["ohne_stunden", 1.0]}},
}

#: Dateien im Ordner der Sicherungen: Name → ``info.json.anlage_id``.
SICHERUNGEN = {"1-basis_netzbezug-lauf-a1.zip": 1, "2-tage-0123456789.zip": 2, "1-fremd-x.zip": 2, "kaputt.zip": 1,
               "3-waise-x.zip": 3}


def _sicherung(pfad: Path, anlage_id: int) -> None:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("info.json", json.dumps({"anlage_id": anlage_id, "sensor_key": "basis:netzbezug"}))
        z.writestr("tabellen/kanal_statistik.json", json.dumps({"spalten": ["kanal_id"], "zeilen": [[20 + anlage_id]]}))
    pfad.write_bytes(puffer.getvalue())


def ergaenze_backup(pfad: Path, daten_verz: Path) -> None:
    con = sqlite3.connect(pfad)
    con.execute("UPDATE anlage_foto SET daten = ?, thumbnail = ? WHERE anlage_id = 1", (FOTO, VORSCHAU))
    _schreibe(con, "anlage_foto", _zeile("anlage_foto", 2, dateiname="dach.jpg", mime_type="image/jpeg", daten=FOTO[::-1],
                                         thumbnail=VORSCHAU, created_at=ZEIT_MIKRO, updated_at=ZEIT_MIKRO))
    con.execute("UPDATE anlagen SET community_hash_ausstehend = 'ausstehend-1' WHERE id = 1")
    for a in (1, 2):
        eintrag = 100 * a + 1
        _schreibe(con, "infothek_eintraege", _zeile(
            "infothek_eintraege", a, 1, bezeichnung=f"Stromvertrag {a}", kategorie="stromvertrag", notizen="Ablesung im März",
            ansprechpartner_id=None, parameter=json.dumps({"kundennummer": f"K-{a}-4711", "anbieter": "Stadtwerke Süd",
                                                           "ticketsystem_url": "https://kunde.example.org/ticket"})))
        _schreibe(con, "infothek_dateien", _zeile("infothek_dateien", a, 1, eintrag_id=eintrag, dateiname="vertrag.pdf",
                                                  dateityp="pdf", mime_type="application/pdf", daten=PDF, thumbnail=None))
        _schreibe(con, "infothek_dateien", _zeile("infothek_dateien", a, 2, eintrag_id=eintrag, dateiname="zähler.jpg",
                                                  dateityp="image", mime_type="image/jpeg", daten=FOTO, thumbnail=VORSCHAU))
        _schreibe(con, "infothek_investition", _zeile("infothek_investition", a, 1, infothek_eintrag_id=eintrag))
    con.executemany("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                    [(k, json.dumps(v), ZEIT_MIKRO) for k, v in EINSTELLUNGEN.items()])
    con.commit()
    con.close()
    ordner = daten_verz / "sicherung-sensoruebernahme"
    ordner.mkdir(parents=True, exist_ok=True)
    for name, anlage_id in SICHERUNGEN.items():
        _sicherung(ordner / name, anlage_id)


@dataclass
class BackupWelt:
    pfad: Path
    daten_verz: Path


@pytest.fixture
def voll_backup_welt(tmp_path) -> BackupWelt:
    """Die volle Datei-Datenbank mit der Ergänzung Vollbackup; ``daten_verz`` = Ordner der Datenbank (wie im Betrieb)."""
    daten = tmp_path / "daten"
    daten.mkdir()
    pfad = daten / "eedc.db"
    baue_voll_datei_db(pfad)
    ergaenze_backup(pfad, daten)
    return BackupWelt(pfad, daten)
