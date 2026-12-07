"""Gedächtnis für die Vorgeschichte der Welt Sensorwechsel (Test-Index Stufe 2, Teil C, 1.12.2026).

**Anlass.** ``betrieb_bis`` der Welt in ``welt_stundenlauf.py`` spielt den Betrieb Stunde für Stunde nach
(Stundenlauf, Tagesabschluss, Self-Healing). 538 Tests rufen ihn, 340 davon beginnen mit demselben Abschnitt 27.10. 00:00 → 1.11.
10:00 (≈ 34 s); gemessen am 30.11./1.12.2026 (Sonde ``~/claude/eedc-werkzeug-daten/test-index/welt_vorgeschichte_sonde.py``) wurde der gemeinsame
Anfang 11 352 s doppelt gerechnet.

**Regel.** Gleicher Ausgangszustand + gleiche Argumente ⇒ gleicher Endzustand. Vor jedem ``betrieb_bis`` bildet ``schluessel`` einen
Abdruck aus: beiden SQLite-Datenbanken (eedc und HA-Attrappe, alle Tabellen und Spalten außer den Schreibzeiten unten), den
Reihen der Welt über genau die Stunden, die ``ha_bis`` schreiben wird, ``w.summe``, ``w.naechste``, ``w.mids``, den übrigen
Attributen der Welt (auch ersetzte Methoden wie ``w.ha_bis``), der Uhr, den Argumenten, dazu einem Abdruck aller Ersetzungen in
den Produktmodulen (``monkeypatch`` mit Test-Funktionen, geänderte Modul-Konstanten, ``time.time``), im Modul der Welt
(``WELT_MODUL``, etwa ein ersetztes ``lauf_05``) und der Umgebung. Liegt der
Schlüssel in der Ablage, werden beide Datenbanken, ``w.summe``, ``w.naechste`` und die Uhr aus ihr gesetzt, statt zu rechnen.

**Schreibzeiten.** ``activity_log.timestamp``, ``kanal_nachfuellung.abgeschlossen_ts``, ``settings.key`` (zufällige Lauf-Kennung)
und die Spalten ``created_at``, ``updated_at``, ``written_at``, ``eingetragen_ts``, ``abgerufen_am`` tragen die echte Uhr bzw. eine
Zufallskennung — sie gehören nicht in den Schlüssel; beim Wiederherstellen tragen sie, was die erste Rechnung geschrieben hat.

**Lauf-Kennung im Namen der Sicherung (Nachtlauf 6.12.2026).** Die Sensor-Übernahme sichert nach
``…/sicherung-sensoruebernahme/<anlage>-<feld>-<lauf>.zip``; ``<lauf>`` ist ``uuid4().hex[:12]`` (``zuordnung_wechsel/einzug.py``,
``lauf_anlegen``), und der Pfad steht im Ergebnis des Laufs (``settings.value``). Der Prüfmodus vergleicht deshalb Text-Zellen mit
``<lauf>`` an dieser einen Stelle des Namens (``ohne_lauf_kennung``) — nur im Vergleich, nicht im Schlüssel; der Rest der Zelle
zählt weiter.

**Pfad des Tests (Test-Index Stufe 3, Teil 0, 1.12.2026).** Ein ``tmp_path`` ist je Test eindeutig; eine Ersetzung wie
``einzug.sicherungs_ordner = lambda: tmp_path / …`` trug ihn in den Abdruck und trennte gemessen fast alle ersten Aufrufe
gleichen Zustands (Protokoll des Vergleichslaufs: 1 145 von 1 292 Schlüsseln nur einmal). Im Abdruck steht ein Pfad unter dem
``tmp_path`` eines Tests deshalb als ``<tmp_path>/…``; dafür trägt der Schlüssel den Inhalt dieser Ordner (Namen, Größe,
Prüfsumme). Abgelegt wird nur, wenn die Rechnung dort keine Datei geändert hat **und** kein Pfad dieser Ordner im Endzustand der
Datenbanken steht — sonst gehörte der Pfad zum Ergebnis, und die Rechnung bleibt ohne Ablage (Protokoll ``nicht_ablegbar``).

**Sitzungs-Merker (Test-Index Stufe 3, Entscheid Master H-0a, 1.12.2026).** Produktcode merkt sich Werte je Sitzung in
``db.info`` (``zuordnung_wechsel``, ``netzstrom_erste_tage``, ``eedc_n10_ha_beginn``, …). Die Rechnung füllt sie zur Uhr der
Vorgeschichte; ein Test liest sie danach in derselben Sitzung weiter (gemessen: ``test_ein_sensor_je_feld_n10.py::
test_unbestaetigte_marke_aendert_nichts_es_gilt_der_beginn_der_ha_statistik`` hing bis 2.12.2026 an ``eedc_n10_ha_beginn``). Sie gehören deshalb zum Zustand: der
Vorstand von ``db.info`` steht im Schlüssel, der Endstand wird als Kopie abgelegt und bei einem Treffer zurückgelegt; der
Prüfmodus vergleicht ihn mit. Lässt sich ein Eintrag nicht sicher kopieren (ORM-Objekt, Sitzung, Engine, nicht picklebar), wird
nicht abgelegt (Protokoll ``nicht_ablegbar`` mit dem Eintrag).

**Ablage.** Je Prozess (unter ``-n 6`` also je Worker) ein eigenes Verzeichnis unter dem System-Temp, am Prozessende gelöscht;
nichts überdauert die Sitzung.

**Schalter** ``EEDC_WELT_GEDAECHTNIS``: ``aus`` — abgeschaltet, alles rechnet wie vor dem 1.12.2026; ``pruefen`` — rechnet immer und
vergleicht bei einem Treffer den gerechneten Endzustand Spalte für Spalte mit der Ablage (Abweichung ⇒ ``AssertionError``);
sonst an.

Schwesterdateien: welt_stundenlauf.py (die Welt; ``betrieb_bis`` ruft ``mit_gedaechtnis``),
test_welt_gedaechtnis.py (Proben dieses Moduls).
"""

