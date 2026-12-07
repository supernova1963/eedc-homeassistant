"""Vollbackup S2 — die «Bühne»: eine hochgeladene, geprüfte Datei als eigene SQLite-Datei (Bauplan «Vollbackup» Fassung 2,
7.12.2026, B-1 Phase 1, B-2 mit E-2, §3.3, §5 S2). **``eedc.db`` wird hier nie geschrieben** — die Ziel-Datenbank liest nur
``altbackup_regeln`` (``PRAGMA table_info``, nur lesend).

* **Ordner** ``<daten>/vollbackup/<kennung>/`` (MA-2; ``<daten>`` = Ordner der Datenbank): ``backup.zip`` (der Upload, in Stücken von
  1 MiB auf die Datei geschrieben — nie ganz im Speicher), ``buehne.db``. Unbestätigte Bühnen verfallen nach 60 Minuten
  (``raeume_alte``, bei jedem neuen Hochladen).
* **Schema über dieselbe Funktion wie das Ziel** (B-1, GE-9): die Modell-Importe von ``core/database.py::init_db`` (aus dessen
  Quelltext gelesen, nicht ``backend.models``), ``run_migrations``, ``create_all``, dazu ``MIGRATIONS_DDL``.
* **Laden** je ``tabellen/<t>.json`` Zeile für Zeile (das Format von ``sichern.py``: eine Zeile je Datensatz), in Blöcken; BLOB-Zellen
  über ``zeroblob`` + ``blobopen`` stückweise aus ihrem Mitglied; ``einstellungen.json`` nach ``settings`` (ohne Klasse ``nie`` —
  ``vollbackup_*`` kommt nie aus einer Datei); dazu die Tabelle ``_vollbackup_buehne`` mit Kopf, den **vom Backup getragenen
  Spalten** je Tabelle (E-2: Grundlage des Einfügens in S3) und den Altbackup-Regeln.
* **Was eine Datei nie in die Bühne bringt** (Nacharbeit Nr. 5): dieselben Zugangs-Orte des Registers wie beim Sichern (V-3) —
  Passwörter, Cloud-Zugänge, Solcast-Schlüssel, Adresse der Hersteller-Oberfläche, Verbindung zu Home Assistant, PIN, Sperr-Geheimnis,
  dazu jeder Schlüssel der Backup-Schlüsselwort-Liste; die Orte stehen in ``zugang_aus_datei``, die Vorschau nennt sie.
* **Form und Größe** (Nacharbeit Nr. 2, Nr. 4): jede Zeile höchstens ``pruefen.DECKEL_ZEILE``, eine Liste mit so vielen Zellen wie
  Spalten, jede Zelle Zahl, Text oder leer; Lesefehler und Formfehler ⇒ «beschädigt»; Zeilenzahl = Kopf.
* **Altbackup-Regel** (B-2, GE-2 Regel 2, Auftrag 7.12.2026, vom Master bestätigt): für eine Spalte, die das Backup nicht trägt, gilt in dieser Reihenfolge
  ``ALTBACKUP_VORGABE`` (Abweichung der Leiter, mit Beleg) · die **DDL-Vorgabe der Ziel-Datenbank** · die Modell-Vorgabe
  (``Column.default``) · ``NULL``, wo das Ziel es erlaubt · sonst Ablehnung im Klartext, wenn die Tabelle im Backup Zeilen trägt. Die Bühne trägt den Wert der Regel (ihr
  frisches Schema hat die Vorgaben des gewachsenen Ziels nicht, M5 der Gegenprüfung).
* **Platz** (§3.3, GE-9): vor dem Hochladen (bekannte Größe) und vor dem Aufbau mindestens ``2 ×`` geschätzte Bühne frei; während
  beider in Abständen mindestens ``RESERVE`` — sonst Abbruch, der Ordner wird gelöscht.

Schwesterdateien: ``pruefen.py`` (Datei-Prüfung), ``vorschau.py`` (liest die Bühne), ``sichern.py`` (schreibt das Format).
"""

from __future__ import annotations

import ast
import asyncio
import importlib
import inspect
import io
import json
import re
import secrets
import shutil
import sqlite3
import textwrap
import time
import zipfile
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Awaitable, Callable, Optional

