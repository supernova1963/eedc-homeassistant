"""Vollbackup S2 — Prüfen und Vorschau (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §5 S2) auf der Welt
``welt_voll_datei.voll_backup_welt`` mit dem Recorder-Helfer ``ha_lts_helfer`` (keine neue Testwelt).

Die Welt bekommt im Test drei Felder mit Quelle (Anlage 1: Netzbezug aus Home Assistant, Einspeisung aus MQTT, dazu ihr
Geräte-Connector; Anlage 2: PV aus Home Assistant, ohne Connector); daraus entstehen die Backups «eine 1», «eine 2», «alle». Je
Test eine Welt, die Gegenproben laufen im selben Test:

* ``test_datei_pruefung`` — Kopf (Format neuer, Diagnose-Paket, abgeschnitten, unbekannter Migrationsname ⇒ Ablehnung; älterer
  Kopf mit fehlenden Spalten ⇒ angenommen nach der Altbackup-Regel: DDL des Ziels · Modell-Vorgabe · NULL · sonst Ablehnung),
  Mitglieder außerhalb des Musters übersprungen, Prüfsumme, Zeitzone (London gegen Berlin abgelehnt, Wien angenommen; Gegenprobe:
  Prüfung aus ⇒ die Londoner Datei käme durch), Platz (zu wenig ⇒ Ablehnung, kein Ordner).
* ``test_vorschau_lagen_und_listen`` — Lagen (leer, ersetzen bei weiteren, einzige ersetzen, andere Anlage mit derselben Nummer —
  Gegenprobe «nur die Nummer» ⇒ wäre «ersetzen» —, neue Anlage bei weiteren mit Kollision je Tabellenart, «alle» in belegte
  ⇒ Ablehnung), die drei Listen «ersetzen», Zugänge (aus dem Vollbackup bzw. der Installation, nie ein Wert; Connector ohne Passwort genannt;
  Entscheid Gernot 7.12.2026), Verweise ohne Ziel aus der Bühne genommen, G-1 in drei Lagen und
  ohne Verbindung, G-6 je Feld mit Nachfrage-Pflicht (HA allein: nein; MQTT daneben: ja; Connector: ja; jünger als 24 h: nein),
  Monate ohne Monatszeile, offene Korrektur-Läufe und verwaiste Einträge; **Abdruck der Ziel-Datenbank und der Bühne vorher =
  nachher**; Route mit Upload in Stücken.

Schwesterdateien: test_vollbackup_sichern.py (Format, Welt), test_diagnose_paket_ha_abgleich.py (der lesende Abgleich).
"""
from __future__ import annotations

import functools
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import stat
import time
import warnings
import zipfile
import zlib
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine

from backend.core.database import Base
from backend.services.diagnose_paket import register as reg
from backend.services.vollbackup import buehne, pruefen, sichern, vorschau
from backend.tests import ha_lts_helfer as lts
from backend.tests.welt_voll_datei import GEHEIM, SPRENG, BackupWelt, voll_backup_welt  # noqa: F401 — Fixture

#: Zeilen der Datei «eine 1» der Welt mit Verweis ohne Ziel (gemessen 7.12.2026; Grenzfall-Zeilen der Diagnose-Welt).
FK_WELT_EINE1 = {"infothek_eintraege": 1}
BERLIN = {"iana": "Europe/Berlin", "quelle": "TZ", "kuerzel": "CET", "utc_offset": "+01:00"}
#: Erste gesicherte Stunde (lokal, Winterzeit — kein Zeitumstellungs-Tag); gesichert wird drei Stunden später.
T0 = datetime(2026, 11, 10, 0, 0)
GESICHERT = datetime(2026, 11, 10, 3, 0)
JETZT = datetime(2026, 12, 7, 9, 30)


def _ts(dt: datetime) -> int:
    return int(time.mktime(dt.timetuple()))


def _felder_in_die_welt(welt: BackupWelt) -> None:
    """Anlage 1: Netzbezug aus HA (Kanal 21), Einspeisung aus MQTT (Kanal 23), Connector der Welt; Anlage 2: PV aus HA (Kanal 22),
    ohne Connector. Dazu ein offener Korrektur-Lauf der Anlage 1 und ein verwaister einer gelöschten Anlage 9."""
    con = sqlite3.connect(welt.pfad)
    t0 = _ts(T0)
    con.execute("DELETE FROM kanal_statistik")
    con.execute("DELETE FROM kanal_quelle")
    for kid, aid, key, sid, familie in ((21, 1, "basis:netzbezug", "sensor.netz", "spiegel"), (22, 2, "basis:pv", "sensor.pv2", "spiegel"),
                                        (23, 1, "basis:einspeisung", "einspeisung_kwh", "mitschrift")):
        con.execute("INSERT OR REPLACE INTO kanal (id, anlage_id, key, einheit, art, aufbaubar_ab) VALUES (?, ?, ?, 'kWh', 'sum', NULL)",
                    (kid, aid, key))
        con.execute("INSERT INTO kanal_quelle (kanal_id, gueltig_ab, familie, statistic_id, offset) VALUES (?, ?, ?, ?, 0)",
                    (kid, t0, familie, sid))
        con.executemany("INSERT INTO kanal_statistik (kanal_id, start_ts, sum, state, familie) VALUES (?, ?, ?, ?, ?)",
                        [(kid, t0 + 3600 * i, float(i + 1), 5001.0 + i, familie) for i in range(3)])
    # Anlage 2: eine frühere Quelle «sensor.pv_alt» bis T0 (das HA der Attrappe kennt sie nicht mehr — betrifft das Feld nicht).
    con.execute("INSERT INTO kanal_quelle (kanal_id, gueltig_ab, familie, statistic_id, offset) VALUES (22, ?, 'spiegel', 'sensor.pv_alt', 0)",
                (t0 - 7200,))
    con.executemany("INSERT INTO kanal_statistik (kanal_id, start_ts, sum, state, familie) VALUES (22, ?, ?, ?, 'spiegel')",
                    [(t0 - 7200, 1.0, 1.0), (t0 - 3600, 2.0, 2.0)])
    # Kanal 23: eine spätere, verworfene Spiegel-Quelle — die Quelle des Felds bleibt die jüngste NICHT verworfene (MQTT).
    con.execute("INSERT INTO kanal_quelle (kanal_id, gueltig_ab, familie, statistic_id, offset, verworfen_ts) "
                "VALUES (23, ?, 'spiegel', 'sensor.verworfen', 0, ?)", (t0 + 3600, t0 + 7200))
    con.execute("UPDATE anlagen SET connector_config = NULL WHERE id = 2")
    con.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, '2026-11-10 02:00:00')",
                ("korrektur_lauf:offen-1", json.dumps({"anlage_id": 1, "sensor_key": "basis:netzbezug", "status": "laeuft",
                                                       "tage": ["2026-11-09", "2026-11-08"], "erledigt": 1})))
    con.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, '2026-11-10 02:00:00')",
                ("korrektur_lauf:waise-9", json.dumps({"anlage_id": 9, "sensor_key": "basis:pv", "status": "fertig"})))
    con.commit()
    con.close()