from __future__ import annotations

import atexit
import datetime as _dtm
import decimal
import enum
import functools
import hashlib
import io
import json
import os
import pickle
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import types
from pathlib import PurePath

from unittest.mock import NonCallableMock

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

SCHALTER = "EEDC_WELT_GEDAECHTNIS"
#: Schreibzeiten der echten Uhr und zufällige Lauf-Kennung (Vergleichslauf 30.11.2026) — nicht im Schlüssel.
OHNE_PAARE = frozenset({("activity_log", "timestamp"), ("kanal_nachfuellung", "abgeschlossen_ts"), ("settings", "key")})
OHNE_SPALTEN = frozenset({"created_at", "updated_at", "written_at", "eingetragen_ts", "abgerufen_am"})
#: Lauf-Kennung im Dateinamen der Sicherung einer Sensor-Übernahme (``einzug.sichern``, Name ``<anlage>-<feld>-<lauf>.zip``).
LAUF_IM_SICHERUNGSNAMEN = re.compile(r"(sicherung-sensoruebernahme[/\\]+\d+-[^/\\\"']+?-)[0-9a-f]{12}(\.zip)")
STUNDE = 3600

_SKALARE = (type(None), bool, int, float, complex, str, bytes, _dtm.date, _dtm.time, _dtm.timedelta, _dtm.tzinfo,
            decimal.Decimal, PurePath, enum.Enum, range)
_TIEFE = 6
_ABLAGE: dict[str, str] = {}
_ZAEHLER = {"treffer": 0, "gerechnet": 0, "nicht_ablegbar": 0}
LETZTE_TEILE: list = []
#: ``tmp_path`` eines Tests: ``…/pytest-of-<user>/pytest-<n>/[popen-gw<k>/]<name><i>``.
_TMP_PFAD = re.compile(r"^(.*/pytest-of-[^/]+/pytest-\d+/(?:popen-gw\d+/)?[^/]+)")
#: Die ``tmp_path``-Ordner, die der letzte Abdruck normalisiert hat (``schluessel`` setzt zurück).
_TMP_ORTE: set[str] = set()


def modus() -> str:
    """``aus`` · ``pruefen`` · ``an`` (Vorgabe)."""
    wert = os.environ.get(SCHALTER, "").strip().lower()
    if wert in ("aus", "0", "off", "nein"):
        return "aus"
    return "pruefen" if wert == "pruefen" else "an"


def zaehler() -> dict:
    return dict(_ZAEHLER)


# ── Abdruck beliebiger Objekte (Funktionen über Code und Hülle, unbekannte Objekte über ihre Identität) ─────────────────

def _fp_code(code: types.CodeType) -> tuple:
    konst = tuple(_fp_code(k) if isinstance(k, types.CodeType) else repr(k) for k in code.co_consts)
    return (code.co_qualname, code.co_code, code.co_names, konst)


def _fp_funktion(f: types.FunctionType, welt, tiefe: int, gesehen: set) -> tuple:
    zellen = tuple(_fp(z.cell_contents, welt, tiefe + 1, gesehen) if _zelle_voll(z) else "leer"
                   for z in (f.__closure__ or ()))
    return ("fn", f.__module__, _fp_code(f.__code__), _fp(f.__defaults__, welt, tiefe + 1, gesehen),
            _fp(f.__kwdefaults__, welt, tiefe + 1, gesehen), zellen)


def _zelle_voll(zelle) -> bool:
    try:
        zelle.cell_contents
    except ValueError:
        return False
    return True


