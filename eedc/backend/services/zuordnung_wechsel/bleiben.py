"""«Bisherige Werte bleiben» auf einen Sensor aus Home Assistant — die Angaben des Dialogs («Ein Sensor je Feld», Abschnitt 3,
L7; Auftrag ``auftrag-bau-ein-sensor-je-feld-2026-11-24.md``, Konzept §3 L7 und §6).

«Bleiben» auf einen HA-Sensor ist der Einzug (``einzug.py``, L1): ab **T1** — der ersten Stunde, für die Home Assistant dem
Sensor Statistik führt — gelten seine Werte, auch für die Zeit vor dem Wechsel; Werte des Felds vor T1 bleiben, wie sie sind
(eingefroren). Es gibt kein «Der neue Sensor zählt ab» mehr (R4). **Vorschau = Lauf:** ``angaben`` liest T1 wie
``einzug.nachlauf`` (``ha_statistik_rand.erste_zeile`` bis zur letzten vollen Stunde, ``kanal/korrektur.fuell_ende``) und die Werte
vor T1 wie ``einzug._schreibe`` (Kanalzeile mit Wert vor T1, ``einzug._alte_zeilen``, oder ein Zählerstand vor T1).

Die Lagen (``lage`` der Prüf-Antwort):

* ``werte_davor`` — eedc hat Werte vor T1: der Dialog fragt behalten oder löschen und nennt ihren Zeitraum.
* ``ohne_werte_davor`` — keine Werte vor T1: keine Frage, nur Bestätigung (der Einzug hebt jede Zeile des Felds auf und der
  Sensor gilt für alle Zeit, Entscheid H4).
* ``ohne_statistik`` — Home Assistant ist erreichbar, führt für den Sensor aber noch keine Statistik-Stunde: «bleiben» wird
  abgelehnt (Entscheid H3, Prüf- und Schreib-Route); «löschen» bleibt möglich.
* ``ha_nicht_erreichbar`` — eedc kann T1 nicht lesen: «bleiben» wird angenommen, der Einzug wartet (stündlich angestoßen).

MQTT und «Keine» als neue Quelle haben hier keine Angaben (``None``): MQTT liest bei «bleiben» wie bisher (L11, ``rohstand``),
«Keine» beschreibt ``keine.py``.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import text

from backend.services.zuordnung_wechsel.abfrage import GrundFehlt

logger = logging.getLogger(__name__)

LAGE_WERTE_DAVOR = "werte_davor"
LAGE_OHNE_WERTE_DAVOR = "ohne_werte_davor"
LAGE_OHNE_STATISTIK = "ohne_statistik"
LAGE_HA_NICHT_ERREICHBAR = "ha_nicht_erreichbar"

#: Kopf der Frage (über den Antworten): seit wann Home Assistant den Sensor führt und was eedc davor hat (L7).
SATZ_SEIT = ("Home Assistant führt für {neu} Statistik seit {seit} Uhr. Ab dann übernimmt eedc seine Werte — auch für die Zeit "
             "vor diesem Wechsel.")
SATZ_WERTE_DAVOR = "Davor hat eedc für dieses Feld Werte vom {von} bis {bis} Uhr aus der bisherigen Quelle."
SATZ_KEINE_WERTE_DAVOR = ("Davor hat eedc für dieses Feld keine Werte — es gibt nichts zu behalten. Mit «Übernehmen» gelten die "
                          "Werte von {neu} für die ganze Zeit.")
#: Entscheid H3: «bleiben» nur auf einen Sensor, für den Home Assistant schon Statistik führt (Prüf- und Schreib-Route).
SATZ_OHNE_STATISTIK = ("Home Assistant führt für {neu} noch keine Statistik. «Bisherige Werte bleiben» geht deshalb noch nicht: "
                       "Stelle um, sobald Home Assistant für {neu} die erste volle Stunde führt; bis dahin zählt die bisherige "
                       "Quelle weiter. «Daten vor der Änderung löschen» geht schon jetzt.")
SATZ_HA_NICHT_ERREICHBAR = ("Home Assistant ist gerade nicht erreichbar — eedc kann noch nicht sehen, seit wann es {neu} führt. "
                            "Bei «Bisherige Werte bleiben» übernimmt eedc die Werte von {neu}, sobald Home Assistant wieder "
                            "erreichbar ist; es prüft das jede Stunde von selbst.")
#: Was «bleiben» tut (unter der Antwort; Konzept §6 Nr. 1, 2, 5).
SATZ_BEHALTEN = ("Die Werte bis {seit} Uhr bleiben, wie sie sind. eedc gleicht sie nicht mehr mit Home Assistant ab: eine spätere "
                 "Berichtigung der bisherigen Quelle kommt in eedc nicht an, und fehlende Stunden davor füllt eedc nicht mehr.")
SATZ_AB_T1 = ("Ab {seit} Uhr zählen nur die Werte von {neu}; was die bisherige Quelle ab dann gezählt hat, behält eedc nicht. "
              "Brauchst du beide, fasse sie in Home Assistant mit einem Template-Helfer zusammen und ordne ihn zu.")
SATZ_ERSETZT = "eedc ersetzt die Werte dieses Felds durch die von {neu} aus Home Assistant."
SATZ_TAGE = ("Die Tage ab dem {tag}, an denen sich dadurch Werte ändern, bildet eedc im Hintergrund neu; Wetter und Börsenpreis "
             "bleiben.")


def _uhr(t: datetime) -> str:
    return t.strftime("%d.%m.%Y %H:%M")


def _iso(t: Optional[datetime]) -> Optional[str]:
    return None if t is None else t.replace(microsecond=0).isoformat()


def ist_ha(q: Optional[dict]) -> bool:
    return isinstance(q, dict) and q.get("art") == "ha" and bool(q.get("entity_id"))


def _dienst(ha_svc):
    from backend.services.zuordnung_wechsel.abfrage import _dienst as d

    return d(ha_svc)


async def t1_des_sensors(eid: str, jetzt: datetime, ha_svc=None) -> tuple[Optional[datetime], bool]:
    """``(T1, erreichbar)`` — T1 wie ``einzug.nachlauf``: die erste Stundenzeile bis zur letzten vollen Stunde vor ``jetzt``.
    ``erreichbar`` ist ``False``, wenn eedc Home Assistant nicht lesen kann (dann ist T1 unbekannt)."""
    from backend.services.ha_statistik_rand import erste_zeile
    from backend.services.kanal.korrektur import fuell_ende

    svc = _dienst(ha_svc)
    if svc is None or not svc.is_available:
        return None, False
    try:
        erste = await asyncio.to_thread(erste_zeile, svc, eid, float(fuell_ende(int(jetzt.timestamp()))))
    except Exception as e:  # noqa: BLE001 — ein Lesefehler ist «nicht erreichbar», der Einzug wartet
        logger.warning("T1 von %s nicht lesbar: %s: %s", eid, type(e).__name__, e)
        return None, False
    return (None if erste is None else datetime.fromtimestamp(int(round(erste["start_ts"])))), True


#: Teil 2t (Punkt 6): die Stände bis einschließlich T1 (eine Sekunde Spielraum über der vollen Stunde).
BIS_T1 = timedelta(seconds=1)


async def werte_vor(db, anlage_id: int, key: str, t1: datetime) -> Optional[datetime]:
    """Das Ende der eigenen Werte des Felds vor T1 (``None`` = keine) — dieselbe Bedingung wie ``einzug._schreibe``: die letzte
    Kanalzeile mit Wert vor T1 (``einzug._alte_zeilen``) oder ein Zählerstand vor T1. Das Ende ist höchstens T1."""
    from backend.services.kanal.angaben import kanal_des_schluessels
    from backend.services.zuordnung_wechsel.einzug import _alte_zeilen

    ts = int(t1.timestamp())
    enden: list[datetime] = []
    kanal = await kanal_des_schluessels(db, anlage_id, key)
    if kanal is not None:
        _neu, davor = await _alte_zeilen(db, kanal.id, ts)
        if davor is not None:
            enden.append(datetime.fromtimestamp(min(ts, davor["start_ts"] + 3600)))
    # Teil 2t (Punkt 6): der Stand bei T1 zählt mit (``BIS_T1``) — ist er gespeichert, reichen die Werte bis T1; «Werte davor»
    # verlangt weiter einen Stand vor T1.
    stand_vor, stand_bis = (await db.execute(text(
        "SELECT max(CASE WHEN zeitpunkt < :z THEN zeitpunkt END), max(zeitpunkt) FROM sensor_snapshots WHERE anlage_id = :a "
        "AND sensor_key = :k AND zeitpunkt < :b"), {"a": anlage_id, "k": key, "z": t1.isoformat(sep=" "),
                                                     "b": (t1 + BIS_T1).isoformat(sep=" ")})).one()
    if stand_vor is not None:
        enden.append(datetime.fromisoformat(str(stand_bis)).replace(microsecond=0))
    return max(enden) if enden else None



def _monate_saetze(monate: list[tuple[int, int]]) -> list[str]:
    from backend.services.feld_loeschen import SATZ_MONAT, SATZ_MONATE, SATZ_MONATE_WEG
    from backend.services.verwerfen_vor_quellbeginn import _monate_text

    if not monate:
        return []
    return [(SATZ_MONAT if len(monate) == 1 else SATZ_MONATE).format(monate=_monate_text(monate)), SATZ_MONATE_WEG]


#: Abschnitt 2q (Wortlaut des Dialogs, Gernot 26.11.2026): die Antwort 1 bei einem Sensor aus Home Assistant — mit dem
#: Zeitpunkt, ab dem Home Assistant ihn führt; ohne bekannten Zeitpunkt (Home Assistant nicht erreichbar) ohne Zusatz.
ANTWORT_BLEIBEN = "Bisherige Werte bleiben"
ANTWORT_BLEIBEN_AB = "Bisherige Werte bleiben — ab {seit} Uhr zählt der neue Sensor"


def _antwort(lage: str, *, kopf: list[str], saetze: Optional[list[str]] = None, seit: Optional[datetime] = None,
             von: Optional[datetime] = None, bis: Optional[datetime] = None,
             monate: Optional[list[tuple[int, int]]] = None) -> dict[str, Any]:
    return {"lage": lage, "moeglich": lage != LAGE_OHNE_STATISTIK, "frage": lage != LAGE_OHNE_WERTE_DAVOR, "seit": _iso(seit),
            "werte_von": _iso(von), "werte_bis": _iso(bis), "monate": [f"{j}-{m:02d}" for j, m in monate or []],
            "kopf": kopf, "saetze": saetze or [],
            "antwort": ANTWORT_BLEIBEN if seit is None else ANTWORT_BLEIBEN_AB.format(seit=_uhr(seit))}


async def angaben(db, anlage_id: int, sensor_key: str, nachher: Optional[dict], *, jetzt: datetime,
                  erster_wert: Optional[datetime], ha_svc=None) -> Optional[dict[str, Any]]:
    """Die Angaben der Prüf-Antwort zu «bleiben» auf einen HA-Sensor (``None`` bei jeder anderen neuen Quelle): ``lage``,
    ``moeglich`` (H3), ``frage`` (ohne Werte vor T1 nur Bestätigung), T1 (``seit``), Zeitraum der Werte davor, gespeicherte
    Monate ab T1, ``kopf`` (über den Antworten) und ``saetze`` (was «bleiben» tut)."""
    from backend.services.feld_loeschen import gespeicherte_monate
    from backend.services.zuordnung_wechsel.nachtrag import quelle_text

    if not ist_ha(nachher):
        return None
    neu = quelle_text(nachher)
    t1, erreichbar = await t1_des_sensors(nachher["entity_id"], jetzt, ha_svc)
    if not erreichbar:
        return _antwort(LAGE_HA_NICHT_ERREICHBAR, kopf=[SATZ_HA_NICHT_ERREICHBAR.format(neu=neu)])
    if t1 is None:
        return _antwort(LAGE_OHNE_STATISTIK, kopf=[SATZ_OHNE_STATISTIK.format(neu=neu)])
    seit = _uhr(t1)
    bis = await werte_vor(db, anlage_id, sensor_key, t1)
    monate = await gespeicherte_monate(db, anlage_id, t1, jetzt)
    tage = SATZ_TAGE.format(tag=_tag(t1.date()))
    if bis is None:
        return _antwort(LAGE_OHNE_WERTE_DAVOR, seit=t1, monate=monate,
                        kopf=[SATZ_SEIT.format(neu=neu, seit=seit), SATZ_KEINE_WERTE_DAVOR.format(neu=neu)],
                        saetze=[SATZ_ERSETZT.format(neu=neu), tage, *_monate_saetze(monate)])
    von = erster_wert if erster_wert is not None and erster_wert < bis else bis
    return _antwort(LAGE_WERTE_DAVOR, seit=t1, von=von, bis=bis, monate=monate,
                    kopf=[SATZ_SEIT.format(neu=neu, seit=seit), SATZ_WERTE_DAVOR.format(von=_uhr(von), bis=_uhr(bis))],
                    saetze=[SATZ_BEHALTEN.format(seit=seit), SATZ_AB_T1.format(seit=seit, neu=neu), tage,
                            *_monate_saetze(monate)])


def _tag(d: date) -> str:
    return d.strftime("%d.%m.%Y")


class BleibenAbgelehnt(GrundFehlt):
    """Entscheid H3: «bleiben» auf einen Sensor, für den Home Assistant noch keine Statistik führt — die Routen antworten 422
    (ein ``GrundFehlt``, damit die Schreib-Routen ihn wie einen fehlenden Grund behandeln)."""


async def pruefe_bleiben(nachher: Optional[dict], jetzt: datetime, ha_svc=None) -> None:
    """Die Schreib-Route (und die Prüf-Route mit Grund «bleiben»): führt Home Assistant für den neuen Sensor noch keine
    Statistik-Stunde, ``BleibenAbgelehnt`` mit ``SATZ_OHNE_STATISTIK``. Ist Home Assistant nicht erreichbar, wird «bleiben»
    angenommen (der Einzug wartet)."""
    from backend.services.zuordnung_wechsel.nachtrag import quelle_text

    if not ist_ha(nachher):
        return
    t1, erreichbar = await t1_des_sensors(nachher["entity_id"], jetzt, ha_svc)
    if erreichbar and t1 is None:
        raise BleibenAbgelehnt(SATZ_OHNE_STATISTIK.format(neu=quelle_text(nachher)))


__all__ = ["ANTWORT_BLEIBEN", "ANTWORT_BLEIBEN_AB", "BleibenAbgelehnt", "LAGE_HA_NICHT_ERREICHBAR", "LAGE_OHNE_STATISTIK", "LAGE_OHNE_WERTE_DAVOR", "LAGE_WERTE_DAVOR",
           "angaben", "ist_ha", "pruefe_bleiben", "t1_des_sensors", "werte_vor"]
