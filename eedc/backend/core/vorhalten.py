"""
Schwere Antworten vorhalten (Ladezeiten, Stufe 2 — 3.12.2026).

**Anlass (gemessen 3.12.2026, Mess-Bericht «Ladezeiten Stufe 2»).** Nach Stufe 1 rechnet eine Sicht ihre schweren
Lese-Abrufe nacheinander, aber jeder Besuch rechnet sie neu: am Mess-Datensatz D1 Cockpit → Monat 3,7 s, Jahr 3,6 s,
Auswertungen → ROI 4,3 s bis zum Inhalt — über der Grenze (Wechsel 2 s, App-Start 3 s). Der Prototyp, der die fertigen
Antworten im Prozess vorhält, brachte dieselben Sichten auf 0,1–0,4 s; 33 von 33 vorgehaltenen Antworten gleich der frischen
Rechnung (bis auf die Uhrzeit der Rechnung, Feld ``aktualisiert_um``).

**Was diese Datei tut.** Eine ASGI-Middleware (äußerste Schicht, vor der Reihe aus ``core/schwere_abrufe.py``) hält die
fertige Antwort (Status 200, Kopf, Körper — Byte für Byte die der Route) der GET-Routen aus ``VORHALTBAR`` vor. Keine Route
und keine Formel wird angefasst; der Füll-Lauf (``services/vorhalten_fuellen.py``) ruft dieselben Routen durch die volle Kette.

* **Schlüssel** = Pfad + sortierte Abfrage. Kein Kopf gehört zum Schlüssel: keine vorgehaltene Route liest einen
  Anfrage-Kopf (Test ``test_vorhalten.py::test_jede_vorhaltbare_route_trifft_eine_get_route_und_keine_liest_einen_kopf``);
  die CORS-Köpfe, die vom Kopf ``Origin`` abhängen, legt die Ablage nicht ab, sondern setzt sie bei jeder Auslieferung mit
  derselben CORS-Einstellung neu. Eine Abfrage, die einen Parameter **zweimal** nennt, wird nicht vorgehalten (die Route
  nimmt den letzten Wert, der sortierte Schlüssel kennt die Reihenfolge nicht — Nachmessung 3.12., A7).
* **Klassen.** (b) «vergangen»: die Abfrage nennt ausdrücklich einen Zeitraum, der vor gestern endet (vergangener Monat,
  Tag vor gestern, ``bis`` vor gestern) **und die Antwort hängt nur an diesem Zeitraum** — gültig bis zur Nacht
  (``nacht``, Scheduler-Job nach 06:20) bzw. bis zu einer Schreibung, die ihn berührt; höchstens
  ``VERGANGEN_HOECHSTENS_S``. Nie (b), gemessen in der Nachmessung 3.12.: ``cockpit/jahr`` (der Ø über alle Jahre hängt an
  späteren Monaten, A1) und ``energie-profil/…/tag-detail`` (Soll mit dem Lernfaktor von heute, A2). (a) «laufend»: alles
  andere — gültig ``LAUFEND_S`` (15 min), neu gefüllt nach dem Stundenlauf und nach ``energie_profil_heute``. Ohne
  Scheduler (Demo) gilt jede Antwort ``LAUFEND_S`` und gefüllt wird nur durch Besuche.
* **Verwerfen.** Eine Änderung von Hand (HTTP-Anfrage mit anderer Methode als GET/HEAD/OPTIONS unter ``/api/``) verwirft
  alle Antworten ihrer Anlage (``anlage_id`` im Pfad der Route; sonst alle Anlagen) — **beim Eingang, mit dem Ende ihrer
  Antwort und mit dem Ende des ganzen Aufrufs** (Hintergrund-Aufgaben der Route laufen nach der Antwort im selben Aufruf;
  gemessen 3.12.: ein Verwerfen erst danach ließ die Besuche direkt nach der Antwort ungeschützt, eines nur davor die
  Hintergrund-Schreibungen). Danach füllt der Füll-Lauf die Anlage im Hintergrund neu.
* **Quell-Ereignis** (eine Schreibung außerhalb der HTTP-Anfrage selbst: Hintergrund-Läufe, die ein POST startet,
  Scheduler-Jobs, Start-Aufgaben, Schreibungen eines Lese-Abrufs): eine Antwort der Klasse (b), deren Zeitraum den Tag
  erreicht, wird verworfen. Eine der Klasse (a) gilt als «veraltet» und wird weiter ausgeliefert (mit ihrem alten
  ``x-eedc-stand``), bis der Füll-Lauf sie ersetzt, wenn die Schreibung **automatisch** ist: aus einem Scheduler-Job
  (``aus_scheduler``, gesetzt vom Executor in ``services/vorhalten_fuellen.py``) oder — solange ein Füll-Lauf läuft —
  aus einem Lese-Abruf bzw. einer Start-Aufgabe (``automatisch``; N-834, Regel Gernot 4.12.2026: «bei automatischen
  Speicherungen zeigt die Sicht den bisherigen Stand mit Uhrzeit»; gemessen 4.12.: die Wetter-Speicherung der Live-Sicht
  verwarf sonst bei jedem Öffnen alles Laufende der Anlage). Jede andere Schreibung verwirft sie (Nachmessung 3.12.,
  A3: ein Korrektur-Lauf, den ein POST startet, schreibt nach der Antwort — ein Besuch direkt danach bekam sonst die alte
  Zahl). Damit gilt: **ein alter Stand wird nach einer Änderung von Hand nie ausgeliefert.** Zwei Quellen: die Invalidierung der
  Kanal-Merker (``services/kanal/merken.py``, Hörer ``quell_ereignis``) und ein Sitzungs-Haken beim ``commit``
  (``_nach_commit``): neue, geänderte, gelöschte Zeilen der Tabellen in ``_KLASSEN_NAMEN`` ⇒ ihre Anlage ab ihrem Tag.
  Nur der **äußerste** commit meldet; die Freigabe eines Savepoints reicht seine Marken an die umgebende Transaktion
  weiter, ein Savepoint-Rollback verwirft nur seine eigenen (SQLAlchemy ruft ``after_commit``/``after_rollback`` auch
  für Savepoints — A5).
* **Ablegen** nur, wenn während der Rechnung kein Ereignis die Antwort trifft (Ereignis-Nummer zu Beginn, ``_wirkung``),
  keine externe Quelle einen Rückfall genommen hat (``rueckfall``: HA-Statistik bzw. HA-Zustände eingerichtet, aber
  nicht erreichbar oder ein Abruf schlug fehl — die Route antwortet dann mit 200 und Ersatzwerten, A4; ebenso der
  MQTT-Eingang in den ersten ``MQTT_START_FRIST_S`` nach dem Start, solange noch keine Nachricht kam —
  ``_mqtt_noch_leer``), kein jüngerer Rechenbeginn denselben Schlüssel schon abgelegt hat (A7), und **vor** dem Weiterreichen des letzten Teils (gemessen
  3.12.: danach verlor das Ablegen den Wettlauf gegen den nächsten Besuch).
* **Je Schlüssel rechnet nur eine Anfrage**; ein Besuch wartet auf die laufende Rechnung desselben Schlüssels.
  **Besuche haben Vorrang**: der Füll-Lauf beginnt keine neue Anfrage, solange ein Besuch rechnet oder wartet.
* **Frisch erzwingen**: Kopf ``x-eedc-frisch`` (Daten-Checker «Aktualisieren», nach «Anwenden») rechnet neu und ersetzt
  die Ablage; der Schlüssel bleibt derselbe.
* **Stand**: jede Antwort (200) einer vorgehaltenen Route trägt den Kopf ``x-eedc-stand`` (Ortszeit des Beginns der
  Rechnung); das Frontend zeigt den ältesten Stand einer Sicht. Fehlerantworten tragen ihn nicht und werden nie abgelegt.
* **Grenzen**: höchstens ``OBERGRENZE_BYTES`` in der Ablage (älteste fallen heraus), höchstens ``OBERGRENZE_GELERNT``
  gelernte Schlüssel. Ein Prozess, eine Ablage (``run.sh`` startet einen uvicorn ohne ``--workers``).

Eine neue schwere GET-Route kommt nach der Messung in ``SCHWERE_ROUTEN`` bzw. ``VORHALTBAR``; ein neuer Schreiber ohne HTTP
muss über ein ORM-``commit`` (Tabelle in ``_KLASSEN_NAMEN``), über ``merken.invalidiere`` oder über ``quell_ereignis``
verwerfen (``docs/DEVELOPMENT.md``).
"""