def _fp_sammlung(obj, welt, tiefe: int, gesehen: set) -> tuple:
    if isinstance(obj, dict):
        return ("dict", tuple(sorted((repr(k), _fp(v, welt, tiefe + 1, gesehen)) for k, v in obj.items())))
    teile = [_fp(x, welt, tiefe + 1, gesehen) for x in obj]
    if isinstance(obj, (set, frozenset)):
        teile.sort(key=repr)
    return (type(obj).__name__, tuple(teile))


def _rolle(obj, welt) -> str | None:
    """Die Welt und ihre Teile (Sitzung, HA-Attrappe, Anlage) sind je Test neue Objekte mit derselben Rolle."""
    db = getattr(welt, "db", None)
    for name, teil in (("welt", welt), ("welt.svc", getattr(welt, "svc", None)), ("welt.db", db),
                       ("welt.db.bind", getattr(db, "bind", None)), ("welt.a", getattr(welt, "a", None))):
        if teil is not None and obj is teil:
            return name
    return None


def _fp_pfad(pfad: PurePath) -> str:
    """Ein Pfad unter dem ``tmp_path`` eines Tests als ``<tmp_path>/…``; der Ordner wird für den Inhalts-Abdruck gemerkt."""
    m = _TMP_PFAD.match(str(pfad))
    if not m:
        return repr(pfad)
    _TMP_ORTE.add(m.group(1))
    return repr("<tmp_path>" + str(pfad)[len(m.group(1)):])


def ordner_abdruck(orte) -> str:
    """Inhalt der ``tmp_path``-Ordner (relative Namen, Größe, Prüfsumme), ohne ihren absoluten Pfad."""
    h = hashlib.sha1()
    for ort in sorted(orte):
        h.update(b"\0ort")
        for wurzel, ordner, dateien in sorted(os.walk(ort)):
            ordner.sort()
            for name in sorted(dateien):
                pfad = os.path.join(wurzel, name)
                with open(pfad, "rb") as f:
                    inhalt = f.read()
                h.update(repr((os.path.relpath(pfad, ort), len(inhalt), hashlib.sha1(inhalt).hexdigest())).encode())
    return h.hexdigest()


def _fp(obj, welt=None, tiefe: int = 0, gesehen: set | None = None):
    """Abdruck, der zwischen zwei Tests gleich ist, wenn das Objekt gleich wirkt; im Zweifel die Identität (⇒ kein Treffer)."""
    gesehen = set() if gesehen is None else gesehen
    if isinstance(obj, PurePath):
        return _fp_pfad(obj)
    if isinstance(obj, _SKALARE):
        return repr(obj)
    if welt is not None:
        rolle = _rolle(obj, welt)
        if rolle:
            return rolle
    if tiefe > _TIEFE or id(obj) in gesehen:
        return ("id", id(obj))
    gesehen = gesehen | {id(obj)}
    if isinstance(obj, (tuple, list, set, frozenset, dict)):
        return _fp_sammlung(obj, welt, tiefe, gesehen)
    if isinstance(obj, types.FunctionType):
        return _fp_funktion(obj, welt, tiefe, gesehen)
    if isinstance(obj, types.MethodType):
        return ("methode", _fp(obj.__func__, welt, tiefe + 1, gesehen), _fp(obj.__self__, welt, tiefe + 1, gesehen))
    if isinstance(obj, functools.partial):
        return ("partial", _fp(obj.func, welt, tiefe + 1, gesehen), _fp(obj.args, welt, tiefe + 1, gesehen),
                _fp(obj.keywords, welt, tiefe + 1, gesehen))
    if isinstance(obj, property):
        return ("property", _fp(obj.fget, welt, tiefe + 1, gesehen), _fp(obj.fset, welt, tiefe + 1, gesehen))
    if isinstance(obj, async_sessionmaker):                # ``sitzungen_wie``: je Test neu, an der Datenbank der Welt
        return ("async_sessionmaker", _fp(obj.class_, welt, tiefe + 1, gesehen), _fp(obj.kw, welt, tiefe + 1, gesehen))
    if isinstance(obj, NonCallableMock):                 # Mock trägt jedes Attribut (auch ``model_dump``) und hat Zustand
        return ("id", type(obj).__qualname__, id(obj))
    if isinstance(obj, BaseModel):
        return ("pydantic", type(obj).__qualname__, _fp(obj.model_dump(), welt, tiefe + 1, gesehen))
    if isinstance(obj, (type, types.ModuleType, types.BuiltinFunctionType)):
        return (type(obj).__name__, getattr(obj, "__module__", None), getattr(obj, "__qualname__", obj.__name__))
    return ("id", type(obj).__qualname__, id(obj))


# ── Abdruck der Ersetzungen in den Produktmodulen ──────────────────────────────────────────────────────────────────────

