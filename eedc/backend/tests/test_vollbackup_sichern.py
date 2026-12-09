"""Vollbackup S1 — Sichern (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §5 S1) auf der Welt ``welt_voll_datei.voll_backup_welt``.

Ein Test, eine Welt (Testkosten-Regel 2 und 3): **Rundreise** «alle Anlagen» und «eine Anlage» — Backup → frisches Schema
(``create_all`` + ``MIGRATIONS_DDL``) → je Tabelle Zeilen nach **Wert und Typ** gleich der Quelle, die Zugangs-Orte von Hand (nicht
aus dem Register) **mitgenommen** (Entscheid Gernot 7.12.2026: das Vollbackup enthält die Zugangsdaten); ``settings``; Foto, Infothek-Anhänge und Sicherungen als Bytes; Kopf (Format, Anlagen mit
``created_at``, Zeitzone, Migrationsnamen des Codes, Prüfsummen, ``zugang_entfernt`` leer, ``teile``), ``inhalt.json`` zuletzt; die
Route mit Marke und dem Hinweis, keine Antwort und keine Log-Zeile mit einem Zugangswert; bei gesetzter PIN ist «bereitstellen» gesperrt
(``core/sperre.py::LESEND_GESPERRT``, seit S6 auch das Bereitstellen einer Sicherung); seit S6 hängt der Router immer in der App. Danach die **Sprengsätze** auf derselben Welt: neuer
JSON-Schlüssel ``secret_x`` ⇒ bleibt (keine Laufzeit-Regel mehr); Binärwert in einer Spalte ohne Datei-Klasse ⇒ keine Datei; eine
Tabelle ohne Filterspalte ⇒ keine Datei; ein geänderter Wert im Nachbau ⇒ der Vergleich wird rot. Nacharbeit nach der Nachmessung
(7.12.2026): Alt-Form ``cloud_import`` als ein Objekt (Nr. 9), ``korrektur_lauf:`` ohne lesbare Anlage im Kopf statt still weg
(Nr. 12), «²» ⇒ 422 (Nr. 10), Aufräumen beim Start auch im Namensraum «vollbackup» (Nr. 4), BLOBs nicht in der Zeilenabfrage und
eine Lese-Transaktion (Nr. 3, Abfrage-Spur).

Schwesterdateien: test_diagnose_paket_register.py (W-7 Profil Backup), test_diagnose_paket_auszug.py (Welt, Rundreise des
Diagnose-Pakets), test_diagnose_paket.py (Ablage).
"""
from __future__ import annotations

import functools
import hashlib
import io
import json
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine

from backend.core.database import Base
from backend.services.diagnose_paket import ablage as diagnose_ablage
from backend.services.diagnose_paket import register as reg
from backend.services.vollbackup import ablage, sichern
from backend.tests.welt_voll_datei import (  # noqa: F401 — Fixture voll_backup_welt
    FOTO, GEHEIM, PDF, SPRENG, VORSCHAU, BackupWelt, voll_backup_welt,
)

JETZT = datetime(2026, 12, 7, 9, 30)
#: Geheimnisse der Welt an den Zugangs-Orten — in der Datei, in keiner Antwort und keiner Log-Zeile.
GEHEIMNISSE = (GEHEIM, f"{SPRENG}-pw", f"{SPRENG}-ci", f"{SPRENG}-key", f"u:{SPRENG}@wallbox")
#: Ketten der Welt je Anlage a (``welt_voll_datei.EIGENE_ID``) — der Filter «eine Anlage» von Hand.
ELTERN = {"investitionen", "kanal", "strompreise", "pvgis_prognosen", "infothek_eintraege"}


def _backup(welt: BackupWelt, umfang) -> tuple[bytes, dict]:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as zf:
        inhalt = sichern.schreibe_backup(zf, str(welt.pfad), umfang, daten_verz=welt.daten_verz, jetzt=JETZT)
    return puffer.getvalue(), inhalt


def _typ(v) -> str:
    return type(v).__name__


