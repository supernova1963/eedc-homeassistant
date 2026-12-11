"""
Verbrauchsprofil-Service — stündliches Verbrauchsprofil aus EEDC-DB, HA-History oder MQTT.

Ausgelagert aus live_power_service.py (Schritt 4 des Refactorings).

Priorität der Datenquellen:
  1. TagesEnergieProfil (EEDC-DB) — lokal, kein HA-Call, überlebt Neustarts
  2. HA-History — Fallback für neue Installationen ohne DB-Daten
  3. MQTT Energy Snapshots — Fallback für Standalone ohne HA

**Alle drei Quellen bündeln backward** (`core/berechnungen/slot_konvention.py`,
#144/#297): Slot ``h`` = Energie im Intervall ``[h-1, h)``. Der DB-Pfad erbt das
aus ``TagesEnergieProfil.stunde``, HA-History und MQTT bekommen es über
``_slot_fenster``. Bis v4.0.5 bündelten die beiden Fallbacks forward (Energie
``[h, h+1)`` nach Index ``h``) — die gestrichelte Verbrauchsprognose im
Live-Chart lag damit eine Stunde zu früh, sichtbar nur bei frischer Installation
und im Standalone-Betrieb, weil sonst der DB-Pfad greift.

**Und alle drei Quellen zählen eine unvollständige Stunde nicht mit** (N-45/N-46).
Der DB-Pfad tut das von jeher: eine Stunde ohne Zeile liefert keine Stichprobe.
Die beiden Fallbacks taten es bis v4.0.5 nicht —

* MQTT maß den Zuwachs zwischen dem *ersten und letzten Snapshot innerhalb* der
  Stunde; das letzte Snapshot-Intervall fiel systematisch heraus (bei 5-Minuten-
  Takt rund 8 % zu wenig). Jetzt wird über die **Intervallgrenzen** gemessen,
  und fehlt ein Randwert, gilt die Stunde als unvollständig (N-45).
* HA hängte für jede Stunde eine Stichprobe an — auch für Stunden, in denen der
  Recorder gar nichts geliefert hatte. Aus *unbekannt* wurde so *war nichts*,
  und ein Tag ohne History drückte das Profil nach unten (N-46).

Eine ausgelassene Stunde bleibt im Ergebnis leer (``_build_profil_result``
nimmt nur Slots mit Stichproben auf); der Konsument in
``api/routes/live_wetter.py::_berechne_verbrauchsprofil`` erkennt den fehlenden
Slot und setzt seine Standard-Grundlast ein, statt still 0 kW anzunehmen
(Anschluss ADR-002/P4).
"""

import logging
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import datetime, timedelta, date
from types import SimpleNamespace
from typing import Iterator, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.heizgradtage import referenz_heizgradtage
from backend.core.berechnungen.slot_konvention import backward_slot_aus_period_start
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.utils.investition_filter import aktiv_jetzt
from backend.core.berechnungen.erzeuger_traeger import bkw_kinder_decken_vollstaendig
from backend.services.live_sensor_config import (
    ERZEUGER_TYPEN,
    extract_live_config,
)
from backend.services.live_history_service import (
    get_history_normalized,
    apply_invert_to_history,
)

logger = logging.getLogger(__name__)

# Profil-Fenster: die letzten 7 vollen Tage (heute ausgenommen — unvollständig).
# Identisch in allen drei Quellen: der DB-Pfad filtert `datum >= heute-7 < heute`,
# HA und MQTT laufen über `_slot_fenster(heute - 7 Tage)`.
TAGE_FENSTER = 7

# Wie alt ein Zählerstand an einer Stundengrenze höchstens sein darf, um noch als
# deren Randwert zu gelten. Der Scheduler schreibt MQTT-Snapshots alle 5 Minuten
# (`IntervalTrigger(minutes=5)`) — aber **nicht** auf die volle Stunde gerastert:
# die Phase hängt am Startzeitpunkt und verschiebt sich bei jedem Neustart. Im
# Normalbetrieb liegt der letzte Stand deshalb knapp unter 5 Minuten vor der
# Grenze; die 6. Minute ist Reserve für Scheduler-Verzug.
#
# Bewusst **nicht** großzügiger: ein ausgefallener Snapshot macht die Stunde
# unvollständig, und dann wird sie ausgelassen statt geschätzt. Die tolerierte
# Restunschärfe kostet keine Energie — benachbarte Stunden lesen denselben
# Randwert, die Tagessumme bleibt erhalten.
RAND_TOLERANZ = timedelta(minutes=6)


def _fenster_start(start_tag: date) -> datetime:
    """Frühester physischer Zeitpunkt, den das Slot-Fenster braucht.

    Backward: Slot 0 des ersten Tages ist das Intervall ``[Vortag 23:00, 00:00)``.
    Abfragen müssen also eine Stunde vor Mitternacht beginnen, sonst bliebe
    Slot 0 des ersten Tages leer.
    """
    return datetime.combine(start_tag, datetime.min.time()) - timedelta(hours=1)


def _slot_fenster(
    start_tag: date, tage: int = TAGE_FENSTER
) -> Iterator[tuple[datetime, datetime, date, int]]:
    """Physische Stundenintervalle → Backward-Slots (#144, #297).

    **Die einzige Stelle im Modul, die Energie einer Stunde zuordnet.** Die
    Zuordnung kommt aus ``backward_slot_aus_period_start`` (SoT
    ``core/berechnungen/slot_konvention.py``) — nicht aus einer eigenen
    Rechnung. Wer hier oder in einem Aufrufer ``h + 1`` schreibt, baut die
    nächste Fundstelle derselben Klasse (#297, `b8d6f2f2`, N-43).

    Liefert ``tage × 24`` Slots von ``(start_tag, 0)`` bis
    ``(start_tag + tage - 1, 23)``, je als
    ``(h_start, h_end, slot_datum, slot_stunde)`` mit dem physischen Intervall
    ``[h_start, h_end)``, das in diesen Slot gehört.
    """
    fenster_start = _fenster_start(start_tag)
    for i in range(tage * 24):
        h_start = fenster_start + timedelta(hours=i)
        h_end = h_start + timedelta(hours=1)
        slot_datum, slot_stunde = backward_slot_aus_period_start(h_start)
        yield h_start, h_end, slot_datum, slot_stunde


