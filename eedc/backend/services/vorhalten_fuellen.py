"""
Füll-Lauf der vorgehaltenen Antworten (Ladezeiten, Stufe 2 — 3.12.2026; Ablage und Regeln in ``core/vorhalten.py``).

Der Lauf ruft die vorgehaltenen GET-Routen **über ASGI durch die volle Kette** (also durch die Reihe aus Stufe 1), eine
Anfrage nach der anderen, alle Anlagen nacheinander — keine Route wird anders gerechnet als bei einem Besuch. Er beginnt
keine neue Anfrage, solange ein Besuch rechnet oder wartet (Vorrang der Besuche).

**Wann er läuft** (nur mit Scheduler; ohne ihn — Demo, ``EEDC_DISABLE_SCHEDULER=true`` — legen nur Besuche ab):

* ``start``: einmal nach dem Start (``START_S``, dann nach der Besuchs-Ruhe). Reihenfolge **Monat, Jahr, übrige Sichten, Daten-Checker zuletzt** —
  gemessen 3.12.: mit dem Daten-Checker zuerst wartete der erste Monats-Besuch 1,6–1,9 s hinter ihm.
* ``takt``: nach jedem Stundenlauf (``sensor_snapshot``) und nach ``energie_profil_heute`` (Scheduler-Hörer) — rechnet alle
  Antworten der Klasse (a) neu.
* ``schreibung``: ``VERZUG_SCHREIBUNG_S`` nach dem Ende einer Änderung von Hand — die Anlage wurde verworfen und wird neu
  gefüllt (Besuche haben Vorrang).
* ``veraltet``: ``VERZUG_QUELLE_S`` nach einem Quell-Ereignis (Schreiber ohne HTTP) — füllt, was verworfen oder veraltet ist;
  jede Liste trägt dazu jeden veralteten Eintrag der Anlage aus der Ablage (``_veraltete``, N-834) — keine Antwort bleibt
  länger «alt» als bis zum nächsten Lauf.
* ``nacht``: Scheduler-Job ``vorhalten_nacht`` (06:37, nach allen Nacht-Jobs bis 06:20 und in einer Minute ohne anderen
  Job) — verwirft alle Antworten der Klasse (b) und füllt alle vergangenen Monate und Jahre jeder Anlage neu.
* ``nachfuellen`` (Nachmessung 3.12., B): im Leerlauf nach jedem anderen Lauf — fehlt eine Antwort der Nacht-Liste (nach
  dem Start; nach einem Verwerfen der Klasse (b) durch eine Schreibung), füllt er sie, höchstens einmal je
  ``NACHFUELLEN_ABSTAND_S``. Besuche haben Vorrang wie immer; ein anderer Auftrag (Takt, Schreibung) unterbricht ihn.

Der Executor des Schedulers (``_JobExecutor``) setzt ``vorhalten.aus_scheduler`` für jeden Job — nur dessen Schreibungen
lassen eine Antwort der Klasse (a) «veraltet» weiterleben. Der Füll-Lauf selbst läuft in einem eigenen, leeren Kontext.

Die Listen tragen die Schlüssel, die das Frontend stellt (Test ``test_vorhalten.py`` gegen eine aufgezeichnete URL-Liste);
dazu jeder Schlüssel, den ein Besuch in den letzten 24 h gestellt hat (gelernt).
"""

from __future__ import annotations

import asyncio
import calendar
import contextvars
import json
import logging
import os
import time
from datetime import date, datetime
from typing import Optional
from urllib.parse import parse_qsl, urlencode

from backend.core import vorhalten as vh

logger = logging.getLogger(__name__)

