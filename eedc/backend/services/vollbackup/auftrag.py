"""Vollbackup S3 — der Auftrag zum Zurückspielen und der Start-Schritt (Bauplan «Vollbackup» Fassung 2, 7.12.2026, B-1, B-1a (GE-1),
§3.3, §5 S3 Regel 1; Entscheid Gernot 7.12.2026 GF-1: Zurückspielen mit Neustart, der Auftrag verfällt, wenn der Neustart nicht kommt).

**Bestätigen** (``bestaetigen``, Route ``POST …/bestaetigen``): die Vorschau der Bühne noch einmal gegen den heutigen Stand —
möglich, jede verlangte Bestätigung gegeben (andere Anlage mit derselben Nummer, Nachfrage-Pflicht), Platz für die Übernahme. Dann
der **Auftrag** ``<daten>/vollbackup/auftrag.json`` (B-1a (1): Kennung, Zeit der Bestätigung, ``eedc_version``, Startzeit des
bestätigenden Prozesses, Lage, Zähler der Versuche) und der Neustart. (2) Der Neustart-Aufruf geht erst nach der Antwort hinaus
(``neustart_absetzen``, L2 9.12.2026 P1: der Supervisor antwortet erst nach dem Neustart und beendet diesen Prozess vorher); lehnt der
Supervisor ihn erkennbar ab (Status ≠ 200), wird der Auftrag sofort zurückgezogen — Zeitablauf und abgerissene Verbindung sind
kein Scheitern. (3) Ein Zeitgeber löscht ihn nach ``RUECKZUG_S``, wenn dieser Prozess dann noch läuft.

**Beim Start** (``beim_start``, erster Schritt von ``core/database.py::init_db``, vor ``run_migrations``): **ohne Auftrag ohne
Wirkung auf die Datenbank** — gibt es den Ordner ``<daten>/vollbackup/``, räumt der Schritt nur unbestätigte Bühnen (Nachmessung S2).
Mit Auftrag: (4) gültig ``GUELTIG_S`` ab Bestätigung und nur bei gleicher ``eedc_version``, sonst «verfallen»; (5) steht seine Kennung
schon in ``settings``, wird nicht erneut übernommen — nur die Datei-Schritte laufen (wiederholbar); (6) höchstens
``HOECHSTENS_VERSUCHE`` Versuche, der Zähler steht vor dem Versuch in der Datei. Die Übernahme selbst: ``rueckspiel.py``. Jeder
Ausgang schreibt ``ergebnis.json`` (Regel 9), löscht Auftrag und Bühne; ein Fehler hält den Start nie an — eedc startet dann mit dem
alten Stand. (7) ``ergebnis`` nennt Zustand und Startzeit des antwortenden Prozesses.

Schwesterdateien: ``rueckspiel.py``, ``sicherheit.py``, ``vorschau.py`` (die Prüfung vor dem Bestätigen), ``buehne.py``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from backend.services.vollbackup import buehne

logger = logging.getLogger(__name__)

AUFTRAG = "auftrag.json"
ERGEBNIS = "ergebnis.json"
GUELTIG_S = 15 * 60
RUECKZUG_S = 120
HOECHSTENS_VERSUCHE = 2
#: Verlangte Bestätigungen der Vorschau (``vorschau.bestaetigungen[].code``).
BESTAETIGUNGEN = frozenset({"andere_anlage", "nachfrage_pflicht"})


def _uhr() -> datetime:
    return datetime.now().astimezone()


#: Uhr-Naht (Tests setzen eine feste): jetzt, mit Zeitzone.
UHR: Callable[[], datetime] = _uhr

TEXTE = {
    "uebernommen": "Das Vollbackup ist zurückgespielt.",
    "laeuft_schon": "Ein Zurückspielen ist schon bestätigt und wartet auf den Neustart — warte ihn ab.",
    "verfallen": "Der Auftrag zum Zurückspielen ist verfallen — eedc ist nicht innerhalb von 15 Minuten nach der Bestätigung neu "
                 "gestartet oder läuft inzwischen in einer anderen Version. eedc hat nichts ersetzt; lade die Datei erneut hoch.",
    "zurueckgezogen": "Der Neustart ist nicht zustande gekommen — eedc hat nichts ersetzt. Lade die Datei erneut hoch.",
    "versuche": "Das Zurückspielen wurde zweimal begonnen und nicht abgeschlossen — eedc versucht es nicht ein drittes Mal und "
                "startet mit dem bisherigen Stand. Lade die Datei erneut hoch.",
    "gescheitert": "Das Zurückspielen ist gescheitert — eedc hat nichts ersetzt und startet mit dem bisherigen Stand.",
    "abgelehnt": "eedc hat das Vollbackup beim Start nicht zurückgespielt — der Stand dieser Installation passt nicht mehr dazu. "
                 "eedc hat nichts ersetzt.",
    "kaputt": "Der Auftrag zum Zurückspielen war unlesbar — eedc hat nichts ersetzt. Lade die Datei erneut hoch.",
}
#: S6 K2-M1: das Zurückspielen ist übernommen, beim Nachholen der Schritte danach fehlte die Zwischendatei (Bühne).
SATZ_OHNE_BUEHNE = ("Beim Nachholen der Schritte danach fehlte die Zwischendatei des Vollbackups — die Sicherungen der "
                    "Sensor-Übernahme daraus sind deshalb nicht geschrieben worden; alles andere ist zurückgespielt.")
#: Felder eines Ergebnisses, die beim Nachholen neu gelten; alle übrigen behält das Ergebnis vom ersten Start (S6 K2-M4).
_NEU_BEIM_NACHHOLEN = frozenset({"zustand", "text", "unvollstaendig", "technisch", "zeit"})


def _pfade(daten_verz: Path) -> tuple[Path, Path, Path]:
    wurzel = buehne.ordner(Path(daten_verz))
    return wurzel, wurzel / AUFTRAG, wurzel / ERGEBNIS


def _schreibe_json(pfad: Path, obj: dict) -> None:
    """Atomar und auf die Platte gebracht (Teil-Datei von Anfang an 0600, ``fsync``, ``os.replace``)."""
    teil = pfad.with_name(pfad.name + ".teil")
    teil.unlink(missing_ok=True)
    fd = os.open(teil, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, default=str)
        f.flush()
        os.fsync(f.fileno())
    os.replace(teil, pfad)


def lies_auftrag(daten_verz: Path) -> Optional[dict]:
    """Der Auftrag oder ``None``; ein unlesbarer Auftrag ⇒ ``{"kaputt": True}``."""
    _w, auftrag, _e = _pfade(daten_verz)
    if not auftrag.is_file():
        return None
    try:
        a = json.loads(auftrag.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"kaputt": True}
    ok = isinstance(a, dict) and all(isinstance(a.get(k), str) for k in ("auftrag", "buehne", "bestaetigt", "eedc_version")) \
        and isinstance(a.get("versuche"), int)
    return a if ok else {"kaputt": True}


def lies_ergebnis(daten_verz: Path) -> Optional[dict]:
    _w, _a, ergebnis = _pfade(daten_verz)
    try:
        return json.loads(ergebnis.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def raeume_buehnen(daten_verz: Path, behalte: Optional[str] = None) -> list[str]:
    """Beim Start (Nachmessung S2, S3 Nr. 6): jede Bühne außer der des Auftrags löschen, dazu liegengebliebene Teil-Dateien
    (Auftrag, Ergebnis, Sicherheits-Backup, Sicherungs-ZIP) eines abgebrochenen Laufs."""
    from backend.services.vollbackup import rueckspiel, sicherheit, sichern

    wurzel = buehne.ordner(Path(daten_verz))
    weg = []
    for p in wurzel.iterdir() if wurzel.is_dir() else ():
        if p.is_dir() and not p.is_symlink() and buehne.KENNUNG.match(p.name) and p.name != behalte:
            shutil.rmtree(p, ignore_errors=True)
            weg.append(p.name)
    teile = [*wurzel.glob("*.teil"), *sicherheit.ordner(daten_verz).glob("*.teil"),
             *sichern.sicherungs_ordner(Path(daten_verz)).glob(rueckspiel.TEIL_PRAEFIX + "*")]
    for t in teile:
        if t.is_file() or t.is_symlink():
            t.unlink(missing_ok=True)
            weg.append(t.name)
    return weg


def _abschluss(daten_verz: Path, auftrag: dict, zustand: str, jetzt: datetime, **mehr: Any) -> dict:
    """Ergebnis schreiben, Auftrag und seine Bühne löschen (Regel 9). Ist das Zurückspielen übernommen, aber ein Schritt danach
    unvollständig (``unvollstaendig``), bleiben Auftrag und Bühne — der nächste Start holt die Schritte nach (Nachmessung S3 Nr. 1)."""
    wurzel, pfad_auftrag, pfad_ergebnis = _pfade(daten_verz)
    zusatz = mehr.pop("zusatz", [])
    offen = mehr.get("unvollstaendig") or []
    text = " ".join([TEXTE[zustand], *(u["text"] for u in offen), *zusatz])
    erg = {"auftrag": auftrag.get("auftrag"), "zustand": zustand, "text": text, "zeit": jetzt.isoformat(timespec="seconds"),
           "bestaetigt": auftrag.get("bestaetigt"), **mehr}
    vorher = lies_ergebnis(daten_verz)
    if zustand == "uebernommen" and isinstance(vorher, dict) and vorher.get("auftrag") == auftrag.get("auftrag") \
            and vorher.get("zustand") == "uebernommen":
        # S6 K2-M4: ein nachgeholter Start behält Sicherung, Lage, Zahlen und die Zeit des ersten Starts.
        for k, v in vorher.items():
            if k == "zeit" or (k not in _NEU_BEIM_NACHHOLEN and erg.get(k) in (None, [], {})):
                erg[k] = v
        erg["nachgeholt"] = jetzt.isoformat(timespec="seconds")
    _schreibe_json(pfad_ergebnis, erg)
    if offen:
        return erg
    pfad_auftrag.unlink(missing_ok=True)
    if isinstance(auftrag.get("buehne"), str) and buehne.KENNUNG.match(auftrag["buehne"]):
        shutil.rmtree(wurzel / auftrag["buehne"], ignore_errors=True)
    return erg


def _verfallen(a: dict, jetzt: datetime) -> bool:
    from backend.core.config import APP_VERSION

    try:
        bestaetigt = datetime.fromisoformat(a["bestaetigt"])
    except ValueError:
        return True
    alter = (jetzt - bestaetigt).total_seconds() if bestaetigt.tzinfo else (jetzt.replace(tzinfo=None) - bestaetigt).total_seconds()
    return a["eedc_version"] != APP_VERSION or not (0 <= alter <= GUELTIG_S)


def start(db_pfad: str, daten_verz: Path, jetzt: datetime, *, ziel_zeitzone: Optional[dict] = None) -> Optional[dict]:
    """Der Start-Schritt (im Thread). Antwort: das Ergebnis oder ``None`` ohne Auftrag."""
    from backend.services.vollbackup import rueckspiel

    a = lies_auftrag(daten_verz)
    raeume_buehnen(daten_verz, behalte=a.get("buehne") if a and not a.get("kaputt") else None)
    if a is None:
        return None
    if a.get("kaputt"):
        return _abschluss(daten_verz, a, "kaputt", jetzt)
    if not rueckspiel.bereits_uebernommen(db_pfad, a["auftrag"]):
        if _verfallen(a, jetzt):
            return _abschluss(daten_verz, a, "verfallen", jetzt)
        if a["versuche"] >= HOECHSTENS_VERSUCHE:
            return _abschluss(daten_verz, a, "versuche", jetzt)
    a["versuche"] += 1
    _schreibe_json(_pfade(daten_verz)[1], a)
    try:
        teil = rueckspiel.uebernehmen(db_pfad, daten_verz, a, jetzt, ziel_zeitzone=ziel_zeitzone)
    except rueckspiel.RueckspielAbgelehnt as e:
        return _abschluss(daten_verz, a, "abgelehnt", jetzt, gruende=e.gruende)
    except buehne.BuehneNichtGefunden:
        if rueckspiel.bereits_uebernommen(db_pfad, a["auftrag"]):     # S6 K2-M1: übernommen ist übernommen — nie «nichts ersetzt»
            offen = [x for x in [rueckspiel.checkpoint(db_pfad)] if x]
            return _abschluss(daten_verz, a, "uebernommen", jetzt, schon_uebernommen=True,
                              zusatz=[SATZ_OHNE_BUEHNE, *(u["text"] for u in offen)], technisch={"grund": "buehne_fehlt"})
        return _abschluss(daten_verz, a, "gescheitert", jetzt, technisch={"grund": "buehne_fehlt"})
    except Exception as e:  # noqa: BLE001 — Regel 2: jeder Fehler ⇒ Rollback (in ``rueckspiel``), Start mit dem alten Stand
        logger.warning("Vollbackup: Zurückspielen gescheitert (%s)", type(e).__name__, exc_info=True)
        return _abschluss(daten_verz, a, "gescheitert", jetzt, technisch={"grund": type(e).__name__, "text": str(e)[:300]})
    logger.info("Vollbackup: zurückgespielt in %s s", teil.get("dauer_s"))
    return _abschluss(daten_verz, a, "uebernommen", jetzt, **teil)


async def beim_start(*, db_pfad: Optional[str] = None, daten_verz: Optional[Path] = None,
                     jetzt: Optional[datetime] = None) -> Optional[dict]:
    """Erster Schritt von ``init_db``. Ohne den Ordner ``<daten>/vollbackup/`` sofort zurück; hält den Start nie an."""
    from backend.core.config import settings

    db_pfad = str(db_pfad or settings.database_path)
    daten_verz = Path(daten_verz) if daten_verz is not None else Path(db_pfad).parent
    if not buehne.ordner(daten_verz).is_dir():
        return None
    try:
        return await asyncio.to_thread(start, db_pfad, daten_verz, jetzt or UHR())
    except Exception as e:  # noqa: BLE001 — der Start von eedc darf an diesem Schritt nie scheitern
        logger.error("Vollbackup: Start-Schritt fehlgeschlagen (%s)", type(e).__name__, exc_info=True)
        return None


# ─── Bestätigen und Ergebnis (laufender Prozess) ─────────────────────────────────────────────────────────────────

async def _neustart_ausloesen() -> dict:
    """Der Neustart wie *System → Protokolle → Neustart* (``api/routes/system_logs.py::neustart_aufrufen``); Naht für Tests.
    Antwort ``{erfolg, abgelehnt, message}``."""
    from backend.api.routes.system_logs import neustart_aufrufen

    return await neustart_aufrufen()


#: Naht für Tests: der Neustart-Aufruf.
neustart_ausloesen: Callable[[], Awaitable[dict]] = _neustart_ausloesen
#: L2 9.12.2026 (P1): der Aufruf geht erst nach der Antwort an die Oberfläche hinaus — so viele Sekunden danach.
NEUSTART_VERZUG_S = 0.5
#: Laufende Neustart-Aufrufe (Verweis hält sie am Leben; Tests warten darauf).
_LAUFENDE: set = set()
#: Die letzte erkennbare Ablehnung eines Neustarts nach einem Teil (``{"kennung", "text"}``), für ``GET /ergebnis``.
_TEIL_NEUSTART_ABGELEHNT: Optional[dict] = None


def _abgelehnt(r: dict) -> bool:
    """L2 9.12.2026 (P1): nur eine Antwort des Supervisors mit Status ≠ 200 ist ein gescheiterter Neustart — Zeitablauf oder
    abgerissene Verbindung nicht (der Supervisor antwortet erst nach dem Neustart, beendet diesen Prozess aber vorher)."""
    return bool(r.get("abgelehnt"))


def neustart_absetzen(bei_ablehnung: Callable[[dict], None]) -> None:
    """L2 9.12.2026 (P1): den Neustart auslösen, ohne auf sein Ende zu warten. Der Aufruf geht ``NEUSTART_VERZUG_S`` später hinaus,
    damit die Antwort an die Oberfläche vorher fertig ist und der Prozess beim Stopp sauber enden kann; lehnt der Supervisor
    erkennbar ab (``_abgelehnt``), ruft er ``bei_ablehnung`` mit seiner Antwort."""
    async def _lauf() -> None:
        await asyncio.sleep(NEUSTART_VERZUG_S)
        try:
            r = await neustart_ausloesen()
        except Exception as e:  # noqa: BLE001 — wie ein Zeitablauf: kein erkennbares Scheitern
            r = {"erfolg": False, "abgelehnt": False, "message": type(e).__name__}
        if _abgelehnt(r):
            logger.warning("Neustart abgelehnt (%s)", r.get("message"))
            bei_ablehnung(r)
        elif not r.get("erfolg"):
            logger.info("Neustart ausgelöst, ohne Antwort des Supervisors (%s)", r.get("message"))

    t = asyncio.get_running_loop().create_task(_lauf())
    _LAUFENDE.add(t)
    t.add_done_callback(_LAUFENDE.discard)


def teil_neustart_abgelehnt(kennung: str, text: str) -> None:
    """Teil «Einstellungen»: der Neustart danach wurde erkennbar abgelehnt — ``GET /ergebnis`` nennt es der Oberfläche."""
    global _TEIL_NEUSTART_ABGELEHNT
    _TEIL_NEUSTART_ABGELEHNT = {"kennung": kennung, "text": text}


def zurueckziehen(daten_verz: Path, kennung: str, jetzt: Optional[datetime] = None, technisch: Optional[dict] = None) -> bool:
    """B-1a (3): den Auftrag ``kennung`` löschen, wenn er noch steht (der Neustart kam nicht). ``True`` ⇒ gelöscht."""
    a = lies_auftrag(daten_verz)
    if not a or a.get("auftrag") != kennung:
        return False
    _abschluss(daten_verz, a, "zurueckgezogen", jetzt or UHR(), **({"technisch": technisch} if technisch else {}))
    return True


async def bestaetigen(kennung: str, bestaetigt: list[str], *, daten_verz: Optional[Path] = None, ziel_db_pfad: Optional[str] = None,
                      ha_svc=None, jetzt: Optional[datetime] = None, ziel_zeitzone: Optional[dict] = None) -> dict:
    """Prüfen, Auftrag schreiben, Neustart auslösen. Antwort ``{status: "neustart" | "abgelehnt" | "bestaetigung_fehlt", …}``
    (eine Ablehnung des Neustarts kommt danach als Ergebnis «zurueckgezogen»); ``buehne.BuehneNichtGefunden`` ohne Bühne."""
    from backend.core.config import settings

    ziel_db_pfad = str(ziel_db_pfad or settings.database_path)
    daten_verz = Path(daten_verz) if daten_verz is not None else Path(ziel_db_pfad).parent
    jetzt = (jetzt or UHR()).astimezone()
    async with _bestaetigen_sperre():
        return await _bestaetigen(kennung, bestaetigt, daten_verz=daten_verz, ziel_db_pfad=ziel_db_pfad, ha_svc=ha_svc, jetzt=jetzt,
                                  ziel_zeitzone=ziel_zeitzone)


_SPERRE: Optional[asyncio.Lock] = None


def _bestaetigen_sperre() -> asyncio.Lock:
    global _SPERRE
    if _SPERRE is None:
        _SPERRE = asyncio.Lock()
    return _SPERRE


async def _bestaetigen(kennung: str, bestaetigt: list[str], *, daten_verz: Path, ziel_db_pfad: str, ha_svc, jetzt: datetime,
                       ziel_zeitzone: Optional[dict]) -> dict:
    """``bestaetigen`` unter der Sperre: eine zweite Bestätigung, solange ein gültiger Auftrag wartet, wird abgelehnt und rührt
    ihn nicht an (Nachmessung S3 Nr. 9)."""
    from backend.core.config import APP_VERSION
    from backend.core.laufzeit import gestartet_am
    from backend.services.vollbackup import rueckspiel, vorschau

    p = buehne.pfade(daten_verz, kennung)
    wartet = lies_auftrag(daten_verz)
    if wartet and not wartet.get("kaputt") and not _verfallen(wartet, jetzt):
        return {"status": "abgelehnt", "gruende": [{"code": "laeuft_schon", "text": TEXTE["laeuft_schon"]}]}
    vs = await vorschau.vorschau(kennung, daten_verz=daten_verz, ziel_db_pfad=ziel_db_pfad, ha_svc=ha_svc,
                                 jetzt=jetzt.replace(tzinfo=None), ziel_zeitzone=ziel_zeitzone)
    if not vs["moeglich"]:
        return {"status": "abgelehnt", "gruende": vs["ablehnungen"]}
    fehlt = [g for g in vs["bestaetigungen"] if g["code"] not in set(bestaetigt or ())]
    if fehlt:
        return {"status": "bestaetigung_fehlt", "gruende": fehlt}
    try:
        rueckspiel.pruefe_platz(daten_verz, p)
    except rueckspiel.RueckspielAbgelehnt as e:
        return {"status": "abgelehnt", "gruende": e.gruende}
    start_prozess = gestartet_am()
    auftrag = {"auftrag": secrets.token_urlsafe(18), "buehne": kennung, "bestaetigt": jetzt.isoformat(), "eedc_version": APP_VERSION,
               "gestartet_am": start_prozess.isoformat() if start_prozess else None, "versuche": 0,
               "lage": vs["lage"]["code"], "anlage_id": vs["lage"]["anlage_id"], "umfang": vs["backup"]["umfang"],
               "bestaetigungen": sorted(g["code"] for g in vs["bestaetigungen"])}
    _schreibe_json(_pfade(daten_verz)[1], auftrag)
    # L2 9.12.2026 (P1): die Antwort geht vor dem Aufruf hinaus; zurückgezogen wird nur bei erkennbarer Ablehnung (sofort, mit
    # Ergebnis für ``GET /ergebnis``) oder wenn dieser Prozess nach ``RUECKZUG_S`` noch läuft.
    neustart_absetzen(lambda r: zurueckziehen(daten_verz, auftrag["auftrag"], technisch={"neustart": r.get("message")}))
    asyncio.get_running_loop().call_later(RUECKZUG_S, zurueckziehen, daten_verz, auftrag["auftrag"])
    return {"status": "neustart", "auftrag": auftrag["auftrag"], "bestaetigt": auftrag["bestaetigt"],
            "text": "eedc startet neu und spielt das Vollbackup dabei zurück — die Seite lädt danach von selbst."}


def ergebnis(*, daten_verz: Optional[Path] = None, db_pfad: Optional[str] = None) -> dict:
    """B-1a (7): Zustand und Startzeit des antwortenden Prozesses (die Oberfläche lädt erst neu, wenn sie jünger ist als die
    Bestätigung oder das Ergebnis ihres Auftrags dasteht); dazu die letzten drei Sicherungen vor dem Zurückspielen (S6,
    ``sicherheit.uebersicht``) und eine erkennbare Ablehnung des Neustarts nach dem Teil «Einstellungen» (L2 9.12.2026)."""
    from backend.core.config import settings
    from backend.core.laufzeit import gestartet_am

    from backend.services.vollbackup import sicherheit

    db_pfad = str(db_pfad or settings.database_path)
    daten_verz = Path(daten_verz) if daten_verz is not None else Path(db_pfad).parent
    start_prozess = gestartet_am()
    a = lies_auftrag(daten_verz)
    return {"gestartet_am": start_prozess.isoformat() if start_prozess else None,
            "auftrag_offen": bool(a) and not a.get("kaputt"), "ergebnis": lies_ergebnis(daten_verz),
            "sicherungen": sicherheit.uebersicht(daten_verz), "teil_neustart_abgelehnt": _TEIL_NEUSTART_ABGELEHNT}