from __future__ import annotations

import asyncio
import calendar
import contextvars
import itertools
import logging
import os
import re
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Callable, Optional
from urllib.parse import parse_qsl

from backend.core.schwere_abrufe import SCHWERE_ROUTEN

logger = logging.getLogger(__name__)

#: Vorgehaltene GET-Routen: die schweren aus Stufe 1 und die Tages-/Wärme-Abrufe des Energieprofils, die Cockpit → Tag
#: und Monat stellen (Mess-Bericht Stufe 2 A1; je 0,1–0,4 s frisch, in Summe der größere Teil der Tag-Sicht).
VORHALTBAR: tuple[str, ...] = SCHWERE_ROUTEN + (
    r"/api/energie-profil/\d+/(?:tage-werte|monat|waerme-verlauf|waerme-verteilung|waerme-verlauf-stunden|"
    r"waerme-temperaturen-stunden|tag-detail|stunden)",
)

#: Klasse (a): Gültigkeit in Sekunden (Entscheid Gernot 3.12.2026).
LAUFEND_S = 15 * 60
#: Klasse (a): läuft gerade ein Takt-Lauf, gilt eine abgelaufene Antwort noch so lange als «veraltet», bis er sie ersetzt.
TAKT_NACHLAUF_S = 120
#: Klasse (b): Sicherung, falls der Nacht-Lauf ausbleibt.
VERGANGEN_HOECHSTENS_S = 26 * 3600
#: Größe der Ablage über alle Anlagen (gemessen D1: 0,7 MB nach dem Start-Lauf, 6,7 MB nach dem Nacht-Lauf je Anlage).
OBERGRENZE_BYTES = 64 * 1024 * 1024
#: Gelernte Schlüssel (von Besuchen, für den Füll-Lauf); älteste fallen heraus.
OBERGRENZE_GELERNT = 256

KOPF_STAND = b"x-eedc-stand"
KOPF_FRISCH = b"x-eedc-frisch"
KOPF_FUELLEN = b"x-eedc-fuellen"
AUS = os.environ.get("EEDC_VORHALTEN_AUS") == "1"
#: Nur für Messungen (Werkzeug der Ladezeit-Messung): ``/api/_vorhalten/status`` und ``…/fuellen``.
MESSUNG = os.environ.get("EEDC_VORHALTEN_MESSUNG") == "1"

_MUSTER = re.compile("|".join(f"(?:{m})" for m in VORHALTBAR))
_ANLAGE = re.compile(r"/(\d+)(?:/|$)")
_OHNE_WIRKUNG = frozenset({"GET", "HEAD", "OPTIONS"})

