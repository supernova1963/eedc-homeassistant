"""Vollbackup S4 — Teil «Infothek mit Foto» (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §5 S4 «I»; GF-9 zusammenführen, GF-10,
M-12 mit NM-6; Korrektur-Runden 1, 2, 4 und 5: NM-2, NM-3, NM-5, R2, N3-1, N3-2, Z1). Ausgelagert aus ``teile.py`` (Dateilänge 900 netto);
die gemeinsamen Prüfungen, die Transaktion, das Sicherheits-Backup und die Protokollzeile bleiben dort.

* **Wiedererkennung** (Kern ``_erkenne`` ohne Datenbank, Hülle ``_erkennung``; Grundsatz Master: im Zweifel kommt ein Eintrag hinzu —
  nie wird einer überschrieben, der nicht sicher derselbe ist; jeder Eintrag hier und im Backup höchstens einmal): (1) ein noch freier
  Eintrag dieser Anlage mit demselben Anlegedatum, der inhaltsgleich zum Stand nach einem Zurückholen ist («gleich»; ein Verweis auf
  sich selbst zählt als gleich; zuerst alle Paare mit derselben Nummer, danach je Eintrag der mit der kleinsten Nummer; Dateien als
  Menge mit Häufigkeit); (2) dieselbe Nummer und dasselbe Anlegedatum, nur wenn das Anlegedatum im Backup der Anlage und hier je genau
  einmal vorkommt oder Bezeichnung und Kategorie übereinstimmen; (3) Anlegedatum, Bezeichnung und Kategorie kommen im ganzen Backup
  der Anlage und in der ganzen Anlage hier je genau einmal vor; (4) sonst kommt der Eintrag hinzu.
  Benannte Grenzen (Einwertung Master 8.12.2026, Kreise Entscheid Gernot 8.12.2026):
  - Ein Eintrag, der hier umbenannt wurde und sein Anlegedatum mit anderen teilt, ist nicht sicher derselbe — der Eintrag des Backups
    kommt hinzu, der umbenannte bleibt.
  - Zwei Backup-Einträge, die in jeder Angabe gleich sind, auch im Anlegedatum, sind nicht zu unterscheiden — ein Verweis auf einen von
    ihnen kann bei einer Wiederholung einmal auf die andere, gleiche Kopie wechseln, ohne Eintrag mehr und ohne Verlust.
  - Trägt ein Eintrag hier Anlegedatum, Bezeichnung und Kategorie eines Backup-Eintrags, gilt er als dieser Eintrag (Regel 3), auch wenn
    der Anwender ihn dazu aus einem anderen Eintrag mit demselben Anlegedatum umbenannt hat; die Vorschau nennt den Eintrag, der hier
    weicht, und was entfällt — aus den Daten ist das nicht von einem wiedererkannten Eintrag mit neuer Datei zu unterscheiden.
  - Zwei Backup-Einträge mit gleichem Anlegedatum, gleicher Bezeichnung und Kategorie sind nicht zu unterscheiden: steht die geänderte
    Kopie des einen hier unter der Nummer des anderen, wird sie ersetzt (genannt) und der eine kommt erneut hinzu (Regel 2).
  - Teilt ein Eintrag unter anderer Nummer sein Anlegedatum, seine Bezeichnung und Kategorie mit einem anderen und wurde nur sein
    Ansprechpartner geändert, kommt er einmal doppelt hinzu; danach bleibt es stabil.
  - Verweisen Einträge im Backup im Kreis aufeinander (A auf B, B auf A) und steht ein Eintrag des Kreises oder einer, der auf ihn
    verweist, hier nicht unter seiner Nummer, ohne eindeutiges Anlegedatum, Bezeichnung und Kategorie, kommen bei jedem Zurückholen
    ein bis drei Einträge erneut hinzu (auch ohne weitere Anlage).
* **Ersetzen** samt Dateien und Geräte-Verknüpfungen; die Vorschau nennt den Eintrag, der hier weicht, und was nur hier steht und
  entfällt; Verknüpfungen zu Geräten, die es hier nicht gibt, entfallen (genannt); ``ansprechpartner_id`` folgt den neuen Nummern.
* **Foto:** das des Backups ersetzt das heutige; ohne Foto im Backup bleibt das heutige.

Schwesterdateien: ``teile.py`` (ruft ``_i_plan``, ``_i_vorschau``, ``_i_schreiben``), ``teile_zuordnungen.py``.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from types import SimpleNamespace
from typing import Any, Callable, Optional

from backend.services.vollbackup import rueckspiel, teile as _t
from backend.services.vollbackup.pruefen import anzahl


_DATEI_GLEICH = ("dateiname", "dateityp", "mime_type", "beschreibung", "daten", "thumbnail", "created_at")


def _dateien(con: sqlite3.Connection, schema: str, eintrag: int) -> list[tuple]:
    """Die Dateien eines Eintrags in Nummernfolge: (Dateiname, Angaben aus ``_DATEI_GLEICH``)."""
    spalten = ", ".join(f'"{s}"' for s in _DATEI_GLEICH)
    return [(r[0], tuple(r[1:])) for r in con.execute(f"SELECT dateiname, {spalten} FROM {schema}.infothek_dateien WHERE eintrag_id = ? "
                                                       f"ORDER BY id", (eintrag,))]


def _ueberzaehlig(hier: list[tuple], backup: list[tuple]) -> list[str]:
    """Z1: die Dateien hier, die das Backup nicht oder seltener trägt — verglichen als Menge mit Häufigkeit (zwei gleiche Dateien sind
    zwei); Antwort: ihre Namen in Nummernfolge."""
    rest = Counter(a for _name, a in backup)
    weg = []
    for name, a in hier:
        if rest[a]:
            rest[a] -= 1
        else:
            weg.append(name)
    return weg


def _dateien_gleich(con: sqlite3.Connection, z_id: int, b_id: int) -> bool:
    """Gleich nur bei gleicher Zahl je gleicher Datei (Z1)."""
    return Counter(a for _n, a in _dateien(con, "main", z_id)) == Counter(a for _n, a in _dateien(con, "b", b_id))


def _links(con: sqlite3.Connection, schema: str, eintrag: int) -> set:
    return {r[0] for r in con.execute(f"SELECT investition_id FROM {schema}.infothek_investition WHERE infothek_eintrag_id = ?", (eintrag,))}


def _datum(e: dict) -> str:
    return str(e.get("created_at"))


def _merkmal(e: dict) -> tuple:
    return _datum(e), e.get("bezeichnung"), e.get("kategorie")


def _inhaltsgleich(eb: dict, ez: dict, gleich: Callable[[Any, Any, dict], bool], out: dict, frei: set) -> bool:
    """Ein Schritt der Regel 1: erst jedes inhaltsgleiche Paar mit derselben Nummer (über alle Backup-Einträge), sonst das erste
    inhaltsgleiche Paar mit der kleinsten freien Nummer. Geprüft wird unter der Annahme «dieser Backup-Eintrag ist dieser Kandidat»
    (H2: ein Verweis auf sich selbst ist damit gleich). Antwort: kam etwas dazu?"""
    def passt(eid: Any, i: Any) -> bool:
        return _datum(ez[i]) == _datum(eb[eid]) and gleich(eid, i, {**out, eid: i})

    gleiche_nummer = [eid for eid in sorted(set(eb) - set(out)) if eid in frei and passt(eid, eid)]
    for eid in gleiche_nummer:
        out[eid] = eid
        frei.discard(eid)
    if gleiche_nummer:
        return True
    for eid in sorted(set(eb) - set(out)):
        kandidaten = sorted(i for i in frei if passt(eid, i))
        if kandidaten:
            out[eid] = kandidaten[0]
            frei.discard(kandidaten[0])
            return True
    return False


def _erkenne(eb: dict, ez: dict, gleich: Callable[[Any, Any, dict], bool]) -> dict:
    """Kern der Wiedererkennung ohne Datenbank (Korrektur-Runde 4, Regel des Masters; Grundsatz: im Zweifel kommt ein Eintrag hinzu —
    nie wird ein Eintrag überschrieben, der nicht sicher derselbe ist). ``eb``/``ez``: Nummer → Eintrag des Backups bzw. dieser Anlage;
    ``gleich(nummer_backup, nummer_hier, erkannt)``: ist der Eintrag hier inhaltsgleich zum Stand nach einem Zurückholen, wenn die
    Verweise der Wiedererkennung ``erkannt`` folgen. Die Regeln in dieser Reihenfolge, jeder Eintrag hier und im Backup höchstens einmal:

    1. **inhaltsgleich** (wiederholt, bis nichts mehr dazukommt — Ansprechpartner-Verweise): ein noch freier Eintrag mit demselben
       Anlegedatum, der inhaltsgleich ist, geprüft unter der Annahme «dieser Backup-Eintrag ist dieser Kandidat» (ein Verweis auf sich
       selbst ist damit gleich); zuerst alle Paare mit derselben Nummer über alle Backup-Einträge, erst danach je Backup-Eintrag der freie
       mit der kleinsten Nummer (``_inhaltsgleich``);
    2. **dieselbe Nummer und dasselbe Anlegedatum**, nur wenn das Anlegedatum im Backup dieser Anlage und in dieser Anlage hier je genau
       einmal vorkommt oder Bezeichnung und Kategorie übereinstimmen;
    3. **eindeutiges Merkmal**: Anlegedatum, Bezeichnung und Kategorie kommen unter allen Einträgen des Backups dieser Anlage und unter
       allen Einträgen dieser Anlage hier je genau einmal vor, und der Eintrag hier ist noch frei;
    4. sonst kommt der Backup-Eintrag hinzu (er fehlt in der Antwort).

    Antwort: Nummer im Backup → Nummer hier."""
    out: dict = {}
    frei = set(ez)
    while _inhaltsgleich(eb, ez, gleich, out, frei):                     # 1. inhaltsgleich
        pass
    datum_b, datum_z = Counter(_datum(b) for b in eb.values()), Counter(_datum(z) for z in ez.values())
    for eid in sorted(set(eb) - set(out)):                                # 2. dieselbe Nummer und dasselbe Anlegedatum
        b, z = eb[eid], ez.get(eid)
        if eid in frei and _datum(z) == _datum(b) and (datum_b[_datum(b)] == datum_z[_datum(b)] == 1 or _merkmal(z) == _merkmal(b)):
            out[eid] = eid
            frei.discard(eid)
    merkmal_b, merkmal_z = Counter(_merkmal(b) for b in eb.values()), Counter(_merkmal(z) for z in ez.values())
    nach_merkmal = {_merkmal(z): i for i, z in ez.items()}
    for eid in sorted(set(eb) - set(out)):                                # 3. eindeutiges Merkmal
        m = _merkmal(eb[eid])
        if merkmal_b[m] == merkmal_z[m] == 1 and nach_merkmal[m] in frei:
            out[eid] = nach_merkmal[m]
            frei.discard(nach_merkmal[m])
    return out


def _erkennung(con: sqlite3.Connection, sp: list[str], eb: dict, ez: dict, ok: set) -> dict:
    """Welcher Eintrag dieser Installation ist derselbe wie ein Eintrag des Backups (GF-9; Regel und Grundsatz in ``_erkenne``) — die
    Hülle an der Datenbank: Inhaltsgleichheit über ``_eintrag_gleich``. Antwort: Nummer im Backup → Nummer hier."""
    b1, z1, ids = {k[0]: b for k, b in eb.items()}, {k[0]: z for k, z in ez.items()}, {k[0] for k in eb}
    return _erkenne(b1, z1, lambda eid, i, erkannt: _eintrag_gleich(con, sp, z1[i], b1[eid], ok, erkannt, ez, ids))


#: Verweis auf einen Eintrag des Backups, der hier (noch) nicht wiedererkannt ist — er bekommt beim Zurückholen eine Nummer, die
#: heute keiner kennt; ein Eintrag mit diesem Verweis ist also nicht «gleich».
_NOCH_OFFEN = object()


def _soll_verweis(alt: Any, erkannt: dict, ez: dict, backup_ids: set) -> Any:
    """Der Ansprechpartner-Verweis, wie ihn das Zurückholen setzt: über die Wiedererkennung; ein Eintrag des Backups ohne Treffer hier
    ist noch offen (nie die gleiche Nummer eines anderen Eintrags hier, R2); sonst ein Eintrag dieser Anlage mit derselben Nummer."""
    if alt is None:
        return None
    if alt in erkannt:
        return erkannt[alt]
    if alt in backup_ids:
        return _NOCH_OFFEN
    return alt if (alt,) in ez else None


def _eintrag_gleich(con: sqlite3.Connection, sp: list[str], z: dict, b: dict, ok: set, erkannt: dict, ez: dict, backup_ids: set) -> bool:
    """Gleich = dieselben Daten wie nach einem Zurückholen: Verknüpfungen nur zu Geräten, die es hier gibt, Verweise über die
    Wiedererkennung; Nummer und Zeitstempel der Änderung zählen nicht."""
    soll = {**b, "investition_id": b.get("investition_id") if b.get("investition_id") in ok else None,
            "ansprechpartner_id": _soll_verweis(b.get("ansprechpartner_id"), erkannt, ez, backup_ids)}
    if any(_t._json(z.get(s)) != _t._json(soll.get(s)) for s in sp if s not in ("id", "updated_at")):
        return False
    return _dateien_gleich(con, z["id"], b["id"]) and _links(con, "main", z["id"]) == _links(con, "b", b["id"]) & ok


def _entfaellt(con: sqlite3.Connection, z_id: int, b_id: int, ok: set, invs: dict) -> dict:
    """NM-5: was beim Ersetzen eines Eintrags hier verloren geht — jede Datei, die das Backup nicht oder seltener trägt (Z1),
    Verknüpfungen, die das Backup nicht trägt."""
    dateien = _ueberzaehlig(_dateien(con, "main", z_id), _dateien(con, "b", b_id))
    geraete = sorted(_links(con, "main", z_id) - (_links(con, "b", b_id) & ok))
    return {"dateien": dateien, "verknuepfungen": [getattr(invs.get(i), "bezeichnung", None) or "ein Gerät" for i in geraete]}


def _eintrag_text(e: dict) -> str:
    dateien = f" ({anzahl(e['dateien'], 'Datei', 'Dateien')})" if e["dateien"] else ""
    weg = e.get("entfaellt") or {}
    teile_ = ([f"{anzahl(len(weg['dateien']), 'Datei', 'Dateien')} {_t._liste(weg['dateien'])}"] if weg.get("dateien") else []) + (
        [f"die {'Verknüpfung' if len(weg['verknuepfungen']) == 1 else 'Verknüpfungen'} mit {_t._liste(weg['verknuepfungen'])}"]
        if weg.get("verknuepfungen") else [])
    zahl = len(weg.get("dateien") or []) + len(weg.get("verknuepfungen") or [])
    zusatz = (f" Dabei {'entfällt' if zahl == 1 else 'entfallen'} {' und '.join(teile_)}, "
              f"{'die nur hier steht' if zahl == 1 else 'die nur hier stehen'}." if teile_ else "")
    return {"ersetzt": f"«{e['bezeichnung']}»{dateien}: ersetzt den Eintrag «{e.get('hier_bezeichnung') or e['bezeichnung']}» dieser "
                       f"Installation durch den Stand des Vollbackups.{zusatz}",
            "neu": f"«{e['bezeichnung']}»{dateien}: gibt es in dieser Installation nicht — kommt aus dem Vollbackup hinzu.",
            "gleich": f"«{e['bezeichnung']}»: gleich wie im Vollbackup — nichts zu tun."}[e["zustand"]]


def _i_verknuepfungen(con: sqlite3.Connection, n: int, g: dict) -> list[dict]:
    """Geräte-Verknüpfungen des Backups zu einem Gerät, das es in dieser Anlage nicht gibt — sie entfallen (M-12)."""
    out = []
    sql = ("SELECT e.id, e.bezeichnung, e.investition_id FROM b.infothek_eintraege e WHERE e.anlage_id = ? AND e.investition_id IS NOT "
           "NULL UNION SELECT e.id, e.bezeichnung, l.investition_id FROM b.infothek_investition l JOIN b.infothek_eintraege e ON "
           "e.id = l.infothek_eintrag_id WHERE e.anlage_id = ?")
    for eid, bez, inv in sorted(set(con.execute(sql, (n, n)).fetchall())):
        if inv not in g["ok"]:
            name = getattr(g["invs"].get(inv), "bezeichnung", None) or "ein Gerät"
            art = _t.ANDERES_GERAET if inv in g["z"] else ""
            out.append({"eintrag": eid, "geraet": inv, "text": f"«{bez}»: die Verknüpfung mit «{name}» entfällt — das Gerät gibt es in "
                                                                f"dieser Anlage nicht{art}."})
    return out


def _foto(con: sqlite3.Connection, n: int) -> dict:
    hat_b = con.execute("SELECT COUNT(*) FROM b.anlage_foto WHERE anlage_id = ?", (n,)).fetchone()[0]
    hat_z = con.execute("SELECT COUNT(*) FROM main.anlage_foto WHERE anlage_id = ?", (n,)).fetchone()[0]
    gleich = bool(con.execute("SELECT COUNT(*) FROM b.anlage_foto x JOIN main.anlage_foto y ON x.anlage_id = ? AND y.anlage_id = ? AND "
                              "x.daten IS y.daten AND x.thumbnail IS y.thumbnail AND x.dateiname IS y.dateiname AND x.mime_type IS "
                              "y.mime_type", (n, n)).fetchone()[0])
    if not hat_b:
        zustand, text = "bleibt", ("Das Vollbackup trägt kein Foto der Anlage — das heutige bleibt." if hat_z else None)
    elif gleich:
        zustand, text = "gleich", "Foto der Anlage: gleich wie im Vollbackup."
    else:
        zustand = "ersetzt" if hat_z else "neu"
        text = "Foto der Anlage: das Foto des Vollbackups ersetzt das heutige." if hat_z else "Foto der Anlage: kommt aus dem Vollbackup."
    return {"zustand": zustand, "text": text}


def _i_plan(con: sqlite3.Connection, n: int) -> dict:
    g = _t._geraete(con, n)
    ok = set(g["ok"])
    sp = _t._gemeinsam(con, "infothek_eintraege")
    eb = _t._zeilen(con, "b", "infothek_eintraege", sp, "anlage_id = ?", (n,), ("id",))
    ez = _t._zeilen(con, "main", "infothek_eintraege", sp, "anlage_id = ?", (n,), ("id",))
    erkannt = _erkennung(con, sp, eb, ez, ok)
    backup_ids = {k[0] for k in eb}
    eintraege = []
    for (eid,), b in sorted(eb.items()):
        hier = erkannt.get(eid)
        dateien = con.execute("SELECT COUNT(*) FROM b.infothek_dateien WHERE eintrag_id = ?", (eid,)).fetchone()[0]
        e = {"id": eid, "hier": hier, "bezeichnung": b.get("bezeichnung"), "kategorie": b.get("kategorie"), "dateien": dateien,
             "hier_bezeichnung": None if hier is None else ez[(hier,)].get("bezeichnung"),
             "zustand": "neu" if hier is None else ("gleich" if _eintrag_gleich(con, sp, ez[(hier,)], b, ok, erkannt, ez, backup_ids)
                                                    else "ersetzt")}
        if e["zustand"] == "ersetzt":
            e["entfaellt"] = _entfaellt(con, hier, eid, ok, g["invs"])
        eintraege.append({**e, "text": _eintrag_text(e)})
    bleiben = [{"id": eid, "bezeichnung": z.get("bezeichnung"),
                "text": f"«{z.get('bezeichnung')}»: steht nicht im Vollbackup und bleibt, wie er ist."}
               for (eid,), z in sorted(ez.items()) if eid not in erkannt.values()]
    return {"eintraege": eintraege, "bleiben": bleiben, "verknuepfungen_entfallen": _i_verknuepfungen(con, n, g),
            "foto": _foto(con, n), "geraete": g, "erkannt": erkannt}


def _i_vorschau(lg: _t._Lage) -> dict:
    con = _t._verbinde(lg.ziel_db_pfad, lg.p.db)
    try:
        plan = _i_plan(con, lg.n)
    finally:
        con.close()
    zahl = sum(1 for e in plan["eintraege"] if e["zustand"] != "gleich")
    foto = plan["foto"]["zustand"] in ("ersetzt", "neu")
    text = (f"Zurückgeholt {'wird' if zahl == 1 else 'werden'} {anzahl(zahl, 'Infothek-Eintrag', 'Infothek-Einträge')}"
            f"{' und das Foto der Anlage' if foto else ''}; Einträge, die du nach dem Vollbackup angelegt hast, bleiben."
            if zahl or foto else "Die Infothek und das Foto dieser Anlage sind gleich wie im Vollbackup — es gibt nichts zurückzuholen.")
    return {**{k: v for k, v in plan.items() if k not in ("geraete", "erkannt")}, "text": text}


def _i_eintrag_schreiben(con: sqlite3.Connection, schreib: Any, lg: _t._Lage, e: dict, ok: set, nummern: dict) -> bool:
    eid = e["id"]
    ersatz: dict[str, Any] = {}
    if e["zustand"] == "ersetzt":                       # derselbe Eintrag behält seine Nummer hier (auch eine neu vergebene)
        hier = e["hier"]
        con.execute("DELETE FROM main.infothek_dateien WHERE eintrag_id = ?", (hier,))
        con.execute("DELETE FROM main.infothek_investition WHERE infothek_eintrag_id = ?", (hier,))
        con.execute("DELETE FROM main.infothek_eintraege WHERE id = ?", (hier,))
        ersatz["id"] = hier
    inv = con.execute("SELECT investition_id FROM b.infothek_eintraege WHERE id = ?", (eid,)).fetchone()[0]
    ersatz["investition_id"] = inv if inv in ok else None
    ersatz["ansprechpartner_id"] = None                  # nach allen Einträgen gesetzt (``_i_ansprechpartner``)
    nummern[eid], neu = _t._kopiere(con, schreib, "infothek_eintraege", eid, ersatz, lg.neue_nummern)
    return neu


def _i_kinder(con: sqlite3.Connection, schreib: Any, lg: _t._Lage, eid: int, ok: set, nummern: dict) -> int:
    neu = 0
    for (did,) in con.execute("SELECT id FROM b.infothek_dateien WHERE eintrag_id = ? ORDER BY id", (eid,)).fetchall():
        neu += _t._kopiere(con, schreib, "infothek_dateien", did, {"eintrag_id": nummern[eid]}, lg.neue_nummern)[1]
    for lid, inv in con.execute("SELECT id, investition_id FROM b.infothek_investition WHERE infothek_eintrag_id = ? ORDER BY id",
                                (eid,)).fetchall():
        if inv in ok:
            neu += _t._kopiere(con, schreib, "infothek_investition", lid, {"infothek_eintrag_id": nummern[eid]}, lg.neue_nummern)[1]
    return neu


def _i_ansprechpartner(con: sqlite3.Connection, n: int, nummern: dict, erkannt: Optional[dict] = None) -> int:
    """``ansprechpartner_id`` der geschriebenen Einträge: über die neuen Nummern bzw. die Wiedererkennung; ein Verweis auf einen
    Eintrag, der weder geschrieben wurde noch in dieser Anlage steht, entfällt. Antwort: Zahl der entfallenen Verweise."""
    entfallen = 0
    karte = {**(erkannt or {}), **nummern}
    for eid, ziel in nummern.items():
        alt = con.execute("SELECT ansprechpartner_id FROM b.infothek_eintraege WHERE id = ?", (eid,)).fetchone()[0]
        if alt is None:
            continue
        neu = karte.get(alt)
        if neu is None and con.execute("SELECT 1 FROM main.infothek_eintraege WHERE id = ? AND anlage_id = ?", (alt, n)).fetchone():
            neu = alt
        entfallen += neu is None
        con.execute("UPDATE main.infothek_eintraege SET ansprechpartner_id = ? WHERE id = ?", (neu, ziel))
    return entfallen


def _i_schreiben(con: sqlite3.Connection, lg: _t._Lage, plan: dict) -> dict:
    schreib = SimpleNamespace(con=con, meta=lg.meta)
    ok, nummern = set(plan["geraete"]["ok"]), {}
    neu_nummeriert = 0
    for e in plan["eintraege"]:
        if e["zustand"] != "gleich":
            neu_nummeriert += _i_eintrag_schreiben(con, schreib, lg, e, ok, nummern)
    for eid in list(nummern):
        neu_nummeriert += _i_kinder(con, schreib, lg, eid, ok, nummern)
    entfallen = _i_ansprechpartner(con, lg.n, nummern, plan["erkannt"])
    if plan["foto"]["zustand"] in ("ersetzt", "neu"):
        con.execute("DELETE FROM main.anlage_foto WHERE anlage_id = ?", (lg.n,))
        spalten = rueckspiel._einfuege_spalten(schreib, "anlage_foto")
        con.execute(f'INSERT INTO main.anlage_foto ({rueckspiel._q(spalten)}) SELECT {rueckspiel._q(spalten)} FROM b.anlage_foto '
                    f'WHERE anlage_id = ?', (lg.n,))
    return {"eintraege": len(nummern), "nummern": {str(k): v for k, v in nummern.items()}, "neu_nummeriert": neu_nummeriert,
            "ansprechpartner_entfallen": entfallen, "foto": plan["foto"]["zustand"]}