async def get_verbrauchsprofil(
    anlage: Anlage, db: AsyncSession, kwh_cache,
) -> Optional[dict]:
    """
    Berechnet ein individuelles stündliches Verbrauchsprofil aus den letzten
    7 vollen Tagen, getrennt nach Werktag (Mo-Fr) und Wochenende (Sa-So).

    Datenquellen (Priorität):
      1. TagesEnergieProfil (EEDC-DB)
      2. HA-History (Leistungs-Sensoren → Stundenmittel in kW)
      3. MQTT Energy Snapshots (kumulative kWh → stündliche Deltas)

    Verbrauch pro Stunde = PV + Netzbezug - Einspeisung

    Returns:
        {
            "werktag": {0: kW, 1: kW, ..., 23: kW},   # Backward-Slots: h = [h-1, h)
            "wochenende": {0: kW, 1: kW, ..., 23: kW},
            "tage_werktag": int,
            "tage_wochenende": int,
            "quelle": "ha" | "mqtt",
        }
        oder None wenn keine History verfügbar.
    """
    # Cache prüfen (unterscheidet "nicht gecacht" von "gecacht als keine Daten")
    cache = kwh_cache.get_profil(anlage.id)
    if cache is not None:
        if cache is kwh_cache.PROFIL_UNAVAILABLE:
            logger.info("Verbrauchsprofil Anlage %s: Cache-Hit (keine Daten)", anlage.id)
            return None
        logger.info(
            "Verbrauchsprofil Anlage %s: Cache-Hit (ok, quelle=%s)",
            anlage.id, cache.get("quelle"),
        )
        return cache

    # 1. Versuche EEDC-DB (TagesEnergieProfil) — lokal, kein HA-Call
    result = await _profil_from_db(anlage.id, db)
    logger.info(
        "Verbrauchsprofil Anlage %s: DB=%s",
        anlage.id,
        "None" if result is None else f"ok(wt={result.get('tage_werktag')},we={result.get('tage_wochenende')})",
    )

    # 2. Fallback: HA-History (neue Installation, noch keine DB-Daten)
    if result is None:
        result = await _profil_from_ha(anlage, db)
        logger.info(
            "Verbrauchsprofil Anlage %s: HA=%s",
            anlage.id,
            "None" if result is None else f"ok(quelle={result.get('quelle')},wt={result.get('tage_werktag')})",
        )

    # 3. Fallback: MQTT Energy Snapshots
    if result is None:
        result = await _profil_from_mqtt(anlage.id, db)
        logger.info(
            "Verbrauchsprofil Anlage %s: MQTT=%s",
            anlage.id,
            "None" if result is None else f"ok(wt={result.get('tage_werktag')},we={result.get('tage_wochenende')})",
        )

    # IMMER cachen — auch None, damit der teure Timeout sich nicht wiederholt
    kwh_cache.set_profil(anlage.id, result)

    return result


#: Lade-Hinweis für `stunden_der_tage` (HA-Bauform S5-R1): `waermepumpe_kw` holt die WP-Gruppe dazu, `wallbox_kw` die
#: E-Mob-Gruppe («App: Prognose-Seiten» C3, K3-6 — nur für den Anteil «Wallbox und E-Auto-Heimladung», das Profil liest es nicht).
_PROFIL_FELDER = ("verbrauch_kw", "waermepumpe_kw", "temperatur_c", "betriebsmodus_je_wp", "komponenten", "wallbox_kw")