#: Läuft gerade eine Anfrage des Füll-Laufs? (Ereignisse aus ihr stoßen keinen weiteren Lauf an.)
im_fuell_lauf: contextvars.ContextVar[bool] = contextvars.ContextVar("eedc_vorhalten_fuellen", default=False)
#: Läuft der Code in einem Scheduler-Job (oder einer Aufgabe, die er angelegt hat)? Gesetzt vom Executor des Schedulers
#: (``services/vorhalten_fuellen.py::_JobExecutor``) — nur dort gilt eine Antwort der Klasse (a) nach einem Quell-Ereignis
#: als «veraltet» statt verworfen. Dasselbe gilt für ``automatisch`` (unten); jede andere Schreibung (Änderung von Hand,
#: von ihr gestartete Läufe) verwirft.
aus_scheduler: contextvars.ContextVar[bool] = contextvars.ContextVar("eedc_vorhalten_aus_scheduler", default=False)
#: Automatische Speicherung (N-834, Regel Gernot 4.12.2026): gesetzt für jeden Lese-Abruf (GET/HEAD/OPTIONS außer denen
#: des Füll-Laufs) und für die Start-Aufgaben (``automatisch_starten``); ``asyncio.create_task`` erbt sie, also gilt sie
#: auch für die Hintergrund-Aufgabe eines Lese-Abrufs (Wetter-Speicherung). Wie ``aus_scheduler``: (a) nur «veraltet» —
#: aber nur, solange ein Füll-Lauf nachzieht (``A.mit_fuellen``).
automatisch: contextvars.ContextVar[bool] = contextvars.ContextVar("eedc_vorhalten_automatisch", default=False)

#: Rückfall-Zähler (A4): jede Stelle, an der eine externe Quelle eingerichtet, aber nicht erreichbar ist oder ein Abruf
#: fehlschlägt und der Leser deshalb mit Ersatzwerten weiterrechnet, zählt ihn hoch (``rueckfall``). Eine Rechnung, während
#: der er sich bewegt, wird nicht abgelegt. Ein Zähler statt einer Kontext-Variable: die HA-Abrufe laufen in Threads
#: (``asyncio.to_thread``, Brücken-Loop des WebSocket-Wegs), deren Kontext eine Markierung nicht zurückträgt; dass eine
#: gleichzeitig laufende Rechnung ohne HA-Abruf dann auch nicht abgelegt wird, kostet nur Rechenzeit.
_RUECKFALL = [0]


def rueckfall(quelle: str) -> None:
    """Eine externe Quelle hat in einer Rechnung einen Rückfall genommen (``quelle`` nur für die Diagnose)."""
    _RUECKFALL[0] += 1
    logger.debug("Vorhalten: Rückfall %s — laufende Rechnungen werden nicht abgelegt", quelle)


#: MQTT nach dem Start (Entscheid Master 3.12.2026): solange der MQTT-Eingang läuft, aber seit dem Prozessstart noch keine
#: Nachricht kam, fehlen einer Rechnung die MQTT-Werte (Speicher im Prozess, nach jedem Neustart leer). Der Start-Lauf beginnt
#: nach 10 s — ohne diese Regel läge der laufende Monat einer MQTT-Anlage nach jedem Neustart bis zum nächsten Takt-Lauf
#: (≤ 15 min) ohne MQTT-Werte in der Ablage. Retained Topics kommen direkt nach dem Verbinden; eine Anlage ohne
#: Energie-Topics (nur Live-Werte, oder nichts retained) darf nach Ablauf der Frist normal vorgehalten werden.
MQTT_START_FRIST_S = 300.0
_PROZESS_START = time.monotonic()


def _mqtt_noch_leer() -> bool:
    """MQTT-Eingang eingeschaltet (Subscriber gestartet), seit dem Prozessstart noch keine Nachricht, Prozess jünger als
    ``MQTT_START_FRIST_S``. Signal ist die erste Nachricht, nicht die Verbindung: nach dem Subscribe gilt die Verbindung, bevor
    die retained Nachrichten im Speicher sind (``MqttInboundCache.verbinden`` vor ``on_message``)."""
    if time.monotonic() - _PROZESS_START >= MQTT_START_FRIST_S:
        return False
    from backend.services.mqtt_inbound_service import get_mqtt_inbound_service

    svc = get_mqtt_inbound_service()
    if svc is None:
        return False
    status = svc.get_status()
    return bool(status.get("subscriber_aktiv")) and not status.get("empfangene_nachrichten")


def rueckfall_bei_sql_fehler(engine):
    """Jeder Fehler eines Zugriffs auf die Datenbank einer externen Quelle (HA-Recorder: Verbindung, gesperrte Datei,
    fehlende Tabelle) meldet ``rueckfall`` (Ereignis ``handle_error`` der Engine). Gibt die Engine zurück."""
    from sqlalchemy import event

    event.listen(engine, "handle_error", lambda _kontext: rueckfall("ha_statistik_sql"))
    return engine


def uhr() -> float:
    """Wanduhr der Gültigkeit (eine Stelle, damit Proben sie stellen)."""
    return time.time()


def heute() -> date:
    return date.today()


def vorhaltbar(methode: str, pfad: str) -> bool:
    return methode == "GET" and _MUSTER.fullmatch(pfad) is not None


def schluessel(pfad: str, query_string: bytes | str) -> tuple:
    qs = query_string.decode("latin-1") if isinstance(query_string, bytes) else query_string
    return pfad, tuple(sorted(parse_qsl(qs, keep_blank_values=True)))


def anlage_des_pfads(pfad: str) -> Optional[int]:
    m = _ANLAGE.search(pfad)
    return int(m.group(1)) if m else None


# ── Klassen ─────────────────────────────────────────────────────────────────


def _monatsende(j: int, m: int) -> date:
    return date(j, m, calendar.monthrange(j, m)[1])