from backend.services.diagnose_paket import register as reg
from backend.services.vollbackup import pruefen, sichern

ORDNER_NAME = "vollbackup"
UNBESTAETIGT_S = 3600
KENNUNG = re.compile(r"^[A-Za-z0-9_-]{22,64}$")
STUECK = 1 << 20
BLOCK = 5000
#: Mindestens frei während Hochladen und Aufbau (darunter Abbruch).
RESERVE = 64 << 20
#: Bühne ≈ Faktor × Bytes der Tabellen-Mitglieder (Kopf ``tabellen[t].bytes``) + Dateien — gemessen 7.12.2026 an sechs Kopien
#: (Bühne ÷ Bytes der Mitglieder 1,32 lab-2026-12-04 … 1,56 prod-2026-11-15; der Faktor rundet nach oben).
SCHAETZ_FAKTOR = 1.6
META = "_vollbackup_buehne"
#: Abweichungen der Leiter-Auffüllung von DDL- und Modell-Vorgabe für Spalten, die ein älteres Backup nicht trägt (B-2, E-2):
#: ``(tabelle, spalte) → wert`` mit Beleg der Leiter im Kommentar. Leer: die zwei bedingten Auffüllungen der Leiter
#: (``anlagen.vollbackfill_durchgefuehrt``, ``anlagen.prognose_quelle``, ``core/database.py::_migrate_anlagen_spalten``) stammen aus
#: v3.x und stehen in jedem Backup des Formats 1; ein Eintrag gehört hierher, wenn eine künftige Spalte nur über die Leiter gefüllt
#: wird (Regel für künftige Spalten, Bauplan §4 «Migrationsstand»).
ALTBACKUP_VORGABE: dict[tuple[str, str], Any] = {}


@dataclass(frozen=True)
class Pfade:
    kennung: str
    verz: Path

    @property
    def datei(self) -> Path:
        return self.verz / "backup.zip"

    @property
    def db(self) -> Path:
        return self.verz / "buehne.db"


def ordner(daten_verz: Path) -> Path:
    return Path(daten_verz) / ORDNER_NAME


class BuehneNichtGefunden(Exception):
    """Eine Bühne mit dieser Kennung gibt es nicht (Kennung außerhalb des Musters, verfallen oder geräumt) — eigener Typ, damit die
    Route nur diesen Fall als 404 meldet und kein ``KeyError`` darin verschwindet (Nacharbeit Nr. 6)."""


def pfade(daten_verz: Path, kennung: str) -> Pfade:
    """Die Pfade einer Bühne; ``BuehneNichtGefunden`` für eine Kennung außerhalb des Musters oder ohne Ordner."""
    if not isinstance(kennung, str) or not KENNUNG.match(kennung):
        raise BuehneNichtGefunden(kennung)
    p = Pfade(kennung, ordner(daten_verz) / kennung)
    if not p.verz.is_dir():
        raise BuehneNichtGefunden(kennung)
    return p


def frei_bytes(pfad: Path) -> int:
    """Freier Platz am Ort ``pfad`` (Naht für Tests)."""
    return shutil.disk_usage(pfad).free


def _platz_fehlt(benoetigt: int, frei: int) -> pruefen.Abgelehnt:
    mb = max(1, round(benoetigt / 1e6))
    return pruefen._ab("platz", f"Zu wenig freier Speicher: für das Prüfen dieses Vollbackups braucht eedc etwa {mb} MB, frei "
                                f"sind {round(frei / 1e6)} MB. Schaffe Platz und lade die Datei erneut hoch.",
                       benoetigt_bytes=benoetigt, frei_bytes=frei)


def raeume_alte(daten_verz: Path, jetzt_s: Optional[float] = None) -> list[str]:
    """Bühnen, deren Ordner länger als ``UNBESTAETIGT_S`` unverändert ist, löschen (S2: es gibt noch keinen Auftrag)."""
    wurzel = ordner(daten_verz)
    if not wurzel.is_dir():
        return []
    grenze = (time.time() if jetzt_s is None else jetzt_s) - UNBESTAETIGT_S
    weg = []
    for p in wurzel.iterdir():
        if p.is_dir() and KENNUNG.match(p.name) and p.stat().st_mtime < grenze:
            shutil.rmtree(p, ignore_errors=True)
            weg.append(p.name)
    return weg


