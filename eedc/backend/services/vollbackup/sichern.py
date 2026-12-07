"""Vollbackup S1 — Sichern: alle Daten einer oder aller Anlagen als ZIP, ohne Zugangsdaten (Bauplan 7.12.2026 §2, §4, §5 S1).

* **Vollständig oder gar nicht** (V-5): scheitert eine Tabelle, ein Wert oder eine Datei, wirft der Bau
  ``SicherungFehlgeschlagen`` und es entsteht keine Datei (``bereitstellen`` löscht die Teil-Datei).
* **Eine Lese-Transaktion** über ``auszug.verbinde`` (``mode=ro``): ``BEGIN`` … Tabellen, ``settings``, Kopf … ``COMMIT``.
* **Spalten nur aus dem Register** (``register.backup_register()``) ∩ ``PRAGMA``; was die Datenbank darüber hinaus hat, steht
  als Name im Kopf (``schema``). Filter je Tabelle wie das Diagnose-Paket (``auszug._Filter``, hier nur abgeleitet, nicht
  geändert); «alle Anlagen» liest jede Tabelle ganz.
* **Zugang nie im Backup** (V-3): Spalten der Klasse ``zugang`` ohne Pfade werden nicht gelesen; die ``zugang_pfade`` einer
  JSON-Zelle fallen vor dem Schreiben weg. **Laufzeit-Regel** (GE-8): jeder JSON-Schlüssel auf
  ``register.BACKUP_SCHLUESSELWOERTER`` fällt ebenso weg. Beide stehen in ``zugang_entfernt`` (Ort und Anlage, nie der Wert),
  wenn der Wert nicht leer war. Eine Zelle ohne Treffer bleibt Zeichen für Zeichen, wie sie gespeichert ist.
* **BLOB-Spalten** (``Spalte.blob``): die Zelle nennt das Mitglied ``dateien/<tabelle>/<schlüssel>/<spalte>``, das die Bytes
  trägt; die Zeilenabfrage liest sie nicht mit, ``blobopen`` schreibt sie stückweise (40 Anhänge × 5 MB: Spitze 66 statt 235 MB);
  ein Binärwert in einer anderen Spalte ist ein Fehler.
* ``settings`` einer Anlage (``korrektur_lauf:``, ``gehaltene_tage:``): bei «eine Anlage» nur die eigenen; ein Eintrag ohne lesbare
  Anlage steht als Schlüssel in ``einstellungen_ohne_anlage`` (bei «alle» geht er mit).
* **Sicherungs-ZIPs der Sensor-Übernahme** (O-3, §3.3): ``<daten>/sicherung-sensoruebernahme/<anlage>-….zip`` nur, wenn der Name
  dem Muster folgt und ``info.json.anlage_id`` gleich der Nummer im Namen ist; sonst Name und Grund in
  ``sicherungen_ausgelassen``.
* Mitglieder: ``tabellen/<t>.json`` (``{"spalten":[…],"zeilen":[`` ⏎ je Zeile eine Liste ⏎ ``]}``, wie der Auszug) ·
  ``dateien/…`` · ``einstellungen.json`` · **``inhalt.json`` zuletzt** (Vollständigkeitsmarke, Kopf §4).
"""

from __future__ import annotations

import ast
import asyncio
import hashlib
import inspect
import json
import os
import re
import sqlite3
import textwrap
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Optional

from backend.services.diagnose_paket import auszug
from backend.services.diagnose_paket import register as reg
from backend.services.diagnose_paket.bereinigung import bereinige_log
from backend.services.vollbackup import ablage

FORMAT = "eedc-backup"
FORMAT_VERSION = 1
#: Dateiname einer Sicherung der Sensor-Übernahme (``zuordnung_wechsel/einzug.py``: ``<anlage>-<feld>-<lauf>.zip``,
#: ``<anlage>-tage-<kennung>.zip``) — nur so wird er Mitglied.
SICHERUNG_MUSTER = re.compile(r"^(\d+)-[A-Za-z0-9_-]+\.zip$")
_KOPIE_STUECK = 1 << 20


class SicherungFehlgeschlagen(Exception):
    """Eine Tabelle, ein Wert oder eine Datei lässt sich nicht sichern — es entsteht keine Datei (V-5)."""


