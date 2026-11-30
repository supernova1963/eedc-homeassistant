"""
Tagesverlauf-Service — stündlich aggregierte Leistungsdaten für Butterfly-Chart.

Ausgelagert aus live_power_service.py (Schritt 5 des Refactorings).
"""

import logging
import operator
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from typing import Callable, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.utils.investition_filter import aktiv_am_tag, aktiv_jetzt
from backend.core.berechnungen.erzeuger_traeger import kuerze_bkw_in_werte_map
from backend.services.live_sensor_config import (
    ERZEUGER_TYPEN,
    LEISTUNGS_FELDER,
    SKIP_TYPEN,
    TV_SERIE_CONFIG,
    UNIT_TO_W,
    baue_investitions_serien,
    emob_auto_verdraengt,
    extract_live_config,
    inv_ids_mit_serie,
    uebersprungene_investitionen,
    verdraengte_autos,
)
from backend.core.field_definitions import (
    SONSTIGES_KATEGORIE_UNGEPFLEGT,
    ist_zaehler_kategorie,
)
from backend.services.live_history_service import (
    _feld_eid,
    _verbraucher_zaehler,
    get_history_normalized,
    apply_invert_to_history,
)

logger = logging.getLogger(__name__)


#: Wie eine **Funktions-Serie** einer Wärmepumpe heißt und aussieht — Label-Zusatz
#: und Rollenfarbe je Suffix aus ``baue_investitions_serien``.
#:
#: ⭐ **Eine Tabelle für beide Pfade** (N-439, 13.09.2026). Bis dahin standen der
#: Label-Zusatz (``_SUFFIX_LABEL``) und die Warmwasser-Farbe im HA-Pfad und noch
#: einmal ausgeschrieben im MQTT-Pfad — zwei Wahrheiten für dieselbe Frage. Mit
#: der dritten Betriebsart wären es sechs Stellen geworden.
#:
#: ``None`` als Farbe heißt „die Typfarbe der Wärmepumpe" (rot, ``TV_SERIE_CONFIG``)
#: — das ist zugleich ``ROLLEN_BG.heizung``, die Rollenfarbe des Heizens.
#: Die beiden anderen Werte sind die Rollenfarben aus dem Frontend-Farb-SoT
#: (``lib/colors.ts``): ``CHART_COLORS.wpWarmwasser`` blau und
#: ``CHART_COLORS.modusKuehlen`` sky-500 (= ``ROLLEN_BG.kuehlung``, seit
#: Bauschnitt 6b). Damit tragen die drei Flächen genau die drei Rollenfarben,
#: die die Wärme/Klima-Balken schon benutzen (Regel 0a).
#:
#: ⛔ **Nicht ``kaelteGemessen`` (teal)** — das ist die Kälte-**Menge** (N-437),
#: nicht der Kühl-**Strom**. Wächter: ``tests/test_live_tagesverlauf_farben_kanon.py``.
WP_SPLIT_ANZEIGE: dict[str, tuple[str, Optional[str]]] = {
    "heizen": (" Heizen", None),
    # WP-Warmwasser: blau (= CHART_COLORS.wpWarmwasser; Gernot 2026-06-25 nach detLAN „Wasser=blau")
    "warmwasser": (" Warmwasser", "#3b82f6"),
    # WP-Kühlen: sky-500 (= CHART_COLORS.modusKuehlen = ROLLEN_BG.kuehlung)
    "kuehlen": (" Kühlen", "#0ea5e9"),
}


def _resolve_counter_eid(
    typ: str, suffix: Optional[str], felder: dict,
    parameter: Optional[dict] = None,
) -> Optional[str]:
    """kWh-Zähler-Entity einer Investitions-Serie — deckungsgleich mit der
    Bevorzugung in ``get_tages_kwh`` (Kacheln).

    PV/BKW → ``pv_erzeugung_kwh``; WP → ``stromverbrauch_kwh``; Wallbox →
    ``ladung_kwh`` (via ``_MONATSABSCHLUSS_KWH``). WP-Split-Serien (``suffix``
    Heizen/Warmwasser) haben keinen eigenen kWh-Zähler → None (Mean-Pfad).
    Speicher ist bidirektional → bewusst kein Zähler-Pfad (None → Mean, mit
    erhaltenem Vorzeichen).

    **Neu für *Sonstiges* (N-261, Melder rapahl).** Ein Gerät unter *Sonstiges*
    fiel hier durch alle Zweige und landete im Mean-Pfad — die Stunden-Energie
    kam also aus dem **Stundenmittel der Leistung**, auch wenn ein kWh-Zähler
    gemappt war. Bei einem Heizstab mit kurzen 6-kW-Impulsen überschätzt das
    grob: gemeldet **5,59 kWh** gegen **3,0 kWh** am Energiemesser. Die
    Feldreihenfolge kommt aus dem Registry-SoT (``sonstiges_feld_reihenfolge``),
    nicht aus einer vierten handgepflegten Liste — genau daran hing N-259.

    ⚠ **Der Zähler ersetzt nur die ENERGIE, nicht die Kurvenform** — die kommt
    weiter aus dem Leistungssensor (``kurven_leistung_mit_live_fallback``). Wer
    nur den Zähler gemappt hat, bekommt hier nichts Neues; wer nur die Leistung
    hat, bleibt im Mean-Pfad.

    ⭐ **Deckungsgleich per Konstruktion** (N-688, 11.10.2026): WP, Wallbox und
    Sonstiges wählen ihr Zählerfeld in ``live_history_service._verbraucher_zaehler``
    — dieselbe Funktion, die ``get_tages_kwh`` für die Kachel ruft. Bis dahin stand
    der Sonstiges-Zweig nur hier, und der Satz oben war für Sonstiges falsch.
    """
    if typ in ERZEUGER_TYPEN:
        return _feld_eid(felder.get("pv_erzeugung_kwh", {}))
    if suffix is None:
        zaehler = _verbraucher_zaehler(typ, felder, (parameter or {}).get("kategorie"))
        if zaehler is not None:
            return _feld_eid(felder.get(zaehler[0], {}))
    return None


def _baue_short_term_overlays(
    anlage: Anlage,
    serien_core: list,
    serie_entities: dict[str, list[str]],
    investitionen: dict,
    pv_gesamt_eid: Optional[str],
    netz_bezug_eid: Optional[str],
    netz_einspeisung_eid: Optional[str],
    netz_kombi_eid: Optional[str],
    start: datetime,
    end: datetime,
    history: dict[str, list],
) -> tuple[dict[str, list], dict[str, list]]:
    """Baut die `statistics_short_term`-Overlays für die Add-on-Kurve.

    Pro Serie wird der Punkt-Strom unter ihrer **Power-Entity** (dem Schlüssel,
    den die Slot-Schleife liest) ersetzt durch:
      - **counter_overlay** (kWh-Zähler vorhanden): 5-Min-`sum`-Deltas → positive
        Leistung. Vorzeichenlos (Richtung kommt aus ``seite``/Netz-Logik) →
        wird NACH ``apply_invert`` eingespielt.
      - **mean_overlay** (nur Power-Sensor): `short_term.mean` → W. Gleiche
        Roh-Sensor-Semantik wie die History → wird VOR ``apply_invert``
        eingespielt (Invert gilt, Vorzeichen bleibt erhalten — wichtig für
        Speicher/Netz-Kombi).

    Liefert eine Serie keine short_term-Daten, fehlt ihre Power-Entity in beiden
    Overlays → die rohe History bleibt stehen (daten-getriebener Fallback, kein
    Feature-Flag).
    """
    from backend.services.ha_statistics_service import get_ha_statistics_service
    from backend.core.berechnungen.live_tagesverlauf_5min import (
        kurven_leistung_mit_live_fallback,
        means_zu_leistung,
    )

    stats = get_ha_statistics_service()
    if not stats.is_available:
        return {}, {}

    mapping = anlage.sensor_mapping or {}
    mapping_inv = mapping.get("investitionen", {})
    basis_map = mapping.get("basis", {})

    counter_src: dict[str, str] = {}  # power_eid → kWh-Zähler-eid
    mean_src: dict[str, str] = {}     # power_eid → power_eid (self)

    for spec in serien_core:
        eids = serie_entities.get(spec.key, [])
        if not eids:
            continue
        power_eid = eids[0]
        inv = investitionen.get(spec.inv_id)
        if inv is None:
            continue
        felder = (mapping_inv.get(spec.inv_id, {}) or {}).get("felder", {}) or {}
        counter_eid = _resolve_counter_eid(inv.typ, spec.suffix, felder, inv.parameter)
        if counter_eid:
            counter_src[power_eid] = counter_eid
        else:
            mean_src.setdefault(power_eid, power_eid)

    # PV-Gesamt (Basis-Fallback, kein kWh-Zähler) → Mean.
    if pv_gesamt_eid:
        mean_src.setdefault(pv_gesamt_eid, pv_gesamt_eid)

    # Netz: getrennte kWh-Zähler bevorzugen (deckungsgleich mit get_tages_kwh),
    # sonst Mean des Power-Sensors. Kombi-Sensor ist bidirektional → Mean — auch
    # wenn Netz-Zähler zugeordnet sind: die Kurve ist Leistung, keine Menge. Die
    # Tagesmenge der Kacheln liefern dann trotzdem die Zähler (N-687, get_tages_kwh).
    if netz_bezug_eid:
        c = _feld_eid(basis_map.get("netzbezug", {}))
        if c:
            counter_src[netz_bezug_eid] = c
        else:
            mean_src.setdefault(netz_bezug_eid, netz_bezug_eid)
    if netz_einspeisung_eid:
        c = _feld_eid(basis_map.get("einspeisung", {}))
        if c:
            counter_src[netz_einspeisung_eid] = c
        else:
            mean_src.setdefault(netz_einspeisung_eid, netz_einspeisung_eid)
    if netz_kombi_eid:
        mean_src.setdefault(netz_kombi_eid, netz_kombi_eid)

    query_ids = list(set(list(counter_src.values()) + list(mean_src.values())))
    if not query_ids:
        return {}, {}

    try:
        st = stats.get_short_term_5min_for_day(query_ids, start.date(), bis=end)
    except Exception as e:  # pragma: no cover — defensiv, Fallback = rohe History
        logger.debug("short_term-Overlay übersprungen: %s", e)
        return {}, {}

    counter_overlay: dict[str, list] = {}
    grob_log: dict[str, int] = {}  # power_eid → Anzahl grober Stunden (Diagnose)
    for power_eid, counter_eid in counter_src.items():
        data = st.get(counter_eid)
        if not data or not data.get("has_sum"):
            continue
        # Live-Form derselben Serie (rohe Power-History, noch nicht invertiert —
        # der Helfer nutzt nur den Betrag) für den Grober-Zähler-Fallback.
        pts, grobe_stunden = kurven_leistung_mit_live_fallback(
            data["counter_deltas"], history.get(power_eid),
        )
        if pts:
            counter_overlay[power_eid] = pts
        if grobe_stunden:
            grob_log[power_eid] = len(grobe_stunden)

    if grob_log:
        logger.info(
            "Tagesverlauf: grober Energie-Zähler erkannt (Takt > 5 min) — "
            "Kurvenform stundenweise aus Live-Sensor, Energie aus Zähler: %s",
            ", ".join(f"{eid}={n}h" for eid, n in grob_log.items()),
        )

    mean_overlay: dict[str, list] = {}
    for power_eid in mean_src:
        data = st.get(power_eid)
        if not data:
            continue
        faktor_w = UNIT_TO_W.get(data.get("unit") or "", 1.0)
        pts = means_zu_leistung(data["means"], faktor_w)
        if pts:
            mean_overlay[power_eid] = pts

    return mean_overlay, counter_overlay


