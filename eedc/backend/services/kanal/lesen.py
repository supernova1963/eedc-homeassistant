"""Lese-Schicht der Kanalstatistik — fünf Lesefunktionen, jede mit Abdeckungs-Auskunft (HA-Bauform E3, Bauplan §5;
P-433-3 S3: ``stundenmittel``).

**Stand E3: gebaut und geprüft, von keiner Sicht, Route oder den Monats-Fakten benutzt** (Umhängen ist E4; der
Wächter ``test_kanal_lesen_waechter.py`` hält fest, dass außerhalb ``services/kanal/`` niemand importiert). Die
Wächter-Hilfe aus E2 (``kanalwert``/``delta``) ist hierin aufgegangen.

Vier Funktionen, je als Stapel über mehrere Kanäle in EINEM Aufruf (eine Monatsreihe über viele Kanäle kostet
nicht Kanäle × Abfragen):

* ``zeitraum(_stapel)`` — Δ über ``[von, bis)`` mit ``gedeckt_von``, ``gedeckt_bis``, ``rand_spanne``;
* ``reihe(_stapel)`` — dasselbe je Intervall aufeinanderfolgender Grenzen, über n+1 Randstände (kein Vollscan
  mit ``GROUP BY`` über die Zeit, Konzept §3 „Fehlweg");
* ``stunden(_stapel)`` — Zuwachs je Stunde (HAs ``change``): fehlt eine Zeile, steht ihre Menge in der nächsten
  belegten Stunde, und die Stunde trägt ihre Spanne;
* ``mittel(_stapel)`` — mean/min/max wie HAs ``_get_max_mean_min_statistic`` (Mittel der Stundenmittel, Minimum
  der Minima, Maximum der Maxima), mit der Einheit des Kanals (keine Umrechnung in der Schicht);
* ``stundenmittel_stapel`` (P-433-3 S3, Bauplan B7/W6) — mean/min/max eines Mittelwert-Kanals **je Stunde** (eine Zeile =
  ihre Stunde ``[H, H+1)``), in der Einheit des Kanals; eine Stunde ohne Zeile fehlt (keine Interpolation, kein
  Vortragen). Abdeckung (a)/(b) wie ``mittel``, dazu die Zahl der fehlenden Stunden bis zum Ende der Messung. Der eine
  Stundenleser für Mittelwerte — der Kosten-Kanal (``kosten._preise``) und der Tagesleser der Temperaturen
  (``energie_profil/kanal_stunden.wp_temperaturen_je_stunde``) lesen hier, nicht selbst.

**Zeit.** Grenzen sind Parameter in absoluter Zeit (Unix-Sekunden); die Schicht kennt keine Tages- oder
Monatsdefinition (die steht in ``fenster.py``). Eine Zeile ``start_ts = H`` trägt den Stand am ENDE ihrer Stunde
(``H + 3600``) bzw. das Mittel von ``[H, H+1h)``. Der **Stand vor t** ist die letzte Zeile mit ``start_ts < t`` —
HAs ``_statistics_at_time`` wörtlich (``recorder_statistics.py:2464/2502``). Δ über ``[von, bis)`` = Stand vor
``bis`` − Stand vor ``von`` = Σ HA-``change`` der Zeilen mit ``von ≤ start_ts < bis``.

**Kanalwert je Art** (Bauplan §3a, Nachtrag „Leseregel ``stand``"): ``sum`` ⇒ ``sum + offset`` der für die Stunde
geltenden Quelle (``kanal_quelle`` mit dem größten ``gueltig_ab ≤ start_ts``); ``stand`` ⇒ ``state`` roh — die Zahl
auf dem Zähler —, ``offset`` dient nur der Differenz über eine Quellgrenze; ``mean`` ⇒ wörtlich. Eine Zeile, deren
Wertspalte leer ist, ist kein Stand und zählt nirgends mit.

**Abdeckung — die eine Regel** (ersetzt N-92, N-472, N-121, R-9, R-11; Gegenprüfung W4, G2). Ein Mengen-/Stand-Kanal
deckt ``[von, bis)`` voll, wenn

* (a) er einen Stand VOR ``von`` hat. Liegt seine erste Zeile bei oder nach ``von``, beginnt der Zeitraum vor dem
  Kanal ⇒ ``beginnt_nach_von``. **Ausnahme — Beginn einer HA-Statistik** (``_ha_beginn_sql``, Entscheid Gernot 21.11.2026):
  ist diese erste Zeile die erste, die Home Assistant für den Sensor führt, gilt davor der Stand 0 wie in HA
  (Anfangsstand 0, ``recorder_statistics.py:1720f.``) — der Zeitraum ist gedeckt, die erste Stunde zählt mit ihrem ``sum``.
  Das gilt auch für eine eingefrorene Quelle («Ein Sensor je Feld», Entscheid H11; der Einzug bewahrt ``beginn`` der Marke).
  **Ebenso der erste Stand einer MQTT-Quelle** (``_mqtt_beginn_sql``, R-D1, Entscheid Gernot 22.11.2026): der Zeitraum ist
  gedeckt, gezählt ab diesem Stand (die Quelle führt davor keinen; die Stunde des ersten Stands trägt keinen Zuwachs).
  **Ebenso die Teilung der Werkbank** «Werte eines Felds vor einem Zeitpunkt verwerfen» (``_teilung_sql``, Teil 2t Q3): der
  Stand bei ``t`` steckt im verschobenen ``offset`` der Fortsetzung (Kanalwert 0, ``verwerfen.teile_quelle``) — die erste
  Stunde ab ``t`` zählt ihren Zuwachs, der Zeitraum ist gedeckt.
  Liegt der Beginn der Quelle erst bei oder nach ``bis``, ist das Feld im Zeitraum gar nicht benötigt — das entscheidet
  die Gruppenwahl (``bilanz_adapter.BewusstLeer.vor_beginn``), nicht diese Schicht.
* (b) sein letzter Stand das Ende erreicht: es gibt eine Zeile mit ``start_ts ≥ ende − 3600``, wobei ``ende`` =
  ``min(bis, soll_ende(jetzt))``. Für einen abgeschlossenen Zeitraum ist das die Zeile der letzten Stunde vor ``bis``
  oder eine spätere; für den laufenden reicht der Stand, den der Stundenlauf schon geschrieben haben muss
  (``SCHREIBVERZUG_S``) ⇒ sonst ``endet_vor_bis``.
  **Andauernde Lücke wie HA** (docs/HA-PARITAET.md §5, 19.12.2026): ``endet_vor_bis`` an einem abgeschlossenen Zeitraum
  (``laufend`` falsch) ist kein Grund, die Quelle zu wechseln — die Quellenwahl nimmt den Kanal mit ``teil_delta``
  (letzter Stand im Zeitraum minus letzter Stand davor, Harte Regel Nr. 5), ohne Zeile im Zeitraum ohne Wert
  (``quellenwahl.deckt``, ``bilanz_leser.gedeckt_mit_wert``). Das ist dieselbe Menge, die HA für den Zeitraum führt, und
  dasselbe, was ein Tag einer Lücke mit Rückkehr zeigt. Der laufende Zeitraum bleibt bei der Regel oben.
  **Benannte Eigenschaft — Zähler ohne Nachtzeilen** (Entscheid Master 06.10.): ein Zähler, für den HA nachts keine
  Zeile schreibt (Wechselrichter „nicht verfügbar", Matrix-Form F08), erreicht das Ende des laufenden Tages erst mit
  seiner Morgenzeile — die Quellenwahl nimmt für den **laufenden** Tag nachts den Bestand und morgens wieder den Kanal;
  der eben beendete Tag ist, sobald er abgeschlossen ist, ein Tag der andauernden Lücke (Kanal mit dem Wert bis zur
  letzten Zeile — nachts hat der Zähler nichts). Gewollt: eine „Ruhe-Toleranz" könnte einen schlafenden Zähler nicht von
  einem toten unterscheiden. Beobachtet in E4 an F08a/F08b.
* (c) der Zeitraum nicht feiner ist als die Spanne, in der einer seiner Ränder liegt ⇒ sonst ``feiner_als_spanne``.

Eine **Spanne** ist der Abstand zweier aufeinanderfolgender Stände (``start_ts`` − ``start_ts`` der Vorzeile;
lückenlos 3600). ``rand_spanne`` meldet die größere der beiden Spannen über die RÄNDER: die, in der ``von`` liegt
(Stand vor ``von`` bis zur ersten Zeile ab ``von``), und die, in der ``bis`` — beim laufenden Zeitraum das Soll-Ende —
liegt. Nur sie kann Regel (c) auslösen: eine Spanne ganz im Inneren ist nie länger als der Zeitraum. Eine Lücke im
Inneren ist keine fehlende Abdeckung (ihre Menge steht in der Folgestunde, wie in HA); sie meldet ``stunden()`` je Stunde
(``Stundenwert.spanne``). Eine eigene ``luecken()`` gibt es bewusst nicht: die innere Lücke findet nur, wer jede Zeile des
Zeitraums liest — genau der Vollscan, den das Modell vermeidet (gemessen im Bericht E3: 1,9 s für die Monatsreihe über
22 Kanäle gegen 27 ms ohne; Entscheid Master L1/Option A).
**Regel (c) ist ein Sicherheitsnetz:** Kanäle mit dünnen Punkten (ein Stand je Monat) entstehen im ersten Paket nicht —
Importe und Ablesungen bleiben Monatsabschluss (Bauplan §3b). Sollte je einer entstehen, nennt ein Tag in einer
Monatsspanne keinen Wert.

``delta`` steht nur bei voller Abdeckung. Sonst ist es ``None`` (kein stiller Teilwert) und ``teil_delta`` nennt den
Δ über ``[gedeckt_von, gedeckt_bis)`` — die Stände, zwischen denen wirklich gemessen ist (Teilsumme mit Marke,
ADR-002/P4). ``gedeckt_von``/``gedeckt_bis`` sind immer die Zeitpunkte der beiden Stände, über die der (Teil-)Δ
gebildet ist; bei lückenlosen Rändern gleich ``von``/``bis``.

Für einen **Mittelwert-Kanal** gilt dieselbe Regel mit der Lesart „eine Zeile = ihre eigene Stunde": (a) eine Zeile
bei oder vor ``von``, (b) wie oben, die Spannen sind die fehlenden Stunden zwischen zwei Zeilen.

**Abfrage-Budget** (Probe ``test_kanal_lesen.py``): jeder Stapel-Aufruf ist EINE SQL-Anweisung, unabhängig von der
Länge des Zeitraums und der Zahl der Kanäle. ``zeitraum``/``reihe`` lesen dabei nur die Randstände — zwei Index-Schritte
je Kanal und Grenze (``ORDER BY start_ts … LIMIT 1``), kein ``SCAN`` der Tabelle; die Zahl der gelesenen Zeilen hängt
nicht von der Länge ab (Probe über den Abfrageplan und die Zahl der SQLite-VM-Schritte). ``mittel`` und ``stunden``
lesen naturgemäß die Zeilen des Zeitraums (Mittel bzw. je Stunde ein Wert) — über den Index-Bereich, wie HA.

Schwesterdateien: ``fenster.py``, ``quellenwahl.py``, ``monatsraster.py``; Schreiber ``schreiber.py``,
``nachfuellen.py``, ``konsistenz.py``.
"""

