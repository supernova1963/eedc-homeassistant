"""Daten-Checker — «Feld auf „Keine" mit gespeicherten Werten» (``feld_keine_mit_werten``; «Ein Sensor je Feld», K1 «Keine»,
Abschnitt 2j — Entscheid Gernot 25.11.2026, Punkt 2 «Bestand»).

**Warum es das gibt.** Seit K1 ist der Wechsel auf «Keine» ein Quellenwechsel: hat das Feld eigene Werte, fragt eedc
«Bisherige Werte bleiben» oder «Daten vor der Änderung löschen» und verzeichnet die Antwort (``zuordnung_wechsel/keine.py``).
Felder, die schon vorher auf «Keine» standen, tragen keine solche Zeile — eedc kennt den Zeitpunkt nicht und lässt sie, wie
sie sind: die Auswertungen zeigen ihre gespeicherten Werte nicht (``keys.feld_hat_zaehler``: «Keine» schlägt jede Evidenz),
eedc schreibt für sie nichts mehr dazu (``snapshot/writer``, ``snapshot/fallback``). Dieser Befund nennt je solchem Feld, dass
noch Werte gespeichert sind, mit zwei Lösungswegen: den Sensor wieder zuordnen, oder die Werte löschen. Der Knopf «Werte
löschen» öffnet die Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen» mit dem Feld und der vollen Stunde jetzt
(``ziele.ziel_werkbank``) — sie löscht Stundenwerte des Kanals, Zählerstände und MQTT-Rohwerte des Felds davor; danach ist der
Befund weg.

**Was zählt als gespeicherter Wert:** Kanalzeilen (``kanal_statistik``) und Zählerstände (``sensor_snapshots``) des
Schlüssels. Nicht: der MQTT-Rohwert-Puffer (``mqtt_energy_snapshots``) — ihn schreibt der Empfang für jedes ankommende Topic
unabhängig von der Zuordnung, er wird nach 31 Tagen geleert; zählte er, stünde der Befund nach dem Löschen nach Minuten wieder
da, solange das Gerät sendet. Felder mit Zeile «Keine» nennt der Befund nicht — dort hat der Anwender entschieden.

Schwesterdateien: ``geloescht.py`` (Auskunft nach «Daten vor der Änderung löschen»), ``services/verwerfen_vor_zeitpunkt.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy import and_, func, select

from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import CheckErgebnis, CheckKategorie, CheckSeverity

CODE = "feld_keine_mit_werten"

#: Wortlaute (Abschnitt 2j).
SATZ_MELDUNG = "{name}: steht auf «Keine», eedc hat noch Werte gespeichert"
SATZ_DETAILS = ("Dieses Feld hat in den Datenquellen die Quelle «Keine». Aus der Zeit davor hat eedc noch {was} "
                "gespeichert ({spanne}). Die Auswertungen zeigen diese Werte nicht, und eedc schreibt für das Feld nichts mehr "
                "dazu. Zwei Wege: den Sensor dem Feld wieder zuordnen — oder die Werte mit «Werte löschen» löschen.")


@dataclass(frozen=True)
class Bestand:
    """Ein Feld auf «Keine» ohne Zeile mit seinen gespeicherten Werten."""

    sensor_key: str
    stundenwerte: int
    staende: int
    erster: Optional[datetime]
    letzter: Optional[datetime]


async def bestand_mit_werten(db, anlage: Anlage) -> list[Bestand]:
    """Je Feld aus ``keine.bestand_felder`` mit Kanalzeilen oder Zählerständen eine Angabe — zwei kleine Abfragen je Feld
    (meist gibt es keins)."""
    from backend.models.kanal import Kanal, KanalStatistik
    from backend.models.sensor_snapshot import SensorSnapshot
    from backend.services.zuordnung_wechsel.keine import bestand_felder

    aus = []
    for key in await bestand_felder(db, anlage):
        kz = (await db.execute(select(func.count(), func.min(KanalStatistik.start_ts), func.max(KanalStatistik.start_ts))
                               .join(Kanal, Kanal.id == KanalStatistik.kanal_id)
                               .where(and_(Kanal.anlage_id == anlage.id, Kanal.key == key)))).one()
        st = (await db.execute(select(func.count(), func.min(SensorSnapshot.zeitpunkt), func.max(SensorSnapshot.zeitpunkt))
                               .where(and_(SensorSnapshot.anlage_id == anlage.id, SensorSnapshot.sensor_key == key)))).one()
        if not kz[0] and not st[0]:
            continue
        zeiten = [z for z in (datetime.fromtimestamp(kz[1]) if kz[1] is not None else None,
                              datetime.fromtimestamp(kz[2] + 3600) if kz[2] is not None else None, st[1], st[2]) if z]
        aus.append(Bestand(key, int(kz[0]), int(st[0]), min(zeiten, default=None), max(zeiten, default=None)))
    return aus


def _anzahl(n: int, eins: str, mehr: str) -> str:
    from backend.core.zahlenformat import fmt_zahl

    return f"{fmt_zahl(n)} {eins if n == 1 else mehr}"


def texte(name: str, b: Bestand) -> tuple[str, str]:
    """Meldung und Details in Anwender-Sprache (die Schritte stehen im Lösungsweg ``docs/daten-checker/<code>.md``)."""
    was = " und ".join(t for t in (
        _anzahl(b.stundenwerte, "Stundenwert", "Stundenwerte") if b.stundenwerte else "",
        _anzahl(b.staende, "Zählerstand", "Zählerstände") if b.staende else "") if t)
    spanne = (f"vom {b.erster:%d.%m.%Y} bis zum {b.letzter:%d.%m.%Y}" if b.erster and b.letzter
              and b.erster.date() != b.letzter.date() else f"am {b.erster:%d.%m.%Y}" if b.erster else "")
    return SATZ_MELDUNG.format(name=name), SATZ_DETAILS.format(was=was, spanne=spanne)


class KeineBestandChecks:
    """Befund je Feld, das ohne Zeile «Keine» auf «Keine» steht und noch gespeicherte Werte hat."""

    async def _check_feld_keine_mit_werten(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.models.investition import Investition
        from backend.services.daten_checker.datenquelle.geloescht import feld_name

        felder = await bestand_mit_werten(self.db, anlage)
        if not felder:
            return []
        invs = {str(i.id): i for i in (await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()}
        jetzt = datetime.now().replace(minute=0, second=0, microsecond=0)
        return [_befund(feld_name(invs, b.sensor_key), b, jetzt) for b in felder]


def _befund(name: str, b: Bestand, jetzt: datetime) -> CheckErgebnis:
    """Die eine Erzeuger-Stelle des Codes (W-1); Sprung «Werte löschen» in die vorbelegte Werkbank (W-2: Ziel-Bauer)."""
    from backend.services.daten_checker.ziele import ziel_werkbank

    meldung, details = texte(name, b)
    teile = b.sensor_key.split(":")
    return CheckErgebnis(
        kategorie=CheckKategorie.FELD_KEINE_MIT_WERTEN.value,
        schwere=CheckSeverity.INFO,
        meldung=meldung,
        details=details,
        investition_id=int(teile[1]) if len(teile) == 3 and teile[0] == "inv" and teile[1].isdigit() else None,
        code="feld_keine_mit_werten",
        ziel=ziel_werkbank(operation="verwerfen_vor_zeitpunkt", kanal=b.sensor_key,
                           zeitpunkt=jetzt.strftime("%Y-%m-%dT%H:%M")),
        werte={"schluessel": b.sensor_key, "stundenwerte": b.stundenwerte, "zaehlerstaende": b.staende,
               "erster": None if b.erster is None else b.erster.isoformat(timespec="minutes"),
               "letzter": None if b.letzter is None else b.letzter.isoformat(timespec="minutes")},
    )


__all__ = ["CODE", "Bestand", "KeineBestandChecks", "bestand_mit_werten", "texte"]
