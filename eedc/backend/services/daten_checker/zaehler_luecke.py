"""Daten-Checker — ein Zähler hat an ganzen Tagen keine Werte geliefert (``zaehler_ohne_tageswerte``).

**Warum es das gibt.** eedc zählt jeden Zähler wie Home Assistant (Harte Regel «Zähler und HA-Parität»): führt die
Quelle für einen Tag keine einzige Stundenzeile, hat der Tag für diesen Zähler keinen Wert — die Sichten zeigen «—», und
die Menge der Lücke steht in der ersten Stunde, die der Zähler wieder liefert (Nr. 2 b, Nr. 3). Den Ausfall nennt der
Daten-Checker mit dem Lösungsweg an der Quelle (Nr. 6). Für PV-Zähler tut das schon ``pv_zaehler_ohne_stundenwerte``
(``pv_zaehler_luecke.py``, mit eigener Regel für die Stunden mit Sonne); dieser Befund nennt die übrigen Zähler —
Netzbezug, Einspeisung, Speicher, Wallbox, Wärmepumpe, Sonstiges. Kein Tag steht in beiden Befunden (PV gehört nur zur
Schwester). eedc schätzt und verteilt nichts.

**Die Regel.** Ein **Tag ohne Zeile** eines Zählers ist ein Kalendertag der letzten ``FENSTER_TAGE`` Tage (Ortszeit),
an dem der Kanal des Zählers (``kanal_statistik``) keine einzige Stundenzeile hat, obwohl er vor diesem Tag schon eine
Zeile hatte, und der abgeschlossen ist (sein Ende liegt mindestens ``FAELLIG_S`` vor der Uhr — Home Assistant schreibt
die letzte Stunde kurz nach ihrem Ende, eedc übernimmt sie im Stundenlauf). Ein Tag mit wenigstens einer Zeile hat
einen Tageswert (HA-PARITAET §1: ein Tag mit fehlenden Stunden trägt einen Wert) und ist kein Fall; eine Zeile mit
Änderung 0 ebenso. Der laufende Tag und die Tage vor der ersten Zeile des Zählers sind kein Fall.

**Der Beginn im Text.** Eine Lücke beginnt am Tag nach der letzten Zeile vor ihrem ersten Tag ohne Zeile. Beginnt sie am
ersten Tag des Fensters oder davor, nennt der Text diesen wirklichen Beginn (die letzte Zeile vor dem Fenster liest
``zeilen_des_zaehlers`` ohnehin mit) und sagt, dass die Tageszahl nur die letzten ``FENSTER_TAGE`` Tage zählt — wie die
Schwester (``pv_zaehler_luecke.anzahl_tage``; Etappe 1 Lauf 8, vorher nannte «seit …» den ersten Tag des Fensters).

**Welche Zähler.** Die zugeordneten Zähler der heute aktiven Geräte (``kanal.bilanz_adapter.zaehler_eintraege``, dieselbe
Auswahl wie Bilanz und Tagesdetail) der Kategorien in ``KATEGORIEN``; PV gehört zur Schwester, die Felder am E-Auto
(«Heim»-Felder, V2H) sind nicht Teil dieses Befunds. Geprüft wird ein Zähler nur mit laufender Quelle in eedc
(``pv_zaehler_luecke.quelle_laeuft``: Home Assistant erreichbar bzw. MQTT verbunden) — sonst steht die Prüfung im Kopf
des Daten-Checkers als «nicht ausführbar», wie bei der Schwester.

**Deckung für die Sichten.** :func:`lade_deckung` lädt die Tage ohne Zeile je Zähler einmal je Anlage;
:meth:`ZaehlerDeckung.deckt` sagt danach ohne Datenbank-Runde, ob ein Tag eines Zählers im Befund steht — damit eine
Sicht an einem «—» auf den Befund verweisen kann. Der Befund selbst wird aus derselben Deckung gebaut.

Schwesterdateien: ``pv_zaehler_luecke.py`` (PV-Zähler, Stunden mit Sonne), ``energieprofil.py::_check_tage_ohne_kanal_deckung``
(Tage, deren Mengen aus den gespeicherten Werten kommen).
"""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Mapping, Optional, Sequence

from sqlalchemy import select

from backend.core.zahlenformat import fmt_datum, fmt_zahl
from backend.models.anlage import Anlage

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .pv_zaehler_luecke import PvZaehler, anzahl_tage, quelle_laeuft, zeilen_des_zaehlers
from .ziele import ziel_datenquelle_schluessel