async def nimm_auf(lesen: Callable[[int], Awaitable[bytes]], daten_verz: Path, groesse: Optional[int] = None) -> Pfade:
    """Den Upload in Stücken auf ``backup.zip`` einer neuen Bühne schreiben; Platz vorher (bekannte Größe) und je 8 MiB."""
    wurzel = ordner(daten_verz)
    wurzel.mkdir(parents=True, exist_ok=True)
    wurzel.chmod(0o700)
    if groesse is not None and frei_bytes(wurzel) < groesse + RESERVE:
        raise _platz_fehlt(groesse + RESERVE, frei_bytes(wurzel))
    kennung = secrets.token_urlsafe(24)
    p = Pfade(kennung, wurzel / kennung)
    p.verz.mkdir(mode=0o700)
    try:
        n = 0
        with p.datei.open("wb") as f:
            while stueck := await lesen(STUECK):
                f.write(stueck)
                n += len(stueck)
                if n % (8 * STUECK) < len(stueck) and frei_bytes(wurzel) < RESERVE:
                    raise _platz_fehlt(n + RESERVE, frei_bytes(wurzel))
    except BaseException:
        shutil.rmtree(p.verz, ignore_errors=True)
        raise
    return p


# ─── Schema ──────────────────────────────────────────────────────────────────────────────────────────────────────

def _modelle_wie_init_db() -> None:
    """Die Modell-Module, die ``init_db`` importiert (aus seinem Quelltext) — nicht ``backend.models`` (lädt nicht alle)."""
    from backend.core import database

    baum = ast.parse(textwrap.dedent(inspect.getsource(database.init_db)))
    for n in ast.walk(baum):
        if isinstance(n, ast.ImportFrom) and n.module == "backend.models":
            for a in n.names:
                importlib.import_module(f"backend.models.{a.name}")


async def _schema(db_pfad: Path) -> None:
    from sqlalchemy.ext.asyncio import create_async_engine

    from backend.core.database import Base, run_migrations

    _modelle_wie_init_db()
    eng = create_async_engine(f"sqlite+aiosqlite:///{Path(db_pfad).resolve()}")
    try:
        async with eng.begin() as conn:
            await run_migrations(conn)
            await conn.run_sync(Base.metadata.create_all)
    finally:
        await eng.dispose()


def erzeuge_schema(db_pfad: Path) -> None:
    """Bühnen-Schema wie ``init_db`` (ohne Daten-Migrationen), dazu ``migrations`` und die Meta-Tabelle. Im Thread."""
    asyncio.run(_schema(db_pfad))
    con = sqlite3.connect(db_pfad)
    try:
        con.execute(reg.MIGRATIONS_DDL)
        con.execute(f'CREATE TABLE "{META}" (schluessel TEXT PRIMARY KEY, wert TEXT NOT NULL)')
        con.commit()
    finally:
        con.close()


# ─── Altbackup-Regel (B-2, E-2) ──────────────────────────────────────────────────────────────────────────────────

def ziel_ddl(ziel_db_pfad: str) -> dict[str, dict[str, tuple[bool, Optional[str]]]]:
    """``{tabelle: {spalte: (not_null, dflt_value)}}`` der Ziel-Datenbank — nur lesend."""
    from backend.services.diagnose_paket import auszug

    con = auszug.verbinde(ziel_db_pfad)
    try:
        namen = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
        return {t: {r[1]: (bool(r[3]), r[4]) for r in con.execute(f'PRAGMA table_info("{t}")')} for t in namen}
    finally:
        con.close()


def _sql_wert(ausdruck: str) -> Any:
    """Den DDL-Vorgabe-Ausdruck des Ziels auswerten (``'keine_ust'``, ``19.0``, ``0``)."""
    con = sqlite3.connect(":memory:")
    try:
        return con.execute(f"SELECT {ausdruck}").fetchone()[0]
    finally:
        con.close()


