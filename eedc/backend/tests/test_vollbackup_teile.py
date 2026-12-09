"""Vollbackup S4 — Teile zurückholen und Zuordnungen anzeigen (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §5 S4; B-3/M-10, B-6, B-7,
M-12, G-4, G-5, GF-2, GF-9, MA-9; Entscheide Gernot 8.12.2026 F1, F2, F3, Vorlagen zusammenführen, Geräte-Identität NM-6; Korrektur-
Runde 1 nach der Nachmessung NM-1 … NM-9) auf der Welt ``welt_voll_datei.voll_backup_welt`` (keine neue Testwelt; vorbereitet wie im
Test des Zurückspielens, ``_welt_vorbereiten``). Je Test eine Welt, Ziele sind Kopien der Datei, die Gegenproben laufen im selben Test:

* ``test_monatswerte`` — Monate des Backups: nur andere Herkunft («herkunft»), geändert («anders», alt/neu je Feld samt Gerätewert),
  Anlagenzeile fehlt (kommt mit belegter Nummer neu nummeriert), gleich trotz anderem Änderungsstempel, spätere und nur hier stehende
  bleiben; Felder aus den Tagen behalten den Wert dieser Installation (F1), eine fehlende Zeile kommt ganz aus dem Backup; Auswahl je
  Monat samt Sätzen (Auswahl ohne Abweichung, unbekannter Monat); Zeilen danach = Backup samt Herkunft je Feld, Provenance-Zeilen mit
  alt/neu über den Natural Key; Gerät fehlt / anderes Gerät mit derselben Nummer (Art, Anlegedatum — NM-6) nicht geschrieben; **alle
  anderen Tabellen gleich**; FK leer; Sicherheits-Backup trägt den Stand davor, Namen in derselben Sekunde verschieden, ein
  gescheiterter Versuch hinterlässt keine und verdrängt keine (NM-4), jede Ausnahme ⇒ «gescheitert» (NM-8); vorgehaltene Antworten
  verworfen. M-10 mit weiterer Anlage (auch eine Zeile im selben Monat) ⇒ neue Nummern, entfallende Gerätezeile in der Sammelzeile.
  Ablehnungen: Zeitzone, Migrationsstand, neuere Version, keine Anlage, wartender Auftrag.
* ``test_infothek_und_foto`` — zusammenführen (GF-9): ersetzt samt Dateien (die Vorschau nennt, was nur hier steht und entfällt — NM-5),
  fehlender Eintrag auf belegter Nummer neu nummeriert, später angelegter und anderer Eintrag derselben Nummer bleiben, Verknüpfung zu
  fehlendem Gerät entfällt; **drei Läufe ⇒ der zweite und dritte «nichts zu tun»** (NM-2/NM-3), auch mit weiterer Anlage (Ansprechpartner
  folgt den neuen Nummern); Foto; andere Anlage nur mit Bestätigung; Sprengsatz offener Verweis ⇒ «gescheitert».
* ``test_infothek_wiedererkennung_eigenschaften`` — ohne Datenbank (Korrektur-Runde 4): der Kern ``teile_infothek._erkenne`` über
  4 000 kleine Lagen mit der Nummern-Vergabe des Produkts nachgestellt (E1 Wiederholung nur «gleich», E2 höchstens einmal, E3 «ersetzt»
  nur nach Regel 2 oder 3, E4 keine Zunahme); Gegenprobe: die alte erste Regel ist rot.
* ``test_einstellungen_und_zuordnungen`` — Broker-Passwort (gleicher Broker und Benutzer ⇒ bleibt; anderer Host oder Benutzer ⇒
  Backup), Empfang ein/aus im Text, Vorlagen zusammengeführt, Export wirkt danach wie vorher — auch ohne ausdrückliches «enabled» und
  ohne Eintrag (NM-1, über ``mqtt_broker_settings.export_aktiviert``), Sicherheits-Backup aller Anlagen, Neustart (geht nach der Antwort hinaus; eine Ablehnung nennt
  ``GET /ergebnis`` unter der Kennung der Antwort — L2 9.12.2026); ``zu_tun`` der Teil-Vorschau je Teil; Zuordnungs-Anzeige
  («Zuordnen» nur für Geräte, die es hier gibt); Routen und Texte ohne Mechanik.

Schwesterdateien: test_vollbackup_rueckspiel.py (das Ganze), test_vollbackup_pruefen.py (Bühne, Vorschau), test_vollbackup_sichern.py.
"""
from __future__ import annotations

import asyncio
import functools
import json
import random
import shutil
import sqlite3
import zipfile
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException

from backend.core.config import APP_VERSION
from backend.services.vollbackup import auftrag, sicherheit, teile, teile_infothek
from backend.tests.test_vollbackup_pruefen import (BERLIN, JETZT, _backup, _einstellungen_setzen, _hochladen, _md5, _sauber, _texte,
                                                   _umbau, _ziel_kopie)
from backend.tests.test_vollbackup_rueckspiel import _abdruck, _welt_vorbereiten, _zeilen
from backend.tests.welt_voll_datei import FOTO, GEHEIM, PDF, BackupWelt, voll_backup_welt  # noqa: F401 — Fixture

ZONE = ZoneInfo("Europe/Berlin")
JETZT_TEIL = JETZT.replace(tzinfo=ZONE)
LONDON = {"iana": "Europe/London", "quelle": "TZ", "kuerzel": "GMT", "utc_offset": "+00:00"}
#: Tabellen, die der Teil «Monatswerte» schreibt bzw. ergänzt.
MW_TABELLEN = {"monatsdaten", "investition_monatsdaten", "data_provenance_log", "activity_log"}
I_TABELLEN = {"infothek_eintraege", "infothek_dateien", "infothek_investition", "anlage_foto", "activity_log"}


async def _bereit(daten: bytes, ziel: Path, verz: Path) -> str:
    antwort = await _hochladen(daten, ziel, verz)
    assert antwort["status"] == "bereit", antwort
    return antwort["kennung"]


async def _vorschau(teil: str, kennung: str, ziel: Path, verz: Path, **mehr) -> dict:
    return await teile.vorschau_teil(teil, kennung, daten_verz=verz, ziel_db_pfad=str(ziel), ziel_zeitzone=mehr.pop("zeitzone", BERLIN),
                                     **mehr)


async def _hole(teil: str, kennung: str, ziel: Path, verz: Path, **mehr) -> dict:
    return await teile.zurueckholen(teil, kennung, daten_verz=verz, ziel_db_pfad=str(ziel), ziel_zeitzone=mehr.pop("zeitzone", BERLIN),
                                    jetzt=mehr.pop("jetzt", JETZT_TEIL), **mehr)


async def _neustart_abwarten() -> None:
    """Der Neustart-Aufruf nach einem Teil geht nach der Antwort hinaus (L2 9.12.2026) — warten, bis er durch ist."""
    if auftrag._LAUFENDE:
        await asyncio.wait(set(auftrag._LAUFENDE), timeout=5)


async def _neustart_abgewartet_abgelehnt(ea: dict, verz: Path) -> None:
    """Abgelehnter Neustart nach dem Teil «Einstellungen»: ``GET /ergebnis`` nennt ihn mit Weg unter der Kennung der Antwort;
    Gegenprobe: vor dem Abwarten steht dort nichts von dieser Antwort."""
    vorher = auftrag.ergebnis(daten_verz=verz)["teil_neustart_abgelehnt"]
    assert not vorher or vorher["kennung"] != ea["neustart"]["kennung"]
    await _neustart_abwarten()
    assert auftrag.ergebnis(daten_verz=verz)["teil_neustart_abgelehnt"] == {"kennung": ea["neustart"]["kennung"],
                                                                           "text": teile.NEUSTART_ABGELEHNT}
    assert teile.WEG_NEUSTART in teile.NEUSTART_ABGELEHNT


def _ohne(abdruck: dict, tabellen: set) -> dict:
    return {t: z for t, z in abdruck.items() if t not in tabellen}


def _zeile(pfad: Path, t: str, wo: str, params: tuple = ()) -> dict:
    con = sqlite3.connect(pfad)
    try:
        cur = con.execute(f'SELECT * FROM "{t}" WHERE {wo}', params)
        spalten = [d[0] for d in cur.description]
        r = cur.fetchone()
        return None if r is None else dict(zip(spalten, r))
    finally:
        con.close()


def _ohne_id(z: dict) -> dict:
    return {k: v for k, v in z.items() if k != "id"}


def _welt_monate(welt: BackupWelt) -> None:
    """Anlage 1: Oktober 2026 (Zeile 100), dazu Juli (113), August (110) und September (111), Gerätewerte des Geräts 11 für
    August bis Oktober; Gerät 16 («Heizstab», nur August), das in einem Ziel später fehlt bzw. ein anderes ist."""
    _welt_vorbereiten(welt)
    con = sqlite3.connect(welt.pfad)
    con.execute("UPDATE investition_monatsdaten SET jahr = 2026, monat = 10 WHERE id = 100")
    con.execute("UPDATE monatsdaten SET source_provenance = ? WHERE id = 100",
                (json.dumps({"netzbezug_kwh": {"source": "external:ha_statistics", "writer": "x", "at": "2026-11-01T00:00:00"}}),))
    for nr, monat in ((110, 8), (111, 9)):
        _kopiere_zeile(con, "monatsdaten", 100, {"id": nr, "monat": monat, "netzbezug_kwh": 100.0 + monat})
        _kopiere_zeile(con, "investition_monatsdaten", 100, {"id": nr, "monat": monat,
                                                             "verbrauch_daten": json.dumps({"ladung_kwh": 10.0 + monat})})
    _kopiere_zeile(con, "monatsdaten", 100, {"id": 113, "monat": 7, "netzbezug_kwh": 107.0})
    _kopiere_zeile(con, "investitionen", 11, {"id": 16, "typ": "sonstiges", "bezeichnung": "Heizstab", "parameter": "{}"})
    _kopiere_zeile(con, "investition_monatsdaten", 100, {"id": 112, "investition_id": 16, "monat": 8})
    con.commit()
    con.close()


def _kopiere_zeile(con: sqlite3.Connection, t: str, vorlage: int, neu: dict) -> None:
    cur = con.execute(f'SELECT * FROM "{t}" WHERE id = ?', (vorlage,))
    zeile = {**dict(zip([d[0] for d in cur.description], cur.fetchone())), **neu}
    con.execute(f'INSERT INTO "{t}" ({", ".join(zeile)}) VALUES ({", ".join("?" * len(zeile))})', list(zeile.values()))


#: Gerätezeile ohne übrige Werte (nur ``verbrauch_daten`` trägt etwas).
NUR_VERBRAUCH = {"einsparung_monat_euro": None, "co2_einsparung_kg": None, "source_hash": None, "geprueft_gegen": "{}"}


def _prov(z: dict) -> dict:
    """Zeile mit gelesener Herkunft (``source_provenance`` als Objekt, die Schreibweise der Zeichenkette zählt nicht)."""
    return {**z, "source_provenance": json.loads(z["source_provenance"] or "{}")}


# ─── Monatswerte ─────────────────────────────────────────────────────────────────────────────────────────────────