class _Filter(auszug._Filter):
    """Filter des Diagnose-Pakets über das Backup-Register; ``umfang is None`` ⇒ jede Tabelle ganz («alle Anlagen»)."""

    def __init__(self, con: sqlite3.Connection, db: dict, umfang: Optional[int], register: dict):
        super().__init__(con, db, umfang if umfang is not None else 0)
        self.alle = umfang is None
        self.register = register

    def ids(self, t: str) -> list:
        if t not in self._ids:
            tab = self.register[t]
            if t not in self.db or "id" not in self.db[t]:
                raise auszug.Teilfehler(f"eltern {t}: fehlt")
            self.pruefe_spalte(tab, t)
            self._ids[t] = [r[0] for blk in self.abfragen(t, tab, [auszug._q("id")]) for r in blk]
        return self._ids[t]

    def abfragen(self, t: str, tab: reg.Tabelle, spalten_sql: list[str]) -> Iterable[list]:
        if self.alle:
            return self._bloecke(f"SELECT {', '.join(spalten_sql)} FROM {auszug._q(t)}", ())
        return super().abfragen(t, tab, spalten_sql)


@dataclass
class _Lauf:
    con: sqlite3.Connection
    db: dict
    umfang: Optional[int]
    zf: zipfile.ZipFile
    datum: tuple
    filter: Any = None
    anlage_ids: list = field(default_factory=list)
    tabellen: dict = field(default_factory=dict)
    dateien: dict = field(default_factory=dict)
    zugang: set = field(default_factory=set)
    ohne_anlagenbezug: dict = field(default_factory=dict)
    tabellen_ohne_quelle: list = field(default_factory=list)
    spalten_ohne_register: dict = field(default_factory=dict)
    einstellungen_unbekannt: list = field(default_factory=list)
    einstellungen_ohne_anlage: list = field(default_factory=list)
    sicherungen_ausgelassen: list = field(default_factory=list)


# ─── Mitglieder ──────────────────────────────────────────────────────────────────────────────────────────────────

class _Mitglied:
    """Ein ZIP-Mitglied zum Schreiben, mit Bytes und SHA-256 des Inhalts."""

    def __init__(self, lauf: _Lauf, name: str, *, gepackt: bool = True):
        info = zipfile.ZipInfo(name, date_time=lauf.datum)
        info.compress_type = zipfile.ZIP_DEFLATED if gepackt else zipfile.ZIP_STORED
        self.name, self.h, self.bytes = name, hashlib.sha256(), 0
        self._m = lauf.zf.open(info, "w", force_zip64=True)

    def write(self, b: bytes) -> None:
        self.h.update(b)
        self.bytes += len(b)
        self._m.write(b)

    def __enter__(self) -> "_Mitglied":
        return self

    def __exit__(self, *exc) -> None:
        self._m.close()


def _json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


# ─── Zugang ──────────────────────────────────────────────────────────────────────────────────────────────────────

def _nicht_leer(v: Any) -> bool:
    return not (v is None or v == "" or v == {} or v == [])


def _entferne_pfad(obj: Any, teile: list[str], pfad: str = "") -> list[tuple[str, bool]]:
    """Den Register-Pfad (``a.b``, Liste als ``a[].b``) aus ``obj`` nehmen; ``[(ort, nicht_leer)]``."""
    if not teile or not isinstance(obj, dict):
        return []
    kopf, rest = teile[0], teile[1:]
    liste = kopf.endswith("[]")
    key = kopf[:-2] if liste else kopf
    if key not in obj:
        return []
    ort = f"{pfad}.{key}" if pfad else key
    if not rest and not liste:
        return [(ort, _nicht_leer(obj.pop(key)))]
    kind = obj[key]
    if liste:
        return [x for e in kind for x in _entferne_pfad(e, rest, ort + "[]")] if isinstance(kind, list) else []
    return _entferne_pfad(kind, rest, ort)