#: Der Start-Lauf beginnt frühestens so lange nach dem Start — und dann erst nach der Besuchs-Ruhe. Gemessen 3.12. (Bau, D1,
#: Besuch in der ersten Sekunde nach dem Start): mit 1 s rechnete die erste Lauf-Anfrage neben dem ersten Besuch, *Cockpit →
#: Tag* brauchte 7,1 statt 3,8 s (die Tages-Abrufe stehen nicht in der Reihe und teilen sich die Rechenzeit mit ihr).
START_S = float(os.environ.get("EEDC_VORHALTEN_START_S", "10"))
VERZUG_SCHREIBUNG_S = 2.0
VERZUG_QUELLE_S = 10.0
#: Der Lauf beginnt eine Anfrage erst, wenn seit dem Ende des letzten Besuchs so viel Zeit vergangen ist — eine Sicht stellt
#: ihre Abrufe in Schüben; ohne die Pause schöbe sich eine Lauf-Anfrage zwischen zwei Abrufe desselben Besuchs (gemessen 3.12.:
#: ein Fehltreffer wartet sonst hinter der gerade laufenden Lauf-Anfrage).
BESUCH_RUHE_S = 1.0
#: Gelernte Schlüssel, die länger nicht besucht wurden, füllt der Lauf nicht mehr (alte Tages-Schlüssel).
GELERNT_FRISCH_S = 24 * 3600
#: Die Nacht-Liste wird im Leerlauf höchstens so oft nachgefüllt (Lauf mit mindestens einem Abruf). Gemessen 3.12. an D1:
#: die volle Nacht-Liste kostet 49 s CPU (239 Abrufe), mit HA 91 s — einmal je Stunde höchstens ≈ 1,4 bzw. 2,5 % eines Kerns.
NACHFUELLEN_ABSTAND_S = 3600.0
#: Rang der Lauf-Arten — ein wartender Auftrag nimmt den höchsten.
_RANG = ("veraltet", "schreibung", "takt", "start", "nacht")
_NACH_JOBS = frozenset({"sensor_snapshot", "energie_profil_heute"})


class _Zustand:
    def __init__(self) -> None:
        self.app = None
        self.offen: dict = {}            # Anlage (None = alle) -> Art
        self.wecker: Optional[asyncio.TimerHandle] = None
        self.task: Optional[asyncio.Task] = None
        self.laeuft = False
        self.laeufe: list[dict] = []
        #: ``time.monotonic`` des letzten Nachfüll- oder Nacht-Laufs mit Abrufen (``None``: noch keiner).
        self.nachgefuellt: Optional[float] = None
        self.nachfuell_wecker: Optional[asyncio.TimerHandle] = None


Z = _Zustand()


# ── Listen ──────────────────────────────────────────────────────────────────


def _monat(a: int, j: int, m: int) -> list[str]:
    letzt = calendar.monthrange(j, m)[1]
    von, bis = f"{j}-{m:02d}-01", f"{j}-{m:02d}-{letzt:02d}"
    return [f"/api/aktueller-monat/{a}?jahr={j}&monat={m}", f"/api/energie-profil/{a}/tage-werte?von={von}&bis={bis}",
            f"/api/energie-profil/{a}/monat?jahr={j}&monat={m}", f"/api/energie-profil/{a}/waerme-verlauf?von={von}&bis={bis}",
            f"/api/energie-profil/{a}/waerme-verteilung?sicht=monat&jahr={j}&monat={m}"]


def _jahr(a: int, j: int) -> list[str]:
    return [f"/api/cockpit/jahr/{a}?jahr={j}", f"/api/energie-profil/{a}/waerme-verteilung?sicht=jahr&jahr={j}",
            f"/api/cockpit/komponenten-zeitreihe/{a}?jahr={j}"]


def _tag(a: int, d: date) -> list[str]:
    t = d.isoformat()
    return [f"/api/energie-profil/{a}/stunden?datum={t}", f"/api/energie-profil/{a}/tag-detail?datum={t}",
            f"/api/energie-profil/{a}/waerme-verlauf-stunden?datum={t}",
            f"/api/energie-profil/{a}/waerme-verteilung?sicht=tag&datum={t}",
            f"/api/energie-profil/{a}/waerme-temperaturen-stunden?datum={t}"]


