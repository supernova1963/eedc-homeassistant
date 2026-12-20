"""Daten-Checker — ein PV-Zähler liefert keine Stundenwerte (``pv_zaehler_ohne_stundenwerte``).

**Warum es das gibt.** eedc zählt Zählerlücken wie Home Assistant: fehlen einem PV-Zähler Stundenwerte, steht die Menge
der Lücke in der ersten Stunde, die er wieder liefert; ein Tag dazwischen ohne Zeile hat für ihn keinen Wert («—», Harte
Regel «Zähler und HA-Parität» Nr. 2 b — bis Etappe 1 Lauf 4 stand hier «tragen für ihn nichts»), und Prognosegüte und
Spanne zählen ihn nicht (BERECHNUNGEN §4.1f/§4.1g). Die übrigen Zähler nennt ``zaehler_luecke.py``. Kein anderer Befund nennt das: ``erfassung_stillstand`` kennzeichnet eine
Lücke nur der PV-Achse bewusst nicht (``tagesbilanz._paarung_der_zeile`` — ein Wechselrichter, der nachts keine Zeilen
schreibt), und eine Lücke, die noch andauert, hat noch keine Nachtragsstunde; ``leere_tage_trotz_zaehler`` und
``stundenwerte_ha_fuehrt_teil_nicht`` vergleichen eedc mit Home Assistant und schweigen, wenn die Quelle selbst nichts
geliefert hat; ``pv_zaehler_steht`` sieht nur einen Anlagenzähler, der Zeilen ohne Zuwachs liefert. Dieser Befund nennt
den Zähler, seit wann bzw. von wann bis wann, mit dem Lösungsweg an der Quelle. eedc schätzt und verteilt nichts.

**Die Regel (Schwelle «ein ganzer Tag mit Sonne»).** Ein **Ausfall-Tag** eines PV-Zählers ist ein Tag ``D`` der letzten
``FENSTER_TAGE`` Tage, an dem der Zähler (Kanal-Zeilen, ``kanal_statistik``) ab der ersten Stunde mit Sonne bis Mitternacht
keine Zeile hat, obwohl er vorher schon Zeilen hatte, und dessen Stunden mit Sonne vorbei sind (die letzte endet mindestens
``FAELLIG_S`` vor der Uhr — Home Assistant schreibt die Stunde kurz nach ihrem Ende, eedc übernimmt sie stündlich). Stunde
mit Sonne: eine volle Stunde, deren Mitte zwischen Sonnenauf- und -untergang am Ort der Anlage liegt
(``solar_forecast_service.sonnenauf_unter_stunde``); ohne Koordinaten jede Stunde des Tages. Warum an der Kategorie: ein
Zähler, der Stundenwerte liefert, hat an jedem Tag mit Sonne mindestens eine Zeile — auch einer, der nachts abschaltet
(Wechselrichter «nicht verfügbar»; Nacht und Stunden vor Sonnenaufgang zählen nicht) und einer, der 0 kWh misst (Winter,
Schnee: die Zeilen sind da, nur ohne Zuwachs — kein Befund). Ein Zähler, der nur einmal am Tag meldet (abends), hat seine
Zeile am selben Tag — kein Befund; seine Tage tragen ihre Menge. Erst wenn alle Stunden mit Sonne eines Tages ohne Zeile
vorbei sind, ist sicher, dass die Menge dieses Tages nicht an diesem Tag steht — vorher kann eine späte Zeile die Stunden
noch nachtragen (Wechselrichter, der spät aufwacht). Die Ausfall-Tage einer Lücke bilden einen Zeitraum: von der Stunde
nach der letzten Zeile bis zur nächsten Zeile (``None``: dauert an). Beginnt ein Zeitraum am ersten Tag des Fensters oder
davor, nennt der Text seinen wirklichen Beginn (die Stunde nach der letzten Zeile, die ``zeilen_des_zaehlers`` schon vor dem
Fenster liest) und sagt, dass die Tageszahl nur die letzten ``FENSTER_TAGE`` Tage zählt (:func:`anzahl_tage`; Etappe 1
Lauf 8 — vorher stand dort nur die Zahl im Fenster neben einem früheren Beginn). Die Schwester ``zaehler_luecke.py`` baut
ihre Texte gleich.

**Welche Zähler.** Die PV-Zähler der Bilanz (Kategorie ``pv``: PV-Module, Balkonkraftwerke, Anlagenzähler «PV gesamt»)
der heute aktiven Geräte, über dieselbe Zuordnung wie Bilanz und PV-Ist (``kanal.bilanz_leser.bilanz_stamm``); ein Feld
auf «Keine» oder ohne Zuordnung steht nicht darin. Geprüft wird ein Zähler nur mit laufender Quelle in eedc: der Spiegel
aus Home Assistant (Familie ``spiegel``), wenn die Langzeitstatistik erreichbar ist, die Mitschrift über MQTT, wenn der
Empfang mit dem Broker verbunden ist. Sonst kann eedc nicht sagen, ob der Zähler liefert — die Prüfung steht im Kopf des
Daten-Checkers als «nicht ausführbar» (E5 V4, wie ``prognosequelle.py``). Ein Zähler ohne jede Zeile ist hier kein Fall
(dafür ``feld_wartet_auf_statistik`` und die Abdeckungs-Befunde).

Schwesterdateien: ``erfassung_stillstand.py`` (Lücke aller Bilanz-Zähler mit Nachtrag), ``datenquelle/zaehler_steht.py``
(eingefrorener Anlagenzähler), ``prognosequelle.py`` (Form «nicht ausführbar»).
"""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Optional, Sequence