def _entferne_schluesselwoerter(obj: Any, pfad: str = "") -> list[tuple[str, bool]]:
    """Laufzeit-Regel (GE-8): jeden Schlüssel auf der Backup-Liste nehmen, in jeder Tiefe."""
    out: list[tuple[str, bool]] = []
    if isinstance(obj, dict):
        for k in list(obj):
            ort = f"{pfad}.{k}" if pfad else str(k)
            if reg.ist_backup_schluesselwort(str(k)):
                out.append((ort, _nicht_leer(obj.pop(k))))
            else:
                out += _entferne_schluesselwoerter(obj[k], ort)
    elif isinstance(obj, list):
        for e in obj:
            out += _entferne_schluesselwoerter(e, f"{pfad}[]")
    return out


def _json_zelle(lauf: _Lauf, ort: str, pfade: frozenset, v: Any, anlage: Optional[int]) -> Any:
    """JSON-Zelle ohne Zugang; ohne Treffer der gespeicherte Text unverändert."""
    if not isinstance(v, str):
        return v
    try:
        obj = json.loads(v)
    except ValueError:
        return v
    if not isinstance(obj, (dict, list)):
        return v
    treffer = [(o, n, "register") for p in sorted(pfade) for o, n in _entferne_pfad(obj, p.split("."))]
    treffer += [(o, n, "schluesselwort") for o, n in _entferne_schluesselwoerter(obj)]
    if not treffer:
        return v
    for o, nicht_leer, art in treffer:
        if nicht_leer:
            lauf.zugang.add((f"{ort}.{o}", anlage, art))
    return json.dumps(obj)


# ─── Tabellen ────────────────────────────────────────────────────────────────────────────────────────────────────

def _anlage_index(t: str, spalten: list[str]) -> Optional[int]:
    if "anlage_id" in spalten:
        return spalten.index("anlage_id")
    return spalten.index("id") if t == "anlagen" and "id" in spalten else None


def _zeilen(lauf: _Lauf, t: str, tab: reg.Tabelle, spalten: list[str], blobs: list) -> Iterable[list]:
    natural = tab.filterart == "natural_key" and lauf.umfang is not None
    pk_row = spalten.index("row_pk_json") if natural else None
    geraete = set(lauf.filter.ids("investitionen")) if natural else set()
    pk_i = spalten.index("id") if "id" in spalten else _anlage_index(t, spalten)
    anlage_i = _anlage_index(t, spalten)
    blob_i = {i for i, s in enumerate(spalten) if tab.spalten[s].blob}
    json_i = [(i, s, tab.spalten[s].zugang_pfade) for i, s in enumerate(spalten) if tab.spalten[s].json]
    # BLOB-Spalten nicht im Zeilenblock lesen (Nachmessung S1 Nr. 3): die Abfrage liefert für eine BLOB-Zelle nur ``X''`` als
    # Zeichen, dazu die ``rowid``; die Bytes schreibt ``_blob_mitglieder`` stückweise in ihr Mitglied.
    sql = [_blob_ausdruck(s) if i in blob_i else auszug._q(s) for i, s in enumerate(spalten)] + (["rowid"] if blob_i else [])
    for blk in lauf.filter.abfragen(t, tab, sql):
        for roh in blk:
            if natural:
                bezug = auszug._gehoert_zur_anlage(roh[pk_row], lauf.umfang, geraete)
                if bezug is None:
                    lauf.ohne_anlagenbezug[t] = lauf.ohne_anlagenbezug.get(t, 0) + 1
                if not bezug:
                    continue
            zeile = list(roh[:len(spalten)])
            anlage = zeile[anlage_i] if anlage_i is not None else lauf.umfang
            for i, v in enumerate(zeile):
                if isinstance(v, bytes):
                    if i not in blob_i or pk_i is None:
                        raise SicherungFehlgeschlagen(f"{t}.{spalten[i]}: Binärwert in einer Spalte ohne Datei-Klasse")
                    zeile[i] = f"dateien/{t}/{zeile[pk_i]}/{spalten[i]}"
                    blobs.append((roh[-1], spalten[i], zeile[i]))
            for i, s, pfade in json_i:
                zeile[i] = _json_zelle(lauf, f"{t}.{s}", pfade, zeile[i], anlage)
            yield zeile


def _blob_ausdruck(spalte: str) -> str:
    q = auszug._q(spalte)
    return f"CASE WHEN typeof({q}) = 'blob' THEN X'' ELSE {q} END"