def _recorder(lage: str):
    """Recorder-Attrappe (echter ``HAStatisticsService``): ``gleich`` führt die gesicherten Stunden und zwei danach, ``unbekannt``
    kennt keinen Sensor, ``neu_ab`` kennt die Sensoren mit einer Statistik erst ab dem 1.12.2026."""
    svc = lts.mach_service(thread_sicher=True)
    if lage == "unbekannt":
        return svc
    for sid in ("sensor.netz", "sensor.pv2"):
        mid = lts.sensor(svc, sid, "kWh")
        stunden = range(5) if lage == "gleich" else ()
        for i in stunden:
            lts.zeile(svc, mid, datetime.fromtimestamp(_ts(T0) + 3600 * i), state=5001.0 + i, sum_wert=float(i + 1))
        if lage == "neu_ab":
            lts.zeile(svc, mid, datetime(2026, 12, 1, 0, 0), state=1.0, sum_wert=0.0)
    return svc


class _HaWeg:
    is_available = False


def _backup(welt: BackupWelt, umfang, *, kopf=None) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as zf:
        sichern.schreibe_backup(zf, str(welt.pfad), umfang, daten_verz=welt.daten_verz, jetzt=GESICHERT)
    daten = puffer.getvalue()
    return _umbau(daten, kopf=lambda k: k.update(zeitzone=BERLIN, **(kopf or {})))


def _tabelle_umbau(fn):
    """Ein Tabellen-Mitglied umschreiben: ``fn(spalten, zeilen) -> (spalten, zeilen)``; Format wie ``sichern._tabelle``."""
    def umbau(roh: bytes) -> bytes:
        m = json.loads(roh)
        sp, ze = fn(m["spalten"], m["zeilen"])
        kopf = '{"spalten":' + json.dumps(sp, ensure_ascii=False, separators=(",", ":")) + ',"zeilen":['
        rumpf = ",\n".join(json.dumps(z, ensure_ascii=False, separators=(",", ":")) for z in ze)
        return (kopf + ("\n" + rumpf if ze else "") + "\n]}").encode()
    return umbau


def _ohne_spalte(spalte: str):
    def fn(sp, ze):
        i = sp.index(spalte)
        return sp[:i] + sp[i + 1:], [z[:i] + z[i + 1:] for z in ze]
    return _tabelle_umbau(fn)


def _zelle_json(spalte: str, aenderung: dict):
    """In jeder Zeile die JSON-Zelle ``spalte`` um ``aenderung`` ergänzen."""
    def fn(sp, ze):
        i = sp.index(spalte)
        for z in ze:
            z[i] = json.dumps({**(json.loads(z[i]) if isinstance(z[i], str) and z[i] else {}), **aenderung})
        return sp, ze
    return _tabelle_umbau(fn)


def _einstellungen_dazu(*eintraege: dict):
    def umbau(roh: bytes) -> bytes:
        e = json.loads(roh)
        e["einstellungen"] += [{"updated_at": "2026-11-10 02:00:00", "bezug": "installation", "anlage_id": None, **x} for x in eintraege]
        return json.dumps(e).encode()
    return umbau


def _einstellungen_setzen(werte: dict):
    """Einträge von ``einstellungen.json`` ersetzen bzw. ergänzen (Schlüssel → Wert)."""
    def umbau(roh: bytes) -> bytes:
        e = json.loads(roh)
        e["einstellungen"] = [x for x in e["einstellungen"] if x["key"] not in werte] + [
            {"key": k, "value": json.dumps(v), "updated_at": "2026-11-10 02:00:00", "bezug": "installation", "anlage_id": None}
            for k, v in werte.items()]
        return json.dumps(e).encode()
    return umbau


def _umbau(daten: bytes, *, kopf=None, ersetze=None, dazu=(), vor=(), kopf_zuerst=False) -> bytes:
    """Ein Backup umschreiben: ``ersetze`` = {Mitglied: fn(roh)->roh} (Prüfsumme im Kopf nachgeführt), ``dazu``/``vor`` = Mitglieder
    (Name oder ``ZipInfo``) hinten/vorn, ``kopf`` ändert den Kopf, ``kopf_zuerst`` legt ``inhalt.json`` an den Anfang."""
    aus = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                # «Duplicate name» beim absichtlich doppelten Mitglied
        with zipfile.ZipFile(io.BytesIO(daten)) as zi, zipfile.ZipFile(aus, "w", zipfile.ZIP_DEFLATED) as zo:
            inhalt = json.loads(zi.read("inhalt.json"))
            teile = []
            for n in zi.namelist():
                if n == "inhalt.json":
                    continue
                roh = zi.read(n)
                if ersetze and n in ersetze:
                    roh = ersetze[n](roh)
                    ziel = inhalt["einstellungen"] if n == "einstellungen.json" else inhalt["tabellen"].get(n[9:-5])
                    ziel.update(sha256=hashlib.sha256(roh).hexdigest(), bytes=len(roh))
                teile.append((n, roh))
            if kopf:
                kopf(inhalt)
            kopf_roh = json.dumps(inhalt)
            for n, roh in [*vor, *([("inhalt.json", kopf_roh)] if kopf_zuerst else []), *teile, *dazu,
                           *([] if kopf_zuerst else [("inhalt.json", kopf_roh)])]:
                zo.writestr(n, roh)
    return aus.getvalue()


def _zlib_kaputt(daten: bytes, mitglied: str = "tabellen/anlagen.json") -> bytes:
    """Ein Byte in den gepackten Daten eines Mitglieds kippen, bis das Entpacken mit ``zlib.error`` scheitert (fest, ohne Zufall)."""
    with zipfile.ZipFile(io.BytesIO(daten)) as z:
        info = z.getinfo(mitglied)
    beginn = info.header_offset + 30 + len(info.filename.encode()) + len(info.extra)
    for pos in range(beginn + 2, beginn + info.compress_size):
        x = bytearray(daten)
        x[pos] ^= 0xFF
        try:
            with zipfile.ZipFile(io.BytesIO(bytes(x))) as z:
                z.read(mitglied)
        except zlib.error:
            return bytes(x)
        except Exception:  # noqa: BLE001 — eine andere Beschädigung: nächstes Byte
            continue
    raise AssertionError("keine Stelle mit zlib.error gefunden")


def _texte(obj) -> list[str]:
    """Jeder Text für Anwender (Feld ``text``) einer Antwort."""
    if isinstance(obj, dict):
        return [v for k, v in obj.items() if k == "text" and isinstance(v, str)] + [t for k, v in obj.items() if k != "technisch"
                                                                                        for t in _texte(v)]
    if isinstance(obj, list):
        return [t for v in obj for t in _texte(v)]
    return []


#: Was in einem Text für Anwender nicht stehen darf (Nacharbeit Nr. 14): Klammer-Plurale, «1» mit Mehrzahl, Wörter aus dem Code,
#: Bezeichnungen, die es in der Oberfläche so nicht gibt.
VERBOTEN = re.compile(r"\((n|e|en)\)|(?<!\d)1 (Tage|Stunden|Felder|Monaten|Einträge|Teile|Angaben)\b|basis:|inv:|tabellen/|\.json|"
                      r"IntegrityError|Schema|Stundenlauf|Muster|MQTT-Themen|Community-Teilen|Geräte-Oberfläche|Anlagen-Export")