def _modell_vorgabe(t: str, s: str) -> tuple[bool, Any]:
    """``(vorhanden, wert)`` aus ``Column.default`` in Speicherform (Bind-Prozessor des SQLite-Dialekts)."""
    from sqlalchemy.dialects import sqlite as sqlite_dialekt

    from backend.core.database import Base

    tab = Base.metadata.tables.get(t)
    col = tab.c.get(s) if tab is not None else None
    if col is None or col.default is None or getattr(col.default, "is_sequence", False):
        return False, None
    arg = col.default.arg
    try:
        wert = arg(None) if callable(arg) else arg
    except Exception:  # noqa: BLE001 — eine Vorgabe, die einen Ausführungs-Kontext braucht, gilt als nicht vorhanden
        return False, None
    proz = col.type.bind_processor(sqlite_dialekt.dialect())
    return True, proz(wert) if proz is not None else wert


def altbackup_regel(t: str, s: str, ddl: dict) -> dict:
    """B-2/E-2 in der vom Master bestätigten Reihenfolge: ``ALTBACKUP_VORGABE`` → DDL-Vorgabe des Ziels → Modell-Vorgabe → NULL, wo
    das Ziel es erlaubt → ``regel: "ablehnung"`` (abgelehnt wird erst, wenn die Tabelle im Backup eine Zeile trägt, Nacharbeit Nr. 11)."""
    out = {"tabelle": t, "spalte": s}
    if (t, s) in ALTBACKUP_VORGABE:
        return {**out, "regel": "altbackup_vorgabe", "wert": ALTBACKUP_VORGABE[(t, s)]}
    not_null, dflt = ddl.get(t, {}).get(s, (None, None))
    if dflt is not None:
        return {**out, "regel": "ddl_ziel", "wert": _sql_wert(dflt)}
    da, wert = _modell_vorgabe(t, s)
    if da:
        return {**out, "regel": "modell", "wert": wert}
    if not not_null:
        return {**out, "regel": "null", "wert": None}
    return {**out, "regel": "ablehnung", "wert": None}


def _zu_alt(regeln: list[dict]) -> pruefen.Abgelehnt:
    return pruefen._ab("zu_alt", "Das Vollbackup ist zu alt für diese eedc-Version: ihm fehlen Werte, die diese Version verlangt und "
                                 "nicht selbst ergänzen kann. Spiele es zuerst in eine passende ältere eedc-Version zurück oder sichere "
                                 "an der Quelle neu.", technisch={"spalten": [f"{r['tabelle']}.{r['spalte']}" for r in regeln]})


# ─── Laden ───────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class _Lauf:
    con: sqlite3.Connection
    zf: zipfile.ZipFile
    pruefung: pruefen.Pruefung
    ddl: dict
    wurzel: Path
    getragen: dict = field(default_factory=dict)
    altbackup: list = field(default_factory=list)
    unbekannte_spalten: dict = field(default_factory=dict)
    #: Zugangs-Orte, die die Datei trug (ein Vollbackup trägt sie nie, V-3) — beim Laden weggelassen (Nacharbeit Nr. 5).
    zugang: set = field(default_factory=set)
    zeilen: int = 0


#: Zellen, die ein Vollbackup trägt (``sichern._zeilen``: Werte, wie ``sqlite3`` sie liefert; BLOBs als Verweis auf ein Mitglied).
_ZELLE = frozenset({type(None), int, float, str, bool})
#: Vorfilter der Schlüsselwort-Regel (Teilwörter von ``reg.BACKUP_SCHLUESSELWOERTER`` in Kleinschreibung, eine Obermenge ihrer
#: Treffer): nur eine Zelle mit einem davon wird als JSON gelesen — der Ausdruck mit ``re.I`` kostete an prod 2,3 s je Bühne.
_VORFILTER = ("token", "passw", "secret", "authori", "apikey", "api_key", "credential", "bearer", '"pw"')


def _oeffne_mitglied(zf: zipfile.ZipFile, name: str):
    try:
        return zf.open(name)
    except pruefen.DATEI_FEHLER as e:
        raise pruefen.beschaedigt(name, type(e).__name__) from e