def _blob_mitglieder(lauf: _Lauf, t: str, blobs: list) -> None:
    """Die Bytes der BLOB-Zellen, in derselben Lese-Transaktion über ``blobopen`` stückweise in ihr Mitglied."""
    for rowid, spalte, name in blobs:
        try:
            with lauf.con.blobopen(t, spalte, rowid, readonly=True) as b, _Mitglied(lauf, name, gepackt=False) as m:
                while stueck := b.read(_KOPIE_STUECK):
                    m.write(stueck)
        except sqlite3.Error as e:
            raise SicherungFehlgeschlagen(f"{t}.{spalte}: Datei {name} nicht lesbar: {type(e).__name__}") from e
        lauf.dateien[name] = {"bytes": m.bytes, "sha256": m.h.hexdigest()}


def _tabelle(lauf: _Lauf, t: str, tab: reg.Tabelle) -> None:
    db_spalten = lauf.db[t]
    spalten = [s for s, sp in tab.spalten.items()
               if s in db_spalten and not (sp.backup == "zugang" and not sp.zugang_pfade)]
    mehr = [s for s in db_spalten if s not in tab.spalten]
    if mehr:
        lauf.spalten_ohne_register[t] = mehr
    lauf.filter.pruefe_spalte(tab, t)
    blobs: list = []
    zeilen = 0
    with _Mitglied(lauf, f"tabellen/{t}.json") as m:
        m.write(('{"spalten":' + json.dumps(spalten, ensure_ascii=False, separators=(",", ":")) + ',"zeilen":[').encode())
        for zeile in _zeilen(lauf, t, tab, spalten, blobs):
            m.write((",\n" if zeilen else "\n").encode())
            m.write(_json_bytes(zeile))
            zeilen += 1
        m.write(b"\n]}")
    lauf.tabellen[t] = {"zeilen": zeilen, "bytes": m.bytes, "sha256": m.h.hexdigest()}
    _blob_mitglieder(lauf, t, blobs)


def _alle_tabellen(lauf: _Lauf) -> None:
    register = reg.backup_register()
    lauf.filter = _Filter(lauf.con, lauf.db, lauf.umfang, register)
    for t in sorted(register):
        if t not in lauf.db:
            lauf.tabellen_ohne_quelle.append(t)
            continue
        try:
            _tabelle(lauf, t, register[t])
        except SicherungFehlgeschlagen:
            raise
        except Exception as e:  # noqa: BLE001 — V-5: jede Tabelle, die scheitert, hält das Backup an (mit Grund)
            raise SicherungFehlgeschlagen(f"{t}: {type(e).__name__}: {bereinige_log(str(e))}") from e


# ─── settings ────────────────────────────────────────────────────────────────────────────────────────────────────

def _einstellung_anlage(key: str, e: reg.Einstellung, wert: Any) -> Optional[int]:
    if e.bezug != "anlage":
        return None
    praefix = next(p for p in reg.BACKUP_EINSTELLUNGEN if p.endswith(":") and key.startswith(p))
    rest = key[len(praefix):]
    if rest.isdigit():
        return int(rest)
    try:
        obj = json.loads(wert) if isinstance(wert, str) else None
    except ValueError:
        return None
    a = obj.get("anlage_id") if isinstance(obj, dict) else None
    return a if isinstance(a, int) else None


def _wert_nicht_leer(wert: Any) -> bool:
    try:
        return _nicht_leer(json.loads(wert)) if isinstance(wert, str) else _nicht_leer(wert)
    except ValueError:
        return True