def _schl(z) -> tuple:
    return tuple((_typ(v), repr(v)) for v in z)


def _quelle(q: sqlite3.Connection, t: str, spalten: list[str], umfang) -> list:
    sel = f'SELECT {", ".join(chr(34) + s + chr(34) for s in spalten)} FROM "{t}"'
    if umfang is None or t == "migrations":
        return q.execute(sel).fetchall()
    tab = reg.backup_register()[t]
    if t == "anlagen":
        return q.execute(sel + " WHERE id = ?", (umfang,)).fetchall()
    if tab.filterart == "anlage":
        return q.execute(sel + " WHERE anlage_id = ?", (umfang,)).fetchall()
    if tab.filterart == "anlage_oder_null":
        return q.execute(sel + " WHERE anlage_id = ? OR anlage_id IS NULL", (umfang,)).fetchall()
    if tab.eltern in ELTERN:
        ids = [r[0] for r in q.execute(f'SELECT id FROM "{tab.eltern}" WHERE anlage_id = ?', (umfang,))]
        return q.execute(sel + f' WHERE "{tab.filterspalte}" IN ({", ".join("?" * len(ids))})', ids).fetchall()
    geraete = {r[0] for r in q.execute("SELECT id FROM investitionen WHERE anlage_id = ?", (umfang,))}
    i = spalten.index("row_pk_json")
    return [r for r in q.execute(sel).fetchall() if (lambda pk: isinstance(pk, dict) and (
        pk.get("anlage_id") == umfang or pk.get("investition_id") in geraete))(json.loads(r[i]))]