async def test_monatswerte(voll_backup_welt, tmp_path, monkeypatch):
    welt = voll_backup_welt
    _welt_monate(welt)
    eine1 = _backup(welt, 1)
    verz = tmp_path / "daten"
    hier_ueberschuss = json.dumps({"netzbezug_kwh": {"source": "external:ha_statistics", "writer": "x", "at": "2026-11-01T00:00:00"},
                                   "ueberschuss_kwh": {"source": "auto:monatsabschluss", "writer": "hier", "at": "2026-11-20T00:00:00"}})
    nach_dem_backup = (
        "DELETE FROM anlagen WHERE id = 2",
        "UPDATE monatsdaten SET source_provenance = '{}' WHERE id = 113",                            # Juli: nur die Herkunft anders
        f"UPDATE monatsdaten SET netzbezug_kwh = 999.5, ueberschuss_kwh = 42.0, source_provenance = '{hier_ueberschuss}' WHERE id = 110",
        "UPDATE investition_monatsdaten SET verbrauch_daten = '{\"ladung_kwh\": 77.0, \"modus_strom_heizen_kwh\": 5.0}' WHERE id = 110",
        "DELETE FROM monatsdaten WHERE id = 111",                             # September: Anlagen-Zeile fehlt hier ...
        ("monatsdaten", 100, {"id": 111, "monat": 5}),                       # ... und ihre Nummer trägt hier der Mai (bleibt)
        "UPDATE monatsdaten SET updated_at = '2030-01-01 00:00:00.000000' WHERE id = 100",       # Oktober: nur der Änderungsstempel
        ("monatsdaten", 100, {"id": 120, "monat": 11}),                                           # November: später, bleibt
        ("investitionen", 11, {"id": 15, "typ": "sonstiges", "bezeichnung": "Gaszähler", "parameter": "{}"}),
        ("investition_monatsdaten", 100, {"id": 121, "investition_id": 15, "monat": 8}),          # Gerät nur im Ziel
        "DELETE FROM investition_monatsdaten WHERE investition_id = 16", "DELETE FROM investitionen WHERE id = 16",
    )
    ziel = _ziel_kopie(welt, tmp_path / "einzig.db", *nach_dem_backup)
    k = await _bereit(eine1, ziel, verz)
    vorher_md5 = _md5(ziel)

    v = await _vorschau("monatswerte", k, ziel, verz)
    assert v["moeglich"] and v["lage"]["code"] == "einzige_ersetzen" and v["nummern_text"] is None, v["ablehnungen"]
    assert _md5(ziel) == vorher_md5                                                              # die Vorschau schreibt nichts
    zustand = {e["monat"]: e["zustand"] for e in v["monate"]}
    assert zustand == {"2026-07": "herkunft", "2026-08": "anders", "2026-09": "anders", "2026-10": "gleich"}, zustand
    september = next(e for e in v["monate"] if e["monat"] == "2026-09")                          # Anlagen-Zeile fehlt: ganz aus dem Backup
    assert {f["feld"] for f in september["felder"] if f["alt"] is None} >= {"netzbezug_kwh", "einspeisung_kwh", "ueberschuss_kwh"}
    august = next(e for e in v["monate"] if e["monat"] == "2026-08")
    # F1: Überschuss (aus den Tagen) und Strom je Betriebsart erscheinen nicht — sie behalten den Wert dieser Installation.
    assert {(f["feld"], f["alt"], f["neu"]) for f in august["felder"]} == {("netzbezug_kwh", 999.5, 108.0),
                                                                         ("verbrauch_daten.ladung_kwh", 77.0, 18.0)}
    assert "Netzbezug: heute 999,5 kWh, im Vollbackup 108 kWh" in [f["text"] for f in august["felder"]]
    # Leer gegen leer ist keine Änderung (NULL, «null», leerer Text, «{}»); 0 ist ein Wert; verschiedene Werte sehen verschieden aus.
    assert [(f["feld"], f["text"]) for f in teile._felder({"notizen": None, "geprueft_gegen": "{}", "sonstige_positionen": None},
                                                          {"notizen": "", "geprueft_gegen": "null", "sonstige_positionen": "null",
                                                           "netzbezug_kwh": 0.0}, None)] == [
        ("netzbezug_kwh", "Netzbezug: heute leer, im Vollbackup 0 kWh")]
    assert teile._feld("performance_ratio", 0.5, 0.501, None, "")["text"] == "Performance Ratio: heute 0,5, im Vollbackup 0,501"
    assert [b["monat"] for b in v["bleiben"]] == ["2026-05", "2026-11"]
    assert [(g["id"], g["monate"]) for g in v["geraete_fehlen"]] == [(16, 1)] and "Heizstab" in v["geraete_fehlen"][0]["text"]
    assert [g["id"] for g in v["geraete_nur_hier"]] == [15]
    assert v["gewaehlt"] == ["2026-07", "2026-08", "2026-09"] and v["zu_tun"] is True            # L2 9.12.: Knopf frei
    texte = _texte(v)

    # Auswahl je Monat (NM-7): nur ein gleicher Monat ⇒ kein «sind gleich»-Satz, nichts geschrieben; unbekannter Monat ⇒ abgelehnt.
    vg = await _vorschau("monatswerte", k, ziel, verz, monate=["2026-10"])
    assert vg["gewaehlt"] == [] and vg["zu_tun"] is False and vg["text"].startswith("Unter den gewählten Monaten weicht keiner") and "3 andere Monate" in vg["text"]
    ng = await _hole("monatswerte", k, ziel, verz, monate=["2026-10"])
    assert ng["status"] == "nichts_zu_tun" and ng["text"] == vg["text"] and _md5(ziel) == vorher_md5
    vu = await _vorschau("monatswerte", k, ziel, verz, monate=["2030-01"])
    assert [a["code"] for a in vu["ablehnungen"]] == ["monat_unbekannt"] and vu["text"].startswith("Zurückgeholt wird nichts")
    assert (await _hole("monatswerte", k, ziel, verz, monate=["2030-01"]))["status"] == "abgelehnt" and _md5(ziel) == vorher_md5
    va = await _vorschau("monatswerte", k, ziel, verz, monate=["2026-08"])
    assert "2 weitere Monate weichen ab" in va["text"]
    texte += _texte(vg) + _texte(vu) + _texte(va)

    # Zwei Teile in derselben Sekunde (NM-4: zwei Sicherungen, keine überschrieben); dazwischen ein gescheiterter Versuch (NM-4, NM-8).
    sicherheit.ordner(verz).mkdir(parents=True, exist_ok=True)
    for alt in ("1-20261101-000000.zip", "1-20261102-000000.zip"):
        (sicherheit.ordner(verz) / alt).write_bytes(b"alt")
    abdruck = _abdruck(ziel)
    ereignisse: list = []
    from backend.core import vorhalten
    monkeypatch.setattr(vorhalten, "quell_ereignis", lambda anlage, von=None: ereignisse.append(anlage))
    erst = await _hole("monatswerte", k, ziel, verz, monate=["2026-08"])
    assert erst["status"] == "zurueckgeholt" and erst["monate"] == ["2026-08"] and ereignisse == [1], erst
    assert _zeile(ziel, "monatsdaten", "anlage_id = 1 AND jahr = 2026 AND monat = 9") is None
    namen_vor = [p.name for p in sicherheit.liste(verz)]
    stand = _abdruck(ziel)

    def _bricht(*a, **k):
        raise ValueError("Sprengsatz")

    with pytest.MonkeyPatch.context() as m:
        m.setattr(teile, "_protokoll", _bricht)
        gescheitert = await _hole("monatswerte", k, ziel, verz)
    assert gescheitert["status"] == "gescheitert" and gescheitert["text"] == teile.GESCHEITERT and _abdruck(ziel) == stand
    assert [p.name for p in sicherheit.liste(verz)] == namen_vor                                  # keine neue, keine verdrängt
    dann = await _hole("monatswerte", k, ziel, verz)
    assert dann["monate"] == ["2026-07", "2026-09"] and dann["neu_nummeriert"] == 1, dann          # September: Nummer 111 belegt
    assert namen_vor == ["1-20261101-000000.zip", "1-20261102-000000.zip", "1-20261207-093000.zip"]
    namen = [p.name for p in sicherheit.liste(verz)]                                              # erst nach dem Gelingen aufgeräumt;
    assert namen == ["1-20261102-000000.zip", "1-20261207-093000.zip", "1-20261207-093000-2.zip"]  # dieselbe Sekunde ⇒ Zähler
    texte += _texte(erst) + _texte(dann) + _texte(gescheitert)
    # Q8: in derselben Sekunde ordnet der Zähler vor der Anlage («2-…» vor «1-…-2»).
    ordnung = tmp_path / "ordnung"
    sicherheit.ordner(ordnung).mkdir(parents=True)
    for name in ("1-20261201-100000-2.zip", "2-20261201-100000.zip"):
        (sicherheit.ordner(ordnung) / name).write_bytes(b"x")
    assert [x.name for x in sicherheit.liste(ordnung)] == ["2-20261201-100000.zip", "1-20261201-100000-2.zip"]
    # Die Sicherung trägt den Stand davor (N1): im ersten Teil August mit 999,5 kWh.
    with zipfile.ZipFile(sicherheit.ordner(verz) / namen[-2]) as z:
        assert "999.5" in z.read("tabellen/monatsdaten.json").decode()

    # Zeilen = Backup samt Herkunft je Feld — mit F1: August behält Überschuss und Strom je Betriebsart dieser Installation.
    assert _prov(_zeile(ziel, "monatsdaten", "id = 113")) == _prov(_zeile(welt.pfad, "monatsdaten", "id = 113"))  # Juli: Herkunft zurück
    assert _zeile(ziel, "monatsdaten", "id = 100")["updated_at"] == "2030-01-01 00:00:00.000000"   # gleich ⇒ nicht geschrieben
    aug, aug_b = _prov(_zeile(ziel, "monatsdaten", "id = 110")), _prov(_zeile(welt.pfad, "monatsdaten", "id = 110"))
    assert aug["ueberschuss_kwh"] == 42.0 and aug["source_provenance"]["ueberschuss_kwh"]["writer"] == "hier"
    assert {k: w for k, w in aug.items() if k not in ("ueberschuss_kwh", "source_provenance")} == \
        {k: w for k, w in aug_b.items() if k not in ("ueberschuss_kwh", "source_provenance")}
    assert {k: w for k, w in aug["source_provenance"].items() if k != "ueberschuss_kwh"} == aug_b["source_provenance"]
    assert json.loads(_zeile(ziel, "investition_monatsdaten", "id = 110")["verbrauch_daten"]) == {"ladung_kwh": 18.0,
                                                                                                  "modus_strom_heizen_kwh": 5.0}
    sep = _zeile(ziel, "monatsdaten", "anlage_id = 1 AND jahr = 2026 AND monat = 9")
    assert sep["id"] != 111 and _ohne_id(_prov(sep)) == _ohne_id(_prov(_zeile(welt.pfad, "monatsdaten", "id = 111")))
    assert sep["ueberschuss_kwh"] == 1.5                                     # F1 Gegenprobe: eine fehlende Zeile kommt ganz aus dem Backup
    assert _zeile(ziel, "monatsdaten", "id = 111")["monat"] == 5 and _zeile(ziel, "monatsdaten", "id = 120") is not None
    assert _zeile(ziel, "investition_monatsdaten", "id = 121") is not None
    assert _zeile(ziel, "investition_monatsdaten", "investition_id = 16") is None              # Sprengsatz «Gerät fehlt»
    prov = _zeilen(ziel, "SELECT table_name, row_pk_json, field_name, source, old_value, new_value FROM data_provenance_log "
                         "WHERE writer = ?", (teile.WRITER,))
    # Quelle = gespeicherte Herkunft des Felds (August: «external:ha_statistics»), sonst «manual:json_backup»; alt/neu richtig herum.
    assert ("monatsdaten", json.dumps({"anlage_id": 1, "jahr": 2026, "monat": 8}), "netzbezug_kwh", "external:ha_statistics",
            "999.5", "108.0") in prov
    assert ("investition_monatsdaten", json.dumps({"investition_id": 11, "jahr": 2026, "monat": 8}), "verbrauch_daten.ladung_kwh",
            "manual:json_backup", "77.0", "18.0") in prov
    assert not [x for x in prov if x[2] in ("ueberschuss_kwh", "verbrauch_daten.modus_strom_heizen_kwh") and '"monat": 8' in x[1]]
    assert len([x for x in prov if x[1].endswith('"monat": 9}')]) > 2                            # September: jedes Feld der neuen Zeile
    nachher = _abdruck(ziel)
    assert _ohne(nachher, MW_TABELLEN) == _ohne(abdruck, MW_TABELLEN)                            # Sprengsatz: alle anderen Tabellen gleich
    assert len(nachher["activity_log"]) == len(abdruck["activity_log"]) + 2
    assert _zeilen(ziel, "PRAGMA foreign_key_check") == []
    vn = await _vorschau("monatswerte", k, ziel, verz)
    assert vn["gewaehlt"] == [] and vn["zu_tun"] is False                                          # nichts mehr zu tun
    stand = _md5(ziel)
    nichts = await _hole("monatswerte", k, ziel, verz)
    assert nichts["status"] == "nichts_zu_tun" and _md5(ziel) == stand and len(sicherheit.liste(verz)) == 3
    assert nichts["text"] == "Die Monatswerte dieser Anlage sind gleich wie im Vollbackup — es gibt nichts zurückzuholen."

    # ── M-10: weitere Anlage (Nummern 110/111 belegt, eine Zeile im August) ⇒ neue Nummern; die weitere Anlage bleibt ──
    m10 = _ziel_kopie(welt, tmp_path / "m10.db", "DELETE FROM monatsdaten WHERE id IN (110, 111)",
                      "DELETE FROM investition_monatsdaten WHERE id IN (110, 111)",
                      ("monatsdaten", 200, {"id": 110, "monat": 3}), ("investition_monatsdaten", 200, {"id": 111, "monat": 3}),
                      ("monatsdaten", 200, {"id": 140, "monat": 8}),                                # Anlage 2, derselbe Monat
                      ("investition_monatsdaten", 112, {"id": 130, "monat": 9}),   # Gerät 16, September: das Backup trägt keinen
                      # R1: Gerät 16, Juli (nicht im Backup) mit Strom je Betriebsart und einem übrigen Wert ⇒ behält nur den Strom;
                      #     Oktober nur mit Strom je Betriebsart ⇒ bleibt, der Monat ist «gleich»
                      ("investition_monatsdaten", 112, {"id": 131, "monat": 7, "verbrauch_daten": json.dumps(
                          {"ladung_kwh": 4.0, "modus_strom_heizen_kwh": 3.0}), "source_provenance": json.dumps(
                          {"verbrauch_daten.modus_strom_heizen_kwh": {"source": "auto:kanal_tag"}, "verbrauch_daten.ladung_kwh": {}}),
                          **NUR_VERBRAUCH, "einsparung_monat_euro": 12.5, "co2_einsparung_kg": 3.0}),
                      ("investition_monatsdaten", 112, {"id": 132, "monat": 10, "verbrauch_daten": json.dumps(
                          {"modus_strom_heizen_kwh": 2.0, "modus_abdeckung_h": 24}), "source_provenance": "{}", **NUR_VERBRAUCH}))
    weitere_vorher = _zeilen(m10, "SELECT * FROM monatsdaten WHERE anlage_id = 2 ORDER BY id")
    km = await _bereit(eine1, m10, verz)
    vm = await _vorschau("monatswerte", km, m10, verz)
    assert vm["lage"]["code"] == "ersetzen_bei_weiteren" and vm["nummern_text"]
    assert vm["gewaehlt"] == ["2026-07", "2026-08", "2026-09"] and {e["monat"]: e["zustand"] for e in vm["monate"]}["2026-10"] == "gleich"
    jul = next(e for e in vm["monate"] if e["monat"] == "2026-07")
    assert jul["gekuerzt"] == ["Heizstab"] and "es behält nur die Werte, die eedc aus den Tagen bildet" in jul["text"]
    assert [(f["feld"], f["alt"], f["neu"]) for f in jul["felder"]] == [("co2_einsparung_kg", 3.0, None), ("einsparung_monat_euro", 12.5, None),
                                                                       ("verbrauch_daten.ladung_kwh", 4.0, None)]
    sep = next(e for e in vm["monate"] if e["monat"] == "2026-09")
    assert sep["entfallen"] == ["Heizstab"] and "Für «Heizstab» trägt das Vollbackup in diesem Monat keine Werte" in sep["text"]
    assert any(f["feld"] == "verbrauch_daten.ladung_kwh" and f["neu"] is None and f["label"].startswith("Heizstab · ") for f in sep["felder"])
    ereignisse.clear()

    def _raeumen_wirft(*a, **k):
        raise OSError("Sprengsatz nach dem Commit")

    def _verwerfen_wirft(anlage, von=None):
        ereignisse.append(anlage)
        raise RuntimeError("Sprengsatz nach dem Commit")

    with pytest.MonkeyPatch.context() as m:                             # R3: Fehler nach dem Commit ändern «zurückgeholt» nicht
        m.setattr(sicherheit, "raeume", _raeumen_wirft)
        m.setattr(vorhalten, "quell_ereignis", _verwerfen_wirft)
        em = await _hole("monatswerte", km, m10, verz)
    assert em["status"] == "zurueckgeholt" and em["neu_nummeriert"] == 6, em          # 3 Anlagen- (Juli dazu), 3 Gerätezeilen
    assert ereignisse == [1]                                                          # vorgehaltene Antworten trotzdem verworfen
    assert json.loads(_zeile(m10, "investition_monatsdaten", "id = 131")["verbrauch_daten"]) == {"modus_strom_heizen_kwh": 3.0}
    gekuerzt = _zeile(m10, "investition_monatsdaten", "id = 131")                  # X9: die übrigen Spalten behält sie nicht
    assert (gekuerzt["einsparung_monat_euro"], gekuerzt["co2_einsparung_kg"]) == (None, None), gekuerzt
    assert sorted(_zeilen(m10, "SELECT field_name, old_value, new_value FROM data_provenance_log WHERE writer = ? AND row_pk_json = ?",
                          (teile.WRITER, json.dumps({"investition_id": 16, "jahr": 2026, "monat": 7})))) == [
        ("co2_einsparung_kg", "3.0", None), ("einsparung_monat_euro", "12.5", None), ("verbrauch_daten.ladung_kwh", "4.0", None)]  # X10
    assert json.loads(_zeile(m10, "investition_monatsdaten", "id = 131")["source_provenance"]) == {
        "verbrauch_daten.modus_strom_heizen_kwh": {"source": "auto:kanal_tag"}}
    assert json.loads(_zeile(m10, "investition_monatsdaten", "id = 132")["verbrauch_daten"]) == {"modus_strom_heizen_kwh": 2.0,
                                                                                                  "modus_abdeckung_h": 24}
    assert _zeilen(m10, "SELECT * FROM monatsdaten WHERE anlage_id = 2 ORDER BY id") == weitere_vorher
    for monat in (8, 9):
        neu = _zeile(m10, "monatsdaten", "anlage_id = 1 AND jahr = 2026 AND monat = ?", (monat,))
        quelle = _zeile(welt.pfad, "monatsdaten", "anlage_id = 1 AND jahr = 2026 AND monat = ?", (monat,))
        assert neu["id"] not in (110, 111) and _ohne_id(_prov(neu)) == _ohne_id(_prov(quelle))
    assert _zeile(m10, "investition_monatsdaten", "investition_id = 16 AND monat = 8") is not None   # Gegenprobe zu NM-6: dasselbe Gerät
    assert _zeile(m10, "investition_monatsdaten", "investition_id = 16 AND monat = 9") is None
    assert ("investition_monatsdaten", json.dumps({"investition_id": 16, "jahr": 2026, "monat": 9}), "__row__") in [
        x[:3] for x in _zeilen(m10, "SELECT table_name, row_pk_json, field_name FROM data_provenance_log WHERE writer = ?", (teile.WRITER,))]
    assert _zeilen(m10, "PRAGMA foreign_key_check") == []
    texte += _texte(vm) + _texte(em)

    # X11: eine Gerätezeile nur hier ohne jeden Wert (Oktober, Gerät 16) macht den Monat «anders» — sie entfällt, genannt.
    leer16 = _ziel_kopie(welt, tmp_path / "leer16.db", ("investition_monatsdaten", 112, {
        "id": 132, "monat": 10, "verbrauch_daten": "{}", "source_provenance": "{}", **NUR_VERBRAUCH}))
    kl = await _bereit(eine1, leer16, verz)
    vl = await _vorschau("monatswerte", kl, leer16, verz)
    okt = next(e for e in vl["monate"] if e["monat"] == "2026-10")
    assert vl["gewaehlt"] == ["2026-10"] and (okt["zustand"], okt["entfallen"], okt["felder"]) == ("anders", ["Heizstab"], []), okt
    assert (await _hole("monatswerte", kl, leer16, verz))["status"] == "zurueckgeholt"
    assert _zeile(leer16, "investition_monatsdaten", "id = 132") is None
    texte += _texte(vl)

    # ── NM-6: unter Nummer 16 steht hier ein anderes Gerät (anderes Anlegedatum bzw. andere Art) ⇒ nichts geschrieben, genannt ──
    for name, schritt in (("datum", "UPDATE investitionen SET created_at = '2026-12-01 08:00:00.000000' WHERE id = 16"),
                          ("art", "UPDATE investitionen SET typ = 'speicher' WHERE id = 16"),
                          ("datum-leer", "UPDATE investitionen SET created_at = '' WHERE id = 16")):          # Q19: eine Seite leer
        anders = _ziel_kopie(welt, tmp_path / f"anders-{name}.db", "DELETE FROM investition_monatsdaten WHERE investition_id = 16",
                             schritt, "UPDATE monatsdaten SET netzbezug_kwh = 1 WHERE id = 110")
        ka = await _bereit(eine1, anders, verz)
        vx = await _vorschau("monatswerte", ka, anders, verz)
        assert [g["id"] for g in vx["geraete_fehlen"]] == [16] and teile.ANDERES_GERAET in vx["geraete_fehlen"][0]["text"], name
        assert vx["geraete_nur_hier"] == [], name                    # Q17: ein anderes Gerät derselben Nummer steht nicht doppelt da
        assert (await _hole("monatswerte", ka, anders, verz))["status"] == "zurueckgeholt"
        assert _zeile(anders, "investition_monatsdaten", "investition_id = 16") is None, name
        texte += _texte(vx)

    # Q18: eine Unterbrechung (keine «Exception») läuft durch — die eigene Sicherung ist dann wieder weg.
    class _Abbruch(BaseException):
        pass

    def _abbruch(*a, **k):
        raise _Abbruch()

    abbr = _ziel_kopie(welt, tmp_path / "abbruch.db", "UPDATE monatsdaten SET netzbezug_kwh = 1 WHERE id = 110")
    kb = await _bereit(eine1, abbr, verz)
    stand, sicherungen = _md5(abbr), [x.name for x in sicherheit.liste(verz)]
    with pytest.MonkeyPatch.context() as m:
        m.setattr(teile, "_protokoll", _abbruch)
        with pytest.raises(_Abbruch):
            await _hole("monatswerte", kb, abbr, verz)
    assert [x.name for x in sicherheit.liste(verz)] == sicherungen and _md5(abbr) == stand

    # ── Ablehnungen: andere Zeitzone, anderer Migrationsstand, neuere Version, Anlage fehlt, wartender Auftrag ──
    vz = await _vorschau("monatswerte", k, ziel, verz, zeitzone=LONDON)
    assert not vz["moeglich"] and [a["code"] for a in vz["ablehnungen"]] == ["zeitzone"]
    stand = _md5(ziel)
    assert (await _hole("monatswerte", k, ziel, verz, zeitzone=LONDON))["status"] == "abgelehnt" and _md5(ziel) == stand
    alt = _ziel_kopie(welt, tmp_path / "alt.db", "DELETE FROM migrations WHERE name = 'etappe_3c_p2_counter_hourly_backward'")
    va = await _vorschau("monatswerte", await _bereit(eine1, alt, verz), alt, verz)
    assert [a["code"] for a in va["ablehnungen"]] == ["aelterer_stand"] and "ganze Vollbackup" in va["ablehnungen"][0]["text"]
    neuer = _umbau(eine1, kopf=lambda kp: kp.update(eedc_version="99.0.0"))
    vn = await _vorschau("monatswerte", await _bereit(neuer, ziel, verz), ziel, verz)
    assert "version_neuer" in [a["code"] for a in vn["ablehnungen"]]
    ohne = _ziel_kopie(welt, tmp_path / "ohne.db", "DELETE FROM anlagen WHERE id = 1")
    vo = await _vorschau("monatswerte", await _bereit(eine1, ohne, verz), ohne, verz)
    assert [a["code"] for a in vo["ablehnungen"]] == ["anlage_fehlt"] and "monate" not in vo
    auftrag._schreibe_json(auftrag._pfade(verz)[1], {"auftrag": "x", "buehne": k, "bestaetigt": JETZT_TEIL.isoformat(),
                                                    "eedc_version": APP_VERSION, "versuche": 0})
    monkeypatch.setattr(auftrag, "UHR", lambda: JETZT_TEIL)
    vw = await _vorschau("monatswerte", k, ziel, verz)
    assert "laeuft_schon" in [a["code"] for a in vw["ablehnungen"]]
    auftrag._pfade(verz)[1].unlink()
    texte += _texte(vz) + _texte(va) + _texte(vo) + _texte(vn)
    assert not _sauber(texte), _sauber(texte)