def _einstellungen(lauf: _Lauf) -> list[dict]:
    if "settings" not in lauf.db:
        return []
    spalten = [s for s in ("key", "value", "updated_at") if s in lauf.db["settings"]]
    out = []
    for zeile in lauf.con.execute(f"SELECT {', '.join(map(auszug._q, spalten))} FROM settings ORDER BY key"):
        z = dict(zip(spalten, zeile))
        key = z["key"]
        e = reg.einstellung(key)
        if e is None:
            lauf.einstellungen_unbekannt.append(key)
            continue
        anlage = _einstellung_anlage(key, e, z.get("value"))
        if e.backup == "nie":
            continue
        if e.bezug == "anlage" and lauf.umfang is not None and anlage != lauf.umfang:
            if anlage is None:                         # keine lesbare Anlage: nicht still weglassen (Nachmessung S1 Nr. 12)
                lauf.einstellungen_ohne_anlage.append(key)
            continue
        if e.backup == "zugang" and not e.zugang_pfade:
            if _wert_nicht_leer(z.get("value")):
                lauf.zugang.add((f"settings.{key}", None, "register"))
            continue
        z["value"] = _json_zelle(lauf, f"settings.{key}", e.zugang_pfade, z.get("value"), anlage)
        out.append({**z, "bezug": e.bezug, "anlage_id": anlage})
    return out