def periode_ende(pfad: str, q: dict) -> Optional[date]:
    """Der letzte Tag des Zeitraums, den die Abfrage ausdrücklich nennt — nur für Routen, deren Antwort nur von diesem
    Zeitraum abhängt; sonst ``None`` (Klasse a)."""
    try:
        if pfad.startswith("/api/aktueller-monat/") or pfad.endswith("/monat"):
            return _monatsende(int(q["jahr"]), int(q["monat"])) if "jahr" in q and "monat" in q else None
        if pfad.endswith("/waerme-verteilung"):
            sicht = q.get("sicht")
            if sicht == "monat":
                return _monatsende(int(q["jahr"]), int(q["monat"]))
            if sicht == "jahr":
                return date(int(q["jahr"]), 12, 31)
            return date.fromisoformat(q["datum"]) if sicht == "tag" else None
        if pfad.endswith(("/tage-werte", "/waerme-verlauf")):
            return date.fromisoformat(q["bis"]) if "bis" in q else None
        # Nicht ``tag-detail``: sein Soll rechnet mit dem Lernfaktor von heute (A2, ``nm_uhr_b.py``: 7,8 → 8,7 kWh über den
        # Jahreswechsel).
        if pfad.endswith(("/waerme-verlauf-stunden", "/waerme-temperaturen-stunden", "/stunden")):
            return date.fromisoformat(q["datum"]) if "datum" in q else None
        # Nicht ``cockpit/jahr``: der Ø über alle Jahre (``oe_jahr``) hängt an späteren Monaten (A1, ``nm_ab_tag.py``).
        if pfad.startswith("/api/cockpit/komponenten-zeitreihe/"):
            return date(int(q["jahr"]), 12, 31) if "jahr" in q else None
    except (KeyError, ValueError):
        return None
    return None


def klasse(pfad: str, q: dict, tag: date) -> tuple[str, Optional[date]]:
    """``('b', Ende)`` für einen Zeitraum, der vor gestern endet; sonst ``('a', None)``."""
    ende = periode_ende(pfad, q)
    if ende is not None and ende < tag - timedelta(days=1):
        return "b", ende
    return "a", None


# ── Ablage ──────────────────────────────────────────────────────────────────


@dataclass
class _Eintrag:
    status: int
    kopf: list
    body: bytes
    stand: str
    gilt_bis: float
    anlage: Optional[int]
    klasse: str
    ende: Optional[date]
    veraltet: bool = False
    #: Laufende Nummer des Rechenbeginns — ein älterer Beginn überschreibt nie einen jüngeren Eintrag (A7).
    beginn: int = 0


@dataclass
class _Ereignis:
    nr: int
    anlage: Optional[int]        # None = alle Anlagen
    art: str                     # "hart" (Änderung von Hand) · "quelle" (Quell-Ereignis) · "nacht"
    von: Optional[date] = None
    #: Quell-Ereignis aus einem Scheduler-Job: (a) nur «veraltet»; sonst verworfen (A3).
    weich: bool = False


@dataclass
class _Ablage:
    d: "OrderedDict[tuple, _Eintrag]" = field(default_factory=OrderedDict)
    bytes: int = 0
    gelernt: "OrderedDict[tuple, float]" = field(default_factory=OrderedDict)
    log: deque = field(default_factory=lambda: deque(maxlen=2048))
    nr: int = 0
    #: Zähler der Rechenbeginne (``_Eintrag.beginn``).
    beginne: int = 0
    im_flug: dict = field(default_factory=dict)
    besuche: int = 0
    #: Ende des letzten Besuchs (``time.monotonic``) — der Füll-Lauf wartet ``BESUCH_RUHE_S`` danach.
    letzter_besuch: float = 0.0
    #: Laufen Füll-Lauf und Takt? (gesetzt von ``services/vorhalten_fuellen.py``; ohne Scheduler bleibt es aus)
    mit_fuellen: bool = False
    takt_laeuft: bool = False
    treffer: int = 0
    fehl: int = 0
    verworfen: int = 0


A = _Ablage()
#: Hörer auf Ereignisse (der Füll-Lauf); ``(anlage, art)``.
_HOERER: list[Callable[[Optional[int], str], None]] = []


def melde_hoerer(fn: Callable[[Optional[int], str], None]) -> None:
    if fn not in _HOERER:
        _HOERER.append(fn)


def leeren() -> None:
    """Ablage und gelernte Schlüssel leeren (Proben, Werkzeuge)."""
    A.d.clear()
    A.gelernt.clear()
    A.bytes = 0
    A.treffer = A.fehl = A.verworfen = 0


def zuruecksetzen() -> None:
    """Proben: der Zustand eines frischen Prozesses (Ablage leer, kein Füll-Lauf, keine Hörer des Füll-Laufs)."""
    global A
    A = _Ablage()
    _HOERER.clear()
    _MQTT_GESEHEN.clear()


def _wirkung(e: _Ereignis, anlage: Optional[int], kl: str, ende: Optional[date]) -> str:
    """'hart' (verwerfen) · 'alt' (veraltet) · '' (keine) — Wirkung eines Ereignisses auf eine Antwort."""
    if e.anlage is not None and anlage is not None and e.anlage != anlage:
        return ""
    if e.art == "hart":
        return "hart"
    if e.art == "nacht":
        return "hart" if kl == "b" else ""
    if kl == "b":
        return "hart" if e.von is None or ende is None or ende >= e.von else ""
    return "alt" if e.weich else "hart"


def _ereignis(anlage: Optional[int], art: str, von: Optional[date] = None, weich: bool = False) -> None:
    A.nr += 1
    e = _Ereignis(A.nr, anlage, art, von, weich)
    A.log.append(e)
    for k in list(A.d):
        w = _wirkung(e, A.d[k].anlage, A.d[k].klasse, A.d[k].ende)
        if w == "hart":
            A.bytes -= len(A.d.pop(k).body)
            A.verworfen += 1
        elif w == "alt":
            A.d[k].veraltet = True
    if not im_fuell_lauf.get():
        for h in list(_HOERER):
            try:
                h(anlage, art)
            except Exception:  # noqa: BLE001 — ein Hörer darf das Verwerfen nie aufhalten
                logger.exception("Vorhalten: Hörer fehlgeschlagen")