def _aus_test(v) -> bool:
    """Wert, den ein Test in ein Produktmodul gesetzt hat: Funktion/Klasse/Property aus einem Testmodul, Lambda, Mock."""
    if isinstance(v, property):
        return any(_aus_test(f) for f in (v.fget, v.fset) if f is not None)
    if isinstance(v, types.MethodType):
        return _aus_test(v.__func__)
    if isinstance(v, functools.partial):
        return _aus_test(v.func)
    modul = getattr(type(v), "__module__", "") if not isinstance(v, (type, types.FunctionType)) else v.__module__
    if not isinstance(modul, str):
        return False
    if modul.startswith(("backend.tests", "unittest.mock")) or ".tests." in modul:
        return True
    return isinstance(v, types.FunctionType) and v.__name__ == "<lambda>"


def _produktmodule():
    for name, mod in sorted(sys.modules.items()):
        if mod is not None and (name == "backend" or name.startswith("backend.")) and ".tests" not in name:
            yield name, mod


#: Das Modul der Welt selbst. Tests ersetzen dort Teile des Stundenlaufs (``monkeypatch.setattr(P, "lauf_05", …)``), auch in
#: einem ``monkeypatch.context()``, den ``monkeypatch_teile`` nicht sieht — und ``_produktmodule`` lässt Testmodule aus. Gemessen
#: 5.12.2026 (``messung-2026-12-05/mqtt/g3-*``): ``test_mqtt_wallbox_grosser_erster_stand_zaehlt_nicht`` (MQTT-Zähler ab 5 000)
#: teilte so den Schlüssel mit ``test_mqtt_wallbox_deckt_erst_ab_ihrem_ersten_stand`` (ab 500).
WELT_MODUL = "backend.tests.welt_stundenlauf"


def _eigen_im_welt_modul(v) -> bool:
    """Steht ``v`` so im Welt-Modul, wie das Modul es selbst definiert (Funktion, Klasse, Objekt einer eigenen Klasse)?"""
    if isinstance(v, types.MethodType):
        v = v.__func__
    if isinstance(v, functools.partial):
        v = v.func
    modul = v.__module__ if isinstance(v, (type, types.FunctionType)) else getattr(type(v), "__module__", "")
    return modul == WELT_MODUL


def _welt_modul_teile(welt) -> list:
    """Ersetzungen im Welt-Modul: ein Name, dessen Wert aus einem anderen Testmodul kommt (Funktion, Klasse, Lambda, Mock),
    und die Skalar-Konstanten des Moduls (eine ersetzte Konstante ändert so den Abdruck, eine unveränderte nie)."""
    mod = sys.modules.get(WELT_MODUL)
    if mod is None:
        return []
    teile = []
    for k, v in sorted(vars(mod).items()):
        if k.startswith("__") or isinstance(v, types.ModuleType):
            continue
        if isinstance(v, _SKALARE) or (_aus_test(v) and not _eigen_im_welt_modul(v)):
            teile.append((WELT_MODUL, k, _fp(v, welt)))
    return teile


def _ziel(obj, welt) -> object:
    """Name des Ziels einer Ersetzung: Modul/Klasse über den Namen, Welt und HA-Attrappe über ihre Rolle, sonst die Identität."""
    if isinstance(obj, (types.ModuleType, type)):
        return (getattr(obj, "__module__", None), getattr(obj, "__qualname__", obj.__name__))
    if welt is not None and _rolle(obj, welt):
        return _rolle(obj, welt)
    if obj is os.environ:
        return "os.environ"
    return ("id", type(obj).__qualname__, id(obj))


def monkeypatch_teile(mp, welt=None) -> list:
    """Was die ``monkeypatch``-Fixture des laufenden Tests gesetzt hat (Ziel, Name, heutiger Wert) — auch Konstanten."""
    if mp is None:
        return []
    teile = {repr((_ziel(z, welt), n)): _fp(getattr(z, n, "<fehlt>"), welt) for z, n, _alt in getattr(mp, "_setattr", [])}
    teile.update({repr((_ziel(d, welt), k)): _fp(d.get(k, "<fehlt>"), welt) for d, k, _alt in getattr(mp, "_setitem", [])
                  if not (d is os.environ and _ohne_env(k))})
    return sorted(teile.items())          # ein Ziel zweimal gesetzt: es zählt der heutige Wert


def _ohne_env(name: str) -> bool:
    """Nicht im Abdruck: der laufende Test und der Schalter des Gedächtnisses selbst (er ändert die Rechnung nicht)."""
    return name == "PYTEST_CURRENT_TEST" or name.startswith(SCHALTER)


def patch_abdruck(mp=None, welt=None) -> str:
    """Ersetzungen aus Tests in allen geladenen Produktmodulen und ihren Klassen, die Ersetzungen der ``monkeypatch``-Fixture,
    ``time.time`` und die Umgebung (ohne ``PYTEST_CURRENT_TEST``)."""
    return hashlib.sha1(repr(patch_teile(mp, welt)).encode()).hexdigest()


