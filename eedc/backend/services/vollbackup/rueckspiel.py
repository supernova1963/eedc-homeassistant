"""Vollbackup S3 — die Übernahme einer geprüften Bühne beim Start (Bauplan «Vollbackup» Fassung 2, 7.12.2026, B-1, B-2/E-2, B-3/E-3,
B-4/E-1, §3.1–§3.3, §5 S3 Regeln 2–10). Aufgerufen nur über ``auftrag.beim_start`` (erster Schritt von ``init_db``, vor
``run_migrations``) — dann läuft in diesem Prozess noch nichts anderes.

**Eine Transaktion** (``uebernehmen``, Regel 2) über eine eigene ``sqlite3``-Verbindung auf ``eedc.db`` mit der Bühne als
``ATTACH … AS b`` (nur lesend):

1. **Ersetzen** über die Filter des Registers (``anlage``, ``ueber:…``), nie über die Lösch-Route (O-4: keine MQTT-Rücknahme).
2. **Einfügen ID-treu** (B-3) — Spaltenliste = vom Backup getragen ∩ Ziel (E-2), dazu die Spalten, deren Wert die Altbackup-Regel der
   Bühne ohne DDL-Vorgabe setzt (``ALTBACKUP_VORGABE``, Modell-Vorgabe); die übrigen bekommen die DDL-Vorgabe des Ziels.
   **Protokolle** (B-3/E-3, M-2): ohne weitere Anlagen werden sie im Ziel geleert und ID-treu geschrieben; mit weiteren Anlagen
   bleibt ``activity_log`` des Ziels stehen (nicht zurückgespielt), ``data_provenance_log`` wird über den Natural Key mit den
   Geräte-Nummern aus Ziel **und** Backup gelöscht und in der Reihenfolge ``written_at, id`` mit neuen Nummern eingefügt.
3. **settings** (§3.2, O-2): Einträge je Anlage (``korrektur_lauf:``, ``gehaltene_tage:``) der Backup-Anlagen getauscht; Einträge
   gelöschter Anlagen fallen weg und stehen im Ergebnis (``verwaist``); Werte je Anlage in gemeinsamen Einträgen
   (``mqtt_export.zuletzt_publiziert``, ``community_nachsende_lauf.anlagen``, ``wetter_altbestand_nachzug``) getauscht (M-7);
   Einstellungen der Installation (mit Broker-Passwort, Verbindung zu Home Assistant, PIN) nur in eine leere Installation — beim
   Ersetzen einer Anlage bleiben die dieser Installation. **Zugangsdaten der Anlage** (Connector, Cloud, Solcast, Hersteller-Adresse)
   kommen wie jeder andere Wert aus dem Backup (Entscheid Gernot 7.12.2026, hebt V-3 und GE-3 auf).
4. **Leere Installation** (V-11): ``community_auto_share = 0``, ``mqtt_export.enabled = false``.
5. **migrations** (M-1): ohne weitere Anlagen gilt die Liste des Backups (∩ Namen des Codes) — fehlende laufen in diesem Start.
6. **Protokollzeile je Anlage** «Vollbackup zurückgespielt»; **Auftrags-Kennung** nach ``settings.vollbackup_auftrag``
   (dieselbe Transaktion: steht sie dort, wird nie erneut übernommen — Regel 5 von B-1a).
7. ``PRAGMA foreign_key_check`` ohne einen Verweis, den das Zurückspielen öffnet (vorher schon offene im Ziel bleiben), sonst Rollback; **Commit**; ``wal_checkpoint(TRUNCATE)``.

Jeder Fehler ⇒ Rollback, die Installation startet mit dem alten Stand. **Danach, wiederholbar:** die Sicherungen der Sensor-Übernahme
(Regel 7: Name nur nach ``sichern.SICHERUNG_MUSTER`` und als ``Path(name).name``, nur als gewöhnliche neue Datei — eine vorhandene
gleichnamige bleibt, M-6). **Davor:** das Sicherheits-Backup der ersetzten Anlage (``sicherheit.py``, Regel 10) und die Prüfungen
gegen den heutigen Stand (Lage wie bestätigt, Nummern, Migrationsstand, Zeitzone, nichts Neueres — ``pruefe_neuer``).

Schwesterdateien: ``auftrag.py`` (Auftrag, Verfall, Ergebnis), ``sicherheit.py``, ``buehne.py`` (Bühne), ``pruefen.py`` (Lage, Nummern).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import re
import sqlite3
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any, Optional

from backend.services.diagnose_paket import register as reg
from backend.services.vollbackup import buehne, pruefen, sichern

logger = logging.getLogger(__name__)

AUFTRAG_EINSTELLUNG = "vollbackup_auftrag"
#: ``core/sperre.py::SECRET_KEY`` — der Schlüssel der Entsperr-Nachweise; nie im Backup (Klasse ``nie``). Bringt das Backup eine PIN
#: in eine leere Installation, wird er neu erzeugt: alle Nachweise des Ziels werden ungültig, entsperrt wird mit der PIN der Quelle.
SPERR_GEHEIMNIS = "sperre_secret"
PROTOKOLLE = ("activity_log", "data_provenance_log")
_PLATZ_RESERVE = buehne.RESERVE


class RueckspielAbgelehnt(Exception):
    """Der Stand der Installation passt nicht mehr zum bestätigten Auftrag — nichts geschrieben; ``gruende`` wie ``pruefen``."""

    def __init__(self, gruende: list[dict]):
        super().__init__("; ".join(g["code"] for g in gruende))
        self.gruende = gruende


class RueckspielFehler(Exception):
    """Ein Schritt der Übernahme scheitert — Rollback, der alte Stand bleibt."""


# ─── Prüfungen gegen den heutigen Stand (vor dem Schreiben) ──────────────────────────────────────────────────────

_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)")


def _version(text: Any) -> Optional[tuple]:
    m = _VERSION.match(str(text or ""))
    return tuple(int(x) for x in m.groups()) if m else None


def pruefe_neuer(meta: dict, app_version: Optional[str] = None) -> list[dict]:
    """Nachmessung S2: ein Backup einer neueren eedc-Version und Spalten, die dieser Code nicht kennt, nicht still verwerfen."""
    from backend.core.config import APP_VERSION

    kopf, zus = meta["kopf"], meta.get("zusammenfassung") or {}
    out = []
    quelle, hier = _version(kopf.get("eedc_version")), _version(app_version or APP_VERSION)
    if quelle and hier and quelle > hier:
        out.append(pruefen.grund("version_neuer", f"Das Vollbackup stammt aus eedc {kopf.get('eedc_version')}, diese Installation läuft "
                                                  f"mit eedc {app_version or APP_VERSION}. Aktualisiere eedc zuerst und lade die Datei "
                                                  f"dann erneut hoch.", technisch={"eedc_version": kopf.get("eedc_version")}))
    if zus.get("unbekannte_spalten"):
        out.append(pruefen.grund("angaben_unbekannt", "Das Vollbackup trägt Angaben, die diese eedc-Version nicht kennt — es stammt aus "
                                                      "einer neueren eedc-Version; beim Zurückspielen gingen sie verloren. Aktualisiere "
                                                      "eedc zuerst und lade die Datei dann erneut hoch.",
                                 technisch={"spalten": zus["unbekannte_spalten"]}))
    return out


def _ro(pfad) -> sqlite3.Connection:
    return sqlite3.connect(Path(pfad).resolve().as_uri() + "?mode=ro", uri=True)


def pruefe_gegen_ziel(db_pfad: str, p: buehne.Pfade, meta: dict, auftrag: dict, ziel_zeitzone: dict) -> dict:
    """Lage wie bestätigt, Nummern frei, Migrationsstand, Zeitzone, nichts Neueres — sonst ``RueckspielAbgelehnt``. Antwort: Lage."""
    from backend.services.diagnose_paket import auszug

    kopf = meta["kopf"]
    z, b = _ro(db_pfad), _ro(p.db)
    try:
        lage = pruefen.lage(kopf, [{"id": i, "name": n, "created_at": c}
                                   for i, n, c in z.execute("SELECT id, anlagenname, created_at FROM anlagen ORDER BY id")])
        gruende = [lage["ablehnung"]] if lage.get("ablehnung") else []
        if lage["code"] != auftrag.get("lage") or lage["anlage_id"] != auftrag.get("anlage_id"):
            gruende.append(pruefen.grund("lage_geaendert", "Diese Installation hat sich seit der Bestätigung geändert (eine Anlage kam "
                                                           "hinzu oder fiel weg) — eedc hat nichts ersetzt. Lade die Datei erneut hoch.",
                                         technisch={"bestaetigt": auftrag.get("lage"), "jetzt": lage["code"]}))
        if not gruende:
            koll = pruefen.kollisionen(b, z, lage["ersetzt"]["id"] if lage["ersetzt"] else None)
            if koll:
                gruende.append(pruefen.kollisions_ablehnung(koll))
            namen = {r[0] for r in z.execute("SELECT name FROM migrations")} if "migrations" in auszug._pragma(z) else set()
            mig = pruefen.pruefe_migrationen_ziel(kopf, namen, lage)
            if mig.get("ablehnung"):
                gruende.append(mig["ablehnung"])
    finally:
        z.close()
        b.close()
    zz = pruefen.pruefe_zeitzone(kopf["zeitzone"], ziel_zeitzone, pruefen.jahre_des_backups(kopf))
    if not zz["gleich"]:
        gruende.append(pruefen.zeitzone_ablehnung(zz).gruende[0])
    gruende += pruefe_neuer(meta)
    if gruende:
        raise RueckspielAbgelehnt(gruende)
    return lage


def pruefe_platz(daten_verz: Path, p: buehne.Pfade) -> None:
    """Die Datenbank wächst um etwa die Bühne; frei sein müssen zwei Bühnen und die Reserve (§3.3)."""
    bedarf = 2 * p.db.stat().st_size + _PLATZ_RESERVE
    frei = buehne.frei_bytes(Path(daten_verz))
    if frei < bedarf:
        raise RueckspielAbgelehnt(buehne._platz_fehlt(bedarf, frei).gruende)


def bereits_uebernommen(db_pfad: str, kennung: str) -> bool:
    """Steht die Kennung des Auftrags schon in ``settings`` (Regel 5)? Nur lesend."""
    z = _ro(db_pfad)
    try:
        if not z.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'settings'").fetchone():
            return False
        wert = z.execute("SELECT value FROM settings WHERE key = ?", (AUFTRAG_EINSTELLUNG,)).fetchone()
    finally:
        z.close()
    try:
        return wert is not None and json.loads(wert[0]).get("auftrag") == kennung
    except (TypeError, ValueError, AttributeError):
        return False


# ─── Die Transaktion ─────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class _Lauf:
    con: sqlite3.Connection
    meta: dict
    lage: dict
    auftrag: dict
    jetzt: datetime
    anlagen: list = field(default_factory=list)
    zeilen: dict = field(default_factory=dict)
    verwaist: list = field(default_factory=list)
    invs_ziel: set = field(default_factory=set)

    @property
    def kopf(self) -> dict:
        return self.meta["kopf"]

    @property
    def n(self) -> Optional[int]:
        return self.lage["anlage_id"]

    @property
    def ersetzen(self) -> bool:
        return self.lage["code"] in pruefen.ERSETZEN

    @property
    def leer(self) -> bool:
        return self.lage["code"] == "leer"

    @property
    def weitere(self) -> int:
        return int(self.lage.get("weitere") or 0)


def _spalten(con: sqlite3.Connection, schema: str, t: str) -> list[str]:
    return [r[1] for r in con.execute(f'PRAGMA {schema}.table_info("{t}")')]


def _q(namen) -> str:
    return ", ".join(f'"{s}"' for s in namen)


def _filter_sql(t: str, n: int) -> tuple[str, tuple]:
    """WHERE-Teil der Register-Filterart (``anlage``, ``ueber:<eltern>.<spalte>``) für die Anlage ``n`` im Ziel."""
    tab = reg.backup_register()[t]
    if tab.filterart == "anlage":
        return f'"{tab.filterspalte}" = ?', (n,)
    if tab.filterart.startswith("ueber:"):
        w, p = _filter_sql(tab.eltern, n)
        return f'"{tab.filterspalte}" IN (SELECT "id" FROM main."{tab.eltern}" WHERE {w})', p
    raise RueckspielFehler(f"{t}: Filterart {tab.filterart} ohne Regel zum Ersetzen")


def _geraete(lauf: _Lauf) -> list[int]:
    """Geräte-Nummern der Backup-Anlagen aus Ziel **und** Backup (GE-5 Regel 3) — vor dem Löschen gelesen."""
    ids = lauf.anlagen
    marken = ", ".join("?" * len(ids))
    return sorted({r[0] for r in lauf.con.execute(
        f"SELECT id FROM main.investitionen WHERE anlage_id IN ({marken}) UNION SELECT id FROM b.investitionen "
        f"WHERE anlage_id IN ({marken})", (*ids, *ids))})


def _provenance_loeschen(lauf: _Lauf, geraete: list[int]) -> int:
    ids = lauf.anlagen
    sql = (f"DELETE FROM main.data_provenance_log WHERE json_valid(row_pk_json) AND (json_extract(row_pk_json, '$.anlage_id') IN "
           f"({', '.join('?' * len(ids))}) OR json_extract(row_pk_json, '$.investition_id') IN ({', '.join('?' * len(geraete)) or 'NULL'}))")
    return lauf.con.execute(sql, (*ids, *geraete)).rowcount


def _ziel_raeumen(lauf: _Lauf) -> dict:
    """B-4: was im Ziel weicht — die Zeilen der ersetzten Anlage über die Register-Filter, die Protokolle nach B-3/M-2."""
    con, geloescht = lauf.con, {}
    geraete = _geraete(lauf)
    if lauf.ersetzen:
        register = reg.backup_register()
        reihe = sorted((t for t in register if t not in PROTOKOLLE and t != "migrations"),
                       key=lambda t: (not register[t].filterart.startswith("ueber:"), t))
        for t in reihe:                        # Kinder (``ueber:``) zuerst — ihre Eltern bestimmen den Filter
            w, p = _filter_sql(t, lauf.n)
            geloescht[t] = con.execute(f'DELETE FROM main."{t}" WHERE {w}', p).rowcount
    if lauf.weitere:
        geloescht["data_provenance_log"] = _provenance_loeschen(lauf, geraete)
    else:
        for t in PROTOKOLLE:
            geloescht[t] = con.execute(f'DELETE FROM main."{t}"').rowcount
    return {t: z for t, z in geloescht.items() if z}


def _einfuege_spalten(lauf: _Lauf, t: str) -> list[str]:
    """E-2: getragen ∩ Ziel, dazu die Spalten, deren Bühnen-Wert die Altbackup-Regel ohne DDL-Vorgabe gesetzt hat."""
    getragen = set(lauf.meta["getragen"].get(t) or ())
    extra = {r["spalte"] for r in lauf.meta["zusammenfassung"].get("altbackup") or ()
             if r["tabelle"] == t and r["regel"] in ("altbackup_vorgabe", "modell")}
    ziel = set(_spalten(lauf.con, "main", t))
    return [s for s in _spalten(lauf.con, "b", t) if s in ziel and (s in getragen or s in extra)]


def _tabellen_einfuegen(lauf: _Lauf) -> None:
    register = reg.backup_register()
    for t in sorted(register):
        if t == "migrations" or t not in lauf.meta["getragen"] or (t == "activity_log" and lauf.weitere):
            continue
        spalten = _einfuege_spalten(lauf, t)
        if t == "data_provenance_log" and lauf.weitere:
            spalten = [s for s in spalten if s != "id"]
            sql = f'INSERT INTO main."{t}" ({_q(spalten)}) SELECT {_q(spalten)} FROM b."{t}" ORDER BY "written_at", "id"'
        else:
            sql = f'INSERT INTO main."{t}" ({_q(spalten)}) SELECT {_q(spalten)} FROM b."{t}"'
        try:
            lauf.zeilen[t] = lauf.con.execute(sql).rowcount
        except sqlite3.IntegrityError as e:
            raise RueckspielFehler(f"{t}: {type(e).__name__}: {str(e)[:120]}") from e


# ─── settings (§3.2) ─────────────────────────────────────────────────────────────────────────────────────────────

def _json(v: Any) -> Any:
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return None


def _setze(lauf: _Lauf, key: str, wert: Any, updated_at: Optional[str] = None) -> None:
    lauf.con.execute("INSERT OR REPLACE INTO main.settings (key, value, updated_at) VALUES (?, ?, ?)",
                     (key, json.dumps(wert), updated_at or lauf.jetzt.strftime("%Y-%m-%d %H:%M:%S.%f")))


def _settings(con: sqlite3.Connection, schema: str) -> dict[str, tuple]:
    return {k: (v, u) for k, v, u in con.execute(f"SELECT key, value, updated_at FROM {schema}.settings")}


def _invs(con: sqlite3.Connection, schema: str, ids: list[int]) -> set[int]:
    return {r[0] for r in con.execute(f"SELECT id FROM {schema}.investitionen WHERE anlage_id IN ({', '.join('?' * len(ids))})",
                                      ids)}


def _zuletzt_mischen(z: dict, b: dict, ids: list[int], invs_z: set, invs_b: set) -> dict:
    """M-7: in ``zuletzt_publiziert`` die Schlüssel ``a<anlage>``/``i<gerät>`` der Backup-Anlagen tauschen."""
    weg = {f"a{a}" for a in ids} | {f"i{i}" for i in invs_z}
    rein = {f"a{a}" for a in ids} | {f"i{i}" for i in invs_b}
    out = {k: v for k, v in (z.get("zuletzt_publiziert") or {}).items() if k not in weg}
    out.update({k: v for k, v in (b.get("zuletzt_publiziert") or {}).items() if k in rein})
    return out


def _je_anlage(lauf: _Lauf, key: str, z: Optional[dict], b: Optional[dict], invs_z: set, invs_b: set) -> Optional[dict]:
    """Ein Eintrag mit Werten mehrerer Anlagen (O-2): Werte der Backup-Anlagen tauschen. ``None`` ⇒ nichts schreiben."""
    ids = lauf.anlagen
    if key == "wetter_altbestand_nachzug":
        out = {k: v for k, v in (z or {}).items() if k not in {str(a) for a in ids}}
        out.update({k: v for k, v in (b or {}).items() if k in {str(a) for a in ids}})
        return out if (out or z is not None) else None
    if key == "mqtt_export":
        if z is None and not lauf.leer:
            return None                        # das Ziel exportiert nicht — kein Eintrag nur für die Liste
        basis = {**(z or {}), **{k: v for k, v in (b or {}).items() if k != "zuletzt_publiziert"}} if lauf.leer else dict(z)
        return {**basis, "zuletzt_publiziert": _zuletzt_mischen(z or {}, b or {}, ids, invs_z, invs_b)}
    if key == "community_nachsende_lauf":
        if lauf.leer:
            return None if b is None else {**b, "anlagen": [a for a in b.get("anlagen") or [] if a in ids]}
        if z is None:
            return None
        rein = [a for a in (b or {}).get("anlagen") or [] if a in ids] if (b or {}).get("stand") == z.get("stand") else []
        return {**z, "anlagen": [a for a in z.get("anlagen") or [] if a not in ids] + rein}
    raise RueckspielFehler(f"settings {key}: Eintrag je Anlage ohne Regel zum Zurückspielen")


def _einstellungen(lauf: _Lauf) -> None:
    zs, bs = _settings(lauf.con, "main"), _settings(lauf.con, "b")
    ids = set(lauf.anlagen)
    for key, (wert, _u) in zs.items():                  # Einträge je Anlage der Backup-Anlagen weichen
        e = reg.einstellung(key)
        if e is not None and e.bezug == "anlage" and e.backup != "nie" and sichern._einstellung_anlage(key, e, wert) in ids:
            lauf.con.execute("DELETE FROM main.settings WHERE key = ?", (key,))
    invs_z, invs_b = lauf.invs_ziel, _invs(lauf.con, "b", lauf.anlagen)
    je_anlage = {k for k, e in reg.BACKUP_EINSTELLUNGEN.items() if e.bezug == "je_anlage"}
    for key in sorted(je_anlage):
        z = _json(zs[key][0]) if key in zs else None
        neu = _je_anlage(lauf, key, z, _json(bs[key][0]) if key in bs else None, invs_z, invs_b)
        if neu is not None and neu != z:               # unverändert ⇒ die Zeile des Ziels bleibt Zeichen für Zeichen
            _setze(lauf, key, neu, bs[key][1] if lauf.leer and key in bs else None)
    for key, (wert, upd) in sorted(bs.items()):
        e = reg.einstellung(key)
        if e is None or e.backup == "nie" or e.bezug == "je_anlage":
            continue
        if e.bezug == "anlage":
            if sichern._einstellung_anlage(key, e, wert) not in ids:
                lauf.verwaist.append(key)              # Eintrag einer gelöschten Anlage (Entscheid Master 7.12.2026)
                continue
            lauf.con.execute("INSERT OR REPLACE INTO main.settings (key, value, updated_at) VALUES (?, ?, ?)", (key, wert, upd))
        elif lauf.leer:                                # Einstellungen der Installation nur in eine leere Installation
            lauf.con.execute("INSERT OR REPLACE INTO main.settings (key, value, updated_at) VALUES (?, ?, ?)", (key, wert, upd))
    if lauf.leer:                                      # V-11
        z = _json(_settings(lauf.con, "main").get("mqtt_export", (None,))[0]) or {}
        _setze(lauf, "mqtt_export", {**z, "enabled": False})
    if lauf.leer and "einstellungen_pin" in bs:        # Entscheid Master 7.12.2026 (Z-1): neue PIN ⇒ neues Sperr-Geheimnis
        _setze(lauf, SPERR_GEHEIMNIS, {"wert": secrets.token_hex(32)})


# ─── Rest der Transaktion ────────────────────────────────────────────────────────────────────────────────────────

def _migrationen(lauf: _Lauf) -> None:
    """M-1: ohne weitere Anlagen gilt die Liste des Backups; die Namen, die ihm fehlen, laufen in diesem Start."""
    if lauf.weitere:
        return
    code = list(sichern.migrationsnamen_des_codes())
    marken = ", ".join("?" * len(code))
    lauf.con.execute(f"DELETE FROM main.migrations WHERE name IN ({marken})", code)
    lauf.con.execute(f"INSERT INTO main.migrations (name, applied_at) SELECT name, applied_at FROM b.migrations WHERE name IN ({marken})",
                     code)


def _protokoll_und_kennung(lauf: _Lauf) -> None:
    """Regel 8 (eine Zeile je Anlage) und Regel 5 von B-1a (Kennung des Auftrags in derselben Transaktion)."""
    stempel = lauf.jetzt.replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S.%f")
    erstellt = datetime.fromisoformat(lauf.kopf["erstellt"]).strftime("%d.%m.%Y %H:%M")
    for a in lauf.anlagen:
        lauf.con.execute("INSERT INTO main.activity_log (timestamp, kategorie, aktion, erfolg, details, anlage_id) "
                         "VALUES (?, 'backup_import', 'Vollbackup zurückgespielt', 1, ?, ?)",
                         (stempel, f"Stand vom {erstellt} (eedc {lauf.kopf.get('eedc_version') or '?'})", a))
    _setze(lauf, AUFTRAG_EINSTELLUNG, {"auftrag": lauf.auftrag["auftrag"], "uebernommen": lauf.jetzt.isoformat(timespec="seconds")})


def _offene_verweise(con: sqlite3.Connection) -> set:
    return {tuple(r) for r in con.execute("PRAGMA main.foreign_key_check")}


def _fremdschluessel(lauf: _Lauf, vorher: set) -> None:
    """Regel 2: kein offener Verweis, den das Zurückspielen anlegt. Verweise, die im Ziel schon vorher offen waren (eine Zeile ohne
    Ziel in einer anderen Anlage), lässt es stehen — sie sind nicht seine Folge und hielten sonst jedes Zurückspielen an."""
    offen: dict[str, int] = {}
    for t, *_ in _offene_verweise(lauf.con) - vorher:
        offen[t] = offen.get(t, 0) + 1
    if offen:
        raise RueckspielFehler(f"Fremdschlüssel offen: {dict(sorted(offen.items()))}")


def _verbinde(db_pfad: str, buehne_db: Path) -> sqlite3.Connection:
    """Eigene Verbindung auf ``eedc.db`` (URI, damit die Bühne nur lesend angehängt werden kann)."""
    con = sqlite3.connect(Path(db_pfad).resolve().as_uri(), uri=True, isolation_level=None, timeout=30)
    con.execute("PRAGMA foreign_keys = OFF")          # das Ersetzen bestimmt die Zeilen selbst; geprüft wird am Ende
    con.execute("ATTACH DATABASE ? AS b", (Path(buehne_db).resolve().as_uri() + "?mode=ro",))
    return con


def _transaktion(db_pfad: str, p: buehne.Pfade, meta: dict, lage: dict, auftrag: dict, jetzt: datetime) -> dict:
    con = _verbinde(db_pfad, p.db)
    lauf = _Lauf(con, meta, lage, auftrag, jetzt, anlagen=[a["id"] for a in meta["kopf"]["anlagen"]])
    try:
        con.execute("BEGIN IMMEDIATE")
        vorher = _offene_verweise(con)
        lauf.invs_ziel = _invs(con, "main", lauf.anlagen)
        geloescht = _ziel_raeumen(lauf)
        _tabellen_einfuegen(lauf)
        _einstellungen(lauf)
        if lauf.leer:
            con.execute(f"UPDATE main.anlagen SET community_auto_share = 0 WHERE id IN ({', '.join('?' * len(lauf.anlagen))})",
                        lauf.anlagen)
        _migrationen(lauf)
        _protokoll_und_kennung(lauf)
        _fremdschluessel(lauf, vorher)
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        con.close()
        raise
    try:                                                # nach dem Commit: der Bestand ist ersetzt, nichts darf mehr «scheitern»
        con.execute("DETACH DATABASE b")
    except sqlite3.Error:
        pass
    finally:
        con.close()
    return {"geloescht": geloescht, "eingefuegt": {t: z for t, z in lauf.zeilen.items() if z}, "verwaist": lauf.verwaist,
            "verweis_ohne_ziel": (meta.get("zusammenfassung") or {}).get("fremdschluessel_offen") or {}}


# ─── Dateien nach dem Commit (wiederholbar) ──────────────────────────────────────────────────────────────────────

def _sicherung_name(mitglied: str, anlagen: set) -> Optional[str]:
    name = mitglied[len(pruefen.SICHERUNG_PRAEFIX):] if mitglied.startswith(pruefen.SICHERUNG_PRAEFIX) else ""
    m = sichern.SICHERUNG_MUSTER.match(name)
    if not m or PurePosixPath(name).name != name or Path(name).name != name or int(m.group(1)) not in anlagen:
        return None
    return name


TEIL_PRAEFIX = ".vollbackup-teil-"


def _schreibe_ueber_teil(ziel: Path, zf: zipfile.ZipFile, mitglied: str) -> None:
    """Erst eine neue Teil-Datei (``O_CREAT|O_EXCL|O_NOFOLLOW``, kein Verweis), dann umbenennen — ein Abbruch lässt nie eine
    abgeschnittene Datei unter dem richtigen Namen stehen; ein Lesefehler löscht die Teil-Datei."""
    teil = ziel.with_name(TEIL_PRAEFIX + ziel.name)
    teil.unlink(missing_ok=True)
    fd = os.open(teil, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
    try:
        with os.fdopen(fd, "wb") as f:
            pruefen.lies_stuecke(zf, mitglied, f.write)
            f.flush()
            os.fsync(f.fileno())
        os.replace(teil, ziel)
    except BaseException:
        teil.unlink(missing_ok=True)
        raise


def _gleich(pfad: Path, soll: Optional[dict]) -> bool:
    """Liegt unter dem Namen schon eine gewöhnliche Datei mit Länge und SHA-256 des Backups?"""
    if soll is None or pfad.is_symlink() or not pfad.is_file() or pfad.stat().st_size != soll.get("bytes"):
        return False
    h = hashlib.sha256()
    with pfad.open("rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest() == soll.get("sha256")


def sicherungen_schreiben(daten_verz: Path, p: buehne.Pfade, meta: dict) -> dict:
    """Regel 7 / §3.3: die Sicherungen der Sensor-Übernahme aus der Datei in ``<daten>/sicherung-sensoruebernahme/``. Liegt eine
    Datei gleichen Namens mit gleichem Inhalt schon dort, bleibt sie («vorhanden»); weicht sie ab (etwa abgeschnitten nach einem
    Abbruch, Nachmessung S3 Nr. 2), wird sie über eine Teil-Datei neu geschrieben."""
    anlagen = {a["id"] for a in meta["kopf"]["anlagen"]}
    out = {"geschrieben": [], "vorhanden": [], "uebersprungen": [], "fehler": []}
    mitglieder = (meta.get("zusammenfassung") or {}).get("sicherungen") or []
    if not mitglieder:
        return out
    ordner = sichern.sicherungs_ordner(Path(daten_verz))
    if ordner.is_symlink() or (ordner.exists() and not ordner.is_dir()):
        out["uebersprungen"] = [{"name": m, "grund": "ordner"} for m in mitglieder]
        return out
    ordner.mkdir(parents=True, exist_ok=True)
    dateien = meta["kopf"].get("dateien") or {}
    with zipfile.ZipFile(p.datei) as zf:
        for m in mitglieder:
            name = _sicherung_name(m, anlagen)
            if name is None:
                out["uebersprungen"].append({"name": m, "grund": "name"})
            elif _gleich(ordner / name, dateien.get(m)):
                out["vorhanden"].append(name)
            else:
                try:
                    _schreibe_ueber_teil(ordner / name, zf, m)
                    out["geschrieben"].append(name)
                except (OSError, pruefen.Abgelehnt) as e:
                    out["fehler"].append({"name": name, "grund": type(e).__name__})
    return out


# ─── Ablauf ──────────────────────────────────────────────────────────────────────────────────────────────────────

def uebernehmen(db_pfad: str, daten_verz: Path, auftrag: dict, jetzt: datetime, *, ziel_zeitzone: Optional[dict] = None) -> dict:
    """Die ganze Übernahme eines gültigen Auftrags (im Thread). Antwort = Teil des Ergebnisses; ``RueckspielAbgelehnt`` ohne
    Schreiben, jeder andere Fehler nach dem Rollback (die Installation behält ihren Stand)."""
    from backend.core.laufzeit import zeitzone

    from backend.services.vollbackup import sicherheit

    t0 = time.monotonic()
    p = buehne.pfade(Path(daten_verz), auftrag["buehne"])
    meta = buehne.lies_meta(p.db)
    out: dict[str, Any] = {"anlagen": [a["id"] for a in meta["kopf"]["anlagen"]], "erstellt": meta["kopf"].get("erstellt")}
    if bereits_uebernommen(db_pfad, auftrag["auftrag"]):
        out["schon_uebernommen"] = True
    else:
        lage = pruefe_gegen_ziel(db_pfad, p, meta, auftrag, ziel_zeitzone if ziel_zeitzone is not None else zeitzone())
        pruefe_platz(Path(daten_verz), p)
        if lage["code"] in pruefen.ERSETZEN:
            out["sicherheits_backup"] = sicherheit.sichere(db_pfad, Path(daten_verz), lage["anlage_id"], jetzt)
        out.update(lage=lage["code"], anlage_id=lage["anlage_id"], **_transaktion(db_pfad, p, meta, lage, auftrag, jetzt))
    # S6 K1 (Nachmessung N6-2): alles nach dem Commit steht unter Schutz — ein Fehler dort macht aus «übernommen» nie «gescheitert».
    try:
        out.update(nach_dem_commit(db_pfad, Path(daten_verz), p, meta))
    except Exception as e:  # noqa: BLE001 — der Stand ist geschrieben; der Schritt ist wiederholbar (Auftrag und Bühne bleiben)
        logger.warning("Vollbackup: Schritt nach dem Zurückspielen gescheitert (%s)", type(e).__name__, exc_info=True)
        out["unvollstaendig"] = [{"code": "nach_dem_commit", "technisch": type(e).__name__, "text": SATZ_NACH_DEM_COMMIT}]
    out["nachfuellen"] = nachfuellen_sicher(db_pfad, meta["kopf"], jetzt)
    out["dauer_s"] = round(time.monotonic() - t0, 2)
    return out


#: Ein unerwarteter Fehler in den wiederholbaren Schritten nach dem Commit (Checkpoint, Sicherungen der Sensor-Übernahme).
SATZ_NACH_DEM_COMMIT = ("Ein Schritt nach dem Zurückspielen ist nicht gelungen (Aufräumen der Datenbank-Datei bzw. Sicherungen der "
                        "Sensor-Übernahme) — eedc holt ihn beim nächsten Start nach.")


def nachfuellen_sicher(db_pfad: str, kopf: dict, jetzt: datetime) -> list[dict]:
    """Das Angebot «Lücken aus HA-LTS nachfüllen» nach dem Commit — jeder Fehler (Importe, Ziel, Link, Text) ergibt eine leere Liste
    und eine Protokollzeile; am Ergebnis «übernommen» ändert er nichts (S6 K1)."""
    try:
        return nachfuellen_angebot(db_pfad, kopf, jetzt)
    except Exception as e:  # noqa: BLE001 — nur ein Angebot; der Stand ist geschrieben
        logger.warning("Vollbackup: Angebot «Lücken nachfüllen» nicht gebildet (%s)", type(e).__name__, exc_info=True)
        return []


def nachfuellen_angebot(db_pfad: str, kopf: dict, jetzt: datetime) -> list[dict]:
    """G-7 (Bauplan S6, Nachtrag S3 9c): je zurückgespielter Anlage mit Feldern aus Home Assistant (Spiegel-Quelle) das Angebot
    «Lücken aus HA-LTS nachfüllen» für die Tage ab dem Tag des Backups bis gestern — nur ein Sprung in die Werkbank mit
    vorbelegtem Zeitraum, eedc füllt nichts von selbst. Ein Fehler hier ändert am Zurückspielen nichts (leere Liste).
    K4 (Z-B1, 9.12.2026): dazu ``tag``/``tag_link``/``tag_knopf`` — der zweite Sprung «Tag neu aggregieren» für den Tag des
    Backups (das Vollbackup trägt ihn nur bis zum Sichern, das Nachfüllen lässt vorhandene Tage aus)."""
    from backend.services.daten_checker.kategorien import link_aus_ziel
    from backend.services.daten_checker.ziele import ziel_werkbank

    try:
        von = datetime.fromisoformat(kopf["erstellt"]).date()
        bis = (jetzt.date() if isinstance(jetzt, datetime) else jetzt) - timedelta(days=1)
        if von > bis:
            return []
        ids = [a["id"] for a in kopf["anlagen"]]
        con = sqlite3.connect(Path(db_pfad).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            mit_ha = {r[0]: r[1] for r in con.execute(
                f"SELECT DISTINCT a.id, a.anlagenname FROM kanal k JOIN kanal_quelle q ON q.kanal_id = k.id JOIN anlagen a "
                f"ON a.id = k.anlage_id WHERE q.familie = 'spiegel' AND q.verworfen_ts IS NULL AND k.anlage_id IN "
                f"({', '.join('?' * len(ids))})", ids)}
        finally:
            con.close()
    except (KeyError, TypeError, ValueError, sqlite3.Error):
        return []
    out = []
    for i in ids:
        if i not in mit_ha:
            continue
        ziel = ziel_werkbank(operation="vollbackfill", von=von.isoformat(), bis=bis.isoformat())
        tag_ziel = ziel_werkbank(operation="reaggregate_day", datum=von.isoformat())
        out.append({"anlage_id": i, "von": von.isoformat(), "bis": bis.isoformat(), "link": link_aus_ziel(ziel),
                    "knopf": KNOPF_NACHFUELLEN, "tag": von.isoformat(), "tag_link": link_aus_ziel(tag_ziel), "tag_knopf": KNOPF_TAG,
                    "text": f"{mit_ha[i]}: die Tageswerte seit dem Vollbackup holst du aus Home Assistant — «{KNOPF_NACHFUELLEN}» "
                            f"öffnet die Energieprofil-Pflege mit dem Zeitraum {von.strftime('%d.%m.%Y')} bis "
                            f"{bis.strftime('%d.%m.%Y')}. {SATZ_TAG_DES_BACKUPS.format(tag=von.strftime('%d.%m.%Y'))}"})
    return out


#: Knopf der Werkbank-Operation «vollbackfill» (``frontend/src/api/repair.ts``, ``services/repair_protokoll.py``).
KNOPF_NACHFUELLEN = "Lücken aus HA-LTS nachfüllen"
#: Knopf der Werkbank-Operation «reaggregate_day» (``frontend/src/api/repair.ts``, ``services/repair_protokoll.py``).
KNOPF_TAG = "Tag neu aggregieren"
#: K4 Z-B1 (Messung 9.12.2026, Kopie mit Spiegel-Quellen, Schnitt mittags an Tag T, Rückspiel an T+3): der Tag des Backups steht
#: im Vollbackup angefangen (13 von 24 Stunden, Spitze PV 2,13 statt 4,68 kW); das Nachfüllen lässt vorhandene Tage aus
#: («1 Tag schon vorhanden»), «Tag neu aggregieren» (``reaggregate_day``) macht ihn vollständig (24 Stunden, 4,68 kW) — vor oder
#: nach dem Nachfüllen mit demselben Ergebnis (Sichten beider Reihenfolgen: 14 Abrufe, 0 Abweichungen).
SATZ_TAG_DES_BACKUPS = ("Den Tag des Vollbackups ({tag}) trägt das Vollbackup nur bis zum Sichern, und das Nachfüllen lässt "
                        "vorhandene Tage aus — «Tag neu aggregieren» öffnet die Energieprofil-Pflege für diesen Tag; die "
                        "Reihenfolge der beiden Läufe ist gleichgültig.")


def checkpoint(db_pfad: str) -> Optional[dict]:
    """``wal_checkpoint(TRUNCATE)`` nach dem Commit; ein Fehler ⇒ der Eintrag für ``unvollstaendig`` (sonst ``None``)."""
    try:
        con = sqlite3.connect(Path(db_pfad).resolve().as_uri(), uri=True, timeout=30)
        try:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            con.close()
    except sqlite3.Error as e:
        return {"code": "checkpoint", "technisch": type(e).__name__,
                "text": "Die Datenbank-Datei ist noch nicht aufgeräumt (eine Zwischendatei bleibt groß) — eedc holt das beim "
                        "nächsten Start nach."}
    return None


def nach_dem_commit(db_pfad: str, daten_verz: Path, p: buehne.Pfade, meta: dict) -> dict:
    """Die wiederholbaren Schritte nach dem Commit (Nachmessung S3 Nr. 1): Checkpoint und Sicherungs-ZIPs. Sie heben das
    Zurückspielen nie auf — ein Fehler steht in ``unvollstaendig`` (Code und Satz), und der nächste Start holt ihn nach,
    solange Auftrag und Bühne da sind."""
    out: dict[str, Any] = {"unvollstaendig": [x for x in [checkpoint(db_pfad)] if x]}
    try:
        out["sicherungen"] = sicherungen_schreiben(daten_verz, p, meta)
    except (OSError, zipfile.BadZipFile) as e:
        out["sicherungen"] = {"geschrieben": [], "vorhanden": [], "uebersprungen": [], "fehler": [{"name": "*", "grund": type(e).__name__}]}
    fehler = out["sicherungen"]["fehler"]
    if fehler:
        n = len(fehler)
        out["unvollstaendig"].append({"code": "sicherungen", "technisch": fehler,
                                      "text": f"{pruefen.anzahl(n, 'Sicherung', 'Sicherungen')} der Sensor-Übernahme "
                                              f"{'konnte' if n == 1 else 'konnten'} nicht geschrieben werden — eedc versucht es beim "
                                              f"nächsten Start erneut."})
    return out