def verwerfen(anlage: Optional[int]) -> None:
    """Änderung von Hand: alle Antworten der Anlage (``None``: aller Anlagen) verwerfen."""
    _ereignis(anlage, "hart")


def quell_ereignis(anlage: Optional[int], von: Optional[date] = None) -> None:
    """Schreibung außerhalb der HTTP-Anfrage: (b) ab ``von`` verwerfen; (a) aus einem Scheduler-Job oder einer
    automatischen Speicherung (Lese-Abruf, Start-Aufgabe — ``automatisch``, nur mit Füll-Lauf) als veraltet markieren,
    sonst verwerfen (``None``: alle Anlagen bzw. ganzer Zeitraum)."""
    _ereignis(anlage, "quelle", von, weich=aus_scheduler.get() or (automatisch.get() and A.mit_fuellen))


def automatischer_kontext() -> contextvars.Context:
    """Kontext einer Start-Aufgabe (``asyncio.create_task(…, context=…)`` in ``main.py``): ihre Schreibungen sind
    automatische Speicherungen (Marke ``automatisch``) — nicht der vom Anwender gestartete Korrektur-Lauf."""
    kontext = contextvars.copy_context()
    kontext.run(automatisch.set, True)
    return kontext


def pfade_veraltet(praefix: str) -> int:
    """Eine automatische Schreibung, die nur die Antworten unter ``praefix`` betrifft und keine Tabelle des Sitzungs-Hakens
    (z. B. die Ablage der MQTT-Reste in ``settings``, die nur der Daten-Checker liest): diese Antworten gelten als
    «veraltet» und der Füll-Lauf zieht sie nach; ohne Füll-Lauf werden sie verworfen. Gibt die Zahl zurück."""
    n = 0
    for k in [k for k in A.d if k[0].startswith(praefix)]:
        n += 1
        if A.mit_fuellen:
            A.d[k].veraltet = True
        else:
            A.bytes -= len(A.d.pop(k).body)
    if n and A.mit_fuellen:
        for h in list(_HOERER):
            try:
                h(None, "quelle")
            except Exception:  # noqa: BLE001 — ein Hörer darf das Markieren nie aufhalten
                logger.exception("Vorhalten: Hörer fehlgeschlagen")
    return n


def nacht() -> None:
    """Nacht-Lauf: alle Antworten der Klasse (b) verwerfen (die Nacht-Jobs haben Vergangenes geschrieben)."""
    _ereignis(None, "nacht")


def _wirkung_seit(nr0: int, anlage: Optional[int], kl: str, ende: Optional[date]) -> str:
    if A.log and A.log[0].nr > nr0 + 1:
        return "hart"            # Protokoll übergelaufen — sicher ist nur Verwerfen
    w = ""
    for e in reversed(A.log):
        if e.nr <= nr0:
            break
        w = max(w, _wirkung(e, anlage, kl, ende), key=("", "alt", "hart").index)
        if w == "hart":
            break
    return w


def gueltig(k: tuple, *, nur_frisch: bool = False) -> Optional[_Eintrag]:
    e = A.d.get(k)
    if e is None:
        return None
    jetzt = uhr()
    if jetzt >= e.gilt_bis:
        if A.takt_laeuft and e.klasse == "a" and jetzt < e.gilt_bis + TAKT_NACHLAUF_S and not nur_frisch:
            return e
        A.bytes -= len(A.d.pop(k).body)
        return None
    if nur_frisch and e.veraltet:
        return None
    A.d.move_to_end(k)
    return e


def _gilt_bis(kl: str, start: float) -> float:
    if kl == "b" and A.mit_fuellen:
        return start + VERGANGEN_HOECHSTENS_S
    return start + LAUFEND_S


@dataclass
class _Beginn:
    """Zustand zu Beginn einer Rechnung (Ereignis-Nummer, Uhr, Rückfall-Zähler, laufende Nummer, MQTT noch leer)."""
    nr: int
    start: float
    rueckfall: int
    lauf: int
    mqtt_leer: bool = False


def _ablegen(k: tuple, status: int, kopf: list, body: bytes, b: _Beginn, stand: str) -> None:
    if status != 200 or _RUECKFALL[0] != b.rueckfall or b.mqtt_leer:
        return
    pfad, q = k[0], dict(k[1])
    kl, ende = klasse(pfad, q, heute())
    anlage = anlage_des_pfads(pfad)
    w = _wirkung_seit(b.nr, anlage, kl, ende)
    if w == "hart":
        return
    alt = A.d.get(k)
    if alt is not None and alt.beginn > b.lauf:
        return              # eine jüngere Rechnung liegt schon ab («Aktualisieren» während einer langsamen Rechnung)
    if alt is not None:
        A.bytes -= len(A.d.pop(k).body)
    A.d[k] = _Eintrag(status, kopf, body, stand, _gilt_bis(kl, b.start), anlage, kl, ende, veraltet=(w == "alt"),
                      beginn=b.lauf)
    A.bytes += len(body)
    while A.bytes > OBERGRENZE_BYTES and len(A.d) > 1:
        A.bytes -= len(A.d.popitem(last=False)[1].body)


def lernen(k: tuple) -> None:
    A.gelernt[k] = uhr()
    A.gelernt.move_to_end(k)
    while len(A.gelernt) > OBERGRENZE_GELERNT:
        A.gelernt.popitem(last=False)


# ── Köpfe ───────────────────────────────────────────────────────────────────


def _ablage_kopf(kopf: list) -> list:
    """Die Köpfe der Route ohne die, die vom Anfrage-Kopf ``Origin`` abhängen (CORS) und ohne den Stand."""
    out = []
    for h, v in kopf:
        name = h.lower()
        if name.startswith(b"access-control-") or name == KOPF_STAND:
            continue
        if name == b"vary":
            rest = b", ".join(t.strip() for t in v.split(b",") if t.strip().lower() != b"origin")
            if not rest:
                continue
            v = rest
        out.append((h, v))
    return out


