"""Die Abfrage beim Sensorwechsel (Sensorwechsel mit Grund, Bauplan B-2, Konzept S-1/S-8; Sitzung 3b).

**Wann gefragt wird** (``pruefe``, die eine Prüf-Funktion aller Wege): Maßstab ist die **wirksame** Quelle eines
Zählerschlüssels vor und nach der Änderung (``quelle.wirksame_quellen`` — der Resolver des Schreibers samt Gateway-Zeile, nicht
der ``quellen``-Eintrag). Gefragt wird, wenn

* der Schlüssel **eigene Werte** hat (Zählerstände der Reihe oder Kanalzeilen — ohne sie ist nichts zu schützen, Bauplan §8
  Nr. 17: weder gefragt noch verzeichnet),
* die neue Quelle «Keine» ist (**K1, Entscheid Gernot 25.11.2026: der Wechsel auf «Keine» ist ein Quellenwechsel** —
  ``zuordnung_wechsel/keine.py``) oder
* die neue Quelle Werte liefern kann und sich von der **letzten Quelle mit Werten** unterscheidet. Nach «Keine» mit «bleiben»
  ist das die Art ``eingefroren`` der Zeile: A → «Keine» → A und → B fragen beide (der Wechsel zurück ist der Einzug bzw.
  ein Wechsel wie jeder andere). Nach einer Zeile «Keine» ohne Grund (vor K1 verzeichnet) gilt deren frühere Quelle:
  A → «Keine» → A fragt dort nicht.

**Die zwei Antworten** (Weg B, Entscheid Gernot 21.11.2026, Bauplan Nr. 174–180): ``fortsetzung`` — «Bisherige Werte
bleiben»: die Wechsel-Zeile trägt den Grund; auf einen HA-Sensor ist das der Einzug ab T1 («Ein Sensor je Feld», ``einzug.py``;
die Prüf-Antwort sagt es in ``bleiben``, ``bleiben.angaben`` — ohne Werte vor T1 keine Frage, nur Bestätigung; führt Home
Assistant noch keine Statistik für den Sensor, lehnen Prüf- und Schreib-Route «bleiben» ab, Entscheid H3), auf MQTT überbrücken
die Leser die Naht (Sitzung 2), auf «Keine» friert ``keine.py`` die Werte ein; ``loeschen`` — «Daten vor der Änderung
löschen»: die Daten dieses Felds vor der Änderung gehen weg (``services/feld_loeschen.py``), das Feld verhält sich danach, als
wäre der neue Sensor von Anfang an zugeordnet; gespeicherte Monatswerte bleiben, die Prüf-Antwort nennt sie (``loeschen``).
Die frühere Wahl «verwerfen» mit «Falsch seit», «Grund nachtragen» an einem verzeichneten Wechsel (Weg B, Sitzung B2) und der
Korrektur-Dienst dahinter samt der Korrektur am versetzten Abschnitt (Sitzung B3a) sind entfernt.

**Ablauf in einer Schreib-Route** (Feld-Route, Preset): vor der Änderung ``verzeichnen.momentaufnahme``, danach die Änderung,
dann ``vollziehe`` — fehlt für eine fragepflichtige Änderung der Grund, wirft sie ``GrundFehlt`` (die Route antwortet 422, der
Aufrufer rollt zurück); sonst verzeichnet sie bzw. löscht (ein Commit des Aufrufers, danach ``nach_dem_commit``). Die Prüf-Routen machen dieselbe Änderung, fragen ``pruefe`` und rollen zurück — sie schreiben nichts.
Energie-Vorschläge und die Gateway-Route ``PUT`` überspringen eine fragepflichtige Änderung und nennen sie.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import and_, distinct, func, select

from backend.models.zuordnung_wechsel import GRUND_FORTSETZUNG
from backend.services.zuordnung_wechsel.quelle import ART_HA, ART_KEINE, aenderungen, lade_wirksame_quellen
from backend.services.zuordnung_wechsel.zeitpunkt import lade_wechsel

logger = logging.getLogger(__name__)

#: «Daten vor der Änderung löschen» (Weg B) — kein Grund einer Wechsel-Zeile: gelöscht wird, verzeichnet nichts.
GRUND_LOESCHEN = "loeschen"
GRUENDE = (GRUND_FORTSETZUNG, GRUND_LOESCHEN)
#: Schlüssel in ``gruende``/``labels`` für «jede fragepflichtige Änderung dieses Aufrufs» (die Feld-Route ändert ein Feld).
ALLE = "*"

#: Wortlaute der Ablehnung (422) — die Oberfläche fragt vorher, diese Sätze sieht nur ein Aufruf an ihr vorbei.
SATZ_GRUND_FEHLT = ("Die Zuordnung von {felder} hat eigene Werte. Sag eedc, ob die bisherigen Werte bleiben oder die Daten "
                    "vor der Änderung gelöscht werden.")


class GrundFehlt(ValueError):
    """Eine fragepflichtige Änderung ohne (gültigen) Grund — die Route antwortet 422."""


@dataclass
class Frage:
    """Eine wirksame Änderung eines Schlüssels mit eigenen Werten (nur solche werden verzeichnet)."""

    sensor_key: str
    vorher: Optional[dict]
    nachher: Optional[dict]
    grund_erforderlich: bool
    erster_wert: Optional[datetime] = None
    tage: int = 0
    stand_alt: Optional[float] = None
    stand_neu: Optional[float] = None
    #: Weg B: was «Daten vor der Änderung löschen» tut (``loeschen_angaben``: Sätze, gespeicherte Monate).
    loeschen: Optional[dict] = None
    #: U2 Lauf b (F9): was «bleiben» zwischen zwei HA-Sensoren tut (``bleiben.angaben``; ``None`` bei jeder anderen Quelle).
    bleiben: Optional[dict] = None
    #: K1: beim Wechsel auf «Keine» das Ende der Werte, die «bleiben» behält — die Stunde, bis zu der wirklich gezählt wird
    #: (Abschnitt 2m, M5: ``keine.werte_bis``; Wechsel 10:20 ⇒ 10:00).
    werte_bis: Optional[datetime] = None


def kann_werte_liefern(q: Optional[dict]) -> bool:
    return isinstance(q, dict) and bool(q.get("art")) and q.get("art") != ART_KEINE


def _gleich(a: Optional[dict], b: Optional[dict]) -> bool:
    return (a or {}) == (b or {})


async def letzte_quelle_mit_werten(db, anlage_id: int, sensor_key: str, aktuell: Optional[dict]) -> Optional[dict]:
    """Die Quelle, gegen die verglichen wird: die heutige, wenn sie Werte liefern kann, sonst die letzte verzeichnete mit
    Werten (A → «Keine» → B fragt bei B). ``None`` = unbekannt (dann wird gefragt)."""
    if kann_werte_liefern(aktuell):
        return aktuell
    zeilen = sorted((w for w in (await lade_wechsel(db, anlage_id)).get(sensor_key, ())
                     if w.aufgehoben_durch is None),
                    key=lambda w: (w.ab_ts, w.id or 0), reverse=True)
    for w in zeilen:
        for q in (w.nachher, w.vorher):
            if kann_werte_liefern(q):
                return q
    return None


def frage_noetig(nachher: Optional[dict], letzte: Optional[dict]) -> bool:
    """Die Regel «wann wird gefragt» bei eigenen Werten: die neue Quelle ist «Keine» (K1), oder sie kann Werte liefern und
    ist nicht die letzte Quelle mit Werten (unbekannt ⇒ gefragt)."""
    from backend.services.zuordnung_wechsel.keine import ist_keine

    if ist_keine(nachher):
        return True
    return kann_werte_liefern(nachher) and (letzte is None or not _gleich(letzte, nachher))


async def pruefe(db, anlage, vorher: dict[str, dict], nachher: dict[str, dict], *, details: bool = True,
                 ha_svc=None, jetzt: Optional[datetime] = None) -> list[Frage]:
    """Die Prüf-Funktion aller Wege: je Schlüssel mit eigenen Werten, dessen wirksame Quelle sich ändert, eine ``Frage``
    (``grund_erforderlich`` nach dem Modul-Docstring). Ein Schlüssel ohne eigene Werte fehlt (nicht gefragt, nicht verzeichnet)."""
    aus: list[Frage] = []
    for a in await aenderungen(db, anlage, vorher, nachher):
        if not a.eigene_werte:
            continue
        letzte = await letzte_quelle_mit_werten(db, anlage.id, a.sensor_key, a.vorher)
        noetig = frage_noetig(a.nachher, letzte)
        f = Frage(a.sensor_key, a.vorher, a.nachher, noetig)
        if noetig and details:
            await _details(db, anlage.id, f, ha_svc, jetzt or datetime.now())
        aus.append(f)
    return aus


def pruefe_gruende(fragen: list[Frage], gruende: dict[str, str]) -> None:
    """Die Prüf-Route mit Grund (Entscheid H3): «bleiben» auf einen Sensor, für den Home Assistant noch keine Statistik führt,
    lehnt sie wie die Schreib-Route ab (``bleiben.BleibenAbgelehnt``; der Satz steht im Kopf der Angaben)."""
    from backend.services.zuordnung_wechsel.bleiben import BleibenAbgelehnt

    for f in fragen:
        b = f.bleiben or {}
        if f.grund_erforderlich and _je_key(gruende, f.sensor_key) == GRUND_FORTSETZUNG and b.get("moeglich") is False:
            raise BleibenAbgelehnt(" ".join(b.get("kopf") or []))


# ── Angaben für den Dialog (lesend) ─────────────────────────────────────────────────────────────────────────


async def _reihe(db, anlage_id: int, key: str) -> tuple[Optional[datetime], int]:
    """Erster Zeitpunkt und Zahl der Tage der Zählerstand-Reihe (ohne Stände — kein Reihen-Leser)."""
    from backend.models.sensor_snapshot import SensorSnapshot

    bed = and_(SensorSnapshot.anlage_id == anlage_id, SensorSnapshot.sensor_key == key)
    erster, tage = (await db.execute(select(func.min(SensorSnapshot.zeitpunkt),
                                            func.count(distinct(func.date(SensorSnapshot.zeitpunkt)))).where(bed))).one()
    return erster, int(tage or 0)


async def _stand_neu(ha_svc, kanal, key: str, nachher: Optional[dict]) -> Optional[float]:
    """Der Zählerstand (``state``) einer HA-Entität jetzt (der neuen, Lab-K W6 auch der bisherigen), in der Einheit des
    Kanals (Bauplan §11 Nr. 47; MQTT: unbekannt, bis Werte kommen; ohne ``state`` keine Angabe)."""
    from backend.services.kanal.angaben import zaehlerstand_ha_jetzt
    from backend.services.kanal.katalog import zaehler_art

    if not (isinstance(nachher, dict) and nachher.get("art") == ART_HA and nachher.get("entity_id")):
        return None
    eid = nachher["entity_id"]
    try:
        if ha_svc is None or not ha_svc.is_available:
            return None
        art = kanal.art if kanal is not None else (zaehler_art(key, None) or "sum")
        return await zaehlerstand_ha_jetzt(ha_svc, kanal.id if kanal is not None else 0, art, eid)
    except Exception as e:  # noqa: BLE001 — eine Anzeige, kein Blocker
        logger.debug("Stand der neuen Quelle %s nicht lesbar: %s", eid, e)
        return None


def _dienst(ha_svc):
    if ha_svc is not None:
        return ha_svc
    from backend.services.zuordnung_wechsel.korrektur import ha_eingerichtet

    if not ha_eingerichtet():
        return None
    from backend.services.ha_statistics_service import get_ha_statistics_service

    return get_ha_statistics_service()


async def _details(db, anlage_id: int, f: Frage, ha_svc, jetzt: datetime) -> None:
    """Die Angaben des Dialogs: erster eigener Wert und Tage (Reihe, sonst Kanal), der letzte Zählerstand (``state``) des
    bisherigen Sensors aus dem Kanal (ein Schlüssel ohne Kanal hat hier keinen), der Zählerstand der neuen HA-Entität jetzt;
    bei einem HA-Sensor als neuer Quelle die Angaben zu «bleiben» (``bleiben.angaben``: T1, Werte davor, Monate ab T1 — L7);
    was «löschen» tut (``loeschen_angaben``, Weg B)."""
    from backend.services.kanal.angaben import angaben, kanal_des_schluessels
    from backend.services.zuordnung_wechsel import bleiben

    kanal = await kanal_des_schluessels(db, anlage_id, f.sensor_key)
    erster, tage = await _reihe(db, anlage_id, f.sensor_key)
    k_erster, k_tage, stand = await angaben(db, kanal) if kanal is not None else (None, 0, None)
    if erster is None or (k_erster is not None and k_erster < erster):
        erster, tage = k_erster, k_tage        # Lab-K W2: der früheste eigene Wert (Kanal oder Reihe)
    f.erster_wert, f.tage, f.stand_alt = erster, tage, stand
    svc = _dienst(ha_svc)
    f.stand_neu = await _stand_neu(svc, kanal, f.sensor_key, f.nachher)
    # Lab-K W6: der letzte Stand der bisherigen HA-Quelle aus HA (Kurzzeitstatistik) — die letzte Kanalzeile endet bis zu
    # einer Stunde früher; ohne Angabe aus HA bleibt die der Kanalzeile.
    alt_jetzt = await _stand_neu(svc, kanal, f.sensor_key, f.vorher)
    if alt_jetzt is not None:
        f.stand_alt = alt_jetzt
    f.loeschen = await loeschen_angaben(db, anlage_id, f, jetzt)
    from backend.services.zuordnung_wechsel.keine import ist_keine, werte_bis

    f.werte_bis = await werte_bis(db, anlage_id, f.sensor_key, jetzt) if ist_keine(f.nachher) else None
    f.bleiben = await bleiben.angaben(db, anlage_id, f.sensor_key, f.nachher, jetzt=jetzt, erster_wert=f.erster_wert,
                                      ha_svc=ha_svc)


async def loeschen_angaben(db, anlage_id: int, f: Frage, jetzt: datetime) -> dict[str, Any]:
    """Weg B: was «Daten vor der Änderung löschen» für diesen Schlüssel tut (``feld_loeschen.angaben``)."""
    from backend.services.feld_loeschen import angaben

    return await angaben(db, anlage_id, f.nachher, f.erster_wert, jetzt, key=f.sensor_key)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return None if dt is None else dt.replace(microsecond=0).isoformat()


def antwort(f: Optional[Frage], label: Optional[str] = None) -> dict[str, Any]:
    """Die Antwort der Prüf-Route je Schlüssel (Bauplan B-2: ``grund_erforderlich, erster_wert, tage, stand_alt, stand_neu``).
    «Ein Sensor je Feld», Abschnitt 3: ``ziel`` = Art der neuen Quelle (``ha`` · ``mqtt`` · ``keine``; der Dialog wählt danach
    die Beschriftungen), ``frage`` = ob der Dialog behalten/löschen fragt (ohne Werte vor T1 nur Bestätigung, ``bleiben.angaben``)."""
    if f is None:
        return {"grund_erforderlich": False, "frage": False, "ziel": None, "erster_wert": None, "tage": 0, "stand_alt": None,
                "stand_neu": None, "sensor_key": None, "label": label, "verzeichnet": False, "bleiben": None,
                "bleiben_satz": None, "loeschen": None, "werte_bis": None}
    from backend.services.zuordnung_wechsel.keine import bleiben_satz_keine, ist_keine
    from backend.services.zuordnung_wechsel.rohstand import bleiben_satz

    return {"grund_erforderlich": f.grund_erforderlich,
            "frage": f.grund_erforderlich and (f.bleiben or {}).get("frage", True),
            "ziel": (f.nachher or {}).get("art") if isinstance(f.nachher, dict) else None,
            "erster_wert": _iso(f.erster_wert), "tage": f.tage,
            "stand_alt": f.stand_alt, "stand_neu": f.stand_neu, "sensor_key": f.sensor_key, "label": label,
            "verzeichnet": True, "bleiben": f.bleiben, "loeschen": f.loeschen, "werte_bis": _iso(f.werte_bis),
            # U3 b (G5, E5): was «bleiben» bei MQTT bzw. zwischen Home Assistant und MQTT tut; K1: bei «Keine».
            "bleiben_satz": None if f.bleiben else (bleiben_satz_keine(f.werte_bis) if ist_keine(f.nachher)
                                                    else bleiben_satz(f.vorher, f.nachher, f.sensor_key))}


@dataclass
class Vollzug:
    fragen: list[Frage]
    #: Weg B: je Schlüssel mit «Daten vor der Änderung löschen» ``(feld_loeschen.Geloescht, Lauf)``.
    geloescht: list[tuple[Any, str]] = field(default_factory=list)
    #: Die Uhr der Erklärung und Sitzungen an derselben Datenbank (Läufe nach dem Commit).
    jetzt: Optional[datetime] = None
    sitzungen: Any = None
    #: «Ein Sensor je Feld» (L1): je Wechsel «bleiben» auf einen HA-Sensor ``(sensor_key, Lauf)`` des Einzugs.
    einzuege: list[tuple[str, str]] = field(default_factory=list)

    def zusammenfassung(self, labels: Optional[dict[str, str]] = None) -> list[dict]:
        """Je «löschen» der Lauf für die Antwort der Route (Fortschritt an der Fläche, ``art = loeschen``); dazu je Wechsel
        «bleiben» auf einen HA-Sensor der Lauf des Einzugs (``art = einzug``)."""
        laeufe = [{"lauf": lauf, "sensor_key": g.key, "label": _je_key(labels or {}, g.key, g.key), "art": "loeschen",
                   "tage_neu": len(g.tage), "zaehlerstaende_geloescht": g.staende + g.rohstaende}
                  for g, lauf in self.geloescht]
        return laeufe + [{"lauf": lauf, "sensor_key": key, "label": _je_key(labels or {}, key, key), "art": "einzug"}
                         for key, lauf in self.einzuege]


def _je_key(d: dict, key: str, sonst=None):
    return d.get(key) or d.get(ALLE) or sonst


def offene_fragen(fragen: list[Frage], gruende: dict[str, str]) -> list[Frage]:
    return [f for f in fragen if f.grund_erforderlich and _je_key(gruende, f.sensor_key) not in GRUENDE]


async def vollziehe(db, anlage, vorher: dict[str, dict], gruende: dict[str, str], *,
                    labels: Optional[dict[str, str]] = None, jetzt: Optional[datetime] = None) -> Vollzug:
    """Nach der Änderung (in der Sitzung des Aufrufers, vor seinem Commit): prüfen, verzeichnen bzw. löschen.

    ``gruende``: je Schlüssel (oder ``ALLE``) ``fortsetzung`` oder ``loeschen``. Fehlt für eine fragepflichtige Änderung der
    Grund ⇒ ``GrundFehlt``. «bleiben» auf einen HA-Sensor, für den Home Assistant noch keine Statistik führt ⇒
    ``bleiben.BleibenAbgelehnt`` (Entscheid H3; ein ``GrundFehlt`` — die Route antwortet 422). «löschen» (Weg B): die Daten des
    Felds vor ``jetzt`` gehen weg (``feld_loeschen.loesche_vor`` mit Platzhalter, alle Monate), es wird nichts verzeichnet, und
    ein Lauf (Nachfüllen, abgeleitete Kanäle, Tage) startet nach dem Commit."""
    from backend.services import feld_loeschen
    from backend.services.zuordnung_wechsel.bleiben import pruefe_bleiben
    from backend.services.zuordnung_wechsel.korrektur import ha_eingerichtet
    from backend.services.zuordnung_wechsel.verzeichnen import verzeichne

    labels = labels or {}
    jetzt = (jetzt or datetime.now()).replace(microsecond=0)
    fragen = await pruefe(db, anlage, vorher, await lade_wirksame_quellen(db, anlage), details=False)
    offen = offene_fragen(fragen, gruende)
    if offen:
        raise GrundFehlt(SATZ_GRUND_FEHLT.format(felder=" · ".join(_je_key(labels, f.sensor_key, f.sensor_key) for f in offen)))
    grund = {f.sensor_key: _je_key(gruende, f.sensor_key) for f in fragen if f.grund_erforderlich}
    for f in fragen:
        if f.grund_erforderlich and grund[f.sensor_key] == GRUND_FORTSETZUNG:
            await pruefe_bleiben(f.nachher, jetzt)
    v = Vollzug(fragen)
    loeschen = [f for f in fragen if f.grund_erforderlich and grund[f.sensor_key] == GRUND_LOESCHEN]
    for f in loeschen:
        g = await feld_loeschen.loesche_vor(db, anlage, f.sensor_key, jetzt, auch_abschluss=True, zum_platzhalter=True,
                                           jetzt=jetzt)
        mit_ha = isinstance(f.nachher, dict) and f.nachher.get("art") == ART_HA and ha_eingerichtet()
        v.geloescht.append((g, await feld_loeschen.lauf_anlegen(db, anlage.id, g, mit_ha=mit_ha, jetzt=jetzt)))
    if v.geloescht:
        from backend.core.database import get_session
        from backend.services.zuordnung_wechsel.korrektur import sitzungen_wie

        v.sitzungen = sitzungen_wie(db, get_session)
    fort = {k: GRUND_FORTSETZUNG for k, g in grund.items() if g == GRUND_FORTSETZUNG}
    zeilen = await verzeichne(db, anlage, vorher, jetzt=jetzt, gruende=fort, auslassen={f.sensor_key for f in loeschen})
    await _keine_einfrieren(db, zeilen)
    await _einzug_anlegen(db, v, zeilen, jetzt)
    return v


async def _keine_einfrieren(db, zeilen) -> None:
    """K1: eine Zeile «Keine» mit «bleiben» wird die Grenze des Felds (``keine.einfrieren``)."""
    from backend.services.zuordnung_wechsel.keine import einfrieren, ist_keine

    for row in zeilen:
        if row.grund == GRUND_FORTSETZUNG and ist_keine(row.nachher):
            await einfrieren(db, row)


async def _einzug_anlegen(db, v: Vollzug, zeilen, jetzt: datetime) -> None:
    """«Ein Sensor je Feld» (L1): «bleiben» auf einen HA-Sensor ist der Einzug ab T1 — kein Ansatz, keine Stundenwahl."""
    from backend.services.zuordnung_wechsel import einzug
    from backend.services.zuordnung_wechsel.korrektur import sitzungen_wie

    for row in zeilen:
        if row.grund == GRUND_FORTSETZUNG and (row.nachher or {}).get("art") == ART_HA:
            v.einzuege.append((row.sensor_key, await einzug.lauf_anlegen(db, row.anlage_id, row.sensor_key, anlass="bleiben")))
    if v.einzuege:
        from backend.core.database import get_session

        await db.flush()
        v.jetzt, v.sitzungen = jetzt, sitzungen_wie(db, get_session)


async def nach_dem_commit(v: Vollzug) -> None:
    """Nach dem Commit des Aufrufers: je «löschen» und je Einzug («bleiben») den Hintergrund-Lauf starten."""
    from backend.core.database import get_session
    from backend.services.zuordnung_wechsel import korrektur_lauf

    for _g, lauf in v.geloescht:
        korrektur_lauf.starten(lauf, sitzungen=v.sitzungen or get_session)
    for _key, lauf in v.einzuege:
        korrektur_lauf.starten(lauf, sitzungen=v.sitzungen or get_session)


def _anzahl(n: int, eins: str, mehr: str) -> str:
    """«1 Tag» / «2 Tage» — die Anzahl mit Ein- oder Mehrzahl (Lab-Durchlauf 2b W11, wie ``lib/plural.ts`` im Client)."""
    from backend.core.zahlenformat import fmt_zahl

    return f"{fmt_zahl(n)} {eins if n == 1 else mehr}"


def aktivitaet_text(v: Vollzug, labels: dict[str, str]) -> str:
    """Der Zusatz der Protokoll-Zeile: Antwort je Schlüssel."""
    teile = []
    geloescht = {g.key: g for g, _lauf in v.geloescht}
    for f in v.fragen:
        if not f.grund_erforderlich:
            continue
        name = _je_key(labels, f.sensor_key, f.sensor_key)
        if f.sensor_key in geloescht:
            g = geloescht[f.sensor_key]
            n = len(g.tage)
            teile.append(f"{name}: Daten vor der Änderung gelöscht ({_anzahl(g.kanalzeilen, 'Stundenwert', 'Stundenwerte')}, "
                         f"{_anzahl(g.staende + g.rohstaende, 'Zählerstand', 'Zählerstände')}; "
                         f"{_anzahl(n, 'Tag wird', 'Tage werden')} neu gebildet)")
        else:
            teile.append(f"{name}: bisherige Werte bleiben")
    return " · ".join(teile)