def _lies_zeile(f: io.TextIOWrapper, name: str) -> str:
    """Eine Zeile mit Deckel (Nacharbeit Nr. 4); ein Lesefehler ⇒ «beschädigt»."""
    try:
        zeile = f.readline(pruefen.DECKEL_ZEILE + 1)
    except pruefen.DATEI_FEHLER as e:
        raise pruefen.beschaedigt(name, type(e).__name__) from e
    if len(zeile) > pruefen.DECKEL_ZEILE:
        raise pruefen.zu_gross(name, pruefen.DECKEL_ZEILE)
    return zeile


def _json_zeile(text: str, name: str) -> Any:
    try:
        return json.loads(text)
    except ValueError as e:
        raise pruefen.beschaedigt(name, "zeile_kein_json") from e


def _zeilen_der_datei(f: io.TextIOWrapper, name: str) -> tuple[list[str], Any]:
    """Kopfzeile und Zeilen-Iterator eines Tabellen-Mitglieds (Format ``sichern._tabelle``: eine Zeile je Datensatz)."""
    kopf = _lies_zeile(f, name).rstrip("\n")
    if not (kopf.startswith('{"spalten":') and kopf.endswith(',"zeilen":[')):
        raise pruefen.beschaedigt(name, "kopfzeile")
    spalten = _json_zeile(kopf + "]}", name).get("spalten")
    if not (isinstance(spalten, list) and spalten and all(isinstance(x, str) for x in spalten) and len(set(spalten)) == len(spalten)):
        raise pruefen.beschaedigt(name, "spalten")

    def zeilen():
        while True:
            zeile = _lies_zeile(f, name)
            if not zeile:
                raise pruefen.beschaedigt(name, "ende_fehlt")
            zeile = zeile.rstrip("\n")
            if zeile == "]}":
                return
            z = _json_zeile(zeile[:-1] if zeile.endswith(",") else zeile, name)
            if not (type(z) is list and len(z) == len(spalten) and _ZELLE.issuperset(map(type, z))):
                raise pruefen.beschaedigt(name, "zeile_form")
            yield z

    return spalten, zeilen()


def _blob_spalten(t: str) -> set[str]:
    tab = reg.backup_register()[t]
    return {s for s, sp in tab.spalten.items() if sp.blob}


def _pk_spalte(t: str, spalten: list[str]) -> Optional[str]:
    """Schlüssel der BLOB-Mitglieder (wie ``sichern._zeilen``): ``id``, sonst ``anlage_id``."""
    return "id" if "id" in spalten else ("anlage_id" if "anlage_id" in spalten else None)


def _ganz_zugang(t: str, s: str) -> bool:
    sp = reg.backup_register()[t].spalten.get(s)
    return sp is not None and sp.backup == "zugang" and not sp.zugang_pfade


def _spaltenplan(lauf: _Lauf, t: str, getragen: list[str]) -> tuple[list[int], list[str], list, list]:
    """(Index der übernommenen Spalten, Spaltenliste des Einfügens, Werte der fehlenden Spalten nach der Altbackup-Regel, Regeln
    «ablehnung»). Eine Spalte der Klasse ``zugang`` (ganz) wird nie geladen."""
    buehne = [r[1] for r in lauf.con.execute(f'PRAGMA table_info("{t}")')]
    lauf.zugang.update(f"{t}.{s}" for s in getragen if _ganz_zugang(t, s))
    idx = [i for i, s in enumerate(getragen) if s in buehne and not _ganz_zugang(t, s)]
    fremd = [s for s in getragen if s not in buehne]
    if fremd:
        lauf.unbekannte_spalten[t] = fremd
    geladen = [getragen[i] for i in idx]
    regeln = [altbackup_regel(t, s, lauf.ddl) for s in buehne if s not in geladen]
    lauf.altbackup.extend(regeln)
    lauf.getragen[t] = geladen
    return idx, geladen + [r["spalte"] for r in regeln], [r["wert"] for r in regeln], [r for r in regeln if r["regel"] == "ablehnung"]


def _zugang_wandler(lauf: _Lauf, t: str, spalten: list[str]) -> list[tuple[int, str, frozenset]]:
    """(Index, Ort, Zugangs-Pfade) je JSON-Spalte des Registers: dieselben Orte wie beim Sichern (V-3, Nacharbeit Nr. 5)."""
    tab = reg.backup_register()[t]
    return [(j, f"{t}.{s}", tab.spalten[s].zugang_pfade) for j, s in enumerate(spalten)
            if s in tab.spalten and tab.spalten[s].json]