def _investitionen_des_tages(tage_zurueck: int, tag: date):
    """SQL-Filter der Investitionen für den betrachteten Tag — N-565 (26.09.2026).

    Ein vergangener Tag (``tage_zurueck > 0``) nimmt die Investitionen, die **an diesem
    Tag** in Betrieb waren (`aktiv_am_tag`: Anschaffung bis zum Tag, Stilllegung nicht
    davor). Bis hierher stand dort `aktiv_jetzt()` — eine Wallbox, die zwischen dem Tag
    und heute stillgelegt wurde, fehlte ganz: sie verdrängte das Auto nicht (Regel 6 des
    Heimlade-Konzepts, `baue_investitions_serien(tag=…)`) und stand in keiner Serie des
    Tages, obwohl sie an ihm lud. Dieselbe Frage „in Betrieb am Tag" stellt der
    LTS-Pfad seit dem Lücken-Bau (Schnitt 10b, `lts_tagesverlauf.py`).

    **Heute bleibt `aktiv_jetzt()`** — bewusst, nicht aus Versehen: die Live-Sicht fragt
    „was ist jetzt da", und die beiden Filter unterscheiden sich gerade an heute (eine
    Anschaffung in der Zukunft zählt live mit, eine Stilllegung heute nicht). Der Tausch
    hätte jede Serie des Live-Pfads berührt; der Fund betrifft nur vergangene Tage.
    """
    if tage_zurueck > 0:
        return aktiv_am_tag(tag)
    return aktiv_jetzt()


@dataclass(frozen=True)
class _Netz:
    """Die Netz-Seite eines Tagesverlaufs: welche Netz-Serien es gibt und woraus
    der Slot sie liest — von beiden Pfaden gefüllt, im Slot einmal gerechnet.

    HA und MQTT beantworten „welcher Netzsensor?" verschieden (HA: Zuordnung,
    MQTT: Snapshot-Keys). ``kombi`` ist nur gesetzt, wenn der Kombi-Sensor
    allein steht; sonst liest der Slot ``bezug`` und ``einspeisung`` — ein
    Schlüssel ohne History liefert keinen Punkt.
    """

    kombi: Optional[str]
    bezug: Optional[str]
    einspeisung: Optional[str]
    has_netzbezug: bool
    has_einspeisung: bool


@dataclass(frozen=True)
class _SlotQuellen:
    """Alles, was die 10-Minuten-Schleife liest — beide Pfade füllen es.

    Zwei gemessene Unterschiede der Pfade (RF-11) stehen hier als Feld, nicht
    als Weiche im Kern — sie bleiben verschieden:

    * ``ende_erreicht``: der HA-Pfad rastert bis **einschließlich** ``end``
      (``operator.gt`` — ein Slot, der genau auf ``end`` beginnt, läuft noch
      mit), der MQTT-Pfad bis **ausschließlich** (``operator.ge``).
    * ``preis_fortschreiben``: nur der HA-Pfad trägt den letzten Sensor-Preis
      in einen Slot ohne eigenen Punkt fort (#267); der MQTT-Pfad nimmt dort
      den Börsenpreis.
    """

    serien: list[dict]
    serie_keys: dict[str, list[str]]
    history: dict[str, list]
    netz: _Netz
    bkw_erzeuger: list
    preis_key: Optional[str]
    preis_fortschreiben: bool
    boersenpreis: dict[int, float]
    ende_erreicht: Callable[[datetime, datetime], bool]


# ── Gemeinsamer Kern beider Pfade ────────────────────────────────────────────


def _tagesfenster(
    now: datetime, tage_zurueck: int, mit_vortagsrand: bool,
) -> tuple[datetime, datetime, datetime]:
    """``(start, end, abruf_start)`` des betrachteten Tages — beide Pfade gleich.

    ``tage_zurueck <= 0`` (auch negativ) ist „heute bis jetzt".
    """
    if tage_zurueck > 0:
        tag = now - timedelta(days=tage_zurueck)
        start = tag.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
    else:
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now

    # Abruf-Fenster ≠ Tagesfenster: für den Backward-Slot 0 braucht der
    # Aggregator die letzte Stunde des VORTAGS. Statt eines zweiten vollen
    # Tagesabrufs (der Scheduler-Job „Energie-Profil Heute" läuft alle 15
    # Minuten — das wäre 96× ein Extra-Tag pro Anlage und Tag) wird das
    # bestehende Fenster um eine Stunde nach hinten aufgemacht. `start` bleibt
    # die Tagesgrenze und entscheidet weiter, was „heute" ist.
    abruf_start = start - timedelta(hours=1) if mit_vortagsrand else start
    return start, end, abruf_start


async def _lade_investitionen(
    anlage: Anlage, db: AsyncSession, tage_zurueck: int, start: datetime,
) -> dict:
    """``{inv_id: Investition}`` des betrachteten Tages (N-565) — beide Pfade."""
    inv_result = await db.execute(
        select(Investition).where(
            Investition.anlage_id == anlage.id,
            _investitionen_des_tages(tage_zurueck, start.date()),
        )
    )
    return {str(inv.id): inv for inv in inv_result.scalars().all()}


def _pv_gesamt_serie(anlage: Anlage) -> dict:
    """Die Serie „PV Gesamt" (Basis-Fallback) — dieselbe Form in beiden Pfaden."""
    gesamt_kwp = anlage.leistung_kwp or 0
    return {
        "key": "pv_gesamt",
        "label": f"PV Gesamt{f' {gesamt_kwp} kWp' if gesamt_kwp else ''}",
        "kategorie": "pv",
        "farbe": "#f59e0b",
        "seite": "quelle",
        "bidirektional": False,
    }


def _netz_serien(serien: list[dict], netz: _Netz) -> None:
    """Netzbezug und Einspeisung als getrennte Serien — beide Pfade."""
    if netz.has_netzbezug:
        serien.append({
            "key": "netzbezug",
            "label": "Netzbezug",
            "kategorie": "netz",
            "farbe": "#b91c1c",
            "seite": "quelle",
            "bidirektional": False,
        })
    if netz.has_einspeisung:
        serien.append({
            "key": "einspeisung",
            "label": "Einspeisung",
            "kategorie": "netz",
            "farbe": "#10b981",
            "seite": "senke",
            "bidirektional": False,
        })


def _serien_slot(
    q: _SlotQuellen, h_start: datetime, h_end: datetime,
    werte: dict[str, float], raw_values: dict[str, float],
) -> None:
    """Investitions- und PV-Gesamt-Serien eines Slots (Netz separat)."""
    # Investitions-Serien
    for serie in q.serien:
        skey = serie["key"]
        if skey in ("netzbezug", "einspeisung"):
            continue  # Netz separat behandeln

        entity_ids = q.serie_keys.get(skey, [])
        serie_sum = 0.0
        has_data = False

        max_w = serie.get("max_w")
        for entity_id in entity_ids:
            points = q.history.get(entity_id, [])
            h_points = [p[1] for p in points if h_start <= p[0] < h_end]
            if max_w is not None:
                h_points = [v for v in h_points if abs(v) <= max_w]
            if h_points:
                avg_w = sum(h_points) / len(h_points)
                serie_sum += avg_w / 1000  # W → kW
                has_data = True

        if has_data:
            if serie["bidirektional"]:
                raw_val = -serie_sum
            elif serie["seite"] == "senke":
                raw_val = -abs(serie_sum)
            else:
                raw_val = abs(serie_sum)
            raw_values[skey] = raw_val
            werte[skey] = round(raw_val, 2)