def start_liste(anlagen: list[int], heute: date) -> list[str]:
    """Die festen Schlüssel der Sichten, Reihenfolge Monat · Jahr · übrige · Daten-Checker — je Gruppe alle Anlagen. Was die
    Sichten aus ihren ersten Antworten wählen (Tag, Monat-Kandidaten, Jahr, ROI mit Tarif), leitet der Lauf danach ab
    (``services/vorhalten_auswahl.py``, N-834 Nachtrag)."""
    from backend.services import vorhalten_auswahl as wahl

    j, m = heute.year, heute.month
    vj, vm = (j, m - 1) if m > 1 else (j - 1, 12)
    monat, jahr, uebrige, checker = [], [], [], []
    for a in anlagen:
        monat += [wahl.liste_streng_url(a), wahl.liste_voll_url(a)] + _monat(a, j, m)
        jahr += [f"/api/cockpit/nachhaltigkeit/{a}"] + _jahr(a, j)
        # `tag-detail` von heute: der Überblick der Komponenten fragt ihn immer (`useLiveUeberblick.ts`).
        uebrige += [wahl.fenster_url(a, heute), f"/api/energie-profil/{a}/tag-detail?datum={heute.isoformat()}",
                    f"/api/aussichten/finanzen/{a}?monate=12", f"/api/investitionen/roi/{a}",
                    f"/api/aussichten/langfristig/{a}?monate=12", f"/api/aussichten/trend/{a}?jahre=5",
                    f"/api/investitionen/dashboard/waermepumpe/{a}", f"/api/investitionen/dashboard/speicher/{a}",
                    f"/api/cockpit/komponenten-zeitreihe/{a}", f"/api/aktueller-monat/{a}?jahr={vj}&monat={vm}"]
        checker.append(f"/api/system/daten-check/{a}")
    return monat + jahr + uebrige + checker


async def _erster_monat(db, a: int) -> Optional[tuple[int, int]]:
    from sqlalchemy import text

    t = (await db.execute(text("SELECT MIN(datum) FROM tages_zusammenfassung WHERE anlage_id=:a"), {"a": a})).scalar()
    m = (await db.execute(text("SELECT MIN(jahr*100+monat) FROM monatsdaten WHERE anlage_id=:a"), {"a": a})).scalar()
    kand = []
    if t:
        d = date.fromisoformat(str(t)[:10])
        kand.append(d.year * 100 + d.month)
    if m:
        kand.append(int(m))
    return divmod(min(kand), 100) if kand else None


async def nacht_liste(anlagen: list[int], heute: date) -> list[str]:
    """Klasse (b): alle vergangenen Monate und Jahre je Anlage, ab dem ersten Monat mit Tages- oder Monatsdaten."""
    from backend.core.database import async_session_maker

    out: list[str] = []
    async with async_session_maker() as db:
        for a in anlagen:
            ab = await _erster_monat(db, a)
            if ab is None:
                continue
            j, m = ab
            while (j, m) < (heute.year, heute.month):
                out += _monat(a, j, m)
                j, m = (j + 1, 1) if m == 12 else (j, m + 1)
            for jj in range(ab[0], heute.year):
                out += _jahr(a, jj)
    # Nur Klasse (b): ``cockpit/jahr`` eines vergangenen Jahres ist (a) (A1) und hielte in der Ablage nur 15 min.
    return [u for u in out if vh.klasse(u.partition("?")[0], dict(_schluessel_der_url(u)[1]), heute)[0] == "b"]


def _gelernte(anlagen: set[int], bekannt: set) -> list[str]:
    grenze = vh.uhr() - GELERNT_FRISCH_S
    out = []
    for k, zeit in reversed(list(vh.A.gelernt.items())):
        if zeit >= grenze and k not in bekannt and vh.anlage_des_pfads(k[0]) in anlagen:
            out.append(k[0] + ("?" + urlencode(list(k[1])) if k[1] else ""))
    return out