def _schluesselwort_moeglich(wert: str) -> bool:
    """Vorfilter; eine Zelle mit ``\\u``-Maskierung (ein Schlüssel könnte so verborgen sein) wird immer ganz gelesen."""
    klein = wert.lower()
    return "\\u" in klein or any(w in klein for w in _VORFILTER)


def _ohne_zugang(lauf: _Lauf, ort: str, pfade: frozenset, wert: Any) -> Any:
    """Zugangs-Pfade des Registers und Schlüssel der Backup-Schlüsselwort-Liste aus einer JSON-Zelle nehmen (wie ``sichern``)."""
    if not isinstance(wert, str) or not (pfade or _schluesselwort_moeglich(wert)):
        return wert
    sammler = SimpleNamespace(zugang=set())
    neu = sichern._json_zelle(sammler, ort, pfade, wert, None)
    lauf.zugang.update(o for o, _a, _art in sammler.zugang)
    return neu


def _lade_tabelle(lauf: _Lauf, t: str, name: str) -> None:
    blobs = _blob_spalten(t)
    with _oeffne_mitglied(lauf.zf, name) as roh, io.TextIOWrapper(roh, encoding="utf-8") as f:
        getragen, zeilen = _zeilen_der_datei(f, name)
        idx, spalten, fehlend, ablehnung = _spaltenplan(lauf, t, getragen)
        pk = _pk_spalte(t, getragen)
        pk_i = getragen.index(pk) if pk is not None else None
        blob_i = [(j, getragen[i]) for j, i in enumerate(idx) if getragen[i] in blobs and pk_i is not None]
        zugang_i = _zugang_wandler(lauf, t, spalten[:len(idx)])
        sql = f'INSERT INTO "{t}" ({", ".join(chr(34) + s + chr(34) for s in spalten)}) VALUES ({", ".join("?" * len(spalten))})'
        offen, block, n = [], [], 0
        for z in zeilen:
            if ablehnung:
                raise _zu_alt(ablehnung)
            werte = [z[i] for i in idx] + fehlend
            for j, ort, pfade in zugang_i:
                werte[j] = _ohne_zugang(lauf, ort, pfade, werte[j])
            for j, s in blob_i:
                if werte[j] == f"dateien/{t}/{z[pk_i]}/{s}" and werte[j] in lauf.pruefung.mitglieder.dateien:
                    offen.append((z[pk_i], s, werte[j]))
                    werte[j] = b""
            block.append(werte)
            n += 1
            if len(block) >= BLOCK:
                _schreibe(lauf, t, sql, block)
                block = []
        _schreibe(lauf, t, sql, block)
    for r in ablehnung:                        # die Tabelle trägt keine Zeile: nichts fehlt (Nacharbeit Nr. 11)
        r["regel"] = "ohne_zeilen"
    if lauf.pruefung.kopf["tabellen"][t]["zeilen"] != n:
        raise pruefen.beschaedigt(name, "zeilenzahl")
    lauf.zeilen += n
    for schluessel, s, mitglied in offen:
        _blob_fuellen(lauf, t, pk, schluessel, s, mitglied)


def _platz_waehrend(lauf: _Lauf) -> None:
    frei = frei_bytes(lauf.wurzel)
    if frei < RESERVE:
        raise _platz_fehlt(RESERVE, frei)


def _schreibe(lauf: _Lauf, t: str, sql: str, block: list) -> None:
    if not block:
        return
    try:
        lauf.con.executemany(sql, block)
    except sqlite3.IntegrityError as e:
        raise pruefen._ab("passt_nicht", "Die Datei passt nicht zu dieser eedc-Version: Einträge darin widersprechen den Regeln, nach "
                                         "denen eedc seine Daten ablegt. Sie wurde vermutlich verändert.",
                          technisch={"tabelle": t, "grund": str(e)[:200]}) from e
    _platz_waehrend(lauf)