CODE = "zaehler_ohne_tageswerte"
#: Wie weit der Befund zurückblickt (Tage, heute eingeschlossen) — wie die Schwester.
FENSTER_TAGE = 90
#: Ein Tag gilt als abgeschlossen, wenn sein Ende so lange vorbei ist (wie die Schwester).
FAELLIG_S = 3600
#: Die Kategorien der Zähler dieses Befunds (``snapshot/keys.py``); PV nennt ``pv_zaehler_ohne_stundenwerte``.
KATEGORIEN = frozenset({
    "einspeisung", "netzbezug", "ladung_batterie", "entladung_batterie", "ladung_wallbox", "verbrauch_wp",
    "erzeugung_sonstiges", "verbrauch_sonstiges",
})

PRUEFUNG = "Zähler liefert Tageswerte"

SATZ_EIN = "Zähler «{name}» hat an {tage} keine Werte geliefert ({zeitraum})"
SATZ_MEHR = "{n} Zähler haben an ganzen Tagen keine Werte geliefert"
SATZ_EINLEITUNG = ("An diesen Tagen führt die Quelle für den Zähler keine einzige Stundenzeile — weder in Home Assistant "
                   "noch über MQTT kam ein gültiger Zählerstand an. Ein Tag mit einzelnen fehlenden Stunden und ein Tag, "
                   "an dem der Zähler 0 kWh meldet, haben einen Wert und stehen hier nicht.")
SATZ_ZEILE = "«{name}»{quelle}: {zeitraum}, {tage} ohne Wert."
SATZ_REGEL = ("eedc zeigt wie Home Assistant für diese Tage beim Zähler keinen Wert («—»), auch solange die Lücke "
              "andauert; liefert er wieder, steht die Menge der Lücke in der ersten Stunde, die er liefert. eedc "
              "schätzt nichts und verteilt keine Menge.")
SATZ_WEG = ("Zu tun ist etwas an der Quelle: prüfen, ob der Sensor in Home Assistant (bzw. das MQTT-Topic) Werte liefert "
            "und Home Assistant für ihn eine Langzeitstatistik führt.")
#: Schwere des Befunds — auch die Farbe des Symbols «siehe Daten-Checker» am Wert.
SCHWERE = CheckSeverity.INFO
#: Die eine Zeile am Symbol «siehe Daten-Checker» neben dem «—» eines Tages, den dieser Befund nennt.
ZEILE_VERWEIS = "Der Zähler hat an diesem Tag keine Werte geliefert — siehe Daten-Checker."


@dataclass(frozen=True)
class ZaehlerOhneTage:
    """Ein Zähler mit Tagen ohne Zeile: ``tage`` aufsteigend, ``laufend``: nach dem letzten dieser Tage kam keine Zeile;
    ``beginn``: der Tag nach der letzten Zeile vor ``tage[0]`` (``None``: ``tage[0]``), ``ab_fensteranfang``: die Lücke
    beginnt am ersten Tag des Fensters oder davor (die Tageszahl zählt nur das Fenster)."""

    schluessel: str
    familie: str
    statistic_id: Optional[str]
    tage: tuple[date, ...]
    laufend: bool
    beginn: Optional[date] = None
    ab_fensteranfang: bool = False


@dataclass(frozen=True)
class ZaehlerDeckung:
    """Die Tage ohne Zeile je Zähler einer Anlage (einmal geladen) — :meth:`deckt` ohne Datenbank-Runde.

    ``gruende``: warum die Prüfung für einen Teil der Zähler nicht ausführbar war (Quelle nicht erreichbar); deren Tage
    stehen nicht in der Deckung."""

    zaehler: tuple[ZaehlerOhneTage, ...] = ()
    gruende: frozenset[str] = frozenset()
    _je_schluessel: Mapping[str, frozenset[date]] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_je_schluessel", {z.schluessel: frozenset(z.tage) for z in self.zaehler})

    def deckt(self, schluessel: str, tag: date) -> bool:
        """Steht dieser Tag dieses Zählers (Kanal-Schlüssel, z. B. ``basis:netzbezug``) im Befund?"""
        return tag in self._je_schluessel.get(schluessel, ())