# ─── Kopf ────────────────────────────────────────────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def migrationsnamen_des_codes() -> tuple[str, ...]:
    """Die Namen der Daten-Migrationen, die dieser Code kennt: erstes Argument jedes ``_apply_once(…)`` in
    ``core/database.py::_run_data_migrations`` — ein Text oder ein Name aus ``from <modul> import NAME as <name>``."""
    import importlib

    from backend.core import database

    baum = ast.parse(textwrap.dedent(inspect.getsource(database._run_data_migrations)))
    importe = {a.asname or a.name: (n.module, a.name) for n in ast.walk(baum) if isinstance(n, ast.ImportFrom)
               for a in n.names}
    namen = set()
    for n in ast.walk(baum):
        if not (isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_apply_once" and n.args):
            continue
        arg = n.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            namen.add(arg.value)
        elif isinstance(arg, ast.Name) and arg.id in importe:
            modul, attr = importe[arg.id]
            namen.add(getattr(importlib.import_module(modul), attr))
        else:
            raise SicherungFehlgeschlagen(f"Migrationsname in neuer Form: {ast.unparse(arg)[:80]}")
    return tuple(sorted(namen))


def _migrationen(lauf: _Lauf) -> list[str]:
    if "migrations" not in lauf.db:
        return []
    namen = {r[0] for r in lauf.con.execute("SELECT name FROM migrations")}
    return sorted(namen & set(migrationsnamen_des_codes()))


def _anlage_kopf(lauf: _Lauf, a: tuple) -> dict:
    nr, name, created_at = a
    kopf = {"id": nr, "name": name, "created_at": created_at, "erster_tag": None, "letzter_tag": None,
            "letzte_stunde_je_kanal": {}}
    if "datum" in lauf.db.get("tages_zusammenfassung", []):
        kopf["erster_tag"], kopf["letzter_tag"] = lauf.con.execute(
            "SELECT MIN(datum), MAX(datum) FROM tages_zusammenfassung WHERE anlage_id = ?", (nr,)).fetchone()
    if "kanal" in lauf.db and "kanal_statistik" in lauf.db:
        kopf["letzte_stunde_je_kanal"] = dict(lauf.con.execute(
            "SELECT k.key, MAX(s.start_ts) FROM kanal k JOIN kanal_statistik s ON s.kanal_id = k.id WHERE k.anlage_id = ? "
            "GROUP BY k.key ORDER BY k.key", (nr,)).fetchall())
    return kopf


def _anlagen(lauf: _Lauf) -> list[dict]:
    spalten = lauf.db.get("anlagen", [])
    if "id" not in spalten:
        raise SicherungFehlgeschlagen("anlagen: Tabelle oder Spalte id fehlt")
    sel = ", ".join(s if s in spalten else "NULL" for s in ("id", "anlagenname", "created_at"))
    sql = f"SELECT {sel} FROM anlagen" + (" WHERE id = ?" if lauf.umfang is not None else "") + " ORDER BY id"
    zeilen = lauf.con.execute(sql, () if lauf.umfang is None else (lauf.umfang,)).fetchall()
    if not zeilen:
        raise LookupError("Keine Anlage vorhanden" if lauf.umfang is None else f"Anlage {lauf.umfang} nicht gefunden")
    lauf.anlage_ids = [z[0] for z in zeilen]
    return [_anlage_kopf(lauf, z) for z in zeilen]


def _schema(lauf: _Lauf) -> dict:
    bekannt = set(reg.backup_register()) | reg.BACKUP_NIE
    return {"tabellen_ohne_register": sorted(t for t in lauf.db if t not in bekannt),
            "spalten_ohne_register": dict(sorted(lauf.spalten_ohne_register.items()))}


def _teile() -> dict:
    return {"tabellen": {t: list(v) for t, v in sorted(reg.BACKUP_TEILE.items())},
            "einstellungen": {k: list(e.teile) for k, e in sorted(reg.BACKUP_EINSTELLUNGEN.items()) if e.backup != "nie"}}


# ─── Sicherungen der Sensor-Übernahme ────────────────────────────────────────────────────────────────────────────

def _info_anlage(pfad: Path) -> Optional[int]:
    try:
        with zipfile.ZipFile(pfad) as z:
            return json.loads(z.read("info.json")).get("anlage_id")
    except (zipfile.BadZipFile, KeyError, ValueError, OSError, AttributeError):
        return None


def _kopiere_datei(lauf: _Lauf, quelle: Path, name: str) -> None:
    with _Mitglied(lauf, name, gepackt=False) as m, quelle.open("rb") as f:
        while stueck := f.read(_KOPIE_STUECK):
            m.write(stueck)
    lauf.dateien[name] = {"bytes": m.bytes, "sha256": m.h.hexdigest()}


def _sicherungen(lauf: _Lauf, ordner: Path) -> None:
    if not ordner.is_dir():
        return
    for p in sorted(ordner.iterdir()):
        if not p.is_file():
            continue
        treffer = SICHERUNG_MUSTER.match(p.name)
        nr = int(treffer.group(1)) if treffer else None
        if nr is not None and nr not in lauf.anlage_ids and lauf.umfang is not None:
            continue                                   # Sicherung einer anderen Anlage — nicht Teil dieses Backups
        grund = ("name" if nr is None else "anlage_fehlt" if nr not in lauf.anlage_ids
                 else "info_passt_nicht" if _info_anlage(p) != nr else None)
        if grund is not None:
            lauf.sicherungen_ausgelassen.append({"name": p.name, "grund": grund})
            continue
        _kopiere_datei(lauf, p, f"dateien/{ordner.name}/{p.name}")


def sicherungs_ordner(daten_verz: Path) -> Path:
    from backend.services.zuordnung_wechsel.einzug import SICHERUNG_ORDNER

    return daten_verz / SICHERUNG_ORDNER


# ─── Bau ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def schreibe_backup(zf: zipfile.ZipFile, db_pfad: str, umfang: Optional[int], *, daten_verz: Path,
                    jetzt: datetime) -> dict:
    """Das ganze Backup in ``zf`` (``umfang`` = Nummer der Anlage, ``None`` = alle Anlagen); Antwort = Kopf (``inhalt.json``).
    ``LookupError`` ohne die Anlage; ``SicherungFehlgeschlagen`` für eine Tabelle oder einen Wert (mit Ort); jeder Fehler wirft
    (der Aufrufer verwirft die Datei, V-5)."""
    from backend.core import config
    from backend.core.laufzeit import zeitzone

    con = auszug.verbinde(db_pfad)
    try:
        con.execute("BEGIN")
        lauf = _Lauf(con=con, db=auszug._pragma(con), umfang=umfang, zf=zf, datum=jetzt.timetuple()[:6])
        anlagen = _anlagen(lauf)
        _alle_tabellen(lauf)
        einstellungen = _einstellungen(lauf)
        with _Mitglied(lauf, "einstellungen.json") as m:
            m.write(_json_bytes({"spalten": ["key", "value", "updated_at", "bezug", "anlage_id"], "einstellungen": einstellungen}))
        migrationen = _migrationen(lauf)
        con.execute("COMMIT")
    finally:
        con.close()
    _sicherungen(lauf, sicherungs_ordner(daten_verz))
    inhalt = {
        "format": FORMAT, "format_version": FORMAT_VERSION, "profil": reg.PROFIL_BACKUP,
        "umfang": "alle" if umfang is None else "anlage", "erstellt": jetzt.astimezone().isoformat(timespec="seconds"),
        "zeitzone": zeitzone(jetzt), "eedc_version": config.APP_VERSION,
        "installation": "addon" if config.HA_INTEGRATION_AVAILABLE else "standalone",
        "migrationen": migrationen, "anlagen": anlagen,
        "tabellen": dict(sorted(lauf.tabellen.items())), "tabellen_ohne_quelle": lauf.tabellen_ohne_quelle,
        "schema": _schema(lauf),
        "einstellungen": {"zeilen": len(einstellungen), "bytes": m.bytes, "sha256": m.h.hexdigest()},
        "einstellungen_unbekannt": lauf.einstellungen_unbekannt,
        "einstellungen_ohne_anlage": {"zahl": len(lauf.einstellungen_ohne_anlage), "schluessel": lauf.einstellungen_ohne_anlage},
        "dateien": dict(sorted(lauf.dateien.items())), "sicherungen_ausgelassen": lauf.sicherungen_ausgelassen,
        "ohne_anlagenbezug": lauf.ohne_anlagenbezug,
        "zugang_entfernt": [{"ort": o, "anlage_id": a, "art": art}
                            for o, a, art in sorted(lauf.zugang, key=lambda x: (x[0], x[1] or 0, x[2]))],
        "teile": _teile(), "vollstaendig": True,
    }
    info = zipfile.ZipInfo("inhalt.json", date_time=lauf.datum)
    info.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(info, _json_bytes(inhalt))
    return inhalt