def _blob_fuellen(lauf: _Lauf, t: str, pk: str, schluessel: Any, s: str, mitglied: str) -> None:
    groesse = lauf.zf.getinfo(mitglied).file_size
    lauf.con.execute(f'UPDATE "{t}" SET "{s}" = zeroblob(?) WHERE "{pk}" = ?', (groesse, schluessel))
    rowid = lauf.con.execute(f'SELECT rowid FROM "{t}" WHERE "{pk}" = ?', (schluessel,)).fetchone()[0]
    with lauf.con.blobopen(t, s, rowid) as b:
        pruefen.lies_stuecke(lauf.zf, mitglied, b.write)


def _einstellung_ok(e: Any) -> bool:
    return (isinstance(e, dict) and isinstance(e.get("key"), str) and (e.get("value") is None or isinstance(e.get("value"), str))
            and isinstance(e.get("updated_at"), str))


def _einstellungen(lauf: _Lauf) -> list[dict]:
    """``einstellungen.json`` → ``settings`` der Bühne. Übergangen (und genannt): ein Schlüssel ohne Klasse, einer der Klasse
    ``nie`` und einer der Klasse ``zugang`` ohne Pfade; aus den übrigen fallen die Zugangs-Pfade (wie beim Sichern)."""
    daten = pruefen.lies_json(lauf.zf, "einstellungen.json", pruefen.DECKEL_EINSTELLUNGEN)
    liste = daten.get("einstellungen") if isinstance(daten, dict) else None
    if not (isinstance(liste, list) and all(_einstellung_ok(e) for e in liste)):
        raise pruefen.beschaedigt("einstellungen.json", "form")
    uebergangen = []
    for e in liste:
        klasse = reg.einstellung(e["key"])
        if klasse is None or klasse.backup == "nie":
            uebergangen.append({"name": f"einstellungen.json:{e['key']}",
                                "grund": "einstellung_unbekannt" if klasse is None else "einstellung_nie"})
            continue
        if klasse.backup == "zugang" and not klasse.zugang_pfade:
            if sichern._wert_nicht_leer(e["value"]):
                lauf.zugang.add(f"settings.{e['key']}")
            continue
        wert = _ohne_zugang(lauf, f"settings.{e['key']}", klasse.zugang_pfade, e["value"])
        lauf.con.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)", (e["key"], wert, e["updated_at"]))
    return uebergangen


def _meta(lauf: _Lauf, werte: dict) -> None:
    lauf.con.executemany(f'INSERT INTO "{META}" (schluessel, wert) VALUES (?, ?)',
                         [(k, json.dumps(v, ensure_ascii=False, default=str)) for k, v in werte.items()])


def schaetzung(kopf: dict) -> int:
    """Geschätzte Größe der Bühne aus dem Kopf (Bytes der Tabellen-Mitglieder × Faktor + Dateien)."""
    tab = sum(int((s or {}).get("bytes") or 0) for s in (kopf.get("tabellen") or {}).values())
    dat = sum(int((d or {}).get("bytes") or 0) for d in (kopf.get("dateien") or {}).values())
    return int(tab * SCHAETZ_FAKTOR) + dat


def baue(p: Pfade, pruefung: pruefen.Pruefung, *, ziel_db_pfad: str, jetzt: datetime) -> dict:
    """Die Bühne aus der geprüften Datei aufbauen (im Thread); Antwort = Zusammenfassung. ``Abgelehnt`` ⇒ Aufrufer löscht."""
    wurzel = p.verz.parent
    bedarf = 2 * schaetzung(pruefung.kopf) + RESERVE
    if frei_bytes(wurzel) < bedarf:
        raise _platz_fehlt(bedarf, frei_bytes(wurzel))
    t0 = time.monotonic()
    erzeuge_schema(p.db)
    con = sqlite3.connect(p.db, isolation_level=None)
    try:
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("BEGIN")
        with zipfile.ZipFile(p.datei) as zf:
            lauf = _Lauf(con, zf, pruefung, ziel_ddl(ziel_db_pfad), wurzel)
            for t, name in sorted(pruefung.mitglieder.tabellen.items()):
                _lade_tabelle(lauf, t, name)
            uebergangen = _einstellungen(lauf)
        fk: dict[str, int] = {}
        for t, *_ in con.execute("PRAGMA foreign_key_check"):
            fk[t] = fk.get(t, 0) + 1
        zusammen = {"zeilen": lauf.zeilen, "tabellen": len(lauf.getragen), "altbackup": lauf.altbackup,
                    "unbekannte_spalten": lauf.unbekannte_spalten, "fremdschluessel_offen": dict(sorted(fk.items())),
                    "zugang_aus_datei": sorted(lauf.zugang),
                    "uebersprungen": pruefung.mitglieder.uebersprungen + uebergangen,
                    "sicherungen": pruefung.mitglieder.sicherungen, "zeitzone": pruefung.zeitzone,
                    "geschaetzt_bytes": schaetzung(pruefung.kopf), "aufgebaut": jetzt.isoformat(timespec="seconds")}
        _meta(lauf, {"kopf": pruefung.kopf, "getragen": lauf.getragen, "zusammenfassung": zusammen})
        con.execute("COMMIT")
    finally:
        con.close()
    zusammen.update(dauer_s=round(time.monotonic() - t0, 2), buehne_bytes=p.db.stat().st_size)
    return zusammen