def tage_ohne_zeile(zeilen: Sequence[int], heute: date, jetzt_ts: int) -> list[date]:
    """Die Tage ohne Zeile (Regel im Kopf) aus den sortierten Zeilen-Beginnen ``zeilen`` des Zählers — die letzte Zeile
    vor dem Fenster eingeschlossen. Aufsteigend."""
    if not zeilen:
        return []
    erste = zeilen[0]
    mit_zeile = {date.fromtimestamp(ts) for ts in zeilen}
    out = []
    for i in range(FENSTER_TAGE - 1, -1, -1):
        tag = heute - timedelta(days=i)
        beginn = int(datetime.combine(tag, time()).timestamp())
        ende = int(datetime.combine(tag + timedelta(days=1), time()).timestamp())
        if ende + FAELLIG_S > jetzt_ts or erste >= beginn or tag in mit_zeile:
            continue            # nicht abgeschlossen, vor der ersten Zeile des Zählers, oder der Tag hat eine Zeile
        out.append(tag)
    return out


def beginn_der_luecke(zeilen: Sequence[int], erster_tag_ohne_zeile: date) -> date:
    """Der Tag nach der letzten Zeile vor ``erster_tag_ohne_zeile`` — im Fenster dieser Tag selbst, sonst früher (die
    letzte Zeile vor dem Fenster steht in ``zeilen``)."""
    k = bisect_left(zeilen, int(datetime.combine(erster_tag_ohne_zeile, time()).timestamp()))
    return date.fromtimestamp(zeilen[k - 1]) + timedelta(days=1) if k else erster_tag_ohne_zeile


def uhr() -> datetime:
    """Die Uhr des Befunds (Ortszeit; in Tests gestellt)."""
    return datetime.now()


async def _zaehler(db, anlage: Anlage, heute: date, jetzt_ts: int) -> list[PvZaehler]:
    """Die Zähler der ``KATEGORIEN`` mit Kanal (heute aktive Geräte) und der heute geltenden Quelle ihres Kanals."""
    from backend.models.kanal import Kanal, KanalQuelle
    from backend.services.kanal.bilanz_adapter import zaehler_eintraege
    from backend.services.kanal.bilanz_leser import bilanz_stamm

    stamm = await bilanz_stamm(db, anlage.id)
    invs_by_id = {str(i.id): i for i in stamm.invs if i.ist_aktiv_an(heute)}
    eintraege = await zaehler_eintraege(db, stamm.anlage, invs_by_id, heute)
    out = []
    for key in sorted({e.sensor_key for e in eintraege if e.kategorie in KATEGORIEN}):
        kanal_id = (await db.execute(select(Kanal.id).where(Kanal.anlage_id == anlage.id, Kanal.key == key))).scalar()
        if kanal_id is None:
            continue
        quelle = (await db.execute(select(KanalQuelle.familie, KanalQuelle.statistic_id).where(
            KanalQuelle.kanal_id == kanal_id, KanalQuelle.gueltig_ab <= jetzt_ts)
            .order_by(KanalQuelle.gueltig_ab.desc()).limit(1))).first()
        if quelle is not None:
            out.append(PvZaehler(key, kanal_id, quelle[0], quelle[1]))
    return out


async def lade_deckung(db, anlage: Anlage, *, jetzt: Optional[datetime] = None) -> ZaehlerDeckung:
    """Die Deckung einer Anlage (Regel im Kopf) — eine Abfrage-Folge je Zähler, danach ohne Datenbank."""
    jetzt = jetzt or uhr()
    jetzt_ts, heute = int(jetzt.timestamp()), jetzt.date()
    von_ts = int(datetime.combine(heute - timedelta(days=FENSTER_TAGE - 1), time()).timestamp())
    zaehler: list[ZaehlerOhneTage] = []
    gruende: set[str] = set()
    for z in await _zaehler(db, anlage, heute, jetzt_ts):
        grund = quelle_laeuft(z)
        if grund is not None:
            if grund:
                gruende.add(grund)
            continue
        zeilen = await zeilen_des_zaehlers(db, z.kanal_id, von_ts, jetzt_ts)
        tage = tage_ohne_zeile(zeilen, heute, jetzt_ts)
        if not tage:
            continue
        nach = int(datetime.combine(tage[-1] + timedelta(days=1), time()).timestamp())
        laufend = not zeilen or zeilen[-1] < nach
        beginn = beginn_der_luecke(zeilen, tage[0])
        zaehler.append(ZaehlerOhneTage(z.schluessel, z.familie, z.statistic_id, tuple(tage), laufend, beginn,
                                       beginn <= heute - timedelta(days=FENSTER_TAGE - 1)))
    return ZaehlerDeckung(tuple(zaehler), frozenset(gruende))