from sqlalchemy import func, select

from backend.core.zahlenformat import fmt_datum, fmt_zahl
from backend.models.anlage import Anlage

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_datenquelle_schluessel

CODE = "pv_zaehler_ohne_stundenwerte"
#: Wie weit der Befund zurückblickt (Tage, heute eingeschlossen) — wie ``erfassung_stillstand`` und die Prognosegüte.
FENSTER_TAGE = 90
#: Eine Stunde gilt als fällig, wenn ihr Ende so lange vorbei ist (Home Assistant schreibt die Stunde wenige Minuten nach
#: ihrem Ende, eedc übernimmt sie im Stundenlauf).
FAELLIG_S = 3600
#: Höchstens so viele Zeiträume nennt der Text je Zähler (neueste zuerst); der Rest als Zahl.
MAX_ZEITRAEUME = 5
#: Die Kategorie der PV-Zähler in der Bilanz (``snapshot/keys.py``; ``kanal/pv_stunden.KATEGORIE_PV``).
KATEGORIE_PV = "pv"
#: Kennung der Stände, die eedc vor der ersten Kanal-Zeile aus seinen Zählerständen nachgefüllt hat — keine laufende Quelle.
_NACHFUELL_PRAEFIX = "sensor_snapshots:"
_STUNDE = 3600

PRUEFUNG = "PV-Zähler liefert Stundenwerte"
GRUND_HA = "Home Assistant nicht erreichbar"
GRUND_MQTT = "MQTT-Empfang nicht verbunden"

SATZ_LAUFEND = "PV-Zähler «{name}» liefert seit {seit} keine Stundenwerte"
SATZ_VORBEI = "PV-Zähler «{name}» hat an {tage} keine Stundenwerte geliefert ({von} … {bis})"
SATZ_EINLEITUNG = ("An {tage} hatte eedc von diesem Zähler{quelle} für keine Stunde mit Sonne einen Stundenwert. Nachtstunden "
                   "zählen nicht — ein Wechselrichter, der nachts abschaltet, löst den Hinweis nicht aus —, und ein "
                   "Zähler, der 0 kWh meldet, liefert Werte.")