async def _profil_from_db(
    anlage_id: int, db: AsyncSession
) -> Optional[dict]:
    """
    Verbrauchsprofil aus TagesEnergieProfil (EEDC-DB).

    Kein HA-Call, kein Netzwerk — reine DB-Abfrage. Überlebt jeden Neustart.
    Liefert Daten ab dem Moment, wo der Scheduler täglich aggregiert hat.

    Das Profil ist **Backward** (Slot ``h`` = ``[h-1, h)``) — es läuft neben den
    PV-Slots des Kanons (Live-Chart, ``ha_export_fenster``, Überschuss-Sensor).
    Die Bestandszeile ``TagesEnergieProfil.stunde`` ist schon ein Backward-Slot
    (der Aggregator schreibt ihn über ``lts_boundary_index``); die **Mischzeile
    eines Kanal-Tags** (``raster == "beginn"``, Zeile ``h`` = ``[h, h+1)``) liegt
    über ``slot_konvention.backward_slot_der_zeile`` auf Slot ``h + 1`` (N-784;
    bis dahin stand hier «hier wird nichts umgerechnet», und der Verbrauch eines
    Kanal-Tags lag eine Stunde zu früh). Ihre Stunde 23 ist Slot 0 des
    Folgetags; die von gestern 23 Uhr gehört zu heute und bleibt draußen.

    ⭐ **N-594: Warmwasser und Kühlen als Teilmengen der WP-Reihe.** Die
    Temperaturkorrektur der Prognose skaliert nur, was von der Außentemperatur
    abhängt (``heizgradtage.wp_strom_skaliert``). Dafür lernt dieser Pfad je
    Stunde zusätzlich ``wp_ww_<tagtyp>`` und ``wp_kuehlen_<tagtyp>`` —
    **Teilmengen** von ``wp_<tagtyp>`` über **dieselben** Stichproben (eine
    Stunde ohne Warmwasser trägt 0,0 bei, sonst wäre die Teilmenge größer als
    die Reihe). ``wp_<tagtyp>`` selbst bleibt unverändert. Die zwei Reihen gibt es
    nur, wenn in der Lernwoche eine davon > 0 ist. Woher die Trennung einer
    Stunde kommt: ``_wp_teilmengen_der_stunde``. ``_profil_from_ha`` und
    ``_profil_from_mqtt`` trennen nicht (benannte Grenze).

    ⭐ **K3-6 («App: Prognose-Seiten» C3): der Anteil «Wallbox und E-Auto-Heimladung»**
    (``wallbox_<tagtyp>``, kW je Backward-Slot) — ``wallbox_kw`` ist die Summe
    aus ``ladung_wallbox`` und ``verbrauch_eauto`` auf der Achse «wallbox».
    Eine Stunde zählt dafür nur, wenn sie fürs Profil zählt **und** die Achse
    «wallbox» nicht gebündelt ist (eine Lücke am Wallbox-Zähler bündelt mehrere
    Stunden Ladung in einen Slot); sonst fällt sie für beide Zähler aus. Eine
    Stunde, die zählt, aber keinen Wallbox-Wert trägt, zählt mit 0 — derselbe
    Nenner wie die Verbrauchsstunden des Slots, sonst stünde der Anteil über dem
    Verbrauch, ohne dass eine Stunde es tut (``_wallbox_stichprobe``). Die
    Reihe gibt es nur, wo das Profil des Tagtyps besteht und die Lernwoche
    Wallbox-Werte trägt (``_wallbox_reihen``). Das Profil selbst und seine
    Leser bewegen sich nicht; ``_profil_from_ha``/``_profil_from_mqtt`` lernen
    den Anteil nicht (benannte Grenze).
    """
    from backend.services.energie_profil.kanal_stunden import stunden_der_tage

    heute = date.today()
    start_date = heute - timedelta(days=TAGE_FENSTER)

    # HA-Bauform S5 (S5-R1): die Lernstunden aus `stunden_der_tage` — an einem Kanal-Tag die Mischzeilen (Verbrauch und
    # WP-Strom wie Cockpit → Tag, Stunde = Beginn; Temperatur, Betriebsart und Leistungspfad aus der Bestandszeile der
    # Stunde, S4-R-3b), sonst die Stundenzeile. Heute bleibt draußen (noch unvollständig).
    rows = await stunden_der_tage(db, anlage_id, start_date, heute - timedelta(days=1), felder=_PROFIL_FELDER)

    if not rows:
        return None

    # Plausibilitätsprüfung: Erkennt falsch gespeicherte Werte (z.B. W statt kW,
    # oder kumulative Wh-Zähler). Typischer Haushalts-Peak: 0.1–20 kW.
    # Median > 100 = unplausibel → None zurückgeben, Fallback auf HA-History.
    alle_verbrauch = [r.verbrauch_kw for r in rows if r.verbrauch_kw is not None]
    if alle_verbrauch:
        sorted_v = sorted(alle_verbrauch)
        median_v = sorted_v[len(sorted_v) // 2]
        if median_v > 100:
            logger.warning(
                "Anlage %s: TagesEnergieProfil verbrauch_kw-Median %.1f > 100 kW — "
                "DB-Daten unplausibel (falsch gemappter Sensor?), Fallback auf HA-History.",
                anlage_id, median_v,
            )
            return None

    werktag_sums: dict[int, list[float]] = {h: [] for h in range(24)}
    wochenende_sums: dict[int, list[float]] = {h: [] for h in range(24)}
    wp_werktag_sums: dict[int, list[float]] = {h: [] for h in range(24)}
    wp_wochenende_sums: dict[int, list[float]] = {h: [] for h in range(24)}
    werktage_set: set[str] = set()
    wochenende_set: set[str] = set()
    # N-593: Temperaturen JE TAG — die Referenz ist das Mittel der Tages-
    # Heizgradtage (K-2), nicht das Mittel aller Stunden.
    temp_je_tag: dict[date, list[float]] = {}
    hat_wp = False
    # N-594: Teilmengen der WP-Reihe je Tagtyp (False = Werktag, True = Wochenende) — gleiche Stichproben, gleiche
    # Nenner wie `wp_*_sums`.
    ww_sums = {False: {h: [] for h in range(24)}, True: {h: [] for h in range(24)}}
    kuehl_sums = {False: {h: [] for h in range(24)}, True: {h: [] for h in range(24)}}
    hat_teilmenge = False
    # K3-6: Wallbox und E-Auto-Heimladung je Tagtyp und Slot (Docstring).
    wb_sums = {False: {h: [] for h in range(24)}, True: {h: [] for h in range(24)}}
    wb_gesehen = {False: False, True: False}
    # „Genau EINE aktive Wärmepumpe" — dann ist die Zählermenge der Stunde ihre Menge (C-F2 ii).
    eine_wp = len((await db.execute(select(Investition.id).where(
        Investition.anlage_id == anlage_id, Investition.typ == "waermepumpe", aktiv_jetzt(),
    ))).all()) == 1

    from backend.core.berechnungen.slot_konvention import backward_slot_der_zeile
    from backend.core.berechnungen.spannen import verbrauch_gebuendelt, zeile_gebuendelt

    for row in rows:
        datum, stunde = backward_slot_der_zeile(row)
        if datum >= heute:
            continue  # Stunde 23 von gestern (Kanal-Tag) = Slot 0 von heute
        verbrauch_kw = row.verbrauch_kw
        temperatur_c = row.temperatur_c
        if verbrauch_kw is None:
            continue
        # Zählerlücken wie HA (§2): eine gebündelte Stunde ist keine Stichprobe
        # für das Stundenprofil — ihre Energie bleibt in jeder Summe.
        if verbrauch_gebuendelt(row):
            continue
        # Dasselbe je gelesener Achse: ist allein die WP-Achse gebündelt (Lücke nur am WP-Zähler), fällt die Zeile nur aus
        # der WP-Reihe und ihren Teilmengen (N-594, gleiche Stichproben) — der Hausverbrauch der Zeile bleibt eine.
        waermepumpe_kw = None if zeile_gebuendelt(row, "waermepumpe") else row.waermepumpe_kw

        ist_wochenende = datum.weekday() >= 5
        tag_str = datum.isoformat()

        wallbox_kw, wallbox_wert = _wallbox_stichprobe(row, zeile_gebuendelt(row, "wallbox"))
        if wallbox_kw is not None:
            wb_sums[ist_wochenende][stunde].append(wallbox_kw)
            wb_gesehen[ist_wochenende] = wb_gesehen[ist_wochenende] or wallbox_wert

        if waermepumpe_kw is not None:
            # N-594: auch 0,0 anhängen — derselbe Nenner wie die WP-Reihe.
            _ww, _kuehl = _wp_teilmengen_der_stunde(
                waermepumpe_kw, row.betriebsmodus_je_wp, row.komponenten, eine_wp=eine_wp,
            )
            ww_sums[ist_wochenende][stunde].append(_ww)
            kuehl_sums[ist_wochenende][stunde].append(_kuehl)
            hat_teilmenge = hat_teilmenge or _ww > 0 or _kuehl > 0

        if ist_wochenende:
            wochenende_sums[stunde].append(verbrauch_kw)
            wochenende_set.add(tag_str)
            if waermepumpe_kw is not None:
                wp_wochenende_sums[stunde].append(waermepumpe_kw)
                hat_wp = True
        else:
            werktag_sums[stunde].append(verbrauch_kw)
            werktage_set.add(tag_str)
            if waermepumpe_kw is not None:
                wp_werktag_sums[stunde].append(waermepumpe_kw)
                hat_wp = True

        if temperatur_c is not None:
            temp_je_tag.setdefault(datum, []).append(temperatur_c)

    ergebnis = _build_profil_result(
        werktag_sums, wochenende_sums, werktage_set, wochenende_set, "db",
        wp_werktag_sums=wp_werktag_sums if hat_wp else None,
        wp_wochenende_sums=wp_wochenende_sums if hat_wp else None,
        referenz_hdd_kd=referenz_heizgradtage(temp_je_tag),
    )
    if ergebnis is not None and hat_wp and hat_teilmenge:
        for tagtyp, ist_we in (("werktag", False), ("wochenende", True)):
            hat_reihe = ergebnis.get(f"wp_{tagtyp}") is not None
            ergebnis[f"wp_ww_{tagtyp}"] = _mittel_je_stunde(ww_sums[ist_we]) if hat_reihe else None
            ergebnis[f"wp_kuehlen_{tagtyp}"] = _mittel_je_stunde(kuehl_sums[ist_we]) if hat_reihe else None
    if ergebnis is not None:
        _wallbox_reihen(ergebnis, wb_sums, wb_gesehen)
    return ergebnis


def _wallbox_stichprobe(row, gebuendelt: bool) -> tuple[Optional[float], bool]:
    """K3-6: die Stichprobe «Wallbox und E-Auto-Heimladung» einer Stunde, die fürs Profil zählt, und ob sie einen Wert
    trägt. Gebündelt an der Achse «wallbox» ⇒ keine Stichprobe; ohne Wert ⇒ 0 (derselbe Nenner wie der Verbrauch des Slots).
    ``getattr``: Bestands- und Kanal-Zeile tragen das Feld immer (Modell-Spalte, ``stunden_adapter.FELDER``); eine Zeile ohne
    das Feld (gestellte Zeilen älterer Tests) zählt wie eine Stunde ohne Wert."""
    if gebuendelt:
        return None, False
    wert = getattr(row, "wallbox_kw", None)
    return (wert if wert is not None else 0.0), wert is not None


def _wallbox_reihen(ergebnis: dict, wb_sums: dict[bool, dict[int, list[float]]], gesehen: dict[bool, bool]) -> None:
    """K3-6: ``wallbox_<tagtyp>`` — das Stundenmittel «Wallbox und E-Auto-Heimladung» je Slot (wie ``_mittel_je_stunde``),
    nur wo das Profil des Tagtyps besteht und die Lernwoche des Tagtyps Wallbox-Werte trägt. Sonst kein Schlüssel: eine
    Anlage ohne Wallbox-Werte bekommt dasselbe Ergebnis wie vorher."""
    for tagtyp, ist_we in (("werktag", False), ("wochenende", True)):
        if ergebnis.get(tagtyp) is not None and gesehen[ist_we]:
            ergebnis[f"wallbox_{tagtyp}"] = _mittel_je_stunde(wb_sums[ist_we])


def _mittel_je_stunde(sums: dict[int, list[float]]) -> dict[int, float]:
    """Stundenmittel wie ``_build_profil_result.avg`` (3 Stellen) — nur Stunden mit Stichprobe."""
    return {h: round(sum(v) / len(v), 3) for h, v in sums.items() if v}


def _wp_teilmengen_der_stunde(
    wp_kw: float, modi: Optional[dict], komponenten: Optional[dict], *, eine_wp: bool,
) -> tuple[float, float]:
    """``(warmwasser_kw, kuehlen_kw)`` EINER Lernstunde — Teilmengen der Zählermenge ``wp_kw`` (N-594, C-F2).

    Die Menge der Stunde ist die **Zählermenge** ``TagesEnergieProfil.waermepumpe_kw`` — ``komponenten`` trägt eine
    Wärmepumpe nur, wenn ihr ein Leistungssensor zugeordnet ist. Die Trennung, je Gerät:

    (i) **getrennte Leistungssensoren:** der Betrag von ``komponenten["waermepumpe_<id>_warmwasser"]`` bzw.
        ``…_kuehlen``;
    (ii) **Betriebsmodus-Etikett** der Stunde (``betriebsmodus_je_wp``, überwiegender Modus) ``warmwasser`` bzw.
        ``kuehlen`` × die Stundenmenge des Geräts — aus ``komponenten["waermepumpe_<id>"]``, wenn ein
        Leistungssensor zugeordnet ist; bei genau EINER aktiven Wärmepumpe die Zählermenge selbst.

    Beides gedeckelt auf ``wp_kw``. ⛔ **Nie aus der Bauart** (``wp_art``, ADR-002/P13): ob eine Stunde Warmwasser
    oder Kühlen war, sagt nur die Messung, nicht die Gerätegattung. Mehrere Wärmepumpen ohne Leistungssensor: keine
    Trennung (benannte Grenze) — die Zählermenge lässt sich keinem Gerät zuordnen.
    """
    from backend.core.berechnungen.energie import waermepumpe_kwh_je_investition
    from backend.core.betriebsmodus import KUEHLEN, WARMWASSER

    if not wp_kw or wp_kw <= 0:
        return 0.0, 0.0
    komp = komponenten or {}
    ww = kuehl = 0.0
    getrennt: set[str] = set()
    for key, wert in komp.items():
        if not isinstance(wert, (int, float)) or not str(key).startswith("waermepumpe_"):
            continue
        inv_id, _, suffix = str(key)[len("waermepumpe_"):].partition("_")
        if not suffix:
            continue
        getrennt.add(inv_id)
        if suffix == "warmwasser":
            ww += abs(float(wert))
        elif suffix == "kuehlen":
            kuehl += abs(float(wert))
    menge_je_inv = waermepumpe_kwh_je_investition(komp)
    for inv_id, modus in (modi or {}).items():
        if modus not in (WARMWASSER, KUEHLEN) or str(inv_id) in getrennt:
            continue
        menge = menge_je_inv.get(str(inv_id))
        if menge is None and eine_wp:
            menge = wp_kw
        if menge is None:
            continue
        if modus == WARMWASSER:
            ww += menge
        else:
            kuehl += menge
    ww = min(ww, wp_kw)
    kuehl = min(kuehl, wp_kw - ww)
    return ww, kuehl


@dataclass
class _HaProfilKontext:
    """Geteilte Eingänge der Phasen von `_profil_from_ha` (RF-54): Live-Zuordnung, Sensoren je Rolle, Uhr und Fenster,
    die History, die Belege und die Stunden-Eimer des Profils."""
    anlage_id: int
    basis_live: dict[str, str]
    inv_live_map: dict[str, dict[str, str]]
    basis_invert: dict[str, bool]
    inv_invert_map: dict[str, dict[str, bool]]
    einsp_eid: Optional[str]
    bezug_eid: Optional[str]
    kombi_eid: Optional[str]
    pv_eids: list[str] = field(default_factory=list)
    wp_eids: list[str] = field(default_factory=list)
    temp_eid: Optional[str] = None
    now: Optional[datetime] = None
    start_tag: Optional[date] = None
    history: dict = field(default_factory=dict)
    beleg_eids: list[str] = field(default_factory=list)
    werktag_sums: dict[int, list[float]] = field(default_factory=lambda: {h: [] for h in range(24)})
    wochenende_sums: dict[int, list[float]] = field(default_factory=lambda: {h: [] for h in range(24)})
    wp_werktag_sums: dict[int, list[float]] = field(default_factory=lambda: {h: [] for h in range(24)})
    wp_wochenende_sums: dict[int, list[float]] = field(default_factory=lambda: {h: [] for h in range(24)})
    werktage_set: set[str] = field(default_factory=set)
    wochenende_set: set[str] = field(default_factory=set)
    temp_je_tag: dict[date, list[float]] = field(default_factory=dict)  # N-593, wie im DB-Pfad


async def _profil_from_ha(
    anlage: Anlage, db: AsyncSession
) -> Optional[dict]:
    """Verbrauchsprofil aus HA-History (Leistungs-Sensoren, kW-Mittelwerte).

    Das Stundenmittel über ``[h_start, h_end)`` landet im Backward-Slot, den
    ``_slot_fenster`` dafür nennt — dieselbe Zuordnung wie im DB-Pfad.

    Eine Stunde ohne Messpunkte am Netzanschluss liefert **keine** Stichprobe
    (N-46, s. Modul-Docstring).

    **Form (RF-54, 5.11.2026, Bauform RF-1):** Orchestrator über dem Kontext
    `_HaProfilKontext` — Erreichbarkeit und Netz-Zuordnung, Phase
    `_history_je_sensor` (Laden, N-536), der Beleg-Wächter (N-46), dann
    `_stunden_mittel` (Backward-Slot, Kombi-Vorzeichen, unbeobachtete Stunden),
    `_verbrauch_und_wp_anteil` (``max(0, PV + Bezug − Einspeisung)``, WP-Anteil,
    Werktag/Wochenende) und `_profil_ergebnis` (Dict, Referenz-HDD).
    """
    # N-156/F-26: kein Gate auf `HA_INTEGRATION_AVAILABLE` (= SUPERVISOR_TOKEN)
    # mehr — `get_history_normalized` liest über den `HAStateService`, der
    # Supervisor **und** Long-Lived-Token kennt und seine Erreichbarkeit selbst
    # prüft. Ohne Token liefert er nichts, und der Aufrufer fällt wie bisher auf
    # den DB-Pfad zurück.
    from backend.services.ha_state_service import get_ha_state_service

    if not get_ha_state_service().is_available:
        return None

    basis_live, inv_live_map, basis_invert, inv_invert_map = extract_live_config(anlage)

    einsp_eid = basis_live.get("einspeisung_w")
    bezug_eid = basis_live.get("netzbezug_w")
    kombi_eid = basis_live.get("netz_kombi_w")
    # Kombinierter Sensor als Fallback
    if not einsp_eid and not bezug_eid and kombi_eid:
        pass  # Kombi-Sensor wird unten behandelt
    elif not einsp_eid and not bezug_eid:
        return None

    ctx = _HaProfilKontext(anlage.id, basis_live, inv_live_map, basis_invert, inv_invert_map, einsp_eid, bezug_eid, kombi_eid)
    history = await _history_je_sensor(ctx, anlage, db)

    if not history:
        return None

    # ── Beleg dafür, dass eine Stunde überhaupt beobachtet wurde (N-46) ──
    #
    # Genommen werden die Netz-Sensoren: ohne sie ist „Verbrauch" gar nicht
    # bestimmbar, und sie belegen, dass der Recorder in dieser Stunde lief.
    # PV- und WP-Sensoren taugen nicht als Beleg — sie melden nachts bzw. im
    # Stillstand stundenlang keine Zustandsänderung, obwohl nichts fehlt.
    # Umgekehrt ist ``any`` statt ``all`` richtig: nachts steht der
    # Einspeise-Sensor konstant auf 0 (keine Zustandsänderung), mittags der
    # Bezugs-Sensor — einer von beiden bewegt sich immer.
    nutzt_kombi = bool(kombi_eid and not bezug_eid and not einsp_eid)
    netz_eids = [kombi_eid] if nutzt_kombi else [e for e in (bezug_eid, einsp_eid) if e]
    beleg_eids = [eid for eid in netz_eids if history.get(eid)]
    if not beleg_eids:
        logger.info(
            "Verbrauchsprofil Anlage %s: kein Netz-Sensor mit History im Fenster — "
            "ohne Netzmessung gäbe es nur die PV-Kurve als vermeintlichen Verbrauch.",
            anlage.id,
        )
        return None

    ctx.beleg_eids = beleg_eids
    stunden = _stunden_mittel(ctx)
    _verbrauch_und_wp_anteil(ctx, stunden)
    return _profil_ergebnis(ctx)


async def _history_je_sensor(ctx: _HaProfilKontext, anlage: Anlage, db: AsyncSession) -> dict:
    """Phase 1 von `_profil_from_ha` (RF-54): Sensoren je Rolle bestimmen und ihre History laden.

    PV = `leistung_w` der aktiven Erzeuger (`ERZEUGER_TYPEN`) außer der Entity eines Balkonkraftwerks, dessen
    `pv-module`-Kinder **alle** selbst messen (N-536), sonst `pv_gesamt_w`; WP = `leistung_w` der Wärmepumpen;
    Temperatur = `aussentemperatur_c`. Fenster ``[_fenster_start(heute − 7 Tage), jetzt]``, danach Vorzeichen-Invertierung
    (#58). Schreibt Sensoren, Uhr, Fenster und History auf den Kontext und gibt die History zurück.
    """
    inv_live_map, basis_live = ctx.inv_live_map, ctx.basis_live
    einsp_eid, bezug_eid, kombi_eid = ctx.einsp_eid, ctx.bezug_eid, ctx.kombi_eid

    # PV-Entity-IDs
    inv_result = await db.execute(
        select(
            Investition.id, Investition.typ, Investition.parent_investition_id
        ).where(Investition.anlage_id == anlage.id, aktiv_jetzt())
    )
    inv_zeilen = inv_result.all()
    inv_types = {str(row[0]): row[1] for row in inv_zeilen}
    # Die Elternschaft kommt aus derselben Query — N-536 braucht sie, und eine
    # zweite Abfrage dafür wäre an dieser Stelle die teurere Antwort.
    erzeuger = [
        SimpleNamespace(id=r[0], typ=r[1], parent_investition_id=r[2])
        for r in inv_zeilen
    ]

    # N-536: Hier liegen keine Werte vor, nur Zuordnungen — die Frage ist
    # deshalb nicht „wie groß ist der Rest", sondern „darf die Entity des
    # Balkonkraftwerks in die Summe". Sie darf genau dann nicht, wenn JEDES
    # seiner `pv-module`-Kinder selbst misst; fehlt einem die Zuordnung, bleibt
    # das Gerät drin (sonst verlöre das Profil die einzige Quelle für dieses
    # Kind). Der Rest-Anteil, den es dann zu viel trägt, ist dieselbe
    # Teil-Deckung, die auch der Tagespfad kennt.
    voll_gedeckte_bkw = bkw_kinder_decken_vollstaendig(
        erzeuger or [],
        lambda inv_id: bool((inv_live_map.get(inv_id) or {}).get("leistung_w")),
    )

    pv_eids: list[str] = []
    wp_eids: list[str] = []
    for inv_id, live in inv_live_map.items():
        typ = inv_types.get(inv_id)
        if typ in ERZEUGER_TYPEN and live.get("leistung_w"):
            if inv_id in voll_gedeckte_bkw:
                continue
            pv_eids.append(live["leistung_w"])
        elif typ == "waermepumpe" and live.get("leistung_w"):
            wp_eids.append(live["leistung_w"])

    # PV Gesamt aus Basis als Fallback
    if not pv_eids and basis_live.get("pv_gesamt_w"):
        pv_eids.append(basis_live["pv_gesamt_w"])

    temp_eid = basis_live.get("aussentemperatur_c")

    now = datetime.now()
    start_tag = now.date() - timedelta(days=TAGE_FENSTER)

    all_ids = list(set(filter(None, [einsp_eid, bezug_eid, kombi_eid] + pv_eids + wp_eids + ([temp_eid] if temp_eid else []))))
    history, _ = await get_history_normalized(all_ids, _fenster_start(start_tag), now)

    # Vorzeichen-Invertierung auf History anwenden (#58)
    apply_invert_to_history(
        history, basis_live, ctx.basis_invert, inv_live_map, ctx.inv_invert_map
    )

    ctx.pv_eids, ctx.wp_eids, ctx.temp_eid = pv_eids, wp_eids, temp_eid
    ctx.now, ctx.start_tag, ctx.history = now, start_tag, history
    return history


def _stunden_mittel(ctx: _HaProfilKontext) -> list[tuple[datetime, datetime, date, int, float, float, float]]:
    """Phase 2 von `_profil_from_ha` (RF-54): je beobachtetem Backward-Slot die Stundenmittel in kW.

    Liefert ``(h_start, h_end, slot_datum, h, pv_kw, bezug_kw, einsp_kw)`` für jeden Slot von `_slot_fenster`, dessen
    Stunde schon vorbei ist und in dem ein Beleg-Sensor einen Punkt hat (N-46 — sonst keine Stichprobe, gezählt und
    geloggt). Kombi-Sensor: Mittel ≥ 0 ist Bezug, < 0 ist Einspeisung (Betrag); sonst die dedizierten Mittel.
    """
    history, beleg_eids, now = ctx.history, ctx.beleg_eids, ctx.now
    pv_eids, einsp_eid, bezug_eid, kombi_eid = ctx.pv_eids, ctx.einsp_eid, ctx.bezug_eid, ctx.kombi_eid
    stunden: list[tuple[datetime, datetime, date, int, float, float, float]] = []
    unbeobachtet = 0

    for h_start, h_end, slot_datum, h in _slot_fenster(ctx.start_tag):
        if h_end > now:
            break

        if not any(
            any(h_start <= ts < h_end for ts, _ in history.get(eid, ()))
            for eid in beleg_eids
        ):
            unbeobachtet += 1
            continue  # nicht beobachtet ⇒ keine Stichprobe (N-46)

        pv_kw = 0.0
        for eid in pv_eids:
            pts = history.get(eid, [])
            h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
            if h_pts:
                pv_kw += sum(h_pts) / len(h_pts) / 1000

        bezug_kw = 0.0
        einsp_kw = 0.0
        if kombi_eid and not bezug_eid and not einsp_eid:
            pts = history.get(kombi_eid, [])
            h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
            if h_pts:
                avg_w = sum(h_pts) / len(h_pts)
                if avg_w >= 0:
                    bezug_kw = avg_w / 1000
                else:
                    einsp_kw = abs(avg_w) / 1000
        else:
            if bezug_eid:
                pts = history.get(bezug_eid, [])
                h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
                if h_pts:
                    bezug_kw = sum(h_pts) / len(h_pts) / 1000

            if einsp_eid:
                pts = history.get(einsp_eid, [])
                h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
                if h_pts:
                    einsp_kw = sum(h_pts) / len(h_pts) / 1000

        stunden.append((h_start, h_end, slot_datum, h, pv_kw, bezug_kw, einsp_kw))

    if unbeobachtet:
        logger.info(
            "Verbrauchsprofil Anlage %s: %d von %d Stunden ohne Netz-History — "
            "ausgelassen statt als 0 kW gezählt.",
            ctx.anlage_id, unbeobachtet, TAGE_FENSTER * 24,
        )
    return stunden


def _verbrauch_und_wp_anteil(
    ctx: _HaProfilKontext, stunden: list[tuple[datetime, datetime, date, int, float, float, float]],
) -> None:
    """Phase 3 von `_profil_from_ha` (RF-54): je beobachteter Stunde Verbrauch, WP-Leistung und Temperatur in die Eimer.

    ``Verbrauch_h = max(0, PV_h + Bezug_h − Einspeisung_h)``; WP = Σ |Mittel| der WP-Sensoren; Temperatur-Mittel je
    Stunde für die Tages-Heizgradtage (N-593). Werktag (Mo–Fr) und Wochenende (Sa–So) nach dem Datum des Slots.
    """
    history, wp_eids, temp_eid, temp_je_tag = ctx.history, ctx.wp_eids, ctx.temp_eid, ctx.temp_je_tag
    werktag_sums, wochenende_sums = ctx.werktag_sums, ctx.wochenende_sums
    wp_werktag_sums, wp_wochenende_sums = ctx.wp_werktag_sums, ctx.wp_wochenende_sums
    werktage_set, wochenende_set = ctx.werktage_set, ctx.wochenende_set

    for h_start, h_end, slot_datum, h, pv_kw, bezug_kw, einsp_kw in stunden:
        tag_str = slot_datum.isoformat()
        ist_wochenende = slot_datum.weekday() >= 5

        verbrauch_kw = max(0, pv_kw + bezug_kw - einsp_kw)

        wp_kw = 0.0
        for eid in wp_eids:
            pts = history.get(eid, [])
            h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
            if h_pts:
                wp_kw += abs(sum(h_pts) / len(h_pts)) / 1000

        if temp_eid:
            pts = history.get(temp_eid, [])
            h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
            if h_pts:
                temp_je_tag.setdefault(slot_datum, []).append(sum(h_pts) / len(h_pts))

        if ist_wochenende:
            wochenende_sums[h].append(verbrauch_kw)
            wp_wochenende_sums[h].append(wp_kw)
            wochenende_set.add(tag_str)
        else:
            werktag_sums[h].append(verbrauch_kw)
            wp_werktag_sums[h].append(wp_kw)
            werktage_set.add(tag_str)


def _profil_ergebnis(ctx: _HaProfilKontext) -> Optional[dict]:
    """Phase 4 von `_profil_from_ha` (RF-54): das Profil-Dict über `_build_profil_result` (Quelle ``"ha"``).

    WP-Reihen nur, wenn ein WP-Sensor zugeordnet ist; `referenz_hdd_kd` aus den Tages-Temperaturen (N-593).
    """
    werktag_sums, wochenende_sums = ctx.werktag_sums, ctx.wochenende_sums
    wp_werktag_sums, wp_wochenende_sums = ctx.wp_werktag_sums, ctx.wp_wochenende_sums
    werktage_set, wochenende_set = ctx.werktage_set, ctx.wochenende_set
    wp_eids, temp_je_tag = ctx.wp_eids, ctx.temp_je_tag

    return _build_profil_result(
        werktag_sums, wochenende_sums, werktage_set, wochenende_set, "ha",
        wp_werktag_sums=wp_werktag_sums if wp_eids else None,
        wp_wochenende_sums=wp_wochenende_sums if wp_eids else None,
        referenz_hdd_kd=referenz_heizgradtage(temp_je_tag),
    )


def _rand_stand(
    zeiten: list[datetime], staende: list[float], grenze: datetime
) -> Optional[float]:
    """Zählerstand an einer Stundengrenze — oder ``None``, wenn keiner vorliegt.

    Genommen wird der letzte Stand **bei oder vor** ``grenze``. Zwei
    aufeinanderfolgende Stunden greifen damit auf denselben Randwert zu: an der
    Grenze geht weder Energie verloren noch wird welche doppelt gezählt, die
    Tagessumme bleibt erhalten. Liegt der letzte Stand weiter als
    ``RAND_TOLERANZ`` zurück, wurde an dieser Grenze nicht gemessen.
    """
    i = bisect_right(zeiten, grenze) - 1
    if i < 0 or grenze - zeiten[i] > RAND_TOLERANZ:
        return None
    return staende[i]


def _stunden_zuwaechse(
    reihen: dict[str, tuple[list[datetime], list[float]]],
    h_start: datetime,
    h_end: datetime,
) -> Optional[dict[str, float]]:
    """Zuwachs jedes Zählers über ``[h_start, h_end)`` — oder ``None``.

    ``None`` heißt: mindestens ein Zähler hat an einer der beiden
    Intervallgrenzen keinen Stand — **oder** sein Zählerstand ist zwischen den
    Grenzen zurückgesprungen. Die Stunde ist dann **unvollständig** und liefert
    keine Stichprobe, statt zu niedrig zu zählen (N-45, N-47).

    Bis v4.0.5 wurde stattdessen der Zuwachs zwischen dem ersten und dem letzten
    Snapshot *innerhalb* der Stunde gebildet — das letzte Snapshot-Intervall fiel
    dabei jede Stunde heraus, bei 5-Minuten-Takt rund 8 % zu wenig.

    ⛔ **Ein Zähler-Rücksprung ergibt KEINE 0, sondern keine Aussage (N-47).**
    Bis zum 29.08.2026 stand hier ``max(0.0, v_end - v_start)`` mit dem Kommentar
    „Counter-Reset → als 0 werten". Das machte aus *unbekannt* eine **gemessene
    Null**: Die Stunde lieferte eine vollwertige Stichprobe von 0 kW, die in den
    Slot-Mittelwert einging und das Profil dauerhaft nach unten zog — genau die
    Klasse, gegen die dieses Modul mit N-45/N-46 gebaut wurde (siehe
    Modul-Docstring: „Alle drei Quellen zählen eine unvollständige Stunde nicht
    mit"). Ein ausgelassener Slot ist dagegen behandelt: ``_build_profil_result``
    nimmt ihn nicht auf, und ``live_wetter.py::_berechne_verbrauchsprofil`` setzt
    seine Standard-Grundlast ein (ADR-002/P4).

    ⚠ **Nicht hochrechnen — das ist eine Entscheidung, keine Auslassung.** Der
    naheliegende Nachbar ``mqtt_energy_history_service._compute_deltas`` behandelt
    einen Rücksprung mit ``delta = end_val`` (der neue Stand *ist* der Zuwachs).
    Das ist hier **bewusst nicht** übernommen: Gernots Entscheid vom 28.08.2026
    lautet „ein Zähler mit Reset wird abgelehnt, nicht hochgerechnet" — der
    ausformulierte Kasten steht in ``services/snapshot/reader.py``, die Begründung
    ist Datenqualität und gilt dem Zählertyp, nicht nur der Hochrechnung.
    ⭐ Für ein **Verbrauchsprofil** wiegt das doppelt: Es ist keine Tagesmenge,
    die einmal danebenliegt, sondern ein Mittelwert über viele Tage — eine
    hochgerechnete Stunde verzerrt jede künftige Prognose desselben Slots.

    ⚑ **Die zwei Schwesterstellen bleiben, wie sie sind** (gemessen 29.08.):
    ``live_history_service.py:92`` liest HAs ``sum``-Spalte, die bereits
    reset-bereinigt ist, und ``:131`` bildet den Start über ``min(...)``, behandelt
    den Rücksprung also schon. Beide liefern eine **Tages-kWh**, keine
    Profil-Stichprobe — dort ist 0 eine plausible Antwort, hier nicht.
    """
    zuwaechse: dict[str, float] = {}
    for key, (zeiten, staende) in reihen.items():
        v_start = _rand_stand(zeiten, staende, h_start)
        v_end = _rand_stand(zeiten, staende, h_end)
        if v_start is None or v_end is None:
            return None
        if v_end < v_start:
            return None  # Zähler-Rücksprung ⇒ keine Aussage, keine 0 (N-47)
        zuwaechse[key] = v_end - v_start
    return zuwaechse


async def _profil_from_mqtt(anlage_id: int, db: AsyncSession) -> Optional[dict]:
    """
    Verbrauchsprofil aus MQTT Energy Snapshots (kumulative kWh → stündliche Deltas).

    ⛔ **Liest über die ÜBERGEBENE Sitzung, nicht über `get_session()`** (05.09.2026,
    CI-Rot nach v4.0.40). Bis dahin öffnete diese Funktion — als einzige auf dem
    Anfragepfad — eine eigene Sitzung auf der App-Datenbank. Solange nur die
    Live-Kachel sie rief, fiel das nicht auf. Mit #395 hängt sie im HA-Export der
    Prognose, und dessen Proben laufen gegen die Test-DB der Fixture: die
    App-Datenbank des CI-Runners ist leer (`no such table: mqtt_energy_snapshots`),
    der ganze Prognose-Export fiel darüber in sein `except` und lieferte keinen
    einzigen Sensor. Lokal war es grün, weil `data/eedc.db` die Tabelle hat — ein
    Prüfer, den nur CI kennt.

    Die Snapshots enthalten kumulative Monatswerte (pv_gesamt_kwh, einspeisung_kwh,
    netzbezug_kwh) alle 5 Minuten. Für jede Stunde berechnen wir das Delta und
    daraus den durchschnittlichen Verbrauch in kW (= kWh/h).

    Das Delta über ``[h_start, h_end)`` landet im Backward-Slot, den
    ``_slot_fenster`` dafür nennt — dieselbe Zuordnung wie im DB-Pfad. Gemessen
    wird über die **Intervallgrenzen** (``_stunden_zuwaechse``), nicht über die
    zufällig darin liegenden Snapshots; fehlt ein Randwert, liefert die Stunde
    keine Stichprobe (N-45).
    """
    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot

    now = datetime.now()
    start_tag = now.date() - timedelta(days=TAGE_FENSTER)
    start = _fenster_start(start_tag)

    # Alle Snapshots der letzten 7 Tage laden. Die Toleranz gehört mit ins
    # Fenster: der Randwert der allerersten Stundengrenze liegt davor, sonst
    # fiele diese Stunde ohne Grund als unvollständig heraus.
    result = await db.execute(
        select(
            MqttEnergySnapshot.timestamp,
            MqttEnergySnapshot.energy_key,
            MqttEnergySnapshot.value_kwh,
        ).where(
            MqttEnergySnapshot.anlage_id == anlage_id,
            MqttEnergySnapshot.timestamp >= start - RAND_TOLERANZ,
        ).order_by(MqttEnergySnapshot.timestamp)
    )
    rows = result.all()

    if not rows:
        return None

    # Relevante Keys
    pv_key = "pv_gesamt_kwh"
    einsp_key = "einspeisung_kwh"
    bezug_key = "netzbezug_kwh"

    # Je Zähler eine eigene Zeitreihe. Die Keys treffen nicht zwingend im selben
    # Snapshot-Zeitpunkt ein, und der Randwert wird je Zähler gesucht — eine
    # gemeinsame Zeitachse würde einen Zähler an der Grenze des anderen ablesen.
    # `rows` kommt bereits nach timestamp sortiert (ORDER BY), das braucht
    # `_rand_stand` für die Binärsuche.
    reihen: dict[str, tuple[list[datetime], list[float]]] = {}
    for ts, key, val in rows:
        if key not in (pv_key, einsp_key, bezug_key):
            continue
        zeiten, staende = reihen.setdefault(key, ([], []))
        zeiten.append(ts)
        staende.append(val)

    if not reihen:
        return None

    werktag_sums: dict[int, list[float]] = {h: [] for h in range(24)}
    wochenende_sums: dict[int, list[float]] = {h: [] for h in range(24)}
    werktage_set: set[str] = set()
    wochenende_set: set[str] = set()
    unvollstaendig = 0

    for h_start, h_end, slot_datum, h in _slot_fenster(start_tag):
        if h_end > now:
            break

        zuwaechse = _stunden_zuwaechse(reihen, h_start, h_end)
        if zuwaechse is None:
            unvollstaendig += 1
            continue  # Randwert fehlt ⇒ keine Stichprobe (N-45)

        tag_str = slot_datum.isoformat()
        ist_wochenende = slot_datum.weekday() >= 5

        # Verbrauch in kWh für diese Stunde, ≈ kW (da 1h Intervall)
        verbrauch_kw = max(
            0.0,
            zuwaechse.get(pv_key, 0.0)
            + zuwaechse.get(bezug_key, 0.0)
            - zuwaechse.get(einsp_key, 0.0),
        )

        if ist_wochenende:
            wochenende_sums[h].append(verbrauch_kw)
            wochenende_set.add(tag_str)
        else:
            werktag_sums[h].append(verbrauch_kw)
            werktage_set.add(tag_str)

    if unvollstaendig:
        logger.info(
            "Verbrauchsprofil Anlage %s: %d von %d Stunden ohne Zählerstand an der "
            "Intervallgrenze — ausgelassen statt zu niedrig gezählt.",
            anlage_id, unvollstaendig, TAGE_FENSTER * 24,
        )

    return _build_profil_result(
        werktag_sums, wochenende_sums, werktage_set, wochenende_set, "mqtt"
    )


def _build_profil_result(
    werktag_sums: dict[int, list[float]],
    wochenende_sums: dict[int, list[float]],
    werktage_set: set[str],
    wochenende_set: set[str],
    quelle: str,
    wp_werktag_sums: Optional[dict[int, list[float]]] = None,
    wp_wochenende_sums: Optional[dict[int, list[float]]] = None,
    referenz_hdd_kd: Optional[float] = None,
) -> Optional[dict]:
    """Baut das Profil-Ergebnis aus den gesammelten Stundenwerten.

    ``referenz_hdd_kd`` (N-593, 01.10.2026): die Heizgradtage der Lernwoche als
    Mittel der Tages-Heizgradtage (``core.berechnungen.heizgradtage.
    referenz_heizgradtage``). Bis dahin stand hier ``referenz_temp_c``, das
    Mittel aller Stundentemperaturen — der Nenner der Stundenformel, die N-593
    ersetzt hat.
    """
    tage_wt = len(werktage_set)
    tage_we = len(wochenende_set)

    if tage_wt < 2 and tage_we < 2:
        return None

    def avg(values: list[float]) -> float:
        return round(sum(values) / len(values), 3) if values else 0.0

    # Nur Stunden mit echten Daten aufnehmen (keine 0.0 für fehlende History)
    def build_profil(sums: dict[int, list[float]]) -> dict[int, float]:
        return {h: avg(sums[h]) for h in range(24) if sums[h]}

    profil_wt = build_profil(werktag_sums) if tage_wt >= 2 else None
    profil_we = build_profil(wochenende_sums) if tage_we >= 2 else None

    # N-48: Die Freigabe oben zaehlt TAGE, und ein Tag entsteht bereits aus einer
    # EINZIGEN gemessenen Stunde — `werktage_set.add(tag_str)` laeuft je Slot.
    # Zwei solcher Tage geben ein Profil frei, dessen uebrige Slots
    # `live_wetter.py::_berechne_verbrauchsprofil` mit der BDEW-Standard-Grundlast
    # fuellt. Das ist der VORGESEHENE Rueckfall (ADR-002/P4) und bleibt so: eine
    # schaerfere Schwelle naehme Anlagen ihr individuelles Profil weg, und
    # Teilabdeckung wird nicht unterdrueckt, nur der Total-Fall.
    # Was fehlte, war die AUSKUNFT darueber — ohne sie liest sich „2 Tage" im
    # Tooltip wie die Guete des Profils. `build_profil` nimmt genau die Stunden
    # mit Stichprobe auf, seine Laenge IST damit die gemessene Abdeckung.
    result: dict = {
        "werktag": profil_wt,
        "wochenende": profil_we,
        "tage_werktag": tage_wt,
        "tage_wochenende": tage_we,
        "slots_werktag": len(profil_wt) if profil_wt is not None else None,
        "slots_wochenende": len(profil_we) if profil_we is not None else None,
        "quelle": quelle,
    }

    if wp_werktag_sums is not None:
        result["wp_werktag"] = build_profil(wp_werktag_sums) if tage_wt >= 2 else None
        result["wp_wochenende"] = build_profil(wp_wochenende_sums) if tage_we >= 2 else None

    if referenz_hdd_kd is not None:
        result["referenz_hdd_kd"] = referenz_hdd_kd

    return result