# ─── Infothek mit Foto ───────────────────────────────────────────────────────────────────────────────────────────

def _welt_infothek(welt: BackupWelt) -> None:
    """Anlage 1: Eintrag 101 (zwei Dateien, Verknüpfung Gerät 11), dazu Eintrag 102 mit Ansprechpartner 101, Gerät 16 und
    Verknüpfung zu Gerät 16, einer Datei 103."""
    _welt_vorbereiten(welt)
    con = sqlite3.connect(welt.pfad)
    _kopiere_zeile(con, "investitionen", 11, {"id": 16, "typ": "sonstiges", "bezeichnung": "Heizstab", "parameter": "{}"})
    _kopiere_zeile(con, "infothek_eintraege", 101, {"id": 102, "bezeichnung": "Hausmeister", "kategorie": "ansprechpartner",
                                                    "ansprechpartner_id": 101, "investition_id": 16,
                                                    "created_at": "2026-10-04 08:00:00.000000"})
    _kopiere_zeile(con, "infothek_dateien", 101, {"id": 103, "eintrag_id": 102, "dateiname": "karte.pdf"})
    con.execute("INSERT INTO infothek_investition (id, infothek_eintrag_id, investition_id) VALUES (103, 102, 16)")
    con.commit()
    con.close()


async def test_infothek_und_foto(voll_backup_welt, tmp_path):
    welt = voll_backup_welt
    _welt_infothek(welt)
    eine1 = _backup(welt, 1)
    verz = tmp_path / "daten"
    nach_dem_backup = (
        "DELETE FROM anlagen WHERE id = 2",
        "UPDATE infothek_eintraege SET bezeichnung = 'Stromvertrag (neu benannt)' WHERE id = 101",
        "DELETE FROM infothek_dateien WHERE id = 102",
        ("infothek_dateien", 101, {"id": 160, "dateiname": "später.pdf", "created_at": "2026-11-20 10:00:00.000000"}),
        "DELETE FROM infothek_dateien WHERE eintrag_id = 102", "DELETE FROM infothek_investition WHERE infothek_eintrag_id = 102",
        "DELETE FROM infothek_eintraege WHERE id = 102",
        ("infothek_eintraege", 101, {"id": 102, "bezeichnung": "anderer Eintrag", "created_at": "2026-11-21 10:00:00.000000"}),
        ("infothek_eintraege", 101, {"id": 150, "bezeichnung": "nach dem Backup", "created_at": "2026-11-20 10:00:00.000000"}),
        "UPDATE anlage_foto SET daten = X'00FF', dateiname = 'neu.jpg' WHERE anlage_id = 1",
        "DELETE FROM investitionen WHERE id = 16",
        ("investitionen", 11, {"id": 15, "typ": "sonstiges", "bezeichnung": "Gaszähler", "parameter": "{}"}),
        "INSERT INTO infothek_investition (id, infothek_eintrag_id, investition_id) VALUES (170, 101, 15)",   # nur hier verknüpft
    )
    ziel = _ziel_kopie(welt, tmp_path / "einzig.db", *nach_dem_backup)
    k = await _bereit(eine1, ziel, verz)
    v = await _vorschau("infothek", k, ziel, verz)
    assert v["moeglich"] and v["zu_tun"] is True, v["ablehnungen"]
    assert {e["id"]: e["zustand"] for e in v["eintraege"]} == {101: "ersetzt", 102: "neu"}       # 102 hier: ein anderer Eintrag
    assert [e["id"] for e in v["bleiben"]] == [102, 150] and v["foto"]["zustand"] == "ersetzt"
    assert [(x["eintrag"], x["geraet"]) for x in v["verknuepfungen_entfallen"]] == [(102, 16)]
    ersetzt = next(e for e in v["eintraege"] if e["id"] == 101)                                   # NM-5: was nur hier steht, entfällt
    assert ersetzt["entfaellt"] == {"dateien": ["später.pdf"], "verknuepfungen": ["Gaszähler"]}
    assert ersetzt["text"] == ("«Stromvertrag 1» (2 Dateien): ersetzt den Eintrag «Stromvertrag (neu benannt)» dieser Installation durch "
                               "den Stand des Vollbackups. Dabei entfallen 1 Datei «später.pdf» und die Verknüpfung mit «Gaszähler», "
                               "die nur hier stehen.")
    abdruck = _abdruck(ziel)
    e = await _hole("infothek", k, ziel, verz)
    assert e["status"] == "zurueckgeholt" and e["eintraege"] == 2 and e["neu_nummeriert"] == 1 and e["foto"] == "ersetzt", e
    neu = e["nummern"]["102"]
    assert neu not in (101, 102, 150) and e["nummern"]["101"] == 101
    assert _zeile(ziel, "infothek_eintraege", "id = 101") == _zeile(welt.pfad, "infothek_eintraege", "id = 101")
    soll_102 = {**_zeile(welt.pfad, "infothek_eintraege", "id = 102"), "id": neu, "investition_id": None}   # Gerät 16 fehlt
    assert _zeile(ziel, "infothek_eintraege", "id = ?", (neu,)) == soll_102 and soll_102["ansprechpartner_id"] == 101
    assert _zeile(ziel, "infothek_eintraege", "id = 102")["bezeichnung"] == "anderer Eintrag"          # N19: bleibt
    dateien = _zeilen(ziel, "SELECT id, eintrag_id, dateiname, daten FROM infothek_dateien WHERE eintrag_id IN (101, ?) ORDER BY id", (neu,))
    assert [(d[0], d[1], d[2]) for d in dateien] == [(101, 101, "vertrag.pdf"), (102, 101, "zähler.jpg"), (103, neu, "karte.pdf")]
    assert dateien[0][3] == PDF and dateien[1][3] == FOTO
    assert _zeilen(ziel, "SELECT infothek_eintrag_id, investition_id FROM infothek_investition ORDER BY id") == [(101, 11)]
    assert _zeile(ziel, "infothek_eintraege", "id = 150") is not None
    assert _zeile(ziel, "anlage_foto", "anlage_id = 1") == _zeile(welt.pfad, "anlage_foto", "anlage_id = 1")
    nachher = _abdruck(ziel)
    assert _ohne(nachher, I_TABELLEN) == _ohne(abdruck, I_TABELLEN) and _zeilen(ziel, "PRAGMA foreign_key_check") == []
    assert [p.name[:2] for p in sicherheit.liste(verz)] == ["1-"]
    texte = _texte(v) + _texte(e)
    # NM-2/NM-3: der zweite und dritte Lauf finden alles gleich — auch den neu nummerierten Eintrag und den ohne Geräte-Verknüpfung.
    for _ in range(2):
        stand = _md5(ziel)
        v2 = await _vorschau("infothek", k, ziel, verz)
        assert {x["id"]: x["zustand"] for x in v2["eintraege"]} == {101: "gleich", 102: "gleich"}, v2["eintraege"]
        assert v2["zu_tun"] is False and v2["text"].endswith("es gibt nichts zurückzuholen.")    # L2 9.12.: Knopf gesperrt
        assert (await _hole("infothek", k, ziel, verz))["status"] == "nichts_zu_tun" and _md5(ziel) == stand
    assert _zeilen(ziel, "SELECT COUNT(*) FROM infothek_eintraege WHERE anlage_id = 1") == [(4,)] and len(sicherheit.liste(verz)) == 1

    # ── andere Anlage mit derselben Nummer: nur mit Bestätigung ──
    fremd = _ziel_kopie(welt, tmp_path / "fremd.db", "UPDATE anlagen SET created_at = '2025-01-01 10:00:00.000000' WHERE id = 1",
                        "UPDATE infothek_eintraege SET notizen = 'geändert' WHERE id = 101")
    kf = await _bereit(eine1, fremd, verz)
    vf = await _vorschau("infothek", kf, fremd, verz)
    # Entscheid Gernot 8.12.2026 (N2-4): kein Teil in eine andere Anlage — abgelehnt, nichts geschrieben, keine Sicherung; Monatswerte ebenso.
    assert [x["code"] for x in vf["ablehnungen"]] == ["andere_anlage"] and "eintraege" not in vf
    assert vf["ablehnungen"][0]["text"] == (
        "Die Anlage im Vollbackup («Haus 1 Süd», angelegt am 03.10.2026) ist nicht die Anlage «Haus 1 Süd» dieser Installation, auch "
        "wenn sie dieselbe Nummer trägt — die Infothek mit dem Foto lässt sich nur in die Anlage zurückholen, aus der das Vollbackup "
        "stammt. Um den Stand des Vollbackups zu bekommen, spiele das ganze Vollbackup zurück (Einstellungen → System → Backup).")
    stand, sicherungen = _md5(fremd), [x.name for x in sicherheit.liste(verz)]
    for teil in ("infothek", "monatswerte"):
        assert (await _hole(teil, kf, fremd, verz))["status"] == "abgelehnt", teil
    assert _md5(fremd) == stand and [x.name for x in sicherheit.liste(verz)] == sicherungen

    # ── M-10: weitere Anlage belegt die Nummern 101 und 102 ⇒ geschlossen neu nummeriert; Ansprechpartner folgt (N3); drei Läufe ──
    m10 = _ziel_kopie(welt, tmp_path / "m10.db", "DELETE FROM infothek_dateien WHERE eintrag_id IN (101, 102)",
                      "DELETE FROM infothek_investition WHERE infothek_eintrag_id IN (101, 102)",
                      "DELETE FROM infothek_eintraege WHERE id IN (101, 102)",
                      ("infothek_eintraege", 201, {"id": 101}), ("infothek_eintraege", 201, {"id": 102}),
                      ("infothek_dateien", 201, {"id": 103, "eintrag_id": 102}))
    zweite_vorher = _zeilen(m10, "SELECT * FROM infothek_eintraege WHERE anlage_id = 2 ORDER BY id")
    km = await _bereit(eine1, m10, verz)
    em = await _hole("infothek", km, m10, verz)
    assert em["status"] == "zurueckgeholt" and em["neu_nummeriert"] == 7, em      # 2 Einträge, 3 Dateien, 2 Verknüpfungen (Gerät 16 hier)
    n101, n102 = em["nummern"]["101"], em["nummern"]["102"]
    assert {n101, n102}.isdisjoint({101, 102, 103})
    assert _zeilen(m10, "SELECT dateiname FROM infothek_dateien WHERE eintrag_id = ?", (n102,)) == [("karte.pdf",)]
    assert _zeilen(m10, "SELECT ansprechpartner_id FROM infothek_eintraege WHERE id = ?", (n102,)) == [(n101,)]
    assert _zeilen(m10, "SELECT * FROM infothek_eintraege WHERE anlage_id = 2 ORDER BY id") == zweite_vorher
    for _ in range(2):
        stand = _md5(m10)
        assert (await _hole("infothek", km, m10, verz))["status"] == "nichts_zu_tun" and _md5(m10) == stand
    assert _zeilen(m10, "SELECT COUNT(*) FROM infothek_eintraege WHERE anlage_id = 1") == [(2,)]
    assert _zeilen(m10, "PRAGMA foreign_key_check") == []
    texte += _texte(vf) + _texte(em)

    # ── Gerät anderer Art bzw. anderes Gerät derselben Nummer (NM-6, NM-7): die Verknüpfung entfällt, genannt ──
    art = _ziel_kopie(welt, tmp_path / "art.db", "UPDATE investitionen SET created_at = '2026-12-01 08:00:00.000000' WHERE id = 16")
    va = await _vorschau("infothek", await _bereit(eine1, art, verz), art, verz)
    assert [x["geraet"] for x in va["verknuepfungen_entfallen"]] == [16]
    assert teile.ANDERES_GERAET in va["verknuepfungen_entfallen"][0]["text"]
    art102 = next(x for x in va["eintraege"] if x["id"] == 102)
    assert art102["zustand"] == "ersetzt"                                               # die Verknüpfung hier wird entfernt
    assert art102["entfaellt"]["verknuepfungen"] == ["Heizstab"], art102                 # M25: … und «entfällt» nennt sie
    texte += _texte(va)

    # ── R2: drei Einträge mit demselben Anlegedatum; ein fremder Eintrag mit demselben Anlegedatum und derselben Bezeichnung, aber
    #    anderer Kategorie, wird nie überschrieben; Wiederholung ohne Duplikat; «ersetzt» nur bei eindeutigem Treffer ──
    c0 = "2026-07-18 05:26:22"
    mehr = tmp_path / "quelle-mehrfach.db"
    shutil.copy(welt.pfad, mehr)
    con = sqlite3.connect(mehr)
    for nr, bez, kat, ap in ((104, "Stromtarif", "stromvertrag", 105), (105, "Rechnung", "versicherung", None),
                             (106, "Rechnung", "wartungsvertrag", None)):
        _kopiere_zeile(con, "infothek_eintraege", 101, {"id": nr, "bezeichnung": bez, "kategorie": kat, "ansprechpartner_id": ap,
                                                        "investition_id": None, "created_at": c0})
    con.commit()
    con.close()
    backup_mehr = _backup(BackupWelt(mehr, welt.daten_verz), 1)
    zm = tmp_path / "ziel-mehrfach.db"
    shutil.copy(mehr, zm)
    con = sqlite3.connect(zm)
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("DELETE FROM anlagen WHERE id = 2")
    con.execute("UPDATE infothek_eintraege SET ansprechpartner_id = NULL WHERE ansprechpartner_id = 105")
    con.execute("DELETE FROM infothek_eintraege WHERE id = 105")
    _kopiere_zeile(con, "infothek_eintraege", 101, {"id": 105, "bezeichnung": "fremd", "created_at": "2026-12-01 10:00:00.000000"})
    con.execute("UPDATE infothek_eintraege SET ansprechpartner_id = 105 WHERE id = 104")     # R2c: zeigt hier auf den fremden 105
    _kopiere_zeile(con, "infothek_eintraege", 101, {"id": 120, "bezeichnung": "Rechnung", "kategorie": "sonstiges",
                                                    "ansprechpartner_id": None, "investition_id": None, "created_at": c0})
    con.commit()
    con.close()
    fremde = [_zeile(zm, "infothek_eintraege", "id = ?", (i,)) for i in (105, 120)]
    kmz = await _bereit(backup_mehr, zm, verz)
    v1 = await _vorschau("infothek", kmz, zm, verz)
    assert {x["id"]: x["zustand"] for x in v1["eintraege"] if x["id"] >= 104} == {104: "ersetzt", 105: "neu", 106: "gleich"}
    e1 = await _hole("infothek", kmz, zm, verz)
    n5 = e1["nummern"]["105"]
    assert n5 not in (105, 120) and _zeile(zm, "infothek_eintraege", "id = 104")["ansprechpartner_id"] == n5
    assert [_zeile(zm, "infothek_eintraege", "id = ?", (i,)) for i in (105, 120)] == fremde
    for _ in range(2):                                                       # Wiederholung: inhaltsgleich ⇒ «gleich», kein Duplikat
        stand = _md5(zm)
        assert (await _hole("infothek", kmz, zm, verz))["status"] == "nichts_zu_tun" and _md5(zm) == stand
    assert _zeilen(zm, "SELECT COUNT(*) FROM infothek_eintraege WHERE created_at = ?", (c0,)) == [(4,)]
    con = sqlite3.connect(zm)                                                # der Anwender legt an die Kopie eine Datei
    _kopiere_zeile(con, "infothek_dateien", 101, {"id": 180, "eintrag_id": n5, "dateiname": "eigene.pdf"})
    con.commit()
    con.close()
    v4 = await _vorschau("infothek", kmz, zm, verz)
    r = next(x for x in v4["eintraege"] if x["id"] == 105)
    assert (r["zustand"], r["hier"], r["entfaellt"]["dateien"]) == ("ersetzt", n5, ["eigene.pdf"])
    assert "ersetzt den Eintrag «Rechnung» dieser Installation" in r["text"]
    assert (await _hole("infothek", kmz, zm, verz))["status"] == "zurueckgeholt"
    assert [_zeile(zm, "infothek_eintraege", "id = ?", (i,)) for i in (105, 120)] == fremde
    assert _zeile(zm, "infothek_eintraege", "id = ?", (n5,))["kategorie"] == "versicherung"
    con = sqlite3.connect(zm)                                                # X20: 104 hier geändert ⇒ geschrieben; sein Verweis folgt
    con.execute("UPDATE infothek_eintraege SET notizen = 'hier geändert' WHERE id = 104")   # der Wiedererkennung von 105 (gleich, n5)
    con.commit()
    con.close()
    v5 = await _vorschau("infothek", kmz, zm, verz)
    assert {x["id"]: (x["zustand"], x["hier"]) for x in v5["eintraege"] if x["id"] in (104, 105)} == {104: ("ersetzt", 104), 105: ("gleich", n5)}
    assert (await _hole("infothek", kmz, zm, verz))["status"] == "zurueckgeholt"
    assert _zeile(zm, "infothek_eintraege", "id = 104") == {**_zeile(mehr, "infothek_eintraege", "id = 104"), "ansprechpartner_id": n5}
    assert [_zeile(zm, "infothek_eintraege", "id = ?", (i,)) for i in (105, 120)] == fremde
    # K2/R2b: zwei Einträge mit demselben Anlegedatum, derselben Bezeichnung und Kategorie, beide neu nummeriert — die Wiederholung
    # erkennt sie am Inhalt; ist einer hier verändert und der andere fehlt, ist kein Treffer eindeutig ⇒ beide kommen hinzu.
    zwei = tmp_path / "quelle-zwei.db"
    shutil.copy(mehr, zwei)
    con = sqlite3.connect(zwei)
    con.execute("UPDATE infothek_eintraege SET kategorie = 'versicherung', notizen = 'eins' WHERE id = 105")
    con.execute("UPDATE infothek_eintraege SET kategorie = 'versicherung', notizen = 'zwei' WHERE id = 106")
    con.commit()
    con.close()
    backup_zwei = _backup(BackupWelt(zwei, welt.daten_verz), 1)
    zz = tmp_path / "ziel-zwei.db"
    shutil.copy(zwei, zz)
    con = sqlite3.connect(zz)
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("UPDATE infothek_eintraege SET ansprechpartner_id = NULL")
    con.execute("DELETE FROM infothek_eintraege WHERE id IN (105, 106)")
    for i in (105, 106):
        _kopiere_zeile(con, "infothek_eintraege", 201, {"id": i})                    # die weitere Anlage belegt beide Nummern
    con.commit()
    con.close()
    kz = await _bereit(backup_zwei, zz, verz)
    ez1 = await _hole("infothek", kz, zz, verz)
    n5, n6 = ez1["nummern"]["105"], ez1["nummern"]["106"]
    for _ in range(2):
        assert (await _hole("infothek", kz, zz, verz))["status"] == "nichts_zu_tun"
    assert _zeilen(zz, "SELECT COUNT(*) FROM infothek_eintraege WHERE anlage_id = 1 AND bezeichnung = 'Rechnung'") == [(2,)]
    con = sqlite3.connect(zz)
    con.execute("UPDATE infothek_eintraege SET notizen = 'hier geändert' WHERE id = ?", (n5,))
    con.execute("DELETE FROM infothek_eintraege WHERE id = ?", (n6,))
    con.commit()
    con.close()
    vz2 = await _vorschau("infothek", kz, zz, verz)
    assert {x["id"]: x["zustand"] for x in vz2["eintraege"] if x["id"] in (105, 106)} == {105: "neu", 106: "neu"}
    texte += _texte(v1) + _texte(v4) + _texte(vz2)

    # ── Z1: zwei in jeder Angabe gleiche Dateien an einem Eintrag zählen als zwei (Menge mit Häufigkeit); dazu H2, H3, H8 ──
    dopp = tmp_path / "quelle-doppelt.db"
    shutil.copy(welt.pfad, dopp)
    con = sqlite3.connect(dopp)
    _kopiere_zeile(con, "infothek_dateien", 101, {"id": 190})                  # «vertrag.pdf» zweimal an 101
    con.commit()
    con.close()
    kd_backup = _backup(BackupWelt(dopp, welt.daten_verz), 1)
    zd = tmp_path / "ziel-doppelt.db"
    shutil.copy(dopp, zd)
    kd = await _bereit(kd_backup, zd, verz)

    SP_DATEI = ", ".join(teile_infothek._DATEI_GLEICH)

    async def _e101(*schritte) -> dict:
        con = sqlite3.connect(zd)
        for schritt in schritte:
            con.execute(*schritt) if isinstance(schritt, tuple) else con.execute(schritt)
        con.commit()
        con.close()
        return next(x for x in (await _vorschau("infothek", kd, zd, verz))["eintraege"] if x["id"] == 101)

    assert (await _e101())["zustand"] == "gleich"                                         # vorher: jeder Lauf «ersetzt»
    stand = _md5(zd)
    assert (await _hole("infothek", kd, zd, verz))["status"] == "nichts_zu_tun" and _md5(zd) == stand
    dc = await _e101("UPDATE infothek_dateien SET dateiname = 'nur-hier.pdf' WHERE id = 190")    # Dc: gleich viele, nicht gleich
    assert (dc["zustand"], dc["entfaellt"]["dateien"]) == ("ersetzt", ["nur-hier.pdf"]), dc
    drei = await _e101("UPDATE infothek_dateien SET dateiname = 'vertrag.pdf' WHERE id = 190",
                       f"INSERT INTO infothek_dateien (id, eintrag_id, {SP_DATEI}) SELECT 191, eintrag_id, {SP_DATEI} FROM infothek_dateien "
                       "WHERE id = 101")                                                 # hier dreimal, im Backup zweimal
    assert (drei["zustand"], drei["entfaellt"]["dateien"]) == ("ersetzt", ["vertrag.pdf"]), drei
    inhalt = await _e101("DELETE FROM infothek_dateien WHERE id = 191",
                         ("UPDATE infothek_dateien SET daten = ? WHERE id = 102", (b"anders",)))     # H3: nur der Inhalt anders
    assert (inhalt["zustand"], inhalt["entfaellt"]["dateien"]) == ("ersetzt", ["zähler.jpg"]), inhalt
    link = await _e101(("UPDATE infothek_dateien SET daten = ? WHERE id = 102", (FOTO,)),
                       "DELETE FROM infothek_investition WHERE infothek_eintrag_id = 101")         # H2: Verknüpfung fehlt hier
    assert (link["zustand"], link["entfaellt"]) == ("ersetzt", {"dateien": [], "verknuepfungen": []}), link
    assert (await _hole("infothek", kd, zd, verz))["status"] == "zurueckgeholt"
    assert _zeilen(zd, "SELECT dateiname FROM infothek_dateien WHERE eintrag_id = 101 ORDER BY id") == [
        ("vertrag.pdf",), ("zähler.jpg",), ("vertrag.pdf",)]
    assert (await _hole("infothek", kd, zd, verz))["status"] == "nichts_zu_tun"

    # ── Backup ohne Foto ⇒ das heutige bleibt; alles andere gleich ⇒ nichts zu tun ──
    ohne_foto = tmp_path / "quelle-ohne-foto.db"
    shutil.copy(welt.pfad, ohne_foto)
    con = sqlite3.connect(ohne_foto)
    con.execute("DELETE FROM anlage_foto WHERE anlage_id = 1")
    con.commit()
    con.close()
    kb = await _bereit(_backup(BackupWelt(ohne_foto, welt.daten_verz), 1), ziel, verz)
    vb = await _vorschau("infothek", kb, ziel, verz)
    assert vb["foto"]["zustand"] == "bleibt" and "das heutige bleibt" in vb["foto"]["text"]
    foto_vorher = _zeile(ziel, "anlage_foto", "anlage_id = 1")
    assert (await _hole("infothek", kb, ziel, verz))["status"] == "nichts_zu_tun"
    assert _zeile(ziel, "anlage_foto", "anlage_id = 1") == foto_vorher

    # ── Sprengsatz: ein Verweis ohne Ziel, den das Zurückholen anlegte ⇒ Rollback, nichts geändert, keine Sicherung übrig ──
    def _kaputt(con, n, nummern, erkannt=None):
        con.execute("UPDATE main.infothek_eintraege SET ansprechpartner_id = 9999 WHERE id = ?", (next(iter(nummern.values())),))
        return 0

    kaputt = _ziel_kopie(welt, tmp_path / "kaputt.db", "DELETE FROM infothek_dateien WHERE eintrag_id = 102",
                         "DELETE FROM infothek_investition WHERE infothek_eintrag_id = 102", "DELETE FROM infothek_eintraege WHERE id = 102")
    kk = await _bereit(eine1, kaputt, verz)
    stand, sicherungen = _abdruck(kaputt), [p.name for p in sicherheit.liste(verz)]
    with pytest.MonkeyPatch.context() as m:
        m.setattr(teile_infothek, "_i_ansprechpartner", _kaputt)
        ek = await _hole("infothek", kk, kaputt, verz)
    assert ek["status"] == "gescheitert" and ek["text"] == teile.GESCHEITERT and _abdruck(kaputt) == stand
    assert [p.name for p in sicherheit.liste(verz)] == sicherungen
    texte += _texte(vb) + _texte(ek)
    assert not _sauber(texte), _sauber(texte)


