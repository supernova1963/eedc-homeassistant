"""Vollbackup S2 — die Vorschau einer Bühne gegen diese Installation (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §5 S2; B-3, B-4,
B-7, V-11, G-1, G-6, GF-5; Nachtrag 6.12.2026 §5, §11, §12). **Schreibt nichts** — weder in ``eedc.db`` (nur ``mode=ro``) noch
in die Bühne (nur lesende Sitzungen) noch in Home Assistant (nur Leser).

**Zugangswerte kommen nie in eine Antwort, und die des Ziels nie nach Python** (Nacharbeit Nr. 1; seit 7.12.2026 trägt das Backup
sie): ``investitionen.parameter`` und ``anlagen.sensor_mapping`` liest die Vorschau als ``json_remove(…)`` ohne die Zugangs-Pfade
des Registers; ``connector_config`` nur in seinen nicht geheimen Teilen (``connector_id``, ``host``, ``username``, ``field_inv_map``,
je Cloud-Quelle Anbieter und Ziel); ``settings``-Werte nur der Einträge je Anlage; ob ein Passwort, ein Cloud-Zugang, ein
Solcast-Schlüssel, eine Adresse der Hersteller-Oberfläche, die Verbindung zu Home Assistant oder eine PIN gesetzt ist, rechnet SQL
aus (``…_gesetzt``) — nach Python kommt nur ja/nein.

Jeder Text, den der Anwender sieht, steht als Feld ``text`` der Antwort (der Client formuliert nichts), technische Angaben (Tabellen,
Schlüssel, Sensoren) im Feld ``technisch``:

* **Lage, Nummern, Migrationsstand, Zeitzone** über ``pruefen.py``; jede Ablehnung in ``ablehnungen``, ``moeglich`` = keine.
* **G-1** je Anlage: der lesende Abgleich ``diagnose_paket/ha_abgleich.py`` über die Sitzungen der Bühne — ``gleich`` · ``unbekannt``
  (HA kennt den **heutigen** Sensor eines Felds nicht) · ``neu_ab`` (HA kennt ihn, führt die gesicherten Stunden aber nicht) ·
  ``abweichend`` · ``frueher_unbekannt`` (nur eine **frühere** Quelle eines Felds — das Feld selbst ist nicht betroffen) ·
  ``nicht_pruefbar`` ohne Verbindung (GF-5: Hinweis, fortfahren möglich).
* **G-6 je Feld** (Kanal ``basis:…``/``inv:…``, Quelle = jüngste nicht verworfene ``kanal_quelle``): Home Assistant «holt eedc nach» ·
  MQTT «bleibt leer; die Menge kommt nur bei Gesamtzählern gebündelt nach» (MA-8) · Geräte-Connector · Cloud-Import. **Nachfrage-Pflicht**,
  wenn mindestens ein Feld MQTT oder den Geräte-Connector als Quelle hat und das Backup älter als 24 Stunden ist.
* **Monate seit dem Backup ohne Monatszeile**; bei «ersetzen» die **drei Listen** (Geräte nur im Ziel mit Zeilenzahl, Felder mit
  anderer Zuordnung, Monate und Tage nach dem Backup), dazu ein Satz, was sonst auf den Stand des Backups zurückgeht, mit zwei Zahlen
  (Monate mit anderen Werten, Infothek-Einträge nur hier; Nacharbeit Nr. 9); **Zugänge**: welche aus dem Vollbackup kommen und welche
  dieser Installation bleiben (Entscheid Gernot 7.12.2026); Einträge mit **Verweis ohne Ziel**, die nicht zurückkommen; **Zwilling** (V-11); **offene
  Korrektur-Läufe**; Einträge und Sicherungen **gelöschter Anlagen**.

Schwesterdateien: ``pruefen.py``, ``buehne.py``.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import json
import sqlite3
import textwrap
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional

from backend.services.diagnose_paket import register as reg
from backend.services.vollbackup import buehne, pruefen, sichern
from backend.services.vollbackup.pruefen import anzahl

MONATE = ("", "Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
          "Dezember")
NACHFRAGE_AB_S = 24 * 3600
#: Lücke, ab der «HA führt nichts danach» ein Befund ist (die laufende Stunde ist noch nicht in der Statistik).
_LUECKE_S = 2 * 3600
WEG_DATENQUELLEN = "Einstellungen → Datenquellen"
WEG_MONAT = "Einstellungen → Daten → Monatsdaten, «Monat einfügen»"
WEG_VERBINDUNG = "Einstellungen → Integration → HA-Verbindung"
#: Zugangs-Ort (wie in der Oberfläche); ``None`` = kein Wert des Anwenders (eedc erzeugt ihn).
ZUGANG_NAMEN = {
    "anlagen.connector_config.password": "Passwort des Geräte-Connectors",
    "anlagen.connector_config.cloud_import[].credentials": "Zugangsdaten des Cloud-Imports",
    "anlagen.connector_config.cloud_import.credentials": "Zugangsdaten des Cloud-Imports",
    "anlagen.sensor_mapping.solcast_config.api_key": "Solcast-Schlüssel",
    "investitionen.parameter.oberflaeche_url": "Adresse der Hersteller-Oberfläche",
    "settings.mqtt_inbound.password": "Passwort des MQTT-Brokers",
    "settings.ha_remote": "Verbindung zu Home Assistant (Adresse und Token)",
    "settings.einstellungen_pin": "PIN der Einstellungs-Sperre",
    "settings.sperre_secret": None,
}
ZUGANG_SONST = "weitere Zugangsdaten"
#: Sicherheits-Backup vor dem Ersetzen einer Anlage (GF-2) — derselbe Satz vor einem Teil (``teile.py``); S6: Feld der Vorschau.
SATZ_SICHERUNG_ANLAGE = "Vorher sichert eedc den heutigen Stand der Anlage (die letzten drei Sicherungen bleiben)."
SATZ_ERSETZEN = ("Alles, was seit dem Vollbackup an dieser Anlage geändert wurde — Stammdaten, Monatswerte, Infothek, Protokoll, "
                 "gelernte Korrekturfaktoren —, geht auf den Stand des Vollbackups zurück.")


# ─── Hilfen ──────────────────────────────────────────────────────────────────────────────────────────────────────

def _json(v: Any) -> Any:
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return None


def _zeit(ts: Optional[float]) -> Optional[str]:
    return None if ts is None else datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M")


def _tag(iso: Any) -> str:
    try:
        return datetime.fromisoformat(str(iso)).strftime("%d.%m.%Y")
    except ValueError:
        return str(iso)


def _monat(j: int, m: int) -> str:
    return f"{MONATE[m]} {j}"


def alter_text(alter_s: float, erstellt: datetime) -> str:
    """Das Alter des Backups (Nacharbeit S3 Nr. 9a): liegt ``erstellt`` nach der Uhr dieser Installation, sagt der Text das und rechnet
    nicht; unter einer Stunde «weniger als eine Stunde alt»."""
    wann = erstellt.strftime('%d.%m.%Y um %H:%M')
    if alter_s < 0:
        return (f"Das Vollbackup trägt eine spätere Zeit als die Uhr dieser Installation (erstellt am {wann}) — die Uhr der "
                f"gesicherten Installation ging vor, oder die Uhr dieser Installation geht nach.")
    if alter_s < 3600:
        return f"Das Vollbackup ist weniger als eine Stunde alt (erstellt am {wann})."
    return f"Das Vollbackup ist {_dauer(alter_s)} alt (erstellt am {wann})."


def _dauer(sekunden: float) -> str:
    stunden = int(sekunden // 3600)
    return anzahl(stunden, "Stunde", "Stunden") if stunden < 48 else anzahl(stunden // 24, "Tag", "Tage")


def _ro(pfad: Path) -> sqlite3.Connection:
    return sqlite3.connect(Path(pfad).resolve().as_uri() + "?mode=ro", uri=True, check_same_thread=False)


def _spalte(con: sqlite3.Connection, sql: str, params: tuple = ()) -> Any:
    r = con.execute(sql, params).fetchone()
    return r[0] if r else None


def _ohne_zugang_sql(t: str, s: str) -> str:
    """SQL-Ausdruck: die JSON-Spalte ohne die Zugangs-Pfade des Registers (in SQL — der Wert kommt nie nach Python)."""
    pfade = sorted(p for p in reg.backup_register()[t].spalten[s].zugang_pfade if "[]" not in p)
    if not pfade:
        return f'"{s}"'
    pfad_sql = ", ".join("'$." + p + "'" for p in pfade)
    return f'CASE WHEN json_valid("{s}") THEN json_remove("{s}", {pfad_sql}) END'


def _invs(con: sqlite3.Connection, anlage_id: int) -> dict[int, SimpleNamespace]:
    """Geräte der Anlage mit ``parameter`` ohne Zugangs-Pfade (Adresse der Hersteller-Oberfläche bleibt in SQL)."""
    return {i: SimpleNamespace(id=i, bezeichnung=b, typ=t, parameter=_json(p) or {}) for i, b, t, p in con.execute(
        f"SELECT id, bezeichnung, typ, {_ohne_zugang_sql('investitionen', 'parameter')} FROM investitionen WHERE anlage_id = ?",
        (anlage_id,))}


def _sensor_mapping(con: sqlite3.Connection, anlage_id: int) -> dict:
    wert = _json(_spalte(con, f"SELECT {_ohne_zugang_sql('anlagen', 'sensor_mapping')} FROM anlagen WHERE id = ?", (anlage_id,)))
    return wert if isinstance(wert, dict) else {}


def _label(key: str, invs: dict) -> str:
    from backend.services.verwerfen_vor_quellbeginn import feld_label

    try:
        return feld_label(key, invs)
    except (ValueError, IndexError):
        return "ein Feld"


def _connector(con: sqlite3.Connection, anlage_id: int) -> dict:
    """``connector_config`` nur in den nicht geheimen Teilen; ob Passwort bzw. Cloud-Zugang gesetzt sind, rechnet SQL."""
    from backend.services.cloud_import.quellen import lade_quellen

    c = "(SELECT connector_config FROM anlagen WHERE id = :a)"
    kopf = con.execute(f"SELECT json_extract({c}, '$.connector_id'), json_extract({c}, '$.host'), json_extract({c}, '$.username'), "
                       f"COALESCE(json_extract({c}, '$.password'), '') NOT IN ('', 'null'), json_type({c}, '$.cloud_import') "
                       f"WHERE json_valid({c})", {"a": anlage_id}).fetchone()
    if kopf is None:
        return {}
    out = {"connector_id": kopf[0], "host": kopf[1], "username": kopf[2], "password_gesetzt": bool(kopf[3]),
           "field_inv_map": [r[0] for r in con.execute(f"SELECT key FROM json_each({c}, '$.field_inv_map')", {"a": anlage_id})]}
    von = {"array": f"json_each({c}, '$.cloud_import')",
           "object": f"(SELECT json_extract({c}, '$.cloud_import') AS value)"}.get(kopf[4])
    quellen = [] if von is None else [
        {"provider_id": p, "ziel_investition_id": z, "bezeichnung": b, "credentials": {"gesetzt": True} if g else {}}
        for p, z, b, g in con.execute(
            f"SELECT json_extract(value, '$.provider_id'), json_extract(value, '$.ziel_investition_id'), json_extract(value, "
            f"'$.bezeichnung'), COALESCE(json_extract(value, '$.credentials'), '{{}}') NOT IN ('{{}}', 'null', '') FROM {von}",
            {"a": anlage_id})]
    out["cloud_quellen"] = lade_quellen({"cloud_import": quellen})
    return out


# ─── Ziel und Bühne lesen (im Thread) ────────────────────────────────────────────────────────────────────────────

def _ziel_anlagen(z: sqlite3.Connection) -> list[dict]:
    return [{"id": i, "name": n, "created_at": c} for i, n, c in z.execute(
        "SELECT id, anlagenname, created_at FROM anlagen ORDER BY id")]


def _felder_zuordnung(sm: dict) -> dict[str, str]:
    """Energie-Felder mit Sensor aus ``sensor_mapping`` (``basis.<f>`` bzw. ``investitionen.<id>.felder.<f>``)."""
    out = {}
    for f, v in (sm.get("basis") or {}).items():
        if isinstance(v, dict) and v.get("sensor_id"):
            out[f"basis:{f}"] = v["sensor_id"]
    for inv, fs in (sm.get("investitionen") or {}).items():
        for f, v in (((fs or {}).get("felder") if isinstance(fs, dict) else None) or {}).items():
            if isinstance(v, dict) and v.get("sensor_id"):
                out[f"inv:{inv}:{f}"] = v["sensor_id"]
    return out


def _zuordnung_text(lab: str, a: Optional[str], h: Optional[str]) -> str:
    if a is None:
        return f"{lab}: heute «{h}», im Vollbackup ohne Sensor — nach dem Zurückspielen liest eedc diesen Sensor nicht mehr."
    if h is None:
        return f"{lab}: im Vollbackup «{a}», heute ohne Sensor — der seither entfernte Sensor käme zurück."
    return f"{lab}: im Vollbackup «{a}», heute «{h}» — nach dem Zurückspielen gilt wieder «{a}»."


def _zuordnung_anders(z: sqlite3.Connection, b: sqlite3.Connection, n: int) -> list[dict]:
    alt, neu = _felder_zuordnung(_sensor_mapping(b, n)), _felder_zuordnung(_sensor_mapping(z, n))
    invs = {**_invs(z, n), **_invs(b, n)}
    out = []
    for key in sorted(set(alt) | set(neu)):
        a, h = alt.get(key), neu.get(key)
        if a != h:
            lab = _label(key, invs)
            out.append({"key": key, "label": lab, "backup": a, "ziel": h, "text": _zuordnung_text(lab, a, h)})
    return out


#: Tabellen, deren Schlüssel-Spalte die Geräte-Nummer im Text trägt (``inv:<n>:…``).
_SCHLUESSEL_SPALTEN = {"kanal": "key", "sensor_snapshots": "sensor_key"}
#: Tabellen, deren Zeilen an einem Kanal hängen.
_KANAL_TABELLEN = ("kanal_statistik", "kanal_quelle", "kanal_nachfuellung")


def _zeilen_des_geraets(z: sqlite3.Connection, inv_id: int, anlage_id: int) -> dict[str, int]:
    """Zeilen im Ziel, die an einem Gerät hängen (Fremdschlüssel ``investition_id``, Schlüssel ``inv:<n>:``, Kanal-Zeilen)."""
    from backend.services.diagnose_paket import auszug

    db = auszug._pragma(z)
    out: dict[str, int] = {}
    for t in sorted(reg.backup_register()):
        if "investition_id" in db.get(t, []):
            out[t] = _spalte(z, f'SELECT COUNT(*) FROM "{t}" WHERE "investition_id" = ?', (inv_id,))
    muster = f"%inv:{inv_id}:%"
    for t, s in _SCHLUESSEL_SPALTEN.items():
        if s in db.get(t, []):
            out[t] = _spalte(z, f'SELECT COUNT(*) FROM "{t}" WHERE "anlage_id" = ? AND "{s}" LIKE ?', (anlage_id, muster))
    for t in _KANAL_TABELLEN:
        if "kanal_id" in db.get(t, []):
            out[t] = _spalte(z, f'SELECT COUNT(*) FROM "{t}" WHERE "kanal_id" IN (SELECT "id" FROM "kanal" WHERE "anlage_id" = ? '
                                f'AND "key" LIKE ?)', (anlage_id, muster))
    return {t: n for t, n in out.items() if n}


def _geraete_nur_im_ziel(z: sqlite3.Connection, b: sqlite3.Connection, n: int) -> list[dict]:
    im_backup = {r[0] for r in b.execute("SELECT id FROM investitionen WHERE anlage_id = ?", (n,))}
    out = []
    for i, bez, typ in z.execute("SELECT id, bezeichnung, typ FROM investitionen WHERE anlage_id = ?", (n,)).fetchall():
        if i in im_backup:
            continue
        zeilen = _zeilen_des_geraets(z, i, n)
        summe = sum(zeilen.values())
        out.append({"id": i, "bezeichnung": bez, "typ": typ, "zeilen_summe": summe, "technisch": {"zeilen": zeilen},
                    "text": f"Das Gerät «{bez}» gibt es nur in dieser Installation, nicht im Vollbackup — mit dem Zurückspielen "
                            f"gehen das Gerät und {anzahl(summe, 'gespeicherter Wert', 'gespeicherte Werte')} verloren."})
    return out


#: Spalten ohne gespeicherten Monatswert: Nummer, Zeitstempel und Herkunftsangaben der Zeile.
_OHNE_WERT = frozenset({"id", "created_at", "updated_at", "source_provenance", "source_hash"})


@lru_cache(maxsize=1)
def abgeleitete_monatsfelder() -> frozenset:
    """Die Felder der Monatszeile, die eedc aus den Tagen bildet — die Schlüssel von ``rollup_values`` in
    ``energie_profil/rollup.py::rollup_month`` (aus dem Quelltext gelesen, eine Stelle)."""
    from backend.services.energie_profil import rollup

    baum = ast.parse(textwrap.dedent(inspect.getsource(rollup.rollup_month)))
    for n in ast.walk(baum):
        ziel = n.target if isinstance(n, ast.AnnAssign) else (n.targets[0] if isinstance(n, ast.Assign) else None)
        if getattr(ziel, "id", None) == "rollup_values" and isinstance(n.value, ast.Dict):
            return frozenset(k.value for k in n.value.keys)
    raise RuntimeError("rollup_month: rollup_values nicht gefunden")


def _zeilen_je_monat(con: sqlite3.Connection, t: str, spalten: list[str], wo: str, n: int, schluessel: tuple) -> dict:
    sql = f'SELECT {", ".join(chr(34) + s + chr(34) for s in spalten)} FROM "{t}" WHERE {wo}'
    idx = [spalten.index(k) for k in schluessel]
    return {tuple(r[i] for i in idx): r for r in con.execute(sql, (n,))}


def _ohne_split(zeile: tuple, i_vd: Optional[int]) -> tuple:
    """``verbrauch_daten`` ohne den Strom je Betriebsart (``core/betriebsmodus.MODUS_SPLIT_FELDER``, aus den Tagen gebildet)."""
    from backend.core.betriebsmodus import MODUS_SPLIT_FELDER

    if i_vd is None or not isinstance(zeile[i_vd], str):
        return zeile
    vd = _json(zeile[i_vd])
    if not isinstance(vd, dict):
        return zeile
    return (*zeile[:i_vd], json.dumps({k: v for k, v in vd.items() if k not in MODUS_SPLIT_FELDER}, sort_keys=True), *zeile[i_vd + 1:])


def _monate_anders(z: sqlite3.Connection, b: sqlite3.Connection, n: int) -> dict:
    """Monate, die Ziel und Backup tragen und deren **gespeicherte** Monatswerte sich unterscheiden (Nacharbeit S3 Nr. 9b): ohne
    Nummer, Zeitstempel, Herkunftsangaben und ohne die Felder, die eedc aus den Tagen bildet; Geräte-Monatswerte mit ihren Werten
    (ohne Strom je Betriebsart). Antwort: ``{monate, monatszeile, geraete}``."""
    from backend.services.diagnose_paket import auszug

    pz, pb = auszug._pragma(z), auszug._pragma(b)
    ohne = _OHNE_WERT | abgeleitete_monatsfelder()
    sp = [s for s in pz.get("monatsdaten", []) if s in pb.get("monatsdaten", []) and s not in ohne]
    mz = _zeilen_je_monat(z, "monatsdaten", sp, "anlage_id = ?", n, ("jahr", "monat"))
    mb = _zeilen_je_monat(b, "monatsdaten", sp, "anlage_id = ?", n, ("jahr", "monat"))
    monatszeile = {k for k in mz.keys() & mb.keys() if mz[k] != mb[k]}
    si = [s for s in pz.get("investition_monatsdaten", []) if s in pb.get("investition_monatsdaten", []) and s not in _OHNE_WERT]
    wo = "investition_id IN (SELECT id FROM investitionen WHERE anlage_id = ?)"
    i_vd = si.index("verbrauch_daten") if "verbrauch_daten" in si else None
    gz = _zeilen_je_monat(z, "investition_monatsdaten", si, wo, n, ("investition_id", "jahr", "monat"))
    gb = _zeilen_je_monat(b, "investition_monatsdaten", si, wo, n, ("investition_id", "jahr", "monat"))
    geraete = {k[1:] for k in gz.keys() & gb.keys() if _ohne_split(gz[k], i_vd) != _ohne_split(gb[k], i_vd)}
    return {"monate": len(monatszeile | geraete), "monatszeile": len(monatszeile), "geraete": len(geraete)}


def _nach_dem_backup(z: sqlite3.Connection, b: sqlite3.Connection, n: int) -> dict:
    """Monate und Tage dieser Installation, die das Backup nicht trägt, und was sonst auf den Stand des Backups zurückgeht."""
    im_backup = set(b.execute("SELECT jahr, monat FROM monatsdaten WHERE anlage_id = ?", (n,)).fetchall())
    monate = [{"jahr": j, "monat": m, "text": f"{_monat(j, m)}: der Monatsabschluss dieser Installation geht verloren."}
              for j, m in z.execute("SELECT jahr, monat FROM monatsdaten WHERE anlage_id = ? ORDER BY jahr, monat", (n,))
              if (j, m) not in im_backup]
    letzter = _spalte(b, "SELECT MAX(datum) FROM tages_zusammenfassung WHERE anlage_id = ?", (n,))
    von, bis, zahl = z.execute("SELECT MIN(datum), MAX(datum), COUNT(*) FROM tages_zusammenfassung WHERE anlage_id = ? "
                               "AND (? IS NULL OR datum > ?)", (n, letzter, letzter)).fetchone()
    tage = {"zahl": zahl, "von": von, "bis": bis, "text": None}
    if zahl:
        tage["text"] = (f"Die Tageswerte dieser Installation vom {_tag(von)} bis {_tag(bis)} ({anzahl(zahl, 'Tag', 'Tage')}) stehen "
                        f"nicht im Vollbackup und gehen mit dem Zurückspielen verloren; was die Quellen für diese Zeit nachliefern, "
                        f"nennt die Vorschau je Feld.")
    vergleich = _monate_anders(z, b, n)
    anders = vergleich["monate"]
    # S6 (U-3): ein Eintrag ist derselbe bei gleicher Nummer UND gleichem Anlegedatum (B-7) — ein nach dem Backup angelegter Eintrag,
    # der die Nummer eines gelöschten wieder bekam, gibt es nur hier (vorher nach der Nummer allein gezählt: 0 statt 1).
    sql = "SELECT id, created_at FROM infothek_eintraege WHERE anlage_id = ?"
    infothek = len(set(z.execute(sql, (n,)).fetchall()) - set(b.execute(sql, (n,)).fetchall()))
    zahlen = [f"In {anzahl(anders, 'Monat', 'Monaten')}, die beide tragen, unterscheiden sich gespeicherte Monatswerte."] if anders else []
    if infothek:
        zahlen.append(f"{anzahl(infothek, 'Infothek-Eintrag', 'Infothek-Einträge')} gibt es nur in dieser Installation.")
    sonst = {"monate_anders": anders, "infothek_nur_hier": infothek, "technisch": {"monate_anders": vergleich},
             "text": " ".join([SATZ_ERSETZEN, *zahlen])}
    return {"monate": monate, "tage": tage, "sonst": sonst}


def _gesetzt(z: sqlite3.Connection, key: str, pfad: Optional[str] = None) -> bool:
    """Ob ein ``settings``-Wert (bzw. sein JSON-Pfad) gesetzt ist — in SQL, nur ja/nein nach Python."""
    if pfad:
        sql = ("SELECT COALESCE(json_extract(value, ?), '') NOT IN ('', 'null') FROM settings WHERE key = ? AND json_valid(value)")
        return bool(_spalte(z, sql, (pfad, key)))
    return bool(_spalte(z, "SELECT value IS NOT NULL AND trim(value) NOT IN ('', 'null', '{}', '\"\"') FROM settings WHERE key = ?",
                        (key,)))


def _zugang_orte(con: sqlite3.Connection, n: int) -> list[dict]:
    """Die Zugangs-Orte der Anlage ``n``, die in ``con`` gesetzt sind — nur Namen und ja/nein, gerechnet in SQL."""
    cc = _connector(con, n)
    out = []
    if cc.get("password_gesetzt"):
        out.append({"ort": "anlagen.connector_config.password", "anlage_id": n})
    out += [{"ort": "anlagen.connector_config.cloud_import[].credentials", "anlage_id": n, "quelle": q["schluessel"]}
            for q in cc.get("cloud_quellen", []) if q["credentials"]]
    if _spalte(con, "SELECT COALESCE(json_extract(sensor_mapping, '$.solcast_config.api_key'), '') NOT IN ('', 'null') FROM anlagen "
                    "WHERE id = ? AND json_valid(sensor_mapping)", (n,)):
        out.append({"ort": "anlagen.sensor_mapping.solcast_config.api_key", "anlage_id": n})
    out += [{"ort": "investitionen.parameter.oberflaeche_url", "anlage_id": n, "geraet": i} for (i,) in con.execute(
        "SELECT id FROM investitionen WHERE anlage_id = ? AND json_valid(parameter) AND "
        "COALESCE(json_extract(parameter, '$.oberflaeche_url'), '') != ''", (n,))]
    if cc.get("connector_id") and cc.get("host") and not cc.get("password_gesetzt"):
        out.append({"ort": "anlagen.connector_config.password", "anlage_id": n, "fehlt": True})
    return out


_INSTALLATION_ZUGANG = (("mqtt_inbound", "$.password", "settings.mqtt_inbound.password"), ("ha_remote", None, "settings.ha_remote"),
                        ("einstellungen_pin", None, "settings.einstellungen_pin"))


def _zugang_text(e: dict) -> str:
    name = ZUGANG_NAMEN.get(e["ort"]) or ZUGANG_SONST
    if e.get("fehlt"):
        return (f"{name}: das Vollbackup trägt keins (wie in der gesicherten Installation) — verlangt das Gerät eines, trage es nach "
                f"dem Zurückspielen im Assistenten «Geräte-Connector» ein.")
    if e["herkunft"] == "installation":
        return f"{name}: bleibt — die Einstellungen dieser Installation werden nicht ersetzt."
    zusatz = (" Nach dem Zurückspielen gilt die PIN der gesicherten Installation; jede Entsperrung dieser Installation wird ungültig."
              if e["ort"] == "settings.einstellungen_pin" else "")
    return f"{name}: kommt aus dem Vollbackup.{zusatz}"


#: Einstellungen der Installation (Register, Bezug «installation», nicht «nie») — Bezeichnung für die Vorschau.
EINSTELLUNG_NAMEN = {"mqtt_inbound": "MQTT-Broker (Empfang)", "ha_remote": "Verbindung zu Home Assistant",
                     "einstellungen_pin": "PIN der Einstellungs-Sperre", "custom_import_templates": "Vorlagen des eigenen Imports",
                     "mqtt_export_reste": "erkannte MQTT-Reste"}


def _einstellungen_installation(z: sqlite3.Connection, b: sqlite3.Connection, lage_code: str) -> list[dict]:
    """Entscheid Master 7.12.2026 (Z-1): in eine leere Installation gilt je Einstellung der Installation, was das Backup trägt;
    was nur diese Installation hat, bleibt. Nur Namen (``key IN`` per SQL), nie Werte."""
    if lage_code != "leer":
        return []
    keys = sorted(k for k, e in reg.BACKUP_EINSTELLUNGEN.items() if e.bezug == "installation" and e.backup != "nie"
                  and not k.endswith(":"))
    marken = ", ".join("?" * len(keys))
    im_backup = {r[0] for r in b.execute(f"SELECT key FROM settings WHERE key IN ({marken})", keys)}
    im_ziel = {r[0] for r in z.execute(f"SELECT key FROM settings WHERE key IN ({marken})", keys)}
    out = []
    for k in keys:
        name = EINSTELLUNG_NAMEN.get(k, k)
        if k in im_backup:
            out.append({"key": k, "herkunft": "backup", "text": f"{name}: aus dem Vollbackup."})
        elif k in im_ziel:
            out.append({"key": k, "herkunft": "installation", "text": f"{name}: bleibt von dieser Installation."})
    return out


def _zugang(z: sqlite3.Connection, b: sqlite3.Connection, kopf: dict, lage_code: str) -> list[dict]:
    """Entscheid Gernot 7.12.2026: die Zugänge der Anlagen kommen aus dem Vollbackup; die der Installation (Broker, Verbindung zu
    Home Assistant, PIN) kommen nur in eine leere Installation daraus, sonst bleiben die dieser Installation. Nur Namen, nie Werte."""
    out = [{**e, "herkunft": "backup"} for a in kopf["anlagen"] for e in _zugang_orte(b, a["id"])]
    leer = lage_code == "leer"
    for key, pfad, ort in _INSTALLATION_ZUGANG:
        if leer and _gesetzt(b, key, pfad):
            out.append({"ort": ort, "anlage_id": None, "herkunft": "backup"})
        elif _gesetzt(z, key, pfad):
            out.append({"ort": ort, "anlage_id": None, "herkunft": "installation"})
    for e in out:
        e["text"] = _zugang_text(e)
    return out


def _monate_ohne_zeile(b: sqlite3.Connection, kopf: dict, erstellt: datetime, jetzt: datetime) -> list[dict]:
    out = []
    for a in kopf["anlagen"]:
        da = set(b.execute("SELECT jahr, monat FROM monatsdaten WHERE anlage_id = ?", (a["id"],)).fetchall())
        j, m = erstellt.year, erstellt.month
        while (j, m) < (jetzt.year, jetzt.month):
            if (j, m) not in da:
                out.append({"anlage_id": a["id"], "jahr": j, "monat": m,
                            "text": f"{a['name']}, {_monat(j, m)}: das Vollbackup trägt keinen Monatsabschluss — nach dem "
                                    f"Zurückspielen im Monatsabschluss nachtragen ({WEG_MONAT})."})
            j, m = (j + 1, 1) if m == 12 else (j, m + 1)
    return out


def _korrektur_text(name: str, label: str, z: dict) -> str:
    tage = len(z.get("tage") or [])
    return (f"{name}, {label}: «Tage werden im Hintergrund neu gebildet: {z.get('erledigt') or 0} von {tage}.» Nach dem "
            f"Zurückspielen setzt eedc das beim Start fort — mit dem Home Assistant dieser Installation.")


def _korrektur_und_verwaist(b: sqlite3.Connection, kopf: dict) -> tuple[list[dict], dict]:
    namen = {a["id"]: a["name"] for a in kopf["anlagen"]}
    offen, verwaist = [], []
    praefixe = [p for p, e in reg.BACKUP_EINSTELLUNGEN.items() if e.bezug == "anlage"]
    bedingung = " OR ".join("key LIKE ?" for _ in praefixe)            # nur Einträge je Anlage — nie ein Zugangswert nach Python
    for key, wert in b.execute(f"SELECT key, value FROM settings WHERE {bedingung} ORDER BY key",
                               [p + "%" for p in praefixe]).fetchall():
        e = reg.einstellung(key)
        if e is None or e.bezug != "anlage":
            continue
        anlage = sichern._einstellung_anlage(key, e, wert)
        if anlage not in namen:
            verwaist.append(key)
            continue
        z = _json(wert) or {}
        if key.startswith("korrektur_lauf:") and isinstance(z, dict) and z.get("status") == "laeuft":
            label = _label(str(z.get("sensor_key")), _invs(b, anlage))
            offen.append({"lauf": key, "anlage_id": anlage, "art": z.get("art"), "tage": len(z.get("tage") or []),
                          "erledigt": z.get("erledigt"), "technisch": {"sensor_key": z.get("sensor_key")},
                          "text": _korrektur_text(namen[anlage], label, z)})
    ausgelassen = [s for s in kopf.get("sicherungen_ausgelassen") or [] if s.get("grund") == "anlage_fehlt"]
    texte = []
    if verwaist:
        texte.append(f"{anzahl(len(verwaist), 'Einstellungs-Eintrag', 'Einstellungs-Einträge')} im Vollbackup "
                     f"{'gehört' if len(verwaist) == 1 else 'gehören'} zu Anlagen, die es in der gesicherten Installation nicht mehr gab.")
    if ausgelassen:
        texte.append(f"{anzahl(len(ausgelassen), 'Sicherung', 'Sicherungen')} der Sensor-Übernahme "
                     f"{'gehörte' if len(ausgelassen) == 1 else 'gehörten'} zu gelöschten Anlagen und "
                     f"{'ist' if len(ausgelassen) == 1 else 'sind'} nicht im Vollbackup.")
    return offen, {"einstellungen": verwaist, "sicherungen": [s["name"] for s in ausgelassen], "texte": texte}


def _zwilling(b: sqlite3.Connection, lage_code: str) -> dict:
    """V-11: gleiche Community-Kennung und gleiche Topics, wenn die gesicherte Installation weiterläuft."""
    kennung = any(r[0] for r in b.execute("SELECT community_hash FROM anlagen"))
    out = {"community_kennung": kennung, "text": None}
    if lage_code == "leer":
        out["text"] = ("Community-Share und MQTT-Export kommen ausgeschaltet zurück. Schalte sie erst ein, wenn die gesicherte "
                       "Installation nicht mehr läuft — sonst senden zwei Installationen dieselbe Anlage (gleiche "
                       "Community-Kennung, gleiche Topics).")
    elif lage_code in ("andere_anlage_gleiche_nummer", "neue_anlage_bei_weiteren") and kennung:
        out["text"] = ("Läuft die gesicherte Installation weiter, senden zwei Installationen dieselbe Anlage an die Community "
                       "(gleiche Kennung).")
    return out


def _kanaele(b: sqlite3.Connection, anlage_id: int) -> list[dict]:
    """Felder der Anlage mit ihrer jüngsten nicht verworfenen Quelle (``kanal_quelle``)."""
    out: dict[int, dict] = {}
    for kid, key, art, familie, sid in b.execute(
            "SELECT k.id, k.key, k.art, q.familie, q.statistic_id FROM kanal k JOIN kanal_quelle q ON q.kanal_id = k.id "
            "WHERE k.anlage_id = ? AND q.verworfen_ts IS NULL ORDER BY k.id, q.gueltig_ab", (anlage_id,)):
        if key.startswith(("basis:", "inv:")):
            out[kid] = {"key": key, "art": art, "familie": familie, "entity": sid}
    return list(out.values())


def _ziel_und_lage(z: sqlite3.Connection, b: sqlite3.Connection, kopf: dict) -> dict:
    from backend.services.diagnose_paket import auszug

    lage = pruefen.lage(kopf, _ziel_anlagen(z))
    out = {"lage": lage, "ersetzen": None, "zugang": _zugang(z, b, kopf, lage["code"]), "kollisionen": [], "migrationen": None,
           "einstellungen_installation": _einstellungen_installation(z, b, lage["code"])}
    if lage["code"] != "alle_in_belegte":
        out["kollisionen"] = pruefen.kollisionen(b, z, lage["ersetzt"]["id"] if lage["ersetzt"] else None)
        namen = {r[0] for r in z.execute("SELECT name FROM migrations")} if "migrations" in auszug._pragma(z) else set()
        out["migrationen"] = pruefen.pruefe_migrationen_ziel(kopf, namen, lage)
    if lage["code"] in pruefen.ERSETZEN:
        n = lage["anlage_id"]
        out["ersetzen"] = {"geraete_nur_im_ziel": _geraete_nur_im_ziel(z, b, n),
                           "felder_andere_zuordnung": _zuordnung_anders(z, b, n), **_nach_dem_backup(z, b, n)}
    return out


def _lesen(p: buehne.Pfade, ziel_db_pfad: str, jetzt: datetime) -> dict:
    """Alles, was die Vorschau aus Ziel und Bühne liest — in einem Thread, nur lesend."""
    from backend.services.diagnose_paket import auszug

    meta = buehne.lies_meta(p.db)
    kopf = meta["kopf"]
    erstellt = datetime.fromisoformat(kopf["erstellt"]).replace(tzinfo=None)
    z, b = auszug.verbinde(ziel_db_pfad), _ro(p.db)
    try:
        out = {"meta": meta, "kopf": kopf, "erstellt": erstellt, **_ziel_und_lage(z, b, kopf)}
        out["monate_ohne_monatszeile"] = _monate_ohne_zeile(b, kopf, erstellt, jetzt)
        out["korrektur_laeufe_offen"], out["verwaist"] = _korrektur_und_verwaist(b, kopf)
        out["zwilling"] = _zwilling(b, out["lage"]["code"])
        out["felder"] = {a["id"]: {"invs": _invs(b, a["id"]), "kanaele": _kanaele(b, a["id"]), "connector": _connector(b, a["id"])}
                         for a in kopf["anlagen"]}
        return out
    finally:
        z.close()
        b.close()


# ─── G-1: lesender Abgleich mit dem HA des Ziels ─────────────────────────────────────────────────────────────────

_G1_REIHENFOLGE = ("neu_ab", "unbekannt", "abweichend", "frueher_unbekannt", "nicht_geprueft", "gleich")


def _abschnitt_lage(e: dict) -> str:
    """Lage eines Spiegel-Abschnitts; ``unbekannt``/``neu_ab`` an einer **früheren** Quelle (``bis`` gesetzt) betrifft das Feld nicht."""
    if e.get("gleich") is True:
        return "gleich"
    if e.get("grund") in ("ha_kennt_sensor_nicht", "ha_ohne_zeilen"):
        if e.get("bis") is not None:
            return "frueher_unbekannt"
        return "unbekannt" if e["grund"] == "ha_kennt_sensor_nicht" else "neu_ab"
    return "abweichend" if e.get("erste_abweichung") is not None else "nicht_geprueft"


def _beispiele(felder: list[str]) -> str:
    return ", ".join(felder[:3]) + (" …" if len(felder) > 3 else "")


def _g1_text(lage_: str, felder: list[str], installation: str) -> str:
    n, bsp = len(felder), _beispiele(felder)
    texte = {
        "gleich": lambda: "Home Assistant führt die gesicherten Stunden — daran ändert das Zurückspielen nichts.",
        "unbekannt": lambda: f"Home Assistant kennt den heutigen Sensor von {anzahl(n, 'Feld', 'Feldern')} nicht ({bsp}). eedc behält "
                             f"die gesicherten Werte, zeigt für {'dieses Feld' if n == 1 else 'diese Felder'} ab jetzt aber nichts "
                             f"Neues; ordne {'den Sensor' if n == 1 else 'die Sensoren'} unter {WEG_DATENQUELLEN} neu zu und wähle "
                             f"«Bisherige Werte bleiben».",
        "neu_ab": lambda: f"Home Assistant kennt den heutigen Sensor von {anzahl(n, 'Feld', 'Feldern')} ({bsp}), führt aber die "
                          f"gesicherten Stunden nicht — vermutlich beginnt dort eine neue Statistik. Dann zeigt eedc am ersten Tag nach "
                          f"dem Zurückspielen für jede Menge einen negativen Tageswert in Höhe des alten Zählerstands. Spiele, wenn "
                          f"möglich, zuerst die Sicherung von Home Assistant zurück, die die alte Statistik enthält.",
        "abweichend": lambda: f"Home Assistant führt für {anzahl(n, 'Feld', 'Felder')} andere Stundenwerte als das Vollbackup ({bsp}). "
                              f"Der nächtliche Abgleich übernimmt nach dem Zurückspielen die Werte von Home Assistant ab der ersten "
                              f"Abweichung.",
        "frueher_unbekannt": lambda: f"Home Assistant kennt einen früheren Sensor von {anzahl(n, 'Feld', 'Feldern')} nicht mehr ({bsp}). "
                                     f"eedc behält die gesicherten Werte dieser Zeit; für den heutigen Sensor ändert sich nichts.",
        "nicht_geprueft": lambda: f"{anzahl(n, 'Feld ließ', 'Felder ließen')} sich nicht mit Home Assistant vergleichen ({bsp}).",
        "nicht_pruefbar": lambda: ("Home Assistant antwortet gerade nicht — eedc kann nicht prüfen, ob es die gesicherten Stunden führt. "
                                   "Du kannst trotzdem fortfahren." if installation == "addon" else
                                   f"eedc kann nicht prüfen, ob Home Assistant die gesicherten Stunden führt — trage zuerst die "
                                   f"Verbindung zu Home Assistant ein ({WEG_VERBINDUNG}). Du kannst trotzdem fortfahren."),
    }
    return texte[lage_]()


async def _g1(sitzungen, anlage: dict, invs: dict, ha_svc, installation: str) -> dict:
    from backend.services.diagnose_paket.ha_abgleich import ha_abgleich

    erg = await ha_abgleich(sitzungen, anlage["id"], ha_svc=ha_svc)
    out = {"anlage_id": anlage["id"], "lage": None, "teile": [], "text": None, "status": erg["status"]}
    if erg["grund"] == "kein_spiegel":
        out["lage"] = "kein_spiegel"
        return out
    if erg["verfuegbar"] is False:
        out.update(lage="nicht_pruefbar", text=_g1_text("nicht_pruefbar", [], installation))
        return out
    je: dict[str, dict] = {}
    for e in erg["abschnitte"]:
        teil = je.setdefault(_abschnitt_lage(e), {"felder": [], "sensoren": []})
        bis = f" bis {_zeit(e['bis'])}" if e.get("bis") is not None else ""
        teil["felder"].append(f"{_label(e['kanal_key'], invs)} («{e['entity']}»{bis})")
        teil["sensoren"].append(e["entity"])
    out["lage"] = next((lg for lg in _G1_REIHENFOLGE if lg in je), "gleich")
    out["teile"] = [{"lage": lg, "technisch": {"sensoren": sorted(set(t["sensoren"]))},
                     "text": _g1_text(lg, sorted(set(t["felder"])), installation)}
                    for lg, t in sorted(je.items(), key=lambda x: _G1_REIHENFOLGE.index(x[0]))]
    out["text"] = out["teile"][0]["text"] if out["teile"] else _g1_text("gleich", [], installation)
    return out


# ─── G-6: die Zeit seit dem Backup je Feld ───────────────────────────────────────────────────────────────────────

def _feld_mqtt(f: dict, letzte: Optional[float]) -> dict:
    """K4 (Messung 9.12.2026, zurückgespielte Lab-Kopie): bei einem Zähler bleiben die Stunden der Lücke leer, aber Tage ganz in der
    Lücke zeigen in Tabelle und Tag-Kacheln 0, sobald MQTT wieder liefert — «bleibt das Feld leer» stimmte dort nicht; der Satz
    sagt deshalb nur, dass MQTT nichts nachliefert (Handbuch Einstellungen §8.3a nennt die Folgen)."""
    seit = f" seit der letzten gesicherten Stunde ({_zeit(letzte)})" if letzte else ""
    if f["art"] == "mean":
        return {"quelle": "mqtt", "liefert_nach": False, "text": f"MQTT: für die Zeit{seit} bleibt das Feld leer."}
    return {"quelle": "mqtt", "liefert_nach": False,
            "text": f"MQTT: für die Zeit{seit} liefert MQTT nichts nach; die Menge kommt nur bei einem Gesamtzähler gebündelt in der "
                    f"ersten Stunde nach dem Zurückspielen nach."}


def _feld_ha(f: dict, letzte: Optional[float], ha_svc, verfuegbar: bool, jetzt_s: float) -> dict:
    out = {"quelle": "home_assistant", "liefert_nach": None}
    if not verfuegbar:
        out["text"] = "Home Assistant: nicht erreichbar — ob eedc die Zeit seit dem Backup nachholen kann, lässt sich jetzt nicht prüfen."
        return out
    kz = ha_svc.get_stundenzeilen_kennzahlen(f["entity"], letzte if letzte is not None else 0, jetzt_s)
    if kz is None:
        out.update(liefert_nach=False, text=f"Home Assistant kennt den Sensor «{f['entity']}» nicht — diese Zeit kann eedc nicht "
                                            f"nachholen.")
    elif kz["anzahl"]:
        out.update(liefert_nach=True, stunden=kz["anzahl"],
                   text=f"Home Assistant führt {anzahl(kz['anzahl'], 'Stunde', 'Stunden')} nach der letzten gesicherten "
                        f"({_zeit(letzte)}) — eedc holt sie mit dem nächsten stündlichen Abruf nach.")
    elif letzte is not None and jetzt_s - letzte > _LUECKE_S:
        out.update(liefert_nach=False, text=f"Home Assistant führt für den Sensor «{f['entity']}» keine Stunde nach der letzten "
                                            f"gesicherten ({_zeit(letzte)}) — diese Zeit bleibt leer, solange Home Assistant sie "
                                            f"nicht führt.")
    else:
        out.update(liefert_nach=True, text="Home Assistant: seit dem Vollbackup ist nichts nachzuholen.")
    return out


def _connector_felder(anlage_id: int, cc: dict) -> list[dict]:
    out = []
    if cc.get("connector_id"):
        out.append({"anlage_id": anlage_id, "key": f"connector:{cc['connector_id']}", "label": f"Geräte-Connector «{cc['connector_id']}»",
                    "quelle": "geraete_connector", "liefert_nach": False, "felder": sorted(cc.get("field_inv_map") or []),
                    "text": "Geräte-Connector: Werte und Tageszählerstände der Zeit seit dem Vollbackup fehlen; Monate, die in "
                            "diese Zeit fallen, kann eedc nicht selbst bilden — prüfe sie im Monatsabschluss."})
    for q in cc.get("cloud_quellen", []):
        out.append({"anlage_id": anlage_id, "key": f"cloud:{q['schluessel']}", "label": f"Cloud-Import «{q['provider_id']}»",
                    "quelle": "cloud", "liefert_nach": None,
                    "text": "Cloud-Import: viele Cloud-Importe können Monatswerte vergangener Monate abrufen; prüfe im "
                            "Monatsabschluss, ob die Monate dieser Zeit vollständig sind."})
    return out


async def _seit_dem_backup(gelesen: dict, ha_svc, jetzt: datetime) -> list[dict]:
    verfuegbar = bool(ha_svc is not None and ha_svc.is_available)
    jetzt_s = jetzt.timestamp()
    out = []
    for a in gelesen["kopf"]["anlagen"]:
        info = gelesen["felder"][a["id"]]
        letzte_je = a.get("letzte_stunde_je_kanal") or {}
        for f in info["kanaele"]:
            letzte = letzte_je.get(f["key"])
            if f["familie"] == "spiegel":
                e = await asyncio.to_thread(_feld_ha, f, letzte, ha_svc, verfuegbar, jetzt_s)
            elif f["familie"] == "mitschrift":
                e = _feld_mqtt(f, letzte)
            else:
                continue
            out.append({"anlage_id": a["id"], "key": f["key"], "label": _label(f["key"], info["invs"]), "art": f["art"],
                        "letzte_stunde": _zeit(letzte), **e})
        out.extend(_connector_felder(a["id"], info["connector"]))
    return out


def _nachfrage(felder: list[dict], alter_s: float, erstellt: datetime) -> dict:
    ohne = [f for f in felder if f["quelle"] in ("mqtt", "geraete_connector")]
    pflicht = bool(ohne) and alter_s > NACHFRAGE_AB_S
    text = None
    if pflicht:
        text = (f"Das Vollbackup ist {_dauer(alter_s)} alt. Für {anzahl(len(ohne), 'Feld', 'Felder')} liefert die Quelle diese Zeit "
                f"nicht nach (MQTT, Geräte-Connector): ihre Werte vom {erstellt.strftime('%d.%m.%Y %H:%M')} bis jetzt fehlen nach "
                f"dem Zurückspielen. Bestätige ausdrücklich, dass du das willst.")
    return {"pflicht": pflicht, "felder": len(ohne), "text": text}


# ─── Vorschau ────────────────────────────────────────────────────────────────────────────────────────────────────

def teile_moeglich(kennung: str, kopf: dict, daten_verz: Path, ziel_db_pfad: str, ziel_zeitzone: dict) -> bool:
    """S6 K3: gehen Monatswerte und Infothek für mindestens eine Anlage des Vollbackups — dieselbe Prüfung wie die Teile selbst
    (``teile._lage``: Zeitzone, Version, Daten-Anpassungen, wartender Auftrag, dieselbe Anlage), kein zweiter Maßstab."""
    from backend.services.vollbackup import teile

    return any(not teile._lage("monatswerte", kennung, a["id"], daten_verz, ziel_db_pfad, ziel_zeitzone).ablehnungen
               for a in kopf["anlagen"])


def einstellungen_moeglich(kennung: str, daten_verz: Path, ziel_db_pfad: str, ziel_zeitzone: dict) -> bool:
    """S6 K2-M2: geht der Teil «Einstellungen» (ohne Anlage) — dieselbe Prüfung wie der Teil selbst."""
    from backend.services.vollbackup import teile

    return not teile._lage("einstellungen", kennung, None, daten_verz, ziel_db_pfad, ziel_zeitzone).ablehnungen


def _ablehnungen(gelesen: dict, zeitzone: dict, teile_gehen: bool = False) -> list[dict]:
    out = []
    if gelesen["lage"].get("ablehnung"):
        out.append(gelesen["lage"]["ablehnung"])
    if gelesen["kollisionen"]:
        out.append(pruefen.kollisions_ablehnung(gelesen["kollisionen"], teile_gehen))
    if gelesen["migrationen"] and gelesen["migrationen"].get("ablehnung"):
        out.append(gelesen["migrationen"]["ablehnung"])
    if not zeitzone["gleich"]:
        out.append(pruefen.zeitzone_ablehnung(zeitzone).gruende[0])
    from backend.services.vollbackup.rueckspiel import pruefe_neuer      # S3 (Nachmessung S2): Neueres nicht still verwerfen

    return out + pruefe_neuer(gelesen["meta"])


def _fremdschluessel(offen: dict) -> Optional[dict]:
    """Zeilen der Datei, deren Verweis im Backup kein Ziel hat — sie werden nicht zurückgespielt (Entscheid Master 7.12.2026)."""
    if not offen:
        return None
    n = sum(offen.values())
    return pruefen.grund("verweis_ohne_ziel", f"{anzahl(n, 'Eintrag', 'Einträge')} des Vollbackups {'verweist' if n == 1 else 'verweisen'} "
                                              f"auf etwas, das es im Vollbackup nicht gibt (etwa ein Anhang ohne seinen Infothek-Eintrag); "
                                              f"eedc spielt {'ihn' if n == 1 else 'sie'} nicht zurück.", technisch={"tabellen": offen})


def _hinweise(gelesen: dict, g1: list[dict]) -> list[dict]:
    zus = gelesen["meta"]["zusammenfassung"]
    out = [pruefen.grund("migrationen", gelesen["migrationen"]["text"])] if (gelesen["migrationen"] or {}).get("text") else []
    out += [pruefen.grund("ha_abgleich", t["text"], anlage_id=g["anlage_id"]) for g in g1 for t in g["teile"] if t["lage"] != "gleich"]
    out += [pruefen.grund("ha_abgleich", g["text"], anlage_id=g["anlage_id"]) for g in g1 if g["lage"] == "nicht_pruefbar"]
    fk = _fremdschluessel(zus.get("fremdschluessel_offen") or {})
    out += [fk] if fk else []
    if zus["uebersprungen"]:
        n = len(zus["uebersprungen"])
        out.append(pruefen.grund("uebersprungen", f"Die Datei enthält {anzahl(n, 'Teil', 'Teile')}, die ein eedc-Vollbackup nicht hat; "
                                                  f"eedc übernimmt {'ihn' if n == 1 else 'sie'} nicht.",
                                 technisch={"teile": zus["uebersprungen"]}))
    if zus["altbackup"]:
        n = len(zus["altbackup"])
        out.append(pruefen.grund("altbackup", f"Das Vollbackup stammt aus einer älteren eedc-Version; "
                                              f"{anzahl(n, 'Angabe, die es noch nicht kannte, bekommt', 'Angaben, die es noch nicht kannte, bekommen')}"
                                              f" beim Zurückspielen ihren Vorgabewert oder {'bleibt' if n == 1 else 'bleiben'} leer.",
                                 technisch={"spalten": zus["altbackup"]}))
    out += [pruefen.grund("verwaist", t) for t in gelesen["verwaist"]["texte"]]
    return out


async def vorschau(kennung: str, *, daten_verz: Optional[Path] = None, ziel_db_pfad: Optional[str] = None, ha_svc=None,
                   jetzt: Optional[datetime] = None, ziel_zeitzone: Optional[dict] = None) -> dict:
    """Die Vorschau einer Bühne (``buehne.BuehneNichtGefunden`` ohne sie). Nähte: ``daten_verz``, ``ziel_db_pfad``, ``ha_svc``,
    ``jetzt``, ``ziel_zeitzone`` (Standard: Prozess)."""
    from backend.core import config
    from backend.core.config import settings
    from backend.core.laufzeit import zeitzone as prozess_zeitzone

    ziel_db_pfad = str(ziel_db_pfad or settings.database_path)
    daten_verz = Path(daten_verz) if daten_verz is not None else Path(ziel_db_pfad).parent
    jetzt = (jetzt or datetime.now()).replace(tzinfo=None)
    p = buehne.pfade(daten_verz, kennung)
    gelesen = await asyncio.to_thread(_lesen, p, ziel_db_pfad, jetzt)
    kopf, erstellt = gelesen["kopf"], gelesen["erstellt"]
    if ha_svc is None:
        from backend.services.ha_statistics_service import get_ha_statistics_service

        ha_svc = get_ha_statistics_service()
    sitzungen, eng = buehne.sitzungen(p.db)
    try:
        installation = "addon" if config.HA_INTEGRATION_AVAILABLE else "standalone"      # die Installation des Ziels (GF-5)
        g1 = [await _g1(sitzungen, a, gelesen["felder"][a["id"]]["invs"], ha_svc, installation) for a in kopf["anlagen"]]
    finally:
        await eng.dispose()
    felder = await _seit_dem_backup(gelesen, ha_svc, jetzt)
    alter_s = (jetzt - erstellt).total_seconds()
    zz = pruefen.pruefe_zeitzone(kopf.get("zeitzone"), ziel_zeitzone if ziel_zeitzone is not None else prozess_zeitzone(),
                                 pruefen.jahre_des_backups(kopf))
    zz_ziel = ziel_zeitzone if ziel_zeitzone is not None else prozess_zeitzone()
    teile_gehen = await asyncio.to_thread(teile_moeglich, kennung, kopf, daten_verz, ziel_db_pfad, zz_ziel)
    einstellungen_gehen = await asyncio.to_thread(einstellungen_moeglich, kennung, daten_verz, ziel_db_pfad, zz_ziel)
    ablehnungen = _ablehnungen(gelesen, zz, teile_gehen)
    nachfrage = _nachfrage(felder, alter_s, erstellt)
    bestaetigungen = [pruefen.grund("andere_anlage", gelesen["lage"]["text"])] if gelesen["lage"]["bestaetigung"] else []
    if nachfrage["pflicht"]:
        bestaetigungen.append(pruefen.grund("nachfrage_pflicht", nachfrage["text"]))
    return {
        "kennung": kennung, "moeglich": not ablehnungen, "ablehnungen": ablehnungen, "bestaetigungen": bestaetigungen,
        "hinweise": _hinweise(gelesen, g1),
        "backup": {"umfang": kopf.get("umfang"), "erstellt": kopf.get("erstellt"), "eedc_version": kopf.get("eedc_version"),
                   "installation": kopf.get("installation"), "alter_s": int(alter_s),
                   "alter_text": alter_text(alter_s, erstellt),
                   "anlagen": [{k: a.get(k) for k in ("id", "name", "created_at", "erster_tag", "letzter_tag")}
                               for a in kopf["anlagen"]]},
        "lage": {k: v for k, v in gelesen["lage"].items() if k != "ablehnung"}, "zeitzone": zz,
        "sicherheits_backup_text": SATZ_SICHERUNG_ANLAGE if gelesen["lage"]["code"] in pruefen.ERSETZEN else None,
        "teile_moeglich": teile_gehen,
        "ein_teil_moeglich": teile_gehen or einstellungen_gehen,
        "migrationen": gelesen["migrationen"], "kollisionen": gelesen["kollisionen"], "ha_abgleich": g1,
        "seit_dem_backup": {"felder": felder, "nachfrage": nachfrage},
        "monate_ohne_monatszeile": gelesen["monate_ohne_monatszeile"], "ersetzen": gelesen["ersetzen"],
        "zugang": gelesen["zugang"], "einstellungen_installation": gelesen["einstellungen_installation"],
        "zwilling": gelesen["zwilling"], "korrektur_laeufe_offen": gelesen["korrektur_laeufe_offen"],
        "verwaist": {k: v for k, v in gelesen["verwaist"].items() if k != "texte"},
        "buehne": {k: gelesen["meta"]["zusammenfassung"].get(k) for k in ("zeilen", "tabellen", "fremdschluessel_offen",
                                                                          "unbekannte_spalten", "sicherungen")},
    }