def _doppelter_parameter(query_string: bytes) -> bool:
    """Nennt die Abfrage einen Parameter mehrfach? (Die Route nimmt den letzten Wert; der Schlüssel sortiert — A7.)"""
    namen = [n for n, _ in parse_qsl(query_string.decode("latin-1"), keep_blank_values=True)]
    return len(namen) != len(set(namen))


def _hat_kopf(scope, name: bytes) -> bool:
    return any(h == name for h, _ in scope.get("headers", []))


def _anlage_der_schreibung(scope) -> Optional[int]:
    """``anlage_id`` aus dem Pfad der Route, die die Schreibung trifft; ``None`` (alle Anlagen), wenn keine."""
    from starlette.routing import Match

    app = scope.get("app")
    for r in getattr(getattr(app, "router", None), "routes", ()):
        try:
            m, kind = r.matches(scope)
        except Exception:  # noqa: BLE001
            continue
        if m == Match.FULL:
            wert = (kind.get("path_params") or {}).get("anlage_id")
            try:
                return int(wert) if wert is not None else None
            except (TypeError, ValueError):
                return None
    return None


# ── Middleware ──────────────────────────────────────────────────────────────


class Vorhalten:
    """ASGI-Middleware (äußerste Schicht, vor ``SchwereAbrufeNacheinander``). ``cors``: dieselben Schlüsselwörter wie
    ``CORSMiddleware`` der App — eine Antwort aus der Ablage bekommt ihre CORS-Köpfe wie eine frisch gerechnete."""

    def __init__(self, app, cors: Optional[dict] = None) -> None:
        self.app = app
        self._cors = None
        if cors is not None:
            from starlette.middleware.cors import CORSMiddleware

            self._cors = CORSMiddleware(self._aus_der_ablage, **cors)

    async def __call__(self, scope, receive, send) -> None:
        if AUS or scope.get("type") != "http" or not scope.get("path", "").startswith("/api/"):
            await self.app(scope, receive, send)
            return
        methode, pfad = scope.get("method", ""), scope["path"]
        if MESSUNG and pfad.startswith("/api/_vorhalten/"):
            from backend.services.vorhalten_fuellen import steuerung

            await steuerung(scope, receive, send)
            return
        if methode not in _OHNE_WIRKUNG:
            await self._schreibung(scope, receive, send)
            return
        # Ein Lese-Abruf schreibt nur automatisch (Heilung, Wetter-Speicherung, Festschreiben) — Anfragen des Füll-Laufs
        # ausgenommen: ihre Schreibungen verwerfen, damit kein Lauf sich selbst wieder anstößt (N-834).
        token = None if _hat_kopf(scope, KOPF_FUELLEN) else automatisch.set(True)
        try:
            if not vorhaltbar(methode, pfad) or _doppelter_parameter(scope.get("query_string", b"")):
                await self.app(scope, receive, send)
            else:
                await self._lesen(scope, receive, send, pfad)
        finally:
            if token is not None:
                automatisch.reset(token)

    async def _schreibung(self, scope, receive, send) -> None:
        anlage = _anlage_der_schreibung(scope)
        verwerfen(anlage)

        async def send_w(msg):
            await send(msg)
            if msg["type"] == "http.response.body" and not msg.get("more_body"):
                verwerfen(anlage)

        try:
            await self.app(scope, receive, send_w)
        finally:
            verwerfen(anlage)
            for h in list(_HOERER):
                h(anlage, "nach_schreibung")

    async def _lesen(self, scope, receive, send, pfad) -> None:
        k = schluessel(pfad, scope.get("query_string", b""))
        fuellen = _hat_kopf(scope, KOPF_FUELLEN)
        frisch = _hat_kopf(scope, KOPF_FRISCH)
        if fuellen:
            token = im_fuell_lauf.set(True)
            try:
                await self._nach_warten(scope, receive, send, k, pfad, nur_frisch=True)
            finally:
                im_fuell_lauf.reset(token)
            return
        lernen(k)
        A.besuche += 1
        try:
            e = None if frisch else gueltig(k)
            if e is not None:
                A.treffer += 1
                await self._ausliefern(scope, receive, send, e)
            elif frisch:
                A.fehl += 1
                await self._rechnen(scope, receive, send, k, pfad)
            else:
                A.fehl += 1
                await self._nach_warten(scope, receive, send, k, pfad, nur_frisch=False)
        finally:
            A.besuche -= 1
            A.letzter_besuch = time.monotonic()

    async def _nach_warten(self, scope, receive, send, k, pfad, *, nur_frisch: bool) -> None:
        ev = A.im_flug.get(k)
        if ev is not None:          # dieselbe Antwort rechnet gerade — warten und sie nehmen
            await ev.wait()
            e = gueltig(k, nur_frisch=nur_frisch)
            if e is not None:
                await self._ausliefern(scope, receive, send, e)
                return
        await self._rechnen(scope, receive, send, k, pfad)

    async def _ausliefern(self, scope, receive, send, e: _Eintrag) -> None:
        scope = dict(scope)
        scope["eedc_vorhalten_eintrag"] = e
        if self._cors is not None:
            await self._cors(scope, receive, send)
        else:
            await self._aus_der_ablage(scope, receive, send)

    @staticmethod
    async def _aus_der_ablage(scope, receive, send) -> None:
        e: _Eintrag = scope["eedc_vorhalten_eintrag"]
        kopf = list(e.kopf) + [(KOPF_STAND, e.stand.encode())]
        await send({"type": "http.response.start", "status": e.status, "headers": kopf})
        await send({"type": "http.response.body", "body": e.body})

    async def _rechnen(self, scope, receive, send, k, pfad) -> None:
        ev = A.im_flug.get(k)
        eigen = ev is None
        if eigen:
            ev = A.im_flug[k] = asyncio.Event()
        A.beginne += 1
        b = _Beginn(A.nr, uhr(), _RUECKFALL[0], A.beginne, _mqtt_noch_leer())
        stand = datetime.fromtimestamp(b.start).isoformat(timespec="seconds")
        teile: list[bytes] = []
        kopf: dict = {}

        async def fang(msg):
            if msg["type"] == "http.response.start":
                kopf["status"] = msg.get("status", 0)
                kopf["kopf"] = _ablage_kopf(msg.get("headers", []))
                if kopf["status"] == 200:       # Fehlerantworten ohne Stand (sie werden nie abgelegt)
                    msg = dict(msg, headers=list(msg.get("headers", [])) + [(KOPF_STAND, stand.encode())])
            elif msg["type"] == "http.response.body":
                teile.append(msg.get("body", b""))
                if not msg.get("more_body"):
                    # vor dem Weiterreichen: der nächste Besuch findet die Antwort schon vor
                    _ablegen(k, kopf.get("status", 0), kopf.get("kopf", []), b"".join(teile), b, stand)
            await send(msg)

        try:
            await self.app(scope, receive, fang)
        finally:
            if eigen:
                A.im_flug.pop(k, None)
                ev.set()