# ─── Wiedererkennung der Infothek-Einträge: Eigenschaften über viele kleine Lagen (Korrektur-Runde 4) ─────────────

#: Kleine Wertemengen, damit sich Anlegedatum, Bezeichnung, Kategorie und Inhalt oft teilen.
_DATEN, _BEZ, _KAT, _INHALT = ("d1", "d2", "d3"), ("Rechnung", "Vertrag"), ("sonstiges", "ansprechpartner"), ("x", "y")
_SPALTEN = ("created_at", "bezeichnung", "kategorie", "inhalt")


def _sim_plan(bk: dict, t: dict, erkenne=None) -> tuple[dict, dict]:
    """Die Wiedererkennung des Produkts auf einer Lage ohne Datenbank: ``bk`` = Einträge der Anlage im Backup, ``t`` = alle Einträge
    hier (``anlage`` 1 = die zurückgeholte). Inhaltsgleich wie ``_eintrag_gleich`` (Spalten, Verweis über ``_soll_verweis``)."""
    ez = {i: z for i, z in t.items() if z["anlage"] == 1}
    ez_t, ids = {(i,): z for i, z in ez.items()}, set(bk)

    def gleich(eid: int, i: int, erkannt: dict) -> bool:
        b, z = bk[eid], ez[i]
        return all(z[s] == b[s] for s in _SPALTEN) and z["asp"] == teile_infothek._soll_verweis(b["asp"], erkannt, ez_t, ids)

    erkannt = (erkenne or teile_infothek._erkenne)(bk, ez, gleich)
    return erkannt, {eid: "neu" if eid not in erkannt else ("gleich" if gleich(eid, erkannt[eid], erkannt) else "ersetzt") for eid in bk}


