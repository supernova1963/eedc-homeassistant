"""Vollbackup S2 — eine hochgeladene Datei prüfen (Bauplan «Vollbackup» Fassung 2, 7.12.2026, §4, §5 S2; B-3, B-6, B-7, M-1).

**Datei** (``pruefe_datei``, vor der Bühne; jede Ablehnung im Klartext als ``Abgelehnt``, technische Angaben im Feld ``technisch``):

* **Lesefehler sind Ablehnungen, nie ein Absturz** (Nacharbeit Nr. 2): jedes Mitglied wird über ``lies_json`` bzw. ``lies_stuecke``
  gelesen; ``DATEI_FEHLER`` (beschädigtes ZIP, gekippte Bits im Entpacken, abgeschnittene Daten, falsche Zeichenkodierung, kein JSON)
  werden dort zur Ablehnung «beschädigt» mit dem Mitglied in ``technisch``. Ein Programmfehler im eigenen Code fällt weiter auf.
* **Größen-Deckel je Mitglied** (Nacharbeit Nr. 4): Kopf ``DECKEL_KOPF``, ``einstellungen.json`` ``DECKEL_EINSTELLUNGEN``, jede Zeile
  eines Tabellen-Mitglieds ``DECKEL_ZEILE`` (``buehne.py``) — gemessen an Backups aller Kopien (Bericht S2, Nacharbeit) mit großem Abstand.
* **Liste der Mitglieder:** ein Name doppelt oder ein Eintrag, der ein Verweis (Symlink) ist ⇒ Ablehnung.
* ZIP lesbar, ``inhalt.json`` vorhanden und **letztes** Mitglied, ``vollstaendig`` wahr; ``format`` = ``eedc-backup`` — ein
  **Diagnose-Paket** wird abgelehnt; ``format_version`` = die des Codes (neuer ⇒ «erst eedc aktualisieren»).
* **Form des Kopfs** (``pruefe_kopf_form``) vor jeder weiteren Prüfung: jeder Schlüssel, den Prüfung, Bühne und Vorschau lesen, in
  seiner Art (Anlagen mit ganzzahliger Nummer, Tabellen mit Prüfsumme und Zeilenzahl, Migrationen als Namen, Zeitzone als Objekt …).
* **Mitglieder nur nach festem Muster** (§3.3, GE-9): ``inhalt.json`` · ``einstellungen.json`` · ``tabellen/<t>.json`` mit ``t`` im
  Backup-Register · ``dateien/<t>/<nummer>/<spalte>`` mit einer BLOB-Spalte · ``dateien/sicherung-sensoruebernahme/<name>`` nach
  ``sichern.SICHERUNG_MUSTER`` und ``name == Path(name).name``. Alles andere wird nie gelesen und steht in ``uebersprungen``; ein
  Tabellen-Mitglied, das der Kopf nicht nennt, ist eine Ablehnung.
* **Prüfsummen** (SHA-256 und Länge) jedes Mitglieds des Kopfs. **Migrationsnamen** (O-1, M-1). **Zeitzone** (B-6, GF-11 «ablehnen»):
  gleiche Zone oder gleicher UTC-Abstand am 1.1. **und** 1.7. jedes Jahres des Backups; ohne bestimmbare Zone Ablehnung mit dem Weg.

**Ziel** (``lage``, ``kollisionen``, ``pruefe_migrationen_ziel``; die Vorschau ruft sie gegen den Stand der Ziel-Datenbank): Identität und
Lagen (B-7, GE-6: Nummer **und** ``created_at``; «alle» nur in eine leere Installation), Nummern (B-3, GE-5; Protokolle und ``migrations``
ausgenommen), Migrationsstand im Ziel (M-1).

**Bezeichnungen der Oberfläche** stehen wörtlich wie in ``eedc/frontend/src`` (``VOLLBACKUP_EINE``: die Auswahl «Diese Anlage» in
``components/backup/VollbackupHerunterladen.tsx``, seit S6).

Schwesterdateien: ``buehne.py`` (lädt die geprüfte Datei), ``vorschau.py`` (Vorschau gegen das Ziel), ``sichern.py`` (Format).
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import stat
import zipfile
import zlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePosixPath
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo

from backend.services.diagnose_paket import register as reg
from backend.services.vollbackup import sichern

_TABELLE = re.compile(r"^tabellen/([a-z_]+)\.json$")
_DATEI = re.compile(r"^dateien/([a-z_]+)/(\d+)/([a-z_]+)$")
SICHERUNG_PRAEFIX = "dateien/sicherung-sensoruebernahme/"
_STUECK = 1 << 20
#: Größen-Deckel (Nacharbeit Nr. 4). Gemessen an Backups aller sechs Kopien (``groessen_messen.py``, 7.12.2026): Kopf höchstens
#: 18,5 KB (lab-2026-12-04 «alle»), ``einstellungen.json`` 84,5 KB (ebd.), längste Tabellenzeile 19,4 KB (``korrekturprofile``,
#: prod). Die Deckel liegen beim 100- bis 400-Fachen: Platz für viele Anlagen, Kanäle und Einstellungen, aber kein Speicherschub
#: aus einer kleinen Datei (300 MB Leerraum in einer 0,46-MB-Datei trieben den Speicher sonst um 0,6 bis 1 GB).
DECKEL_KOPF = 4 << 20
DECKEL_EINSTELLUNGEN = 8 << 20
DECKEL_ZEILE = 8 << 20
#: Fehler einer beschädigten oder fremden Datei beim Lesen eines Mitglieds (``zlib.error``: ein gekipptes Bit im Entpacken).
DATEI_FEHLER = (zipfile.BadZipFile, zlib.error, EOFError, UnicodeDecodeError, ValueError)
#: Tabellen ohne Nummern-Prüfung (B-3/E-3): die Protokolle werden geleert, nicht zurückgespielt oder neu eingefügt; ``migrations``
#: trägt Namen (M-1).
OHNE_NUMMERN_PRUEFUNG = frozenset({"activity_log", "data_provenance_log", "migrations"})
#: Wege und Bezeichnungen der Oberfläche (wörtlich, ``eedc/frontend/src``).
WEG_ZEITZONE = ("Home Assistant: Einstellungen → System → Allgemein → Zeitzone; Standalone: die Umgebungsvariable TZ in der "
                "docker-compose.yml")
#: Ein Vollbackup einer Anlage — Auswahl «Diese Anlage» unter «Vollbackup herunterladen» (``components/backup/VollbackupHerunterladen.tsx``).
VOLLBACKUP_EINE = "Vollbackup „Diese Anlage“"
#: Das JSON-Backup entfällt mit 4.3.7 (Entscheid Gernot 8.12.2026); eine solche Datei landet beim Prüfen als «keine ZIP-Datei».
SATZ_JSON_ALT = "Ein JSON-Backup aus eedc bis 4.3.6 lässt sich ab eedc 4.3.7 nicht mehr einspielen."
#: Die Wahl im Wiederherstellen-Dialog (``components/backup/WiederherstellenDialog.tsx``), die bei belegten Nummern bleibt (S6, Frage 2).
KNOPF_TEILE = "Einzelne Teile zurückholen"


class Abgelehnt(Exception):
    """Die Datei kann nicht zurückgespielt werden — ``gruende`` je ``{code, text[, technisch]}``, ``text`` in Anwender-Sprache."""

    def __init__(self, gruende: list[dict]):
        super().__init__("; ".join(g["code"] for g in gruende))
        self.gruende = gruende


def grund(code: str, text: str, *, technisch: Any = None, **mehr: Any) -> dict:
    out = {"code": code, "text": text, **mehr}
    if technisch is not None:
        out["technisch"] = technisch
    return out


def _ab(code: str, text: str, *, technisch: Any = None, **mehr: Any) -> Abgelehnt:
    return Abgelehnt([grund(code, text, technisch=technisch, **mehr)])


def anzahl(n: int, einzahl: str, mehrzahl: str) -> str:
    """«1 Stunde», «2 Stunden» — keine Klammer-Plurale in Texten für Anwender."""
    return f"{n} {einzahl if n == 1 else mehrzahl}"


BESCHAEDIGT = "Die Datei ist beschädigt und lässt sich nicht vollständig lesen — lade sie erneut herunter bzw. kopiere sie erneut."


def beschaedigt(mitglied: str, grund_: str) -> Abgelehnt:
    return _ab("beschaedigt", BESCHAEDIGT, technisch={"mitglied": mitglied, "grund": grund_})


def zu_gross(mitglied: str, deckel: int) -> Abgelehnt:
    return _ab("zu_gross", "Die Datei enthält einen Teil, der für ein eedc-Vollbackup viel zu groß ist — sie ist kein Vollbackup dieser "
                           "Art oder wurde verändert.", technisch={"mitglied": mitglied, "deckel_bytes": deckel})


# ─── Mitglieder lesen ────────────────────────────────────────────────────────────────────────────────────────────

def lies_json(zf: zipfile.ZipFile, name: str, deckel: int) -> Any:
    """Ein JSON-Mitglied mit Deckel; ein Lesefehler oder kein JSON ⇒ «beschädigt»."""
    if zf.getinfo(name).file_size > deckel:
        raise zu_gross(name, deckel)
    try:
        with zf.open(name) as f:
            roh = f.read(deckel + 1)
        if len(roh) > deckel:
            raise zu_gross(name, deckel)
        return json.loads(roh)
    except DATEI_FEHLER as e:
        raise beschaedigt(name, type(e).__name__) from e


def lies_stuecke(zf: zipfile.ZipFile, name: str, ziel: Callable[[bytes], None]) -> None:
    """Ein Mitglied stückweise an ``ziel``; ein Lesefehler ⇒ «beschädigt»."""
    try:
        with zf.open(name) as f:
            while stueck := f.read(_STUECK):
                ziel(stueck)
    except DATEI_FEHLER as e:
        raise beschaedigt(name, type(e).__name__) from e


def _pruefe_liste(zf: zipfile.ZipFile) -> None:
    """Kein Name doppelt, kein Verweis-Eintrag (Symlink)."""
    namen = [i.filename for i in zf.infolist()]
    doppelt = sorted({n for n in namen if namen.count(n) > 1})
    if doppelt:
        raise _ab("doppelt", "Die Datei enthält Teile doppelt — ein eedc-Vollbackup hat das nie; sie wurde verändert.",
                  technisch={"mitglieder": doppelt})
    verweise = [i.filename for i in zf.infolist() if stat.S_ISLNK(i.external_attr >> 16)]
    if verweise:
        raise _ab("verweis", "Die Datei enthält Verweise auf andere Dateien — ein eedc-Vollbackup hat das nie; sie wurde verändert.",
                  technisch={"mitglieder": verweise})


# ─── Kopf ────────────────────────────────────────────────────────────────────────────────────────────────────────

DIAGNOSE_PAKET = ("Das ist ein Diagnose-Paket, kein Vollbackup — ein Diagnose-Paket lässt sich nicht zurückspielen.")
KEIN_BACKUP = "Die Datei ist kein eedc-Vollbackup."


def _kopf_lesen(zf: zipfile.ZipFile) -> dict:
    namen = zf.namelist()
    if "inhalt.json" not in namen:
        if "lage.json" in namen:
            raise _ab("diagnose_paket", DIAGNOSE_PAKET)
        raise _ab("unvollstaendig", "Die Datei ist kein vollständiges eedc-Vollbackup — vermutlich wurde sie beim Herunterladen oder "
                                    "Kopieren abgeschnitten.")
    kopf = lies_json(zf, "inhalt.json", DECKEL_KOPF)
    if not isinstance(kopf, dict):
        raise _ab("kein_backup", KEIN_BACKUP, technisch={"kopf": type(kopf).__name__})
    return kopf


def _pruefe_format(kopf: dict, namen: list[str]) -> None:
    if kopf.get("format") == "eedc-diagnose" or "lage.json" in namen:
        raise _ab("diagnose_paket", DIAGNOSE_PAKET)
    if kopf.get("format") != sichern.FORMAT:
        raise _ab("kein_backup", KEIN_BACKUP, technisch={"format": str(kopf.get("format"))[:40]})
    version = kopf.get("format_version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise _ab("format_unbekannt", "Das Format der Datei kennt diese eedc-Version nicht.")
    if version > sichern.FORMAT_VERSION:
        raise _ab("format_neuer", "Das Vollbackup stammt aus einer neueren eedc-Version. Aktualisiere eedc zuerst und lade die Datei "
                                  "dann erneut hoch.", technisch={"format_version": version, "kennt": sichern.FORMAT_VERSION})
    if namen[-1] != "inhalt.json" or kopf.get("vollstaendig") is not True:
        raise _ab("unvollstaendig", "Die Datei ist kein vollständiges eedc-Vollbackup — vermutlich wurde das Sichern abgebrochen "
                                    "oder die Datei abgeschnitten.")


def _ist_zahl(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _text_oder_leer(v: Any) -> bool:
    return v is None or isinstance(v, str)


def _ist_zeit(v: Any) -> bool:
    try:
        datetime.fromisoformat(v)
    except (TypeError, ValueError):
        return False
    return True


def _anlage_ok(a: Any) -> bool:
    return (isinstance(a, dict) and _ist_zahl(a.get("id")) and all(_text_oder_leer(a.get(k)) for k in
            ("name", "created_at", "erster_tag", "letzter_tag")) and isinstance(a.get("letzte_stunde_je_kanal", {}), dict)
            and all(v is None or _ist_zahl(v) or isinstance(v, float) for v in a.get("letzte_stunde_je_kanal", {}).values()))


def _summe_ok(s: Any, mit_zeilen: bool) -> bool:
    return (isinstance(s, dict) and isinstance(s.get("sha256"), str) and _ist_zahl(s.get("bytes"))
            and (not mit_zeilen or _ist_zahl(s.get("zeilen"))))


def _liste_von(v: Any, pruef: Callable[[Any], bool]) -> bool:
    return isinstance(v, list) and all(pruef(x) for x in v)


#: Form des Kopfs: Schlüssel → Prüfung (was Prüfung, Bühne und Vorschau lesen). Fehlt ein Schlüssel, gilt der Wert ``None``.
_KOPF_FORM: dict[str, Callable[[Any], bool]] = {
    "umfang": lambda v: v in ("alle", "anlage"),
    "erstellt": _ist_zeit,
    "eedc_version": _text_oder_leer,
    "installation": _text_oder_leer,
    "zeitzone": lambda v: isinstance(v, dict) and _text_oder_leer(v.get("iana")),
    "anlagen": lambda v: _liste_von(v, _anlage_ok) and len(v) > 0,
    "tabellen": lambda v: isinstance(v, dict) and all(isinstance(t, str) and _summe_ok(s, True) for t, s in v.items()),
    "einstellungen": lambda v: _summe_ok(v, False),
    "dateien": lambda v: v is None or (isinstance(v, dict) and all(_summe_ok(s, False) for s in v.values())),
    "migrationen": lambda v: _liste_von(v, lambda x: isinstance(x, str)),
    "zugang_entfernt": lambda v: v is None or _liste_von(v, lambda x: isinstance(x, dict) and isinstance(x.get("ort"), str)),
    "sicherungen_ausgelassen": lambda v: v is None or _liste_von(v, lambda x: isinstance(x, dict) and isinstance(x.get("name"), str)),
}


def pruefe_kopf_form(kopf: dict) -> None:
    """Jeder Schlüssel, den Prüfung, Bühne und Vorschau lesen, in seiner Art — sonst «kein Vollbackup» (Nacharbeit Nr. 2, Nr. 6)."""
    falsch = sorted(k for k, pruef in _KOPF_FORM.items() if not pruef(kopf.get(k)))
    if falsch:
        raise _ab("kein_backup", "Die Datei ist kein eedc-Vollbackup dieser Art — ihr Inhalts-Kopf ist unvollständig oder verändert.",
                  technisch={"kopf_schluessel": falsch})


# ─── Mitglieder ──────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class Mitglieder:
    tabellen: dict = field(default_factory=dict)          # Tabelle → Mitglied
    dateien: set = field(default_factory=set)              # BLOB-Mitglieder
    sicherungen: list = field(default_factory=list)        # Mitglieder der Sicherungen der Sensor-Übernahme
    uebersprungen: list = field(default_factory=list)      # {name, grund}


def _ist_sicherung(name: str) -> bool:
    rest = name[len(SICHERUNG_PRAEFIX):]
    return PurePosixPath(rest).name == rest and bool(sichern.SICHERUNG_MUSTER.match(rest))


def _ist_blob(name: str, register: dict) -> bool:
    m = _DATEI.match(name)
    if m is None or m.group(1) not in register:
        return False
    sp = register[m.group(1)].spalten.get(m.group(3))
    return sp is not None and sp.blob


def ordne_mitglieder(namen: list[str]) -> Mitglieder:
    """Jedes Mitglied nach festem Muster einordnen; was keinem folgt, wird nie gelesen (``uebersprungen``)."""
    register = reg.backup_register()
    out = Mitglieder()
    for n in namen:
        m = _TABELLE.match(n)
        if n in ("inhalt.json", "einstellungen.json"):
            continue
        if m is not None and m.group(1) in register:
            out.tabellen[m.group(1)] = n
        elif _ist_blob(n, register):
            out.dateien.add(n)
        elif n.startswith(SICHERUNG_PRAEFIX) and _ist_sicherung(n):
            out.sicherungen.append(n)
        else:
            out.uebersprungen.append({"name": n, "grund": "name"})
    return out


def _summe(zf: zipfile.ZipFile, name: str) -> tuple[str, int]:
    h, zahl = hashlib.sha256(), [0]

    def nimm(stueck: bytes) -> None:
        h.update(stueck)
        zahl[0] += len(stueck)

    lies_stuecke(zf, name, nimm)
    return h.hexdigest(), zahl[0]


def _erwartet(kopf: dict) -> dict[str, dict]:
    """Mitglied → ``{sha256, bytes}`` nach dem Kopf (Tabellen, Einstellungen, Dateien)."""
    out = {f"tabellen/{t}.json": s for t, s in kopf["tabellen"].items()}
    out["einstellungen.json"] = kopf["einstellungen"]
    out.update(kopf.get("dateien") or {})
    return out


def pruefe_summen(zf: zipfile.ZipFile, kopf: dict, mitglieder: Mitglieder) -> None:
    """SHA-256 und Länge jedes Mitglieds, das der Kopf nennt; ein fehlendes, fremdes oder abweichendes ⇒ ``Abgelehnt``. Ein
    Tabellen-Mitglied, das der Kopf nicht nennt ⇒ ``Abgelehnt``; ein Datei-Mitglied ohne Kopf-Eintrag wird übersprungen."""
    vorhanden = set(zf.namelist())
    erlaubt = set(mitglieder.tabellen.values()) | mitglieder.dateien | set(mitglieder.sicherungen) | {"einstellungen.json"}
    erwartet = _erwartet(kopf)
    fremd = sorted(n for n in erwartet if n not in erlaubt)
    if fremd:
        raise _ab("kein_backup", "Die Datei nennt Teile, die ein eedc-Vollbackup nicht hat — sie wurde verändert.",
                  technisch={"mitglieder": fremd})
    fehlt = sorted(n for n in erwartet if n not in vorhanden)
    if fehlt:
        raise _ab("unvollstaendig", "Der Datei fehlen Teile, die ihr Inhalts-Kopf nennt — sie ist unvollständig.",
                  technisch={"mitglieder": fehlt})
    ohne_kopf = sorted(n for n in mitglieder.tabellen.values() if n not in erwartet)
    if ohne_kopf:
        raise _ab("kein_backup", "Die Datei enthält Tabellen, die ihr Inhalts-Kopf nicht nennt — sie wurde verändert.",
                  technisch={"mitglieder": ohne_kopf})
    for name, soll in sorted(erwartet.items()):
        sha, n = _summe(zf, name)
        if sha != soll["sha256"] or n != soll["bytes"]:
            raise beschaedigt(name, "pruefsumme")
    for n in sorted(mitglieder.dateien - set(erwartet)):
        mitglieder.dateien.discard(n)
        mitglieder.uebersprungen.append({"name": n, "grund": "nicht_im_kopf"})
    for n in [n for n in mitglieder.sicherungen if n not in erwartet]:
        mitglieder.sicherungen.remove(n)
        mitglieder.uebersprungen.append({"name": n, "grund": "nicht_im_kopf"})


# ─── Migrationen (Code) und Zeitzone ─────────────────────────────────────────────────────────────────────────────

def pruefe_migrationen_code(kopf: dict) -> None:
    """O-1/M-1: kennt der Code dieser Installation einen Namen des Backups nicht, ist das Backup neuer."""
    unbekannt = sorted(set(kopf["migrationen"]) - set(sichern.migrationsnamen_des_codes()))
    if unbekannt:
        raise _ab("neuer_als_installation", "Das Vollbackup stammt aus einer neueren eedc-Version als diese Installation. Aktualisiere "
                                            "eedc zuerst und lade die Datei dann erneut hoch.",
                  technisch={"eedc_version": kopf.get("eedc_version"), "migrationen": unbekannt})


def jahre_des_backups(kopf: dict) -> list[int]:
    """Die Jahre der gesicherten Tage (erster Tag je Anlage) bis zum Jahr des Sicherns."""
    bis = datetime.fromisoformat(kopf["erstellt"]).year
    von = bis
    for a in kopf["anlagen"]:
        for k in ("erster_tag", "letzter_tag"):
            if isinstance(a.get(k), str) and a[k][:4].isdigit():
                von = min(von, int(a[k][:4]))
    return list(range(von, bis + 1))


def _abstaende(iana: str, jahre: list[int]) -> Optional[list]:
    try:
        zone = ZoneInfo(iana)
    except Exception:  # noqa: BLE001 — unbekannter Name ⇒ nicht vergleichbar
        return None
    return [datetime(j, m, 1, 12, tzinfo=zone).utcoffset() for j in jahre for m in (1, 7)]


def pruefe_zeitzone(backup_tz: Optional[dict], ziel_tz: Optional[dict], jahre: list[int]) -> dict:
    """B-6: ``{"gleich", "art", "backup", "ziel"}`` — ``art`` ``gleiche_zone`` · ``gleicher_abstand`` · ``anders`` ·
    ``unbestimmt`` (eine Seite ohne bestimmbare Zone)."""
    a = (backup_tz or {}).get("iana") if isinstance(backup_tz, dict) else None
    b = (ziel_tz or {}).get("iana") if isinstance(ziel_tz, dict) else None
    out = {"gleich": False, "art": "anders", "backup": a, "ziel": b}
    oa = _abstaende(a, jahre) if a else None
    ob = _abstaende(b, jahre) if b else None
    if oa is None or ob is None:
        out["art"] = "unbestimmt"
    elif a == b:
        out.update(gleich=True, art="gleiche_zone")
    elif oa == ob:
        out.update(gleich=True, art="gleicher_abstand")
    return out


def zeitzone_ablehnung(z: dict) -> Abgelehnt:
    if z["art"] == "unbestimmt":
        teile = []
        if z["backup"] is None or _abstaende(z["backup"], [2026]) is None:
            teile.append("der gesicherten Installation (die Datei nennt keine Zeitzone, die eedc kennt)")
        if z["ziel"] is None or _abstaende(z["ziel"], [2026]) is None:
            teile.append("dieser Installation")
        return _ab("zeitzone_unbestimmt",
                   f"eedc kann die Zeitzone {' und '.join(teile)} nicht bestimmen und deshalb nicht prüfen, ob dieselben Werte hier "
                   f"dieselben Tageswerte ergeben. Stelle die Zeitzone ein ({WEG_ZEITZONE}) — bei der gesicherten Installation vor dem "
                   f"Sichern — und lade die Datei danach erneut hoch.", zeitzone=z)
    return _ab("zeitzone", f"Das Vollbackup stammt aus einer Installation mit der Zeitzone «{z['backup']}», diese Installation läuft mit "
                           f"«{z['ziel']}». eedc teilt die Tage nach der Uhr der Installation — mit einer anderen Zeitzone zeigten "
                           f"dieselben Werte andere Tageswerte. Stelle zuerst die Zeitzone dieser Installation auf «{z['backup']}» ein "
                           f"({WEG_ZEITZONE}) und lade die Datei danach erneut hoch.", zeitzone=z)


# ─── Datei ───────────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class Pruefung:
    kopf: dict
    mitglieder: Mitglieder
    zeitzone: dict


def _oeffne(pfad) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(pfad)
    except (zipfile.BadZipFile, OSError, EOFError, ValueError) as e:
        raise _ab("kein_zip", f"Die Datei ist kein vollständiges eedc-Vollbackup (keine lesbare ZIP-Datei) — vermutlich wurde sie "
                              f"beim Herunterladen oder Kopieren abgeschnitten. {SATZ_JSON_ALT}",
                  technisch={"grund": type(e).__name__}) from e


def pruefe_datei(pfad, *, ziel_zeitzone: Optional[dict] = None) -> Pruefung:
    """Die ganze Datei-Prüfung (im Thread); ``ziel_zeitzone`` Standard ``laufzeit.zeitzone()`` des Prozesses."""
    from backend.core.laufzeit import zeitzone

    with _oeffne(pfad) as zf:
        _pruefe_liste(zf)
        kopf = _kopf_lesen(zf)
        namen = zf.namelist()
        _pruefe_format(kopf, namen)
        pruefe_kopf_form(kopf)
        mitglieder = ordne_mitglieder(namen)
        pruefe_summen(zf, kopf, mitglieder)
    pruefe_migrationen_code(kopf)
    z = pruefe_zeitzone(kopf["zeitzone"], ziel_zeitzone if ziel_zeitzone is not None else zeitzone(), jahre_des_backups(kopf))
    if not z["gleich"]:
        raise zeitzone_ablehnung(z)
    return Pruefung(kopf, mitglieder, z)


# ─── Ziel: Identität und Lagen (B-7) ─────────────────────────────────────────────────────────────────────────────

def _datum(created_at: Any) -> str:
    try:
        return datetime.fromisoformat(str(created_at)).strftime("%d.%m.%Y")
    except ValueError:
        return str(created_at)


def _alle(kopf: dict, weitere: int) -> dict:
    if weitere:
        return {"code": "alle_in_belegte", "anlage_id": None, "ersetzt": None, "weitere": weitere, "bestaetigung": False, "text": None,
                "ablehnung": grund("alle_in_belegte", f"Ein Vollbackup aller Anlagen lässt sich nur in eine Installation ohne Anlage "
                                                      f"zurückspielen; diese Installation hat {anzahl(weitere, 'Anlage', 'Anlagen')}. "
                                                      f"Einzelne Anlagen spielst du aus einem "
                                                      f"{VOLLBACKUP_EINE} zurück.")}
    n = len(kopf["anlagen"])
    return {"code": "leer", "anlage_id": None, "ersetzt": None, "weitere": 0, "bestaetigung": False,
            "text": f"Diese Installation hat noch keine Anlage — das Vollbackup wird mit {anzahl(n, 'Anlage', 'Anlagen')} übernommen."}


def lage(kopf: dict, ziel_anlagen: list[dict]) -> dict:
    """B-7/GE-6: die Ziel-Lage. ``ziel_anlagen`` je ``{id, name, created_at}``. Antwort ``{code, text, anlage_id,
    ersetzt, weitere, bestaetigung, ablehnung?}``."""
    weitere = len(ziel_anlagen)
    if kopf.get("umfang") == "alle":
        return _alle(kopf, weitere)
    a = kopf["anlagen"][0]
    if not weitere:
        return {"code": "leer", "anlage_id": a["id"], "ersetzt": None, "weitere": 0, "bestaetigung": False,
                "text": f"Diese Installation hat noch keine Anlage — die Anlage «{a['name']}» wird mit allen Daten übernommen."}
    gleiche_nummer = next((z for z in ziel_anlagen if z["id"] == a["id"]), None)
    andere = weitere - (gleiche_nummer is not None)
    if gleiche_nummer is None:
        return {"code": "neue_anlage_bei_weiteren", "anlage_id": a["id"], "ersetzt": None, "weitere": andere,
                "bestaetigung": False, "text": f"Die Anlage «{a['name']}» kommt als weitere Anlage hinzu; die Anlagen, die es hier "
                                               f"schon gibt, bleiben unverändert."}
    if str(gleiche_nummer["created_at"]) != str(a.get("created_at")):
        return {"code": "andere_anlage_gleiche_nummer", "anlage_id": a["id"], "ersetzt": gleiche_nummer, "weitere": andere,
                "bestaetigung": True,
                "text": f"Die Anlage im Vollbackup («{a['name']}», angelegt am {_datum(a.get('created_at'))}) ist nicht die Anlage "
                        f"«{gleiche_nummer['name']}» dieser Installation (angelegt am {_datum(gleiche_nummer['created_at'])}), "
                        f"trägt aber dieselbe Nummer. Zurückspielen ersetzte «{gleiche_nummer['name']}» mit allen Daten — das musst "
                        f"du eigens bestätigen."}
    if andere:
        return {"code": "ersetzen_bei_weiteren", "anlage_id": a["id"], "ersetzt": gleiche_nummer, "weitere": andere,
                "bestaetigung": False, "text": f"Die Anlage «{gleiche_nummer['name']}» wird durch den Stand des Vollbackups ersetzt; "
                                               f"die übrigen Anlagen dieser Installation bleiben unverändert."}
    return {"code": "einzige_ersetzen", "anlage_id": a["id"], "ersetzt": gleiche_nummer, "weitere": 0, "bestaetigung": False,
            "text": f"Die Anlage «{gleiche_nummer['name']}» dieser Installation wird durch den Stand des Vollbackups ersetzt. Die "
                    f"Einstellungen der Installation (MQTT-Broker, Verbindung zu Home Assistant, PIN) bleiben."}


ERSETZEN = frozenset({"einzige_ersetzen", "ersetzen_bei_weiteren", "andere_anlage_gleiche_nummer"})


# ─── Ziel: Nummern (B-3) ─────────────────────────────────────────────────────────────────────────────────────────

def _ids(con: sqlite3.Connection, t: str) -> set:
    return {r[0] for r in con.execute(f'SELECT "id" FROM "{t}"')}


def _ids_der_anlage(ziel: sqlite3.Connection, db: dict, anlage_id: int) -> dict[str, set]:
    """Nummern je Tabelle, die das Ersetzen der Anlage im Ziel frei machte (Filter des Backups, ``sichern._Filter``)."""
    register = reg.backup_register()
    f = sichern._Filter(ziel, db, anlage_id, register)
    out = {}
    for t, tab in register.items():
        if t in OHNE_NUMMERN_PRUEFUNG or t not in db or "id" not in db[t]:
            continue
        out[t] = {r[0] for blk in f.abfragen(t, tab, ['"id"']) for r in blk}
    return out


def kollisionen(buehne: sqlite3.Connection, ziel: sqlite3.Connection, ersetzt_anlage: Optional[int]) -> list[dict]:
    """B-3: je Tabelle mit ``id`` die Nummern des Backups, die im Ziel (nach dem Ersetzen von ``ersetzt_anlage``) belegt wären."""
    from backend.services.diagnose_paket import auszug

    db_ziel, db_buehne = auszug._pragma(ziel), auszug._pragma(buehne)
    frei = _ids_der_anlage(ziel, db_ziel, ersetzt_anlage) if ersetzt_anlage is not None else {}
    out = []
    for t in sorted(reg.backup_register()):
        if t in OHNE_NUMMERN_PRUEFUNG or "id" not in db_buehne.get(t, []) or "id" not in db_ziel.get(t, []):
            continue
        belegt = _ids(ziel, t) - frei.get(t, set())
        zahl = sum(1 for (i,) in buehne.execute(f'SELECT "id" FROM "{t}"') if i in belegt) if belegt else 0
        if zahl:
            out.append({"tabelle": t, "zahl": zahl})
    return out


#: Der Weg, der bei belegten Nummern bleibt, wenn auch die Teile ablehnen (S6 K3, Wortlaut Master 8.12.2026).
WEG_GANZE_INSTALLATION = ("Zurück bekommst du den Stand dann nur mit der ganzen Installation — über ein Vollbackup „Alle Anlagen“ "
                          "in eine leere Installation oder über die Sicherung von Home Assistant bzw. die Kopie des Datenverzeichnisses.")


def kollisions_ablehnung(liste: list[dict], teile_moeglich: bool = False) -> dict:
    """B-3: belegte Nummern. S6 K3 (Nachmessung N6-1): der Satz zu den Teilen steht nur, wenn die Teile in dieser Lage wirklich
    gehen (``teile_moeglich`` aus derselben Prüfung wie die Teile, ``teile._lage``); sonst endet er mit dem Weg, der bleibt."""
    zahl = sum(k["zahl"] for k in liste)
    weg = (f"Monatswerte und Infothek holst du trotzdem einzeln zurück («{KNOPF_TEILE}»)." if teile_moeglich
           else WEG_GANZE_INSTALLATION)
    return grund("nummern_belegt", f"{anzahl(zahl, 'Eintrag', 'Einträge')} des Vollbackups {'trägt' if zahl == 1 else 'tragen'} "
                                   f"Nummern, die in dieser Installation schon vergeben sind; eedc vergibt beim Zurückspielen keine "
                                   f"neuen Nummern. Ganz zurückspielen lässt sich dieses Vollbackup deshalb nur in eine Installation, "
                                   f"in der diese Nummern frei sind. {weg}",
                 technisch={"kollisionen": liste}, kollisionen=liste)


# ─── Ziel: Migrationsstand (M-1) ─────────────────────────────────────────────────────────────────────────────────

def pruefe_migrationen_ziel(kopf: dict, ziel_namen: set, lage_: dict) -> dict:
    """M-1: ``{ok, fehlen_im_backup, ablehnung?, text?}`` — ``ziel_namen`` = Namen der Ziel-Tabelle; ohne weitere Anlagen
    (leer, die einzige Anlage ersetzen — O-1) nimmt das Ziel ein älteres Backup, sonst nur bei gleicher Liste."""
    code = set(sichern.migrationsnamen_des_codes())
    backup = set(kopf.get("migrationen") or []) & code
    fehlen = sorted(code - backup)
    out: dict[str, Any] = {"ok": True, "fehlen_im_backup": fehlen}
    if not fehlen:
        return out
    if not lage_.get("weitere"):
        out["text"] = (f"Das Vollbackup stammt aus einer älteren eedc-Version; "
                       f"{anzahl(len(fehlen), 'Anpassung der gespeicherten Daten, die diese Version mitbringt, läuft', 'Anpassungen der gespeicherten Daten, die diese Version mitbringt, laufen')}"
                       f" beim Zurückspielen über die gesicherten Daten.")
        return out
    if backup != (set(ziel_namen) & code):
        out["ok"] = False
        out["ablehnung"] = grund("aelterer_stand", "Das Vollbackup stammt aus einer älteren eedc-Version als diese Installation, die "
                                                   "weitere Anlagen trägt. Aktualisiere die gesicherte Installation auf diese "
                                                   "eedc-Version, sichere neu und spiele dann zurück.",
                                 technisch={"eedc_version": kopf.get("eedc_version"), "migrationen": fehlen})
    return out