def _veraltete(anlagen: set[int]) -> list[str]:
    """Jede als «veraltet» abgelegte Antwort der Anlagen — auch eine, deren Schlüssel weder in der Start-Liste noch unter
    den gelernten steht (N-834: sonst bliebe sie bis zum Ablauf alt)."""
    return [k[0] + ("?" + urlencode(list(k[1])) if k[1] else "") for k, e in list(vh.A.d.items())
            if e.veraltet and e.anlage in anlagen]


def _schluessel_der_url(url: str) -> tuple:
    pfad, _, qs = url.partition("?")
    return vh.schluessel(pfad, qs)


# ── Lauf ────────────────────────────────────────────────────────────────────


async def _rufe(app, url: str, koerper: Optional[list] = None) -> int:
    pfad, _, qs = url.partition("?")
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http",
             "path": pfad, "raw_path": pfad.encode(), "query_string": qs.encode(), "root_path": "",
             "headers": [(b"host", b"vorhalten"), (vh.KOPF_FUELLEN, b"1")], "client": ("127.0.0.1", 0),
             "server": ("127.0.0.1", 0)}
    status: dict = {}

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg):
        if msg["type"] == "http.response.start":
            status["s"] = msg["status"]
        elif koerper is not None and msg["type"] == "http.response.body":
            koerper.append(msg.get("body", b""))

    await app(scope, receive, send)
    return status.get("s", 0)


async def _lies(url: str) -> Optional[bytes]:
    """Der Körper einer Antwort, aus der eine Sicht ihren Schlüssel wählt: vorgehalten aus der Ablage (der Lauf hat sie eben
    gerechnet), sonst über die Route."""
    k = _schluessel_der_url(url)
    if vh.vorhaltbar("GET", k[0]):
        e = vh.gueltig(k)
        return e.body if e is not None and e.status == 200 else None
    teile: list = []
    return b"".join(teile) if await _rufe(Z.app, url, teile) == 200 else None


async def _abgeleitete(anlagen: list[int], bekannt: set) -> list[str]:
    """Die Schlüssel, die die Sichten aus ihren ersten Antworten wählen (``services/vorhalten_auswahl.py``)."""
    from backend.services import vorhalten_auswahl as wahl

    heute = vh.heute()
    out: list[str] = []
    for a in anlagen:
        e = await wahl.eingaben(a, heute, _lies)
        for u in wahl.abgeleitete_urls(a, heute, tag_urls=_tag, monat_urls=_monat, jahr_urls=_jahr, **e):
            k = _schluessel_der_url(u)
            if k not in bekannt:
                bekannt.add(k)
                out.append(u)
    return out


async def _anlagen() -> list[int]:
    from sqlalchemy import text

    from backend.core.database import async_session_maker

    async with async_session_maker() as db:
        return [int(x) for (x,) in (await db.execute(text("SELECT id FROM anlagen ORDER BY id"))).all()]


def _noetig(url: str, art: str) -> bool:
    k = _schluessel_der_url(url)
    if art in ("takt", "start", "nacht") and vh.klasse(k[0], dict(k[1]), vh.heute())[0] == "a":
        return True
    return vh.gueltig(k, nur_frisch=True) is None


async def _liste(ziel: Optional[set[int]], art: str) -> list[str]:
    alle = await _anlagen()
    anl = [a for a in alle if ziel is None or a in ziel]
    heute = vh.heute()
    if art == "nachfuellen":
        return await nacht_liste(anl, heute)
    liste = start_liste(anl, heute)
    checker = [u for u in liste if "/system/daten-check/" in u]
    liste = [u for u in liste if u not in checker]
    if art == "nacht":
        liste += await nacht_liste(anl, heute)
    liste += _gelernte(set(anl), {_schluessel_der_url(u) for u in liste + checker})
    bekannt = {_schluessel_der_url(u) for u in liste + checker}
    liste += [u for u in _veraltete(set(anl)) if _schluessel_der_url(u) not in bekannt]
    return liste + checker