def _baue_zip(teil: Path, db_pfad: str, umfang: Optional[int], daten_verz: Path, jetzt: datetime) -> dict:
    with zipfile.ZipFile(teil, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
        return schreibe_backup(zf, db_pfad, umfang, daten_verz=daten_verz, jetzt=jetzt)


def _dateiname(inhalt: dict, jetzt: datetime) -> str:
    if inhalt["umfang"] == "alle":
        slug = "alle"
    else:
        a = inhalt["anlagen"][0]
        slug = re.sub(r"[^A-Za-z0-9]+", "-", a["name"] or "").strip("-")[:40] or str(a["id"])
    return f"eedc_backup_{slug}_{jetzt.strftime('%Y-%m-%d')}.zip"


async def bereitstellen(umfang, *, db_pfad: Optional[str] = None, daten_verz: Optional[Path] = None,
                        jetzt: Optional[datetime] = None) -> dict:
    """Backup bauen und ablegen (``umfang`` = Nummer der Anlage oder ``ablage.ALLE``). Antwort: Marke und Felder.

    Nähte: ``db_pfad`` (Standard ``settings.database_path``), ``daten_verz`` (Standard: Ordner der Datenbank, wie
    ``einzug.sicherungs_ordner``), ``jetzt``."""
    from backend.core.config import settings

    db_pfad = str(db_pfad or settings.database_path)
    daten_verz = Path(daten_verz) if daten_verz is not None else Path(db_pfad).parent
    jetzt = jetzt or datetime.now()
    schluessel = ablage.ALLE if umfang == ablage.ALLE else int(umfang)
    async with ablage.sperre(schluessel):
        verz = ablage.bereit(db_pfad)
        ablage.raeume_verwaiste(db_pfad)
        teil = ablage.neue_teil_datei(verz, schluessel)
        try:
            inhalt = await asyncio.to_thread(_baue_zip, teil, db_pfad, None if schluessel == ablage.ALLE else schluessel,
                                             daten_verz, jetzt)
            ziel = teil.with_suffix("")
            os.replace(teil, ziel)
        except BaseException:
            teil.unlink(missing_ok=True)
            raise
        groesse = ziel.stat().st_size
        felder = {"dateiname": _dateiname(inhalt, jetzt), "bytes": groesse, "megabyte": groesse / 1_000_000,
                  "gueltig_s": ablage.GUELTIG_S, "umfang": inhalt["umfang"], "anlagen": [a["id"] for a in inhalt["anlagen"]],
                  "zeilen": sum(t["zeilen"] for t in inhalt["tabellen"].values()), "dateien": len(inhalt["dateien"]),
                  "zugang_entfernt": inhalt["zugang_entfernt"], "sicherungen_ausgelassen": inhalt["sicherungen_ausgelassen"]}
        e = ablage.ersetze(schluessel, ziel, felder["dateiname"], felder)
    return {"marke": e.marke, **felder}
