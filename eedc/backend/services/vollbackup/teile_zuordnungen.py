"""Vollbackup S4 — die gesicherten Zuordnungen anzeigen (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §5 S4 «Zuordnungen», G-4): je Feld
der Anlage «im Vollbackup» gegen «heute» (Energie-Felder aus ``sensor_mapping`` wie ``vorschau._felder_zuordnung``), mit dem Sprung zu
*Einstellungen → Datenquellen* (``daten_checker/ziele.py::ziel_datenquelle_schluessel``, Knopf «Zuordnen») nur, wenn es die Anlage und
— bei einem Gerätefeld — das Gerät hier gibt (dasselbe Gerät: Nummer, Art und Anlegedatum, ``teile._gleiches_geraet``, NM-6/NM-7).
**Schreibt nichts**; liest Ziel und Bühne nur lesend. Ausgelagert aus ``teile.py`` (Dateilänge 900 netto).

Schwesterdateien: ``teile.py`` (die Teile, ruft ``zuordnungen_lesen``), ``vorschau.py`` (Zuordnung, Bezeichnungen).
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

from backend.services.vollbackup import buehne, pruefen, teile as _t, vorschau
from backend.services.vollbackup.pruefen import anzahl


def _zuordnung_eintrag(key: str, lab: str, a: Optional[str], h: Optional[str], mit_ziel: bool, geraet_fehlt: bool = False) -> dict:
    from backend.services.daten_checker.kategorien import link_aus_ziel
    from backend.services.daten_checker.ziele import ziel_datenquelle_schluessel

    if a == h:
        text = f"{lab}: «{a}» — wie heute."
    elif h is None:
        text = f"{lab}: im Vollbackup «{a}», heute ohne Sensor."
    elif a is None:
        text = f"{lab}: heute «{h}», im Vollbackup ohne Sensor."
    else:
        text = f"{lab}: im Vollbackup «{a}», heute «{h}»."
    if geraet_fehlt:                                    # NM-7: kein Sprung zu einem Gerät, das es hier nicht gibt
        text += " Das Gerät gibt es in dieser Anlage nicht."
    ziel = ziel_datenquelle_schluessel(key) if mit_ziel and not geraet_fehlt else None
    return {"key": key, "label": lab, "backup": a, "heute": h, "gleich": a == h, "text": text,
            "ziel": None if ziel is None else asdict(ziel), "link": link_aus_ziel(ziel), "knopf": "Zuordnen" if ziel else None}


def _zuordnungen_anlage(con: sqlite3.Connection, a: dict, ziel_anlagen: list[dict]) -> dict:
    n = int(a["id"])
    lage = pruefen.lage({"umfang": "anlage", "anlagen": [a]}, ziel_anlagen)
    hier = lage["ersetzt"] is not None
    im_backup = vorschau._felder_zuordnung(_mapping(con, "b", n))
    heute = vorschau._felder_zuordnung(_mapping(con, "main", n)) if hier else {}
    invs = {**(_invs(con, "main", n) if hier else {}), **_invs(con, "b", n)}
    ok = set(_t._geraete(con, n)["ok"]) if hier else set()
    felder = [_zuordnung_eintrag(k, vorschau._label(k, invs), im_backup.get(k), heute.get(k), hier, _geraet_fehlt(k, ok))
              for k in sorted(set(im_backup) | set(heute))]
    if not hier:
        text = f"Die Anlage «{a['name']}» gibt es in dieser Installation nicht — die Zuordnungen stehen nur zum Nachlesen da."
    elif lage["code"] == "andere_anlage_gleiche_nummer":
        text = (f"Die Anlage «{a['name']}» im Vollbackup ist nicht die Anlage «{lage['ersetzt']['name']}» dieser Installation, trägt "
                f"aber dieselbe Nummer — verglichen wird mit «{lage['ersetzt']['name']}».")
    else:
        anders = sum(1 for f in felder if not f["gleich"])
        text = (f"{anzahl(anders, 'Feld ist', 'Felder sind')} heute anders zugeordnet als im Vollbackup." if anders else
                "Alle Felder sind heute so zugeordnet wie im Vollbackup.")
    return {"anlage_id": n, "name": a["name"], "lage": lage["code"], "felder": felder, "text": text}


def _geraet_fehlt(key: str, ok: set) -> bool:
    """Ein Gerätefeld (``inv:<n>:<feld>``) eines Geräts, das es hier nicht gibt (M-12 mit NM-6)."""
    teile_ = key.split(":")
    return teile_[0] == "inv" and len(teile_) == 3 and teile_[1].isdigit() and int(teile_[1]) not in ok


def _mapping(con: sqlite3.Connection, schema: str, n: int) -> dict:
    sql = f"SELECT {vorschau._ohne_zugang_sql('anlagen', 'sensor_mapping')} FROM {schema}.anlagen WHERE id = ?"
    wert = _t._json(vorschau._spalte(con, sql, (n,)))
    return wert if isinstance(wert, dict) else {}


def _invs(con: sqlite3.Connection, schema: str, n: int) -> dict:
    return {i: SimpleNamespace(id=i, bezeichnung=bez, typ=t, parameter={})
            for i, bez, t in con.execute(f"SELECT id, bezeichnung, typ FROM {schema}.investitionen WHERE anlage_id = ?", (n,))}


def zuordnungen_lesen(kennung: str, anlage_id: Optional[int], daten_verz: Path, ziel_db_pfad: str) -> dict:
    p = buehne.pfade(daten_verz, kennung)
    kopf = buehne.lies_meta(p.db)["kopf"]
    anlagen = [a for a in kopf["anlagen"] if anlage_id is None or a["id"] == anlage_id]
    ziel_anlagen = _t._ziel_anlagen(ziel_db_pfad)
    con = _t._verbinde(ziel_db_pfad, p.db)
    try:
        je = [_zuordnungen_anlage(con, a, ziel_anlagen) for a in anlagen]
    finally:
        con.close()
    return {"kennung": kennung, "anlagen": je,
            "text": "Zuordnungen holt eedc nicht zurück. Willst du eine wie im Vollbackup, ändere sie unter Einstellungen → Datenquellen "
                    "— «Zuordnen» springt zum Feld."}