# ── Schreiber ohne HTTP: Sitzungs-Haken beim commit ─────────────────────────

#: Tabellen, die vorgehaltene Routen lesen (gemessen 3.12.2026 an D1: Abfragen aller vorgehaltenen Routen) und deren
#: Zeilen eine Anlage und einen Tag tragen. Ohne Haken: ``kanal_statistik`` u. a. werden über Core geschrieben — dort
#: meldet ``merken.invalidiere``; ``mqtt_energy_snapshots`` (5-Minuten-Takt, nur Rückfall der Heilung, die den Wert in
#: ``sensor_snapshots`` schreibt) und Zwischenstände von ``sensor_snapshots`` außerhalb der vollen Stunde (Live-Heute,
#: nach 24 h gelöscht) gehören zur Klasse (a) und ihrem 15-Minuten-Takt.
_KLASSEN_NAMEN = (
    ("backend.models.monatsdaten", "Monatsdaten"),
    ("backend.models.investition", "InvestitionMonatsdaten"),
    ("backend.models.tages_energie_profil", "TagesZusammenfassung"),
    ("backend.models.tages_energie_profil", "TagesEnergieProfil"),
    ("backend.models.sensor_snapshot", "SensorSnapshot"),
    ("backend.models.anlage", "Anlage"),
    ("backend.models.investition", "Investition"),
    ("backend.models.kanal", "Kanal"),
    ("backend.models.kanal", "KanalQuelle"),
    ("backend.models.kanal", "KanalNachfuellung"),       # Marke «nachgefüllt»: der Leser nimmt davor Stand 0 wie HA
    ("backend.models.strompreis", "Strompreis"),
    ("backend.models.strompreis", "StrompreisZeitfenster"),
    ("backend.models.emob_ladeblock", "EmobLadeblock"),
    ("backend.models.pvgis_prognose", "PVGISPrognose"),
    ("backend.models.pvgis_prognose", "PVGISMonatsprognose"),
    ("backend.models.zuordnung_wechsel", "ZuordnungWechsel"),
)
_KLASSEN: Optional[tuple] = None
_INFO = "eedc_vorhalten_offen"
_ALLE = object()


def _klassen() -> tuple:
    global _KLASSEN
    if _KLASSEN is None:
        import importlib

        out = []
        for modul, name in _KLASSEN_NAMEN:
            try:
                out.append(getattr(importlib.import_module(modul), name))
            except (ImportError, AttributeError):
                logger.warning("Vorhalten: Modell %s.%s fehlt — Haken ohne diese Tabelle", modul, name)
        _KLASSEN = tuple(out)
    return _KLASSEN


def _tag_der_zeile(obj) -> Optional[date]:
    datum = getattr(obj, "datum", None)
    if isinstance(datum, date):
        return datum if not isinstance(datum, datetime) else datum.date()
    zp = getattr(obj, "zeitpunkt", None)
    if isinstance(zp, datetime):
        return (zp - timedelta(hours=1)).date()      # ein Stand um 00:00 schließt den Vortag
    beginn = getattr(obj, "beginn", None)          # Ladeblock: ab dem Tag seines Beginns
    if isinstance(beginn, datetime):
        return beginn.date()
    j, m = getattr(obj, "jahr", None), getattr(obj, "monat", None)
    if isinstance(j, int) and isinstance(m, int) and 1 <= m <= 12:
        return date(j, m, 1)
    return None


def _anlage_der_zeile(sitzung, obj) -> Any:
    anlage = getattr(obj, "anlage_id", None)
    if anlage is None and type(obj).__name__ == "Anlage":
        anlage = getattr(obj, "id", None)
    if anlage is None:
        from sqlalchemy.orm.util import identity_key

        for attr, modell in (("investition_id", "Investition"), ("kanal_id", "Kanal")):
            fremd = getattr(obj, attr, None)
            if fremd is None:
                continue
            kl = next((k for k in _klassen() if k.__name__ == modell), None)
            ziel = sitzung.identity_map.get(identity_key(kl, fremd)) if kl is not None else None
            anlage = getattr(ziel, "anlage_id", None)
            break
    return int(anlage) if anlage is not None else _ALLE


def _ist_zwischenstand(obj) -> bool:
    zp = getattr(obj, "zeitpunkt", None)
    return type(obj).__name__ == "SensorSnapshot" and isinstance(zp, datetime) and (zp.minute or zp.second)