def _netz_kw(q: _SlotQuellen, h_start: datetime, h_end: datetime) -> tuple[float, float]:
    """``(bezug_kw, einsp_kw)`` eines Slots aus dem Kombi- oder den getrennten Sensoren."""
    netz = q.netz
    bezug_kw = 0.0
    einsp_kw = 0.0

    if netz.kombi:
        pts = q.history.get(netz.kombi, [])
        h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
        if h_pts:
            avg_w = sum(h_pts) / len(h_pts)
            if avg_w >= 0:
                bezug_kw = avg_w / 1000
            else:
                einsp_kw = abs(avg_w) / 1000
    else:
        if netz.bezug:
            pts = q.history.get(netz.bezug, [])
            h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
            if h_pts:
                bezug_kw = sum(h_pts) / len(h_pts) / 1000

        if netz.einspeisung:
            pts = q.history.get(netz.einspeisung, [])
            h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
            if h_pts:
                einsp_kw = sum(h_pts) / len(h_pts) / 1000
    return bezug_kw, einsp_kw


def _netz_slot(
    q: _SlotQuellen, h_start: datetime, h_end: datetime,
    werte: dict[str, float], raw_values: dict[str, float],
) -> None:
    """Netzbezug und Einspeisung eines Slots in ``werte``/``raw_values``."""
    # Netz: Bezug (positiv/Quelle) und Einspeisung (negativ/Senke)
    netz = q.netz
    if netz.has_netzbezug or netz.has_einspeisung:
        bezug_kw, einsp_kw = _netz_kw(q, h_start, h_end)

        if netz.has_netzbezug and bezug_kw > 0.001:
            raw_values["netzbezug"] = bezug_kw
            werte["netzbezug"] = round(bezug_kw, 2)
        if netz.has_einspeisung and einsp_kw > 0.001:
            raw_values["einspeisung"] = -einsp_kw
            werte["einspeisung"] = round(-einsp_kw, 2)


def _bkw_kuerzung_slot(
    q: _SlotQuellen, werte: dict[str, float], raw_values: dict[str, float],
) -> dict[str, float]:
    """BKW-Abtretung (N-536) je Slot — gibt die gekürzten Rohwerte zurück."""
    # N-536: Ein Balkonkraftwerk mit `pv-module`-Kindern trägt nur noch
    # den Rest — vor der Haushalts-Bilanz UND in der Kurve, sonst zeigte
    # das Chart eine Serie, die die Bilanz nicht mehr kennt. Der Rest bleibt
    # unverteilt (kWp-Gewichtung ist eine Tages-Aussage); bei Rest 0
    # verschwindet die Serie, weil ihre Energie in den Modul-Serien steht.
    if q.bkw_erzeuger:
        gekuerzt = kuerze_bkw_in_werte_map(raw_values, q.bkw_erzeuger)
        for weg in set(raw_values) - set(gekuerzt):
            werte.pop(weg, None)
        for skey_neu, wert_neu in gekuerzt.items():
            if raw_values.get(skey_neu) != wert_neu:
                werte[skey_neu] = round(wert_neu, 2)
        raw_values = gekuerzt
    return raw_values


def _haushalt_slot(werte: dict[str, float], raw_values: dict[str, float]) -> None:
    """Restverbrauch eines Slots aus den ungerundeten Rohwerten."""
    # Haushalt aus ungerundeten Rohwerten berechnen
    quellen_sum = sum(v for v in raw_values.values() if v > 0)
    senken_sum = sum(v for v in raw_values.values() if v < 0)
    haushalt = quellen_sum + senken_sum
    if quellen_sum > 0 and haushalt > 0:
        werte["haushalt"] = round(-haushalt, 2)


def _strompreis_slot(
    q: _SlotQuellen, werte: dict[str, float], h_start: datetime, h_end: datetime,
) -> None:
    """Strompreis eines Slots: Sensor im Slot, (nur HA) fortgeschrieben, sonst Börse."""
    # Strompreis (optional, wird NICHT in Haushalt-Berechnung einbezogen).
    # Tibber/aWATTar/EPEX-Sensoren sind Step-Funktionen — der Preis steht
    # für 15- bzw. 60-Min-Intervalle fest und ändert sich nur an den
    # Block-Grenzen. HA-History speichert nur State-Changes, daher hat
    # mancher 10-Min-Slot keinen Punkt INNERHALB des Slots, obwohl der
    # gültige Preis bekannt ist. #267 rilmor-mhrs: vorher fiel jeder
    # 10-Min-Slot ohne Tibber-Update auf EPEX-Börsenpreis zurück → das
    # erzeugte Sprünge zwischen Endkunden-Preis (~35 ct) und Spotmarkt-
    # Preis (~10 ct). Korrekt: letzten Sensor-Wert vor Slot-Ende als
    # Carry-Forward nehmen (Step-Funktion).
    sensor_hat_wert = False
    if q.preis_key:
        pts = q.history.get(q.preis_key, [])
        # Innerhalb des Slots: bevorzugt mitteln (deckt seltenen Fall ab,
        # dass mehrere Step-Wechsel im selben 10-Min-Slot liegen).
        h_pts = [p[1] for p in pts if h_start <= p[0] < h_end]
        if h_pts:
            werte["strompreis"] = round(sum(h_pts) / len(h_pts), 2)
            sensor_hat_wert = True
        elif q.preis_fortschreiben:
            # Carry-Forward: letzter Punkt vor Slot-Ende, falls vorhanden.
            vorherige = [p[1] for p in pts if p[0] < h_end]
            if vorherige:
                werte["strompreis"] = round(vorherige[-1], 2)
                sensor_hat_wert = True
    if not sensor_hat_wert and q.boersenpreis:
        bp = q.boersenpreis.get(h_start.hour)
        if bp is not None:
            werte["strompreis"] = bp


def _slot_werte(q: _SlotQuellen, h_start: datetime, h_end: datetime) -> dict[str, float]:
    """Die ``werte`` eines 10-Minuten-Slots — Reihenfolge der Schlüssel wie bisher."""
    werte: dict[str, float] = {}
    raw_values: dict[str, float] = {}  # Ungerundet für Haushalt-Berechnung
    _serien_slot(q, h_start, h_end, werte, raw_values)
    _netz_slot(q, h_start, h_end, werte, raw_values)
    raw_values = _bkw_kuerzung_slot(q, werte, raw_values)
    _haushalt_slot(werte, raw_values)
    _strompreis_slot(q, werte, h_start, h_end)
    return werte


def _raster(
    q: _SlotQuellen, start: datetime, end: datetime, mit_vortagsrand: bool,
) -> tuple[list[dict], list[dict]]:
    """``(punkte, vortagsrand)`` im 10-Minuten-Raster des Tages."""
    # 10-Minuten-Mittelwerte berechnen. Bei `mit_vortagsrand` laufen die sechs
    # Intervalle VOR Mitternacht mit (m = -6 … -1); sie landen unten in einer
    # eigenen Liste, nicht in `punkte`.
    punkte: list[dict] = []
    vortagsrand: list[dict] = []
    for m in range(-6 if mit_vortagsrand else 0, 144):
        h_start = start + timedelta(minutes=m * 10)
        h_end = h_start + timedelta(minutes=10)
        if q.ende_erreicht(h_start, end):
            break

        werte = _slot_werte(q, h_start, h_end)
        ziel = vortagsrand if h_start < start else punkte
        ziel.append({"zeit": f"{h_start.hour:02d}:{h_start.minute:02d}", "werte": werte})
    return punkte, vortagsrand


def _ergaenze_haushalt_und_preis(
    serien: list[dict], punkte: list[dict], preis_vom_sensor,
) -> None:
    """Haushalt- und Strompreis-Serie, wenn ein Punkt sie trägt — beide Pfade."""
    # Haushalt-Serie hinzufügen wenn Daten vorhanden
    if any("haushalt" in p["werte"] for p in punkte):
        serien.append({
            "key": "haushalt",
            "label": "Restverbrauch",  # N-603 (03.10.2026): Label, der Schlüssel bleibt
            "kategorie": "haushalt",
            "farbe": "#64748b",
            "seite": "senke",
            "bidirektional": False,
        })

    # Strompreis-Serie hinzufügen wenn Daten vorhanden
    if any("strompreis" in p["werte"] for p in punkte):
        label = "Strompreis" if preis_vom_sensor else "Börsenpreis (EPEX)"
        serien.append({
            "key": "strompreis",
            "label": label,
            "kategorie": "preis",
            "farbe": "#f472b6",
            "seite": "overlay",
            "bidirektional": False,
            "einheit": "ct/kWh",
        })


# ── HA-Pfad ──────────────────────────────────────────────────────────────────