from __future__ import annotations

import json
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

from sqlalchemy import and_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.kanal import ART_MEAN, ART_STAND, ART_SUM, Kanal

_STUNDE = 3600

#: **Schreibverzug des Stundenlaufs** (Annahme E3, Bericht): der :05-Lauf schreibt die Zeile, die zur vollen Stunde H
#: endet, um H:05. Ein laufender Zeitraum verlangt den Stand erst, wenn auch EIN verpasster Lauf (HA hatte die Zeile um
#: :05 noch nicht, ein Lauf fiel aus) beim nächsten nachgeholt sein müsste, plus 5 Minuten für die Laufzeit:
#: 60 + 5 + 5 Minuten. Der laufende Tag gilt damit nicht jede Stunde ein paar Minuten lang als „ungedeckt" (die Quelle
#: wechselte sonst stündlich), und ein Kanal, der zwei Läufe in Folge nichts bekam, gilt nicht mehr als deckend.
SCHREIBVERZUG_S = 70 * 60

GRUND_KEIN_KANAL = "kein_kanal"
GRUND_BEGINNT_NACH_VON = "beginnt_nach_von"
GRUND_ENDET_VOR_BIS = "endet_vor_bis"
GRUND_FEINER_ALS_SPANNE = "feiner_als_spanne"
GRUND_KEINE_ZEILE = "keine_zeile"