async def _abarbeiten(urls: list[str], art: str, zaehler: dict) -> bool:
    """Die Schlüssel nacheinander rechnen (Besuche haben Vorrang). True, wenn ein anderer Auftrag das Nachfüllen
    unterbricht."""
    for url in urls:
        while vh.A.besuche > 0 or time.monotonic() - vh.A.letzter_besuch < BESUCH_RUHE_S:   # Vorrang der Besuche
            await asyncio.sleep(0.02)
        if art == "nachfuellen" and Z.offen:      # ein anderer Auftrag hat Vorrang; danach geht es weiter
            return True
        if not _noetig(url, art):
            continue
        st = await _rufe(Z.app, url)
        zaehler["n"] += 1
        zaehler["fehler"] += st != 200
    return False


async def _ein_lauf(ziel: Optional[set[int]], art: str) -> dict:
    # MQTT nach dem Start (``vorhalten._mqtt_noch_leer``): was jetzt gerechnet würde, legt die Ablage nicht ab — der Lauf
    # wartet auf die erste Nachricht bzw. das Ende der Frist, statt umsonst zu rechnen (ein Nachfüll-Lauf zählte sonst als
    # erledigt). Retained Topics liefert der Broker direkt nach dem Subscribe (`mqtt_inbound_service._subscribe_loop`).
    while vh._mqtt_noch_leer():
        await asyncio.sleep(1.0)
    t0, c0 = time.time(), time.process_time()
    if art == "nacht":
        vh.nacht()
    vh.A.takt_laeuft = art in ("takt", "start", "nacht")
    zaehler = {"n": 0, "fehler": 0}
    unterbrochen = False
    try:
        liste = await _liste(ziel, art)
        checker = [u for u in liste if "/system/daten-check/" in u]
        unterbrochen = await _abarbeiten([u for u in liste if u not in checker], art, zaehler)
        if art != "nachfuellen" and not unterbrochen:
            # N-834 Nachtrag: was die Sichten aus den eben gerechneten Antworten wählen — vor dem Daten-Checker.
            anl = [a for a in await _anlagen() if ziel is None or a in ziel]
            abgeleitet = await _abgeleitete(anl, {_schluessel_der_url(u) for u in liste})
            unterbrochen = await _abarbeiten(abgeleitet, art, zaehler)
        if not unterbrochen:
            unterbrochen = await _abarbeiten(checker, art, zaehler)
    finally:
        vh.A.takt_laeuft = False
    n, fehler = zaehler["n"], zaehler["fehler"]
    if art in ("nacht", "nachfuellen") and n and not unterbrochen:
        Z.nachgefuellt = time.monotonic()
    lauf = {"art": art, "anlagen": sorted(ziel) if ziel else "alle",
            "start": datetime.fromtimestamp(t0).isoformat(timespec="seconds"), "dauer_s": round(time.time() - t0, 2),
            "cpu_s": round(time.process_time() - c0, 2), "abrufe": n, "nicht_200": fehler, "unterbrochen": unterbrochen,
            **vh.zustand()}
    Z.laeufe = (Z.laeufe + [lauf])[-50:]
    logger.info("Vorhalten: Lauf %s", lauf)
    return lauf


async def _arbeiter() -> None:
    Z.laeuft = True
    try:
        while True:
            while Z.offen:
                offen, Z.offen = Z.offen, {}
                art = max(offen.values(), key=_RANG.index)
                ziel = None if None in offen else set(offen)
                try:
                    await _ein_lauf(ziel, art)
                except Exception:  # noqa: BLE001 — ein gescheiterter Lauf lässt nur die Ablage leerer
                    logger.exception("Vorhalten: Lauf %s fehlgeschlagen", art)
            try:
                if not await _nachfuellen_im_leerlauf():
                    break
            except Exception:  # noqa: BLE001
                logger.exception("Vorhalten: Nachfüllen fehlgeschlagen")
                break
    finally:
        Z.laeuft = False