SATZ_ZEITRAUM_LAUFEND = "Seit {von} fehlen die Stundenwerte ({tage} mit Sonne ohne Wert)."
SATZ_ZEITRAUM_VORBEI = ("Vom {von} bis {bis} fehlten die Stundenwerte ({tage} mit Sonne ohne Wert); die Menge dieser Zeit "
                        "steht in der Stunde ab {bis}.")
SATZ_WEITERE = "Dazu {n} ältere Zeiträume."
SATZ_REGEL = ("eedc schätzt die fehlenden Stunden nicht und verteilt keine Menge: wie in Home Assistant steht die "
              "Menge einer Lücke in der ersten Stunde, die der Zähler wieder liefert, und ein Tag der Lücke ohne "
              "Stundenwert hat für ihn keinen Wert («—»).")
SATZ_WEG = ("Zu tun ist etwas an der Quelle: prüfen, ob der Sensor in Home Assistant (bzw. das MQTT-Topic) Werte "
            "liefert und Home Assistant für ihn eine Langzeitstatistik führt.")
#: Schwere des Befunds — auch die Farbe des Symbols «siehe Daten-Checker» am Wert.
SCHWERE = CheckSeverity.INFO
#: Die eine Zeile am Symbol «siehe Daten-Checker» neben dem «—» eines Tages, den dieser Befund nennt.
ZEILE_VERWEIS = "Der PV-Zähler hat an diesem Tag keine Stundenwerte geliefert — siehe Daten-Checker."


@dataclass
class Zeitraum:
    """Eine Lücke eines PV-Zählers mit mindestens einem Ausfall-Tag: ``von`` = Beginn der ersten Stunde ohne Zeile,
    ``bis`` = Beginn der nächsten Zeile (``None``: dauert an), ``tage`` = die Ausfall-Tage im Fenster,
    ``ab_fensteranfang``: der Zeitraum beginnt am ersten Tag des Fensters oder davor (die Tageszahl zählt nur das Fenster)."""

    von: int
    bis: Optional[int]
    tage: list[date] = field(default_factory=list)
    ab_fensteranfang: bool = False


def stunden_mit_sonne(tag: date, lat: Optional[float], lon: Optional[float]) -> list[int]:
    """Beginn (Unix-Sekunden, Ortszeit der Anlage = Ortszeit des Prozesses) jeder vollen Stunde des Tages, deren Mitte
    zwischen Sonnenauf- und -untergang liegt; ohne Koordinaten jede Stunde des Tages."""
    from backend.services.solar_forecast_service import sonnenauf_unter_stunde

    beginn = int(datetime.combine(tag, time()).timestamp())
    ende = int(datetime.combine(tag + timedelta(days=1), time()).timestamp())
    stunden = list(range(beginn, ende, _STUNDE))
    if lat is None or lon is None:
        return stunden
    auf, unter = sonnenauf_unter_stunde(tag.isoformat(), lat, lon)
    out = []
    for ts in stunden:
        dt = datetime.fromtimestamp(ts)
        mitte = dt.hour + dt.minute / 60 + 0.5
        if auf <= mitte <= unter:
            out.append(ts)
    return out


def zeitraeume(zeilen: Sequence[int], heute: date, jetzt_ts: int, lat: Optional[float],
               lon: Optional[float]) -> list[Zeitraum]:
    """Die Zeiträume mit Ausfall-Tagen (Regel im Kopf) aus den sortierten Zeilen-Beginnen ``zeilen`` des Zählers — die
    letzte Zeile vor dem Fenster eingeschlossen. Älteste zuerst."""
    je_luecke: dict[int, Zeitraum] = {}
    for i in range(FENSTER_TAGE - 1, -1, -1):
        tag = heute - timedelta(days=i)
        sonne = stunden_mit_sonne(tag, lat, lon)
        if not sonne or sonne[-1] + _STUNDE + FAELLIG_S > jetzt_ts:
            continue
        mitternacht = int(datetime.combine(tag + timedelta(days=1), time()).timestamp())
        k = bisect_left(zeilen, sonne[0])
        if k == 0 or (k < len(zeilen) and zeilen[k] < mitternacht):
            continue            # vor der ersten Zeile des Zählers, oder der Tag hat ab der ersten Sonnenstunde eine Zeile
        vor = zeilen[k - 1]
        z = je_luecke.setdefault(vor, Zeitraum(vor + _STUNDE, zeilen[k] if k < len(zeilen) else None))
        z.tage.append(tag)
    erster_tag = heute - timedelta(days=FENSTER_TAGE - 1)
    for z in je_luecke.values():
        z.ab_fensteranfang = date.fromtimestamp(z.von) <= erster_tag
    return sorted(je_luecke.values(), key=lambda z: z.von)