def _sim_holen(bk: dict, t: dict, weitere: bool, erkenne=None) -> tuple[dict, dict]:
    """Das Zurückholen mit der Nummern-Vergabe des Produkts (``_i_schreiben``: «ersetzt» behält die Nummer hier; «neu» die Nummer des
    Backups, wenn sie frei ist und die Installation keine weitere Anlage trägt, sonst die nächste; Verweise über ``_i_ansprechpartner``)."""
    erkannt, zustand = _sim_plan(bk, t, erkenne)
    nummern: dict = {}
    for eid in sorted(bk):
        if zustand[eid] == "ersetzt":
            nummern[eid] = erkannt[eid]
        elif zustand[eid] == "neu":
            nummern[eid] = eid if not weitere and eid not in t else max(t, default=0) + 1
        if zustand[eid] != "gleich":
            t[nummern[eid]] = {**bk[eid], "anlage": 1, "asp": None}
    karte = {**erkannt, **nummern}
    for eid, ziel in nummern.items():
        alt = bk[eid]["asp"]
        if alt is not None:
            neu = karte.get(alt)
            t[ziel]["asp"] = alt if neu is None and alt in t and t[alt]["anlage"] == 1 else neu
    return erkannt, zustand


def _sim_aendern(rnd, t: dict, schritte: int) -> bool:
    """Der Anwender ändert hier: löscht (Verweise darauf werden leer), legt an (neue oder frei gewordene Nummer, Anlegedatum selten
    gleich einem des Backups), benennt um, ändert Kategorie, Inhalt oder Ansprechpartner; eine weitere Anlage belegt Nummern."""
    weitere = False
    for _ in range(schritte):
        eigene = sorted(i for i, z in t.items() if z["anlage"] == 1)
        art = rnd.choice(("loeschen", "anlegen", "bez", "kat", "inhalt", "asp", "weitere"))
        if art == "loeschen" and eigene:
            weg = rnd.choice(eigene)
            del t[weg]
            for z in t.values():
                z["asp"] = None if z["asp"] == weg else z["asp"]
        elif art in ("anlegen", "weitere"):
            frei = [i for i in range(1, 9) if i not in t]
            nr = rnd.choice(frei) if frei and (art == "weitere" or rnd.random() < 0.3) else max(t, default=0) + 1
            datum = rnd.choice(_DATEN) if rnd.random() < 0.3 else f"u{len(t)}-{nr}"
            t[nr] = {"anlage": 1 if art == "anlegen" else 2, "created_at": datum, "bezeichnung": rnd.choice(_BEZ),
                     "kategorie": rnd.choice(_KAT), "inhalt": rnd.choice(_INHALT), "asp": None}
            weitere |= art == "weitere"
        elif art in ("bez", "kat", "inhalt") and eigene:
            spalte = {"bez": "bezeichnung", "kat": "kategorie", "inhalt": "inhalt"}[art]
            z = t[rnd.choice(eigene)]
            z[spalte] = rnd.choice({"bezeichnung": _BEZ, "kategorie": _KAT, "inhalt": _INHALT + ("z",)}[spalte])
        elif art == "asp" and eigene:
            ziele, wer = [i for i in eigene if t[i]["kategorie"] == "ansprechpartner"], rnd.choice(eigene)
            t[wer]["asp"] = rnd.choice(ziele) if ziele and rnd.random() < 0.6 else (wer if rnd.random() < 0.3 else None)
    return weitere