async def _nacht_liste_luecke() -> bool:
    """Fehlt eine Antwort der Nacht-Liste in der Ablage?"""
    urls = await nacht_liste(await _anlagen(), vh.heute())
    return any(_schluessel_der_url(u) not in vh.A.d for u in urls)


async def _nachfuellen_im_leerlauf() -> bool:
    """Leerlauf (B): die Nacht-Liste nachfüllen, höchstens einmal je ``NACHFUELLEN_ABSTAND_S``. True, wenn ein Lauf
    gerechnet hat (der Arbeiter prüft danach erneut, ob Aufträge warten)."""
    if not await _nacht_liste_luecke():
        return False
    warten = 0.0 if Z.nachgefuellt is None else Z.nachgefuellt + NACHFUELLEN_ABSTAND_S - time.monotonic()
    if warten > 0:
        if Z.nachfuell_wecker is not None:
            Z.nachfuell_wecker.cancel()
        Z.nachfuell_wecker = asyncio.get_running_loop().call_later(warten, _nachfuellen_faellig)
        return False
    if Z.nachfuell_wecker is not None:
        Z.nachfuell_wecker.cancel()
        Z.nachfuell_wecker = None
    lauf = await _ein_lauf(None, "nachfuellen")
    return bool(lauf["abrufe"]) or bool(lauf["unterbrochen"])


def _neuer_arbeiter() -> None:
    # Ein eigener, leerer Kontext: der Lauf erbt weder ``aus_scheduler`` (ein Scheduler-Hörer hat ihn vielleicht
    # angestoßen) noch den Kontext einer Anfrage.
    Z.task = asyncio.get_running_loop().create_task(_arbeiter(), context=contextvars.Context())


def _wecken() -> None:
    Z.wecker = None
    if Z.app is not None and (Z.task is None or Z.task.done()):
        _neuer_arbeiter()


def _nachfuellen_faellig() -> None:
    Z.nachfuell_wecker = None
    if Z.app is not None and vh.A.mit_fuellen and (Z.task is None or Z.task.done()):
        _neuer_arbeiter()


def anstossen(anlage: Optional[int], art: str, verzug_s: float = 0.0) -> None:
    """Einen Lauf für die Anlage (``None``: alle) vormerken; läuft gerade einer, folgt er ihm."""
    if Z.app is None or not vh.A.mit_fuellen:
        return
    bisher = Z.offen.get(anlage)
    Z.offen[anlage] = art if bisher is None else max(bisher, art, key=_RANG.index)
    try:
        schleife = asyncio.get_running_loop()
    except RuntimeError:
        return
    if Z.wecker is not None:
        Z.wecker.cancel()           # nachlaufender Verzug: mehrere Schreibungen kurz hintereinander, ein Lauf
    Z.wecker = schleife.call_later(verzug_s, _wecken)


def _hoerer(anlage: Optional[int], art: str) -> None:
    if art == "nach_schreibung":
        anstossen(anlage, "schreibung", VERZUG_SCHREIBUNG_S)
    elif art == "quelle":
        anstossen(anlage, "veraltet", VERZUG_QUELLE_S)


def nach_job(job_id: str, erfolg: bool) -> None:
    """Scheduler-Hörer: nach dem Stundenlauf und nach ``energie_profil_heute`` die Klasse (a) neu füllen."""
    if erfolg and job_id in _NACH_JOBS:
        anstossen(None, "takt")


async def nacht_job() -> None:
    """Scheduler-Job ``vorhalten_nacht``: Klasse (b) verwerfen und alle Anlagen neu füllen."""
    anstossen(None, "nacht")


def _scheduler_hoerer(ereignis) -> None:
    try:
        nach_job(ereignis.job_id, ereignis.exception is None)
    except Exception as e:  # noqa: BLE001 — der Hörer darf den Scheduler nie stören
        logger.debug("Vorhalten nach %s nicht angestoßen: %s", ereignis.job_id, e)