#: (Anlage, MQTT-Schlüssel), die dieser Prozess schon in ``mqtt_energy_snapshots`` gesehen hat. Ein neuer Schlüssel ändert die
#: Menge ``snapshot.reader.mqtt_zaehler_keys`` (jede Historie) — und damit «hat dieses Feld einen Zähler» auch an vergangenen
#: Tagen (Wärme-Verteilung je Tag, E-Mobilität). Die 5-Minuten-Stände selbst sind nur Rückfall der Heilung (Klasse a).
_MQTT_GESEHEN: set = set()


def _mqtt_schluessel_neu(obj) -> bool:
    if type(obj).__name__ != "MqttEnergySnapshot":
        return False
    k = (getattr(obj, "anlage_id", None), getattr(obj, "energy_key", None))
    if k in _MQTT_GESEHEN:
        return False
    _MQTT_GESEHEN.add(k)
    return True


def _vereinige(ziel: dict, quelle: dict) -> None:
    """Marken ``{Anlage: ab Tag | None (ganzer Zeitraum)}`` zusammenführen: je Anlage der früheste Tag."""
    for anlage, von in quelle.items():
        if anlage not in ziel:
            ziel[anlage] = von
        else:
            bisher = ziel[anlage]
            ziel[anlage] = None if (von is None or bisher is None) else min(bisher, von)


def _grenze(sitzung):
    """Die Transaktions-Grenze, zu der eine Schreibung gerade gehört: der innerste Savepoint, sonst die äußere
    Transaktion."""
    return sitzung.get_nested_transaction() or sitzung.get_transaction()


def _umgebende(savepoint):
    """Die Grenze um einen Savepoint (der nächste äußere Savepoint bzw. die äußere Transaktion)."""
    t = savepoint.parent
    while t is not None and not t.nested and t.parent is not None:
        t = t.parent
    return t


def _nach_flush(sitzung, _kontext) -> None:
    try:
        klassen = _klassen()
        offen: dict = sitzung.info.setdefault(_INFO, {}).setdefault(_grenze(sitzung), {})
        for obj in sitzung.new:
            if _mqtt_schluessel_neu(obj):
                offen[_anlage_der_zeile(sitzung, obj)] = None
        geaendert = sitzung.dirty            # eine Eigenschaft, die je Zugriff neu zählt — einmal je flush
        for obj in itertools.chain(sitzung.new, geaendert, sitzung.deleted):
            if not isinstance(obj, klassen) or _ist_zwischenstand(obj):
                continue
            if obj in geaendert and not sitzung.is_modified(obj, include_collections=False):
                continue
            anlage, tag = _anlage_der_zeile(sitzung, obj), _tag_der_zeile(obj)
            bisher = offen.get(anlage, date.max)
            offen[anlage] = None if (tag is None or bisher is None) else min(bisher, tag)
    except Exception:  # noqa: BLE001 — der Haken darf keine Schreibung aufhalten
        logger.exception("Vorhalten: Sitzungs-Haken (flush) fehlgeschlagen")


def _nach_commit(sitzung) -> None:
    """Nur der äußerste commit meldet. SQLAlchemy ruft ``after_commit`` auch bei der Freigabe eines Savepoints (die
    Zeilen sind dann noch nicht festgeschrieben): dessen Marken gehen an die umgebende Transaktion (A5)."""
    marken: Optional[dict] = sitzung.info.get(_INFO)
    if not marken:
        return
    try:
        savepoint = sitzung.get_nested_transaction()
        if savepoint is not None:
            eigene = marken.pop(savepoint, None)
            if eigene:
                _vereinige(marken.setdefault(_umgebende(savepoint), {}), eigene)
            return
        sitzung.info.pop(_INFO, None)
        offen: dict = {}
        for m in marken.values():
            _vereinige(offen, m)
        for anlage, von in offen.items():
            quell_ereignis(None if anlage is _ALLE else anlage, von)
    except Exception:  # noqa: BLE001
        logger.exception("Vorhalten: Sitzungs-Haken (commit) fehlgeschlagen")


def _nach_rollback(sitzung) -> None:
    """Ein Savepoint-Rollback verwirft nur die Marken des Savepoints; die äußere Transaktion behält ihre (A5)."""
    marken: Optional[dict] = sitzung.info.get(_INFO)
    if not marken:
        return
    savepoint = sitzung.get_nested_transaction()
    if savepoint is not None:
        marken.pop(savepoint, None)
    else:
        sitzung.info.pop(_INFO, None)


def _merker_hoerer(anlage: Any, von: Optional[date], _bis: Optional[date]) -> None:
    quell_ereignis(anlage if isinstance(anlage, int) else None, von)


_ANGEMELDET = False


def anmelden() -> None:
    """Sitzungs-Haken an ``sqlalchemy.orm.Session`` und Hörer an den Kanal-Merkern — einmal je Prozess."""
    global _ANGEMELDET
    if _ANGEMELDET:
        return
    from sqlalchemy import event
    from sqlalchemy.orm import Session

    from backend.services.kanal import merken

    event.listen(Session, "after_flush", _nach_flush)
    event.listen(Session, "after_commit", _nach_commit)
    event.listen(Session, "after_rollback", _nach_rollback)
    merken.melde_hoerer(_merker_hoerer)
    _ANGEMELDET = True


def zustand() -> dict:
    """Zahlen für Messung und Diagnose (keine Inhalte)."""
    return {"eintraege": len(A.d), "bytes": A.bytes, "gelernt": len(A.gelernt), "treffer": A.treffer, "fehl": A.fehl,
            "verworfen": A.verworfen, "ereignisse": A.nr, "besuche": A.besuche, "mit_fuellen": A.mit_fuellen,
            "rueckfaelle": _RUECKFALL[0],
            "veraltet": sum(1 for e in A.d.values() if e.veraltet),
            "klasse_b": sum(1 for e in A.d.values() if e.klasse == "b")}