def _sim_lage(rnd) -> tuple[dict, dict]:
    """Backup ≤ 5 Einträge (Nummern mit Lücken, geteilte Anlegedaten, Ansprechpartner-Verweise wie in der Oberfläche: von einem
    Eintrag, der kein Ansprechpartner ist, auf einen der Kategorie «Ansprechpartner»; dazu Verweise auf sich selbst — über einen
    Kategorie-Wechsel im Formular erreichbar, H2). Kreise (A auf B, B auf A) erzeugt er nicht — benannte Grenze, eigener Fall im Test."""
    nummern = sorted(rnd.sample(range(1, 8), rnd.randint(1, 5)))
    bk = {i: {"created_at": rnd.choice(_DATEN), "bezeichnung": rnd.choice(_BEZ), "kategorie": rnd.choice(_KAT),
              "inhalt": rnd.choice(_INHALT), "asp": None} for i in nummern}
    ziele = [i for i, b in bk.items() if b["kategorie"] == "ansprechpartner"]
    for i, b in bk.items():
        if ziele and b["kategorie"] != "ansprechpartner" and rnd.random() < 0.6:
            b["asp"] = rnd.choice(ziele)
        elif rnd.random() < 0.15:
            b["asp"] = i
    t = {i: {**b, "anlage": 1} for i, b in bk.items()}
    return bk, t


