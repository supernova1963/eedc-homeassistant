"""«Ein Sensor je Feld», K1 — **der Wechsel auf «Keine» ist ein Quellenwechsel** (Abschnitt 2h; Entscheid Gernot 25.11.2026).

Hat das Feld eigene Werte, fragt der Wechsel auf «Keine» wie jeder andere (``abfrage.frage_noetig``): «Daten vor der Änderung
löschen» geht durch ``feld_loeschen`` wie bei jedem Wechsel; «Bisherige Werte bleiben» verzeichnet die Zeile «Quelle
gewechselt» (``verzeichnen.verzeichne``) und stellt sie hier fertig (``einfrieren``):

* ``vorher`` = Art ``eingefroren`` mit der früheren Quelle unter ``frueher`` (L3: kein Leser gewinnt aus ihr einen Sensor zum
  Nachlesen), ``nachher`` = ``{"art": "keine"}``, ``ab_ts`` = Stunde des Wechsels — **die Grenze** (``snapshot/feld_bis_grenze``:
  bis dorthin bleibt das Feld in der Auswahl der Felder und liest nur Gespeichertes).
* Jede frühere gültige Zeile des Felds wird ebenfalls auf «eingefroren» gestellt, jede mit gleichem oder späterem ``ab_ts``
  aufgehoben — wie beim Einzug (``einzug._zeile``, Entscheide H1 und «frühere Zeilen»).
* Die Quellen des Kanals werden Nicht-Spiegel (Familie ``eingefroren``, Kennung mit Vorsatz ``eingefroren:``, L4) — kein
  Nachfüllen, Konsistenzlauf oder Abgleich liest sie mehr; die Sicht liest die Zeilen weiter. Die Nachfüll-Marke trägt den
  Beginn der Statistik weiter (``ergebnis.beginn``, wie ``einzug._schreibe``), damit die erste Stunde ab 0 zählt wie bisher.

Der Wechsel zurück auf einen Sensor ist ein Wechsel wie jeder andere: die letzte Quelle mit Werten ist die Art
``eingefroren`` (``abfrage.letzte_quelle_mit_werten``), also wird gefragt; «bleiben» auf einen HA-Sensor ist der Einzug ab T1
des Sensors (``einzug.py``) — liegt T1 vor der Grenze, hebt seine Zeile die Zeile «Keine» auf (H1), und die Zeit auf «Keine»
füllt Home Assistant.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import and_, select, update

#: Was «Bisherige Werte bleiben» beim Wechsel auf «Keine» tut (Prüf-Antwort ``bleiben_satz``; Abschnitt 3: mit ``werte_bis``,
#: Gernots Regel «nach dem Wechsel auf „Keine" zählt das Feld 0, gelöscht wird nur, wenn der Anwender es sagt»).
SATZ_BLEIBEN_KEINE = ("Die gespeicherten Werte bis {bis} Uhr bleiben sichtbar und werden nicht mehr verändert. Danach zählt das "
                      "Feld 0; gelöscht wird nichts.")
#: Abschnitt 2n (H36): Schlüssel in ``nachher`` der Zeile «Keine» — Unix-Sekunde, bis zu der das Feld wirklich zählt.
ZAEHLT_BIS = "zaehlt_bis"


def bleiben_satz_keine(bis: Optional[datetime]) -> str:
    """``SATZ_BLEIBEN_KEINE`` mit dem Ende der gespeicherten Werte (``werte_bis``, örtlich)."""
    return SATZ_BLEIBEN_KEINE.format(bis="—" if bis is None else bis.strftime("%d.%m.%Y %H:%M"))


def ist_keine(q: Optional[dict]) -> bool:
    from backend.services.zuordnung_wechsel.quelle import ART_KEINE

    return isinstance(q, dict) and q.get("art") == ART_KEINE


async def einfrieren(db, row) -> dict[str, int]:
    """Die eben verzeichnete Zeile «Keine» mit «bleiben» fertigstellen (Modul-Docstring), in der Sitzung des Aufrufers.
    Returns die Mengen (``aufgehoben``, ``eingefroren``, ``kanal_quellen``)."""
    from backend.models.kanal import Kanal
    from backend.models.zuordnung_wechsel import ZuordnungWechsel
    from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN
    from backend.services.zuordnung_wechsel.zeitpunkt import vergiss

    if (row.vorher or {}).get("art") != ART_EINGEFROREN:
        row.vorher = {"art": ART_EINGEFROREN, "frueher": row.vorher}
    n = {"aufgehoben": 0, "eingefroren": 0, "kanal_quellen": 0}
    andere = (await db.execute(select(ZuordnungWechsel).where(and_(
        ZuordnungWechsel.anlage_id == row.anlage_id, ZuordnungWechsel.sensor_key == row.sensor_key,
        ZuordnungWechsel.aufgehoben_durch.is_(None), ZuordnungWechsel.id != row.id)))).scalars().all()
    for r in andere:
        if r.ab_ts >= row.ab_ts:
            r.aufgehoben_durch = row.id
            n["aufgehoben"] += 1
        elif (r.vorher or {}).get("art") != ART_EINGEFROREN:
            r.vorher = {"art": ART_EINGEFROREN, "frueher": r.vorher}
            n["eingefroren"] += 1
    kanal = (await db.execute(select(Kanal).where(and_(Kanal.anlage_id == row.anlage_id,
                                                       Kanal.key == row.sensor_key)))).scalar_one_or_none()
    if kanal is not None:
        n["kanal_quellen"] = await _kanal_marke(db, kanal.id, int(row.ab_ts.timestamp()))
    # Abschnitt 2n (H36 = a): zählt das Feld wirklich nur bis VOR ``ab_ts`` − 1 h (die Kanalzeile der letzten vollen Stunde
    # fehlt; Herbstnacht: ``ab_ts`` ist Ortszeit ohne Zone, Wechsel in der ersten 02:xx-Stunde), steht die Stunde, bis zu der es
    # zählt, in ``nachher`` (Unix-Sekunden) — nach dem Wechsel schreibt kein Lauf mehr für das Feld, die Zahl bleibt. Das
    # E-Auto zählt in der Kategorie ab dieser Stunde (``feld_bis_grenze.eauto_spannen``). Sonst bleibt ``nachher`` unverändert.
    grenze = int(row.ab_ts.timestamp())
    bis = await _zaehlt_bis(db, row.anlage_id, row.sensor_key, grenze)
    if bis < grenze - 3600:
        from sqlalchemy.orm.attributes import flag_modified

        row.nachher = {**(row.nachher or {}), ZAEHLT_BIS: bis}
        flag_modified(row, "nachher")
    await db.flush()
    vergiss(db, row.anlage_id)
    return n


async def _kanal_marke(db, kanal_id: int, grenze: int) -> int:
    """L4: die Quellen vor der Grenze werden Nicht-Spiegel; die Nachfüll-Marke trägt den Beginn weiter."""
    from sqlalchemy.orm.attributes import flag_modified

    from backend.models.kanal import FAMILIE_EINGEFROREN, KanalNachfuellung, KanalQuelle
    from backend.services.kanal.nachfuellen import _bestaetigter_beginn

    beginn = await _bestaetigter_beginn(db, kanal_id)
    n = (await db.execute(update(KanalQuelle).where(and_(
        KanalQuelle.kanal_id == kanal_id, KanalQuelle.gueltig_ab < grenze, KanalQuelle.statistic_id.is_not(None),
        KanalQuelle.familie != FAMILIE_EINGEFROREN)).values(
        familie=FAMILIE_EINGEFROREN, statistic_id="eingefroren:" + KanalQuelle.statistic_id))).rowcount
    m = (await db.execute(select(KanalNachfuellung).where(KanalNachfuellung.kanal_id == kanal_id))).scalar_one_or_none()
    if beginn and m is not None and not beginn.startswith("eingefroren:"):
        m.ergebnis = {**(m.ergebnis or {}), "beginn": "eingefroren:" + beginn}
        flag_modified(m, "ergebnis")
    return int(n or 0)


async def werte_bis(db, anlage_id: int, key: str, jetzt: datetime) -> datetime:
    """**Abschnitt 2m (M5, Entscheid Master):** die Stunde, bis zu der das Feld nach einem Wechsel auf «Keine» jetzt wirklich
    zählt — für die Prüf-Antwort. Gezählt wird bis zur letzten vollen Stunde vor dem Wechsel, und nur, was gespeichert ist:
    die Lese-Schicht nimmt ab der Grenze (``zeitpunkt.ab_ts_aus``) den Stand eine Stunde davor, und fehlt dort die Kanalzeile,
    den Stand am Ende der letzten gespeicherten Stunde (``kanal/regel_null.raender``). Also: das Ende der letzten Kanalzeile vor
    der Stunde des Wechsels, höchstens die volle Stunde davor (Wechsel 10:20 ⇒ 10:00); ohne Kanalzeile die volle Stunde. In
    Unix-Sekunden gerechnet (Herbst-Doppelstunde)."""
    from backend.services.zuordnung_wechsel.zeitpunkt import ab_ts_aus

    return datetime.fromtimestamp(await _zaehlt_bis(db, anlage_id, key, int(ab_ts_aus(jetzt).timestamp())))


async def _zaehlt_bis(db, anlage_id: int, key: str, grenze: int) -> int:
    """``werte_bis`` in Unix-Sekunden zur Grenze ``grenze`` (``ab_ts``): das Ende der letzten Kanalzeile vor ``grenze`` − 1 h,
    höchstens ``grenze`` − 1 h."""
    from sqlalchemy import text

    voll = grenze - 3600
    letzte = (await db.execute(text(
        "SELECT max(s.start_ts) FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id WHERE k.anlage_id = :a AND k.key = :k "
        "AND s.start_ts < :v AND coalesce(s.sum, s.state) IS NOT NULL"), {"a": anlage_id, "k": key, "v": voll})).scalar()
    return voll if letzte is None else min(voll, int(letzte) + 3600)


async def bestand_felder(db, anlage) -> list[str]:
    """Abschnitt 2j (Entscheid K1 Punkt 2, Gernot 25.11.2026): die Felder, die heute auf «Keine» stehen, ohne gültige Zeile
    «Keine» mit «bleiben» (``feld_bis_grenze.grenzen``) — der Bestand von vor K1: kein Zeitpunkt bekannt, die Felder bleiben,
    wie sie sind. Leser: der Daten-Checker («Feld auf „Keine" mit gespeicherten Werten», ``daten_checker/datenquelle/
    keine_bestand.py``) und die Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen» (ein solches Feld ohne Kanal).
    Nach Schlüssel."""
    from backend.services.snapshot.feld_bis_grenze import grenzen
    from backend.services.snapshot.keys import QUELLE_KEINE_ENERGY, extract_quellen_energy

    mit_zeile = await grenzen(db, anlage.id)
    return sorted(k for k, (q, _e) in extract_quellen_energy(anlage).items()
                  if q == QUELLE_KEINE_ENERGY and k not in mit_zeile)