def _ha_serien(
    inv_live_map: dict, investitionen: dict, start: datetime,
    mqtt_geraete: Optional["_MqttGeraete"] = None,
) -> tuple[list, dict[str, list[str]], list[dict], list]:
    """Investitions-Serien des HA-Pfads: ``(serien_core, serie_entities, serien, uebersprungen)``.

    ``mqtt_geraete`` (S4, Mischform): Geräte ohne HA-Leistungs-Entität mit MQTT-Leistung — sie zählen für
    ``uebersprungen`` als gezeichnet bzw. als Gerät mit Leistungsquelle (dieselbe geteilte Bedingung, ein Aufruf).
    """
    mqtt = mqtt_geraete or _MqttGeraete(eingerichtet=False)
    # Serien-Selektion (inkl. Pool-Dedup) über die geteilte Quelle — identisch
    # zum Backfill-Pfad (Issue #318, M1). Chart-Metadaten (label/farbe/max_w)
    # rekonstruieren wir hier aus den Kern-Specs; sie sind Live-spezifisch.
    # N-555 Stufe 2 (Regel 0/8): „Wallbox in Betrieb" am betrachteten Tag, nicht heute.
    serien_core, serie_entities = baue_investitions_serien(
        inv_live_map, investitionen, tag=start.date(), emob_regel=False,    # N11 (Regel 6): die Regel nach dem Abruf
    )

    # Wer NICHT gezeichnet wird, und warum — die geteilte Bedingung (N-447).
    # ⛔ Sie steht bewusst NACH dem Serien-Bau: bis 12.09.2026 lief sie davor und
    # kannte nur `leistung_w`, meldete also genau die Wärmepumpe als „nicht
    # dargestellt", die zwölf Zeilen später in zwei Flächen zerlegt wurde.
    uebersprungen = uebersprungene_investitionen(
        investitionen,
        inv_ids_mit_serie(serien_core) | mqtt.mit_serie,
        lambda inv_id: _hat_ha_leistung(inv_live_map, inv_id) or mqtt.hat_leistung(inv_id),
    )
    serien: list[dict] = []
    for spec in serien_core:
        inv = investitionen[spec.inv_id]
        config = TV_SERIE_CONFIG.get(inv.typ, {})
        if spec.suffix:  # WP-Split: eigene Rollenfarbe je Betriebsart, kein max_w
            label_zusatz, roll_farbe = WP_SPLIT_ANZEIGE.get(spec.suffix, ("", None))
            farbe = roll_farbe or config.get("farbe")
            serien.append({
                "key": spec.key,
                "label": f"{inv.bezeichnung}{label_zusatz}",
                "kategorie": spec.kategorie,
                "farbe": farbe,
                "seite": spec.seite,
                "bidirektional": spec.bidirektional,
            })
        else:
            serien.append({
                "key": spec.key,
                "label": inv.bezeichnung,
                "kategorie": spec.kategorie,
                "farbe": config.get("farbe"),
                "seite": spec.seite,
                "bidirektional": spec.bidirektional,
                "max_w": config.get("max_w"),
            })
    return serien_core, serie_entities, serien, uebersprungen


def _ha_pv_gesamt(
    serien: list[dict], serie_entities: dict[str, list[str]], basis_live: dict, anlage: Anlage,
) -> None:
    """PV-Gesamt-Serie aus ``basis.live``, wenn kein Erzeuger eine eigene hat."""
    # PV Gesamt aus Basis als Fallback (wenn kein individueller PV-Sensor)
    has_individual_pv = any(s["kategorie"] == "pv" for s in serien)
    if not has_individual_pv and basis_live.get("pv_gesamt_w"):
        serien.append(_pv_gesamt_serie(anlage))
        serie_entities["pv_gesamt"] = [basis_live["pv_gesamt_w"]]


def _ha_netz(basis_live: dict) -> _Netz:
    """Netz-Sensoren aus ``basis.live``: Kombi nur ohne getrennte Sensoren."""
    netz_kombi_eid = basis_live.get("netz_kombi_w")
    netz_einspeisung_eid = basis_live.get("einspeisung_w")
    netz_bezug_eid = basis_live.get("netzbezug_w")
    has_netzbezug = False
    has_einspeisung = False

    if netz_kombi_eid and not netz_einspeisung_eid and not netz_bezug_eid:
        # Kombi-Sensor → beide Serien möglich
        has_netzbezug = True
        has_einspeisung = True
    elif netz_einspeisung_eid or netz_bezug_eid:
        netz_kombi_eid = None  # Getrennte Sensoren → kein Kombi
        has_netzbezug = bool(netz_bezug_eid)
        has_einspeisung = bool(netz_einspeisung_eid)
    return _Netz(
        netz_kombi_eid, netz_bezug_eid, netz_einspeisung_eid,
        has_netzbezug, has_einspeisung,
    )


def _strompreis_eid(anlage: Anlage) -> Optional[str]:
    """Entity des Strompreis-Sensors aus ``basis.strompreis`` (oder ``None``)."""
    # Strompreis-Sensor (optional, für EPEX-Overlay)
    strompreis_eid = None
    basis_mapping = (anlage.sensor_mapping or {}).get("basis", {})
    sp = basis_mapping.get("strompreis")
    if isinstance(sp, dict) and sp.get("sensor_id"):
        strompreis_eid = sp["sensor_id"]
    # Börsenpreis-Fallback immer laden: deckt sowohl "kein Sensor" als auch
    # Lücken im Sensor-History (z.B. Tibber hat erst ab 01:50 Werte) ab.
    return strompreis_eid


def _ha_abruf_ids(
    serie_entities: dict[str, list[str]], netz: _Netz, strompreis_eid: Optional[str],
) -> list[str]:
    """Alle Entity-IDs für den History-Abruf (Reihenfolge ohne Bedeutung)."""
    # Alle Entity-IDs für History-Abfrage sammeln
    all_ids = list(set(
        eid for eids in serie_entities.values() for eid in eids
    ))
    if netz.has_netzbezug or netz.has_einspeisung:
        if netz.kombi:
            all_ids.append(netz.kombi)
        if netz.einspeisung:
            all_ids.append(netz.einspeisung)
        if netz.bezug:
            all_ids.append(netz.bezug)
    if strompreis_eid:
        all_ids.append(strompreis_eid)
    return list(set(all_ids))


def _strompreis_in_ct(
    history: dict[str, list], units: dict[str, str], strompreis_eid: Optional[str],
) -> None:
    """Strompreis-History auf ct/kWh (in place)."""
    # Strompreis-Einheit normalisieren → ct/kWh
    if strompreis_eid:
        sp_unit = units.get(strompreis_eid, "")
        if sp_unit in ("EUR/kWh", "€/kWh"):
            pts = history.get(strompreis_eid, [])
            history[strompreis_eid] = [(ts, val * 100) for ts, val in pts]
        elif sp_unit in ("EUR/MWh", "€/MWh"):
            pts = history.get(strompreis_eid, [])
            history[strompreis_eid] = [(ts, val * 0.1) for ts, val in pts]


async def _boersenpreis_ha(anlage: Anlage, start: datetime) -> dict[int, float]:
    """Börsenpreis je Stunde für den HA-Pfad — ein Fehler wird geloggt, nicht geworfen."""
    # Börsenpreis-Fallback: aWATTar API — immer laden, wird pro Slot als
    # Fallback genutzt wenn Sensor-History für den Slot leer ist.
    _boersenpreis_stunden: dict[int, float] = {}
    try:
        from backend.services.strompreis_markt_service import get_strompreis_stunden
        land = getattr(anlage, "standort_land", None)
        _boersenpreis_stunden = await get_strompreis_stunden(land, start.date())
    except Exception as e:
        logger.debug("Börsenpreis-Fallback: %s", e)
    return _boersenpreis_stunden


def _kurven_aus_short_term(
    anlage: Anlage,
    serien_core: list,
    serie_entities: dict[str, list[str]],
    investitionen: dict,
    netz: _Netz,
    abruf_start: datetime,
    end: datetime,
    history: dict[str, list],
    basis_live: dict,
    basis_invert: dict,
    inv_live_map: dict,
    inv_invert_map: dict,
) -> None:
    """short_term-Overlays und Vorzeichen-Invertierung in die History (in place)."""
    # HA-LTS-Konsistenz: Kurve aus statistics_short_term speisen, damit
    # Kurven-Integral und Heute-kWh-Kacheln (safe_get_tages_kwh) aus derselben
    # SoT-Familie kommen (#135-Folge). Pro Serie 5-Min-sum-Deltas des kWh-Zählers
    # bzw. short_term.mean des Power-Sensors; Strompreis bleibt unberührt.
    pv_gesamt_eid = serie_entities["pv_gesamt"][0] if "pv_gesamt" in serie_entities else None
    mean_overlay, counter_overlay = _baue_short_term_overlays(
        anlage, serien_core, serie_entities, investitionen,
        pv_gesamt_eid, netz.bezug, netz.einspeisung, netz.kombi,
        abruf_start, end, history,
    )

    # Mean-Overlay VOR Invert (gleiche Roh-Sensor-Semantik → Invert gilt,
    # Vorzeichen bleibt erhalten — wichtig für Speicher/Netz-Kombi).
    for eid, pts in mean_overlay.items():
        history[eid] = pts

    # Vorzeichen-Invertierung auf History anwenden (#58)
    apply_invert_to_history(
        history, basis_live, basis_invert, inv_live_map, inv_invert_map
    )

    # Counter-Overlay NACH Invert: Zähler-Energie ist vorzeichenlos/positiv,
    # die Richtung kommt aus serie['seite'] bzw. der Netz-Logik — kein Invert.
    for eid, pts in counter_overlay.items():
        history[eid] = pts


# ── Mischform: HA-Pfad mit MQTT-Geräten (Standalone-Gleichstand S4) ──────────


