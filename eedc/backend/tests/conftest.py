"""Pytest-Konfiguration und gemeinsame Fixtures für Backend-Akzeptanztests.

Bündelt das pro-Datei duplizierte `_session_ctx`-Boilerplate aus den
Akzeptanztests (Aufräum-Plan E nach v3.31.5). Pytest ist seit v3.27.x
der einzige Test-Runner — der frühere Dual-Mode (Standalone-Script-
Aufruf mit `__main__`-Runner) ist abgelöst.

Auch `sys.path`-Einbindung für `from backend...`-Imports erfolgt hier
einmal zentral statt pro Test-Datei.
"""

from __future__ import annotations

import sys
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parents[2]  # eedc/
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

import ipaddress
import os
import shutil
import socket
import tempfile

import pytest
import pytest_asyncio
from sqlalchemy import create_engine as _create_sync_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# ── Die Produktiv-Engine zeigt im Testlauf NIE auf `data/eedc.db` (N-414 · N-532) ──
#
# `backend/core/database.py` baut seine Engine beim Import aus `DATABASE_URL`
# (Default: `eedc/data/eedc.db`, die Entwickler-Datenbank). Alles, was nicht über
# die `db`-Fixture läuft — `log_activity` mit eigener Sitzung, die echte Lifespan
# in `test_n237_…` (`init_db` + Datenmigrationen + Scheduler-Start), der
# L2-Cache-Persist des Prognose-Kanons — schrieb bis zum 19.09.2026 in genau
# diese Datei: je Lauf 12–20 echte Aktivitätszeilen („Connector-Tagesabruf",
# „E-Mob-Heimladung konsolidiert" …), und die nie disposte Pool-Verbindung
# meldete am Ende des funktionsweiten Loops „Event loop is closed" (N-414, die
# wandernde Warnung — 0/1/8/12 je Lauf, je nach Worker-Zuteilung). Gemessen mit
# `plans/n414-sonden/sonde_checkout.py`: 69 Pool-Checkouts der Produktiv-Engine
# in 15 Testdateien. Deshalb hier, VOR dem ersten Import von `backend.core.database`,
# eine Wegwerf-Datei je Worker; ihr Schema entsteht einmal synchron, damit ein
# Protokolleintrag dort landen kann statt still zu scheitern.
_TEST_DB_DIR = tempfile.mkdtemp(prefix="eedc-tests-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB_DIR}/eedc.db"
# Die Lifespan (`main.py`) startet ohne dieses Flag Scheduler, Recovery-Task und
# Sofort-Prefetch — Hintergrundarbeit, die den Test-Loop überlebt und nichts prüft.
os.environ.setdefault("EEDC_DISABLE_SCHEDULER", "true")

from backend.core.database import Base  # noqa: E402
import backend.models  # noqa: E402,F401 — registriert alle Tabellen an `Base`

_sync_engine = _create_sync_engine(f"sqlite:///{_TEST_DB_DIR}/eedc.db")
Base.metadata.create_all(_sync_engine)
_sync_engine.dispose()


# Ablage der geteilten Kanal-Datenstände (``kanal_bilanz_gleichheit._geteilt``, Test-Index Stufe 3 Phase B): einmal im
# Hauptprozess angelegt; die xdist-Arbeiter erben die Umgebung und teilen den Ordner. Abgeräumt nur vom Prozess, der ihn anlegte.
_KANAL_WELTEN_EIGEN = "EEDC_KANAL_WELTEN" not in os.environ
if _KANAL_WELTEN_EIGEN:
    os.environ["EEDC_KANAL_WELTEN"] = tempfile.mkdtemp(prefix="eedc-kanal-welten-")


def pytest_sessionfinish(session, exitstatus):  # noqa: ARG001
    shutil.rmtree(_TEST_DB_DIR, ignore_errors=True)
    if _KANAL_WELTEN_EIGEN:
        shutil.rmtree(os.environ["EEDC_KANAL_WELTEN"], ignore_errors=True)


def pytest_configure(config):
    """Commit-Satz (Test-Index Stufe 3, Teil E): ``EEDC_COMMIT_SATZ=1`` nimmt die Nacht-Liste aus der Sammlung; ohne Schalter
    wirkt das Modul nicht (``backend/tests/commit_satz_auswahl.py``). Gegenproben (Phase B, Entscheid Gernot 2.12.2026): ohne
    ``EEDC_GEGENPROBEN=1`` nimmt ``backend/tests/gegenproben_auswahl.py`` die Liste ``gegenproben.txt`` aus der Sammlung."""
    from backend.tests import commit_satz_auswahl, gegenproben_auswahl

    if not config.pluginmanager.is_registered(commit_satz_auswahl):
        config.pluginmanager.register(commit_satz_auswahl, "eedc-commit-satz")
    if not config.pluginmanager.is_registered(gegenproben_auswahl):
        config.pluginmanager.register(gegenproben_auswahl, "eedc-gegenproben")


@pytest.fixture(autouse=True)
def _kanal_merken_leer():
    """HA-Bauform S5 E-S5-1c: der Speicher der Kanal-Tage je Prozess (``services/kanal/merken.py``) überlebt keinen Test —
    ein Worker öffnet viele Datenbanken; die Engine-Marke trennt sie, dies hält zusätzlich jeden Test kalt am Beginn."""
    from backend.services.kanal import merken

    merken.leeren()
    yield
    merken.leeren()


@pytest.fixture(autouse=True)
def _vorhalten_leer():
    """Ladezeiten Stufe 2: die Ablage der vorgehaltenen Antworten (``core/vorhalten.py``) hängt an Pfad und Abfrage, nicht an
    der Datenbank — ein Worker öffnet viele Datenbanken mit derselben Anlage 1. Jeder Test beginnt und endet mit leerer
    Ablage, ohne Füll-Lauf und ohne dessen Hörer (eine Lifespan-Probe mit gestelltem Scheduler meldet ihn an)."""
    from backend.services import vorhalten_fuellen

    vorhalten_fuellen.zuruecksetzen()
    yield
    vorhalten_fuellen.zuruecksetzen()


@pytest.fixture(autouse=True)
def _korrektur_laeufe_leer():
    """«Ein Sensor je Feld» (Bericht Teil 1c, u3b): ``korrektur_lauf._AUFGABEN`` hält die Hintergrund-Läufe je Prozess. Eine
    Route «bleiben» bzw. «löschen» startet einen Lauf, den manche Probe nicht abwartet; mit dem Ende ihrer Ereignisschleife wird
    er mitten im Lauf abgebrochen (gemessen: ``test_sensorwechsel_s1_verzeichnen::test_w1_ha_wechsel_wird_verzeichnet_mit_grund``,
    ``…::test_w7_w8_w9_verzeichnen_nicht``, ``test_sensorwechsel_s3b_abfrage::test_loeschen_ohne_erreichbares_home_assistant``).
    Eine spätere Probe im selben Worker, die alle Aufgaben abwartet (``test_sensorwechsel_u3b_proben._laeufe``), bekam dessen
    ``CancelledError``. Im Betrieb läuft jede Aufgabe in der einen Schleife zu Ende (ein wartender Einzug endet mit
    ``KorrekturNichtStartbar``). Modulzustand darf einen Test nicht überleben: jeder Test beginnt und endet ohne Aufgaben."""
    from backend.services.zuordnung_wechsel import korrektur_lauf

    korrektur_lauf._AUFGABEN.clear()
    yield
    korrektur_lauf._AUFGABEN.clear()


@pytest.fixture(autouse=True)
def _korrektur_nutzen_leer():
    """Päckchen CC: der Tagescache des Wächters «Korrektur nur, wenn sie hilft» (``services/prognose_korrektur_nutzen.py``)
    hängt an der Anlagen-ID — ein Worker öffnet viele Datenbanken mit derselben ID 1. Jeder Test beginnt kalt."""
    from backend.services import prognose_korrektur_nutzen

    prognose_korrektur_nutzen.cache_leeren()
    yield
    prognose_korrektur_nutzen.cache_leeren()


@pytest.fixture(autouse=True)
def _spanne_faktoren_leer():
    """«App: Prognose-Seiten» C3, Sitzung 5: der Tagesspeicher der Spannen-Faktoren (``services/prognose_spanne_lage.py``)
    hängt wie der Wächter oben an Anlagen-ID und Tag — ein Worker öffnet viele Datenbanken mit derselben ID 1. Jeder Test
    beginnt kalt."""
    from backend.services import prognose_spanne_lage

    prognose_spanne_lage.cache_leeren()
    yield
    prognose_spanne_lage.cache_leeren()


@pytest.fixture(autouse=True)
def _wetter_cache_ohne_l2_persist(monkeypatch):
    """`main.py` setzt beim Lifespan-Start `wetter.cache._loop_running = True`, und
    niemand setzte es zurück — im selben Worker feuerte danach JEDER Prognose-Test
    seine L2-Persistenz per `create_task` gegen die Produktiv-Engine (N-414, Weg B:
    33 Öffnungen in 24 Prognose-Tests, wenn `test_n237_…` zuerst lief; isoliert 0).
    Modulzustand darf einen Test nicht überleben."""
    from backend.services.wetter import cache

    monkeypatch.setattr(cache, "_loop_running", False)


@pytest.fixture(autouse=True)
def _ha_dienste_je_test_frisch(monkeypatch):
    """Die beiden HA-Dienste sind Prozess-Singletons; eine Route, die eine HA-Verbindung setzt
    (`ha_connection.aktualisiere_ha_verbindung`, etwa `save_ha_remote_settings`), ließ am
    Singleton `_ws_client` bzw. Token stehen — im selben Worker galt Home Assistant danach in
    jedem Test als eingerichtet (`korrektur.ha_eingerichtet`; Nachmessung U1 19.11.2026: zehn
    Opfer, Verursacher `test_ha_aktivierung_mqtt_default_b7_5c.py`). Modulzustand darf einen
    Test nicht überleben: jeder Test beginnt mit frischen Diensten.

    **Auch die Zugriffsfunktion** (Sensorwechsel U3 a, Bauplan Nr. 151 O-2): ein Modul, das
    `get_ha_statistics_service` bzw. `get_ha_state_service` auf Modulebene importiert (etwa
    `snapshot/lts_aggregator.py`), und das ein Test zum ersten Mal lädt, während er die Funktion
    mit `patch(...)` ersetzt, behält die Attrappe nach dem Test (gemessen: `test_rf64_daten_checker_phasen._drift`
    vor `test_daten_checker_handgriff_wirkt.py` im selben Prozess ⇒ 8 W-11-Proben rot). Jeder Test
    beginnt deshalb mit der echten Funktion in jedem geladenen `backend`-Modul."""
    import sys

    import backend.services.ha_state_service as hst
    import backend.services.ha_statistics_service as hss

    monkeypatch.setattr(hss, "_ha_statistics_service", None)
    monkeypatch.setattr(hst, "_ha_state_service", None)
    echt = {"get_ha_statistics_service": hss.get_ha_statistics_service, "get_ha_state_service": hst.get_ha_state_service}
    for name, mod in list(sys.modules.items()):
        if mod is None or not name.startswith(("backend.services.", "backend.api.", "backend.core.")):
            continue
        for attr, funktion in echt.items():
            if getattr(mod, attr, funktion) is not funktion:
                monkeypatch.setattr(mod, attr, funktion)

# ── Kein echtes Netz im Testlauf (N-232, Entscheid Gernot 2026-08-11) ────────
#
# **Ein Test, der ans Netz geht, ist kein Test, sondern eine Wette.** Zweimal
# ist genau diese Wette verloren gegangen — beim v4.0.7- und beim
# v4.0.12-Release fiel der CI-Tests-Workflow um, obwohl derselbe Baum lokal
# grün war. Zuletzt hing `test_solcast_tagesprofile_357.py` über den
# Prognose-Kanon (`sfs.get_solar_prognose`) am echten Open-Meteo: lokal
# antwortete die API, im CI kam „Timeout" ⇒ keine Stundenverteilung ⇒ rot.
#
# Vor dem Scharfschalten gemessen (11.08.2026): **2618 Tests laufen vollständig
# ohne Netz grün**. Der Wächter nimmt also nichts weg — er hält den Zustand
# fest und macht die nächste unbeabsichtigte Netzabhängigkeit sofort sichtbar,
# statt sie bis zum Release schlafen zu lassen.
#
# **Was er NICHT tut:** stumm bleiben. Acht Tests riefen zum Zeitpunkt des Baus
# `api.awattar.de` und fingen den Fehler selbst ab (`except Exception → None`)
# — sie fallen nicht um, hängen aber an einer fremden API. Blockieren allein
# hätte sie weiter verborgen; deshalb protokolliert der Wächter jeden Versuch
# und nennt ihn in der Zusammenfassung am Ende des Laufs (N-236).
#
# Escape-Hatch für den bewussten Live-Test gegen eine echte API:
#     EEDC_TESTS_ERLAUBEN_NETZ=1 python -m pytest …

_NETZ_ERLAUBT = os.environ.get("EEDC_TESTS_ERLAUBEN_NETZ") == "1"
_netz_versuche: list[tuple[str, str]] = []
_aktueller_test = {"nodeid": "<Sammel-/Setup-Phase>"}


class NetzZugriffImTest(RuntimeError):
    """Ein Test wollte eine echte Verbindung öffnen — siehe Kommentar oben."""


def _ist_lokal(host: object) -> bool:
    h = host.decode() if isinstance(host, bytes) else str(host)
    return h in ("", "localhost", "::1", "0.0.0.0") or h.startswith("127.")


def _ist_ip_literal(host: object) -> bool:
    """Eine IP-Adresse aufzulösen kostet kein Netz — nur Namen tun das.

    Ohne diese Unterscheidung meldet der Wächter die SSRF-Prüfung der
    HA-Remote-Route (`_validate_connector_host` auf `192.168.1.13`) als
    Netzzugriff und reißt sechs Tests um, die nie eine Verbindung öffnen.
    """
    h = host.decode() if isinstance(host, bytes) else str(host)
    try:
        ipaddress.ip_address(h)
        return True
    except ValueError:
        return False


def _blockiere(ziel: str) -> "NetzZugriffImTest":
    _netz_versuche.append((_aktueller_test["nodeid"], ziel))
    return NetzZugriffImTest(
        f"Netzzugriff im Test blockiert: {ziel}. Die Gegenstelle gehört gemockt "
        "(oder EEDC_TESTS_ERLAUBEN_NETZ=1 für einen bewussten Live-Test)."
    )


if not _NETZ_ERLAUBT:
    _orig_connect = socket.socket.connect
    _orig_connect_ex = socket.socket.connect_ex
    _orig_getaddrinfo = socket.getaddrinfo

    def _connect(self, address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        if not _ist_lokal(host):
            raise _blockiere(f"connect {address}")
        return _orig_connect(self, address, *args, **kwargs)

    def _connect_ex(self, address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) else address
        if not _ist_lokal(host):
            raise _blockiere(f"connect_ex {address}")
        return _orig_connect_ex(self, address, *args, **kwargs)

    def _getaddrinfo(host, port, *args, **kwargs):
        if not _ist_lokal(host) and not _ist_ip_literal(host):
            raise _blockiere(f"DNS {host!r}:{port}")
        return _orig_getaddrinfo(host, port, *args, **kwargs)

    socket.socket.connect = _connect
    socket.socket.connect_ex = _connect_ex
    socket.getaddrinfo = _getaddrinfo


def pytest_runtest_logstart(nodeid, location):  # noqa: ARG001
    """Ordnet einen blockierten Zugriff dem Test zu, der ihn ausgelöst hat."""
    _aktueller_test["nodeid"] = nodeid


def pytest_terminal_summary(terminalreporter, exitstatus, config):  # noqa: ARG001
    """Nennt die stillen Netz-Esser beim Namen — auch wenn der Lauf grün ist."""
    if not _netz_versuche:
        return
    je_test: dict[str, set[str]] = {}
    for nodeid, ziel in _netz_versuche:
        je_test.setdefault(nodeid, set()).add(ziel)
    terminalreporter.write_sep("-", f"blockierte Netzzugriffe ({len(je_test)} Tests)")
    for nodeid, ziele in sorted(je_test.items()):
        terminalreporter.write_line(f"  {nodeid} → {', '.join(sorted(ziele))}")


_SCHEMA_SKRIPT: dict[tuple[str, ...], str] = {}


def _schema_skript() -> str:
    """Das Schema als ein DDL-Skript (Test-Index Stufe 3, Phase B): dieselben ``CREATE TABLE``/``CREATE INDEX`` wie
    ``Base.metadata.create_all`` in derselben Reihenfolge, aber ohne die Rückfrage je Tabelle — gemessen 4 statt 61 ms je Test,
    ``sqlite_master`` danach gleich. Je Tabellen-Menge einmal je Prozess gebaut (ein später geladenes Modell gibt ein neues Skript)."""
    from sqlalchemy.dialects import sqlite
    from sqlalchemy.schema import CreateIndex, CreateTable

    schluessel = tuple(sorted(Base.metadata.tables))
    skript = _SCHEMA_SKRIPT.get(schluessel)
    if skript is None:
        dialekt = sqlite.aiosqlite.dialect()
        teile = []
        for tabelle in Base.metadata.sorted_tables:
            teile.append(str(CreateTable(tabelle).compile(dialect=dialekt)).strip() + ";")
            for index in sorted(tabelle.indexes, key=lambda i: i.name or ""):
                teile.append(str(CreateIndex(index).compile(dialect=dialekt)).strip() + ";")
        skript = _SCHEMA_SKRIPT[schluessel] = "\n".join(teile)
    return skript


@pytest_asyncio.fixture
async def db() -> AsyncSession:
    """Frisches In-Memory-SQLite + Schema pro Test, sauberes Teardown.

    Fixture-Name `db` matcht die FastAPI-Konvention (`db: AsyncSession =
    Depends(get_db)`) und die in den Tests übliche Variable.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.connect() as conn:
        roh = await conn.get_raw_connection()
        await roh.driver_connection.executescript(_schema_skript())
    Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    session = Session()
    try:
        yield session
    finally:
        await session.close()
        await engine.dispose()