def patch_teile(mp=None, welt=None) -> list:
    teile, klassen = [], {}
    for name, mod in _produktmodule():
        for k, v in list(vars(mod).items()):
            if _aus_test(v):
                teile.append((name, k, _fp(v, welt)))
            elif isinstance(v, type) and (v.__module__ or "").startswith("backend.") and ".tests" not in v.__module__:
                klassen[id(v)] = v
    for cls in sorted(klassen.values(), key=lambda c: (c.__module__, c.__qualname__)):
        for k, v in list(vars(cls).items()):
            if _aus_test(v):
                teile.append((cls.__module__, cls.__qualname__, k, _fp(v, welt)))
    teile += _welt_modul_teile(welt)
    teile.append(("monkeypatch", monkeypatch_teile(mp, welt)))
    teile.append(("time.time", _fp(time.time)))
    teile.append(("env", tuple(sorted((k, v) for k, v in os.environ.items() if not _ohne_env(k)))))
    return teile


# ── Abdruck des Zustands der Welt ──────────────────────────────────────────────────────────────────────────────────────

def _zeilen_abdruck(tabellen_zeilen) -> str:
    h = hashlib.sha1()
    for tabelle, spalten, zeilen in tabellen_zeilen:
        h.update(repr((tabelle, spalten, zeilen)).encode())
    return h.hexdigest()


def _spalten(tabelle: str, alle: list[str], streng: bool) -> list[str]:
    if streng:
        return alle
    return [s for s in alle if s not in OHNE_SPALTEN and (tabelle, s) not in OHNE_PAARE]


def lies_sync(conn, streng: bool = False) -> list:
    """Alle Tabellen einer sqlite3-Verbindung (nach Name, Zeilen nach ``rowid``); ``streng`` mit den Schreibzeit-Spalten."""
    out = []
    tabellen = [r[0] for r in conn.execute("select name from sqlite_master where type = 'table' order by name")]
    for t in tabellen:
        spalten = _spalten(t, [r[1] for r in conn.execute(f'pragma table_info("{t}")')], streng)
        if not spalten:
            continue
        liste = ", ".join(f'"{s}"' for s in spalten)
        ordnung = "" if t == "sqlite_sequence" else " order by rowid"
        out.append((t, spalten, [tuple(r) for r in conn.execute(f'select {liste} from "{t}"{ordnung}')]))
    return out


def schreibzeiten_sync(conn) -> list:
    """``[tabelle, rowid, spalte, wert]`` aller Schreibzeit-Spalten der eedc-Datenbank."""
    out = []
    for (t,) in conn.execute("select name from sqlite_master where type = 'table' order by name").fetchall():
        spalten = [r[1] for r in conn.execute(f'pragma table_info("{t}")')
                   if r[1] in OHNE_SPALTEN or (t, r[1]) in OHNE_PAARE]
        for sp in spalten:
            out += [[t, rid, sp, wert] for rid, wert in conn.execute(f'select rowid, "{sp}" from "{t}" order by rowid')]
    return out


def schreibzeiten_setzen_sync(conn, werte: list) -> None:
    for t, rid, sp, wert in werte:
        conn.execute(f'update "{t}" set "{sp}" = ? where rowid = ?', (wert, rid))
    conn.commit()


def schreibzeiten_wie_gerechnet(start_jetzt: list, start_abgelegt: list, ende_abgelegt: list) -> list:
    """Was die Rechnung in die Schreibzeit-Spalten geschrieben hätte: eine Zeile, die es vorher gab und die die abgelegte
    Rechnung nicht geändert hat, behält den Wert dieses Tests (etwa die eigene Lauf-Kennung in ``settings.key``); neue oder
    von der Rechnung geänderte Werte kommen aus der Ablage (echte Uhr der ersten Rechnung)."""
    jetzt = {(t, r, s): v for t, r, s, v in start_jetzt}
    vorher = {(t, r, s): v for t, r, s, v in start_abgelegt}
    out = []
    for t, r, s, v in ende_abgelegt:
        k = (t, r, s)
        if k in jetzt and k in vorher and vorher[k] == v and jetzt[k] != v:
            out.append([t, r, s, jetzt[k]])
    return out


async def _roh_eedc(w):
    c = await w.db.connection()
    return (await c.get_raw_connection()).driver_connection


async def lies_eedc(w, streng: bool = False) -> list:
    aio = await _roh_eedc(w)
    return await aio._execute(lies_sync, aio._conn, streng)


def lies_ha(w, streng: bool = False) -> list:
    roh = w.svc._engine.raw_connection()
    try:
        return lies_sync(roh.driver_connection, streng)
    finally:
        roh.close()


def _reihen(w, bis) -> tuple:
    from backend.tests.welt_stundenlauf import ep

    ende = ep(bis)
    teile = []
    for eid, (ab, fn) in sorted(w.serien.items()):
        e0 = w.naechste.get(eid, ab)
        teile.append((eid, ab, e0, tuple(round(fn(e), 9) for e in range(e0, ende + 1, STUNDE))))
    return tuple(teile)