def _nachbau(daten: bytes, ziel: Path) -> sqlite3.Connection:
    """Backup → frisches Schema; BLOB-Zellen aus ihren Mitgliedern, ``settings`` aus ``einstellungen.json``."""
    eng = create_engine(f"sqlite:///{ziel}")
    Base.metadata.create_all(eng)
    eng.dispose()
    nb = sqlite3.connect(ziel)
    nb.execute(reg.MIGRATIONS_DDL)
    with zipfile.ZipFile(io.BytesIO(daten)) as zf:
        namen = set(zf.namelist())
        for n in sorted(namen):
            if not n.startswith("tabellen/"):
                continue
            t, m = n[len("tabellen/"):-len(".json")], json.loads(zf.read(n))
            zeilen = [[zf.read(v) if isinstance(v, str) and v.startswith(f"dateien/{t}/") and v in namen else v for v in z]
                      for z in m["zeilen"]]
            nb.executemany(f'INSERT INTO "{t}" ({", ".join(chr(34) + s + chr(34) for s in m["spalten"])}) '
                           f'VALUES ({", ".join("?" * len(m["spalten"]))})', zeilen)
        e = json.loads(zf.read("einstellungen.json"))["einstellungen"]
        nb.executemany("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                       [(z["key"], z["value"], z["updated_at"]) for z in e])
    nb.commit()
    return nb


def _vergleich(welt: BackupWelt, nb: sqlite3.Connection, umfang) -> list[str]:
    """Je Tabelle: Quelle (gefiltert, mit Zugang) = Nachbau nach Wert und Typ."""
    q = sqlite3.connect(welt.pfad)
    fehler = []
    for t, tab in sorted(reg.backup_register().items()):
        spalten = list(tab.spalten)
        erwartet = _quelle(q, t, spalten, umfang)
        ist = nb.execute(f'SELECT {", ".join(chr(34) + s + chr(34) for s in spalten)} FROM "{t}"').fetchall()
        if sorted(map(_schl, erwartet)) != sorted(map(_schl, ist)):
            fehler.append(f"{t}: {len(erwartet)} Quelle ≠ {len(ist)} Nachbau")
    q.close()
    return fehler


def _settings(nb: sqlite3.Connection) -> dict:
    return {k: json.loads(v) for k, v in nb.execute("SELECT key, value FROM settings")}


def _alle_bytes(daten: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(daten)) as zf:
        return b"".join(zf.read(n) for n in zf.namelist())


def _pruefe_kopf(daten: bytes, inhalt: dict) -> None:
    with zipfile.ZipFile(io.BytesIO(daten)) as zf:
        namen = zf.namelist()
        assert namen[-1] == "inhalt.json" and json.loads(zf.read("inhalt.json")) == inhalt
        for t, s in inhalt["tabellen"].items():
            assert hashlib.sha256(zf.read(f"tabellen/{t}.json")).hexdigest() == s["sha256"], t
        assert hashlib.sha256(zf.read("einstellungen.json")).hexdigest() == inhalt["einstellungen"]["sha256"]
        for n, d in inhalt["dateien"].items():
            assert hashlib.sha256(zf.read(n)).hexdigest() == d["sha256"] and len(zf.read(n)) == d["bytes"], n
    assert (inhalt["format"], inhalt["format_version"], inhalt["profil"]) == ("eedc-backup", 1, "backup")
    assert inhalt["vollstaendig"] is True and inhalt["tabellen_ohne_quelle"] == []
    assert set(inhalt["zeitzone"]) == {"iana", "quelle", "kuerzel", "utc_offset"}
    # Migrationsnamen des Codes ∩ Tabelle: der unbekannte Altname `n780_x` steht nicht im Kopf.
    assert inhalt["migrationen"] == ["etappe_3c_p2_counter_hourly_backward"]
    assert len(sichern.migrationsnamen_des_codes()) >= 17
    assert inhalt["einstellungen_unbekannt"] == ["unbekannt_x"]
    assert inhalt["teile"]["tabellen"]["mqtt_gateway_mappings"] == ["E", "M"]
    assert all(a["created_at"] for a in inhalt["anlagen"])


async def test_rundreise_eine_und_alle_sprengsaetze(voll_backup_welt, tmp_path, monkeypatch, caplog):
    welt = voll_backup_welt
    # ── «alle Anlagen»: jede Tabelle ganz ──
    daten, inhalt = _backup(welt, None)
    _pruefe_kopf(daten, inhalt)
    nb = _nachbau(daten, tmp_path / "alle.db")
    assert _vergleich(welt, nb, None) == []
    roh = _alle_bytes(daten)
    assert [g for g in GEHEIMNISSE if g.encode() not in roh] == [] and f"{GEHEIM}-sperre".encode() not in roh
    for bleibt in (b"ausstehend-1", b"K-2-4711", f"{SPRENG}-kd".encode(), f"{SPRENG}-hash".encode(), b"ticketsystem_url"):
        assert bleibt in roh, bleibt                   # GE-8/GF-10: Kennungen, Kundennummern, Infothek vollständig
    s = _settings(nb)
    assert set(s) == {"mqtt_inbound", "mqtt_export", "custom_import_templates", "community_nachsende_lauf",
                      "wetter_altbestand_nachzug", "mqtt_export_reste", "korrektur_lauf:lauf-a1", "korrektur_lauf:lauf-a2",
                      "gehaltene_tage:1", "gehaltene_tage:2", "ha_remote", "einstellungen_pin"}   # nie: sperre_secret
    assert s["mqtt_inbound"]["password"] == f"{GEHEIM}-mqtt" and s["ha_remote"]["token"] == f"{GEHEIM}-ha"
    assert inhalt["zugang_entfernt"] == []
    assert nb.execute("SELECT daten, thumbnail FROM anlage_foto WHERE anlage_id = 1").fetchone() == (FOTO, VORSCHAU)
    assert nb.execute("SELECT daten, thumbnail FROM infothek_dateien WHERE id = 101").fetchone() == (PDF, None)
    assert nb.execute("SELECT typeof(daten) FROM infothek_dateien WHERE id = 100").fetchone() == ("text",)
    assert sorted(n for n in inhalt["dateien"] if "sicherung" in n) == [
        "dateien/sicherung-sensoruebernahme/1-basis_netzbezug-lauf-a1.zip", "dateien/sicherung-sensoruebernahme/2-tage-0123456789.zip"]
    assert inhalt["sicherungen_ausgelassen"] == [{"name": "1-fremd-x.zip", "grund": "info_passt_nicht"},
                                                 {"name": "3-waise-x.zip", "grund": "anlage_fehlt"},
                                                 {"name": "kaputt.zip", "grund": "name"}]
    assert [a["id"] for a in inhalt["anlagen"]] == [1, 2] and inhalt["umfang"] == "alle"
    # Sprengsatz des Vergleichs: ein geänderter Wert im Nachbau ⇒ rot.
    nb.execute("UPDATE kanal_nachfuellung SET ergebnis = '{}' WHERE kanal_id = 21")
    assert _vergleich(welt, nb, None) == ["kanal_nachfuellung: 2 Quelle ≠ 2 Nachbau"]
    nb.close()

    # ── «eine Anlage» (1): nur ihre Zeilen, ihre Einstellungen, ihre Sicherungen ──
    daten, inhalt = _backup(welt, 1)
    _pruefe_kopf(daten, inhalt)
    nb = _nachbau(daten, tmp_path / "eine.db")
    assert _vergleich(welt, nb, 1) == []
    roh = _alle_bytes(daten)
    assert [g for g in GEHEIMNISSE if g.encode() not in roh] == []
    assert b"Haus 2" not in roh and b"K-2-4711" not in roh and b"K-1-4711" in roh
    assert set(_settings(nb)) == {"mqtt_inbound", "mqtt_export", "custom_import_templates", "community_nachsende_lauf",
                                  "wetter_altbestand_nachzug", "mqtt_export_reste", "korrektur_lauf:lauf-a1", "gehaltene_tage:1",
                                  "ha_remote", "einstellungen_pin"}
    assert inhalt["ohne_anlagenbezug"] == {"data_provenance_log": 1}
    assert [n for n in inhalt["dateien"] if "sicherung" in n] == [
        "dateien/sicherung-sensoruebernahme/1-basis_netzbezug-lauf-a1.zip"]
    assert inhalt["sicherungen_ausgelassen"] == [{"name": "1-fremd-x.zip", "grund": "info_passt_nicht"},
                                                 {"name": "kaputt.zip", "grund": "name"}]
    assert inhalt["zugang_entfernt"] == []
    assert inhalt["einstellungen_ohne_anlage"] == {"zahl": 0, "schluessel": []}
    nb.close()

    # ── Route mit Marke (Ablage im Namensraum «vollbackup»); seit S6 hängt der Router immer in der App (Schalter B-8 entfallen) ──
    from backend.api.routes import vollbackup as route
    from backend.main import app

    assert {r.path for r in app.routes if r.path.startswith("/api/vollbackup")} >= {
        "/api/vollbackup/bereitstellen", "/api/vollbackup/herunterladen", "/api/vollbackup/sicherung/bereitstellen",
        "/api/vollbackup/pruefen", "/api/vollbackup/bestaetigen", "/api/vollbackup/ergebnis"}
    monkeypatch.setattr(diagnose_ablage, "VERZEICHNIS", tmp_path / "ablage")
    monkeypatch.setattr(diagnose_ablage, "_RAEUME", {})
    monkeypatch.setattr(sichern, "bereitstellen", functools.partial(sichern.bereitstellen, db_pfad=str(welt.pfad),
                                                                     daten_verz=welt.daten_verz, jetzt=JETZT))
    caplog.set_level("DEBUG")
    felder = await route.vollbackup_bereitstellen("1")
    assert felder["dateiname"] == "eedc_backup_Haus-1-S-d_2026-12-07.zip" and felder["anlagen"] == [1]
    assert felder["hinweis"] == sichern.HINWEIS_ZUGANG and "Kennwörter" in felder["hinweis"]
    assert not [g for g in GEHEIMNISSE if g in json.dumps(felder) or g in caplog.text]      # keine Antwort, keine Log-Zeile
    assert await route.vollbackup_herunterladen("1", marke=felder["marke"], pruefen=True) == {"ausgeliefert": 0}
    antwort = await route.vollbackup_herunterladen("1", marke=felder["marke"], pruefen=False)
    assert Path(antwort.path).read_bytes()[:2] == b"PK" and Path(antwort.path).parent == tmp_path / "ablage" / "vollbackup"
    alle = await route.vollbackup_bereitstellen("alle")
    assert alle["dateiname"] == "eedc_backup_alle_2026-12-07.zip" and ablage.eintrag(1) is not None
    for aufruf, code in ((route.vollbackup_herunterladen("1", marke="falsch", pruefen=True), 404),
                         (route.vollbackup_herunterladen("alle", marke=felder["marke"], pruefen=True), 404),
                         (route.vollbackup_bereitstellen("99"), 404), (route.vollbackup_bereitstellen("x"), 422),
                         (route.vollbackup_bereitstellen("²"), 422)):
        with pytest.raises(HTTPException) as fehler:
            await aufruf
        assert fehler.value.status_code == code

    # ── Einstellungs-Sperre: mit gesetzter PIN ist «bereitstellen» gesperrt, ohne PIN nicht; «herunterladen» braucht die Marke ──
    await _sperre_probe(monkeypatch)

    # ── Sprengsätze auf derselben Welt ──
    q = sqlite3.connect(welt.pfad)
    q.execute("UPDATE anlagen SET connector_config = json_set(connector_config, '$.geraet', json(?)) WHERE id = 1",
              (json.dumps({"secret_x": "GEHEIM-X", "modell": "M1"}),))
    q.execute("UPDATE infothek_eintraege SET parameter = json_set(parameter, '$.api_token', '') WHERE id = 101")
    # Alt-Form: `cloud_import` als ein Objekt (bis v4.0.11) — der Register-Ort `cloud_import.credentials` greift (Art «register»).
    q.execute("UPDATE anlagen SET connector_config = json_set(connector_config, '$.cloud_import', json(?)) WHERE id = 1",
              (json.dumps({"provider_id": "alt", "credentials": {"user": "u", "kennung": "GEHEIM-ALT"}}),))
    q.execute("INSERT INTO settings (key, value, updated_at) VALUES ('korrektur_lauf:ohne-anlage', '{\"status\": \"offen\"}', "
              "'2026-12-07 09:00:00')")
    q.commit()
    befehle: list[str] = []
    echt = sichern.auszug.verbinde

    def _verbinde(pfad):
        con = echt(pfad)
        con.set_trace_callback(befehle.append)
        return con

    monkeypatch.setattr(sichern.auszug, "verbinde", _verbinde)
    daten, inhalt = _backup(welt, 1)
    monkeypatch.setattr(sichern.auszug, "verbinde", echt)
    roh = _alle_bytes(daten)
    # Keine Laufzeit-Regel mehr (Entscheid Gernot 7.12.2026): unbekannte Schlüssel und die Alt-Form gehen mit, wie gespeichert.
    assert b"GEHEIM-X" in roh and b"api_token" in roh and b"M1" in roh and b"GEHEIM-ALT" in roh
    assert inhalt["zugang_entfernt"] == []
    assert inhalt["einstellungen_ohne_anlage"] == {"zahl": 1, "schluessel": ["korrektur_lauf:ohne-anlage"]}
    with zipfile.ZipFile(io.BytesIO(_backup(welt, None)[0])) as zf:             # «alle» trägt ihn
        assert "korrektur_lauf:ohne-anlage" in {z["key"] for z in json.loads(zf.read("einstellungen.json"))["einstellungen"]}
    # Eine Lese-Transaktion; die BLOB-Spalten kommen nicht in der Zeilenabfrage, nur ihr Zeichen (Bytes über `blobopen`).
    kern = [b.split()[0].upper() for b in befehle]
    assert kern[0] == "BEGIN" and kern[-1] == "COMMIT" and kern.count("BEGIN") == 1
    assert not {"INSERT", "UPDATE", "DELETE"} & set(kern)
    blob_abfragen = [b for b in befehle if 'FROM "infothek_dateien"' in b or 'FROM "anlage_foto"' in b]
    assert blob_abfragen and all("typeof(\"daten\")" in b and "typeof(\"thumbnail\")" in b for b in blob_abfragen)
    q.execute("UPDATE kanal SET einheit = X'00' WHERE id = 21")
    q.commit()
    with pytest.raises(sichern.SicherungFehlgeschlagen, match="kanal.einheit: Binärwert"):
        _backup(welt, 1)
    q.execute("UPDATE kanal SET einheit = 'kWh' WHERE id = 21")
    q.execute("ALTER TABLE tages_energie_profil RENAME COLUMN anlage_id TO anlage_x")
    q.commit()
    q.close()
    vorher = sorted(p.name for p in (tmp_path / "ablage" / "vollbackup").iterdir())
    with pytest.raises(HTTPException) as fehler:
        await route.vollbackup_bereitstellen("1")
    assert fehler.value.status_code == 500 and "tages_energie_profil" in fehler.value.detail
    assert sorted(p.name for p in (tmp_path / "ablage" / "vollbackup").iterdir()) == vorher     # keine (Teil-)Datei
    assert ablage.gueltig(1, felder["marke"]) is not None                                      # die vorige bleibt gültig
    # Aufräumen beim Start (main.py, auch ohne Schalter): Namensraum «vollbackup» leer, die Diagnose-Ablage bleibt.
    import inspect

    import backend.main as hauptmodul

    assert "raeume_vollbackup_ablage()" in inspect.getsource(hauptmodul.lifespan)
    (tmp_path / "ablage" / "diagnose-rest.zip").write_bytes(b"x")
    ablage.raeume_beim_start(str(welt.pfad))
    assert list((tmp_path / "ablage" / "vollbackup").iterdir()) == [] and ablage.eintrag(1) is None
    assert ablage.gueltig(1, felder["marke"]) is None and (tmp_path / "ablage" / "diagnose-rest.zip").exists()


async def _sperre_probe(monkeypatch) -> None:
    """``core/sperre.py::LESEND_GESPERRT`` über die echte Middleware (ohne Datenbank — die Sperre greift vor dem Routing): PIN gesetzt und nicht entsperrt ⇒ 423 für ``bereitstellen``; ohne PIN fragt niemand; andere GET frei."""
    import contextlib

    import httpx

    import backend.core.database as db_modul
    from backend.core import sperre as sperre_core
    from backend.main import app

    @contextlib.asynccontextmanager
    async def _keine_sitzung():
        yield None

    gesetzt = {"pin": True}

    async def _ist_gesetzt(_db):
        return gesetzt["pin"]

    async def _ungueltig(_db, _nachweis):
        return False

    async def _ruf(pfad: str) -> int:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            return (await c.get(pfad)).status_code

    async def _bereit(*_a, **_k):                       # seit S6 hängt der Router: ohne Sperre liefe die Route sonst wirklich
        return {"stub": True}

    with monkeypatch.context() as m:
        m.setattr(sichern, "bereitstellen", _bereit)
        m.setattr(db_modul, "async_session_maker", _keine_sitzung)
        m.setattr(sperre_core, "ist_gesetzt", _ist_gesetzt)
        m.setattr(sperre_core, "nachweis_gueltig", _ungueltig)
        assert sperre_core.LESEND_GESPERRT == {"/api/vollbackup/bereitstellen", "/api/vollbackup/sicherung/bereitstellen"}
        assert await _ruf("/api/vollbackup/bereitstellen?anlage=1") == 423
        assert await _ruf("/api/vollbackup/sicherung/bereitstellen?name=1-20261208-213620.zip") == 423
        assert await _ruf("/api/vollbackup/herunterladen?anlage=1&marke=x") != 423
        assert await _ruf("/api/health") == 200
        gesetzt["pin"] = False
        assert await _ruf("/api/vollbackup/bereitstellen?anlage=1") == 200