@dataclass(frozen=True)
class PvZaehler:
    schluessel: str
    kanal_id: int
    familie: str
    statistic_id: Optional[str]


async def pv_zaehler(db, anlage: Anlage, heute: date, jetzt_ts: int) -> list[PvZaehler]:
    """Die PV-Zähler der Bilanz mit Kanal (heute aktive Geräte) und der heute geltenden Quelle ihres Kanals."""
    from backend.models.kanal import Kanal, KanalQuelle
    from backend.services.kanal.bilanz_leser import bilanz_stamm

    stamm = await bilanz_stamm(db, anlage.id)
    eintraege = await stamm.eintraege(db, lambda i: i.ist_aktiv_an(heute), heute)
    out = []
    for key in sorted({e.sensor_key for e in eintraege if e.kategorie == KATEGORIE_PV}):
        kanal_id = (await db.execute(select(Kanal.id).where(Kanal.anlage_id == anlage.id, Kanal.key == key))).scalar()
        if kanal_id is None:
            continue
        quelle = (await db.execute(select(KanalQuelle.familie, KanalQuelle.statistic_id).where(
            KanalQuelle.kanal_id == kanal_id, KanalQuelle.gueltig_ab <= jetzt_ts)
            .order_by(KanalQuelle.gueltig_ab.desc()).limit(1))).first()
        if quelle is not None:
            out.append(PvZaehler(key, kanal_id, quelle[0], quelle[1]))
    return out


async def zeilen_des_zaehlers(db, kanal_id: int, von_ts: int, bis_ts: int) -> list[int]:
    """Beginne der Zeilen in ``[von_ts, bis_ts)`` und davor die letzte Zeile vor ``von_ts`` (falls es eine gibt)."""
    from backend.models.kanal import KanalStatistik

    vor = (await db.execute(select(func.max(KanalStatistik.start_ts)).where(
        KanalStatistik.kanal_id == kanal_id, KanalStatistik.start_ts < von_ts))).scalar()
    im = [r[0] for r in (await db.execute(select(KanalStatistik.start_ts).where(
        KanalStatistik.kanal_id == kanal_id, KanalStatistik.start_ts >= von_ts, KanalStatistik.start_ts < bis_ts)
        .order_by(KanalStatistik.start_ts))).all()]
    return ([vor] if vor is not None else []) + im


def quelle_laeuft(z: PvZaehler) -> Optional[str]:
    """``None``, wenn eedc die Quelle des Zählers gerade übernimmt; sonst der Grund für «nicht ausführbar». Eine Quelle
    ohne laufende Übernahme (nachgefüllte Stände, eingefrorene Werte) ⇒ ``""`` (still übergangen)."""
    from backend.models.kanal import FAMILIE_MITSCHRIFT, FAMILIE_SPIEGEL

    if z.familie == FAMILIE_SPIEGEL:
        from backend.services.ha_statistics_service import get_ha_statistics_service

        return None if get_ha_statistics_service().is_available else GRUND_HA
    if z.familie == FAMILIE_MITSCHRIFT and not (z.statistic_id or "").startswith(_NACHFUELL_PRAEFIX):
        from backend.services.mqtt_inbound_service import get_mqtt_inbound_service

        dienst = get_mqtt_inbound_service()
        verbunden = dienst is not None and dienst._running and dienst.cache.verbunden
        return None if verbunden else GRUND_MQTT
    return ""