def _hat_ha_leistung(inv_live_map: dict, inv_id: str) -> bool:
    """Trägt die `live`-Zuordnung des Geräts eine HA-Leistungs-Entität? — dieselbe Frage wie ``_ha_serien``."""
    return any((inv_live_map.get(inv_id) or {}).get(f) for f in LEISTUNGS_FELDER)


@dataclass(frozen=True)
class _MqttGeraete:
    """Die Geräte eines HA-Tagesverlaufs, die keine HA-Leistungs-Entität haben und ihre Leistung über MQTT-Inbound
    liefern (Mischform, S4) — Serien, Schlüssel und Punkte in der Form des MQTT-Zweigs.

    ``eingerichtet``: MQTT-Inbound läuft (Dienst initialisiert, ``mqtt.enabled``). Nur dann fragt der HA-Zweig die
    Snapshots — ein HA-Anwender ohne MQTT-Inbound bekommt keine zusätzliche Query und dieselbe Antwort wie vorher.
    ``verfuegbar``: die Snapshot-Keys des Abruf-Fensters (leer ⇒ es bleibt beim HA-Ergebnis, auch ``uebersprungen``).
    ``mit_serie``: die Geräte, für die der MQTT-Baustein eine Serie gebaut hat.
    """

    eingerichtet: bool
    serien: list = field(default_factory=list)
    keys: dict = field(default_factory=dict)
    history: dict = field(default_factory=dict)
    verfuegbar: frozenset = frozenset()
    mit_serie: frozenset = frozenset()

    def hat_leistung(self, inv_id: str) -> bool:
        """Liefert MQTT für das Gerät einen Leistungs-Key? — die MQTT-Hälfte der ``uebersprungen``-Frage (N-447)."""
        return any(f"inv:{inv_id}:{f}" in self.verfuegbar for f in LEISTUNGS_FELDER)


async def _mqtt_geraete_ohne_ha(
    anlage: Anlage, db: AsyncSession, abruf_start: datetime, end: datetime,
    investitionen: dict, inv_live_map: dict, tag: Optional[date] = None,
) -> _MqttGeraete:
    """MQTT-Serien der Geräte ohne HA-Leistungs-Entität (Mischform, S4).

    Ein Gerät mit HA-Leistungs-Entität bleibt beim HA-Zweig, auch wenn sein Verlauf leer ist (sonst zwei Quellen in
    einer Serie); eins ohne bekommt seine Serie aus den 5-Minuten-Snapshots — mit den Bausteinen des MQTT-Zweigs
    (``_mqtt_history``, ``_mqtt_investitions_serien``), damit beide Wege dieselbe Serie bauen. Basis-Felder (Netz,
    PV gesamt, Preis) bleiben beim HA-Zweig. ``tag``: der betrachtete Tag für «Wallbox in Betrieb» (N-779, wie
    ``_ha_serien``).
    """
    from backend.services.mqtt_inbound_service import get_mqtt_inbound_service

    if get_mqtt_inbound_service() is None:
        return _MqttGeraete(eingerichtet=False)
    ohne_ha = {
        inv_id: inv for inv_id, inv in investitionen.items()
        if not _hat_ha_leistung(inv_live_map, inv_id)
        and inv.typ in TV_SERIE_CONFIG and inv.typ not in SKIP_TYPEN
    }
    if not ohne_ha:
        return _MqttGeraete(eingerichtet=True)

    from backend.services.mqtt_live_history_service import get_snapshots_for_range

    history = _mqtt_history(await get_snapshots_for_range(anlage.id, abruf_start, end, db))
    verfuegbar = frozenset(history)
    serien, keys, _ = _mqtt_investitions_serien(ohne_ha, set(verfuegbar), tag)
    benutzt = {k for ks in keys.values() for k in ks}
    return _MqttGeraete(
        eingerichtet=True, serien=serien, keys=keys,
        history={k: history[k] for k in benutzt}, verfuegbar=verfuegbar,
        # Komponenten-Key `inv:<id>:<feld>` ⇒ das Gerät, für das der MQTT-Baustein eine Serie gebaut hat.
        mit_serie=frozenset(k.split(":")[1] for k in benutzt),
    )


def _emob_quelle_ueber_beide_wege(
    serien_core: list, serie_entities: dict[str, list[str]], serien: list[dict], mqtt: _MqttGeraete,
    investitionen: dict, tag: Optional[date],
) -> tuple[list, list[dict], _MqttGeraete]:
    """Die E-Mob-Quellen-Regel über die **vereinigten** Serien der Mischform (N-779, Päckchen U Runde 2).

    Jeder Weg ruft `emob_auto_verdraengt` schon für seine eigenen Serien (`_emob_quelle`, `_mqtt_emob_quelle`) — das
    deckt die reinen Anlagen. In der Mischform kann die Wallbox ihre Leistung über HA liefern und das Auto über MQTT
    (oder umgekehrt); dann sah jeder Weg nur ein Gerät, und die Ladung stand zweimal im Stapel (gemessen 8.11.2026:
    `['wallbox_2', 'eauto_1', …]`, je −7,0 kW). Hier gilt die Regel einmal über beide: steht eine Wallbox in Betrieb mit
    Serie da (gleich auf welchem Weg), fallen die Auto-Serien beider Wege samt Entities bzw. Snapshot-Schlüsseln.
    Ohne Verdrängung bleibt alles unverändert (die HA-Antwort bitgleich).

    **N11 (Regel 6):** verdrängt wird nur von einer Wallbox, deren Leistungsreihe am Tag Werte hat. VOR dem HA-Abruf kennt
    die Regel nur die MQTT-Reihen (``mqtt.history``) — eine MQTT-Wallbox mit Werten verdrängt das Auto, bevor seine
    HA-Entität abgefragt wird (N-779); eine HA-Wallbox entscheidet nach dem Abruf (``_emob_quelle_nach_dem_abruf``).
    """
    return _ohne_verdraengte_autos(serien_core, serie_entities, serien, mqtt, investitionen, tag,
                                   _werte_je_geraet(serien_core, serie_entities, mqtt, mqtt.history, tag, ("wallbox",)))


def _emob_quelle_nach_dem_abruf(
    serien_core: list, serie_entities: dict[str, list[str]], serien: list[dict], mqtt: _MqttGeraete,
    investitionen: dict, tag: Optional[date], history: dict,
) -> tuple[list, list[dict], _MqttGeraete]:
    """N11 (Regel 6): dieselbe Regel NACH dem HA-Abruf — die Werte der HA- und MQTT-Reihen der Wallboxen am Tag
    (``history`` vereint beide). N12: dazu die Werte der E-Autos — hat auch das Auto am Tag keine, fällt seine Serie wie
    bisher (keine leere Auto-Serie neben einer Wallbox ohne Werte)."""
    return _ohne_verdraengte_autos(serien_core, serie_entities, serien, mqtt, investitionen, tag,
                                   _werte_je_geraet(serien_core, serie_entities, mqtt, history, tag, ("wallbox", "eauto")))


def _ohne_verdraengte_autos(
    serien_core: list, serie_entities: dict[str, list[str]], serien: list[dict], mqtt: _MqttGeraete,
    investitionen: dict, tag: Optional[date], werte_je_geraet: dict,
) -> tuple[list, list[dict], _MqttGeraete]:
    """Die Auto-Serien beider Wege fallen, die eine Wallbox in Betrieb am Tag verdrängt (``verdraengte_autos``)."""
    def _mqtt_inv(serie: dict) -> str:
        return mqtt.keys[serie["key"]][0].split(":")[1]

    paare = [(s.kategorie, s.inv_id) for s in serien_core] + [(s["kategorie"], _mqtt_inv(s)) for s in mqtt.serien]
    if not any(kategorie == "eauto" for kategorie, _ in paare):
        return serien_core, serien, mqtt
    autos = verdraengte_autos(paare, investitionen, tag, werte_je_geraet)
    weg = ({s.key for s in serien_core if s.kategorie == "eauto" and str(s.inv_id) in autos}
           | {s["key"] for s in mqtt.serien if s["kategorie"] == "eauto" and _mqtt_inv(s) in autos})
    if not weg:
        return serien_core, serien, mqtt
    for key in weg:
        serie_entities.pop(key, None)
    keys = {k: v for k, v in mqtt.keys.items() if k not in weg}
    benutzt = {x for ks in keys.values() for x in ks}
    mqtt = replace(
        mqtt, serien=[s for s in mqtt.serien if s["key"] not in weg], keys=keys,
        history={k: v for k, v in mqtt.history.items() if k in benutzt},
        mit_serie=frozenset(k.split(":")[1] for k in benutzt),
    )
    return [s for s in serien_core if s.key not in weg], [s for s in serien if s["key"] not in weg], mqtt


def _werte_je_geraet(serien_core: list, serie_entities: dict[str, list[str]], mqtt: _MqttGeraete, history: dict,
                     tag: Optional[date], kategorien: tuple[str, ...]) -> dict[str, list]:
    """N11 (Regel 6), N12: je Gerät der ``kategorien`` mit Serie die Werte seiner Leistungsreihe am Tag ``tag`` (lokale Zeit,
    ohne den Vortagsrand) — HA-Entitäten und MQTT-Schlüssel aus ``history`` (``{Schlüssel: [(Zeit, Wert)]}``)."""
    out: dict[str, list] = {}
    quellen = [(s.inv_id, serie_entities.get(s.key) or []) for s in serien_core if s.kategorie in kategorien]
    quellen += [(mqtt.keys[m["key"]][0].split(":")[1], mqtt.keys[m["key"]]) for m in mqtt.serien if m["kategorie"] in kategorien]
    for inv_id, keys in quellen:
        out.setdefault(str(inv_id), []).extend(
            v for k in keys for t, v in (history.get(k) or []) if tag is None or t.date() == tag)
    return out


