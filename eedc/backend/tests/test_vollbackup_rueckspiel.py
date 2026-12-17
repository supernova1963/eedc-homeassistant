"""Vollbackup S3 — Zurückschreiben des Ganzen (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §5 S3; B-1a, B-3, B-4/E-1, V-11, M-1, M-2,
M-7, O-4, GF-2) auf der Welt ``welt_voll_datei.voll_backup_welt`` (keine neue Testwelt; die Felder mit Quelle aus
``test_vollbackup_pruefen._felder_in_die_welt``). Je Test eine Welt; Ziele sind Kopien der Datei, die Gegenproben laufen im selben Test:

* ``test_leer_alle_und_umzug`` — «alle» in eine leere Installation: jede Tabelle Zeile für Zeile wie die Quelle **einschließlich der
  Zugangsdaten** (Entscheid Gernot 7.12.2026; bis auf V-11, die Protokollzeile und die Zeilen mit Verweis ohne Ziel — die drei
  Grenzfall-Zeilen der Welt werden nicht übernommen und im Ergebnis genannt), Foto, Infothek und Sicherungen bytegleich, ``settings``
  nach §3.2 mit den Einstellungen der Installation samt Broker-Passwort, Verbindung zu Home Assistant und PIN (Einträge gelöschter
  Anlagen weggelassen und genannt), M-1, ``foreign_key_check`` leer; nie die MQTT-Rücknahme (O-4); Bestätigung fehlt ⇒ kein Auftrag;
  ohne Auftrag räumt der Start nur Bühnen; kein Zugangswert in Ergebnis und Log.
* ``test_ersetzen_auftrag_und_zweiter_start`` — «eine Anlage ersetzen bei weiteren»: Neustart abgelehnt (Supervisor ≠ 200) ⇒ Antwort
  «neustart», danach kein Auftrag und Ergebnis «zurueckgezogen», Abdruck gleich; Neustart ohne Antwort (nie, Zeitablauf,
  abgerissen) ⇒ Auftrag bleibt, der Start übernimmt (Gegenprobe alte Regel «Zeitablauf = gescheitert»; L2 9.12.2026 P1);
  der Supervisor-Aufruf über Socket bzw. TCP (L2 Punkt 8);
  16 Minuten alt bzw. andere Version ⇒ verfallen; Kollision ⇒ abgelehnt; Fehler in der letzten Tabelle ⇒ Rollback (Abdruck gleich);
  dann das Ersetzen: die Zugänge der Anlage kommen aus dem Backup, die der Installation bleiben, die zweite Anlage unverändert,
  Protokolle nicht doppelt (die neue Zeile die jüngste), Gerät im Ziel gelöscht ⇒ keine doppelte Provenance-Zeile (Gegenprobe nur
  Ziel-Geräte ⇒ doppelt), M-7, Sicherheits-Backup (die letzten drei); Abbruch nach dem Commit ⇒ der zweite Start ändert nichts
  (Gegenprobe Regel 5 aus ⇒ anders); dritter Versuch abgelehnt; Rückzug nach dem Neustart-Zeitgeber; «einzige Anlage ersetzen».
* ``test_waechter_altbackup_format1`` — Wächter-Probe (GE-2 Regel 3) mit dem eingefrorenen Backup der Format-Version 1 und seiner
  Quell-Datenbank (``tests/daten/vollbackup_format1/``): Quell-Datenbank durch ``init_db`` des HEAD = Backup in eine frische
  Installation zurückgespielt und mit ``init_db`` gestartet. Gegenprobe: eine Spalte, die nur die Leiter füllt, ohne Eintrag in
  ``buehne.ALTBACKUP_VORGABE`` ⇒ rot; mit Eintrag ⇒ gleich.

Schwesterdateien: test_vollbackup_pruefen.py (Bühne, Vorschau), test_vollbackup_sichern.py (Format), test_migrations_round_trip.py.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import sqlite3
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from sqlalchemy import JSON

from backend.core.database import Base
from backend.services.diagnose_paket import register as reg
from backend.services.vollbackup import auftrag, buehne, rueckspiel, sicherheit, sichern
from backend.tests.test_vollbackup_pruefen import (BERLIN, GESICHERT, JETZT, _backup, _felder_in_die_welt, _hochladen,
                                                   _leeres_ziel, _ziel_kopie)
from backend.tests.welt_voll_datei import FOTO, GEHEIM, PDF, SPRENG, BackupWelt, voll_backup_welt  # noqa: F401 — Fixture

ZONE = ZoneInfo("Europe/Berlin")
BESTAETIGT = JETZT.replace(tzinfo=ZONE)
START = BESTAETIGT + timedelta(minutes=1)
DATEN_FORMAT1 = Path(__file__).with_name("daten") / "vollbackup_format1"


class _HaWeg:
    is_available = False


async def _ok() -> dict:
    return {"erfolg": True}


def _abdruck(pfad: Path) -> dict:
    """Jede Tabelle Zeile für Zeile (sortiert), dazu die Liste der Tabellen — der logische Inhalt der Datei."""
    con = sqlite3.connect(pfad)
    try:
        namen = sorted(r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"))
        return {t: sorted(map(repr, con.execute(f'SELECT * FROM "{t}"'))) for t in namen}
    finally:
        con.close()


def _zeilen(pfad: Path, sql: str, params: tuple = ()) -> list:
    con = sqlite3.connect(pfad)
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def _einstellungen(pfad: Path) -> dict:
    return {k: json.loads(v) for k, v in _zeilen(pfad, "SELECT key, value FROM settings")}


async def _bestaetige(daten: bytes, ziel: Path, verz: Path, *, bestaetigt=("nachfrage_pflicht", "andere_anlage"), neustart=_ok,
                      monkeypatch, rueckzug_s: float = 3600, abwarten_s: float = 5) -> dict:
    """Bestätigen und den Neustart-Aufruf (geht nach der Antwort hinaus, L2 9.12.2026) höchstens ``abwarten_s`` abwarten."""
    antwort = await _hochladen(daten, ziel, verz)
    assert antwort["status"] == "bereit", antwort
    monkeypatch.setattr(auftrag, "neustart_ausloesen", neustart)
    monkeypatch.setattr(auftrag, "RUECKZUG_S", rueckzug_s)
    monkeypatch.setattr(auftrag, "NEUSTART_VERZUG_S", 0)
    a = await auftrag.bestaetigen(antwort["kennung"], list(bestaetigt), daten_verz=verz, ziel_db_pfad=str(ziel), ha_svc=_HaWeg(),
                                  jetzt=BESTAETIGT, ziel_zeitzone=BERLIN)
    if auftrag._LAUFENDE:
        await asyncio.wait(set(auftrag._LAUFENDE), timeout=abwarten_s)
    return a


async def _neustart_ohne_antwort(eine1: bytes, welt: BackupWelt, tmp_path: Path, monkeypatch) -> None:
    """L2 9.12.2026 (P1, Lab rc65): im Add-on antwortet der Supervisor erst nach dem Neustart und beendet den Prozess vorher. Ein
    Aufruf ohne Antwort (nie, Zeitablauf, abgerissene Verbindung) ist kein Scheitern: Antwort «neustart», der Auftrag bleibt, der
    nächste Start übernimmt. Gegenprobe: die alte Regel «kein Erfolg = gescheitert» zieht den Auftrag zurück."""
    nie = asyncio.Event()
    aufrufe: list = []

    async def _antwortet_nie() -> dict:
        aufrufe.append("nie")
        await nie.wait()
        return {"erfolg": True}

    async def _zeitablauf() -> dict:
        aufrufe.append("zeitablauf")
        return {"erfolg": False, "abgelehnt": False, "message": "ReadTimeout: "}

    async def _wirft() -> dict:
        aufrufe.append("wirft")
        raise ConnectionResetError("abgerissen")

    v = tmp_path / "ohne-antwort"
    v.mkdir()
    z = _ziel_kopie(welt, v / "eedc.db", "DELETE FROM investitionen WHERE id = 13")
    for attrappe in (_zeitablauf, _wirft, _antwortet_nie):          # eine Kopie; der Auftrag des letzten geht in den Start
        a = await asyncio.wait_for(_bestaetige(eine1, z, v, neustart=attrappe, monkeypatch=monkeypatch, abwarten_s=0.2), 30)
        assert a["status"] == "neustart" and auftrag.lies_auftrag(v)["auftrag"] == a["auftrag"], attrappe.__name__
        assert auftrag.ergebnis(daten_verz=v)["auftrag_offen"] and auftrag.lies_ergebnis(v) is None, attrappe.__name__
        if attrappe is _antwortet_nie:
            break
        v.joinpath("vollbackup", auftrag.AUFTRAG).unlink()
        if attrappe is _zeitablauf:
            with monkeypatch.context() as m:                # Gegenprobe: alte Regel «Zeitablauf = gescheitert» ⇒ zurückgezogen
                m.setattr(auftrag, "_abgelehnt", lambda r: not r.get("erfolg"))
                g = await _bestaetige(eine1, z, v, neustart=attrappe, monkeypatch=m)
                assert g["status"] == "neustart" and auftrag.lies_auftrag(v) is None
                assert auftrag.lies_ergebnis(v)["zustand"] == "zurueckgezogen"
                v.joinpath("vollbackup", auftrag.ERGEBNIS).unlink()
    erg = _start(z, v)
    assert erg["zustand"] == "uebernommen" and erg["auftrag"] == a["auftrag"], erg
    assert aufrufe == ["zeitablauf", "zeitablauf", "wirft", "nie"]
    nie.set()


def _start(ziel: Path, verz: Path, jetzt: datetime = START) -> dict:
    return auftrag.start(str(ziel), verz, jetzt, ziel_zeitzone=BERLIN)


def _tabelle(pfad: Path, t: str, ohne=()) -> list:
    """Alle Zeilen einer Tabelle, Spalte für Spalte (auch die Zugangs-Orte — das Vollbackup trägt sie)."""
    con = sqlite3.connect(pfad)
    try:
        cur = con.execute(f'SELECT * FROM "{t}"')
        spalten = [d[0] for d in cur.description]
        return sorted(repr({s: w for s, w in zip(spalten, z) if s not in ohne}) for z in cur)
    finally:
        con.close()


def _welt_vorbereiten(welt: BackupWelt) -> None:
    """Die Felder mit Quelle (S2) in die Welt; die drei Grenzfall-Zeilen der Infothek mit unerfüllten Fremdschlüsseln (Diagnose-Welt,
    ``_sonderzeilen``) fallen weg — ein Rückspiel verlangt ``foreign_key_check`` leer, die Quelle muss es also sein."""
    _felder_in_die_welt(welt)
    con = sqlite3.connect(welt.pfad)
    for t, rowid, *_ in con.execute("PRAGMA foreign_key_check").fetchall():
        con.execute(f'DELETE FROM "{t}" WHERE rowid = ?', (rowid,))
    con.commit()
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    con.close()


# ─── «alle» in eine leere Installation ───────────────────────────────────────────────────────────────────────────

async def test_leer_alle_und_umzug(voll_backup_welt, tmp_path, monkeypatch, caplog):
    welt = voll_backup_welt
    _felder_in_die_welt(welt)                          # die drei Grenzfall-Zeilen mit Verweis ohne Ziel bleiben in der Quelle
    verz = tmp_path / "ziel"
    verz.mkdir()
    ziel = _leeres_ziel(verz / "eedc.db")
    alle = _backup(welt, None)
    ohne_verweise = tmp_path / "quelle-ohne-verweise.db"           # Soll: die Quelle ohne die Zeilen, deren Verweis kein Ziel hat
    shutil.copy(welt.pfad, ohne_verweise)
    con = sqlite3.connect(ohne_verweise)
    soll_verweise = buehne.fremdschluessel_raeumen(con)
    con.commit()
    con.close()
    assert soll_verweise and sum(soll_verweise.values()) == 3, soll_verweise

    # Nichts Neueres still verwerfen (Nachmessung S2): ein Backup einer neueren eedc-Version und eine unbekannte Spalte ⇒ abgelehnt.
    from backend.tests.test_vollbackup_pruefen import _tabelle_umbau, _umbau

    neuer = _umbau(alle, kopf=lambda k: k.update(eedc_version="99.0.0"))
    spalte = _umbau(alle, ersetze={"tabellen/anlagen.json": _tabelle_umbau(lambda sp, ze: (sp + ["kuenftig"], [z + [1] for z in ze]))})
    for daten, code in ((neuer, "version_neuer"), (spalte, "angaben_unbekannt")):
        a = await _bestaetige(daten, ziel, verz, monkeypatch=monkeypatch)
        assert a["status"] == "abgelehnt" and code in [g["code"] for g in a["gruende"]], a
    # Zu wenig Platz für die Übernahme ⇒ abgelehnt, kein Auftrag.
    with monkeypatch.context() as m:
        m.setattr(buehne, "frei_bytes", lambda p: 1 << 30 if not str(p).endswith("ziel") else 10 << 20)
        a = await _bestaetige(alle, ziel, verz, monkeypatch=monkeypatch)
    assert a["status"] == "abgelehnt" and [g["code"] for g in a["gruende"]] == ["platz"], a
    assert auftrag.lies_auftrag(verz) is None

    # Ohne die verlangte Nachfrage-Bestätigung kein Auftrag.
    a = await _bestaetige(alle, ziel, verz, bestaetigt=(), monkeypatch=monkeypatch)
    assert a["status"] == "bestaetigung_fehlt" and [g["code"] for g in a["gruende"]] == ["nachfrage_pflicht"]
    assert auftrag.lies_auftrag(verz) is None
    # Ohne Auftrag räumt der Start nur die unbestätigte Bühne und liegengebliebene Teil-Dateien — die Datenbank bleibt bitgleich.
    md5 = hashlib.md5(ziel.read_bytes()).hexdigest()
    (buehne.ordner(verz) / "ergebnis.json.teil").write_bytes(b"x")
    sicherheit.ordner(verz).mkdir(parents=True, exist_ok=True)
    (sicherheit.ordner(verz) / "1-20261201-000000.zip.teil").write_bytes(b"x")
    (verz / "sicherung-sensoruebernahme").mkdir()
    (verz / "sicherung-sensoruebernahme" / (rueckspiel.TEIL_PRAEFIX + "1-x.zip")).write_bytes(b"x")
    assert _start(ziel, verz) is None and sorted(p.name for p in buehne.ordner(verz).iterdir()) == [sicherheit.ORDNER_NAME]
    assert not list(sicherheit.ordner(verz).iterdir()) and not list((verz / "sicherung-sensoruebernahme").iterdir())
    assert hashlib.md5(ziel.read_bytes()).hexdigest() == md5

    fsync = []
    echt_fsync = auftrag.os.fsync
    monkeypatch.setattr(auftrag.os, "fsync", lambda fd: fsync.append(fd) or echt_fsync(fd))
    a = await _bestaetige(alle, ziel, verz, monkeypatch=monkeypatch)
    monkeypatch.setattr(auftrag.os, "fsync", echt_fsync)
    assert a["status"] == "neustart" and auftrag.lies_auftrag(verz)["lage"] == "leer" and fsync      # Auftrag auf der Platte
    # Rechte (Nachmessung S3 Nr. 6/8): Ordner 0700, Auftrag, Datei und Bühne 0600.
    kennung = auftrag.lies_auftrag(verz)["buehne"]
    bp = buehne.pfade(verz, kennung)
    assert {p.name: oct(p.stat().st_mode & 0o777) for p in (bp.verz, bp.datei, bp.db, buehne.ordner(verz) / auftrag.AUFTRAG)} == {
        kennung: "0o700", "backup.zip": "0o600", "buehne.db": "0o600", "auftrag.json": "0o600"}
    # Eine zweite Bestätigung, solange der Auftrag wartet: abgelehnt, der erste bleibt (Nachmessung S3 Nr. 9).
    erster = auftrag.lies_auftrag(verz)

    async def _scheitert() -> dict:
        return {"erfolg": False}

    zweite = await _bestaetige(alle, ziel, verz, neustart=_scheitert, monkeypatch=monkeypatch)
    assert zweite["status"] == "abgelehnt" and [g["code"] for g in zweite["gruende"]] == ["laeuft_schon"]
    assert auftrag.lies_auftrag(verz) == erster
    # Der Start sieht die Datenbank im WAL-Betrieb mit einer zweiten offenen Verbindung — nach dem Checkpoint ist das WAL leer.
    con = sqlite3.connect(ziel)
    con.execute("PRAGMA journal_mode = WAL")
    con.close()
    offen = sqlite3.connect(ziel)
    offen.execute("SELECT 1 FROM anlagen").fetchall()
    zuruecknahmen = []

    async def _zuruecknehmen(*args, **kw):
        zuruecknahmen.append(args)

    monkeypatch.setattr("backend.services.ha_mqtt_sync.sensoren_der_geloeschten_anlage_zuruecknehmen", _zuruecknehmen)
    caplog.set_level("DEBUG")
    erg = _start(ziel, verz)
    assert erg["zustand"] == "uebernommen", erg
    assert (verz / "eedc.db-wal").stat().st_size == 0 and erg["unvollstaendig"] == []
    offen.close()
    assert oct((buehne.ordner(verz) / auftrag.ERGEBNIS).stat().st_mode & 0o777) == "0o600"
    assert not [g for g in (GEHEIM, f"{SPRENG}-pw", f"{SPRENG}-ci", f"{SPRENG}-key") if g in json.dumps(erg) or g in caplog.text
                or g in json.dumps(auftrag.ergebnis(daten_verz=verz))]
    assert erg["verweis_ohne_ziel"] == soll_verweise
    assert zuruecknahmen == []                                                   # O-4
    assert auftrag.lies_auftrag(verz) is None and auftrag.lies_ergebnis(verz)["zustand"] == "uebernommen"
    assert not any(buehne.KENNUNG.match(p.name) for p in buehne.ordner(verz).iterdir())

    # Jede Tabelle wie die Quelle samt Zugangsdaten (bis auf V-11, die Protokollzeile je Anlage und die Verweise ohne Ziel).
    for t in sorted(reg.backup_register()):
        if t in ("migrations", "activity_log"):
            continue
        assert _tabelle(ziel, t, ohne=("community_auto_share",)) == _tabelle(ohne_verweise, t, ohne=("community_auto_share",)), t
    quelle_log = _zeilen(ohne_verweise, "SELECT * FROM activity_log ORDER BY id")
    ziel_log = _zeilen(ziel, "SELECT * FROM activity_log ORDER BY id")
    assert ziel_log[:len(quelle_log)] == quelle_log                               # M-2: ID-treu
    assert [(z[2], z[3], z[7]) for z in ziel_log[len(quelle_log):]] == [("backup_import", "Vollbackup zurückgespielt", 1),
                                                                        ("backup_import", "Vollbackup zurückgespielt", 2)]
    assert _zeilen(ziel, "SELECT daten FROM anlage_foto WHERE anlage_id = 1") == [(FOTO,)]
    assert {r[0] for r in _zeilen(ziel, "SELECT daten FROM infothek_dateien")} >= {PDF, FOTO}
    assert _zeilen(ziel, "SELECT community_auto_share FROM anlagen") == [(0,), (0,)]          # V-11
    for name in ("1-basis_netzbezug-lauf-a1.zip", "2-tage-0123456789.zip"):
        q = welt.daten_verz / "sicherung-sensoruebernahme" / name
        assert (verz / "sicherung-sensoruebernahme" / name).read_bytes() == q.read_bytes()
    assert sorted(erg["sicherungen"]["geschrieben"]) == ["1-basis_netzbezug-lauf-a1.zip", "2-tage-0123456789.zip"]
    assert _zeilen(ziel, "PRAGMA foreign_key_check") == []

    # settings §3.2: Installation aus dem Backup (mit Zugang), V-11, gelöschte Anlage weggelassen und genannt, Kennung.
    e = _einstellungen(ziel)
    assert e["mqtt_export"]["enabled"] is False and e["mqtt_export"]["zuletzt_publiziert"] == {"a1": "2026-10-03T12:00:00",
                                                                                              "a2": "2026-10-03T12:05:00"}
    q = _einstellungen(welt.pfad)
    assert {k: e[k] for k in ("mqtt_inbound", "ha_remote", "einstellungen_pin")} == {k: q[k] for k in ("mqtt_inbound", "ha_remote",
                                                                                                         "einstellungen_pin")}
    # Z-1 (Entscheid Master): das Sperr-Geheimnis kommt nie aus dem Backup; mit der PIN der Quelle entsteht ein neues.
    assert e["sperre_secret"] != q["sperre_secret"] and len(e["sperre_secret"]["wert"]) == 64
    assert not {"unbekannt_x", "korrektur_lauf:waise-9"} & set(e)
    assert e["korrektur_lauf:offen-1"]["status"] == "laeuft" and e["vollbackup_auftrag"]["auftrag"] == erg["auftrag"]
    assert erg["verwaist"] == ["korrektur_lauf:waise-9"]
    # M-1: die Namen des Backups (∩ Code); die übrigen laufen in diesem Start.
    assert {r[0] for r in _zeilen(ziel, "SELECT name FROM migrations")} == {
        r[0] for r in _zeilen(welt.pfad, "SELECT name FROM migrations")} & set(sichern.migrationsnamen_des_codes())

    # Z-1, Geschwister: ein Backup ohne PIN und ohne Verbindung zu Home Assistant in eine leere Installation, die beides hat —
    # PIN, Sperr-Geheimnis und Verbindung des Ziels bleiben; die Vorschau nennt je Einstellung, woher sie kommt.
    from backend.services.vollbackup import vorschau

    def _ohne(*keys):
        def umbau(roh: bytes) -> bytes:
            e2 = json.loads(roh)
            e2["einstellungen"] = [x for x in e2["einstellungen"] if x["key"] not in keys]
            return json.dumps(e2).encode()
        return umbau

    v2 = tmp_path / "leer-ohne-pin"
    v2.mkdir()
    z2 = _leeres_ziel(v2 / "eedc.db")
    con = sqlite3.connect(z2)
    con.executemany("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, '2026-12-01 00:00:00')",
                    [("einstellungen_pin", '{"pin_hash": "ZIEL-PIN"}'), ("sperre_secret", '{"wert": "ZIEL-GEHEIM"}'),
                     ("ha_remote", '{"enabled": true, "token": "ZIEL-HA"}')])
    con.commit()
    con.close()
    ohne_pin = _umbau(alle, ersetze={"einstellungen.json": _ohne("einstellungen_pin", "ha_remote")})
    k2 = (await _hochladen(ohne_pin, z2, v2))["kennung"]
    vs = await vorschau.vorschau(k2, daten_verz=v2, ziel_db_pfad=str(z2), ha_svc=_HaWeg(), jetzt=JETZT, ziel_zeitzone=BERLIN)
    assert {(x["key"], x["herkunft"]) for x in vs["einstellungen_installation"]} == {
        ("mqtt_inbound", "backup"), ("custom_import_templates", "backup"), ("mqtt_export_reste", "backup"),
        ("einstellungen_pin", "installation"), ("ha_remote", "installation")}
    assert "ZIEL-" not in json.dumps(vs)
    assert (await _bestaetige(ohne_pin, z2, v2, monkeypatch=monkeypatch))["status"] == "neustart"
    assert _start(z2, v2)["zustand"] == "uebernommen"
    e2 = _einstellungen(z2)
    assert (e2["einstellungen_pin"], e2["sperre_secret"], e2["ha_remote"]["token"]) == ({"pin_hash": "ZIEL-PIN"}, {"wert": "ZIEL-GEHEIM"},
                                                                                       "ZIEL-HA")


# ─── Ersetzen bei weiteren Anlagen, Auftrag, zweiter Start ───────────────────────────────────────────────────────

def _welt_mit_drittem_geraet(welt: BackupWelt) -> None:
    """Anlage 1 bekommt Gerät 13 mit einer Provenance-Zeile (das Ziel löscht es später, die Zeile bleibt dort stehen) und eine
    Cloud-Quelle in der gespeicherten Form (``cloud_import/quellen.py``: Anbieter und Ziel-Gerät = Kennung)."""
    con = sqlite3.connect(welt.pfad)
    zeile = dict(zip([d[0] for d in con.execute("SELECT * FROM investitionen WHERE id = 11").description],
                     con.execute("SELECT * FROM investitionen WHERE id = 11").fetchone()))
    zeile.update(id=13, bezeichnung="Speicher", typ="speicher", parameter="{}")
    con.execute(f"INSERT INTO investitionen ({', '.join(zeile)}) VALUES ({', '.join('?' * len(zeile))})", list(zeile.values()))
    con.execute("INSERT INTO data_provenance_log (id, table_name, row_pk_json, field_name, source, writer, written_at, decision) "
                "VALUES (900, 'investition_monatsdaten', ?, 'x', 'manual:form', 'w', '2026-10-01 00:00:00', 'applied')",
                (json.dumps({"investition_id": 13, "jahr": 2026, "monat": 9}),))
    con.execute("UPDATE anlagen SET connector_config = json_set(connector_config, '$.cloud_import', json(?)) WHERE id = 1",
                (json.dumps([{"provider_id": "solaredge", "ziel_investition_id": 11, "credentials": {"api_key": f"{SPRENG}-ci"}}]),))
    con.commit()
    con.close()


def _anlage2(pfad: Path) -> dict:
    """Abdruck der zweiten Anlage (jede Tabelle über den Register-Filter)."""
    con = sqlite3.connect(pfad)
    try:
        out = {}
        for t in sorted(reg.backup_register()):
            if t in rueckspiel.PROTOKOLLE or t == "migrations":
                continue
            w, p = rueckspiel._filter_sql(t, 2)
            out[t] = sorted(map(repr, con.execute(f'SELECT * FROM "{t}" WHERE {w.replace("main.", "")}', p)))
        return out
    finally:
        con.close()


def _zugang_orte(pfad: Path, anlage: int) -> dict:
    con = sqlite3.connect(pfad)
    try:
        cc, sm = con.execute("SELECT connector_config, sensor_mapping FROM anlagen WHERE id = ?", (anlage,)).fetchone()
        cc, sm = json.loads(cc), json.loads(sm)
        url = {i: json.loads(p).get("oberflaeche_url") for i, p in con.execute(
            "SELECT id, parameter FROM investitionen WHERE anlage_id = ?", (anlage,))}
        return {"password": cc.get("password"), "cloud": [q.get("credentials") for q in cc.get("cloud_import") or []],
                "solcast": (sm.get("solcast_config") or {}).get("api_key"), "url": url}
    finally:
        con.close()


def _auftrag_aendern(verz: Path, **werte) -> None:
    a = auftrag.lies_auftrag(verz)
    a.update(werte)
    auftrag._schreibe_json(buehne.ordner(verz) / auftrag.AUFTRAG, a)


async def _gescheitert_bleibt_gleich(eine1: bytes, welt: BackupWelt, tmp_path: Path, monkeypatch) -> None:
    """Neustart scheitert · verfallen · andere Version · Kollision · Fehler in der letzten Tabelle — der Abdruck bleibt gleich."""
    verz = tmp_path / "g"
    verz.mkdir()
    ziel = _ziel_kopie(welt, verz / "eedc.db", "DELETE FROM investitionen WHERE id = 13")
    vorher = _abdruck(ziel)

    async def _fuenfhundert() -> dict:
        return {"erfolg": False, "abgelehnt": True, "message": "Supervisor-Fehler: 500"}

    # L2 9.12.2026 (P1): die Antwort ist «neustart», bevor der Supervisor gefragt wird; erst seine Ablehnung zieht den Auftrag zurück
    # (mit Ergebnis für GET /ergebnis).
    a = await _bestaetige(eine1, ziel, verz, neustart=_fuenfhundert, monkeypatch=monkeypatch)
    assert a["status"] == "neustart" and auftrag.lies_auftrag(verz) is None
    erg = auftrag.ergebnis(daten_verz=verz)
    assert not erg["auftrag_offen"] and erg["ergebnis"]["auftrag"] == a["auftrag"] and erg["ergebnis"]["zustand"] == "zurueckgezogen"
    assert erg["ergebnis"]["technisch"] == {"neustart": "Supervisor-Fehler: 500"}
    assert _start(ziel, verz) is None and auftrag.lies_ergebnis(verz)["zustand"] == "zurueckgezogen"
    assert _abdruck(ziel) == vorher
    await _neustart_ohne_antwort(eine1, welt, tmp_path, monkeypatch)

    async def _fall(zustand: str, jetzt: datetime = START, auftrag_neu: dict = None, zeitzone: dict = BERLIN) -> dict:
        assert (await _bestaetige(eine1, ziel, verz, monkeypatch=monkeypatch))["status"] == "neustart"
        if auftrag_neu:
            _auftrag_aendern(verz, **auftrag_neu)
        vorher = _abdruck(ziel)
        erg = auftrag.start(str(ziel), verz, jetzt, ziel_zeitzone=zeitzone)
        assert erg["zustand"] == zustand, erg
        assert _abdruck(ziel) == vorher and auftrag.lies_auftrag(verz) is None, zustand
        return erg

    await _fall("verfallen", BESTAETIGT + timedelta(minutes=16))
    await _fall("verfallen", BESTAETIGT - timedelta(seconds=5))                           # Uhr rückwärts
    erg = await _fall("abgelehnt", zeitzone={**BERLIN, "iana": "Europe/London"})        # Zeitzone beim Start
    assert [g["code"] for g in erg["gruende"]] == ["zeitzone"]
    assert (await _bestaetige(eine1, ziel, verz, monkeypatch=monkeypatch))["status"] == "neustart"
    vorher = _abdruck(ziel)
    with monkeypatch.context() as m:                                    # Platz beim Start
        m.setattr(rueckspiel.buehne, "frei_bytes", lambda p: 1 << 20)
        erg = _start(ziel, verz)
    assert erg["zustand"] == "abgelehnt" and [g["code"] for g in erg["gruende"]] == ["platz"] and _abdruck(ziel) == vorher
    await _fall("verfallen", auftrag_neu={"eedc_version": "0.0.1"})
    await _fall("versuche", auftrag_neu={"versuche": auftrag.HOECHSTENS_VERSUCHE})       # dritter Versuch abgelehnt
    erg = await _fall("abgelehnt", auftrag_neu={"lage": "leer"})                         # Lage seit der Bestätigung anders
    assert [g["code"] for g in erg["gruende"]] == ["lage_geaendert"]
    with monkeypatch.context() as m:                                    # Fehler in der letzten Tabelle ⇒ Rollback
        echt, letzte = rueckspiel._einfuege_spalten, max(t for t in reg.backup_register() if t != "migrations")

        def _kaputt(lauf, t):
            if t == letzte:
                raise sqlite3.OperationalError("Sprengsatz " * 100)
            return echt(lauf, t)

        m.setattr(rueckspiel, "_einfuege_spalten", _kaputt)
        technisch = (await _fall("gescheitert"))["technisch"]
        assert technisch["grund"] == "OperationalError" and len(technisch["text"]) == 300          # Deckel des Fehlertexts
    assert (await _bestaetige(eine1, ziel, verz, monkeypatch=monkeypatch))["status"] == "neustart"
    con = sqlite3.connect(ziel)                                         # nach der Bestätigung: Kanal 23 gehört jetzt Anlage 2
    con.execute("UPDATE kanal SET anlage_id = 2 WHERE id = 23")
    con.commit()
    con.close()
    vorher = _abdruck(ziel)
    erg = _start(ziel, verz)
    assert erg["zustand"] == "abgelehnt" and [g["code"] for g in erg["gruende"]] == ["nummern_belegt"], erg
    assert _abdruck(ziel) == vorher

    # Ein Verweis, der im Ziel schon vorher offen war (Anlage 2, Gerät 999 gibt es nicht), hält das Zurückspielen nicht an und bleibt.
    verz = tmp_path / "fk-vorher"
    verz.mkdir()
    ziel = _ziel_kopie(welt, verz / "eedc.db", "PRAGMA foreign_keys = OFF", "DELETE FROM investitionen WHERE id = 13",
                       "INSERT INTO infothek_investition (id, infothek_eintrag_id, investition_id) VALUES (951, 201, 999)")
    assert (await _bestaetige(eine1, ziel, verz, monkeypatch=monkeypatch))["status"] == "neustart"
    assert _start(ziel, verz)["zustand"] == "uebernommen"
    assert _zeilen(ziel, "SELECT id FROM infothek_investition WHERE id = 951") == [(951,)]

    # Fremdschlüssel, den das Ersetzen öffnet (ein Infothek-Eintrag der Anlage 2 verweist auf Gerät 14 der Anlage 1, das es nur im
    # Ziel gibt) ⇒ Rollback, der Abdruck bleibt gleich.
    verz = tmp_path / "fk"
    verz.mkdir()
    ziel = _ziel_kopie(welt, verz / "eedc.db", "DELETE FROM investitionen WHERE id = 13", ("investitionen", 11, {"id": 14}),
                       "INSERT INTO infothek_investition (id, infothek_eintrag_id, investition_id) VALUES (950, 201, 14)")
    assert (await _bestaetige(eine1, ziel, verz, monkeypatch=monkeypatch))["status"] == "neustart"
    vorher = _abdruck(ziel)
    erg = _start(ziel, verz)
    assert erg["zustand"] == "gescheitert" and "infothek_investition" in erg["technisch"]["text"], erg
    assert _abdruck(ziel) == vorher


async def test_ersetzen_auftrag_und_zweiter_start(voll_backup_welt, tmp_path, monkeypatch):
    welt = voll_backup_welt
    _welt_vorbereiten(welt)
    _welt_mit_drittem_geraet(welt)
    eine1 = _backup(welt, 1)
    await _gescheitert_bleibt_gleich(eine1, welt, tmp_path, monkeypatch)

    # ── Das Ersetzen: Ziel = die Welt, seither geändert (Gerät 13 gelöscht, neue Protokollzeile, anderer Monatswert, M-7). ──
    verz = tmp_path / "e"
    verz.mkdir()
    ziel = _ziel_kopie(welt, verz / "eedc.db", "DELETE FROM investitionen WHERE id = 13",
                       "INSERT INTO activity_log (id, timestamp, kategorie, aktion, erfolg) VALUES (500, '2026-12-01 10:00:00', "
                       "'scheduler', 'nach dem Backup', 1)",
                       "UPDATE monatsdaten SET einspeisung_kwh = 999 WHERE anlage_id = 1",
                       "UPDATE settings SET value = json_set(value, '$.zuletzt_publiziert.a1', 'neu', '$.zuletzt_publiziert.a2', "
                       "'neu-2') WHERE key = 'mqtt_export'",
                       # seither geänderte Zugänge: die der Anlage gehen auf das Backup zurück, die der Installation bleiben
                       "UPDATE anlagen SET connector_config = json_set(connector_config, '$.password', 'ZIEL-NEU-pw', "
                       "'$.cloud_import[0].credentials.api_key', 'ZIEL-NEU-ci'), sensor_mapping = json_set(sensor_mapping, "
                       "'$.solcast_config.api_key', 'ZIEL-NEU-key') WHERE id = 1",
                       "UPDATE investitionen SET parameter = json_set(parameter, '$.oberflaeche_url', 'ZIEL-NEU-url') WHERE id = 11",
                       "UPDATE settings SET value = json_set(value, '$.password', 'ZIEL-NEU-mqtt') WHERE key = 'mqtt_inbound'",
                       # Einträge je Anlage, die nur das Ziel hat: der der ersetzten Anlage weicht, der der zweiten bleibt
                       "INSERT INTO settings (key, value, updated_at) VALUES ('korrektur_lauf:nur-im-ziel', '{\"anlage_id\": 1}', "
                       "'2026-12-01 00:00:00'), ('korrektur_lauf:ziel-a2', '{\"anlage_id\": 2}', '2026-12-01 00:00:00')")
    for i in range(3):                                                   # drei ältere Sicherheits-Backups: es bleiben drei
        sicherheit.ordner(verz).mkdir(parents=True, exist_ok=True)
        (sicherheit.ordner(verz) / f"1-2026110{i}-000000.zip").write_bytes(b"alt")
    zugang_backup, anlage2_vorher = _zugang_orte(welt.pfad, 1), _anlage2(ziel)
    log_vorher = _zeilen(ziel, "SELECT * FROM activity_log ORDER BY id")
    installation_vorher = {k: v for k, v in _einstellungen(ziel).items() if reg.einstellung(k) and
                           reg.einstellung(k).bezug == "installation"}
    assert zugang_backup["password"] and zugang_backup["solcast"] and zugang_backup["url"][11]
    assert _zugang_orte(ziel, 1) != zugang_backup and installation_vorher["mqtt_inbound"]["password"] == "ZIEL-NEU-mqtt"

    # Abbruch nach dem Commit (der Prozess endet beim Schreiben der Sicherungen): der Auftrag bleibt, der zweite Start ändert nichts.
    assert (await _bestaetige(eine1, ziel, verz, monkeypatch=monkeypatch))["status"] == "neustart"
    with monkeypatch.context() as m:
        def _abbruch(*a, **k):
            raise KeyboardInterrupt

        m.setattr(rueckspiel, "sicherungen_schreiben", _abbruch)
        with pytest.raises(KeyboardInterrupt):
            _start(ziel, verz)
    assert auftrag.lies_auftrag(verz)["versuche"] == 1
    nach_erstem = _abdruck(ziel)
    with monkeypatch.context() as m:                                    # Gegenprobe: Regel 5 aus ⇒ zweite Übernahme, anderer Abdruck
        kopie = verz / "gegenprobe.db"
        shutil.copy(ziel, kopie)
        m.setattr(rueckspiel, "bereits_uebernommen", lambda *a: False)
        g_verz = tmp_path / "e2"
        shutil.copytree(verz, g_verz)
        shutil.copy(ziel, g_verz / "eedc.db")
        assert _start(g_verz / "eedc.db", g_verz)["zustand"] == "uebernommen"
        assert _abdruck(g_verz / "eedc.db") != nach_erstem
    erg = _start(ziel, verz)
    assert erg["zustand"] == "uebernommen" and erg["schon_uebernommen"] is True, erg
    assert _abdruck(ziel) == nach_erstem and auftrag.lies_auftrag(verz) is None
    assert sorted(erg["sicherungen"]["geschrieben"]) == ["1-basis_netzbezug-lauf-a1.zip"]

    # Die Zugänge der Anlage kommen aus dem Backup (Entscheid Gernot 7.12.2026); die zweite Anlage und die Installation unverändert.
    assert _zugang_orte(ziel, 1) == zugang_backup
    assert _anlage2(ziel) == anlage2_vorher
    assert {k: v for k, v in _einstellungen(ziel).items() if k in installation_vorher} == installation_vorher
    # Protokolle (B-3): activity_log des Ziels bleibt, eine neue Zeile — die jüngste und mit der höchsten Nummer.
    log = _zeilen(ziel, "SELECT * FROM activity_log ORDER BY id")
    assert log[:-1] == log_vorher and log[-1][3] == "Vollbackup zurückgespielt" and log[-1][1] == max(z[1] for z in log)
    # Gerät 13 (im Ziel gelöscht): seine Provenance-Zeile genau einmal; die Anlage 1 trägt den Monatswert des Backups.
    assert len(_zeilen(ziel, "SELECT id FROM data_provenance_log WHERE json_extract(row_pk_json, '$.investition_id') = 13")) == 1
    assert {r[0] for r in _zeilen(ziel, "SELECT einspeisung_kwh FROM monatsdaten WHERE anlage_id = 1")} != {999}
    assert "korrektur_lauf:nur-im-ziel" not in _einstellungen(ziel) and "korrektur_lauf:ziel-a2" in _einstellungen(ziel)
    # M-7: die Werte der ersetzten Anlage aus dem Backup, die der zweiten bleiben.
    assert _einstellungen(ziel)["mqtt_export"]["zuletzt_publiziert"] == {"a1": "2026-10-03T12:00:00", "a2": "neu-2"}
    # Sicherheits-Backup (GF-2): ein Vollbackup der Anlage 1 vor dem Ersetzen; es bleiben die letzten drei.
    namen = [p.name for p in sicherheit.liste(verz)]
    assert len(namen) == 3 and namen[-1].startswith("1-20261207-0931")
    assert (oct(sicherheit.ordner(verz).stat().st_mode & 0o777), oct((sicherheit.ordner(verz) / namen[-1]).stat().st_mode & 0o777)) == (
        "0o700", "0o600")
    with zipfile.ZipFile(sicherheit.ordner(verz) / namen[-1]) as z:
        kopf = json.loads(z.read("inhalt.json"))
    assert kopf["anlagen"][0]["id"] == 1 and SPRENG + "-pw" not in json.dumps(kopf)
    assert _zeilen(ziel, "PRAGMA foreign_key_check") == []
    # Die Teil-Datei des Sicherheits-Backups ist von Anfang an 0600 und bleibt nach einem Fehler nicht liegen.
    modus = []

    def _bricht(teil, *a):
        modus.append(oct(Path(teil).stat().st_mode & 0o777))
        raise OSError("Platte voll")

    with monkeypatch.context() as m:
        m.setattr(sicherheit.sichern, "_baue_zip", _bricht)
        with pytest.raises(OSError):
            sicherheit.sichere(str(ziel), verz, 1, START)
    assert modus == ["0o600"] and not list(sicherheit.ordner(verz).glob("*.teil"))
    await _s6_sicherungen_und_nachfuellen(erg, ziel, verz, tmp_path, monkeypatch)

    await _gegenproben_ersetzen(eine1, welt, tmp_path, monkeypatch)


async def _s6_sicherungen_und_nachfuellen(erg: dict, ziel: Path, verz: Path, tmp_path: Path, monkeypatch) -> None:
    """S6 (Entscheide Gernot 8.12.2026): das Ergebnis bietet «Lücken aus HA-LTS nachfüllen» ab dem Tag des Backups bis gestern an
    (Anlage 1 trägt Felder aus Home Assistant), und die drei Sicherungen vor dem Zurückspielen lassen sich herunterladen — nur
    Namen nach Muster aus dem Ordner, unter der Ablage-Marke wie das Vollbackup."""
    from backend.api.routes import vollbackup as route
    from backend.services.diagnose_paket import ablage as diagnose_ablage
    from backend.services.vollbackup import ablage

    assert [(n["anlage_id"], n["von"], n["bis"]) for n in erg["nachfuellen"]] == [(1, "2026-11-10", "2026-12-06")]
    assert erg["nachfuellen"][0]["link"] == ("/einstellungen/daten?block=energieprofil&karte=werkbank&operation=vollbackfill"
                                             "&von=2026-11-10&bis=2026-12-06")
    assert "Haus 1 Süd" in erg["nachfuellen"][0]["text"] and erg["nachfuellen"][0]["knopf"] == "Lücken aus HA-LTS nachfüllen"
    # K4 Z-B1: der Tag des Backups steht angefangen im Vollbackup, das Nachfüllen lässt ihn aus — der zweite Sprung «Tag neu
    # aggregieren» für genau diesen Tag (Werkbank vorbelegt über `ziele.ziel_werkbank`), und der Satz sagt, was er tut.
    n0 = erg["nachfuellen"][0]
    assert (n0["tag"], n0["tag_knopf"]) == ("2026-11-10", "Tag neu aggregieren")
    assert n0["tag_link"] == "/einstellungen/daten?block=energieprofil&karte=werkbank&operation=reaggregate_day&datum=2026-11-10"
    assert n0["text"].endswith("Den Tag des Vollbackups (10.11.2026) trägt das Vollbackup nur bis zum Sichern, und das Nachfüllen "
                               "lässt vorhandene Tage aus — «Tag neu aggregieren» öffnet die Energieprofil-Pflege für diesen Tag; "
                               "die Reihenfolge der beiden Läufe ist gleichgültig.")
    assert rueckspiel.nachfuellen_angebot(str(ziel), {"erstellt": "2026-12-07T08:00:00+01:00", "anlagen": [{"id": 1}]}, START) == []
    # Gegenprobe: ohne Quelle aus Home Assistant (alle Quellen der Anlage als MQTT-Mitschrift) kein Angebot.
    ohne_ha = tmp_path / "ohne-ha.db"
    shutil.copy(ziel, ohne_ha)
    con = sqlite3.connect(ohne_ha)
    con.execute("UPDATE kanal_quelle SET familie = 'mitschrift' WHERE kanal_id IN (SELECT id FROM kanal WHERE anlage_id = 1)")
    con.commit()
    con.close()
    kopf_1 = {"erstellt": "2026-11-10T03:00:00+01:00", "anlagen": [{"id": 1}]}
    assert len(rueckspiel.nachfuellen_angebot(str(ziel), kopf_1, START)) == 1
    assert rueckspiel.nachfuellen_angebot(str(ohne_ha), kopf_1, START) == []
    verworfen = tmp_path / "verworfen.db"                       # eine verworfene Spiegel-Quelle zählt nicht
    shutil.copy(ziel, verworfen)
    con = sqlite3.connect(verworfen)
    con.execute("UPDATE kanal_quelle SET verworfen_ts = 1 WHERE kanal_id IN (SELECT id FROM kanal WHERE anlage_id = 1)")
    con.commit()
    con.close()
    assert rueckspiel.nachfuellen_angebot(str(verworfen), kopf_1, START) == []
    # K1 (Nachmessung N6-2): ein Fehler im Angebot nach dem Commit ⇒ leere Liste, kein «gescheitert».
    with monkeypatch.context() as m:
        def _wirft(*a, **k):
            raise RuntimeError("eingebaut")
        m.setattr("backend.services.daten_checker.ziele.ziel_werkbank", _wirft)
        assert rueckspiel.nachfuellen_sicher(str(ziel), kopf_1, START) == []

    liste = sicherheit.uebersicht(verz)
    assert [x["name"] for x in liste] == list(reversed([p.name for p in sicherheit.liste(verz)]))
    assert liste[0]["text"].endswith("· Anlage «Haus 1 Süd»") and liste[0]["text"][:10].count(".") == 2
    assert all(x["megabyte"] == x["bytes"] / 1_000_000 for x in liste)
    # K2 (Nachmessung N6-3): Name und Zeit aus der Datei, nicht aus der heutigen Datenbank (Gegenprobe: Anlage umbenannt).
    con = sqlite3.connect(ziel)
    con.execute("UPDATE anlagen SET anlagenname = 'Heute anders' WHERE id = 1")
    con.commit()
    con.close()
    assert sicherheit.uebersicht(verz)[0]["text"] == liste[0]["text"]
    assert [x["text"].split(" · ", 1)[1] for x in sicherheit.uebersicht(verz)[1:]] == ["Inhalt nicht lesbar"] * 2   # die zwei «alt»-Dateien
    alle = sicherheit.sichere(str(ziel), verz, None, START + timedelta(minutes=5))
    assert sicherheit.uebersicht(verz)[0]["name"] == alle["name"] and sicherheit.uebersicht(verz)[0]["text"].endswith("· alle Anlagen")
    liste = sicherheit.uebersicht(verz)
    assert auftrag.ergebnis(daten_verz=verz, db_pfad=str(ziel))["sicherungen"] == liste
    # K2: Zeit aus dem Kopf der Datei (nicht aus dem Namen); eine Anlage ohne Namen heißt so.
    fremd = tmp_path / "beschriftung"
    sicherheit.ordner(fremd).mkdir(parents=True)
    with zipfile.ZipFile(sicherheit.ordner(fremd) / "1-20261130-000000.zip", "w") as zf:
        zf.writestr("inhalt.json", json.dumps({"erstellt": "2026-11-29T10:15:00+01:00", "umfang": "anlage", "anlagen": [{"id": 1, "name": None}]}))
    assert [x["text"] for x in sicherheit.uebersicht(fremd)] == ["29.11.2026 10:15 · eine Anlage ohne Namen"]
    monkeypatch.setattr(diagnose_ablage, "VERZEICHNIS", tmp_path / "ablage-s6")
    monkeypatch.setattr(diagnose_ablage, "_RAEUME", {})
    felder = await sicherheit.bereitstellen(liste[0]["name"], daten_verz=verz, db_pfad=str(ziel))
    eintrag = ablage.gueltig(sicherheit.SICHERUNG, felder["marke"])
    assert eintrag is not None and felder["dateiname"] == f"eedc_sicherung_{liste[0]['name']}" and felder["hinweis"] == sichern.HINWEIS_ZUGANG
    assert eintrag.pfad.read_bytes() == (sicherheit.ordner(verz) / liste[0]["name"]).read_bytes()
    assert await route.vollbackup_herunterladen("sicherung", marke=felder["marke"], pruefen=True) == {"ausgeliefert": 0}
    # Gegenproben: ein Name außerhalb des Ordners oder ohne Muster, eine Datei, die es nicht gibt ⇒ nichts bereitgestellt.
    (sicherheit.ordner(verz) / "fremd.zip").write_bytes(b"x")
    for name in ("../eedc.db", "fremd.zip", "1-20991231-000000.zip", f"../{sicherheit.ORDNER_NAME}/{liste[0]['name']}"):
        with pytest.raises(LookupError):
            await sicherheit.bereitstellen(name, daten_verz=verz, db_pfad=str(ziel))
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as fehler:
        await route.vollbackup_herunterladen("sicherung", marke="falsch", pruefen=True)
    assert fehler.value.status_code == 404


async def _gegenproben_ersetzen(eine1: bytes, welt: BackupWelt, tmp_path: Path, monkeypatch) -> None:
    """Gegenproben auf eigenen Kopien: nur Geräte des Ziels ⇒ Provenance-Zeile doppelt; dazu «einzige Anlage ersetzen» (Protokolle des Ziels geleert, ID-treu) und der Rückzug."""
    def _ziel(name: str, *schritte) -> tuple[Path, Path]:
        v = tmp_path / name
        v.mkdir()
        return _ziel_kopie(welt, v / "eedc.db", "DELETE FROM investitionen WHERE id = 13", *schritte), v

    with monkeypatch.context() as m:
        z, v = _ziel("nur-ziel-geraete")
        m.setattr(rueckspiel, "_geraete", lambda lauf: sorted({r[0] for r in lauf.con.execute(
            "SELECT id FROM main.investitionen WHERE anlage_id = ?", (lauf.n,))}))
        assert (await _bestaetige(eine1, z, v, monkeypatch=monkeypatch))["status"] == "neustart"

        def _wirft(*a, **k):                             # S6 K1: ein Fehler im Angebot nach dem Commit ändert «übernommen» nicht
            raise RuntimeError("eingebaut")
        m.setattr("backend.services.daten_checker.ziele.ziel_werkbank", _wirft)
        # S6 K1/K2-M1/M4: dazu ein unerwarteter Fehler in den Schritten nach dem Commit (Sicherungen der Sensor-Übernahme).
        m.setattr(rueckspiel, "sicherungen_schreiben", _wirft)
        erg = _start(z, v)
        assert erg["zustand"] == "uebernommen" and erg["nachfuellen"] == [], erg
        assert [u["code"] for u in erg["unvollstaendig"]] == ["nach_dem_commit"] and auftrag.lies_auftrag(v) is not None
        assert "Ein Schritt nach dem Zurückspielen ist nicht gelungen" in erg["text"] and erg["sicherheits_backup"]["name"]
        assert len(_zeilen(z, "SELECT id FROM data_provenance_log WHERE json_extract(row_pk_json, '$.investition_id') = 13")) == 2
        # M1 (1): das Aufräumen alter Bühnen beim nächsten Hochladen lässt die Bühne des wartenden Auftrags stehen — nur sie.
        kennung = auftrag.lies_auftrag(v)["buehne"]
        fremd = buehne.ordner(v) / ("x" * len(kennung))
        fremd.mkdir()
        # Das Alter der fremden Bühne setzt der Test selbst (Zeit der Welt), nicht die echte Uhr — sonst ist sie ab
        # START + 10 Tagen − UNBESTAETIGT_S «zu jung» und bleibt stehen.
        os.utime(fremd, (START.timestamp(), START.timestamp()))
        weg = buehne.raeume_alte(v, jetzt_s=START.timestamp() + 10 * 86400)
        assert (buehne.ordner(v) / kennung).is_dir() and kennung not in weg and fremd.name in weg
        # M1 (2): fehlt die Bühne trotzdem, ist das Übernommene übernommen — Ergebnis «übernommen» mit dem Satz, Auftrag abgeschlossen;
        # M4: Sicherung, Lage und Zeit des ersten Starts bleiben im Ergebnis.
        shutil.rmtree(buehne.ordner(v) / kennung)
        nach = _start(z, v, START + timedelta(minutes=30))
        assert nach["zustand"] == "uebernommen" and auftrag.SATZ_OHNE_BUEHNE in nach["text"] and "nichts ersetzt" not in nach["text"]
        assert auftrag.lies_auftrag(v) is None and nach["sicherheits_backup"] == erg["sicherheits_backup"]
        assert nach["zeit"] == erg["zeit"] and nach["lage"] == erg["lage"] and nach["nachgeholt"] != erg["zeit"]
        # Gegenprobe: ohne übernommene Kennung bleibt eine fehlende Bühne «gescheitert».
        assert rueckspiel.bereits_uebernommen(str(z), "fremder-auftrag") is False

    # «einzige Anlage ersetzen»: Protokolle des Ziels geleert und ID-treu aus dem Backup (M-2), Einstellungen der Installation bleiben.
    z, v = _ziel("einzige", "DELETE FROM anlagen WHERE id = 2", "DELETE FROM data_provenance_log WHERE id = 900")
    inst = _einstellungen(z)["mqtt_inbound"]
    name = "1-basis_netzbezug-lauf-a1.zip"
    soll = (welt.daten_verz / "sicherung-sensoruebernahme" / name).read_bytes()
    (v / "sicherung-sensoruebernahme").mkdir()
    draussen = v / "draussen.zip"
    draussen.write_bytes(b"draussen")
    (v / "sicherung-sensoruebernahme" / name).symlink_to(draussen)      # ein Verweis unter dem Namen wird nie verfolgt
    assert (await _bestaetige(eine1, z, v, monkeypatch=monkeypatch))["status"] == "neustart"
    erg = _start(z, v)
    assert erg["zustand"] == "uebernommen" and erg["lage"] == "einzige_ersetzen", erg
    assert erg["sicherungen"]["geschrieben"] == [name] and draussen.read_bytes() == b"draussen"
    ziel_zip = v / "sicherung-sensoruebernahme" / name
    assert not ziel_zip.is_symlink() and ziel_zip.read_bytes() == soll
    with zipfile.ZipFile(__import__("io").BytesIO(eine1)) as zf:
        zeilen = json.loads(zf.read("tabellen/activity_log.json"))["zeilen"]
    assert [r[0] for r in _zeilen(z, "SELECT id FROM activity_log ORDER BY id")][:-1] == sorted(r[0] for r in zeilen)
    assert _einstellungen(z)["mqtt_inbound"] == inst
    assert _zeilen(z, "PRAGMA foreign_key_check") == []

    await _unvollstaendig_und_lagen(eine1, welt, _ziel, monkeypatch)

    # Rückzug (B-1a 3): der Zeitgeber löscht den Auftrag, wenn der Prozess noch läuft; ein fremder Auftrag bleibt.
    z, v = _ziel("rueckzug")
    a = await _bestaetige(eine1, z, v, monkeypatch=monkeypatch)
    assert auftrag.zurueckziehen(v, "fremd", START) is False and auftrag.lies_auftrag(v) is not None
    _auftrag_aendern(v, auftrag="noch-einer")                         # der Zeitgeber trifft nur seinen eigenen Auftrag
    assert auftrag.zurueckziehen(v, a["auftrag"], START) is False and auftrag.lies_auftrag(v) is not None
    v.joinpath("vollbackup", auftrag.AUFTRAG).unlink()
    with monkeypatch.context() as m:
        m.setattr(auftrag, "UHR", lambda: START)
        a = await _bestaetige(eine1, z, v, monkeypatch=m, rueckzug_s=0.01)
        assert a["status"] == "neustart" and auftrag.lies_auftrag(v) is not None
        await asyncio.sleep(0.1)
    assert auftrag.lies_auftrag(v) is None
    assert auftrag.ergebnis(daten_verz=v)["ergebnis"]["zustand"] == "zurueckgezogen"



async def _unvollstaendig_und_lagen(eine1: bytes, welt: BackupWelt, _ziel, monkeypatch) -> None:
    """Nachmessung S3 Nr. 1, 2, 5: ein Fehler **nach** dem Commit hebt das Zurückspielen nicht auf (übernommen, unvollständig genannt,
    der nächste Start holt nach; eine abgeschnittene Sicherung wird neu geschrieben); die Lagen «neue Anlage bei weiteren»,
    «andere Anlage mit derselben Nummer» und «einzige ersetzen mit älterem Backup»."""
    from backend.tests.test_vollbackup_pruefen import _ohne_spalte, _umbau

    name = "1-basis_netzbezug-lauf-a1.zip"
    soll = (welt.daten_verz / "sicherung-sensoruebernahme" / name).read_bytes()
    z, v = _ziel("unvollstaendig")
    (v / "sicherung-sensoruebernahme").mkdir()
    (v / "sicherung-sensoruebernahme" / name).write_bytes(soll[:10])          # abgeschnitten (Abbruch beim Schreiben)
    assert (await _bestaetige(eine1, z, v, monkeypatch=monkeypatch))["status"] == "neustart"
    with monkeypatch.context() as m:
        def _platte_voll(zf, mitglied, ziel):
            ziel(b"PK\x03")
            raise OSError("Platte voll")

        m.setattr(rueckspiel.pruefen, "lies_stuecke", _platte_voll)
        erg = _start(z, v)
    assert erg["zustand"] == "uebernommen" and [u["code"] for u in erg["unvollstaendig"]] == ["sicherungen"], erg
    assert "nichts ersetzt" not in erg["text"] and "konnte nicht geschrieben werden" in erg["text"]
    assert auftrag.lies_auftrag(v) is not None and _zeilen(z, "SELECT COUNT(*) FROM activity_log WHERE aktion = "
                                                              "'Vollbackup zurückgespielt'") == [(1,)]
    assert [p.name for p in (v / "sicherung-sensoruebernahme").iterdir()] == [name]       # keine Teil-Datei
    vorher = _abdruck(z)
    erg = _start(z, v)                                                   # der nächste Start holt nach, ohne erneut zu übernehmen
    assert erg["zustand"] == "uebernommen" and erg["schon_uebernommen"] and erg["unvollstaendig"] == []
    assert (v / "sicherung-sensoruebernahme" / name).read_bytes() == soll and auftrag.lies_auftrag(v) is None
    assert _abdruck(z) == vorher

    # Scheitert der ganze Schritt «Sicherungen» (etwa der Ordner nicht schreibbar), gilt dasselbe.
    z, v = _ziel("unvollstaendig-ordner")
    assert (await _bestaetige(eine1, z, v, monkeypatch=monkeypatch))["status"] == "neustart"
    with monkeypatch.context() as m:
        def _ordner_weg(*a, **k):
            raise PermissionError("Ordner nicht schreibbar")

        m.setattr(rueckspiel, "sicherungen_schreiben", _ordner_weg)
        erg = _start(z, v)
    assert erg["zustand"] == "uebernommen" and [u["code"] for u in erg["unvollstaendig"]] == ["sicherungen"], erg
    assert auftrag.lies_auftrag(v) is not None

    # Neue Anlage bei weiteren: das Ziel hat Anlage 1 nicht (gelöscht, ihre Provenance-Zeilen blieben stehen).
    z, v = _ziel("neu", "DELETE FROM anlagen WHERE id = 1")
    assert (await _bestaetige(eine1, z, v, monkeypatch=monkeypatch))["status"] == "neustart"
    erg = _start(z, v)
    assert (erg["zustand"], erg["lage"]) == ("uebernommen", "neue_anlage_bei_weiteren"), erg
    sql = "SELECT * FROM investitionen WHERE anlage_id = 1 ORDER BY id"
    assert _zeilen(z, sql) == _zeilen(welt.pfad, sql)
    assert _zeilen(z, "PRAGMA foreign_key_check") == []
    assert len(_zeilen(z, "SELECT id FROM data_provenance_log WHERE json_extract(row_pk_json, '$.anlage_id') = 1")) == len(
        _zeilen(welt.pfad, "SELECT id FROM data_provenance_log WHERE json_extract(row_pk_json, '$.anlage_id') = 1"))

    # Andere Anlage mit derselben Nummer (anderes Anlegedatum): nur mit der eigenen Bestätigung, danach das Anlegedatum des Backups.
    z, v = _ziel("andere", "UPDATE anlagen SET created_at = '2025-01-01 10:00:00.000000' WHERE id = 1")
    ohne = await _bestaetige(eine1, z, v, bestaetigt=("nachfrage_pflicht",), monkeypatch=monkeypatch)
    assert ohne["status"] == "bestaetigung_fehlt" and [g["code"] for g in ohne["gruende"]] == ["andere_anlage"]
    assert (await _bestaetige(eine1, z, v, monkeypatch=monkeypatch))["status"] == "neustart"
    erg = _start(z, v)
    assert (erg["zustand"], erg["lage"]) == ("uebernommen", "andere_anlage_gleiche_nummer"), erg
    assert _zeilen(z, "SELECT created_at FROM anlagen WHERE id = 1") == _zeilen(welt.pfad, "SELECT created_at FROM anlagen WHERE id = 1")

    # Einzige ersetzen mit älterem Backup (eine Spalte fehlt ihm, es kennt nur einen Migrationsnamen des Codes — die Welt): übernommen,
    # die Spalte nach der Altbackup-Regel, die Migrationsliste des Backups (die übrigen laufen in diesem Start).
    code = sorted(sichern.migrationsnamen_des_codes())
    aelter = _umbau(eine1, ersetze={"tabellen/anlagen.json": _ohne_spalte("community_hash_ausstehend")},
                    kopf=lambda k: k.update(eedc_version="4.2.0"))
    z, v = _ziel("aelter", "DELETE FROM anlagen WHERE id = 2", "DELETE FROM data_provenance_log WHERE id = 900")
    con = sqlite3.connect(z)
    con.executemany("INSERT OR IGNORE INTO migrations (name, applied_at) VALUES (?, '2026-12-01')", [(n,) for n in code])
    con.commit()
    con.close()
    assert (await _bestaetige(aelter, z, v, monkeypatch=monkeypatch))["status"] == "neustart"
    erg = _start(z, v)
    assert (erg["zustand"], erg["lage"]) == ("uebernommen", "einzige_ersetzen"), erg
    assert _zeilen(z, "SELECT community_hash_ausstehend FROM anlagen WHERE id = 1") == [(None,)]
    assert {r[0] for r in _zeilen(z, "SELECT name FROM migrations")} & set(code) == {"etappe_3c_p2_counter_hourly_backward"}


# ─── Wächter-Probe Altbackup (GE-2 Regel 3) ──────────────────────────────────────────────────────────────────────

def einfrieren(ziel: Path, welt: BackupWelt) -> None:
    """Die Dateien der Probe neu schreiben — nur, wenn das Format eine neue Version bekommt (dann ``vollbackup_format2/``):
    ``quelle.sql`` (die vorbereitete Welt als SQL-Text, ``iterdump`` — Datenbank-Dateien trägt das Repo nie, ``eedc/.gitignore``) und
    ``backup.zip`` (Vollbackup «alle» davon, Kopf mit Zeitzone Berlin, erstellt ``GESICHERT``). Aufruf aus einem Test mit der Fixture
    ``voll_backup_welt``; die Dateien der Format-Version 1 bleiben, wie sie sind."""
    _welt_vorbereiten(welt)
    ziel.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(welt.pfad)
    # Ungültiges JSON der Diagnose-Welt (``spannen = '{"a": '``) ließe die Daten-Migration der Provenance auf beiden Seiten scheitern
    # (Nachmessung S3 Nr. 10) — die eingefrorene Quelle trägt dort gültiges JSON, damit jede Migration der Probe läuft.
    for tab in Base.metadata.tables.values():
        for col in tab.columns:
            if isinstance(col.type, JSON):
                con.execute(f'UPDATE "{tab.name}" SET "{col.name}" = \'{{}}\' WHERE "{col.name}" IS NOT NULL AND NOT json_valid("{col.name}")')
    con.commit()
    (ziel / "quelle.sql").write_text("\n".join(con.iterdump()) + "\n", encoding="utf-8")
    con.close()
    (ziel / "backup.zip").write_bytes(_backup(welt, None))


def _quelle_aus_sql(pfad: Path) -> Path:
    """Die eingefrorene Quell-Datenbank aus ``quelle.sql`` als Datei ``pfad``."""
    con = sqlite3.connect(pfad)
    con.executescript((DATEN_FORMAT1 / "quelle.sql").read_text(encoding="utf-8"))
    con.close()
    return pfad


async def _init_db(pfad: Path, monkeypatch) -> None:
    """``core/database.py::init_db`` des HEAD gegen ``pfad`` (Engine, Sitzungsfabrik und Datenbank-Adresse umgelenkt; Uhr und
    Zeitzone fest; die Börsenpreise, die eine Daten-Migration beim Neubilden von Tagen holt, kommen leer — kein Netz)."""
    from sqlalchemy import event
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from backend.core import config, database, laufzeit
    from backend.services import strompreis_markt_service

    async def _keine_preise(*a, **k):
        return None

    url = f"sqlite+aiosqlite:///{pfad}"
    eng = create_async_engine(url)
    event.listen(eng.sync_engine, "connect", database.set_sqlite_pragma)
    with monkeypatch.context() as m:
        m.setattr(config.settings, "database_url", url)
        m.setattr(database, "engine", eng)
        m.setattr(database, "async_session_maker", async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False))
        m.setattr(auftrag, "UHR", lambda: START)
        m.setattr(laufzeit, "zeitzone", lambda *a, **k: BERLIN)
        m.setattr(strompreis_markt_service, "fetch_marktpreise", _keine_preise)
        try:
            await database.init_db()
        finally:
            await eng.dispose()


def _ohne_laufzeit(spalte: str, wert):
    """``source_provenance``: der Zeitpunkt ``at`` eines Eintrags, den eine Daten-Migration schreibt, ist die Uhr ihres Laufs — auf beiden
    Seiten läuft dieselbe Migration zu einer anderen Zeit; Quelle, Schreiber und Felder bleiben im Vergleich."""
    if spalte != "source_provenance" or not isinstance(wert, str):
        return wert
    try:
        obj = json.loads(wert)
    except ValueError:
        return wert
    if not isinstance(obj, dict):
        return wert
    return {k: ({x: y for x, y in e.items() if x != "at"} if isinstance(e, dict) and e.get("writer") == "initial_migration" else e)
            for k, e in obj.items()}


def _zeilen_je_schluessel(pfad: Path, t: str) -> dict:
    con = sqlite3.connect(pfad)
    try:
        cur = con.execute(f'SELECT rowid, * FROM "{t}"')
        spalten = [d[0] for d in cur.description][1:]
        return {z[0]: {sp: _ohne_laufzeit(sp, w) for sp, w in zip(spalten, z[1:])} for z in cur}
    finally:
        con.close()


#: Spalten, die der Vergleich der Probe herausrechnet: ``community_auto_share`` (V-11), ``updated_at`` (setzt eine Daten-Migration
#: auf beiden Seiten mit der Uhr ihres Laufs).
_PROBE_OHNE = frozenset({"community_auto_share", "updated_at"})


def _einstellungen_vergleichbar(e: dict, anlagen: set) -> dict:
    """``settings`` ohne das, was ein Rückspiel nach Regel nicht mitbringt: Schlüssel ohne Klasse (nie im Backup), Klasse ``nie``
    (Kennung des Auftrags), Einträge gelöschter Anlagen (Entscheid Master 7.12.2026), V-11. Zugangsdaten zählen mit."""
    out = {}
    for k, v in e.items():
        kl = reg.einstellung(k)
        if kl is None or kl.backup == "nie":
            continue
        if kl.bezug == "anlage" and sichern._einstellung_anlage(k, kl, json.dumps(v)) not in anlagen:
            continue
        if isinstance(v, dict):
            v = {s: w for s, w in v.items() if not (k == "mqtt_export" and s == "enabled")}
        out[k] = v
    return out


def _vergleich(a: Path, b: Path) -> dict:
    """Tabellen und ``settings`` von Quelle-durch-``init_db`` (a) und Rückspiel-durch-``init_db`` (b); Antwort = Unterschiede
    je Tabelle, Zeile (``rowid``) und Spalte."""
    out = {}
    for t in sorted(reg.backup_register()):
        if t in rueckspiel.PROTOKOLLE or t == "migrations":
            continue
        za, zb = _zeilen_je_schluessel(a, t), _zeilen_je_schluessel(b, t)
        anders = {r: {s: (za[r][s], zb[r].get(s)) for s in za[r] if s not in _PROBE_OHNE and za[r][s] != zb[r].get(s)}
                  for r in za.keys() & zb.keys()}
        anders = {r: d for r, d in anders.items() if d}
        if anders or za.keys() != zb.keys():
            out[t] = {"zeilen": dict(list(anders.items())[:3]), "nur_quelle": sorted(za.keys() - zb.keys())[:5],
                      "nur_rueckspiel": sorted(zb.keys() - za.keys())[:5]}
    anlagen = {r[0] for r in _zeilen(a, "SELECT id FROM anlagen")}
    ea, eb = _einstellungen_vergleichbar(_einstellungen(a), anlagen), _einstellungen_vergleichbar(_einstellungen(b), anlagen)
    for k in sorted(set(ea) | set(eb)):
        if ea.get(k) != eb.get(k):
            out[f"settings:{k}"] = {"quelle": ea.get(k), "rueckspiel": eb.get(k)}
    code = set(sichern.migrationsnamen_des_codes())
    na, nb = (set(r[0] for r in _zeilen(p, "SELECT name FROM migrations")) & code for p in (a, b))
    if na != nb:
        out["migrations"] = {"nur_quelle": sorted(na - nb), "nur_rueckspiel": sorted(nb - na)}
    return out


async def _probe(tmp_path: Path, name: str, quelle_db: Path, backup: bytes, monkeypatch) -> dict:
    a, b = tmp_path / name / "a", tmp_path / name / "b"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    shutil.copy(quelle_db, a / "eedc.db")
    await _init_db(a / "eedc.db", monkeypatch)
    await _init_db(b / "eedc.db", monkeypatch)                         # frische Installation
    assert (await _bestaetige(backup, b / "eedc.db", b, monkeypatch=monkeypatch))["status"] == "neustart"
    await _init_db(b / "eedc.db", monkeypatch)                         # der Start mit Auftrag
    assert auftrag.lies_ergebnis(b)["zustand"] == "uebernommen", auftrag.lies_ergebnis(b)
    assert _zeilen(b / "eedc.db", "PRAGMA foreign_key_check") == []
    return _vergleich(a / "eedc.db", b / "eedc.db")


async def test_supervisor_aufruf_socket_oder_tcp(tmp_path, monkeypatch, caplog):
    """L2 9.12.2026 Punkt 8 (Supervisor-PR #7463/#7476): ist der Socket der App da (``SUPERVISOR_SOCKET``), geht der Neustart-Aufruf
    darüber und ohne Token; sonst über TCP mit Token wie bisher; das Protokoll nennt den Weg. Dazu Punkt 7 an der Antwort:
    Status ≠ 200 ⇒ abgelehnt, keine Antwort (Zeitablauf) ⇒ nicht abgelehnt. Scheitert der Socket beim Verbindungsaufbau
    (``ConnectError``, ``ConnectTimeout``), Rückfall auf TCP mit Warnzeile (Entscheid Master 9.12.2026); nach dem Absenden
    (Zeitablauf) nie — das ist die Gegenprobe im selben Test. Beide Wege als Attrappe (``httpx.MockTransport``; der Netz-Riegel
    der Suite lässt keinen echten Socket zu). Keine Testwelt."""
    import httpx

    from backend.api.routes import system_logs

    monkeypatch.setattr(system_logs, "HA_INTEGRATION_AVAILABLE", True)
    monkeypatch.setattr(system_logs.settings, "supervisor_token", "TOKEN-X")
    sock = tmp_path / "supervisor.sock"
    sock.touch()
    antwort = {"status": 200, "schweigen": False, "verbindung": None}
    ueber_socket: list[tuple[str, httpx.Request]] = []
    ueber_tcp: list[httpx.Request] = []

    def _socket_seite(r: httpx.Request) -> httpx.Response:
        if antwort["verbindung"]:
            raise antwort["verbindung"]("verbinden gescheitert", request=r)
        if antwort["schweigen"]:
            raise httpx.ReadTimeout("keine Antwort", request=r)
        return httpx.Response(antwort["status"])

    def _transport(**kw):
        uds = kw.pop("uds")
        return httpx.MockTransport(lambda r: (ueber_socket.append((uds, r)), _socket_seite(r))[1])

    echt = httpx.AsyncClient

    def _client(**kw):
        kw.setdefault("transport", httpx.MockTransport(lambda r: ueber_tcp.append(r) or httpx.Response(200)))
        return echt(**kw)

    monkeypatch.setattr(system_logs.httpx, "AsyncHTTPTransport", _transport)
    monkeypatch.setattr(system_logs.httpx, "AsyncClient", _client)
    caplog.set_level("INFO", logger=system_logs.logger.name)
    monkeypatch.setenv("SUPERVISOR_SOCKET", str(sock))
    assert await system_logs.neustart_aufrufen() == {"erfolg": True, "abgelehnt": False, "message": "Add-on wird neu gestartet..."}
    uds, q = ueber_socket[0]
    assert uds == str(sock) and (q.method, q.url.path) == ("POST", "/addons/self/restart") and "authorization" not in q.headers
    assert ueber_tcp == [] and f"über den Unix-Socket {sock}" in caplog.text
    antwort["status"] = 403
    r = await system_logs.neustart_aufrufen()
    assert (r["erfolg"], r["abgelehnt"], r["message"]) == (False, True, "Supervisor-Fehler: 403")
    antwort.update(status=200, schweigen=True)
    r = await system_logs.neustart_aufrufen()
    assert (r["erfolg"], r["abgelehnt"]) == (False, False) and r["message"].startswith("ReadTimeout"), r
    assert len(ueber_socket) == 3 and ueber_tcp == []                    # Gegenprobe: Zeitablauf nach dem Absenden ⇒ kein TCP
    assert "Rückfall auf TCP" not in caplog.text
    # Verbindungsaufbau zum Socket scheitert (kein Socket, verweigert, keine Berechtigung bzw. Zeitablauf beim Verbinden) ⇒ TCP.
    antwort["schweigen"] = False
    for fehler in (httpx.ConnectError, httpx.ConnectTimeout):
        antwort["verbindung"] = fehler
        caplog.clear()
        r = await system_logs.neustart_aufrufen()
        assert r == {"erfolg": True, "abgelehnt": False, "message": "Add-on wird neu gestartet..."}, fehler
        assert f"Socket {sock} nicht erreichbar ({fehler.__name__}) — Rückfall auf TCP" in caplog.text
    assert len(ueber_socket) == 5 and len(ueber_tcp) == 2
    assert all(q.headers.get("authorization") == "Bearer TOKEN-X" for q in ueber_tcp)
    ueber_tcp.clear()
    antwort["verbindung"] = None
    # Socket fehlt bzw. älterer Supervisor ohne Variable ⇒ TCP mit Token; die Route antwortet wie bisher.
    caplog.clear()
    monkeypatch.setenv("SUPERVISOR_SOCKET", str(tmp_path / "fehlt.sock"))
    assert await system_logs.restart_addon() == {"erfolg": True, "message": "Add-on wird neu gestartet..."}
    assert "über TCP (Socket" in caplog.text
    monkeypatch.delenv("SUPERVISOR_SOCKET")
    assert (await system_logs.neustart_aufrufen())["erfolg"] and len(ueber_socket) == 5
    assert [(str(q.url), q.headers.get("authorization")) for q in ueber_tcp] == [("http://supervisor/addons/self/restart", "Bearer TOKEN-X")] * 2
    # Z-A1 (Lab rc66 9.12.2026): die Route des Knopfs wartet nur die kurze Frist. Supervisor schweigt (antwortet erst nach dem
    # Neustart) ⇒ nach der Frist «erfolg: True», der Aufruf läuft weiter; lehnt er erkennbar ab ⇒ «erfolg: False» wie bisher.
    # Gegenprobe: am Stand vor Z-A1 wartete die Route auf den Aufruf selbst und kam beim Schweigen nicht vor der Frist zurück.
    import asyncio
    import time

    monkeypatch.setattr(system_logs, "NEUSTART_ROUTE_FRIST_S", 0.2)
    halt = asyncio.Event()

    async def _schweigt():
        await halt.wait()
        return {"erfolg": False, "abgelehnt": True, "message": "Supervisor-Fehler: 500"}

    monkeypatch.setattr(system_logs, "neustart_aufrufen", _schweigt)
    t0 = time.monotonic()
    assert await asyncio.wait_for(system_logs.restart_addon(), 5) == {"erfolg": True, "message": "Add-on wird neu gestartet..."}
    assert time.monotonic() - t0 < 1.5 and len(system_logs._NEUSTART_ROUTE_LAEUFT) == 1     # der Aufruf läuft weiter
    caplog.clear()
    halt.set()                                                     # spät abgelehnt ⇒ nur eine Protokollzeile
    await asyncio.gather(*system_logs._NEUSTART_ROUTE_LAEUFT)
    await asyncio.sleep(0)
    assert not system_logs._NEUSTART_ROUTE_LAEUFT and "nach der Antwort an die Oberfläche abgelehnt" in caplog.text

    async def _lehnt_ab():
        return {"erfolg": False, "abgelehnt": True, "message": "Supervisor-Fehler: 403"}

    monkeypatch.setattr(system_logs, "neustart_aufrufen", _lehnt_ab)
    assert await system_logs.restart_addon() == {"erfolg": False, "message": "Supervisor-Fehler: 403"}


async def test_waechter_altbackup_format1(tmp_path, monkeypatch, caplog):
    from backend.tests.test_vollbackup_pruefen import _ohne_spalte, _tabelle_umbau, _umbau

    backup = (DATEN_FORMAT1 / "backup.zip").read_bytes()
    quelle = _quelle_aus_sql(tmp_path / "quelle.db")
    caplog.set_level("ERROR")
    unterschiede = await _probe(tmp_path, "format1", quelle, backup, monkeypatch)
    assert unterschiede == {}, json.dumps(unterschiede, indent=1, ensure_ascii=False, default=str)[:3000]
    # Jede Daten-Migration der Probe läuft durch — auf beiden Seiten (Nachmessung S3 Nr. 10).
    assert not [r.getMessage() for r in caplog.records if "Daten-Migration" in r.getMessage()], caplog.text[:2000]

    # Gegenprobe: eine Spalte, deren Wert nur die Leiter setzt (``anlagen.prognose_quelle`` aus ``prognose_basis``,
    # ``core/database.py::_migrate_anlagen_spalten``), fehlt Quelle und Backup — ohne Eintrag in ``ALTBACKUP_VORGABE`` rot.
    alt = tmp_path / "alt-quelle.db"
    shutil.copy(quelle, alt)
    con = sqlite3.connect(alt)
    con.executescript("UPDATE anlagen SET prognose_basis = 'solcast'; ALTER TABLE anlagen DROP COLUMN prognose_quelle;")
    con.close()

    def _solcast(sp, ze):
        i = sp.index("prognose_basis")
        return sp, [z[:i] + ["solcast"] + z[i + 1:] for z in ze]

    def _beides(roh: bytes) -> bytes:
        return _ohne_spalte("prognose_quelle")(_tabelle_umbau(_solcast)(roh))

    alt_backup = _umbau(backup, ersetze={"tabellen/anlagen.json": _beides})
    rot = await _probe(tmp_path, "ohne-eintrag", alt, alt_backup, monkeypatch)
    assert set(rot) == {"anlagen"} and {s for d in rot["anlagen"]["zeilen"].values() for s in d} == {"prognose_quelle"}, rot
    monkeypatch.setitem(buehne.ALTBACKUP_VORGABE, ("anlagen", "prognose_quelle"), "solcast")
    assert await _probe(tmp_path, "mit-eintrag", alt, alt_backup, monkeypatch) == {}