_WELT_ZUSTAND = ("db", "svc", "a", "serien", "summe", "naechste", "mids")


def welt_abdruck(w, bis, uhr_ts) -> str:
    uebrige = {k: _fp(v, w) for k, v in vars(w).items() if k not in _WELT_ZUSTAND}
    teile = (type(w).__module__, type(w).__qualname__, w.a.id, _reihen(w, bis), sorted(w.summe.items()),
             sorted(w.naechste.items()), sorted(w.mids.items()), sorted(uebrige.items(), key=lambda kv: kv[0]), uhr_ts)
    return hashlib.sha1(repr(teile).encode()).hexdigest()


# ── Sitzungs-Merker (``db.info``) ──────────────────────────────────────────────────────────────────────────────────────

class _Kopierer(pickle.Pickler):
    """Pickler, der nichts Sitzungs-Gebundenes kopiert (ORM-Objekte, Sitzungen, Engines, Verbindungen)."""

    def reducer_override(self, obj):
        modul = getattr(type(obj), "__module__", "") or ""
        if hasattr(obj, "_sa_instance_state") or modul.startswith(("sqlalchemy", "aiosqlite", "sqlite3")):
            raise pickle.PicklingError(f"sitzungsgebunden: {modul}.{type(obj).__qualname__}")
        return NotImplemented


def _merker_kopie(wert) -> bytes:
    puffer = io.BytesIO()
    _Kopierer(puffer).dump(wert)
    return puffer.getvalue()


def _lade_kontext(wert) -> bool:
    """Der Lese-Merker ``kanal.lade_kontext.LadeKontext`` hängt über Ereignis-Haken an **seiner** Sitzung (``_haenge_an``) und
    wird bei jedem Schreiben geleert — eine Kopie hinge an keiner Sitzung. Leer (nach dem Commit am Ende der Rechnung) ist er
    gleichwertig zu «nicht vorhanden»: das Produkt legt ihn bei Bedarf neu an."""
    return type(wert).__name__ == "LadeKontext" and type(wert).__module__ == "backend.services.kanal.lade_kontext"


def _leer(kontext) -> bool:
    return not kontext.werte and not kontext.rand


def info_kopie(info: dict) -> tuple[list, str | None]:
    """``([(Schlüssel, Kopie)], None)`` aller Einträge von ``db.info`` — oder ``([], Schlüssel)`` des ersten nicht kopierbaren.
    Ein leerer ``LadeKontext`` wird nicht kopiert (s. ``_lade_kontext``), ein gefüllter gilt als nicht kopierbar."""
    out = []
    for k in sorted(info, key=repr):
        if _lade_kontext(info[k]):
            if not _leer(info[k]):
                return [], repr(k)
            continue
        try:
            out.append((k, _merker_kopie(info[k])))
        except Exception:  # noqa: BLE001 — nicht picklebar oder sitzungsgebunden
            return [], repr(k)
    return out, None


def info_abdruck(info: dict) -> str:
    """Vorstand von ``db.info`` für den Schlüssel; ein nicht kopierbarer Eintrag über seine Identität (⇒ kein Treffer)."""
    h = hashlib.sha1()
    for k in sorted(info, key=repr):
        if _lade_kontext(info[k]) and _leer(info[k]):
            continue
        try:
            h.update(repr(k).encode() + b"\0" + _merker_kopie(info[k]))
        except Exception:  # noqa: BLE001
            h.update(repr((k, "id", id(info[k]))).encode())
    return h.hexdigest()


def _info_datei(key: str) -> str:
    return os.path.join(_ablage(), key) + ".info.pkl"


def info_zuruecklegen(w, key: str) -> None:
    with open(_info_datei(key), "rb") as ein:
        eintraege = pickle.load(ein)
    for k in list(w.db.info):
        if _lade_kontext(w.db.info[k]):
            w.db.info[k].leeren()                # bleibt an seiner Sitzung, leer wie nach der Rechnung
        else:
            del w.db.info[k]
    w.db.info.update({k: pickle.loads(b) for k, b in eintraege})


def info_abweichungen(w, key: str) -> list[str]:
    """Einträge von ``db.info``, die nach der Rechnung anders stehen als in der Ablage (wertgleich oder kopiegleich)."""
    with open(_info_datei(key), "rb") as ein:
        abgelegt = dict(pickle.load(ein))
    jetzt, fehler = info_kopie(w.db.info)
    if fehler:
        return [f"db.info[{fehler}] nicht kopierbar"]
    jetzt = dict(jetzt)
    out = []
    for k in sorted(set(jetzt) | set(abgelegt), key=repr):
        a, b = jetzt.get(k), abgelegt.get(k)
        if a != b and (a is None or b is None or pickle.loads(a) != pickle.loads(b)):
            out.append(f"db.info[{k!r}]")
    return out