def uhr() -> datetime:
    """Die Uhr des Befunds (Ortszeit; in Tests gestellt)."""
    return datetime.now()


def _zeitpunkt(ts: int) -> str:
    dt = datetime.fromtimestamp(ts)
    return f"{fmt_datum(dt.date())}, {dt.hour} Uhr"


def anzahl_tage(n: int, *, dativ: bool, nur_fenster: bool = False) -> str:
    """Die Tageszahl eines Befunds — «3 Tage»/«an 3 Tagen»; zählt sie nur das Fenster, weil die Lücke am ersten Tag des
    Fensters oder davor beginnt, «89 der letzten 90 Tage» (beide Lücken-Befunde gleich)."""
    if nur_fenster:
        return f"{fmt_zahl(n)} der letzten {fmt_zahl(FENSTER_TAGE)} Tage"
    if n == 1:
        return f"{fmt_zahl(n)} Tag"
    return f"{fmt_zahl(n)} Tagen" if dativ else f"{fmt_zahl(n)} Tage"


def texte(name: str, quelle: str, zr: list[Zeitraum]) -> tuple[str, str]:
    """Meldung und Details (die Schritte stehen im Lösungsweg ``docs/daten-checker/<code>.md``)."""
    alle = [t for z in zr for t in z.tage]
    fenster = zr[0].ab_fensteranfang          # nur der älteste Zeitraum kann am Fensteranfang beginnen
    laufend = zr[-1] if zr[-1].bis is None else None
    if laufend is not None:
        meldung = SATZ_LAUFEND.format(name=name, seit=_zeitpunkt(laufend.von))
    else:
        von = date.fromtimestamp(zr[0].von) if fenster else min(alle)
        meldung = SATZ_VORBEI.format(name=name, tage=anzahl_tage(len(alle), dativ=True, nur_fenster=fenster),
                                     von=fmt_datum(von), bis=fmt_datum(max(alle)))
    saetze = [SATZ_EINLEITUNG.format(tage=anzahl_tage(len(alle), dativ=True, nur_fenster=fenster), quelle=quelle)]
    for z in list(reversed(zr))[:MAX_ZEITRAEUME]:
        tage = anzahl_tage(len(z.tage), dativ=False, nur_fenster=z.ab_fensteranfang)
        if z.bis is None:
            saetze.append(SATZ_ZEITRAUM_LAUFEND.format(von=_zeitpunkt(z.von), tage=tage))
        else:
            saetze.append(SATZ_ZEITRAUM_VORBEI.format(von=_zeitpunkt(z.von), bis=_zeitpunkt(z.bis), tage=tage))
    if len(zr) > MAX_ZEITRAEUME:
        saetze.append(SATZ_WEITERE.format(n=len(zr) - MAX_ZEITRAEUME))
    return meldung, " ".join(saetze + [SATZ_REGEL, SATZ_WEG])


def _befund(name: str, z: PvZaehler, zr: list[Zeitraum]) -> CheckErgebnis:
    """Die eine Erzeuger-Stelle des Codes (W-1); Sprung «Zur Zuordnung» an das Feld des Zählers (W-2: Ziel-Bauer)."""
    from backend.models.kanal import FAMILIE_SPIEGEL

    if z.familie == FAMILIE_SPIEGEL:
        quelle = f" (Sensor {z.statistic_id})" if z.statistic_id else ""
    else:
        quelle = " (über MQTT)"
    meldung, details = texte(name, quelle, zr)
    teile = z.schluessel.split(":")
    return CheckErgebnis(
        kategorie=CheckKategorie.ENERGIEPROFIL_ABDECKUNG.value,
        schwere=SCHWERE,
        meldung=meldung,
        details=details,
        investition_id=int(teile[1]) if len(teile) == 3 and teile[0] == "inv" and teile[1].isdigit() else None,
        code="pv_zaehler_ohne_stundenwerte",
        ziel=ziel_datenquelle_schluessel(z.schluessel),
        werte={"schluessel": z.schluessel, "sensor": z.statistic_id,
               "laufend": zr[-1].bis is None, "tage": sum(len(x.tage) for x in zr),
               "zeitraeume": [{"von": datetime.fromtimestamp(x.von).isoformat(timespec="minutes"),
                               "bis": None if x.bis is None else datetime.fromtimestamp(x.bis).isoformat(timespec="minutes"),
                               "tage": len(x.tage)} for x in zr]},
    )