def soll_ende(jetzt: int) -> int:
    """Bis wohin der Stundenlauf zum Zeitpunkt ``jetzt`` geschrieben haben muss (volle Stunde, absolute Zeit)."""
    return ((jetzt - SCHREIBVERZUG_S) // _STUNDE) * _STUNDE


def _jetzt(jetzt: Optional[int]) -> int:
    if jetzt is not None:
        return int(jetzt)
    from backend.services.kanal.lade_kontext import uhr_der_anfrage

    return uhr_der_anfrage(lambda: int(time.time()))


# ── Ergebnisse ──────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Zeitraum:
    """Δ eines Mengen- oder Stand-Kanals über ``[von, bis)`` samt Abdeckung."""

    key: str
    art: str
    einheit: str
    von: int
    bis: int
    #: Δ — NUR bei voller Abdeckung, sonst ``None``.
    delta: Optional[float]
    #: Δ über ``[gedeckt_von, gedeckt_bis)``, wenn NICHT voll gedeckt (Teilsumme mit Marke); sonst ``None``.
    teil_delta: Optional[float]
    #: Zeitpunkt des Anfangs- bzw. Endstands, über die der (Teil-)Δ gebildet ist.
    gedeckt_von: Optional[int]
    gedeckt_bis: Optional[int]
    #: Die größere der beiden Spannen (Sekunden) über die Ränder — die, in der ``von`` liegt, und die, in der ``bis``
    #: bzw. das Soll-Ende liegt; lückenlos 3600. Lücken im Inneren nennt ``stunden()``.
    rand_spanne: Optional[int]
    voll: bool
    grund: Optional[str]
    laufend: bool
    #: Kanalwert am Anfangs-/Endstand (``sum``: ``sum + offset``; ``stand``: ``state`` roh).
    wert_von: Optional[float] = None
    wert_bis: Optional[float] = None
    #: HP-1 (docs/HA-PARITAET.md): die Quelle führt im Zeitraum mindestens eine Zeile (Beginn in ``[von, bis)``).
    #: Ein Zeitraum ganz in einer Lücke hat keine — dort hat der Zeitraum keinen Wert, auch wenn ``teil_delta`` 0 ist.
    traegt_zeile: bool = True


@dataclass(frozen=True)
class Stundenwert:
    """Eine belegte Stunde: Stand und Zuwachs seit dem vorigen Stand (HAs ``change``)."""

    start_ts: int
    #: Zuwachs seit dem vorigen Stand; ``None`` ohne vorigen Stand (erste Zeile des Kanals).
    change: Optional[float]
    #: Kanalwert dieser Zeile (``sum``: ``sum + offset``; ``stand``: ``state`` roh).
    wert: float
    familie: str
    #: Abstand zum vorigen Stand in Sekunden (lückenlos 3600; größer ⇒ der Zuwachs trägt die fehlenden Stunden).
    spanne: Optional[int]


@dataclass(frozen=True)
class Stunden:
    key: str
    art: str
    einheit: str
    von: int
    bis: int
    werte: list[Stundenwert]
    gedeckt_von: Optional[int]
    gedeckt_bis: Optional[int]
    groesste_spanne: Optional[int]
    voll: bool
    grund: Optional[str]
    laufend: bool


@dataclass(frozen=True)
class Mittel:
    """mean/min/max eines Mittelwert-Kanals über ``[von, bis)`` — wörtlich, in der Einheit des Kanals."""

    key: str
    einheit: str
    von: int
    bis: int
    #: NUR bei voller Abdeckung, sonst ``None``.
    mean: Optional[float]
    min: Optional[float]
    max: Optional[float]
    #: Dieselben Größen über die vorhandenen Stunden, wenn NICHT voll gedeckt.
    teil_mean: Optional[float]
    teil_min: Optional[float]
    teil_max: Optional[float]
    stunden: int
    gedeckt_von: Optional[int]
    gedeckt_bis: Optional[int]
    #: Die größere der Spannen über die Ränder (fehlende Stunden, in die ``von`` bzw. das Ende fällt).
    rand_spanne: Optional[int]
    voll: bool
    grund: Optional[str]
    laufend: bool


# ── Kanäle ──────────────────────────────────────────────────────────────────


async def kanaele_laden(db: AsyncSession, anlage_id: int, keys: Iterable[str]) -> dict[str, Kanal]:
    """Die Kanäle ``keys`` einer Anlage in EINER Abfrage; ein Schlüssel ohne Kanal fehlt im Ergebnis. Im Lade-Kontext
    einer Anfrage (``lade_kontext``) nur die Schlüssel, die diese Anfrage noch nicht gefragt hat."""
    from backend.services.kanal.lade_kontext import kontext

    keys = list(dict.fromkeys(keys))
    if not keys:
        return {}
    k = kontext(db)
    if k is None:
        return {kn.key: kn for kn in (await db.execute(
            select(Kanal).where(and_(Kanal.anlage_id == anlage_id, Kanal.key.in_(keys)))
        )).scalars().all()}
    gen = k.generation
    offen = [key for key in keys if ("kanal", anlage_id, key) not in k.werte]
    neu: dict[str, Kanal] = {}
    if offen:
        neu = {kn.key: kn for kn in (await db.execute(
            select(Kanal).where(and_(Kanal.anlage_id == anlage_id, Kanal.key.in_(offen)))
        )).scalars().all()}
        if k.generation == gen:
            for key in offen:
                k.werte[("kanal", anlage_id, key)] = neu.get(key)
    out: dict[str, Kanal] = {}
    for key in keys:
        kn = neu.get(key) if key in neu else k.werte.get(("kanal", anlage_id, key))
        if kn is not None:
            out[key] = kn
    return out


def _kanal_json(kanaele: Sequence[Kanal]) -> str:
    return json.dumps([[k.id, k.art] for k in kanaele])


#: Die Wertspalte je Art, als SQL-Ausdruck über die Spalte ``art`` der Kanal-Liste (eine Anweisung für alle Arten).
def _wert_sql(tab: str, art: str = "k.art") -> str:
    return f"(CASE {art} WHEN 'stand' THEN {tab}.state WHEN 'mean' THEN {tab}.mean ELSE {tab}.sum END)"


def _offset_sql(kid: str, ts: str) -> str:
    return (f'(SELECT q."offset" FROM kanal_quelle q WHERE q.kanal_id = {kid} AND q.gueltig_ab <= {ts} '
            f"ORDER BY q.gueltig_ab DESC LIMIT 1)")


#: **Anfangsstand 0 am Beginn einer HA-Statistik** (Entscheid Gernot 21.11.2026: der Tag, an dem die Statistik eines Sensors
#: beginnt, zeigt, was Home Assistant liefert; Bauplan Sensorwechsel Nr. 179/180). Die erste Zeile eines Kanals ist die erste
#: Zeile der HA-Statistik, wenn sie zur Spiegel-Quelle der Entity gehört, deren Vorgeschichte das Nachfüllen ohne Grund
#: abgeschlossen hat (``kanal_nachfuellung``: HA führt vor ihr keine Zeile) — dann gilt vor ihr der Stand 0 wie in HA
#: (``recorder_statistics.py:1720f.``, Anfangsstand 0), die erste Stunde zählt mit ihrem ``sum``. Nur Mengen (``sum``).
#: EINE Bedingung für alle Δ-Leser (zeitraum/reihe, stunden, deltas, zellen); die zwei HA-Leser, die Δ aus HA-Zeilen bilden
#: (``ha_statistics_service.get_sensor_fensterwert``, ``get_hourly_slots_for_day``), fragen dasselbe als «HA führt keine Zeile
#: davor». Allgemein, nicht nur nach einem Sensorwechsel — jede Zuordnung eines Sensors, dessen Statistik in HA beginnt.
#: **Abgrenzung (Korrekturrunde WEGB-K, Nachmessung A1/A2):** die Quelle der ersten Zeile ist die **erste Quelle des Kanals**,
#: die kein Platzhalter von «löschen» ist (``verwerfen.platzhalter_bedingung``) — die erste Zeile einer späteren Quelle derselben
#: Entity (A → B → A, danach Werkbank) ist nie der Beginn der Statistik; und der Beginn gilt für die Entity, die die Marke
#: bestätigt (ohne Grund) oder nach einem Wechsel «bleiben» weiterträgt (``ergebnis.beginn``, ``nachfuellen._bestaetigter_beginn``).
#: Im Zweifel gilt die Regel nicht (dann fehlt die erste Stunde wie in v4.3.1) — nie ein Zählerstand als Menge.
def _ha_beginn_sql(kid: str, ts: str) -> str:
    return (f"(SELECT 1 FROM kanal_quelle q JOIN kanal_nachfuellung m ON m.kanal_id = q.kanal_id "
            f"WHERE q.kanal_id = {kid} AND q.familie IN ('spiegel', 'eingefroren') AND q.verworfen_ts IS NULL "
            f"AND ((m.statistic_id = q.statistic_id AND json_extract(m.ergebnis, '$.grund') IS NULL) "
            f"OR json_extract(m.ergebnis, '$.beginn') = q.statistic_id) "
            f"AND q.gueltig_ab = (SELECT MAX(q2.gueltig_ab) FROM kanal_quelle q2 WHERE q2.kanal_id = {kid} "
            f"AND q2.gueltig_ab <= {ts}) "
            f"AND NOT EXISTS (SELECT 1 FROM kanal_quelle q3 WHERE q3.kanal_id = {kid} AND q3.gueltig_ab < q.gueltig_ab "
            f"AND (q3.verworfen_ts IS NULL OR q3.statistic_id IS NOT NULL)) "
            f"AND NOT EXISTS (SELECT 1 FROM kanal_statistik s0 WHERE s0.kanal_id = {kid} AND s0.start_ts < {ts}))")


#: **Erster Stand einer MQTT-Quelle** (R-D1, Entscheid Gernot 22.11.2026, N-816/N-813 — bei MQTT zählt die Quelle): die erste
#: Zeile eines Kanals ist der erste Stand seiner Quelle, wenn die für sie geltende Quelle eine Mitschrift mit MQTT-Kennung ist (nicht
#: die HA-Stände von damals, ``nachfuellen.STAENDE_HA_PRAEFIX``), nicht verworfen, und vor ihr keine Quelle liegt außer einem
#: Platzhalter von «löschen» (wie ``_ha_beginn_sql``). Vor diesem Stand führt eedc aus keiner Quelle einen Wert für das Feld;
#: ab ihm zählt der Kanal (Anfangsstand = dieser Stand — anders als HA gibt eine MQTT-Quelle keine Menge vor ihrem ersten
#: Stand an). Leser: ``_zeitraum_aus``/``stunden_stapel`` (Rand-Tag) und ``bilanz_adapter.BewusstLeer`` (Tage davor).
def _mqtt_beginn_sql(kid: str, ts: str) -> str:
    return (f"(SELECT 1 FROM kanal_quelle q WHERE q.kanal_id = {kid} AND q.familie = 'mitschrift' "
            f"AND q.verworfen_ts IS NULL AND q.statistic_id IS NOT NULL AND q.statistic_id NOT LIKE 'sensor_snapshots:%' "
            f"AND q.gueltig_ab = (SELECT MAX(q2.gueltig_ab) FROM kanal_quelle q2 WHERE q2.kanal_id = {kid} "
            f"AND q2.gueltig_ab <= {ts}) "
            f"AND NOT EXISTS (SELECT 1 FROM kanal_quelle q3 WHERE q3.kanal_id = {kid} AND q3.gueltig_ab < q.gueltig_ab "
            f"AND (q3.verworfen_ts IS NULL OR q3.statistic_id IS NOT NULL)) "
            f"AND NOT EXISTS (SELECT 1 FROM kanal_statistik s0 WHERE s0.kanal_id = {kid} AND s0.start_ts < {ts}))")


#: Art des Quellbeginns an der ersten Zeile eines Kanals (``_quellbeginn_sql``): HA-Statistik (Anfangsstand 0) bzw. erster
#: MQTT-Stand (Anfangsstand = dieser Stand); sonst keiner.
BEGINN_HA = "ha"
BEGINN_MQTT = "mqtt"
#: Teil 2t (Q3): die erste Zeile eines Kanals ist die erste Stunde der Fortsetzung einer geteilten Quelle (``_teilung_sql``) —
#: vor ihr gilt der Kanalwert 0 (der Stand bei ``t``).
BEGINN_TEILUNG = "teilung"


def _quellbeginn_sql(kid: str, ts: str) -> str:
    return (f"(CASE WHEN {_ha_beginn_sql(kid, ts)} = 1 THEN '{BEGINN_HA}' "
            f"WHEN {_mqtt_beginn_sql(kid, ts)} = 1 THEN '{BEGINN_MQTT}' END)")


@dataclass(frozen=True)
class AbErstemStand:
    """Nachtrag N4 (H69 = Weg (b), Entscheid Master 27.11.2026): die Kanäle einer Anlage, die beim Bilden eines umgelegten
    Tags (``kanal/umgelegte_tage_bilden.py``) ab ihrem ersten gespeicherten Stand zählen — Anfangsstand = dieser Stand, davor
    nichts (dieselbe Lesart wie der erste Stand einer MQTT-Quelle, ``_mqtt_beginn_sql``)."""

    anlage_id: int
    kanal_ids: frozenset
    keys: frozenset


#: Nur innerhalb von ``ab_erstem_stand`` gesetzt — keine Sicht, kein anderer Lauf liest mit ihr; die Tageswahl bleibt.
_AB_ERSTEM_STAND: ContextVar[Optional[AbErstemStand]] = ContextVar("kanal_ab_erstem_stand", default=None)


@contextmanager
def ab_erstem_stand(ausnahme: AbErstemStand):
    token = _AB_ERSTEM_STAND.set(ausnahme)
    try:
        yield
    finally:
        _AB_ERSTEM_STAND.reset(token)


def ausnahme_ab_erstem_stand() -> Optional[AbErstemStand]:
    return _AB_ERSTEM_STAND.get()


def _ab_erstem(kid, art: Optional[str], beginn: Optional[str]) -> Optional[str]:
    """Die Art des Anfangs an der ersten Zeile eines Mengen-Kanals — mit der Ausnahme ``ab_erstem_stand``."""
    a = _AB_ERSTEM_STAND.get()
    if beginn is None and a is not None and art == ART_SUM and int(kid) in a.kanal_ids:
        return BEGINN_MQTT
    return beginn


#: **Teilung der Werkbank** (Teil 2t, Q3 der Nachmessung 5; Regel: keine Stunde fehlt, für die Anfangs- und Endstand
#: gespeichert sind): «Werte eines Felds vor einem Zeitpunkt verwerfen» teilt die bei ``t`` geltende Quelle und verschiebt den
#: ``offset`` der Fortsetzung um den Kanalwert der letzten Zeile vor ``t`` (``verwerfen.teile_quelle``, Abschnitt 2p P2) — der
#: Stand bei ``t`` ist damit gespeichert, als Kanalwert 0. Die Fortsetzung trägt das Merkmal ``teilung``
#: (``KanalQuelle.teilung``, Nachtrag 2t-N: an der Quellen-Zeile, gelöscht und kopiert mit ihr); die erste Zeile des Kanals bei
#: ``t`` zählt dann ihren Zuwachs gegen den Kanalwert 0, wie der HA-Leser über Kanalzeilen (``KanalAlsHaQuelle``) es schon tut.
#: Ohne Merkmal (kein Anker, ein anderer Sensor bei ``t``, die Werkbank-Form «vor dem Sensorbeginn», ein «Zähler getauscht»)
#: gilt die Regel nicht.
def _teilung_sql(kid: str, ts: str) -> str:
    return (f"(SELECT 1 FROM kanal_quelle tq WHERE tq.kanal_id = {kid} AND tq.gueltig_ab = {ts} AND tq.teilung = 1 "
            f"AND NOT EXISTS (SELECT 1 FROM kanal_statistik s0 WHERE s0.kanal_id = {kid} AND s0.start_ts < {ts}))")


#: **Der abgeleitete PV-Anteil beginnt mit seinem Ladezähler** (Nachtrag N10, Regel 1 am Tag des Beginns): die erste Zeile von
#: ``abgeleitet:inv:<id>:ladung_pv_kwh`` ist ein Anfang wie die erste Zeile einer HA-Statistik (davor Kanalwert 0), wenn der
#: Ladezähler desselben Geräts (``inv:<id>:ladung_kwh``) dort bestätigt beginnt — HA-Statistik in derselben Stunde
#: (``_ha_beginn_sql``) bzw. erster MQTT-Stand eine Stunde davor (``_mqtt_beginn_sql``; die Stunde des ersten Stands trägt keinen
#: Zuwachs). Vor dem Ladezähler gab es keine Ladung des Geräts, also keinen Anteil; der Tag des Beginns ist damit ein Kanal-Tag
#: der Gruppe (das E-Auto zählt bis zur ersten Stunde der Wallbox, ``feld_bis_grenze.wallbox_vor_erstem_wert``). Ein Anteil,
#: der mit dem laufenden Monat begann (H-2) oder später als sein Ladezähler, bleibt ohne Anfang (``beginnt_nach_von``).
def _sql_text(s: str) -> str:
    """Ein SQL-Text ohne «:wort» (das ``text()`` als Platzhalter läse): jeder Doppelpunkt als ``char(58)``."""
    return "'" + s.replace(":", "' || char(58) || '") + "'"


def _abgeleitet_beginn_sql(kid: str, ts: str) -> str:
    erste = "(SELECT MIN(si.start_ts) FROM kanal_statistik si WHERE si.kanal_id = ki.id AND si.sum IS NOT NULL)"
    return (f"(SELECT 1 FROM kanal ka JOIN kanal ki ON ki.anlage_id = ka.anlage_id AND ki.key = {_sql_text('inv:')} || "
            f"substr(ka.key, 16, length(ka.key) - 29) || {_sql_text(':ladung_kwh')} WHERE ka.id = {kid} "
            f"AND ka.key LIKE {_sql_text('abgeleitet:inv:%:ladung_pv_kwh')} "
            f"AND NOT EXISTS (SELECT 1 FROM kanal_statistik s0 WHERE s0.kanal_id = {kid} AND s0.start_ts < {ts}) "
            f"AND (({erste} = {ts} AND {_ha_beginn_sql('ki.id', ts)} = 1) "
            f"OR ({erste} = {ts} - 3600 AND {_mqtt_beginn_sql('ki.id', f'({ts} - 3600)')} = 1)))")


def _randbeginn_sql(kid: str, ts: str) -> str:
    """Die Art des Anfangs an der ersten Zeile für die Δ-Leser: Quellbeginn (HA, MQTT), Teilung (Teil 2t) oder der Beginn des
    Ladezählers eines abgeleiteten PV-Anteils (N10, Anfangsstand 0 wie HA)."""
    return (f"(CASE WHEN {_ha_beginn_sql(kid, ts)} = 1 THEN '{BEGINN_HA}' "
            f"WHEN {_mqtt_beginn_sql(kid, ts)} = 1 THEN '{BEGINN_MQTT}' "
            f"WHEN {_teilung_sql(kid, ts)} = 1 THEN '{BEGINN_TEILUNG}' "
            f"WHEN {_abgeleitet_beginn_sql(kid, ts)} = 1 THEN '{BEGINN_HA}' END)")


# ── Randstände je Kanal und Grenze (die eine Anweisung von zeitraum/reihe) ──

_RAND_SQL = f"""
WITH k(kid, art) AS (
    SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]') FROM json_each(:kanaele)
), g(j, t) AS (
    SELECT key, value FROM json_each(:grenzen)
), p AS (
    SELECT k.kid, k.art, g.j, g.t,
        (SELECT s.rowid FROM kanal_statistik s WHERE s.kanal_id = k.kid AND s.start_ts < g.t
            AND {_wert_sql('s')} IS NOT NULL ORDER BY s.start_ts DESC LIMIT 1) AS vor_rid,
        (SELECT s.rowid FROM kanal_statistik s WHERE s.kanal_id = k.kid AND s.start_ts >= g.t
            AND {_wert_sql('s')} IS NOT NULL ORDER BY s.start_ts ASC LIMIT 1) AS nach_rid
    FROM k CROSS JOIN g
)
SELECT p.kid, p.j,
    v.start_ts, {_wert_sql('v', 'p.art')}, {_offset_sql('p.kid', 'v.start_ts')},
    n.start_ts, {_wert_sql('n', 'p.art')}, {_offset_sql('p.kid', 'n.start_ts')},
    CASE WHEN p.vor_rid IS NULL AND p.art = 'sum' AND n.start_ts IS NOT NULL THEN {_randbeginn_sql('p.kid', 'n.start_ts')} END
FROM p
LEFT JOIN kanal_statistik v ON v.rowid = p.vor_rid
LEFT JOIN kanal_statistik n ON n.rowid = p.nach_rid
"""

@dataclass
class _Stand:
    start_ts: int
    roh: float
    offset: float
    #: Nur am «nach»-Stand: diese Zeile ist die erste der HA-Statistik (``_ha_beginn_sql``) — davor gilt Anfangsstand 0.
    ha_beginn: bool = False
    #: Nur am «nach»-Stand: diese Zeile ist der erste Stand einer MQTT-Quelle (``_mqtt_beginn_sql``) — sie ist der Anfangsstand.
    mqtt_beginn: bool = False
    #: Nur am «nach»-Stand: die erste Stunde der Fortsetzung einer geteilten Quelle (``_teilung_sql``) — davor Kanalwert 0.
    teilung: bool = False
    #: Nur an gedachten Ständen der Regel-Null (``regel_null.raender``): an seiner Stelle führt der Kanal keine Zeile vor der
    #: Grenze — ein Zeitraum aus einem echten Stand bis zu ihm ist «gedeckt, kein Wert» (``_vor_der_grenze_ohne_zeile``).
    regel_null: bool = False

    @property
    def ende(self) -> int:
        return self.start_ts + _STUNDE


def _stand(ts, roh, offset, beginn=None) -> Optional[_Stand]:
    if ts is None or roh is None:
        return None
    return _Stand(int(ts), float(roh), float(offset or 0.0), beginn == BEGINN_HA, beginn == BEGINN_MQTT,
                  beginn == BEGINN_TEILUNG)


def _anfangsstand(f: _Stand) -> _Stand:
    """Der Stand 0 vor der ersten Zeile einer HA-Statistik (``_ha_beginn_sql``), mit dem ``offset`` ihrer Quelle; bei einer
    Teilung (``_teilung_sql``) der Kanalwert 0 (Rohwert ``−offset``)."""
    return _Stand(f.start_ts - _STUNDE, -f.offset if f.teilung else 0.0, f.offset)


def _kanalwert(art: str, st: Optional[_Stand]) -> Optional[float]:
    """Kanalwert eines Standes: ``sum`` ⇒ ``sum + offset``; ``stand`` ⇒ ``state`` roh (F-58)."""
    if st is None:
        return None
    return st.roh + st.offset if art == ART_SUM else st.roh


def _brueckenwert(st: _Stand) -> float:
    """Der Wert, über den ein Δ gebildet wird: Rohwert + ``offset`` (beim Stand die Brücke über eine Quellgrenze)."""
    return st.roh + st.offset


async def _randstaende_laden(db: AsyncSession, kanaele: Sequence[Kanal], grenzen: Sequence[int]):
    res = await db.execute(text(_RAND_SQL), {"kanaele": _kanal_json(kanaele), "grenzen": json.dumps(list(grenzen))})
    vor: dict[tuple[int, int], Optional[_Stand]] = {}
    nach: dict[tuple[int, int], Optional[_Stand]] = {}
    arten = {k.id: k.art for k in kanaele}
    for kid, j, v_ts, v_roh, v_off, n_ts, n_roh, n_off, beginn in res.all():
        vor[(kid, grenzen[j])] = _stand(v_ts, v_roh, v_off)
        if v_ts is None and n_ts is not None:          # die erste Zeile des Kanals (Nachtrag N4: Ausnahme im Lauf)
            beginn = _ab_erstem(kid, arten.get(kid), beginn)
        nach[(kid, grenzen[j])] = _stand(n_ts, n_roh, n_off, beginn)
    return vor, nach


async def _randstaende(db: AsyncSession, kanaele: Sequence[Kanal], grenzen: Sequence[int]):
    """Stand vor und erste Zeile ab jedem Zeitpunkt je Kanal — EINE Anweisung. Ein Randstand hängt nur am Kanal und am
    Zeitpunkt (nicht an den übrigen Grenzen): im Lade-Kontext einer Anfrage (``lade_kontext``, HA-Bauform E4f) liest
    jede Gruppe und jedes Fenster nur die Paare, die die Anfrage noch nicht kennt — „die Monatsreihe einmal je
    Anfrage"."""
    from backend.services.kanal.lade_kontext import kontext

    k = kontext(db)
    if k is None:
        return await _randstaende_laden(db, kanaele, grenzen)
    gen = k.generation
    offen_k = [kn for kn in kanaele if any((kn.id, t) not in k.rand for t in grenzen)]
    vor: dict[tuple[int, int], Optional[_Stand]] = {}
    nach: dict[tuple[int, int], Optional[_Stand]] = {}
    if offen_k:
        offen_t = sorted({t for t in grenzen for kn in offen_k if (kn.id, t) not in k.rand})
        v, n = await _randstaende_laden(db, offen_k, offen_t)
        if k.generation == gen:
            for kn in offen_k:
                for t in offen_t:
                    k.rand[(kn.id, t)] = (v.get((kn.id, t)), n.get((kn.id, t)))
        vor.update(v)
        nach.update(n)
    for kn in kanaele:
        for t in grenzen:
            if (kn.id, t) in vor or (kn.id, t) in nach:
                continue
            paar = k.rand.get((kn.id, t))
            if paar is not None:
                vor[(kn.id, t)], nach[(kn.id, t)] = paar
    return vor, nach


async def _randstaende_mit_regel_null(db: AsyncSession, kanaele: Sequence[Kanal], punkte: Sequence[int], se: int):
    """``_randstaende`` — für einen Kanal mit Spanne der Regel-Null (K1 «Keine», Abschnitt 2i) so, wie ein stehender Zähler
    sie zeigte (``kanal/regel_null.py``). Ohne Spanne dieselbe Anweisung wie bisher."""
    from backend.services.kanal import regel_null

    spannen = await regel_null.spannen_je_kanal(db, kanaele)
    if not spannen:
        return await _randstaende(db, kanaele, punkte)
    vor, nach = await _randstaende(db, kanaele, sorted(set(punkte) | regel_null.hilfspunkte(spannen)))
    regel_null.raender(vor, nach, kanaele, spannen, punkte, se, _Stand)
    return vor, nach


def _pruefe_grenzen(grenzen: Sequence[int]) -> list[int]:
    g = [int(x) for x in grenzen]
    if len(g) < 2 or any(b <= a for a, b in zip(g, g[1:])):
        raise ValueError(f"Grenzen müssen mindestens zwei streng aufsteigende Zeitpunkte sein: {grenzen!r}")
    return g


def _nur_mengen(kanaele: Sequence[Kanal]) -> None:
    for k in kanaele:
        if k.art not in (ART_SUM, ART_STAND):
            raise ValueError(f"Kanal {k.key}: ein Mittelwert hat kein Δ — mittel() benutzen")


def _vor_der_grenze_ohne_zeile(a: Optional[_Stand], f: Optional[_Stand], b: Optional[_Stand], laufend: bool) -> bool:
    """Regel-Null (K1 «Keine» mit «Bisherige Werte bleiben»), Harte Regel «Zähler und HA-Parität» Nr. 2 b und Nr. 4: ein
    abgeschlossener Zeitraum, der vor der Grenze beginnt (``a`` echt), in die Spanne reicht (``b`` gedacht) und bis zur Grenze
    keine echte Zeile des Kanals trägt (``f`` gedacht oder keiner) — bis zur Grenze war der Zähler zugeordnet, die gedachten
    Zeilen sind keine Zeile der Quelle: gedeckt, kein Wert (wie ein Kanal nach seiner letzten Zeile), nie 0 allein aus ihnen.
    Mit einer echten Zeile vor der Grenze gilt der Wert bis zur Grenze; ganz in der Spanne und laufend bleibt alles."""
    return (not laufend and a is not None and not a.regel_null and b is not None and b.regel_null
            and (f is None or f.regel_null))


def _zeitraum_aus(k: Kanal, von: int, bis: int, a: Optional[_Stand], f: Optional[_Stand], b: Optional[_Stand],
                  nach_bis: Optional[_Stand], ende_vor: Optional[_Stand], ende_nach: Optional[_Stand],
                  jetzt: int) -> Zeitraum:
    """Ein Intervall aus den Randständen: ``a`` = Stand vor ``von``, ``f`` = erste Zeile ab ``von``, ``b`` = Stand
    vor ``bis``, ``nach_bis`` = erste Zeile ab ``bis``; ``ende_vor``/``ende_nach`` dasselbe am Ende der Messung
    (``bis``, beim laufenden Zeitraum das Soll-Ende)."""
    se = soll_ende(jetzt)
    laufend = bis > se
    ende = min(bis, se)
    erreicht = (b is not None and b.start_ts >= ende - _STUNDE) or nach_bis is not None
    ab_beginn = a is None and f is not None and (f.ha_beginn or f.teilung) and f.start_ts < bis
    if ab_beginn:
        a = _anfangsstand(f)               # die HA-Statistik beginnt im Zeitraum: Anfangsstand 0 wie HA
    elif a is None and f is not None and f.mqtt_beginn and f.start_ts < bis:
        a = f                              # R-D1: die MQTT-Quelle beginnt im Zeitraum — ihr erster Stand ist der Anfangsstand

    # Spannen über die beiden Ränder: die, in der `von` liegt, und die, in der das Ende (bis bzw. Soll-Ende) liegt.
    spannen: list[int] = []
    # Die Spanne über `von` zählt auch, wenn ihre Folgezeile erst nach `bis` liegt (der Zeitraum fällt ganz in die Lücke):
    # sonst nennte ein laufender Zeitraum, der am Soll-Ende beginnt, fünf Minuten lang still Δ 0 (Nachmessung E3, 2c).
    if a is not None and f is not None:
        spannen.append(f.start_ts - a.start_ts)
    if ende > von and ende_vor is not None and ende_nach is not None and ende_vor.ende < ende:
        spannen.append(ende_nach.start_ts - ende_vor.start_ts)
    rand = max(spannen) if spannen else None

    if a is not None:
        anfang = a
    elif f is not None and f.start_ts < bis:
        anfang = f
    else:
        anfang = None
    rechenbar = anfang is not None and b is not None and b.start_ts >= anfang.start_ts
    roh_delta = _brueckenwert(b) - _brueckenwert(anfang) if rechenbar else None
    ohne_zeile = _vor_der_grenze_ohne_zeile(a, f, b, laufend)

    if b is None:
        grund = GRUND_KEINE_ZEILE          # kein Stand im oder vor dem Zeitraum
    elif a is None:
        grund = GRUND_BEGINNT_NACH_VON
    elif not erreicht or ohne_zeile:
        grund = GRUND_ENDET_VOR_BIS
    elif rand is not None and rand > bis - von:
        grund = GRUND_FEINER_ALS_SPANNE
    else:
        grund = None
    voll = grund is None
    return Zeitraum(
        key=k.key, art=k.art, einheit=k.einheit, von=von, bis=bis,
        delta=roh_delta if voll else None,
        teil_delta=None if voll else roh_delta,
        gedeckt_von=anfang.ende if rechenbar else None,
        gedeckt_bis=b.ende if rechenbar else None,
        rand_spanne=rand, voll=voll, grund=grund, laufend=laufend,
        wert_von=_kanalwert(k.art, anfang) if rechenbar else None,
        wert_bis=_kanalwert(k.art, b) if rechenbar else None,
        traegt_zeile=b is not None and b.start_ts >= von and not ohne_zeile,
    )


# ── zeitraum / reihe ────────────────────────────────────────────────────────


async def reihe_stapel(
    db: AsyncSession, kanaele: Sequence[Kanal], grenzen: Sequence[int], *, jetzt: Optional[int] = None,
) -> dict[str, list[Zeitraum]]:
    """Je Kanal je Intervall ``[g_i, g_i+1)`` ein ``Zeitraum`` — über die n+1 Randstände (und, liegt das Soll-Ende
    mitten in einem Intervall, einen weiteren dort), EINE Anweisung gesamt."""
    g = _pruefe_grenzen(grenzen)
    _nur_mengen(kanaele)
    if not kanaele:
        return {}
    jetzt = _jetzt(jetzt)
    se = soll_ende(jetzt)
    punkte = sorted(set(g) | ({se} if g[0] < se < g[-1] else set()))
    vor, nach = await _randstaende_mit_regel_null(db, kanaele, punkte, se)
    out: dict[str, list[Zeitraum]] = {}
    for k in kanaele:
        liste = []
        for j in range(len(g) - 1):
            von, bis = g[j], g[j + 1]
            ende = min(bis, se)
            liste.append(_zeitraum_aus(
                k, von, bis, vor.get((k.id, von)), nach.get((k.id, von)), vor.get((k.id, bis)),
                nach.get((k.id, bis)), vor.get((k.id, ende)), nach.get((k.id, ende)), jetzt,
            ))
        out[k.key] = liste
    return out


async def reihe(db: AsyncSession, kanal: Kanal, grenzen: Sequence[int], *, jetzt: Optional[int] = None) -> list[Zeitraum]:
    return (await reihe_stapel(db, [kanal], grenzen, jetzt=jetzt))[kanal.key]


async def zeitraum_stapel(
    db: AsyncSession, kanaele: Sequence[Kanal], von: int, bis: int, *, jetzt: Optional[int] = None,
) -> dict[str, Zeitraum]:
    """Δ und Abdeckung über ``[von, bis)`` für mehrere Kanäle — eine Anweisung, gleich welche Länge."""
    return {key: liste[0] for key, liste in (await reihe_stapel(db, kanaele, [von, bis], jetzt=jetzt)).items()}


async def zeitraum(db: AsyncSession, kanal: Kanal, von: int, bis: int, *, jetzt: Optional[int] = None) -> Zeitraum:
    return (await zeitraum_stapel(db, [kanal], von, bis, jetzt=jetzt))[kanal.key]


async def zeitraeume_stapel(
    db: AsyncSession, kanaele: Sequence[Kanal], fenster: Sequence[tuple[int, int]], *, jetzt: Optional[int] = None,
) -> dict[str, list[Zeitraum]]:
    """Je Kanal je Fenster ``(von, bis)`` ein ``Zeitraum`` — die Fenster dürfen sich überlappen oder Lücken lassen
    (Sensorwechsel S2, B-5: Tage mit verschiedenem Tagesfenster in einem Bereich). Dieselbe Regel wie ``zeitraum``,
    EINE Anweisung für alle Randstände."""
    _nur_mengen(kanaele)
    if not kanaele or not fenster:
        return {}
    for von, bis in fenster:
        _pruefe_grenzen([von, bis])
    jetzt = _jetzt(jetzt)
    se = soll_ende(jetzt)
    punkte = sorted({t for von, bis in fenster for t in (von, bis, min(bis, se))})
    vor, nach = await _randstaende_mit_regel_null(db, kanaele, punkte, se)
    return {k.key: [_zeitraum_aus(
        k, von, bis, vor.get((k.id, von)), nach.get((k.id, von)), vor.get((k.id, bis)), nach.get((k.id, bis)),
        vor.get((k.id, min(bis, se))), nach.get((k.id, min(bis, se))), jetzt) for von, bis in fenster] for k in kanaele}


# ── stunden ─────────────────────────────────────────────────────────────────

_STUNDEN_SQL = f"""
WITH k(kid, art) AS (
    SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]') FROM json_each(:kanaele)
), r AS (
    SELECT k.kid, k.art,
        (SELECT MAX(s.start_ts) FROM kanal_statistik s WHERE s.kanal_id = k.kid AND s.start_ts < :von
            AND {_wert_sql('s')} IS NOT NULL) AS vor_ts,
        (SELECT MIN(s.start_ts) FROM kanal_statistik s WHERE s.kanal_id = k.kid AND s.start_ts >= :bis
            AND {_wert_sql('s')} IS NOT NULL) AS nach_ts
    FROM k
)
SELECT r.kid, r.nach_ts, s.start_ts, {_wert_sql('s', 'r.art')}, s.familie, {_offset_sql('r.kid', 's.start_ts')},
    CASE WHEN r.vor_ts IS NULL AND r.art = 'sum' AND s.start_ts IS NOT NULL THEN {_randbeginn_sql('r.kid', 's.start_ts')} END
FROM r LEFT JOIN kanal_statistik s ON s.kanal_id = r.kid AND s.start_ts >= COALESCE(r.vor_ts, :von)
    AND s.start_ts < :bis AND {_wert_sql('s', 'r.art')} IS NOT NULL
ORDER BY r.kid, s.start_ts
"""


def _stundenwerte(im: Sequence[tuple], vor: Optional[tuple], ist_sum: bool) -> list[Stundenwert]:
    """Die belegten Stunden aus den Zeilen ``(ts, roh, familie, offset)``: ``change`` = Wert minus voriger Stand (auch
    ``vor``, der Stand vor dem Bereich), ``spanne`` = Abstand zum vorigen Stand. Je Kanal eine Schleife — die Art und der
    vorige Stand werden einmal gehalten statt je Zeile neu gelesen (Laufzeit, E-S5-1b; dieselben Werte)."""
    werte: list[Stundenwert] = []
    anhaengen = werte.append
    ohne_vorigen = vor is None
    v_ts, v_wert = (0, 0.0) if ohne_vorigen else (vor[0], vor[1] + vor[3])
    for ts, roh, familie, off in im:
        wert = roh + off
        if ohne_vorigen:
            anhaengen(Stundenwert(ts, None, wert if ist_sum else roh, familie, None))
            ohne_vorigen = False
        else:
            anhaengen(Stundenwert(ts, wert - v_wert, wert if ist_sum else roh, familie, ts - v_ts))
        v_ts, v_wert = ts, wert
    return werte


async def stunden_stapel(
    db: AsyncSession, kanaele: Sequence[Kanal], von: int, bis: int, *, jetzt: Optional[int] = None,
) -> dict[str, Stunden]:
    """Zuwachs je belegter Stunde in ``[von, bis)`` für mehrere Kanäle — eine Anweisung.

    HAs ``change``: der Zuwachs einer Zeile ist ihr Wert minus der vorige Stand (auch vor ``von``). Fehlt eine Zeile,
    hat die Stunde keinen Eintrag, und ihre Menge steht in der nächsten belegten Stunde, die dann ihre ``spanne``
    (> 3600) trägt. Abdeckung (a)/(b) wie ``zeitraum``; eine Stunde mit großer Spanne bleibt stehen und nennt sie.
    """
    _nur_mengen(kanaele)
    if not kanaele:
        return {}
    if bis <= von:
        raise ValueError(f"leerer Zeitraum: [{von}, {bis})")
    jetzt = _jetzt(jetzt)
    se = soll_ende(jetzt)
    res = await db.execute(text(_STUNDEN_SQL), {"kanaele": _kanal_json(kanaele), "von": von, "bis": bis})
    zeilen: dict[int, list] = {k.id: [] for k in kanaele}
    nach_ts: dict[int, Optional[int]] = {}
    beginn: dict[int, int] = {}
    mqtt_beginn: dict[int, int] = {}
    teilung: dict[int, int] = {}
    for kid, n_ts, ts, roh, familie, off, art_beginn in res.all():
        nach_ts[kid] = n_ts
        if ts is not None:
            zeilen[kid].append((int(ts), float(roh), familie, float(off or 0.0)))
            if art_beginn == BEGINN_HA:
                beginn[kid] = int(ts)
            elif art_beginn == BEGINN_MQTT:
                mqtt_beginn[kid] = int(ts)
            elif art_beginn == BEGINN_TEILUNG:
                teilung[kid] = int(ts)
    for k in kanaele:      # Nachtrag N4: die erste Zeile des Kanals im Bereich (kein Stand davor), Ausnahme im Lauf
        z0 = zeilen[k.id][0] if zeilen[k.id] else None
        if z0 is not None and z0[0] >= von and k.id not in beginn and k.id not in teilung \
                and _ab_erstem(k.id, k.art, None) == BEGINN_MQTT:
            mqtt_beginn.setdefault(k.id, z0[0])
    await _stunden_mit_regel_null(db, kanaele, zeilen, nach_ts, von, bis, se)
    out: dict[str, Stunden] = {}
    for k in kanaele:
        vor, im = _vor_und_zeilen(zeilen[k.id], von, beginn.get(k.id), teilung.get(k.id))
        werte = _stundenwerte(im, vor, k.art == ART_SUM)
        laufend = bis > se
        ende = min(bis, se)
        letzte = im[-1][0] if im else (vor[0] if vor else None)
        erreicht = (letzte is not None and letzte >= ende - _STUNDE) or nach_ts.get(k.id) is not None
        spannen = [w.spanne for w in werte if w.spanne is not None]
        if letzte is not None and nach_ts.get(k.id) is not None and letzte + _STUNDE < bis:
            spannen.append(nach_ts[k.id] - letzte)
        ab_mqtt_beginn = vor is None and im and mqtt_beginn.get(k.id) == im[0][0]   # R-D1: erster MQTT-Stand im Bereich
        if vor is None and not im:
            grund = GRUND_KEINE_ZEILE
        elif vor is None and not ab_mqtt_beginn:
            grund = GRUND_BEGINNT_NACH_VON
        elif not erreicht:
            grund = GRUND_ENDET_VOR_BIS
        else:
            grund = None
        anfang = vor if vor is not None else (im[0] if im else None)
        out[k.key] = Stunden(
            key=k.key, art=k.art, einheit=k.einheit, von=von, bis=bis, werte=werte,
            gedeckt_von=anfang[0] + _STUNDE if anfang else None,
            gedeckt_bis=letzte + _STUNDE if letzte is not None else None,
            groesste_spanne=max(spannen) if spannen else None,
            voll=grund is None, grund=grund, laufend=laufend,
        )
    return out


def _vor_und_zeilen(z: list, von: int, ha_beginn: Optional[int], teilung: Optional[int]) -> tuple[Optional[tuple], list]:
    """``stunden_stapel``: der Stand vor ``von`` und die Zeilen im Bereich. Ohne Stand davor gilt an der ersten Zeile einer
    HA-Statistik der Anfangsstand 0 (``_ha_beginn_sql``), an der ersten Zeile nach einer Teilung der Kanalwert 0 (Teil 2t,
    ``_teilung_sql``: Rohwert ``−offset``)."""
    vor = z[0] if z and z[0][0] < von else None
    im = z[1:] if vor is not None else z
    if vor is None and im and ha_beginn == im[0][0]:
        vor = (im[0][0] - _STUNDE, 0.0, im[0][2], im[0][3])
    elif vor is None and im and teilung == im[0][0]:
        vor = (im[0][0] - _STUNDE, -im[0][3], im[0][2], im[0][3])
    return vor, im


async def _stunden_mit_regel_null(db: AsyncSession, kanaele: Sequence[Kanal], zeilen: dict, nach_ts: dict, von: int, bis: int,
                                  se: int) -> None:
    """``stunden_stapel``: die Zeilen eines Kanals mit Spanne der Regel-Null (K1 «Keine», Abschnitt 2i) wie ein stehender
    Zähler (``kanal/regel_null.stunden_zeilen``); der Stand vor der Grenze kommt aus ``_randstaende``. Ohne Spanne nichts."""
    from backend.services.kanal import regel_null

    spannen = await regel_null.spannen_je_kanal(db, kanaele)
    if not spannen:
        return
    mit = [k for k in kanaele if k.id in spannen]
    vor, _nach = await _randstaende(db, mit, sorted({g - _STUNDE for sp in spannen.values() for g, _e in sp}))
    for k in mit:
        for g, e in spannen[k.id]:
            z, gedacht_nach = regel_null.stunden_zeilen(zeilen[k.id], vor.get((k.id, g - _STUNDE)), g, e, von, bis, se)
            zeilen[k.id] = z
            n = nach_ts.get(k.id)
            if gedacht_nach is not None and (n is None or n >= g - _STUNDE):
                nach_ts[k.id] = gedacht_nach
            elif n is not None and g - _STUNDE <= n and (e is None or n < e - _STUNDE):
                nach_ts[k.id] = None


# ── Zuwachs je (Wochentag, Uhrstunde) — die Gewichte eines Zeitfenster-Tarifs (HA-Bauform E4f) ──────────────────

_ZELLEN_SQL = f"""
WITH w0(kid, vz, mi, von, bis) AS (
    SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]'), json_extract(value, '$[2]'),
           json_extract(value, '$[3]'), json_extract(value, '$[4]') FROM json_each(:wahl)
), w AS (
    SELECT w0.*, (SELECT MIN(s1.start_ts) FROM kanal_statistik s1 WHERE s1.kanal_id = w0.kid) AS erste FROM w0
), z AS (
    SELECT w.kid, w.vz, w.mi, w.von, s.start_ts AS ts, s.sum AS roh,
        s.sum + COALESCE({_offset_sql('w.kid', 's.start_ts')}, 0) AS wert,
        CASE WHEN s.start_ts = w.erste THEN {_randbeginn_sql('w.kid', 's.start_ts')} END AS beginn
    FROM w JOIN kanal_statistik s ON s.kanal_id = w.kid
        AND s.start_ts >= COALESCE((SELECT MAX(s2.start_ts) FROM kanal_statistik s2 WHERE s2.kanal_id = w.kid
                                    AND s2.start_ts < w.von AND s2.sum IS NOT NULL), w.von)
        AND s.start_ts < w.bis AND s.sum IS NOT NULL
), d AS (
    SELECT mi, von, ts, vz * (wert - COALESCE(LAG(wert) OVER (PARTITION BY mi, kid ORDER BY ts),
                                              CASE beginn WHEN '{BEGINN_HA}' THEN wert - roh
                                                  WHEN '{BEGINN_TEILUNG}' THEN 0.0 END)) AS ch FROM z
), h AS (
    SELECT mi, ts, SUM(ch) AS kwh FROM d WHERE ts >= von AND ch IS NOT NULL GROUP BY mi, ts
)
SELECT mi, CAST(strftime('%w', ts, 'unixepoch', 'localtime') AS INTEGER),
       CAST(strftime('%H', ts, 'unixepoch', 'localtime') AS INTEGER), SUM(MAX(0.0, kwh))
FROM h GROUP BY 1, 2, 3
"""


async def zellen_stapel(
    db: AsyncSession, wahl: Sequence[tuple[Kanal, float, int, int, int]],
) -> dict[int, list[tuple[int, int, float]]]:
    """Der Zuwachs je (Wochentag, Uhrstunde) mehrerer Zeiträume in EINER Anweisung — die Gewichte, mit denen ein
    Zeitfenster-Tarif (HT/NT) einen Monat bewertet (``strompreis_aggregator.wirksamer_arbeitspreis_cent``).

    ``wahl``: je Eintrag ``(kanal, vorzeichen, zeitraum_nr, von, bis)``. Je Zeitraum und Stunde mit Zeile wird wie
    ``stunden`` der Zuwachs gebildet (HAs ``change``, auch über den Stand vor ``von``; ``sum + offset``), über die
    Kanäle des Zeitraums mit Vorzeichen summiert, auf 0 geklemmt und nach (Wochentag, Uhrstunde) der STUNDE (Beginn,
    örtliche Zeit der Prozesszone — wie ``datetime.fromtimestamp``) zusammengefasst. Nur Mengen-Kanäle (``sum``). Die erste
    Zeile einer HA-Statistik zählt wie in ``stunden`` ab dem Anfangsstand 0 (``_ha_beginn_sql``).

    Returns: ``{zeitraum_nr: [(wochentag, stunde, kWh), …]}`` — ``wochentag`` wie ``datetime.weekday()`` (0 = Montag).
    """
    if not wahl:
        return {}
    for kn, *_ in wahl:
        if kn.art != ART_SUM:
            raise ValueError(f"Kanal {kn.key}: Zellen nur für Mengen-Kanäle (sum)")
    res = await db.execute(text(_ZELLEN_SQL), {"wahl": json.dumps(
        [[kn.id, float(vz), int(mi), int(von), int(bis)] for kn, vz, mi, von, bis in wahl])})
    out: dict[int, list[tuple[int, int, float]]] = {}
    for mi, w_sqlite, stunde, kwh in res.all():
        out.setdefault(int(mi), []).append(((int(w_sqlite) + 6) % 7, int(stunde), float(kwh or 0.0)))
    return out


async def stunden(db: AsyncSession, kanal: Kanal, von: int, bis: int, *, jetzt: Optional[int] = None) -> Stunden:
    return (await stunden_stapel(db, [kanal], von, bis, jetzt=jetzt))[kanal.key]


# ── Zuwachs je Stunde, schlank (N-799: die Fenster-Lesestelle des Erfassungs-Stillstands) ──────────────────────────

_DELTAS_SQL = f"""
WITH k(kid) AS (SELECT value FROM json_each(:kanaele)), r AS (
    SELECT k.kid, (SELECT MAX(s.start_ts) FROM kanal_statistik s WHERE s.kanal_id = k.kid AND s.start_ts < :von
                   AND s.sum IS NOT NULL) AS vor_ts FROM k
)
SELECT r.kid, s.start_ts, s.sum, CASE WHEN r.vor_ts IS NULL THEN {_randbeginn_sql('r.kid', 's.start_ts')} END
FROM r JOIN kanal_statistik s ON s.kanal_id = r.kid
    AND s.start_ts >= COALESCE(r.vor_ts, :von) AND s.start_ts < :bis AND s.sum IS NOT NULL
ORDER BY r.kid, s.start_ts
"""


async def deltas_stapel(db: AsyncSession, kanaele: Sequence[Kanal], von: int,
                        bis: int) -> dict[str, list[tuple[int, Optional[float], Optional[int]]]]:
    """Je Mengen-Kanal und belegter Stunde in ``[von, bis)`` ``(start_ts, change, spanne)`` — **dieselben Zahlen wie**
    ``stunden_stapel`` (HAs ``change`` auch über den Stand vor ``von``, ``sum + offset`` der geltenden Quelle, Spanne =
    Abstand zum vorigen Stand; ``change``/``spanne`` ``None`` ohne vorigen Stand), aber als Tupel und ohne Abdeckung:
    die Fenster-Lesestelle des Erfassungs-Stillstands (``kanal/stillstand.py``) liest Monate über mehrere Zähler, und je
    Zeile ein ``Stundenwert`` samt Offset-Unterabfrage kostete dort die Hälfte der Laufzeit. Zwei Anweisungen (Stände,
    Quellen-Offsets); Gleichheit mit ``stunden_stapel`` hält ``test_n799_stillstand_lesestelle.py`` fest."""
    _nur_mengen(kanaele)
    mengen = [k for k in kanaele if k.art == ART_SUM]
    if not mengen or bis <= von:
        return {}
    ids = json.dumps([k.id for k in mengen])
    offsets: dict[int, tuple[list[int], list[float]]] = {}
    for kid, ab, off in (await db.execute(text(
            'SELECT kanal_id, gueltig_ab, "offset" FROM kanal_quelle WHERE kanal_id IN (SELECT value FROM '
            'json_each(:kanaele)) ORDER BY kanal_id, gueltig_ab'), {"kanaele": ids})).all():
        ts_l, off_l = offsets.setdefault(int(kid), ([], []))
        ts_l.append(int(ab))
        off_l.append(float(off or 0.0))
    je: dict[int, list] = {k.id: [] for k in mengen}
    beginn: dict[int, int] = {}
    for kid, ts, roh, art in (await db.execute(text(_DELTAS_SQL), {"kanaele": ids, "von": von, "bis": bis})).all():
        je[int(kid)].append((int(ts), float(roh)))
        if art in (BEGINN_HA, BEGINN_TEILUNG):
            beginn[int(kid)] = (int(ts), art)
    return {k.key: _deltas(je[k.id], offsets.get(k.id), von, beginn.get(k.id)) for k in mengen}


def _deltas(zeilen: list[tuple[int, float]], offsets: Optional[tuple[list[int], list[float]]],
            von: int, beginn: Optional[tuple[int, str]] = None) -> list[tuple[int, Optional[float], Optional[int]]]:
    """``(start_ts, change, spanne)`` je Zeile ab ``von`` — die erste Zeile davor ist der Stand vor ``von``; ``beginn``:
    ``(start_ts, art)`` der ersten Zeile einer HA-Statistik (davor Anfangsstand 0, ``_ha_beginn_sql``) bzw. einer Teilung
    (davor Kanalwert 0, ``_teilung_sql``)."""
    from bisect import bisect_right

    out: list[tuple[int, Optional[float], Optional[int]]] = []
    v_ts: Optional[int] = None
    v_wert = 0.0
    for ts, roh in zeilen:
        off = 0.0
        if offsets:
            i = bisect_right(offsets[0], ts) - 1
            off = offsets[1][i] if i >= 0 else 0.0
        wert = roh + off
        if v_ts is None and beginn is not None and ts == beginn[0]:
            v_ts, v_wert = ts - _STUNDE, (off if beginn[1] == BEGINN_HA else 0.0)
        if ts >= von:
            out.append((ts, None, None) if v_ts is None else (ts, wert - v_wert, ts - v_ts))
        v_ts, v_wert = ts, wert
    return out


# ── mittel ──────────────────────────────────────────────────────────────────

def _naechste(op: str, wert: str, richtung: str) -> str:
    return (f"(SELECT x.start_ts FROM kanal_statistik x WHERE x.kanal_id = k.kid AND x.start_ts {op} {wert} "
            f"AND x.mean IS NOT NULL ORDER BY x.start_ts {richtung} LIMIT 1)")


_MITTEL_SQL = f"""
WITH k(kid) AS (SELECT value FROM json_each(:kanaele))
SELECT k.kid, COUNT(s.start_ts), MIN(s.start_ts), MAX(s.start_ts), AVG(s.mean), MIN(s.min), MAX(s.max),
    {_naechste('<', ':von', 'DESC')}, {_naechste('>=', ':bis', 'ASC')},
    {_naechste('<', ':ende', 'DESC')}, {_naechste('>=', ':ende', 'ASC')}
FROM k LEFT JOIN kanal_statistik s ON s.kanal_id = k.kid AND s.start_ts >= :von AND s.start_ts < :bis
    AND s.mean IS NOT NULL
GROUP BY k.kid
"""


async def mittel_stapel(
    db: AsyncSession, kanaele: Sequence[Kanal], von: int, bis: int, *, jetzt: Optional[int] = None,
) -> dict[str, Mittel]:
    """mean/min/max über ``[von, bis)`` für mehrere Mittelwert-Kanäle — EINE Anweisung (Aggregat über den
    Index-Bereich des Zeitraums, dazu die Nachbarzeilen an den Rändern). Wörtlich in ``kanal.einheit``; keine
    Umrechnung. Eine Mittelwert-Zeile ist ihre eigene Stunde: (a) heißt „eine Zeile bei oder vor ``von``", eine
    Spanne sind die fehlenden Stunden zwischen zwei Zeilen; ``rand_spanne`` meldet die über ``von`` und über das Ende."""
    for k in kanaele:
        if k.art != ART_MEAN:
            raise ValueError(f"Kanal {k.key}: Art {k.art} — mittel() gilt nur für Mittelwert-Kanäle")
    if not kanaele:
        return {}
    if bis <= von:
        raise ValueError(f"leerer Zeitraum: [{von}, {bis})")
    jetzt = _jetzt(jetzt)
    se = soll_ende(jetzt)
    laufend = bis > se
    ende = min(bis, se)
    zeilen = {r[0]: r[1:] for r in (await db.execute(text(_MITTEL_SQL), {
        "kanaele": json.dumps([k.id for k in kanaele]), "von": von, "bis": bis, "ende": ende,
    })).all()}
    out: dict[str, Mittel] = {}
    for k in kanaele:
        n, erste, letzte, m_mean, m_min, m_max, vor_ts, nach_ts, ende_vor, ende_nach = (
            zeilen.get(k.id) or (0, None, None, None, None, None, None, None, None, None))
        n = int(n or 0)
        # (a) eine Zeile bei oder vor `von`
        beginnt = (erste is not None and erste <= von) or vor_ts is not None
        spannen: list[int] = []
        f_von = erste if erste is not None else nach_ts          # erste Zeile ab `von`
        if vor_ts is not None and f_von is not None and f_von > von:
            spannen.append(f_von - vor_ts)                        # die Spanne, in der `von` liegt
        if ende > von and ende_vor is not None and ende_nach is not None and ende_vor + _STUNDE < ende:
            spannen.append(ende_nach - ende_vor)                  # die Spanne, in der das Ende liegt
        if not spannen and n >= 2:
            spannen.append(_STUNDE)                               # beide Ränder lückenlos
        rand = max(spannen) if spannen else None
        letzte_bekannt = max(x for x in (letzte, vor_ts, -1) if x is not None)
        erreicht = letzte_bekannt >= ende - _STUNDE or nach_ts is not None
        if not beginnt:
            grund = GRUND_KEINE_ZEILE if nach_ts is None else GRUND_BEGINNT_NACH_VON
        elif not erreicht:
            grund = GRUND_ENDET_VOR_BIS
        elif rand is not None and rand > bis - von:
            grund = GRUND_FEINER_ALS_SPANNE
        else:
            # Auch ein laufender Zeitraum, für den noch keine Stunde fällig ist: voll, aber ohne Mittel (0 Stunden).
            grund = None
        voll = grund is None
        out[k.key] = Mittel(
            key=k.key, einheit=k.einheit, von=von, bis=bis,
            mean=m_mean if voll else None, min=m_min if voll else None, max=m_max if voll else None,
            teil_mean=None if voll else m_mean, teil_min=None if voll else m_min,
            teil_max=None if voll else m_max,
            stunden=n,
            gedeckt_von=erste, gedeckt_bis=letzte + _STUNDE if letzte is not None else None,
            rand_spanne=rand, voll=voll, grund=grund, laufend=laufend,
        )
    return out


async def mittel(db: AsyncSession, kanal: Kanal, von: int, bis: int, *, jetzt: Optional[int] = None) -> Mittel:
    return (await mittel_stapel(db, [kanal], von, bis, jetzt=jetzt))[kanal.key]


# ── stundenmittel ───────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Stundenmittel:
    """Ein Mittelwert-Kanal je Stunde über ``[von, bis)`` — wörtlich, in der Einheit des Kanals."""

    key: str
    einheit: str
    von: int
    bis: int
    #: ``start_ts → (mean, min, max)`` je belegter Stunde. Eine Stunde ohne Zeile fehlt — keine Interpolation, kein
    #: Vortragen des letzten Werts (P4: eine Lücke ist eine Aussage).
    werte: dict[int, tuple[float, Optional[float], Optional[float]]]
    #: Zahl der belegten Stunden.
    stunden: int
    #: Zahl der Stunden ohne Zeile in ``[von, min(bis, Soll-Ende))`` — die Lücken im Inneren und an den Rändern.
    fehlende_stunden: int
    gedeckt_von: Optional[int]
    gedeckt_bis: Optional[int]
    #: (a)/(b) wie ``mittel``: eine Zeile bei oder vor ``von`` und eine, die das Ende erreicht.
    voll: bool
    grund: Optional[str]
    laufend: bool


_STUNDENMITTEL_SQL = f"""
WITH k(kid) AS (SELECT value FROM json_each(:kanaele))
SELECT k.kid, s.start_ts, s.mean, s.min, s.max,
    {_naechste('<', ':von', 'DESC')}, {_naechste('>=', ':bis', 'ASC')}
FROM k LEFT JOIN kanal_statistik s ON s.kanal_id = k.kid AND s.start_ts >= :von AND s.start_ts < :bis
    AND s.mean IS NOT NULL
ORDER BY k.kid, s.start_ts
"""


def _stundenmittel_aus(k: Kanal, von: int, bis: int, zeilen: list, vor_ts, nach_ts, jetzt: int) -> Stundenmittel:
    se = soll_ende(jetzt)
    ende = min(bis, se)
    werte = {int(ts): (float(m), mi, ma) for ts, m, mi, ma in zeilen}
    erste = min(werte) if werte else None
    letzte = max(werte) if werte else None
    beginnt = (erste is not None and erste <= von) or vor_ts is not None
    letzte_bekannt = max(x for x in (letzte, vor_ts, -1) if x is not None)
    erreicht = letzte_bekannt >= ende - _STUNDE or nach_ts is not None
    if not beginnt:
        grund = GRUND_KEINE_ZEILE if nach_ts is None and not werte else GRUND_BEGINNT_NACH_VON
    elif not erreicht:
        grund = GRUND_ENDET_VOR_BIS
    else:
        grund = None
    soll = max(0, (ende - von + _STUNDE - 1) // _STUNDE) if ende > von else 0
    belegt_bis_ende = sum(1 for ts in werte if ts < ende)
    return Stundenmittel(
        key=k.key, einheit=k.einheit, von=von, bis=bis, werte=werte, stunden=len(werte),
        fehlende_stunden=max(0, soll - belegt_bis_ende),
        gedeckt_von=erste, gedeckt_bis=letzte + _STUNDE if letzte is not None else None,
        voll=grund is None, grund=grund, laufend=bis > se,
    )


async def stundenmittel_stapel(
    db: AsyncSession, kanaele: Sequence[Kanal], von: int, bis: int, *, jetzt: Optional[int] = None,
) -> dict[str, Stundenmittel]:
    """mean/min/max je Stunde in ``[von, bis)`` für mehrere Mittelwert-Kanäle — EINE Anweisung (die Zeilen des
    Index-Bereichs, dazu die Nachbarzeilen an den Rändern). Wörtlich in ``kanal.einheit``; keine Umrechnung, keine
    Interpolation. Abdeckung (a)/(b) wie ``mittel_stapel``."""
    for k in kanaele:
        if k.art != ART_MEAN:
            raise ValueError(f"Kanal {k.key}: Art {k.art} — stundenmittel() gilt nur für Mittelwert-Kanäle")
    if not kanaele:
        return {}
    if bis <= von:
        raise ValueError(f"leerer Zeitraum: [{von}, {bis})")
    jetzt = _jetzt(jetzt)
    zeilen: dict[int, list] = {k.id: [] for k in kanaele}
    rand: dict[int, tuple] = {}
    for kid, ts, m, mi, ma, vor_ts, nach_ts in (await db.execute(text(_STUNDENMITTEL_SQL), {
        "kanaele": json.dumps([k.id for k in kanaele]), "von": von, "bis": bis,
    })).all():
        rand[kid] = (vor_ts, nach_ts)
        if ts is not None:
            zeilen[kid].append((ts, m, mi, ma))
    return {k.key: _stundenmittel_aus(k, von, bis, zeilen[k.id], *rand.get(k.id, (None, None)), jetzt)
            for k in kanaele}


__all__ = [
    "GRUND_BEGINNT_NACH_VON", "GRUND_ENDET_VOR_BIS", "GRUND_FEINER_ALS_SPANNE", "GRUND_KEIN_KANAL",
    "GRUND_KEINE_ZEILE", "Mittel", "SCHREIBVERZUG_S", "Stunden", "Stundenmittel", "Stundenwert", "Zeitraum",
    "kanaele_laden", "mittel", "mittel_stapel", "reihe", "reihe_stapel", "soll_ende", "stunden", "stunden_stapel",
    "stundenmittel_stapel", "zeitraum", "zeitraum_stapel", "zellen_stapel",
]