async def schluessel(w, name: str, argumente: tuple, bis, uhr_ts, mp=None) -> str:
    _TMP_ORTE.clear()
    teile = (_zeilen_abdruck(await lies_eedc(w)), _zeilen_abdruck(lies_ha(w)), welt_abdruck(w, bis, uhr_ts),
             patch_abdruck(mp, w), name, repr(argumente), ordner_abdruck(_TMP_ORTE), info_abdruck(w.db.info))
    LETZTE_TEILE[:] = teile                    # zur Diagnose: welcher Teil unterscheidet zwei Schlüssel
    return hashlib.sha1(repr(teile).encode()).hexdigest()


async def ablegbar(w, orte: tuple, ordner_vorher: str) -> bool:
    """Die Rechnung hat in den ``tmp_path``-Ordnern nichts geändert und keiner ihrer Pfade steht im Endzustand."""
    if not orte:
        return True
    if ordner_abdruck(orte) != ordner_vorher:
        return False
    endzustand = repr((await lies_eedc(w, streng=True), lies_ha(w, streng=True)))
    return not any(ort in endzustand for ort in orte)


# ── Ablage je Prozess ──────────────────────────────────────────────────────────────────────────────────────────────────

def _ablage() -> str:
    if "pfad" not in _ABLAGE:
        worker = os.environ.get("PYTEST_XDIST_WORKER", "haupt")
        pfad = tempfile.mkdtemp(prefix=f"eedc-welt-gedaechtnis-{worker}-")
        atexit.register(shutil.rmtree, pfad, True)
        _ABLAGE["pfad"] = pfad
    return _ABLAGE["pfad"]


def _dateien(key: str) -> tuple[str, str, str]:
    basis = os.path.join(_ablage(), key)
    return basis + ".eedc.db", basis + ".ha.db", basis + ".json"


def _kopie(quelle: sqlite3.Connection, ziel_pfad: str) -> None:
    ziel = sqlite3.connect(ziel_pfad)
    try:
        quelle.backup(ziel)
    finally:
        ziel.close()


def _zurueck(quell_pfad: str, ziel: sqlite3.Connection) -> None:
    quelle = sqlite3.connect(quell_pfad)
    try:
        quelle.backup(ziel)
    finally:
        quelle.close()


async def ablegen(w, key: str, uhr_ts, schreibzeiten_start: list, info: list) -> None:
    await w.db.commit()
    with open(_info_datei(key), "wb") as aus:
        pickle.dump(info, aus)
    f_eedc, f_ha, f_json = _dateien(key)
    aio = await _roh_eedc(w)
    await aio._execute(_kopie, aio._conn, f_eedc)
    schreibzeiten_ende = await aio._execute(schreibzeiten_sync, aio._conn)
    roh = w.svc._engine.raw_connection()
    try:
        _kopie(roh.driver_connection, f_ha)
    finally:
        roh.close()
    with open(f_json, "w", encoding="utf-8") as aus:
        json.dump({"summe": list(w.summe.items()), "naechste": list(w.naechste.items()), "uhr": uhr_ts,
                   "schreibzeiten_start": schreibzeiten_start, "schreibzeiten_ende": schreibzeiten_ende}, aus)


def vorhanden(key: str) -> bool:
    return all(os.path.exists(p) for p in (*_dateien(key), _info_datei(key)))


async def wiederherstellen(w, key: str, uhr, schreibzeiten_start: list) -> None:
    await w.db.commit()
    f_eedc, f_ha, f_json = _dateien(key)
    with open(f_json, encoding="utf-8") as ein:
        z = json.load(ein)
    aio = await _roh_eedc(w)
    await aio._execute(_zurueck, f_eedc, aio._conn)
    eigene = schreibzeiten_wie_gerechnet(schreibzeiten_start, z["schreibzeiten_start"], z["schreibzeiten_ende"])
    await aio._execute(schreibzeiten_setzen_sync, aio._conn, eigene)
    roh = w.svc._engine.raw_connection()
    try:
        _zurueck(f_ha, roh.driver_connection)
    finally:
        roh.close()
    w.summe.clear()
    w.summe.update({k: v for k, v in z["summe"]})
    w.naechste.clear()
    w.naechste.update({k: v for k, v in z["naechste"]})
    uhr.ts = z["uhr"]


# ── Prüfmodus: gerechneter Endzustand gegen die Ablage ─────────────────────────────────────────────────────────────────

def _abweichungen(gerechnet: list, abgelegt: list, ort: str) -> list[str]:
    a = {t: (s, z) for t, s, z in gerechnet}
    b = {t: (s, z) for t, s, z in abgelegt}
    out = [f"{ort}: Tabellen {sorted(set(a) ^ set(b))}"] if set(a) != set(b) else []
    for t in sorted(set(a) & set(b)):
        (sa, za), (sb, zb) = a[t], b[t]
        if sa != sb or len(za) != len(zb):
            out.append(f"{ort}.{t}: Spalten/Zeilen {sa}/{len(za)} gegen {sb}/{len(zb)}")
            continue
        for i, s in enumerate(sa):
            if [r[i] for r in za] != [r[i] for r in zb]:
                out.append(f"{ort}.{t}.{s}")
    return out