@dataclass(frozen=True)
class PvDeckung:
    """Die Zeiträume mit Ausfall-Tagen je PV-Zähler einer Anlage (einmal geladen) — :meth:`deckt` ohne Datenbank-Runde.
    Eine Regel, ein Ort: der Befund nennt genau diese Tage, und das Symbol «siehe Daten-Checker» am «—» der Erzeugung
    in Cockpit → Tag steht genau an ihnen.

    ``gruende``: warum die Prüfung für einen Teil der Zähler nicht ausführbar war (Quelle nicht erreichbar); deren Tage
    stehen nicht in der Deckung."""

    zaehler: tuple[tuple[PvZaehler, tuple[Zeitraum, ...]], ...] = ()
    gruende: frozenset[str] = frozenset()

    def deckt(self, tag: date) -> bool:
        """Steht dieser Tag für irgendeinen PV-Zähler der Anlage im Befund?"""
        return any(tag in zr.tage for _z, zrs in self.zaehler for zr in zrs)


async def lade_pv_deckung(db, anlage: Anlage, *, jetzt: Optional[datetime] = None) -> PvDeckung:
    """Die Deckung einer Anlage (Regel im Kopf) — eine Abfrage-Folge je PV-Zähler, danach ohne Datenbank."""
    jetzt = jetzt or uhr()
    jetzt_ts, heute = int(jetzt.timestamp()), jetzt.date()
    von_ts = int(datetime.combine(heute - timedelta(days=FENSTER_TAGE - 1), time()).timestamp())
    zaehler: list[tuple[PvZaehler, tuple[Zeitraum, ...]]] = []
    gruende: set[str] = set()
    for z in await pv_zaehler(db, anlage, heute, jetzt_ts):
        grund = quelle_laeuft(z)
        if grund is not None:
            if grund:
                gruende.add(grund)
            continue
        zr = zeitraeume(await zeilen_des_zaehlers(db, z.kanal_id, von_ts, jetzt_ts), heute, jetzt_ts,
                        anlage.latitude, anlage.longitude)
        if zr:
            zaehler.append((z, tuple(zr)))
    return PvDeckung(tuple(zaehler), frozenset(gruende))


class PvZaehlerLueckeChecks:
    """Befund je PV-Zähler mit Ausfall-Tagen in den letzten 90 Tagen (Regel im Kopf)."""

    async def _check_pv_zaehler_ohne_stundenwerte(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.models.investition import Investition
        from backend.services.daten_checker.datenquelle.geloescht import feld_name

        deckung = await lade_pv_deckung(self.db, anlage)
        out: list[CheckErgebnis] = []
        if deckung.zaehler:
            invs = {str(i.id): i for i in (await self.db.execute(
                select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()}
            out = [_befund(feld_name(invs, z.schluessel), z, list(zr)) for z, zr in deckung.zaehler]
        for grund in sorted(deckung.gruende):
            self._nicht_ausfuehrbar_merken(PRUEFUNG, grund)
        return out


__all__ = ["CODE", "FENSTER_TAGE", "SCHWERE", "PvDeckung", "PvZaehlerLueckeChecks", "ZEILE_VERWEIS", "Zeitraum", "anzahl_tage",
           "lade_pv_deckung", "pv_zaehler", "quelle_laeuft", "stunden_mit_sonne", "zeitraeume", "zeilen_des_zaehlers"]