def lies_meta(db_pfad: Path) -> dict:
    con = sqlite3.connect(Path(db_pfad).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return {k: json.loads(v) for k, v in con.execute(f'SELECT schluessel, wert FROM "{META}"')}
    finally:
        con.close()


def sitzungen(db_pfad: Path):
    """``(sitzungen, engine)`` — nur lesende Sitzungen auf die Bühne (für ``diagnose_paket/ha_abgleich.py``)."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    uri = Path(db_pfad).resolve().as_uri() + "?mode=ro"
    eng = create_async_engine("sqlite+aiosqlite:///" + uri.replace("file://", "file:", 1) + "&uri=true")
    macher = async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)

    @asynccontextmanager
    async def _sitzung():
        async with macher() as s:
            yield s

    return _sitzung, eng


# ─── Ablauf ──────────────────────────────────────────────────────────────────────────────────────────────────────

_SPERRE: Optional[asyncio.Lock] = None


def _sperre() -> asyncio.Lock:
    global _SPERRE
    if _SPERRE is None:
        _SPERRE = asyncio.Lock()
    return _SPERRE


def _pruefe_und_baue(p: Pfade, ziel_db_pfad: str, ziel_zeitzone: Optional[dict], jetzt: datetime) -> dict:
    pruefung = pruefen.pruefe_datei(p.datei, ziel_zeitzone=ziel_zeitzone)
    return baue(p, pruefung, ziel_db_pfad=ziel_db_pfad, jetzt=jetzt)


async def hochladen_und_pruefen(lesen: Callable[[int], Awaitable[bytes]], *, daten_verz: Optional[Path] = None,
                                ziel_db_pfad: Optional[str] = None, groesse: Optional[int] = None,
                                ziel_zeitzone: Optional[dict] = None, jetzt: Optional[datetime] = None) -> dict:
    """Upload → Datei-Prüfung → Bühne. Antwort ``{status: "bereit", kennung, …}`` oder ``{status: "abgelehnt", gruende}``
    (dann ist der Ordner gelöscht). Nähte: ``daten_verz`` (Standard Ordner der Datenbank), ``ziel_db_pfad``, ``ziel_zeitzone``."""
    from backend.core.config import settings

    ziel_db_pfad = str(ziel_db_pfad or settings.database_path)
    daten_verz = Path(daten_verz) if daten_verz is not None else Path(ziel_db_pfad).parent
    jetzt = jetzt or datetime.now()
    async with _sperre():
        raeume_alte(daten_verz)
        try:
            p = await nimm_auf(lesen, daten_verz, groesse)
        except pruefen.Abgelehnt as e:
            return {"status": "abgelehnt", "gruende": e.gruende}
        try:
            zusammen = await asyncio.to_thread(_pruefe_und_baue, p, ziel_db_pfad, ziel_zeitzone, jetzt)
        except pruefen.Abgelehnt as e:
            shutil.rmtree(p.verz, ignore_errors=True)
            return {"status": "abgelehnt", "gruende": e.gruende}
        except BaseException:
            shutil.rmtree(p.verz, ignore_errors=True)
            raise
    return {"status": "bereit", "kennung": p.kennung, **zusammen}