def ohne_lauf_kennung(tabellen_zeilen: list) -> list:
    """Text-Zellen mit ``<lauf>`` statt der Lauf-Kennung im Namen der Sicherung; alle anderen Werte unverändert."""
    def zelle(v):
        return LAUF_IM_SICHERUNGSNAMEN.sub(r"\1<lauf>\2", v) if isinstance(v, str) else v

    return [(t, s, [tuple(zelle(v) for v in r) for r in z]) for t, s, z in tabellen_zeilen]


def _lies_datei(pfad: str) -> list:
    conn = sqlite3.connect(pfad)
    try:
        return lies_sync(conn)
    finally:
        conn.close()


async def vergleichen(w, key: str, uhr_ts) -> list[str]:
    """Abweichungen des gerechneten Endzustands von der Ablage (ohne die Schreibzeit-Spalten); leer = gleich."""
    f_eedc, f_ha, f_json = _dateien(key)
    out = _abweichungen(ohne_lauf_kennung(await lies_eedc(w)), ohne_lauf_kennung(_lies_datei(f_eedc)), "eedc")
    out += _abweichungen(lies_ha(w), _lies_datei(f_ha), "ha")
    with open(f_json, encoding="utf-8") as ein:
        z = json.load(ein)
    if [list(x) for x in w.summe.items()] != z["summe"]:
        out.append("w.summe")
    if [list(x) for x in w.naechste.items()] != z["naechste"]:
        out.append("w.naechste")
    if uhr_ts != z["uhr"]:
        out.append("uhr")
    return out + info_abweichungen(w, key)


# ── Eingang ────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _protokoll(key: str, was: str, t0: float, grund: str | None = None) -> None:
    """Je Aufruf eine Zeile nach ``$EEDC_WELT_GEDAECHTNIS_PROTOKOLL/<pid>.jsonl`` (nur zur Messung, sonst nichts)."""
    ziel = os.environ.get(SCHALTER + "_PROTOKOLL")
    if ziel:
        test = os.environ.get("PYTEST_CURRENT_TEST", "?").split(" (")[0]
        with open(os.path.join(ziel, f"{os.getpid()}.jsonl"), "a", encoding="utf-8") as aus:
            teile = [str(x)[:10] for x in (*LETZTE_TEILE[:4], *LETZTE_TEILE[6:8])]   # eedc, ha, Welt, Ersetzungen, tmp, info
            zeile = {"test": test, "key": key, "was": was, "s": round(time.perf_counter() - t0, 3), "teile": teile}
            aus.write(json.dumps({**zeile, **({"grund": grund} if grund else {})}) + "\n")


async def mit_gedaechtnis(w, uhr, name: str, argumente: tuple, bis, rechnen) -> None:
    """``rechnen()`` (die Vorgeschichte) nur, wenn der Endzustand zu Ausgangszustand + Argumenten nicht schon abgelegt ist."""
    art, t0 = modus(), time.perf_counter()
    if art == "aus":
        await rechnen()
        _protokoll("", "aus", t0)
        return
    await w.db.commit()
    key = await schluessel(w, name, argumente, bis, uhr.ts, getattr(uhr, "monkeypatch", None))
    orte, ordner_vorher = tuple(sorted(_TMP_ORTE)), LETZTE_TEILE[6]
    aio = await _roh_eedc(w)
    schreibzeiten_start = await aio._execute(schreibzeiten_sync, aio._conn)
    if art == "an" and vorhanden(key):
        await wiederherstellen(w, key, uhr, schreibzeiten_start)
        from backend.tests.welt_stundenlauf import frisch

        frisch(w)
        info_zuruecklegen(w, key)              # nach ``frisch``: der Sitzungs-Merker steht wie nach der Rechnung
        _ZAEHLER["treffer"] += 1
        _protokoll(key, "treffer", t0)
        return
    await rechnen()
    _ZAEHLER["gerechnet"] += 1
    await w.db.commit()
    if vorhanden(key):
        abw = await vergleichen(w, key, uhr.ts)
        _protokoll(key, "abweichung" if abw else "verglichen", t0)
        assert not abw, f"Gedächtnis {key[:10]}: Endzustand weicht von der Ablage ab: {abw[:20]}"
        return
    info, info_fehler = info_kopie(w.db.info)
    if info_fehler or not await ablegbar(w, orte, ordner_vorher):
        _ZAEHLER["nicht_ablegbar"] += 1
        _protokoll(key, "nicht_ablegbar", t0, f"db.info[{info_fehler}]" if info_fehler else "tmp_path")
        return
    await ablegen(w, key, uhr.ts, schreibzeiten_start, info)
    _protokoll(key, "gerechnet", t0)