def _job_executor():
    """Der Standard-Executor des Schedulers, der für jeden Job ``vorhalten.aus_scheduler`` setzt: ``create_task`` übernimmt
    den Kontext beim Anlegen, also gilt die Marke im Job und in jeder Aufgabe, die er anlegt (A3). Jobs ohne ``async``
    liefen im Thread-Pool ohne Kontext (es gibt keine) — ihre Schreibungen verwürfen hart."""
    from apscheduler.executors.asyncio import AsyncIOExecutor

    class _JobExecutor(AsyncIOExecutor):
        def _do_submit_job(self, job, run_times):
            token = vh.aus_scheduler.set(True)
            try:
                return super()._do_submit_job(job, run_times)
            finally:
                vh.aus_scheduler.reset(token)

    return _JobExecutor()


def beim_scheduler_anmelden(scheduler) -> None:
    """Am APScheduler (vor ``start``): der Executor mit der Marke ``aus_scheduler``, Job ``vorhalten_nacht`` (06:37) und
    der Hörer für ``nach_job`` (``services/scheduler.py``)."""
    from apscheduler.events import EVENT_JOB_EXECUTED
    from apscheduler.triggers.cron import CronTrigger

    try:
        scheduler.add_executor(_job_executor(), "default")
    except ValueError:      # schon ein Standard-Executor (anders gebauter Scheduler) — dann verwirft jede Schreibung hart
        logger.warning("Vorhalten: Scheduler hat schon einen Standard-Executor — Job-Schreibungen verwerfen hart")
    scheduler.add_job(nacht_job, CronTrigger(hour=6, minute=37), id="vorhalten_nacht",
                      name="Vorgehaltene Antworten: Nacht-Lauf (06:37)", replace_existing=True)
    scheduler.add_listener(_scheduler_hoerer, EVENT_JOB_EXECUTED)


async def vorhalten_start_lauf() -> None:
    await asyncio.sleep(START_S)
    anstossen(None, "start")


def starte(app, mit_scheduler: bool) -> bool:
    """Start-Phase der Lifespan: Füll-Lauf nur mit Scheduler (dann legt der Aufrufer ``vorhalten_start_lauf`` als Aufgabe
    an); ohne ihn legen nur Besuche ab, 15 min gültig."""
    vh.A.mit_fuellen = (bool(mit_scheduler) or vh.MESSUNG) and not vh.AUS     # Messung: Füll-Lauf auch ohne Scheduler
    if not vh.A.mit_fuellen:
        return False
    Z.app = app
    vh.melde_hoerer(_hoerer)
    return True


def zuruecksetzen() -> None:
    """Proben: Ablage, Ereignisse, Füll-Lauf und Hörer auf den Zustand eines frischen Prozesses ohne Scheduler."""
    for wecker in (Z.wecker, Z.nachfuell_wecker):
        if wecker is not None:
            wecker.cancel()
    if Z.task is not None and not Z.task.done():
        Z.task.cancel()
    Z.__init__()
    vh.zuruecksetzen()


# ── Steuerung (nur Messung, ``EEDC_VORHALTEN_MESSUNG=1``) ────────────────────


async def steuerung(scope, receive, send) -> None:
    q = dict(parse_qsl(scope.get("query_string", b"").decode()))
    pfad, methode = scope["path"], scope.get("method")
    if pfad == "/api/_vorhalten/fuellen" and methode == "POST":
        anstossen(None, q.get("art", "takt"))
        body = {"angestossen": True}
    elif pfad == "/api/_vorhalten/leeren" and methode == "POST":
        vh.leeren()
        body = {"geleert": True}
    else:
        body = {"laeuft": Z.laeuft or bool(Z.offen) or Z.wecker is not None, "laeufe": Z.laeufe, **vh.zustand()}
    b = json.dumps(body).encode()
    await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": b})