async def _ohne_ha_leistungs_entitaet(
    anlage: Anlage, db: AsyncSession, tage_zurueck: int, mit_vortagsrand: bool, mqtt_geraete: _MqttGeraete,
) -> dict:
    """Die Zuordnung trägt keine HA-Entität für Leistung, Netz oder Preis (z. B. nur SoC oder Temperaturen aus HA).

    Mit MQTT-Inbound (S4): der MQTT-Zweig — er zeichnet alles, was über MQTT kommt, auch Netz und PV gesamt; ohne
    Snapshots leer. Ohne MQTT-Inbound leer wie bisher, ohne Abfrage.
    """
    if mqtt_geraete.eingerichtet:
        return await _get_tagesverlauf_mqtt(anlage, db, tage_zurueck, mit_vortagsrand=mit_vortagsrand)
    return {"serien": [], "punkte": []}


def _ha_anteil_traegt_leistung(
    punkte: list[dict], vortagsrand: list[dict], serien: list[dict], mqtt_geraete: _MqttGeraete,
) -> bool:
    """Trägt der HA-Anteil der Kurve Leistung? (N-598-Regel für den F-26-Rückfall, S4: ohne die MQTT-Geräte).

    Ohne gemischte Geräte genau ``kurve_traegt_leistung`` der ganzen Kurve. Mit ihnen fallen ihre Schlüssel und
    ``haushalt`` (der Rest kann aus einem MQTT-Erzeuger allein entstehen) aus der Frage; jeder andere Schlüssel eines
    Punkts stammt aus einer HA-Entität.
    """
    from backend.services.energie_profil.aggregator import kurve_traegt_leistung

    if not mqtt_geraete.keys:
        return kurve_traegt_leistung(punkte, vortagsrand, serien)
    fremd = set(mqtt_geraete.keys) | {"haushalt"}

    def nur_ha(liste: list[dict]) -> list[dict]:
        return [{"werte": {k: v for k, v in (p.get("werte") or {}).items() if k not in fremd}} for p in liste]

    return kurve_traegt_leistung(nur_ha(punkte), nur_ha(vortagsrand), serien)


async def get_tagesverlauf(
    anlage: Anlage, db: AsyncSession, tage_zurueck: int = 0,
    *, mit_vortagsrand: bool = False,
) -> dict:
    """
    Holt stündlich aggregierte Leistungsdaten für einen Tag.

    Args:
        tage_zurueck: 0=heute, 1=gestern, etc.
        mit_vortagsrand: zusätzlich die Punkte aus ``[Vortag 23:00, 00:00)``
            holen und sie **getrennt** unter ``"vortagsrand"`` zurückgeben.
            Nur ``aggregate_day`` braucht sie: der Backward-Slot 0 eines Tages
            trägt genau dieses Intervall (SoT ``core/berechnungen/
            slot_konvention.py``). Die Live-Ansicht ruft ohne das Flag und
            bekommt bit-gleich, was sie vorher bekam.

    Returns:
        dict mit "serien" (Beschreibung der Kurven) und "punkte" (Stundenwerte).
        Butterfly-Chart: Quellen positiv, Senken negativ.
        Bidirektionale Serien (Speicher, Netz) wechseln je nach Richtung.
        Bei ``mit_vortagsrand`` zusätzlich "vortagsrand" — dieselbe Punkt-Form,
        aber die Punkte des Vortags.

    ⚠ **Warum der Rand eine eigene Liste ist und nicht in "punkte" steht:**
    Ein Punkt trägt als Label seine Uhrzeit (``"23:00"``), nicht sein Datum.
    Ein Vortags-Punkt ``23:00`` und ein heutiger ``23:00`` wären im selben
    Array nicht mehr unterscheidbar — der Bucketer im Aggregator würde sie
    mitteln. Getrennte Listen machen die Verwechslung unmöglich, statt sie
    per Konvention zu verbieten.
    """
    basis_live, inv_live_map, basis_invert, inv_invert_map = extract_live_config(anlage)

    # ── Welcher Weg? Die ZUORDNUNG entscheidet, nicht die Umgebung (F-26) ──
    #
    # Bis 2026-08-11 stand hier `if not HA_INTEGRATION_AVAILABLE` — also allein
    # `SUPERVISOR_TOKEN`. Wer eedc im Docker betreibt und Home Assistant per
    # **Long-Lived-Token** angebunden hat (`ha_connector`, Datenquellen-V4),
    # landete damit im MQTT-Fallback, obwohl er gar kein MQTT nutzt: der gab
    # `{"serien": [], "punkte": []}` zurück, und `aggregate_day` brach daraufhin
    # mit `return None` ab — **jeden Lauf, jeden Tag, ohne Tageswert**. Sichtbar
    # als „—" in *Cockpit → Tag* mit Quelle „Prognose", während die Live-Ansicht
    # normal lief (die liest ihre Entities seit C2a auch ohne Supervisor,
    # `live_power_service`) und ein von Hand nachgezogener Tag vollständig war
    # (Reparatur/Backfill liest die LTS direkt und kommt hier nie vorbei).
    # Gemeldet von IdleBit (Forum T89667 #142).
    #
    # ⚠ `HAStateService` ist seit dem 05.08. remote-fähig — sein Docstring nennt
    # `live_history_service` sogar namentlich als Leidtragenden. Diese Zeile
    # wurde damals nicht nachgezogen; sie sprang zwei Zeilen früher ab, als der
    # reparierte Dienst überhaupt gerufen wird.
    #
    # `is_available` ist `bool(token)` und deckt **beide** Wege ab: Supervisor
    # im Add-on, Long-Lived-Token im Standalone. Ein reiner MQTT-Betrieb hat
    # keinen Token ⇒ er geht unverändert in den MQTT-Zweig.
    #
    # ⭐ Standalone-Gleichstand S3 (26.10.2026): die Weiche steht VOR der Frage nach der `live`-Zuordnung. Bis dahin
    # kehrte `get_tagesverlauf` bei leerer Zuordnung zuerst um — eine reine MQTT-Inbound-Anlage (Werte nur über die
    # Inbound-Topics, keine HA-Entität) erreichte den MQTT-Zweig nie und hatte keinen Tagesverlauf, obwohl ihre
    # 5-Minuten-Snapshots da waren. Der MQTT-Zweig braucht die Zuordnung nicht (er liest nur `mqtt_live_snapshots`)
    # und liefert selbst leer, wenn keine Snapshots da sind.
    #
    # ⭐ Standalone-Gleichstand S4 (26.10.2026, Mischform): auch MIT HA-Verbindung führt eine leere `live`-Zuordnung
    # (weder Basis noch Gerät) in den MQTT-Zweig. Bis dahin kehrte der Lauf hier leer um — ein HA-Add-on, dessen Geräte
    # ihre Leistung nur über MQTT-Inbound liefern (B8-Stempel `mqtt_inbound_standard`, keine HA-Entität), hatte Live,
    # Mitschrift und Hub-Karte, aber keine Kurve, und `aggregate_day` schrieb Stundenzeilen ohne Gerätewerte. HA wird
    # ohne Zuordnung weiter nicht befragt; ohne Snapshots ist die Antwort leer wie vorher (eine Query).
    from backend.services.ha_state_service import get_ha_state_service

    if not get_ha_state_service().is_available or (not basis_live and not inv_live_map):
        return await _get_tagesverlauf_mqtt(
            anlage, db, tage_zurueck, mit_vortagsrand=mit_vortagsrand,
        )

    now = datetime.now()
    start, end, abruf_start = _tagesfenster(now, tage_zurueck, mit_vortagsrand)

    # Investitionen aus DB laden (brauchen Bezeichnung + Typ + parent_id) — die des
    # betrachteten Tages (N-565), heute unverändert die Live-Menge.
    investitionen = await _lade_investitionen(anlage, db, tage_zurueck, start)
    # N-536: die Menge für die BKW-Abtretung (leer ⇒ nichts zu kürzen).
    _bkw_erzeuger = list(investitionen.values())

    # S4 (Mischform): Geräte ohne HA-Leistungs-Entität mit MQTT-Leistung — ihre Serien stehen hinter denen aus HA und
    # VOR „PV Gesamt", damit ein MQTT-Erzeuger die Basis-Gesamtleistung genauso ersetzt wie ein HA-Erzeuger (eine
    # Regel, keine Doppelzählung).
    mqtt_geraete = await _mqtt_geraete_ohne_ha(
        anlage, db, abruf_start, end, investitionen, inv_live_map, start.date(),
    )
    serien_core, serie_entities, serien, uebersprungen = _ha_serien(
        inv_live_map, investitionen, start, mqtt_geraete,
    )
    # N-779 (Mischform über Kreuz): die E-Mob-Quellen-Regel einmal über HA- und MQTT-Serien zusammen (vor dem Abruf: die
    # MQTT-Reihen; nach dem Abruf unten: auch die HA-Reihen der Wallboxen, N11 Regel 6).
    serien_core, serien, mqtt_geraete = _emob_quelle_ueber_beide_wege(
        serien_core, serie_entities, serien, mqtt_geraete, investitionen, start.date(),
    )
    serien.extend(mqtt_geraete.serien)
    _ha_pv_gesamt(serien, serie_entities, basis_live, anlage)

    # Netz: Netzbezug und Einspeisung als getrennte Serien
    netz = _ha_netz(basis_live)
    _netz_serien(serien, netz)

    strompreis_eid = _strompreis_eid(anlage)
    all_ids = _ha_abruf_ids(serie_entities, netz, strompreis_eid)
    if not all_ids:
        return await _ohne_ha_leistungs_entitaet(
            anlage, db, tage_zurueck, mit_vortagsrand, mqtt_geraete,
        )

    history, units = await get_history_normalized(all_ids, abruf_start, end)
    _strompreis_in_ct(history, units, strompreis_eid)
    _boersenpreis_stunden = await _boersenpreis_ha(anlage, start)
    _kurven_aus_short_term(
        anlage, serien_core, serie_entities, investitionen, netz,
        abruf_start, end, history,
        basis_live, basis_invert, inv_live_map, inv_invert_map,
    )
    # Nach Overlay und Invert: die MQTT-Punkte tragen eigene Schlüssel (`inv:<id>:<feld>`, nie eine Entity-ID) und
    # werden wie im MQTT-Zweig gelesen — ohne short_term-Overlay und ohne Invert.
    history.update(mqtt_geraete.history)
    # N-779 (Mischform über Kreuz) und N11 (Regel 6): die E-Mob-Quellen-Regel einmal über HA- und MQTT-Serien zusammen,
    # NACH dem Abruf — eine Wallbox verdrängt das E-Auto nur, wenn ihre Leistungsreihe an dem Tag Werte hat.
    _ohne_mqtt = [s for s in serien if s["key"] not in {m["key"] for m in mqtt_geraete.serien}]
    serien_core, _ohne_mqtt, mqtt_geraete = _emob_quelle_nach_dem_abruf(
        serien_core, serie_entities, _ohne_mqtt, mqtt_geraete, investitionen, start.date(), history,
    )
    serien = [s for s in serien if s["kategorie"] != "eauto" or s["key"] in {x.key for x in serien_core}
              or s["key"] in {m["key"] for m in mqtt_geraete.serien}]

    punkte, vortagsrand = _raster(
        _SlotQuellen(
            serien=serien, serie_keys={**serie_entities, **mqtt_geraete.keys}, history=history, netz=netz,
            bkw_erzeuger=_bkw_erzeuger, preis_key=strompreis_eid,
            preis_fortschreiben=True, boersenpreis=_boersenpreis_stunden,
            ende_erreicht=operator.gt,
        ),
        start, end, mit_vortagsrand,
    )
    _ergaenze_haushalt_und_preis(serien, punkte, strompreis_eid)

    # Rückfall auf MQTT, wenn der HA-Weg leer bleibt (F-26, Teil 2).
    #
    # Vor der Umstellung oben ging JEDER Standalone-Betrieb in den MQTT-Zweig.
    # Wer HA angebunden hat, dessen `live`-Zuordnungen aber ins Leere zeigen
    # (umbenannte Entity, abgeschalteter Recorder), bekam bisher trotzdem seine
    # MQTT-Kurve — die soll er behalten. Ohne diesen Rückfall wäre die Korrektur
    # für ihn eine Verschlechterung; mit ihm kann niemand schlechter dastehen
    # als vorher. Der MQTT-Zweig liefert selbst leer, wenn keine Snapshots da
    # sind — er kostet dann eine Query und ändert nichts.
    #
    # ⛔ N-598 (03.10.2026): gefragt wird, ob die Kurve LEISTUNG trägt, nicht ob sie Punkte hat. Der HA-Zweig liefert
    # für einen Tag ohne HA-Verlauf trotzdem das volle Raster (144 Punkte + 6 Vortagsrand, nur Börsenpreis-Overlay) —
    # mit `if not punkte` griff der Rückfall deshalb nie. Dieselbe Regel wie `aggregator.kurve_traegt_leistung` (N-596).
    #
    # S4 (Mischform): gefragt wird der HA-ANTEIL — die gemischten MQTT-Geräte zählen nicht mit. Sonst nähme eine
    # Kurve, deren HA-Zuordnung ins Leere zeigt, den Rückfall nicht mehr, sobald ein MQTT-Gerät Leistung trägt, und
    # der Anwender verlöre Netz und PV aus MQTT, die der Rückfall ihm gibt.
    if not _ha_anteil_traegt_leistung(punkte, vortagsrand, serien, mqtt_geraete):
        mqtt = await _get_tagesverlauf_mqtt(
            anlage, db, tage_zurueck, mit_vortagsrand=mit_vortagsrand,
        )
        if mqtt.get("punkte"):
            return mqtt

    return {
        "serien": serien, "punkte": punkte, "uebersprungen": uebersprungen,
        "vortagsrand": vortagsrand,
    }


