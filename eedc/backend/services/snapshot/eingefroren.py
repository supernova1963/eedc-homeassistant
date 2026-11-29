"""«Ein Sensor je Feld», L4 — **der Tagesweg eines eingefrorenen Felds** (Auftrag `auftrag-bau-ein-sensor-je-feld-2026-11-24.md`,
Abschnitt 1; gemessen in Abschnitt 0, Bericht `BAU-EIN-SENSOR-JE-FELD-2026-11-24.md` Teil 0, 0.2 und 0.3).

Ein Feld ist an einem Tag **eingefroren**, wenn für mindestens einen Slot die Zeile «Quelle gewechselt» des Einzugs
(``zuordnung_wechsel/einzug.py``) die Art ``eingefroren`` als Quelle davor nennt (``zeitpunkt.quelle_am``; Slot ``h`` = Stand um
``datum`` + ``h`` Stunden). In diesen Slots liest der Tagesweg das Feld aus den **gespeicherten Stundenwerten** — dem Kanal
(``kanal/bilanz_adapter.KanalAlsHaQuelle``, derselbe HA-Leser über Kanalzeilen), und deckt der Kanal keinen eingefrorenen Slot, aus
den Ständen (``snapshot.aggregator.slots_aus_staenden``); in den übrigen Slots aus Home Assistant (der zugeordnete Sensor). Die
anderen Felder des Tags bleiben auf dem HA-Weg. Es entsteht keine Rechnung: die Slots gehen in dieselbe Tagestabelle
(``tages_tabelle.baue_tagestabelle``).

**Rückhalt (Entscheid Master nach Abschnitt 0, 0.3 Option a):** hat ein eingefrorenes Feld an einem Tag für seine eingefrorenen
Slots weder Kanalzeilen noch Stände, wird der Tag **nicht** neu gebildet — die Stundenzeile speichert keine Energie je Feld,
nur je Kategorie; ohne diese Quellen ginge der behaltene Wert verloren (gemessen 31,68 → «—»). **H19 (Master nach Teil 2c):**
nur, wenn die Tageszeile für das Ziel des Felds einen Wert trägt — sonst geht nichts verloren, der Tag wird neu gebildet und das
Feld bleibt ohne Wert (``_mit_tageswert``). ``tag_bleibt`` sagt es dem
Tagesweg (``aggregate_day``), die Werkbank nennt den Satz ``SATZ_TAG_BLEIBT`` mit dem Lösungsweg. Eine Lücke im Kanal in
eingefrorener Zeit rechnet wie HAs Lückenregel (Menge in der nächsten belegten Stunde) — wie an jedem Kanal-Tag.

Schwesterdateien: ``lts_aggregator.py`` (hängt die Slots ein), ``zuordnung_wechsel/einzug.py`` (setzt die Zeile).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

_SLOTS = range(24)

#: Anwender-Satz, wenn ein Tag stehen bleibt (Werkbank, Hintergrund-Lauf).
SATZ_TAG_BLEIBT = (
    "Der Tag bleibt unverändert: für {felder} hat eedc an diesem Tag behaltene Werte aus der Zeit vor dem zugeordneten Sensor, "
    "aber keine gespeicherten Stundenwerte mehr, aus denen der Tag neu gebildet werden könnte. Die gespeicherten Tages- und "
    "Stundenwerte bleiben deshalb stehen. " + "{loesung}"
)
#: Abschnitt 4a (H47): der Lösungsweg mit dem Namen der Operation, wie die Werkbank sie zeigt (Einstellungen, Daten,
#: Energieprofil-Pflege, Reparatur-Werkbank; die Vorschau nennt sie «Behaltene Werte löschen»).
SATZ_LOESUNG_BEHALTENE = (
    "Lösungsweg: in der Reparatur-Werkbank die Operation «Werte vor dem Sensorbeginn verwerfen» für dieses Feld ausführen (die "
    "Vorschau nennt sie «Behaltene Werte löschen») — danach gilt der zugeordnete Sensor, soweit Home Assistant für ihn "
    "Statistik führt."
)


#: Abschnitt 2k (N3): Vermerk des Einzugs in ``vorher`` seiner Zeile — die Tageszeile des Tags von T1 trug VOR dem Einzug keinen
#: Wert für das Feld (``zuordnung_wechsel/einzug._tag_von_t1_ohne_wert``). Ohne Vermerk (Zeilen von «Keine», ältere) gilt H19.
MARKE_TAG_T1_OHNE_WERT = "tag_von_t1_ohne_wert"


class TagBleibtEingefroren(RuntimeError):
    """Die Werkbank (``Source.MANUAL_REPAIR``) bildet den Tag nicht neu — der Satz nennt Grund und Lösungsweg. ``vermerk``
    (Nachtrag N7, Q2): die gehaltenen Felder des Rückhalts (``gehaltene_tage.vermerke``) — die Sperre schreibt sie nach dem
    Zurücknehmen ihres Savepoints erneut."""

    def __init__(self, satz: str, vermerk: Optional[dict] = None):
        super().__init__(satz)
        self.vermerk = vermerk or {}


@dataclass(frozen=True)
class Eingefroren:
    """Ein eingefrorenes Feld an einem Tag: die eingefrorenen Slots und die Entität des zugeordneten Sensors (für die übrigen)."""

    sensor_key: str
    slots: frozenset[int]
    ha_eid: Optional[str]


def _ist_eingefroren(antwort) -> bool:
    from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN

    return isinstance(antwort, dict) and antwort.get("art") == ART_EINGEFROREN


def eingefrorene_slots(liste, datum: date) -> frozenset[int]:
    """Die Slots des Tags, deren Stand vor dem Übergang einer Zeile der Art ``eingefroren`` liegt."""
    from backend.services.zuordnung_wechsel.zeitpunkt import quelle_am

    if not liste:
        return frozenset()
    null = datetime.combine(datum, datetime.min.time())
    return frozenset(h for h in _SLOTS if _ist_eingefroren(quelle_am(liste, null + timedelta(hours=h))))


async def schluessel_mit_zeile(db: AsyncSession, anlage_id: int) -> dict[str, list]:
    """Die Schlüssel der Anlage mit einer gültigen Zeile der Art ``eingefroren`` und ihre Zeilen (``lade_wechsel``)."""
    from backend.services.zuordnung_wechsel.zeitpunkt import lade_wechsel

    wechsel = await lade_wechsel(db, anlage_id)
    return {k: liste for k, liste in (wechsel or {}).items()
            if any(w.aufgehoben_durch is None and _ist_eingefroren(w.vorher) for w in liste)}


async def trenne(db: AsyncSession, anlage_id: int, datum: date, eintraege: list) -> tuple[list, dict[str, Eingefroren]]:
    """Die Auswahl des Tags: ein Feld mit einem eingefrorenen Slot steht mit ``schluessel`` = ``sensor_key`` darin (gelesen aus
    den gespeicherten Stundenwerten), jedes andere unverändert. Returns ``(eintraege, {sensor_key: Eingefroren})``."""
    import dataclasses

    from backend.services.snapshot.feld_bis_grenze import null_slots

    zeilen = await schluessel_mit_zeile(db, anlage_id)
    if not zeilen:
        return eintraege, {}
    aus: dict[str, Eingefroren] = {}
    neu = []
    for e in eintraege:
        # K1 «Keine», Abschnitt 2i: die Slots nach der Grenze kommen ebenfalls aus dem Gespeicherten — dort steht der Zähler
        # (Regel-Null der Lese-Schicht, ``feld_bis_grenze.null_spannen``), nie aus Home Assistant.
        es = eingefrorene_slots(zeilen.get(e.sensor_key), datum) | null_slots(zeilen.get(e.sensor_key), datum)
        if not es:
            neu.append(e)
            continue
        ha_eid = e.schluessel if e.schluessel != e.sensor_key else None
        aus.setdefault(e.sensor_key, Eingefroren(e.sensor_key, es, ha_eid))
        neu.append(dataclasses.replace(e, schluessel=e.sensor_key))
    return neu, aus


async def kanal_slots(db: AsyncSession, anlage_id: int, key: str, datum: date) -> dict[int, tuple[float, int]]:
    """Die Slots ``{h: (menge, n)}`` des Kanals ``key`` im Fenster des Bestandstags — der unveränderte HA-Leser über die
    Kanalzeilen (``KanalAlsHaQuelle``). ``{}``: kein Mengen-Kanal oder keine Zeile im Fenster."""
    from backend.core.berechnungen.slot_konvention import tagesfenster_start_ts
    from backend.models.kanal import ART_SUM
    from backend.services.kanal.bilanz_adapter import KanalAlsHaQuelle, _zeilen_laden
    from backend.services.kanal.fenster import tagesfenster
    from backend.services.kanal.lesen import kanaele_laden

    k = (await kanaele_laden(db, anlage_id, [key])).get(key)
    if k is None or k.art != ART_SUM:
        return {}
    zeilen = await _zeilen_laden(db, [k], tagesfenster_start_ts(datum)[0], tagesfenster(datum)[1], jetzt=None)
    if not zeilen.get(key):
        return {}
    return _slots_aus_kanalzeilen(KanalAlsHaQuelle(zeilen), key, datum)


def _slots_aus_kanalzeilen(quelle, key: str, datum: date) -> dict[int, tuple[float, int]]:
    """Die Slot-Tabelle aus schon geladenen Kanalzeilen — reine Rechnung im Speicher, kein Abruf aus Home Assistant
    (deshalb synchron; der Wächter ``test_ha_last_und_index`` zählt nur Recorder-Aufrufe in async-Funktionen)."""
    reihe = quelle.get_hourly_slots_for_day([key], datum).get(key)
    return {h: (s.delta, s.n) for h, s in reihe.slots.items()} if reihe is not None else {}


def _gedeckt(slots: dict) -> set[int]:
    """Die Stunden, die belegte Slots ``{h: (menge, n)}`` tragen — ein Slot mit Spanne ``n`` trägt ``h − n + 1 … h`` (die
    Menge einer Lücke steht im nächsten belegten Slot, HAs Lückenregel)."""
    return {g for h, (_m, n) in slots.items() for g in range(h - max(int(n or 1), 1) + 1, h + 1)}


def kanal_traegt(ks: dict, slots: frozenset[int], null: frozenset[int]) -> bool:
    """Abschnitt 2q (P4), Teil 2t (Q2): trägt der Kanal die eingefrorenen Slots allein? — jeder Slot des Felds außerhalb der
    Regel-Null (``null``) liegt in einem belegten Kanal-Slot (``_gedeckt``)."""
    return (slots - null) <= _gedeckt(ks)


async def gespeicherte_slots(db: AsyncSession, anlage, datum: date, ef: Eingefroren) -> tuple[dict[int, tuple[float, int]], str]:
    """Die eingefrorenen Slots eines Felds aus dem Gespeicherten. Returns ``(slots, herkunft)`` — ``herkunft`` ``kanal``
    (nur Kanalzeilen) · ``staende`` (nur Stand-Paare) · ``gemischt`` (beides) · ``keine``.

    **Teil 2t (Q2 der Nachmessung 5) — je Stunde gilt, was gespeichert ist:** die Kanalzeile, sonst das Stand-Paar. Trägt der
    Kanal alle Slots des Felds außerhalb der Regel-Null (``kanal_traegt``), gilt er allein; sonst füllen die Stände genau die
    Stunden, die kein Kanal-Slot trägt (``_gedeckt``; ein Stand-Slot, dessen Spanne eine Kanal-Stunde berührt, zählt nicht —
    nichts doppelt). Bis 2s galt «Kanal, sonst Stände» je Feld und Tag: trug der Kanal einen Teil der Stunden, fehlten die
    übrigen (Nachmessung 5: Netzbezug 29.10. 5,02 statt 12,86). Die Slots der Regel-Null (``feld_bis_grenze.null_slots``)
    liefert die Lese-Schicht auch ohne Kanalzeile (der Zähler steht)."""
    from backend.services.snapshot.aggregator import slots_aus_staenden
    from backend.services.snapshot.boundary_range import BoundaryRange
    from backend.services.snapshot.feld_bis_grenze import null_slots
    from backend.services.snapshot.keys import QUELLE_EINGEFROREN_ENERGY, QUELLE_KEINE_ENERGY, extract_quellen_energy

    ks = {h: v for h, v in (await kanal_slots(db, anlage.id, ef.sensor_key, datum)).items() if h in ef.slots}
    if ks and kanal_traegt(ks, ef.slots, null_slots((await schluessel_mit_zeile(db, anlage.id)).get(ef.sensor_key), datum)):
        return ks, "kanal"
    quellen = extract_quellen_energy(anlage)
    if (quellen.get(ef.sensor_key) or (None, None))[0] == QUELLE_KEINE_ENERGY:     # K1: das Gespeicherte eines Felds
        quellen = {**quellen, ef.sensor_key: (QUELLE_EINGEFROREN_ENERGY, None)}    # auf «Keine», nie geheilt
    st, _reset = await slots_aus_staenden(db, anlage.id, ef.sensor_key, None, BoundaryRange.for_hourly_slots(datum),
                                          quellen)
    belegt = _gedeckt(ks)
    st = {h: v for h, v in st.items() if h in ef.slots and not (_gedeckt({h: v}) & belegt)}
    return {**st, **ks}, ("gemischt" if st and ks else "staende" if st else "kanal" if ks else "keine")


def mit_slot_von_t1(ef: Eingefroren) -> Eingefroren:
    """Entscheid H10: der Slot, in dem T1 liegt (der erste nach den eingefrorenen), kommt für das Feld ganz aus dem Kanal —
    der trägt ab T1 schon die Werte des zugeordneten Sensors. In der Herbst-Doppelstunde trägt dieser Slot die eingefrorene
    Sommerzeit-Stunde und die erste des zugeordneten Sensors; je Slot geteilt ginge die erste verloren."""
    h = max(ef.slots) + 1
    return ef if h not in _SLOTS else Eingefroren(ef.sensor_key, ef.slots | {h}, ef.ha_eid)


async def slots_je_feld(db: AsyncSession, anlage, datum: date, eingefroren: dict[str, Eingefroren],
                        reihen: dict) -> dict[str, dict[int, tuple[float, int]]]:
    """Je eingefrorenem Feld die Slots des Tags: eingefrorene und der Slot von T1 aus dem Gespeicherten, die übrigen aus der
    HA-Reihe des zugeordneten Sensors (``reihen``, derselbe Lesezugriff wie die anderen Felder). Ein eingefrorener Slot kommt
    nie aus Home Assistant; der Slot von T1 nur, wenn das Gespeicherte ihn nicht trägt."""
    out: dict[str, dict[int, tuple[float, int]]] = {}
    for key, ef in eingefroren.items():
        slots, _herkunft = await gespeicherte_slots(db, anlage, datum, mit_slot_von_t1(ef))
        reihe = reihen.get(ef.ha_eid) if ef.ha_eid else None
        if reihe is not None:
            slots.update({h: (s.delta, s.n) for h, s in reihe.slots.items() if h not in ef.slots and h not in slots})
        if slots:
            out[key] = slots
    return out


async def zusatz_slots(db: AsyncSession, anlage, datum: date, keys) -> dict[str, dict[int, tuple[float, int]]]:
    """Abschnitt 2p (P3): die Slots eines Fahrzeug-Zählers der Ladeblöcke (``lts_tagestabelle``: ``zusatz_schluessel``), der an
    diesem Tag eingefrorene Slots oder Slots der Regel-Null hat — er steht dann mit seinem Schlüssel statt einer Entität in der
    Auswahl (``keys.resolve_energy_ha_eid``), und Home Assistant führt ihn nicht. Gelesen wie ``trenne``/``gespeicherte_slots``:
    aus dem Gespeicherten bis zur letzten gespeicherten Stunde, danach steht der Zähler (Zuwachs 0, kein Sprung). Sonst nichts."""
    from backend.services.snapshot.feld_bis_grenze import null_slots

    zeilen = await schluessel_mit_zeile(db, anlage.id)
    out: dict[str, dict[int, tuple[float, int]]] = {}
    for key in keys:
        liste = zeilen.get(key)
        es = eingefrorene_slots(liste, datum) | null_slots(liste, datum) if liste else frozenset()
        if es:
            slots, _herkunft = await gespeicherte_slots(db, anlage, datum, Eingefroren(key, es, None))
            if slots:
                out[key] = slots
    return out


async def snapshot_slots(db: AsyncSession, anlage, datum: date, ef: Eingefroren,
                         staende: dict[int, tuple[float, int]]) -> dict[int, tuple[float, int]]:
    """Entscheid H15 — der Snapshot-Pfad (``snapshot.aggregator.snapshot_tagestabelle``, Rückfall, wenn Home Assistant den Tag
    nicht trägt): die eingefrorenen Slots und der Slot von T1 aus dem Gespeicherten in derselben Reihenfolge wie der HA-Pfad
    (Kanal, sonst Stände — ``gespeicherte_slots``), die übrigen aus den Ständen des Felds wie bisher."""
    slots, _herkunft = await gespeicherte_slots(db, anlage, datum, mit_slot_von_t1(ef))
    slots.update({h: v for h, v in staende.items() if h not in ef.slots and h not in slots})
    return slots


#: Je Schlüssel: Kanalzeilen und Stände im Fenster der eingefrorenen Slots, und ob dort die erste Kanalzeile des Felds liegt
#: und aus keiner Spiegel-Quelle stammt (Entscheid H8: ohne Vorgänger ist sie kein Zuwachs ab 0 — ihr Slot gilt als «nichts
#: gespeichert»; der Beginn einer HA-Statistik zählt dagegen ab 0 wie in HA, ``kanal/lesen._ha_beginn_sql``).
_SQL_GESPEICHERT = (
    "SELECT (SELECT COUNT(*) FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id WHERE k.anlage_id = :a "
    "AND k.key = :k AND s.start_ts >= :v AND s.start_ts < :b) + (SELECT COUNT(*) FROM sensor_snapshots WHERE "
    "anlage_id = :a AND sensor_key = :k AND zeitpunkt >= :zv AND zeitpunkt <= :zb), "
    "(SELECT e.start_ts >= :v AND e.start_ts < :b AND e.familie != 'spiegel' FROM kanal_statistik e JOIN kanal k ON "
    "k.id = e.kanal_id WHERE k.anlage_id = :a AND k.key = :k AND e.sum IS NOT NULL ORDER BY e.start_ts LIMIT 1)")


async def live_teile(db: AsyncSession, anlage, start: datetime, ende: datetime) -> dict[str, tuple[float, datetime]]:
    """Entscheid H6 — Live «heute»/«gestern» am Tag eines Übergangs: je heutiger Entität eines eingefrorenen Felds die Menge
    des eingefrorenen Teils im Tagesfenster ``[start, ende)`` aus dem Gespeicherten (``gespeicherte_slots``: Kanal, sonst
    Stände — dieselbe Regel wie der Tagesweg, nie aus Home Assistant) und T1, ab dem Home Assistant den zugeordneten Sensor
    führt. ``{entity_id: (menge, t1)}``; ohne eingefrorenen Slot im Fenster oder ohne Gespeichertes fehlt die Entität."""
    zeilen = await schluessel_mit_zeile(db, anlage.id)
    out: dict[str, tuple[float, datetime]] = {}
    null = datetime.combine(start.date(), datetime.min.time())
    for key, liste in zeilen.items():
        zeile = max((w for w in liste if w.aufgehoben_durch is None and _ist_eingefroren(w.vorher)),
                    key=lambda w: (w.ab_ts, w.id or 0))      # 2m (M1): bei gleichem ab_ts die jüngere (Einzug nach «Keine»)
        eid = (zeile.nachher or {}).get("entity_id")
        t1 = zeile.ab_ts - timedelta(hours=1)
        im = frozenset(h for h in eingefrorene_slots(liste, start.date()) if h >= 1 and start < null + timedelta(hours=h) <= ende)
        if not eid or not im:
            continue
        slots, herkunft = await gespeicherte_slots(db, anlage, start.date(), Eingefroren(key, im, None))
        if herkunft != "keine":
            out[eid] = (sum(v for v, _n in slots.values()), t1)
    return out


async def _gespeichert(db: AsyncSession, anlage, anlage_id: int, datum: date) -> Optional[tuple[dict, dict, dict]]:
    """Die Tageszeile des Tags und die Ziele der Tagesauswahl: ``(komponenten_kwh, komponenten_starts, {sensor_key: target_key})``
    — Ziel eines Mengen-Felds = ``TabellenEintrag.target_key`` aus ``bilanz_adapter.zaehler_eintraege`` (Investitionen
    ``aktiv_am_tag``). ``None`` ohne Tageszeile."""
    from sqlalchemy import select

    from backend.models.anlage import Anlage
    from backend.models.investition import Investition
    from backend.models.tages_energie_profil import TagesZusammenfassung as TZ
    from backend.services.kanal.bilanz_adapter import zaehler_eintraege
    from backend.utils.investition_filter import aktiv_am_tag

    zeile = (await db.execute(select(TZ.komponenten_kwh, TZ.komponenten_starts)
                              .where(TZ.anlage_id == anlage_id, TZ.datum == datum))).first()
    if zeile is None:
        return None
    anlage = anlage if anlage is not None else await db.get(Anlage, anlage_id)
    invs = (await db.execute(select(Investition).where(Investition.anlage_id == anlage_id, aktiv_am_tag(datum)))).scalars()
    ziel = {e.sensor_key: e.target_key for e in await zaehler_eintraege(db, anlage, {str(i.id): i for i in invs}, datum)}
    return zeile[0] or {}, zeile[1] or {}, ziel


def _wert_des_felds(kwh: dict, starts: dict, ziel: dict, key: str):
    """Der Wert eines Felds in der Tageszeile: Mengen-Feld ``komponenten_kwh[ziel]``, Stand-Feld ``komponenten_starts[feld][inv]``
    (wie ``snapshot.aggregator.get_daily_counter_deltas_by_inv`` sie schreibt); ``None`` ohne Wert."""
    if key in ziel:
        return kwh.get(ziel[key])
    teile = key.split(":")
    return (starts.get(teile[2]) or {}).get(teile[1]) if len(teile) == 3 and teile[0] == "inv" else None


async def _mit_tageswert(db: AsyncSession, anlage, anlage_id: int, datum: date, keys: list[str]) -> list[str]:
    """Entscheid H19 (Master nach Teil 2c): von ``keys`` die, für deren Ziel die Tageszeile des Tags einen Wert trägt
    (``is not None``; 0,0 ist ein Wert; ``_gespeichert``, ``_wert_des_felds``). Ohne Wert geht nichts verloren: das Feld hält
    den Tag nicht, der Tag wird neu gebildet und das Feld bleibt ohne Wert."""
    g = await _gespeichert(db, anlage, anlage_id, datum)
    if g is None:
        return []
    kwh, starts, ziel = g
    return [k for k in keys if _wert_des_felds(kwh, starts, ziel, k) is not None]


def _tag_von_t1_ohne_wert(liste, datum: date) -> bool:
    """Abschnitt 2k (N3): die Einzugs-Zeile des Felds, deren T1 an ``datum`` liegt, trägt den Vermerk «Tag von T1 vor dem Einzug
    ohne Wert» — den Wert der Tageszeile hat dann der Einzug selbst geschrieben; der Tag wird wegen dieses Felds nicht gehalten."""
    return any(w.aufgehoben_durch is None and _ist_eingefroren(w.vorher) and (w.vorher or {}).get(MARKE_TAG_T1_OHNE_WERT)
               and (w.ab_ts - timedelta(hours=1)).date() == datum for w in liste)


async def ohne_gespeichertes(db: AsyncSession, anlage_id: int, datum: date, anlage=None) -> list[str]:
    """Die Schlüssel mit eingefrorenen Slots am Tag, deren eingefrorene Slots der Tagesweg aus nichts Gespeichertem lesen kann
    (Rückhalt, 0.3 a) — oder deren erste Kanalzeile ohne Vorgänger aus einer Nicht-Spiegel-Quelle dort liegt (H8).
    **Entscheid H15:** geurteilt wird über genau das, was jeder Tagesweg liest (HA-Pfad und Snapshot-Rückfall lesen beide
    ``gespeicherte_slots``: Kanal, sonst Stände); mit ``anlage`` über diese Funktion, sonst über die Zählung im Fenster.
    **Entscheid H19 (Master nach Teil 2c):** ein solcher Schlüssel hält den Tag nur, wenn die Tageszeile für sein Ziel einen
    Wert trägt (``_mit_tageswert``) — sonst wird der Tag neu gebildet, und das Feld bleibt ohne Wert. **Abschnitt 2k (N3):** am
    Tag von T1 (nur ein Teil der Slots eingefroren) hält ein Feld nicht, dessen Einzug vermerkt hat, dass die Tageszeile dort VOR
    dem Einzug keinen Wert trug (``_tag_von_t1_ohne_wert``) — den Wert hat der Einzug selbst geschrieben."""
    zeilen = await schluessel_mit_zeile(db, anlage_id)
    if not zeilen:
        return []
    null = datetime.combine(datum, datetime.min.time())
    out = []
    for key, liste in zeilen.items():
        es = eingefrorene_slots(liste, datum)
        if not es or (es != frozenset(_SLOTS) and _tag_von_t1_ohne_wert(liste, datum)):
            continue
        von = null + timedelta(hours=min(es) - 1)
        bis = null + timedelta(hours=max(es))
        n, ohne_anker = (await db.execute(text(_SQL_GESPEICHERT), {
            "a": anlage_id, "k": key, "v": int(von.timestamp()), "b": int(bis.timestamp()),
            "zv": von.isoformat(sep=" "), "zb": bis.isoformat(sep=" ", timespec="microseconds")})).one()
        if not n or ohne_anker:
            out.append(key)
        elif anlage is not None and (await gespeicherte_slots(db, anlage, datum, Eingefroren(key, es, None)))[1] == "keine":
            out.append(key)
    return await _mit_tageswert(db, anlage, anlage_id, datum, out) if out else out


async def tag_bleibt(db: AsyncSession, anlage, datum: date, source) -> bool:
    """Rückhalt im Tagesweg (``aggregate_day``, vor jedem Schreiben): ``True`` ⇒ der Tag bleibt stehen. Für die Werkbank
    (``Source.MANUAL_REPAIR``) wirft er ``TagBleibtEingefroren`` mit dem Satz und dem Lösungsweg."""
    from backend.services.energie_profil.source import Source

    from backend.services.snapshot import gehaltene_tage

    felder = await ohne_gespeichertes(db, anlage.id, datum, anlage)
    if not felder:
        return False
    logger.info("Anlage %s, %s: eingefrorene Felder ohne gespeicherte Stundenwerte %s — Tag bleibt", anlage.id, datum, felder)
    vermerk = {k: (gehaltene_tage.GRUND_OHNE_STUNDEN, None) for k in felder}
    await gehaltene_tage.vermerke(db, anlage.id, datum, vermerk)
    if source == Source.MANUAL_REPAIR:
        raise TagBleibtEingefroren(SATZ_TAG_BLEIBT.format(felder=await feld_namen(db, anlage.id, felder),
                                                          loesung=SATZ_LOESUNG_BEHALTENE), vermerk)
    return True


async def feld_namen(db: AsyncSession, anlage_id: int, keys) -> str:
    """Abschnitt 4a (H47): die Felder mit ihrem Namen aus der Oberfläche («Süddach · PV-Erzeugung»), nicht mit der Kennung."""
    from sqlalchemy import select

    from backend.models.investition import Investition
    from backend.services.verwerfen_vor_quellbeginn import feld_label

    invs = {i.id: i for i in (await db.execute(select(Investition).where(Investition.anlage_id == anlage_id))).scalars()}
    return ", ".join(f"«{feld_label(k, invs)}»" for k in keys)


# ── H20 (Entscheid Master nach Teil 2d): letzte Sperre am Schreibpunkt ─────────────────────────────────────────────────────

#: Anwender-Satz, wenn die Sperre einen Tag stehen lässt (Werkbank, Hintergrund-Lauf).
SATZ_WERT_BLEIBT = (
    "Der Tag bleibt unverändert: für {felder} hat eedc an diesem Tag behaltene Werte aus der Zeit vor dem zugeordneten Sensor, "
    "und ein Neu-Aufbau aus den gespeicherten Stundenwerten ergäbe einen anderen Tageswert ({werte}). Behaltene Werte bleiben "
    "stehen, so wie sie sind. " + "{loesung}"
)


class _Gesperrt(Exception):
    """Intern: die Sperre nimmt den Savepoint zurück (``felder``: ``{sensor_key: (gespeichert, neu)}``)."""

    def __init__(self, felder: dict):
        super().__init__(felder)
        self.felder = felder


async def _gesperrte_felder(db: AsyncSession, anlage, datum: date) -> tuple[dict, dict]:
    """Die eingefrorenen Felder, deren Tag ganz vor ihrem T1 liegt (alle Slots eingefroren — der Tag von T1 und der laufende
    Tag fallen nicht darunter) und deren Tageszeile einen Wert trägt (``is not None``, auch 0,0). Returns ``({sensor_key:
    gespeicherter Wert}, {sensor_key: target_key})``; ``({}, {})`` ohne solches Feld — dann bleibt alles wie ohne Sperre."""
    zeilen = await schluessel_mit_zeile(db, anlage.id)
    ganz = [k for k, liste in zeilen.items() if eingefrorene_slots(liste, datum) == frozenset(_SLOTS)]
    g = await _gespeichert(db, anlage, anlage.id, datum) if ganz else None
    if g is None:
        return {}, {}
    kwh, starts, ziel = g
    alt = {k: _wert_des_felds(kwh, starts, ziel, k) for k in ganz}
    alt = {k: v for k, v in alt.items() if v is not None}
    return {k: v for k, v in alt.items() if not await _geteilt_und_gedeckt(db, anlage, datum, k, ziel, ganz)}, ziel


async def _geteilt_und_gedeckt(db: AsyncSession, anlage, datum: date, key: str, ziel: dict, ganz: list) -> bool:
    """**Abschnitt 2m (M6a):** die Sperre je Feld, wo die Tageszeile nur die Summe trägt. Teilt das eingefrorene Feld seinen
    Ziel-Schlüssel mit einem NICHT eingefrorenen Feld (Speicher: Ladung und Entladung in ``batterie_<id>``; ebenso die Teile der
    Wärmepumpe und die Heimlade-Felder des E-Autos, ``komponenten_beitraege``), sagt der gespeicherte Wert des Schlüssels nichts
    über das Feld allein — eine Berichtigung des anderen Felds in Home Assistant hielte den Tag sonst fest und nennte das
    falsche Feld. Für ein solches Feld gilt: tragen seine gespeicherten Stundenwerte (Kanal, sonst Stände —
    ``gespeicherte_slots``) jede Stunde des Tags einzeln, gibt der Neu-Aufbau genau sie wieder; das Feld hält den Tag nicht
    (``True``). Sonst (Lücke, gebündelte Stunde) bleibt der Vergleich des Schlüssels wie bisher."""
    if key not in ziel or not any(t == ziel[key] and s != key and s not in ganz for s, t in ziel.items()):
        return False
    slots, herkunft = await gespeicherte_slots(db, anlage, datum, Eingefroren(key, frozenset(_SLOTS), None))
    # Teil 2t (Q2): nur aus EINER Quelle ganz getragen (Kanal oder Stände) — ein aus Kanal und Ständen gemischter Tag bleibt
    # beim Vergleich des Schlüssels (die Sperre hält, wenn der Neu-Aufbau den gespeicherten Wert ändert).
    return herkunft in ("kanal", "staende") and all(h in slots and slots[h][1] == 1 for h in _SLOTS)


def _abweichend(z, alt: dict, ziel: dict) -> dict:
    """Je gesperrtem Feld der neue Wert der fertigen Tageszeile ``z`` gegen den gespeicherten, auf die gespeicherte Rundung
    (Mengen 2, Stände 3 Nachkommastellen); fehlt der neue oder weicht er ab: ``{sensor_key: (gespeichert, neu)}``."""
    out = {}
    for key, wert in alt.items():
        neu = _wert_des_felds(z.komponenten_kwh or {}, z.komponenten_starts or {}, ziel, key)
        stellen = 2 if key in ziel else 3
        if neu is None or round(float(neu), stellen) != round(float(wert), stellen):
            out[key] = (wert, neu)
    return out


def sperre_vor_t1(aggregate_day):
    """**Entscheid H20 (Master nach Teil 2d):** kein Neu-Aufbau, gleich aus welchem Anlass, ändert einen gespeicherten Tageswert
    eines eingefrorenen Felds an einem Tag, der ganz vor seinem T1 liegt. Hülle um ``energie_profil.aggregator.aggregate_day``
    (der eine Schreiber der Tages- und Stundenzeilen: Scheduler, Werkbank «Tag neu aggregieren» und Bereich, Einzug Phase 2,
    Archiv-Nachzug, Backfill/Monatsabschluss, Migration): der Tagesweg rechnet wie gebaut in einem Savepoint; danach wird je
    gesperrtem Feld (``_gesperrte_felder``) der neue Wert der fertigen Tageszeile mit dem gespeicherten verglichen. Weicht einer
    ab oder fehlt er, wird der Savepoint zurückgenommen — Tages- und Stundenzeilen, Stände und Ladeblöcke des Tags bleiben, wie
    sie waren; die Werkbank (``Source.MANUAL_REPAIR``) bekommt ``TagBleibtEingefroren`` mit ``SATZ_WERT_BLEIBT``, jeder andere
    Anlass ``None``. Ohne gesperrtes Feld ruft die Hülle den Tagesweg unverändert (kein Savepoint)."""
    import functools

    @functools.wraps(aggregate_day)
    async def mit_sperre(anlage, datum, db, *a, **k):
        alt, ziel = await _gesperrte_felder(db, anlage, datum)
        if not alt:
            return await aggregate_day(anlage, datum, db, *a, **k)
        try:
            async with db.begin_nested():
                z = await aggregate_day(anlage, datum, db, *a, **k)
                abw = _abweichend(z, alt, ziel) if z is not None else {}
                if abw:
                    raise _Gesperrt(abw)
        except _Gesperrt as g:
            return await _bleibt(db, anlage, datum, k.get("source"), g.felder)
        except TagBleibtEingefroren as e:
            # Nachtrag N7 (Q2, Nachmessung 8 S2): der Rückhalt hat im Savepoint vermerkt und geworfen — der Savepoint nahm den
            # Vermerk mit zurück (gemessen: Lab 6, 08./09.10. fehlten im Befund). Außerhalb erneut vermerken.
            from backend.services.snapshot import gehaltene_tage

            await gehaltene_tage.vermerke(db, anlage.id, datum, e.vermerk)
            raise
        return z
    return mit_sperre


async def _bleibt(db: AsyncSession, anlage, datum: date, source, felder: dict):
    from backend.core.zahlenformat import fmt_zahl
    from backend.services.energie_profil.source import Source
    from backend.services.snapshot import gehaltene_tage

    logger.info("Anlage %s, %s: H20-Sperre — gespeicherter Tageswert vor T1 bliebe nicht stehen %s — Tag bleibt", anlage.id,
                datum, felder)
    await gehaltene_tage.vermerke(db, anlage.id, datum, {k: (gehaltene_tage.GRUND_ANDERER_WERT, a) for k, (a, _n) in felder.items()})
    if source == Source.MANUAL_REPAIR:
        namen = {k: await feld_namen(db, anlage.id, [k]) for k in felder}
        werte = "; ".join(f"{namen[k]}: behalten {fmt_zahl(a, 2)}, neu {'kein Wert' if n is None else fmt_zahl(n, 2)}"
                          for k, (a, n) in felder.items())
        raise TagBleibtEingefroren(SATZ_WERT_BLEIBT.format(felder=", ".join(namen.values()), werte=werte,
                                                           loesung=SATZ_LOESUNG_BEHALTENE))
    return None