def _eigenschaften(seed: int, lagen: int, erkenne=None) -> dict:
    """E1 Wiederholung ohne Änderung ⇒ nur «gleich»; E2 jeder Eintrag höchstens einmal; E3 «ersetzt» nur nach Regel 2 oder 3;
    E4 die Zahl der Einträge wächst bei Wiederholung nicht. Antwort: Zahl der Verstöße je Eigenschaft und die erste Lage dazu."""
    rnd = random.Random(seed)
    verstoesse: dict = {"E1": 0, "E1_zwillinge": 0, "E2": 0, "E3": 0, "E4": 0, "laeufe": 0, "ersetzt": 0, "erste": {}}

    def melde(e: str, lage) -> None:
        verstoesse[e] += 1
        verstoesse["erste"].setdefault(e, lage)

    for _ in range(lagen):
        bk, t = _sim_lage(rnd)
        start = json.dumps([bk, t])
        zwillinge = max(Counter(json.dumps(b, sort_keys=True) for b in bk.values()).values()) > 1
        weitere = _sim_aendern(rnd, t, rnd.randint(0, 5))
        for runde in range(2):
            vorher = json.dumps(t)
            for lauf in range(2):                                   # Lauf 2 wiederholt Lauf 1 ohne Änderung dazwischen
                ez = {i: z for i, z in t.items() if z["anlage"] == 1}
                datum_b, datum_z = Counter(b["created_at"] for b in bk.values()), Counter(z["created_at"] for z in ez.values())
                merkmal = lambda e: (e["created_at"], e["bezeichnung"], e["kategorie"])    # noqa: E731
                merkmal_b, merkmal_z = Counter(map(merkmal, bk.values())), Counter(map(merkmal, ez.values()))
                zahl = len(ez)
                erkannt, zustand = _sim_holen(bk, t, weitere, erkenne)
                verstoesse["laeufe"] += 1
                lage = (start, vorher, runde, lauf)
                if len(set(erkannt.values())) != len(erkannt) or not set(erkannt.values()) <= set(ez):
                    melde("E2", lage)
                for eid, i in erkannt.items():
                    if zustand[eid] != "ersetzt":
                        continue
                    verstoesse["ersetzt"] += 1
                    b, z = bk[eid], ez[i]
                    regel2 = i == eid and b["created_at"] == z["created_at"] and (
                        datum_b[b["created_at"]] == datum_z[b["created_at"]] == 1 or merkmal(b) == merkmal(z))
                    regel3 = merkmal_b[merkmal(b)] == merkmal_z[merkmal(b)] == 1 and merkmal(z) == merkmal(b)
                    if not (regel2 or regel3):
                        melde("E3", lage)
                if lauf == 1 and set(zustand.values()) - {"gleich"}:
                    melde("E1_zwillinge" if zwillinge else "E1", lage)
                if lauf == 1 and len([z for z in t.values() if z["anlage"] == 1]) > zahl:
                    melde("E4", lage)
            weitere |= _sim_aendern(rnd, t, rnd.randint(1, 3))
    return verstoesse


def _alte_erste_regel(bk: dict, ez: dict, gleich) -> dict:
    """Gegenprobe: die erste Regel vor Runde 4 — dieselbe Nummer und dasselbe Anlegedatum gelten ohne Einschränkung als derselbe."""
    vorab = {i: i for i, b in bk.items() if i in ez and ez[i]["created_at"] == b["created_at"]}
    rest = teile_infothek._erkenne({i: b for i, b in bk.items() if i not in vorab}, {i: z for i, z in ez.items() if i not in vorab},
                                   lambda eid, i, erkannt: gleich(eid, i, {**vorab, **erkannt}))
    return {**vorab, **rest}


#: Benannte Grenze «Zwillinge» — Zahl der Lagen mit E1 unter Startwert 20261208 (fest; ändert sie sich, ist das zu prüfen).
E1_ZWILLINGE = 0


def test_infothek_wiedererkennung_eigenschaften(monkeypatch):
    """Eigenschafts-Test der Wiedererkennung (``teile_infothek._erkenne``, Regel des Masters 8.12.2026, Korrektur-Runde 4) über
    4 000 kleine Lagen mit festem Startwert, je zwei Runden aus Zurückholen und sofortiger Wiederholung; Gegenprobe im selben Test: die
    alte erste Regel (Nummer und Anlegedatum ohne Einschränkung) verletzt E1 — so überschrieb die Wiederholung in der Lage der
    Nachmessung 3 (N3-1) die Kopie von B mit C."""
    v = _eigenschaften(20261208, 4000)
    assert (v["E1"], v["E2"], v["E3"], v["E4"]) == (0, 0, 0, 0), v["erste"]          # E2, E3, E4 auch in den Lagen mit Zwillingen
    # Benannte Grenze (Entscheid Master 8.12.2026): «Zwillinge» — zwei Backup-Einträge, in jeder Angabe gleich, auch im Anlegedatum, und
    # ein Verweis auf einen von beiden. Zulässig, weil die Wiederholung nur den Verweis einmal auf die andere, gleiche Kopie umhängt
    # («ersetzt» mit demselben Inhalt): kein Eintrag mehr (E4 hält), kein Inhalt verloren, danach «nichts zu tun». Feste Zahl.
    assert v["E1_zwillinge"] == E1_ZWILLINGE, v["erste"].get("E1_zwillinge")
    # Die kleinste Zwillings-Lage (Startwert 5): 1 und 6 gleich, 5 verweist auf 1; hier 1 umbenannt, Nummern 2 und 6 frei bzw. belegt.
    zw = {n: {"created_at": "d1", "bezeichnung": "Rechnung", "kategorie": "ansprechpartner", "inhalt": "y", "asp": None} for n in (1, 6)}
    zw[5] = {"created_at": "d2", "bezeichnung": "Rechnung", "kategorie": "sonstiges", "inhalt": "y", "asp": 1}
    t = {1: {**zw[1], "anlage": 1, "bezeichnung": "Vertrag"}, 5: {**zw[5], "anlage": 1},
         2: {"anlage": 2, "created_at": "u", "bezeichnung": "x", "kategorie": "x", "inhalt": "x", "asp": None}}
    laeufe = [_sim_holen(zw, t, True)[1] for _ in range(3)]
    assert laeufe[1] == {1: "gleich", 5: "ersetzt", 6: "gleich"} and laeufe[2] == {1: "gleich", 5: "gleich", 6: "gleich"}, laeufe
    assert sorted(t) == [1, 2, 5, 6, 7] and t[5] == {**zw[5], "anlage": 1, "asp": 7}     # kein Eintrag mehr, nur der Verweis wandert
    assert v["laeufe"] == 16000 and v["ersetzt"] > 500, v                      # die Lagen erreichen «ersetzt» oft genug
    # N3-1 nachgestellt: A, B, C mit demselben Anlegedatum; hier B und C gelöscht, ein neuer Eintrag bekam die 2.
    bk = {n: {"created_at": "d1", "bezeichnung": bez, "kategorie": "sonstiges", "inhalt": n, "asp": None}
          for n, bez in ((1, "Stromtarif"), (2, "Versicherung"), (3, "Wartung"))}
    t = {1: {**bk[1], "anlage": 1}, 2: {"anlage": 1, "created_at": "u", "bezeichnung": "eigener", "kategorie": "sonstiges",
                                         "inhalt": 9, "asp": None}}
    assert _sim_holen(bk, t, False)[1] == {1: "gleich", 2: "neu", 3: "neu"} and sorted(t) == [1, 2, 3, 4]
    assert _sim_holen(bk, t, False) == ({1: 1, 2: 3, 3: 4}, {1: "gleich", 2: "gleich", 3: "gleich"}) and len(t) == 4
    t[3]["inhalt"] = "B mit Datei"                                              # an der Kopie von B hängt jetzt eine Datei
    assert _sim_plan(bk, t) == ({1: 1, 3: 4, 2: 3}, {1: "gleich", 2: "ersetzt", 3: "gleich"})      # B über Regel 3, C «gleich»
    alt = _eigenschaften(20261208, 4000, _alte_erste_regel)
    assert alt["E1"] > 0 and alt["E4"] > 0, alt                                # Gegenprobe: die alte Regel ist rot
    # H2: ein Verweis auf sich selbst unter verschobener Nummer, daneben hier ein Eintrag mit demselben Merkmal ⇒ «gleich», kein Zuwachs.
    selbst = {1: {"created_at": "d1", "bezeichnung": "Vertrag", "kategorie": "sonstiges", "inhalt": "y", "asp": 1}}
    t = {6: {"anlage": 2, "created_at": "u", "bezeichnung": "x", "kategorie": "x", "inhalt": "x", "asp": None},
         7: {**selbst[1], "anlage": 1, "asp": 7}, 8: {**selbst[1], "anlage": 1, "asp": None}}
    assert [_sim_holen(selbst, t, True)[1] for _ in range(3)] == [{1: "gleich"}] * 3 and sorted(t) == [6, 7, 8]
    # Benannte Grenze Kreis (A auf B, B auf A, gleiches Merkmal, Nummern von einer weiteren Anlage belegt): heute kommen beide bei jedem
    # Zurückholen erneut hinzu — festgehalten, damit jede Änderung auffällt (Einträge der Anlage nach Lauf 1 … 4).
    kreis = {n: {"created_at": "d1", "bezeichnung": "Rechnung", "kategorie": "sonstiges", "inhalt": n, "asp": 3 - n} for n in (1, 2)}
    t = {n: {"anlage": 2, "created_at": "u", "bezeichnung": "x", "kategorie": "x", "inhalt": "x", "asp": None} for n in (1, 2)}
    zahlen = []
    for _ in range(4):
        _sim_holen(kreis, t, True)
        zahlen.append(sum(1 for z in t.values() if z["anlage"] == 1))
    assert zahlen == [2, 4, 6, 8], zahlen
    t, zahlen = {1: {"anlage": 1, "created_at": "u", "bezeichnung": "eigener", "kategorie": "x", "inhalt": "x", "asp": None}}, []
    for _ in range(4):                                       # einzige Anlage, ein eigener Eintrag auf Nummer 1 (Nachmessung 4, Ke2)
        _sim_holen(kreis, t, False)
        zahlen.append(len(t))
    assert zahlen == [3, 4, 5, 6], zahlen
    # M10: Regel 2 trägt bei mehrfachem Anlegedatum über «Bezeichnung und Kategorie gleich» — 1 hier geändert ⇒ «ersetzt», nicht doppelt.
    paar = {n: {"created_at": "d1", "bezeichnung": "Rechnung", "kategorie": "sonstiges", "inhalt": n, "asp": None} for n in (1, 2)}
    t = {1: {**paar[1], "anlage": 1, "inhalt": "hier geändert"}, 2: {**paar[2], "anlage": 1}}
    assert _sim_plan(paar, t) == ({1: 1, 2: 2}, {1: "ersetzt", 2: "gleich"})
    # H9: die Hülle reicht die Nummern der Backup-Einträge an die Inhaltsgleichheit weiter (offene Verweise, R2).
    gesehen: list = []
    monkeypatch.setattr(teile_infothek, "_eintrag_gleich", lambda con, sp, z, b, ok, erkannt, ez, ids: gesehen.append(ids) or False)
    zeile = {"created_at": "d1", "bezeichnung": "x", "kategorie": "y"}
    assert teile_infothek._erkennung(None, [], {(4,): zeile, (5,): zeile}, {(4,): zeile}, set()) == {4: 4}       # Regel 2
    assert gesehen and all(ids == {4, 5} for ids in gesehen), gesehen


# ─── Einstellungen der Installation und Zuordnungen ──────────────────────────────────────────────────────────────