def _sauber(texte: list[str]) -> list[str]:
    return [t for t in texte if VERBOTEN.search(t)]


def _leser(daten: bytes):
    puffer = io.BytesIO(daten)

    async def lesen(n: int) -> bytes:
        return puffer.read(n)

    return lesen


async def _hochladen(daten: bytes, ziel: Path, verz: Path, zeitzone=BERLIN) -> dict:
    return await buehne.hochladen_und_pruefen(_leser(daten), daten_verz=verz, ziel_db_pfad=str(ziel), groesse=len(daten),
                                              ziel_zeitzone=zeitzone, jetzt=JETZT)


def _md5(p: Path) -> str:
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _leeres_ziel(pfad: Path) -> Path:
    eng = create_engine(f"sqlite:///{pfad}")
    Base.metadata.create_all(eng)
    eng.dispose()
    con = sqlite3.connect(pfad)
    con.execute(reg.MIGRATIONS_DDL)
    con.commit()
    con.close()
    return pfad


def _codes(antwort: dict) -> list[str]:
    return [g["code"] for g in antwort["gruende"]]


async def test_datei_pruefung(voll_backup_welt, tmp_path, monkeypatch):
    welt = voll_backup_welt
    _felder_in_die_welt(welt)
    verz = tmp_path / "daten"
    daten = _backup(welt, 1)
    link = zipfile.ZipInfo("dateien/sicherung-sensoruebernahme/1-link.zip")
    link.external_attr = (stat.S_IFLNK | 0o777) << 16

    # ── Jede beschädigte oder fremde Datei ist eine Ablehnung im Klartext, nie eine Ausnahme (Nacharbeit Nr. 2, 4, 6, 10, 12) ──
    faelle = {
        "format_neuer": _umbau(daten, kopf=lambda k: k.update(format_version=2)),
        "diagnose_paket": _umbau(daten, kopf=lambda k: k.update(format="eedc-diagnose"), dazu=[("lage.json", b"{}")]),
        "kein_zip": daten[: len(daten) // 2],
        "json_backup_alt": json.dumps({"anlage": {"anlagenname": "Haus"}, "monatsdaten": []}).encode(),   # S6: entfallenes JSON-Backup
        "neuer_als_installation": _umbau(daten, kopf=lambda k: k["migrationen"].append("zukunft_x")),
        "unvollstaendig": _umbau(daten, kopf=lambda k: k.update(vollstaendig=False)),
        "kopf_nicht_zuletzt": _umbau(daten, kopf_zuerst=True),
        "pruefsumme": _umbau(daten, kopf=lambda k: k["tabellen"]["kanal"].update(sha256="0" * 64)),
        "zlib": _zlib_kaputt(daten),
        "zeilenzahl": _umbau(daten, kopf=lambda k: k["tabellen"]["kanal"].update(zeilen=k["tabellen"]["kanal"]["zeilen"] + 1)),
        "tabelle_ohne_kopf": _umbau(daten, kopf=lambda k: k["tabellen"].pop("kanal")),
        "doppelt": _umbau(daten, vor=[("tabellen/anlagen.json", b'{"spalten":["id"],"zeilen":[\n[9]\n]}')]),
        "verweis": _umbau(daten, dazu=[(link, b"/etc/passwd")]),
        "einstellung_ohne_zeit": _umbau(daten, ersetze={"einstellungen.json": _einstellungen_dazu(
            {"key": "custom_import_templates", "value": "{}", "updated_at": None})}),
        "zeile_zu_kurz": _umbau(daten, ersetze={"tabellen/anlagen.json": _tabelle_umbau(lambda sp, ze: (sp, [ze[0][:3]]))}),
        "objekt_in_zelle": _umbau(daten, ersetze={"tabellen/anlagen.json": _tabelle_umbau(
            lambda sp, ze: (sp, [[{"a": 1}, *ze[0][1:]]]))}),
        "muell_zeile": _umbau(daten, ersetze={"tabellen/kanal.json": lambda r: r.replace(b"\n]}", b"\n,muell\n]}")}),
        "einstellungen_kein_json": _umbau(daten, ersetze={"einstellungen.json": lambda r: b"kaputt"}),
        "einstellungen_liste": _umbau(daten, ersetze={"einstellungen.json": lambda r: b"[1]"}),
        "zeitzone_text": _umbau(daten, kopf=lambda k: k.update(zeitzone="Europe/Berlin")),
        "anlagen_zahlen": _umbau(daten, kopf=lambda k: k.update(anlagen=[1])),
        "anlage_ohne_id": _umbau(daten, kopf=lambda k: k.update(anlagen=[{"name": "x"}])),
        "dateien_text": _umbau(daten, kopf=lambda k: k.update(dateien="x")),
        "migrationen_objekte": _umbau(daten, kopf=lambda k: k.update(migrationen=[{}])),
        "einstellung_doppelt": _umbau(daten, ersetze={"einstellungen.json": _einstellungen_dazu({"key": "mqtt_inbound", "value": "{}"})}),
    }
    erwartet = {"json_backup_alt": "kein_zip", "kopf_nicht_zuletzt": "unvollstaendig", "pruefsumme": "beschaedigt", "zlib": "beschaedigt", "zeilenzahl": "beschaedigt",
                "tabelle_ohne_kopf": "kein_backup", "einstellung_ohne_zeit": "beschaedigt", "zeile_zu_kurz": "beschaedigt",
                "objekt_in_zelle": "beschaedigt", "muell_zeile": "beschaedigt", "einstellungen_kein_json": "beschaedigt",
                "einstellungen_liste": "beschaedigt", "zeitzone_text": "kein_backup", "anlagen_zahlen": "kein_backup",
                "anlage_ohne_id": "kein_backup", "dateien_text": "kein_backup", "migrationen_objekte": "kein_backup",
                "einstellung_doppelt": "beschaedigt"}
    texte = []
    for fall, datei in faelle.items():
        antwort = await _hochladen(datei, welt.pfad, verz)
        assert antwort["status"] == "abgelehnt" and _codes(antwort) == [erwartet.get(fall, fall)], (fall, antwort)
        texte += _texte(antwort)
        if fall == "json_backup_alt":                           # S6: der Satz nennt das entfallene JSON-Backup, keinen Knopf
            assert pruefen.SATZ_JSON_ALT in antwort["gruende"][0]["text"] and "herunterladen»" not in antwort["gruende"][0]["text"]
    assert list((verz / "vollbackup").iterdir()) == []          # jede Ablehnung räumt ihren Ordner
    with zipfile.ZipFile(io.BytesIO(faelle["zlib"])) as z:      # der Fall ist wirklich ein Entpack-Fehler
        with pytest.raises(zlib.error):
            z.read("tabellen/anlagen.json")
    # Größen-Deckel je Mitglied und je Zeile (hier klein gestellt; die echten Werte begründet ``pruefen.py``).
    for name, deckel in (("DECKEL_KOPF", 1000), ("DECKEL_EINSTELLUNGEN", 300), ("DECKEL_ZEILE", 300)):
        with monkeypatch.context() as m:
            m.setattr(pruefen, name, deckel)
            antwort = await _hochladen(daten, welt.pfad, verz)
        assert _codes(antwort) == ["zu_gross"], (name, antwort)
        texte += _texte(antwort)

    # ── Mitglieder außerhalb des Musters: nie gelesen, genannt; Einstellungen ohne Klasse bzw. der Klasse «nie» nicht geladen ──
    fremd = [("dateien/sicherung-sensoruebernahme/../../boese.zip", b"x"), ("../ausbruch.txt", b"x"),
             ("dateien/sicherung-sensoruebernahme/1-gut_x.zip", b"PK")]
    einst = _einstellungen_dazu({"key": "vollbackup_auftrag", "value": "{\"kennung\": \"x\"}"}, {"key": "unbekannt_xyz", "value": "1"})
    antwort = await _hochladen(_umbau(daten, dazu=fremd, ersetze={"einstellungen.json": einst}), welt.pfad, verz)
    assert antwort["status"] == "bereit", antwort
    assert {(u["name"], u["grund"]) for u in antwort["uebersprungen"]} == {
        ("dateien/sicherung-sensoruebernahme/../../boese.zip", "name"), ("../ausbruch.txt", "name"),
        ("dateien/sicherung-sensoruebernahme/1-gut_x.zip", "nicht_im_kopf"),
        ("einstellungen.json:vollbackup_auftrag", "einstellung_nie"), ("einstellungen.json:unbekannt_xyz", "einstellung_unbekannt")}
    b = sqlite3.connect(buehne.pfade(verz, antwort["kennung"]).db)
    assert b.execute("SELECT COUNT(*) FROM settings WHERE key LIKE 'vollbackup%' OR key = 'unbekannt_xyz'").fetchone() == (0,)
    assert b.execute("SELECT COUNT(*) FROM settings").fetchone()[0] > 0
    b.close()
    assert antwort["sicherungen"] == ["dateien/sicherung-sensoruebernahme/1-basis_netzbezug-lauf-a1.zip"]
    assert not (tmp_path / "boese.zip").exists() and not (verz / "boese.zip").exists()
    # Die Welt trägt einen Platzhalter-Verweis (Infothek-Eintrag 100: ``ansprechpartner_id`` 7 ohne Zeile) — die Bühne nimmt die
    # Zeile heraus (samt Zeilen, die nur an ihr hängen) und nennt sie (Entscheid Master 7.12.2026); danach ist sie verweis-sauber.
    assert antwort["fremdschluessel_offen"] == FK_WELT_EINE1, antwort["fremdschluessel_offen"]
    assert antwort["altbackup"] == [] and antwort["zeilen"] > 0
    b = sqlite3.connect(buehne.pfade(verz, antwort["kennung"]).db)
    assert b.execute("PRAGMA foreign_key_check").fetchall() == [] and b.execute("SELECT COUNT(*) FROM infothek_eintraege "
                                                                                 "WHERE id = 100").fetchone() == (0,)
    b.close()

    # ── Zugangsdaten der Datei lädt die Bühne (Entscheid Gernot 7.12.2026); keine Antwort trägt einen Wert ──
    geheim = _umbau(daten, ersetze={
        "einstellungen.json": _einstellungen_setzen({"ha_remote": {"token": "GEHEIM-HA"}, "einstellungen_pin": {"pin_hash": "GEHEIM-PIN"},
                                                     "sperre_secret": "GEHEIM-SPERRE"}),
        "tabellen/anlagen.json": _zelle_json("connector_config", {"password": "GEHEIM-CONN", "cloud_import": [
            {"provider_id": "x", "credentials": {"user": "GEHEIM-CLOUD"}}]}),
        "tabellen/investitionen.json": _zelle_json("parameter", {"oberflaeche_url": "http://GEHEIM-URL/"}),
        "tabellen/infothek_eintraege.json": _zelle_json("parameter", {"api_token": "GEHEIM-TOKEN"}),
        # ein Schlüssel hinter einer \\u-Maskierung (``api_token``) — der Vorfilter darf ihn nicht übersehen
        "tabellen/monatsdaten.json": _tabelle_umbau(lambda sp, ze: (sp, [[*z[:sp.index("sonstige_positionen")],
                                                                         '{"api_t\\u006fken": "GEHEIM-ESC"}',
                                                                         *z[sp.index("sonstige_positionen") + 1:]] for z in ze]))})
    antwort = await _hochladen(geheim, welt.pfad, verz)
    assert antwort["status"] == "bereit", antwort
    roh = buehne.pfade(verz, antwort["kennung"]).db.read_bytes()
    for wert in ("GEHEIM-HA", "GEHEIM-PIN", "GEHEIM-CONN", "GEHEIM-CLOUD", "GEHEIM-URL", "GEHEIM-TOKEN", "GEHEIM-ESC"):
        assert wert.encode() in roh, wert
    assert b"GEHEIM-SPERRE" not in roh                     # das Sperr-Geheimnis lädt eine Bühne nie (Klasse «nie», Entscheid Master)
    assert "GEHEIM" not in json.dumps(antwort)
    leer = _leeres_ziel(tmp_path / "leer.db")
    v = await vorschau.vorschau(antwort["kennung"], daten_verz=verz, ziel_db_pfad=str(leer), ha_svc=_HaWeg(), jetzt=JETZT,
                                ziel_zeitzone=BERLIN)
    assert "GEHEIM" not in json.dumps(v)
    assert {(z["ort"], z["herkunft"]) for z in v["zugang"]} >= {
        ("anlagen.connector_config.password", "backup"), ("settings.ha_remote", "backup"), ("settings.einstellungen_pin", "backup")}

    # ── Zeitzone (B-6, GF-11 ablehnen): am 1.1. **und** 1.7.; ohne bestimmbare Zone ein eigener Text ──
    def zone(iana):
        return _umbau(daten, kopf=lambda k: k.update(zeitzone={**BERLIN, "iana": iana}))
    for iana in ("Europe/London", "Africa/Lagos", "Europe/Kaliningrad"):      # anders · gleich nur im Januar · gleich nur im Juli
        antwort = await _hochladen(zone(iana), welt.pfad, verz)
        assert _codes(antwort) == ["zeitzone"] and iana in antwort["gruende"][0]["text"], iana
    assert pruefen.WEG_ZEITZONE in antwort["gruende"][0]["text"]
    antwort = await _hochladen(zone(None), welt.pfad, verz)
    assert _codes(antwort) == ["zeitzone_unbestimmt"] and "«unbekannt»" not in antwort["gruende"][0]["text"]
    assert "gesicherten Installation" in antwort["gruende"][0]["text"]
    texte += _texte(antwort)
    antwort = await _hochladen(zone("Europe/Vienna"), welt.pfad, verz)
    assert antwort["status"] == "bereit" and antwort["zeitzone"]["art"] == "gleicher_abstand"
    assert pruefen.pruefe_zeitzone({"iana": "Europe/Berlin"}, BERLIN, [2026])["art"] == "gleiche_zone"
    with monkeypatch.context() as m:                            # Gegenprobe: Prüfung aus ⇒ die Londoner Datei käme durch
        m.setattr(pruefen, "pruefe_zeitzone", lambda *a: {"gleich": True, "art": "aus", "backup": None, "ziel": None})
        assert (await _hochladen(zone("Europe/London"), welt.pfad, verz))["status"] == "bereit"

    # ── Älterer Kopf: fehlende Spalten nach der bestätigten Reihenfolge DDL des Ziels → Modell → NULL → Ablehnung (B-2, E-2) ──
    alt = {"eedc_version": "4.0.0"}
    for (t, s), regel in {("strompreise", "verwendung"): "ddl_ziel", ("tages_zusammenfassung", "stunden_verfuegbar"): "modell",
                          ("anlagen", "standort_land"): "modell", ("anlagen", "community_hash_ausstehend"): "null"}.items():
        antwort = await _hochladen(_umbau(daten, kopf=lambda k: k.update(alt), ersetze={f"tabellen/{t}.json": _ohne_spalte(s)}),
                                   welt.pfad, verz)
        assert antwort["status"] == "bereit", antwort
        assert [(r["tabelle"], r["spalte"], r["regel"]) for r in antwort["altbackup"]] == [(t, s, regel)]
        b = sqlite3.connect(buehne.pfade(verz, antwort["kennung"]).db)
        werte = {r[0] for r in b.execute(f'SELECT "{s}" FROM "{t}"')}
        meta = dict(b.execute(f'SELECT schluessel, wert FROM "{buehne.META}"'))
        b.close()
        assert werte == {antwort["altbackup"][0]["wert"]} and s not in json.loads(meta["getragen"])[t]
    assert antwort["altbackup"][0]["wert"] is None and buehne.altbackup_regel("anlagen", "standort_land", {})["wert"] == "DE"
    ohne_herkunft = {"tabellen/zuordnung_wechsel.json": _ohne_spalte("herkunft")}
    antwort = await _hochladen(_umbau(daten, ersetze=ohne_herkunft), welt.pfad, verz)
    assert _codes(antwort) == ["zu_alt"] and antwort["gruende"][0]["technisch"] == {"spalten": ["zuordnung_wechsel.herkunft"]}
    texte += _texte(antwort)
    # Dieselbe fehlende Spalte in einer Tabelle ohne Zeilen fehlt keinem Wert (Nacharbeit Nr. 11).
    leer_tab = {"tabellen/zuordnung_wechsel.json": lambda r: _tabelle_umbau(lambda sp, ze: (sp, []))(_ohne_spalte("herkunft")(r))}
    antwort = await _hochladen(_umbau(daten, ersetze=leer_tab, kopf=lambda k: k["tabellen"]["zuordnung_wechsel"].update(zeilen=0)),
                               welt.pfad, verz)
    assert antwort["status"] == "bereit" and [r["regel"] for r in antwort["altbackup"]] == ["ohne_zeilen"]

    # ── Platz vor und während Hochladen und Aufbau (Nacharbeit Nr. 10) ──
    vorher = sorted(p.name for p in (verz / "vollbackup").iterdir())
    gross = 1 << 40

    def upload_groesse() -> int:
        """Größe des Uploads, der gerade geschrieben wird (-1: noch keiner) — so greift jede Platz-Attrappe nur an ihrer Stelle."""
        return max((x.stat().st_size for x in (verz / "vollbackup").glob("*/backup.zip")
                    if not (x.parent / "buehne.db").exists()), default=-1)

    im_aufbau = {"ja": False}
    echt_schema = buehne.erzeuge_schema

    def schema_mit_marke(pfad):
        echt_schema(pfad)
        im_aufbau["ja"] = True

    faelle_platz = {"vor dem Hochladen": (lambda p: buehne.RESERVE + len(daten) - 1 if upload_groesse() < 0 else gross, 8 << 20),
                    "während des Hochladens": (lambda p: buehne.RESERVE - 1 if 0 <= upload_groesse() < len(daten) else gross, 1024),
                    "vor dem Aufbau": (lambda p: buehne.RESERVE + len(daten), 8 << 20),
                    "während des Aufbaus": (lambda p: buehne.RESERVE - 1 if im_aufbau["ja"] else gross, 8 << 20)}
    for wann, (frei, stueck) in faelle_platz.items():
        im_aufbau["ja"] = False
        with monkeypatch.context() as m:
            m.setattr(buehne, "frei_bytes", frei)
            m.setattr(buehne, "STUECK", stueck)
            m.setattr(buehne, "erzeuge_schema", schema_mit_marke)
            antwort = await _hochladen(daten, welt.pfad, verz)
        assert _codes(antwort) == ["platz"], wann
        assert sorted(p.name for p in (verz / "vollbackup").iterdir()) == vorher, wann
    # Unbestätigte Bühnen verfallen nach 60 Minuten (Zeit der Ordner fest gesetzt, keine Prozessuhr) — auch beim nächsten Hochladen.
    t_ordner = _ts(GESICHERT)
    for p in (verz / "vollbackup").iterdir():
        os.utime(p, (t_ordner, t_ordner))
    assert buehne.raeume_alte(verz, t_ordner + buehne.UNBESTAETIGT_S - 1) == []
    alt_kennung = vorher[0]
    antwort = await _hochladen(daten, welt.pfad, verz)
    assert antwort["status"] == "bereit" and not (verz / "vollbackup" / alt_kennung).exists()
    assert sorted(p.name for p in (verz / "vollbackup").iterdir()) == [antwort["kennung"]]
    # Kennung nur nach Muster; ein Pfad-Ausbruch ist keine Bühne.
    for kennung in ("../daten", "x", "A" * 30, ".."):
        with pytest.raises(buehne.BuehneNichtGefunden):
            buehne.pfade(verz, kennung)
    assert not _sauber(texte), _sauber(texte)


def _ziel_kopie(welt: BackupWelt, pfad: Path, *schritte) -> Path:
    """Eine Kopie der Welt als Ziel; ein Schritt ist SQL oder ``(tabelle, id_der_vorlage, {neue Werte})`` (Zeile kopieren)."""
    shutil.copy(welt.pfad, pfad)
    con = sqlite3.connect(pfad)
    con.execute("PRAGMA foreign_keys = ON")
    for s in schritte:
        if isinstance(s, str):
            con.execute(s)
            continue
        t, vorlage, neu = s
        cur = con.execute(f'SELECT * FROM "{t}" WHERE id = ?', (vorlage,))
        zeile = {**dict(zip([d[0] for d in cur.description], cur.fetchone())), **neu}
        con.execute(f'INSERT INTO "{t}" ({", ".join(zeile)}) VALUES ({", ".join("?" * len(zeile))})', list(zeile.values()))
    con.commit()
    con.close()
    return pfad


async def _bereit(daten: bytes, ziel: Path, verz: Path) -> str:
    antwort = await _hochladen(daten, ziel, verz)
    assert antwort["status"] == "bereit", antwort
    return antwort["kennung"]


async def _vorschau(kennung: str, ziel: Path, verz: Path, ha=None, jetzt=JETZT) -> dict:
    return await vorschau.vorschau(kennung, daten_verz=verz, ziel_db_pfad=str(ziel), ha_svc=ha or _recorder("gleich"),
                                   jetzt=jetzt, ziel_zeitzone=BERLIN)


async def test_vorschau_lagen_und_listen(voll_backup_welt, tmp_path):
    welt = voll_backup_welt
    _felder_in_die_welt(welt)
    verz = tmp_path / "daten"
    eine1, eine2, alle = _backup(welt, 1), _backup(welt, 2), _backup(welt, None)
    leer = _leeres_ziel(tmp_path / "leer.db")

    # ── leer: Lage, G-1 «gleich», G-6 je Feld, Nachfrage, Monate, Zugang neu, Zwilling ──
    k1 = await _bereit(eine1, leer, verz)
    stand = {p: _md5(p) for p in (leer, welt.pfad, buehne.pfade(verz, k1).db)}
    v = await _vorschau(k1, leer, verz)
    texte = _texte(v)
    assert v["moeglich"] and v["lage"]["code"] == "leer" and v["ersetzen"] is None
    assert v["ha_abgleich"][0]["lage"] == "gleich"
    felder = {f["key"]: f for f in v["seit_dem_backup"]["felder"]}
    assert felder["basis:netzbezug"]["quelle"] == "home_assistant" and felder["basis:netzbezug"]["stunden"] == 2
    assert felder["basis:einspeisung"]["quelle"] == "mqtt" and felder["basis:einspeisung"]["liefert_nach"] is False
    assert "gebündelt" in felder["basis:einspeisung"]["text"]
    assert felder["connector:fronius"]["quelle"] == "geraete_connector"
    assert v["seit_dem_backup"]["nachfrage"]["pflicht"] and v["seit_dem_backup"]["nachfrage"]["felder"] == 2
    assert [c["code"] for c in v["bestaetigungen"]] == ["nachfrage_pflicht"]
    assert [(m["anlage_id"], m["jahr"], m["monat"]) for m in v["monate_ohne_monatszeile"]] == [(1, 2026, 11)]
    # Zugänge (Entscheid Gernot 7.12.2026): in die leere Installation kommen die der Anlage und der Installation aus dem Vollbackup.
    assert {(z["ort"], z["herkunft"]) for z in v["zugang"]} == {
        ("anlagen.connector_config.password", "backup"), ("anlagen.sensor_mapping.solcast_config.api_key", "backup"),
        ("investitionen.parameter.oberflaeche_url", "backup"), ("settings.mqtt_inbound.password", "backup"),
        ("settings.ha_remote", "backup"), ("settings.einstellungen_pin", "backup")}
    assert all("kommt aus dem Vollbackup" in z["text"] for z in v["zugang"]) and v["zwilling"]["text"]
    assert [k["lauf"] for k in v["korrektur_laeufe_offen"]] == ["korrektur_lauf:offen-1"]
    assert v["migrationen"]["ok"] and v["migrationen"]["text"]
    # Jünger als 24 h: keine Nachfrage, auch mit MQTT und Connector.
    jung = await _vorschau(k1, leer, verz, jetzt=datetime(2026, 11, 11, 2, 0))
    assert not jung["seit_dem_backup"]["nachfrage"]["pflicht"]
    # G-1 in den übrigen Lagen und ohne Verbindung.
    for ha, lage in ((_recorder("unbekannt"), "unbekannt"), (_recorder("neu_ab"), "neu_ab"), (_HaWeg(), "nicht_pruefbar")):
        vg = await _vorschau(k1, leer, verz, ha=ha)
        g1 = vg["ha_abgleich"][0]
        assert g1["lage"] == lage and g1["text"], (lage, g1)
        texte += _texte(vg)
    assert "heutigen Sensor von 1 Feld" in vorschau._g1_text("unbekannt", ["Anlage · Netzbezug («sensor.netz»)"], "addon")
    weg = await _vorschau(k1, leer, verz, ha=_HaWeg())
    assert weg["moeglich"] and {f["liefert_nach"] for f in weg["seit_dem_backup"]["felder"] if f["quelle"] == "home_assistant"} == {None}

    # ── Nachfrage je Feld: Anlage 2 hat nur Home Assistant ⇒ keine; Connector allein ⇒ ja ──
    k2 = await _bereit(eine2, leer, verz)
    v2 = await _vorschau(k2, leer, verz)
    assert [(f["quelle"], f["liefert_nach"], f.get("stunden")) for f in v2["seit_dem_backup"]["felder"]] == [("home_assistant", True, 2)]
    # Eine frühere Quelle, die HA nicht mehr kennt, betrifft das Feld nicht (Nacharbeit Nr. 3).
    g2 = v2["ha_abgleich"][0]
    assert g2["lage"] == "frueher_unbekannt" and "sensor.pv_alt" in g2["text"] and "ordne" not in g2["text"]
    assert {t["lage"] for t in g2["teile"]} == {"frueher_unbekannt", "gleich"}
    assert not v2["seit_dem_backup"]["nachfrage"]["pflicht"] and v2["bestaetigungen"] == []
    assert vorschau._nachfrage([felder["connector:fronius"]], 30 * 3600, GESICHERT)["pflicht"]

    # ── «alle» in eine leere und in eine belegte Installation ──
    ka = await _bereit(alle, leer, verz)
    va = await _vorschau(ka, leer, verz)
    assert va["moeglich"] and va["lage"]["code"] == "leer" and [g["anlage_id"] for g in va["ha_abgleich"]] == [1, 2]
    assert len(va["verwaist"]["einstellungen"]) == 1 and va["verwaist"]["sicherungen"] == ["3-waise-x.zip"]
    vb = await _vorschau(ka, welt.pfad, verz)
    assert not vb["moeglich"] and [a["code"] for a in vb["ablehnungen"]] == ["alle_in_belegte"]

    # ── dieselbe Installation, weitere Anlage: «ersetzen» mit den drei Listen und den Zugängen ──
    ziel = _ziel_kopie(
        welt, tmp_path / "heute.db",
        ("investitionen", 11, {"id": 15, "typ": "sonstiges", "bezeichnung": "Gaszähler", "parameter": "{}"}),
        ("investition_monatsdaten", 100, {"id": 900, "investition_id": 15, "monat": 11}),
        "UPDATE anlagen SET sensor_mapping = json_set(sensor_mapping, '$.basis.pv.sensor_id', 'sensor.pv_neu') WHERE id = 1",
        ("monatsdaten", 100, {"id": 901, "monat": 11}),
        ("tages_zusammenfassung", 100, {"id": 902, "datum": "2026-11-20"}),
        "UPDATE monatsdaten SET notizen = 'nach dem Backup geändert' WHERE id = 100",
        ("infothek_eintraege", 101, {"id": 150, "bezeichnung": "neu nach dem Backup"}))
    vorher = _md5(ziel)
    gesehen: list = []                         # alles, was die Vorschau aus SQL nach Python holt (Nacharbeit Nr. 1)
    with pytest.MonkeyPatch.context() as m:
        for name in ("_json", "_spalte", "_invs", "_connector"):
            echt = getattr(vorschau, name)
            m.setattr(vorschau, name, lambda *a, _echt=echt, **k: gesehen.append(_echt(*a, **k)) or gesehen[-1])
        v = await _vorschau(k1, ziel, verz)
    zugangswerte = (f"{SPRENG}-pw", f"{SPRENG}-ci", f"{SPRENG}-key", f"u:{SPRENG}@", GEHEIM)
    assert not [w for w in zugangswerte if w in repr(gesehen)]
    assert v["moeglich"] and v["lage"]["code"] == "ersetzen_bei_weiteren", v["ablehnungen"]
    e = v["ersetzen"]
    assert [(g["id"], g["technisch"]["zeilen"]) for g in e["geraete_nur_im_ziel"]] == [(15, {"investition_monatsdaten": 1})]
    assert "1 gespeicherter Wert" in e["geraete_nur_im_ziel"][0]["text"]
    # Infothek nur hier: Eintrag 150 (nach dem Backup) und 100 (Verweis ohne Ziel — die Bühne trägt ihn nicht).
    assert (e["sonst"]["monate_anders"], e["sonst"]["infothek_nur_hier"]) == (1, 2)
    # «Monate mit anderen Werten» zählt nur gespeicherte Werte (Nacharbeit S3 Nr. 9b): was eedc aus den Tagen bildet (rollup_month),
    # die Herkunftsangabe und der Strom je Betriebsart zählen nicht.
    assert vorschau.abgeleitete_monatsfelder() == {"ueberschuss_kwh", "defizit_kwh", "batterie_vollzyklen", "performance_ratio",
                                                   "peak_netzbezug_kw"}
    nur_abgeleitet = _ziel_kopie(welt, tmp_path / "abgeleitet.db",
                                 "UPDATE monatsdaten SET ueberschuss_kwh = 1, defizit_kwh = 2, performance_ratio = 0.5, "
                                 "source_provenance = '{}' WHERE id = 100",
                                 "UPDATE investition_monatsdaten SET source_provenance = '{}', verbrauch_daten = json_set("
                                 "verbrauch_daten, '$.modus_strom_heizen_kwh', 7) WHERE investition_id = 11")
    zc, bc = sqlite3.connect(nur_abgeleitet), sqlite3.connect(buehne.pfade(verz, k1).db)
    assert vorschau._monate_anders(zc, bc, 1) == {"monate": 0, "monatszeile": 0, "geraete": 0}
    zc.execute("UPDATE investition_monatsdaten SET verbrauch_daten = json_set(verbrauch_daten, '$.ladung_kwh', 99) "
               "WHERE investition_id = 11")
    assert vorschau._monate_anders(zc, bc, 1) == {"monate": 1, "monatszeile": 0, "geraete": 1}
    zc.close()
    bc.close()
    # Alter (Nr. 9a): eine Zeit nach der Uhr dieser Installation wird gesagt, nicht gerechnet; unter einer Stunde ohne Zahl.
    assert "Uhr der gesicherten Installation ging vor" in vorschau.alter_text(-29 * 3600, GESICHERT)
    assert "-" not in vorschau.alter_text(-29 * 3600, GESICHERT).split("(")[0]
    assert "weniger als eine Stunde alt" in vorschau.alter_text(120, GESICHERT)
    assert e["sonst"]["text"].startswith(vorschau.SATZ_ERSETZEN) and "In 1 Monat, die beide tragen" in e["sonst"]["text"]
    assert "2 Infothek-Einträge gibt es nur in dieser Installation" in e["sonst"]["text"]
    # S6 (U-3): ein Eintrag, der nach dem Backup unter der Nummer eines gelöschten neu angelegt wurde (anderes Anlegedatum), gibt es
    # nur hier — derselbe ist ein Eintrag nur bei gleicher Nummer und gleichem Anlegedatum. Gegenprobe: nach der Nummer allein 0.
    wieder = _ziel_kopie(welt, tmp_path / "wieder.db", "UPDATE infothek_eintraege SET created_at = '2026-12-01 10:00:00.000000', "
                         "bezeichnung = 'neu unter alter Nummer' WHERE id = (SELECT MAX(id) FROM infothek_eintraege WHERE anlage_id = 1 "
                         "AND id IN (SELECT id FROM infothek_eintraege WHERE id <> 100))")
    zw, bw = sqlite3.connect(wieder), sqlite3.connect(buehne.pfade(verz, k1).db)
    assert vorschau._nach_dem_backup(zw, bw, 1)["sonst"]["infothek_nur_hier"] == 2       # Eintrag 100 (Verweis ohne Ziel) und der neue
    sql = "SELECT id FROM infothek_eintraege WHERE anlage_id = 1"
    assert len({r[0] for r in zw.execute(sql)} - {r[0] for r in bw.execute(sql)}) == 1   # Gegenprobe: die Nummer allein sieht ihn nicht
    zw.close()
    bw.close()
    assert v["sicherheits_backup_text"] == vorschau.SATZ_SICHERUNG_ANLAGE
    assert [(f["key"], f["backup"], f["ziel"]) for f in e["felder_andere_zuordnung"]] == [("basis:pv", "sensor.pv", "sensor.pv_neu")]
    assert [(m["jahr"], m["monat"]) for m in e["monate"]] == [(2026, 11)] and e["tage"]["zahl"] == 1
    # Beim Ersetzen kommen die Zugänge der Anlage aus dem Vollbackup, die der Installation bleiben.
    assert {(z["ort"], z["herkunft"]) for z in v["zugang"]} == {
        ("anlagen.connector_config.password", "backup"), ("anlagen.sensor_mapping.solcast_config.api_key", "backup"),
        ("investitionen.parameter.oberflaeche_url", "backup"), ("settings.mqtt_inbound.password", "installation"),
        ("settings.ha_remote", "installation"), ("settings.einstellungen_pin", "installation")}
    assert "GEHEIM" not in json.dumps(v) and f"{SPRENG}-pw" not in json.dumps(v)
    # Ein eingerichteter Connector ohne Passwort im Vollbackup: genannt (die Lage von heute, nichts Besonderes).
    ohne = await _bereit(_umbau(eine1, ersetze={"tabellen/anlagen.json": _tabelle_umbau(lambda sp, ze: (sp, [
        [json.dumps({k: w for k, w in json.loads(c).items() if k != "password"}) if sp[i] == "connector_config" and c else c
         for i, c in enumerate(z)] for z in ze]))}), ziel, verz)
    vo = await _vorschau(ohne, ziel, verz)
    fehlt = [z for z in vo["zugang"] if z.get("fehlt")]
    assert [z["ort"] for z in fehlt] == ["anlagen.connector_config.password"] and "trägt keins" in fehlt[0]["text"]

    # ── einzige Anlage ersetzen; andere Anlage mit derselben Nummer (Gegenprobe «nur die Nummer») ──
    einzig = _ziel_kopie(welt, tmp_path / "einzig.db", "DELETE FROM anlagen WHERE id = 2")
    assert (await _vorschau(k1, einzig, verz))["lage"]["code"] == "einzige_ersetzen"
    fremd = _ziel_kopie(welt, tmp_path / "fremd.db", "UPDATE anlagen SET created_at = '2025-01-01 10:00:00.000000' WHERE id = 1")
    vf = await _vorschau(k1, fremd, verz)
    assert vf["lage"]["code"] == "andere_anlage_gleiche_nummer" and vf["lage"]["bestaetigung"]
    assert [c["code"] for c in vf["bestaetigungen"]] == ["andere_anlage", "nachfrage_pflicht"]
    ziel_anlagen = [{"id": 1, "name": "Haus 1 Süd", "created_at": "2025-01-01 10:00:00.000000"}]
    for angelegt, code in (("2025-01-01 10:00:00.000000", "einzige_ersetzen"), ("2025-01-01 10:00:00.000001", "andere_anlage_gleiche_nummer")):
        kopf = {"umfang": "anlage", "anlagen": [{"id": 1, "name": "Haus 1 Süd", "created_at": angelegt}]}
        assert pruefen.lage(kopf, ziel_anlagen)["code"] == code      # dieselbe Nummer entscheidet nicht allein

    # ── neue Anlage bei weiteren: frei ⇒ möglich; belegte Nummern je Tabellenart ⇒ Ablehnung mit Tabelle und Zahl ──
    neu = _ziel_kopie(welt, tmp_path / "neu.db", "DELETE FROM anlagen WHERE id = 1")
    vn = await _vorschau(k1, neu, verz)
    assert vn["lage"]["code"] == "neue_anlage_bei_weiteren" and vn["moeglich"], vn["ablehnungen"]
    belegt = _ziel_kopie(welt, tmp_path / "belegt.db", "DELETE FROM anlagen WHERE id = 1",
                         ("monatsdaten", 200, {"id": 100, "monat": 9}),
                         ("strompreis_zeitfenster", 200, {"id": 100}),
                         ("infothek_dateien", 201, {"id": 102}))
    vk = await _vorschau(k1, belegt, verz)
    assert not vk["moeglich"] and [a["code"] for a in vk["ablehnungen"]] == ["nummern_belegt"]
    # S6 K3 (Nachmessung N6-1): die Anlage fehlt hier ⇒ auch die Teile lehnen ab ⇒ kein Satz zu den Teilen, der Weg, der bleibt.
    assert not vk["teile_moeglich"] and vk["ablehnungen"][0]["text"].endswith(pruefen.WEG_GANZE_INSTALLATION)
    assert "Einzelne Teile zurückholen" not in vk["ablehnungen"][0]["text"] and "JSON" not in vk["ablehnungen"][0]["text"]
    assert vn["sicherheits_backup_text"] is None and vn["teile_moeglich"] is False     # neue Anlage: nichts ersetzt, keine Teile
    assert vk["ein_teil_moeglich"] is True                                # K2-M2: der Teil «Einstellungen» geht ohne die Anlage
    # «alle» in eine Installation, der Anlage 2 fehlt: Anlage 1 geht ⇒ die Teile gehen (für mindestens eine Anlage, nicht alle).
    ohne2 = _ziel_kopie(welt, tmp_path / "ohne2.db", "DELETE FROM anlagen WHERE id = 2")
    va2 = await _vorschau(ka, ohne2, verz)
    assert [a["code"] for a in va2["ablehnungen"]] == ["alle_in_belegte"] and va2["teile_moeglich"] is True
    # Gegenstück: dieselbe Anlage, eine Nummer der Monatszeile von der anderen Anlage belegt ⇒ das Ganze lehnt ab, die Teile gehen
    # (dieselbe Prüfung wie der Teil selbst) ⇒ der Satz nennt sie.
    teile_ok = _ziel_kopie(welt, tmp_path / "belegt-teile.db", "DELETE FROM monatsdaten WHERE id = 100",
                           ("monatsdaten", 200, {"id": 100, "monat": 9}))
    vt = await _vorschau(k1, teile_ok, verz)
    assert vt["lage"]["code"] == "ersetzen_bei_weiteren" and [a["code"] for a in vt["ablehnungen"]] == ["nummern_belegt"], vt["ablehnungen"]
    assert vt["teile_moeglich"] and "Monatswerte und Infothek holst du trotzdem einzeln zurück" in vt["ablehnungen"][0]["text"]
    from backend.services.vollbackup import teile

    tv = await teile.vorschau_teil("monatswerte", k1, anlage_id=1, daten_verz=verz, ziel_db_pfad=str(teile_ok), ziel_zeitzone=BERLIN)
    assert tv["moeglich"], tv["ablehnungen"]                                                  # das Versprechen hält
    assert vk["kollisionen"] == [{"tabelle": "infothek_dateien", "zahl": 1}, {"tabelle": "monatsdaten", "zahl": 1},
                                 {"tabelle": "strompreis_zeitfenster", "zahl": 1}]
    assert "3 Einträge" in vk["ablehnungen"][0]["text"] and "monatsdaten" not in vk["ablehnungen"][0]["text"]
    assert vk["ablehnungen"][0]["technisch"]["kollisionen"] == vk["kollisionen"]
    texte += _texte(vk) + _texte(v) + _texte(vo) + _texte(vf) + _texte(va) + _texte(vb) + _texte(v2)
    assert not _sauber(texte), _sauber(texte)
    # M-1 bei weiteren Anlagen: ein älterer Stand als das Ziel ⇒ Ablehnung; leer nimmt ihn.
    kopf = {"migrationen": [], "eedc_version": "4.0.0"}
    assert pruefen.pruefe_migrationen_ziel(kopf, set(sichern.migrationsnamen_des_codes()), {"weitere": 1})["ablehnung"]
    assert pruefen.pruefe_migrationen_ziel(kopf, set(sichern.migrationsnamen_des_codes()), {"weitere": 0})["ok"]

    # ── Abdruck: weder Ziel-Datenbanken noch Bühne verändert ──
    assert {p: _md5(p) for p in stand} == stand and _md5(ziel) == vorher

    # ── Route: Upload in Stücken (je ``STUECK``), Vorschau über die Kennung, Kennung außerhalb des Musters ⇒ 404 ──
    from backend.api.routes import vollbackup as route

    stuecke: list[int] = []
    lesen = _leser(eine1)

    async def _zaehle(n: int) -> bytes:
        stuecke.append(n)
        return await lesen(n)

    datei = SimpleNamespace(read=_zaehle, size=len(eine1), close=_nichts)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(buehne, "hochladen_und_pruefen", functools.partial(buehne.hochladen_und_pruefen, daten_verz=verz,
                                                                      ziel_db_pfad=str(leer), ziel_zeitzone=BERLIN, jetzt=JETZT))
        m.setattr(vorschau, "vorschau", functools.partial(vorschau.vorschau, daten_verz=verz, ziel_db_pfad=str(leer),
                                                          ha_svc=_HaWeg(), jetzt=JETZT, ziel_zeitzone=BERLIN))
        antwort = await route.vollbackup_pruefen(datei)
        assert antwort["status"] == "bereit" and set(stuecke) == {buehne.STUECK}
        assert (await route.vollbackup_vorschau(antwort["kennung"]))["lage"]["code"] == "leer"
        with pytest.raises(HTTPException) as fehler:
            await route.vollbackup_vorschau("../../etc")
        assert fehler.value.status_code == 404

        async def _programmfehler(kennung):
            raise KeyError("id")

        m.setattr(vorschau, "vorschau", _programmfehler)          # ein Programmfehler wird kein «nicht (mehr) vorhanden»
        with pytest.raises(KeyError):
            await route.vollbackup_vorschau(antwort["kennung"])


async def _nichts() -> None:
    return None