# ── MQTT-Pfad ────────────────────────────────────────────────────────────────


async def _boersenpreis_mqtt(anlage: Anlage, start: datetime) -> dict[int, float]:
    """Börsenpreis je Stunde für den MQTT-Pfad — ein Fehler bleibt still."""
    # Börsenpreis-Fallback holen — per-Slot-Fallback bei Lücken im MQTT-Sensor
    _mqtt_boersenpreis: dict[int, float] = {}
    try:
        from backend.services.strompreis_markt_service import get_strompreis_stunden
        land = getattr(anlage, "standort_land", None)
        _mqtt_boersenpreis = await get_strompreis_stunden(land, start.date())
    except Exception:
        pass
    return _mqtt_boersenpreis


def _mqtt_history(rows: list) -> dict[str, list[tuple[datetime, float]]]:
    """Snapshot-Zeilen als History je Komponenten-Key."""
    # History aufbauen: {component_key: [(timestamp, value_w)]}
    history: dict[str, list[tuple[datetime, float]]] = {}
    for row in rows:
        history.setdefault(row.component_key, []).append((row.timestamp, row.value_w))
    return history


def _mqtt_wp_split_serien(
    investitionen: dict, available_keys: set[str], serien: list[dict],
    serie_comp_keys: dict[str, list[str]], mit_serie: set[str],
) -> None:
    """Wärmepumpen ohne Gesamtleistung: je Betriebsart eine Serie (N-439)."""
    # WP mit getrennter Strommessung
    for inv_id, inv in investitionen.items():
        if inv.typ != "waermepumpe":
            continue
        config = TV_SERIE_CONFIG.get("waermepumpe")
        if not config:
            continue
        gesamt_key = f"inv:{inv_id}:leistung_w"
        if gesamt_key in available_keys:
            continue  # Gesamtleistung vorhanden → wird unten verarbeitet
        # ⭐ Drei Betriebsarten, eine Schleife (N-439, 13.09.2026): Label und
        # Rollenfarbe kommen aus derselben Tabelle wie im HA-Pfad darüber —
        # die Reihenfolge Heizen → Warmwasser → Kühlen ist die des
        # Serien-Bauers (`baue_investitions_serien`), damit beide Pfade
        # dieselbe Legende in derselben Folge liefern.
        for suffix, feld in (
            ("heizen", "leistung_heizen_w"),
            ("warmwasser", "leistung_warmwasser_w"),
            ("kuehlen", "leistung_kuehlen_w"),
        ):
            comp = f"inv:{inv_id}:{feld}"
            if comp not in available_keys:
                continue
            label_zusatz, roll_farbe = WP_SPLIT_ANZEIGE[suffix]
            serie_key = f"waermepumpe_{inv_id}_{suffix}"
            serien.append({
                "key": serie_key,
                "label": f"{inv.bezeichnung}{label_zusatz}",
                "kategorie": config["kategorie"],
                "farbe": roll_farbe or config["farbe"],
                "seite": config["seite"],
                "bidirektional": config["bidirektional"],
            })
            serie_comp_keys[serie_key] = [comp]
            mit_serie.add(inv_id)


def _mqtt_leistungs_serien(
    investitionen: dict, available_keys: set[str], serien: list[dict],
    serie_comp_keys: dict[str, list[str]], mit_serie: set[str],
) -> None:
    """Je Investition mit ``leistung_w``-Snapshot eine Serie (WP-Split oben)."""
    # Investitions-Serien (alle außer WP die bereits oben verarbeitet wurden)
    for inv_id, inv in investitionen.items():
        typ = inv.typ
        if typ in SKIP_TYPEN or typ not in TV_SERIE_CONFIG:
            continue
        # WP: nur wenn Gesamtleistung vorhanden (getrennte Messung wurde oben behandelt)
        comp_key = f"inv:{inv_id}:leistung_w"
        if comp_key not in available_keys:
            # ⛔ Hier stand bis 12.09.2026 `if typ != "waermepumpe"` — eine
            # pauschale Ausnahme, die eine Wärmepumpe OHNE jede Leistungsquelle
            # wortlos verschwinden ließ (N-447). Wer übersprungen ist,
            # entscheidet jetzt die geteilte Bedingung unten.
            continue

        # E-Auto mit Parent (Wallbox) überspringen
        if typ == "e-auto" and inv.parent_investition_id is not None:
            continue

        config = TV_SERIE_CONFIG[typ]
        seite = config["seite"]
        bidirektional = config["bidirektional"]
        if typ == "sonstiges" and isinstance(inv.parameter, dict):
            kat = inv.parameter.get("kategorie", SONSTIGES_KATEGORIE_UNGEPFLEGT)
            if kat == "erzeuger":
                seite = "quelle"
            elif kat == "speicher":
                bidirektional = True

        serie_key = f"{config['kategorie']}_{inv_id}"
        serien.append({
            "key": serie_key,
            "label": inv.bezeichnung,
            "kategorie": config["kategorie"],
            "farbe": config["farbe"],
            "seite": seite,
            "bidirektional": bidirektional,
            "max_w": config.get("max_w"),
        })
        serie_comp_keys[serie_key] = [comp_key]
        mit_serie.add(inv_id)