def _tage(z: ZaehlerOhneTage, *, dativ: bool) -> str:
    return anzahl_tage(len(z.tage), dativ=dativ, nur_fenster=z.ab_fensteranfang)


def _zeitraum(z: ZaehlerOhneTage) -> str:
    """«seit …», wenn alle Tage ohne Zeile eine Lücke bilden, die noch andauert; sonst «von … bis …» — ab dem Beginn der
    ersten Lücke (Regel im Kopf), nie ab dem ersten Tag des Fensters."""
    zusammenhaengend = (z.tage[-1] - z.tage[0]).days + 1 == len(z.tage)
    beginn = z.beginn or z.tage[0]
    if z.laufend and zusammenhaengend:
        return f"seit {fmt_datum(beginn)}"
    zeitraum = f"von {fmt_datum(beginn)} bis {fmt_datum(z.tage[-1])}"
    return f"{zeitraum}, dauert an" if z.laufend else zeitraum


def _quelle(z: ZaehlerOhneTage) -> str:
    from backend.models.kanal import FAMILIE_SPIEGEL

    if z.familie == FAMILIE_SPIEGEL:
        return f" (Sensor {z.statistic_id})" if z.statistic_id else ""
    return " (über MQTT)"


def _befund(namen: Mapping[str, str], deckung: ZaehlerDeckung) -> CheckErgebnis:
    """Die eine Erzeuger-Stelle des Codes (W-1); Sprung «Zur Zuordnung» an das Feld des Zählers mit den meisten Tagen
    ohne Zeile (W-2: Ziel-Bauer)."""
    zs = deckung.zaehler
    ziel = max(zs, key=lambda z: (len(z.tage), z.tage[-1], z.schluessel))
    if len(zs) == 1:
        meldung = SATZ_EIN.format(name=namen[ziel.schluessel], tage=_tage(ziel, dativ=True), zeitraum=_zeitraum(ziel))
    else:
        meldung = SATZ_MEHR.format(n=fmt_zahl(len(zs)))
    zeilen = [SATZ_ZEILE.format(name=namen[z.schluessel], quelle=_quelle(z), zeitraum=_zeitraum(z),
                                tage=_tage(z, dativ=False)) for z in zs]
    teile = ziel.schluessel.split(":")
    return CheckErgebnis(
        kategorie=CheckKategorie.ENERGIEPROFIL_ABDECKUNG.value,
        schwere=SCHWERE,
        meldung=meldung,
        details=" ".join([SATZ_EINLEITUNG, *zeilen, SATZ_REGEL, SATZ_WEG]),
        investition_id=int(teile[1]) if len(teile) == 3 and teile[0] == "inv" and teile[1].isdigit() else None,
        code="zaehler_ohne_tageswerte",
        ziel=ziel_datenquelle_schluessel(ziel.schluessel),
        werte={"zaehler": [{"schluessel": z.schluessel, "sensor": z.statistic_id, "laufend": z.laufend,
                            "tage": len(z.tage), "von": z.tage[0].isoformat(), "bis": z.tage[-1].isoformat()}
                           for z in zs]},
    )


class ZaehlerLueckeChecks:
    """Ein Befund je Anlage mit Zählern, die an ganzen Tagen der letzten 90 Tage keine Zeile hatten (Regel im Kopf)."""

    async def _check_zaehler_ohne_tageswerte(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.models.investition import Investition
        from backend.services.daten_checker.datenquelle.geloescht import feld_name

        deckung = await lade_deckung(self.db, anlage)
        for grund in sorted(deckung.gruende):
            self._nicht_ausfuehrbar_merken(PRUEFUNG, grund)
        if not deckung.zaehler:
            return []
        invs = {str(i.id): i for i in (await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()}
        return [_befund({z.schluessel: feld_name(invs, z.schluessel) for z in deckung.zaehler}, deckung)]


__all__ = ["CODE", "FENSTER_TAGE", "KATEGORIEN", "SCHWERE", "ZEILE_VERWEIS", "ZaehlerDeckung", "ZaehlerLueckeChecks",
           "ZaehlerOhneTage", "beginn_der_luecke", "lade_deckung", "tage_ohne_zeile"]