async def test_einstellungen_und_zuordnungen(voll_backup_welt, tmp_path, monkeypatch):
    welt = voll_backup_welt
    _welt_vorbereiten(welt)
    eine1 = _backup(welt, 1)
    verz = tmp_path / "daten"
    neu_pw = json.dumps({"enabled": True, "host": "broker.local", "port": 8883, "username": "eedc", "password": "ZIEL-PW"})
    nach_dem_backup = (
        f"UPDATE settings SET value = '{neu_pw}' WHERE key = 'mqtt_inbound'",
        """UPDATE settings SET value = '{"Mein Zähler": {"spalten": []}, "Neu": {"spalten": []}}' WHERE key = 'custom_import_templates'""",
        """UPDATE settings SET value = '{"enabled": false, "sensor_paket_stand": 1, "zuletzt_publiziert": {"a1": "Z"}}'
           WHERE key = 'mqtt_export'""",
        "UPDATE anlagen SET sensor_mapping = json_set(sensor_mapping, '$.basis.pv.sensor_id', 'sensor.pv_neu') WHERE id = 1",
    )
    ziel = _ziel_kopie(welt, tmp_path / "ziel.db", *nach_dem_backup)
    k = await _bereit(eine1, ziel, verz)
    neustarts: list = []

    async def _ok():
        neustarts.append(1)
        return {"erfolg": True}

    monkeypatch.setattr(auftrag, "neustart_ausloesen", _ok)
    monkeypatch.setattr(auftrag, "NEUSTART_VERZUG_S", 0)
    v = await _vorschau("einstellungen", k, ziel, verz)
    assert v["moeglich"] and v["zu_tun"] is True and v["lage"] is None and "aller Anlagen" in v["sicherheits_backup_text"]
    assert {e["key"]: (e["zustand"], e.get("passwort")) for e in v["einstellungen"]} == {
        "mqtt_inbound": ("aus_backup", "bleibt"), "custom_import_templates": ("aus_backup", None), "mqtt_export": ("aus_backup", None)}
    assert "ZIEL-PW" not in json.dumps(v) and GEHEIM not in json.dumps(v)
    texte_e = {e["key"]: e["text"] for e in v["einstellungen"]}
    assert texte_e["custom_import_templates"] == ("Vorlagen des eigenen Imports: 1 Vorlage kommt aus dem Vollbackup, «Mein Zähler» wird "
                                                  "ersetzt; später angelegte bleiben.")
    assert "der Empfang über MQTT ist danach eingeschaltet (heute eingeschaltet)" in texte_e["mqtt_inbound"]
    assert "(ausgeschaltet; eedc schaltet ihn nicht ein)" in texte_e["mqtt_export"]
    abdruck = _abdruck(ziel)
    e = await _hole("einstellungen", k, ziel, verz)
    assert e["status"] == "zurueckgeholt" and neustarts == [] and e["neustart"]["erfolg"], e     # L2 9.12.: Aufruf nach der Antwort
    await _neustart_abwarten()
    assert neustarts == [1] and e["text"].endswith(" eedc startet neu, damit sie gelten.")
    vn = await _vorschau("einstellungen", k, ziel, verz)
    assert vn["zu_tun"] is (not vn["text"].endswith("es gibt nichts zurückzuholen.")), vn["text"]
    s = {key: json.loads(w) for key, w in _zeilen(ziel, "SELECT key, value FROM settings")}
    assert (s["mqtt_inbound"]["password"], s["mqtt_inbound"]["port"]) == ("ZIEL-PW", 1883)          # gleicher Broker ⇒ Passwort bleibt
    assert s["custom_import_templates"] == {"Mein Zähler": {"spalten": ["datum", "wert"]}, "Neu": {"spalten": []}}   # zusammengeführt
    assert s["mqtt_export"] == {"enabled": False, "sensor_paket_stand": 3, "abgewaehlte_sensoren": ["pv_heute"],
                                "zuletzt_publiziert": {"a1": "Z"}}                                  # nie eingeschaltet
    nachher = _abdruck(ziel)
    assert _ohne(nachher, {"settings", "activity_log"}) == _ohne(abdruck, {"settings", "activity_log"})
    assert [p.name.split("-")[0] for p in sicherheit.liste(verz)] == ["alle"]
    texte = _texte(v) + _texte(e)

    # NM-1: ohne ausdrückliches «enabled» und ohne Eintrag wirkt der Export danach wie vorher — gemessen über die Funktion der App.
    for name, schritt in (("ohne-enabled", "UPDATE settings SET value = json_remove(value, '$.enabled') WHERE key = 'mqtt_export'"),
                          ("ohne-eintrag", "DELETE FROM settings WHERE key = 'mqtt_export'")):
        zx = _ziel_kopie(welt, tmp_path / f"{name}.db", schritt)
        kx = await _bereit(eine1, zx, verz)
        vorher = await teile._mqtt_stand(str(zx))
        assert vorher["export"] is True, name                       # Voreinstellung: Verbindung zu HA und Broker ⇒ an (Sprengsatz-Lage)
        vx = await _vorschau("einstellungen", kx, zx, verz)
        assert "(eingeschaltet; eedc schaltet ihn nicht ein)" in next(x["text"] for x in vx["einstellungen"] if x["key"] == "mqtt_export")
        assert (await _hole("einstellungen", kx, zx, verz))["status"] == "zurueckgeholt"
        assert (await teile._mqtt_stand(str(zx)))["export"] is True, name
        assert json.loads(_zeilen(zx, "SELECT value FROM settings WHERE key = 'mqtt_export'")[0][0])["enabled"] is True
        texte += _texte(vx)

    # Q9: ohne Verbindung zu HA ist der Export ohne Eintrag aus ⇒ danach ausdrücklich aus (nicht «an»).
    ohne_ha = _ziel_kopie(welt, tmp_path / "ohne-ha.db", "DELETE FROM settings WHERE key IN ('mqtt_export', 'ha_remote')")
    kh = await _bereit(eine1, ohne_ha, verz)
    assert (await teile._mqtt_stand(str(ohne_ha)))["export"] is False
    assert (await _hole("einstellungen", kh, ohne_ha, verz))["status"] == "zurueckgeholt"
    assert (await teile._mqtt_stand(str(ohne_ha)))["export"] is False
    assert json.loads(_zeilen(ohne_ha, "SELECT value FROM settings WHERE key = 'mqtt_export'")[0][0])["enabled"] is False
    # Q10: das Backup trägt den Empfang ausgeschaltet ⇒ der Text sagt «danach ausgeschaltet».
    aus_backup = _umbau(eine1, ersetze={"einstellungen.json": _einstellungen_setzen({"mqtt_inbound": {
        "enabled": False, "host": "broker.local", "port": 1883, "username": "eedc", "password": f"{GEHEIM}-mqtt"}})})
    ke = await _bereit(aus_backup, ohne_ha, verz)
    ve = await _vorschau("einstellungen", ke, ohne_ha, verz)
    assert "der Empfang über MQTT ist danach ausgeschaltet (heute eingeschaltet)" in next(
        x["text"] for x in ve["einstellungen"] if x["key"] == "mqtt_inbound")
    texte += _texte(ve)
    # R3: scheitert nach dem Commit das Aufräumen, ist der Teil trotzdem zurückgeholt und der Neustart angestoßen.
    r3 = _ziel_kopie(welt, tmp_path / "r3.db", "UPDATE settings SET value = json_set(value, '$.port', 2) WHERE key = 'mqtt_inbound'")
    kr = await _bereit(eine1, r3, verz)

    def _raeumen_wirft(*a, **k):
        raise OSError("Sprengsatz nach dem Commit")

    vor = len(neustarts)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(sicherheit, "raeume", _raeumen_wirft)
        er = await _hole("einstellungen", kr, r3, verz)
        await _neustart_abwarten()
    assert er["status"] == "zurueckgeholt" and len(neustarts) == vor + 1 and er["neustart"]["erfolg"], er
    assert json.loads(_zeilen(r3, "SELECT value FROM settings WHERE key = 'mqtt_inbound'")[0][0])["port"] == 1883

    # Anderer Broker bzw. anderer Benutzer ⇒ das Passwort des Backups; Neustart scheitert ⇒ Weg genannt; leere Installation ⇒ keine Sicherung.
    async def _nein():
        return {"erfolg": False, "abgelehnt": True, "message": "Supervisor-Fehler: 500"}

    monkeypatch.setattr(auftrag, "neustart_ausloesen", _nein)
    for name, pfad in (("host", "'$.host', 'anderer.local'"), ("benutzer", "'$.username', 'anderer'")):
        anders = _ziel_kopie(welt, tmp_path / f"anders-{name}.db",
                             f"UPDATE settings SET value = json_set(value, {pfad}, '$.password', 'X') WHERE key = 'mqtt_inbound'")
        ka = await _bereit(eine1, anders, verz)
        ea = await _hole("einstellungen", ka, anders, verz)
        assert json.loads(_zeilen(anders, "SELECT value FROM settings WHERE key = 'mqtt_inbound'")[0][0])["password"] == f"{GEHEIM}-mqtt"
        # L2 9.12.: die Antwort sagt «startet neu»; die Ablehnung danach nennt GET /ergebnis unter der Kennung dieser Antwort.
        assert ea["neustart"]["erfolg"] and teile.WEG_NEUSTART not in ea["text"], name
        await _neustart_abgewartet_abgelehnt(ea, verz)
    leer = _ziel_kopie(welt, tmp_path / "leer.db", "DELETE FROM anlagen",
                       "UPDATE settings SET value = json_set(value, '$.port', 1) WHERE key = 'mqtt_inbound'")
    kl = await _bereit(eine1, leer, verz)
    vl = await _vorschau("einstellungen", kl, leer, verz)
    assert "keine Sicherung" in vl["sicherheits_backup_text"]
    vor = len(sicherheit.liste(verz))
    el = await _hole("einstellungen", kl, leer, verz)
    assert el["status"] == "zurueckgeholt" and el["sicherheits_backup"] is None and len(sicherheit.liste(verz)) == vor
    texte += _texte(ea) + _texte(vl) + _texte(el)

    # ── Zuordnungen: nur anzeigen, «Zuordnen» nur für Geräte, die es hier gibt ──
    stand = _md5(ziel)
    z = await teile.zuordnungen(k, daten_verz=verz, ziel_db_pfad=str(ziel))
    assert _md5(ziel) == stand
    felder = {f["key"]: f for f in z["anlagen"][0]["felder"]}
    pv = felder["basis:pv"]
    assert (pv["backup"], pv["heute"], pv["gleich"], pv["knopf"]) == ("sensor.pv", "sensor.pv_neu", False, "Zuordnen")
    assert pv["link"].startswith("/einstellungen/datenquellen") and pv["ziel"]["bereich"] == "datenquellen"
    assert felder["inv:11:x"]["gleich"] and felder["inv:11:x"]["knopf"] == "Zuordnen" and "1 Feld ist heute anders" in z["anlagen"][0]["text"]
    neu11 = _ziel_kopie(welt, tmp_path / "neu11.db", "UPDATE investitionen SET created_at = '2026-12-01 08:00:00.000000' WHERE id = 11")
    zn = await teile.zuordnungen(await _bereit(eine1, neu11, verz), daten_verz=verz, ziel_db_pfad=str(neu11))
    f11 = next(f for f in zn["anlagen"][0]["felder"] if f["key"] == "inv:11:x")
    assert (f11["knopf"], f11["link"]) == (None, None) and f11["text"].endswith("Das Gerät gibt es in dieser Anlage nicht.")
    zl = await teile.zuordnungen(kl, daten_verz=verz, ziel_db_pfad=str(leer))
    assert zl["anlagen"][0]["lage"] == "leer" and all(f["link"] is None for f in zl["anlagen"][0]["felder"])
    texte += _texte(z) + _texte(zl) + _texte(zn)
    assert not _sauber(texte), _sauber(texte)

    # ── Routen: unbekannter Teil ⇒ 404, Kennung außerhalb des Musters ⇒ 404 ──
    from backend.api.routes import vollbackup as route

    with pytest.MonkeyPatch.context() as m:
        m.setattr(teile, "vorschau_teil", functools.partial(teile.vorschau_teil, daten_verz=verz, ziel_db_pfad=str(ziel),
                                                             ziel_zeitzone=BERLIN))
        assert (await route.vollbackup_teil_vorschau("einstellungen", k, None, None))["teil"] == "einstellungen"
        for teil, kennung in (("alles", k), ("monatswerte", "../../etc")):
            with pytest.raises(HTTPException) as fehler:
                await route.vollbackup_teil_vorschau(teil, kennung, None, None)
            assert fehler.value.status_code == 404
    with pytest.raises(HTTPException):
        await route.vollbackup_teil("alles", route._Teil(kennung=k))