def _mqtt_emob_quelle(
    serien: list[dict], serie_comp_keys: dict[str, list[str]], mit_serie: set[str],
    investitionen: dict, tag: Optional[date],
) -> None:
    """Die E-Mob-Quellen-Regel im MQTT-Pfad (N-779): dieselbe Funktion wie im HA-Weg (`emob_auto_verdraengt`) —
    steht eine Wallbox am ``tag`` in Betrieb mit Serie da, fallen die E-Auto-Serien samt Schlüsseln.

    Das verdrängte Auto steht danach nicht unter „Nicht dargestellt" — es hat eine Leistungsquelle, wie im HA-Weg
    (`uebersprungene_investitionen`, N-447).
    """
    # Komponenten-Key `inv:<id>:<feld>` ⇒ das Gerät der Serie (wie `_MqttGeraete.mit_serie`).
    def _inv_id(serie: dict) -> str:
        return serie_comp_keys[serie["key"]][0].split(":")[1]

    if not emob_auto_verdraengt(((s["kategorie"], _inv_id(s)) for s in serien), investitionen, tag):
        return
    for serie in [s for s in serien if s["kategorie"] == "eauto"]:
        mit_serie.discard(_inv_id(serie))
        serie_comp_keys.pop(serie["key"], None)
        serien.remove(serie)


def _mqtt_investitions_serien(
    investitionen: dict, available_keys: set[str], tag: Optional[date] = None,
) -> tuple[list[dict], dict[str, list[str]], list]:
    """Investitions-Serien des MQTT-Pfads: ``(serien, serie_comp_keys, uebersprungen)``.

    ``tag``: der betrachtete Tag für «Wallbox in Betrieb» (N-779; ``None`` ⇒ die Auswahl des Aufrufers gilt, wie
    `baue_investitions_serien`).
    """
    serien: list[dict] = []
    serie_comp_keys: dict[str, list[str]] = {}
    #: Für welche Investition dieser Pfad eine Serie gebaut hat — der Eingang der
    #: geteilten `uebersprungen`-Bedingung unten (N-447). Der HA-Pfad liest ihn
    #: aus `baue_investitions_serien`; hier entstehen die Serien als Dicts,
    #: deshalb wird die Menge beim Bauen mitgeführt statt hinterher geraten.
    mit_serie: set[str] = set()

    _mqtt_wp_split_serien(investitionen, available_keys, serien, serie_comp_keys, mit_serie)
    _mqtt_leistungs_serien(investitionen, available_keys, serien, serie_comp_keys, mit_serie)
    _mqtt_emob_quelle(serien, serie_comp_keys, mit_serie, investitionen, tag)

    # Wer NICHT gezeichnet wird, und warum — dieselbe Bedingung wie im HA-Pfad
    # (N-447). Die Pfade beantworten „hat eine Leistungsquelle?" verschieden
    # (Mapping gegen Snapshot-Keys), die Regel darüber ist eine.
    uebersprungen = uebersprungene_investitionen(
        investitionen,
        mit_serie,
        lambda inv_id: any(
            f"inv:{inv_id}:{f}" in available_keys for f in LEISTUNGS_FELDER
        ),
    )
    return serien, serie_comp_keys, uebersprungen


def _mqtt_pv_gesamt(
    serien: list[dict], serie_comp_keys: dict[str, list[str]],
    available_keys: set[str], anlage: Anlage,
) -> None:
    """PV-Gesamt-Serie aus dem Snapshot-Key, wenn kein Erzeuger eine eigene hat."""
    # PV Gesamt als Fallback (wenn keine individuellen PV-Sensoren)
    has_individual_pv = any(s["kategorie"] == "pv" for s in serien)
    if not has_individual_pv and "basis:pv_gesamt_w" in available_keys:
        serien.append(_pv_gesamt_serie(anlage))
        serie_comp_keys["pv_gesamt"] = ["basis:pv_gesamt_w"]


def _mqtt_netz(available_keys: set[str]) -> _Netz:
    """Netz-Keys aus den Snapshots: Kombi nur, wenn kein getrennter Key da ist."""
    has_netz_kombi = "basis:netz_kombi_w" in available_keys
    has_einsp = "basis:einspeisung_w" in available_keys
    has_bezug = "basis:netzbezug_w" in available_keys
    has_netzbezug = has_netz_kombi or has_bezug
    has_einspeisung = has_netz_kombi or has_einsp
    nur_kombi = has_netz_kombi and not has_einsp and not has_bezug
    return _Netz(
        "basis:netz_kombi_w" if nur_kombi else None,
        "basis:netzbezug_w", "basis:einspeisung_w",
        has_netzbezug, has_einspeisung,
    )


async def _get_tagesverlauf_mqtt(
    anlage: Anlage, db: AsyncSession, tage_zurueck: int = 0,
    *, mit_vortagsrand: bool = False,
) -> dict:
    """
    MQTT-Fallback für Tagesverlauf: liest aus MqttLiveSnapshot statt HA-History.

    Wird aufgerufen, wenn **keine HA-Verbindung** besteht — weder per Supervisor
    noch per Long-Lived-Token (F-26; bis 2026-08-11 hing die Wahl allein am
    Supervisor-Token, was jeden Docker-Betrieb mit Token-Anbindung hierher
    schickte, obwohl er gar kein MQTT nutzt) —, seit dem Standalone-Gleichstand S3
    auch **ohne `live`-Zuordnung** (reine MQTT-Inbound-Anlage), seit S4 auch **mit**
    HA-Verbindung ohne `live`-Zuordnung oder ohne HA-Leistungs-Entität (Mischform:
    HA-Add-on, Geräte nur über MQTT-Inbound). Zusätzlich als **Rückfall**, wenn der
    HA-Anteil des HA-Wegs keine Leistung trägt.
    Erwartet dass mqtt_live_history_service alle 5 Min Snapshots schreibt.

    ``mit_vortagsrand`` verhält sich wie im HA-Zweig — beide Wege müssen den
    Backward-Slot 0 füllen können, sonst hinge die Slot-Konvention davon ab,
    ob eine Anlage HA oder MQTT nutzt.
    """
    from backend.services.mqtt_live_history_service import get_snapshots_for_range

    now = datetime.now()
    # s. `get_tagesverlauf`: Abruf-Fenster ≠ Tagesfenster.
    start, end, abruf_start = _tagesfenster(now, tage_zurueck, mit_vortagsrand)

    _mqtt_boersenpreis = await _boersenpreis_mqtt(anlage, start)

    rows = await get_snapshots_for_range(anlage.id, abruf_start, end, db)
    if not rows:
        return {"serien": [], "punkte": []}

    history = _mqtt_history(rows)
    available_keys = set(history.keys())

    # Investitionen laden — die des betrachteten Tages (N-565, wie der HA-Zweig).
    investitionen = await _lade_investitionen(anlage, db, tage_zurueck, start)
    # N-536: die Menge für die BKW-Abtretung (leer ⇒ nichts zu kürzen).
    _bkw_erzeuger = list(investitionen.values())

    serien, serie_comp_keys, uebersprungen = _mqtt_investitions_serien(
        investitionen, available_keys, start.date(),
    )
    _mqtt_pv_gesamt(serien, serie_comp_keys, available_keys, anlage)

    # Netz: Netzbezug und Einspeisung als getrennte Serien
    netz = _mqtt_netz(available_keys)
    _netz_serien(serien, netz)

    if not serien:
        return {"serien": [], "punkte": []}

    # 10-Minuten-Mittelwerte berechnen (144 Intervalle pro Tag; bei
    # `mit_vortagsrand` zusätzlich die sechs Intervalle vor Mitternacht)
    #
    # Haushalt berechnen
    #
    # Strompreis (optional, MQTT-Key: strompreis_ct oder Börsenpreis-Fallback).
    # Sensor-Wert hat Vorrang, EPEX ist per-Slot-Fallback für Lücken (MQTT
    # kann nach Nacht-Downtime Daten erst ab 01:50 haben).
    punkte, vortagsrand = _raster(
        _SlotQuellen(
            serien=serien, serie_keys=serie_comp_keys, history=history, netz=netz,
            bkw_erzeuger=_bkw_erzeuger, preis_key="basis:strompreis_ct",
            preis_fortschreiben=False, boersenpreis=_mqtt_boersenpreis,
            ende_erreicht=operator.ge,
        ),
        start, end, mit_vortagsrand,
    )

    # Haushalt-Serie ergänzen wenn Daten vorhanden
    # Strompreis-Serie ergänzen wenn Daten vorhanden
    has_mqtt_strompreis = "basis:strompreis_ct" in available_keys
    _ergaenze_haushalt_und_preis(serien, punkte, has_mqtt_strompreis)

    return {
        "serien": serien, "punkte": punkte, "uebersprungen": uebersprungen,
        "vortagsrand": vortagsrand,
    }
