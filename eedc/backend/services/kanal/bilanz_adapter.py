"""Adapter der Bilanz-Gruppe — Tages- und Monatssummen aus den Kanälen in der Datenform der heutigen Leser
(HA-Bauform E4a, Teil 1; Bauplan §6/§6a „Bilanz-Gruppe", §3b; Auftrag ``plans/auftrag-ha-bauform-e4a1.md``).

**Stand E4a-1: gebaut und gegen den Bestand geprüft, von NIEMANDEM benutzt** (kein Umschalten; Wächter
``test_kanal_lesen_waechter.py`` — außerhalb ``services/kanal/`` importiert niemand die Schicht oder diese Adapter).

**Bilanz-Gruppe** = die gemeinsamen Eingänge der Bilanz-Formel (``verbrauch.berechne_verbrauchs_kennzahlen``):
Netz (Einspeisung, Netzbezug), PV und Balkonkraftwerk (samt Anlagenzähler), Speicher (Ladung, Entladung) und die
Erzeuger hinter dem Zähler (Kategorie ``erzeugung_sonstiges``). Achsen ``BILANZ_ACHSEN``.

Drei Rückgabeformen, je die des Lesers, den der Adapter ersetzt — und dessen Fenster:

* ``tage_aus_kanaelen`` → je Tag ``KanalTag``: ``komponenten_kwh`` · ``pv_marken`` · ``verworfen`` wie
  ``TagesZusammenfassung``, dazu die ``TagesBilanz`` wie ``bilanz_aus_stundenrows`` sie für die Tages-Leser
  (``tage_werte.py``, ``energie_profil/tag.py``/``monat.py``) bildet. Fenster: Fassung (a) das des Bestandstags
  (``slot_konvention.tagesfenster_start_ts``, ``[Vortag 23:00, 23:00)``), Fassung (b) der Kalendertag
  ``fenster.tagesfenster`` (HA-Bauform S4, R-3) — (b) − (a) ist je Kanal die Randstunde.
* ``monats_summen_aus_kanaelen`` → je Monat ``TagesMonatsSumme`` wie ``lade_monats_summen_aus_tagen`` — über
  DIESELBE Faltung (``monats_aus_tagen.falte_monat``), Σ der Tage im Monat = ``fenster.monatsfenster``.
* ``sensor_monatswerte_aus_kanaelen`` → ``MonatswertResponse`` wie ``HAStatisticsService.get_monatswerte``
  (Kalendermonat, ``fenster.kalendermonatsfenster``) — die Nutzer von ``get_sensor_monatswert``.

**Zwei benannte Fassungen** (Auftrag Punkt 2):

* ``FASSUNG_WIE_BESTAND`` (a) — dieselben Regeln je Stunde wie der heutige Leser: R4 (Rücksprung verworfen), R3
  (Deckel × Fenster), Either-Or, PV-Tages-Präzedenz, BKW-Rest je Slot, Aggregat-Auflösung (N-623) und R6. **Keine
  Regel ist hier nachgebaut:** die Kanal-Zeilen werden dem UNVERÄNDERTEN HA-Leser vorgelegt (``KanalAlsHaQuelle``
  — der WebSocket-Zweig von ``HAStatisticsService`` liest Zeilen, hier sind es die Kanal-Zeilen), und die Tagesrechnung
  ist ``tages_tabelle.baue_tagestabelle`` selbst; die Stundenzeile entsteht über
  ``energie_profil.aggregator.zaehlerwerte_der_stunde`` + ``rund`` wie beim Schreiben der Stundenzeile. Gebraucht
  für die Gleichheitsprobe und als Rückfall für Nicht-HA-Quellen.
* ``FASSUNG_WIE_HA`` (b) — reines Kanal-Δ über das Fenster des Lesers, ohne Deckel und ohne Rücksprung-Regel (das
  Ziel für den HA-Spiegel nach Teil 2). Komponiert wird mit denselben Layer-Funktionen auf dem Δ: Either-Or
  (``resolve_either_or_eintraege``, „Kanal hat Δ"), BKW-Rest (``bkw_restwerte`` auf dem Tages-Δ), Aggregat-Auflösung
  (``loese_aggregat_tag_auf``); die Bilanz über ``bilanz_aus_stundenrows`` (Regel R7, Mengen = Σ). ⚑ **Zwei Regeln
  gehen nicht an Δ** — sie fragen je STUNDE, ob ein Erzeuger seinen Slot hatte: die PV-Tages-Präzedenz
  (``waehle_pv_quelle`` → ``einzel_deckt_den_tag``) und ``gemessene_tageswerte`` (N-623, „Dämmerungsrest"). (b) ruft
  beide unverändert mit den ungefilterten Stunden-Slots der Kanäle (derselbe HA-Leser, ohne R3/R4), und nur an Tagen
  mit Anlagenzähler UND Einzelzähler — Halt-Punkt H1 im Bericht E4a-1, nicht still entschieden. Ohne Anlagenzähler
  entscheidet das Vorhandensein allein (EIN Pseudo-Slot, wie ``waehle_pv_quelle`` es für den Tagespfad vorsieht).

Ohne Sprung und ohne Rücksprung sind (a) und (b) gleich (Probe ``test_kanal_bilanz_gleichheit.py``).

**Auswahl der Zähler** (dieselbe wie der Tagespfad, keine eigene): die HA-Auswahl ``lts_aggregator._lts_eintraege``,
wenn die Anlage HA-Zähler zugeordnet hat; sonst die MQTT-/Snapshot-Auswahl ``snapshot.aggregator._snapshot_eintraege``.
Kommt neben HA-Feldern ein Feld allein über MQTT, gilt die Snapshot-Auswahl über beide Quellen (R-D2, «Quelle je Feld»,
``zaehler_eintraege``).
Filter (aktiv · Anschaffung · Stilllegung) je Tag über ``Investition.ist_aktiv_an`` — dieselbe Grenze wie
``aktiv_am_tag`` im Tagespfad (``utils/investition_filter.py`` nennt die Gleichheit).

Schwesterdateien: ``bilanz_quellenwahl.py`` (Quellenwahl der Gruppe), ``lesen.py``, ``fenster.py``, ``quellenwahl.py``.
"""

from __future__ import annotations

import asyncio
import dataclasses
from bisect import bisect_left, bisect_right
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, Iterable, Optional, Sequence

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.erzeuger_traeger import bkw_restwerte, ergaenze_kinder_deckung
from backend.core.berechnungen.pv_tages_praezedenz import (
    QUELLE_AGGREGAT,
    QUELLE_EINZEL,
    erwartete_erzeuger_ids,
    gemessene_tageswerte,
    loese_aggregat_tag_auf,
    waehle_pv_quelle,
)
from backend.core.berechnungen.spannen import achse_der_kategorie
from backend.core.berechnungen.tagesbilanz import TagesBilanz, bilanz_aus_stundenrows
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.kanal import ART_SUM, FAMILIE_SPIEGEL, Kanal, KanalQuelle
from backend.services.energie_profil.monats_aus_tagen import (
    MonatsSchluessel,
    TagesMonatsSumme,
    TagesZeile,
    falte_monat,
)
from backend.services.ha_statistics_service import (
    HAStatisticsService,
    MonatswertResponse,
    SensorMeta,
    SensorMonatswert,
)
from backend.core.berechnungen.slot_konvention import tagesfenster_start_ts
from backend.services.kanal.fenster import kalendermonatsfenster, monate, tagesfenster
from backend.services.kanal.lesen import kanaele_laden, soll_ende, stunden_stapel, zeitraum_stapel
from backend.services.provenance import ABGELEITET_KWP_ANTEIL
from backend.services.snapshot.keys import PV_AGGREGAT_BASIS_FELD
from backend.services.snapshot.komponenten_beitraege import _TYP_KEY_PREFIX, resolve_either_or_eintraege
from backend.services.snapshot.tages_tabelle import TabellenEintrag, TagesTabelle, baue_tagestabelle

FASSUNG_WIE_BESTAND = "wie_bestand"
FASSUNG_WIE_HA = "wie_ha"
FASSUNGEN = (FASSUNG_WIE_BESTAND, FASSUNG_WIE_HA)

#: Die Achsen der Bilanz-Gruppe (``spannen.achse_der_kategorie``): PV inkl. Balkonkraftwerk und Erzeuger hinter dem
#: Zähler, Einspeisung, Netzbezug, Speicher.
BILANZ_ACHSEN: frozenset[str] = frozenset({"pv", "einspeisung", "netzbezug", "batterie"})

_STUNDE = 3600


# ── Kanal-Zeilen als HA-Quelle (für Fassung (a) und die Stunden von N-623) ──


class KanalAlsHaQuelle(HAStatisticsService):
    """Der UNVERÄNDERTE HA-Leser über Kanal-Zeilen statt über HAs Recorder.

    ``HAStatisticsService`` liest im WebSocket-Zweig (``conn is None``) Zeilen ``{start_ts, sum, state}`` über
    ``_ws_zeilen`` und rechnet daraus Slot-Tabelle (``get_hourly_slots_for_day``: Anker, Index, Spanne n,
    Herbst/Frühjahr) und Monatswert (``get_sensor_monatswert``: R4; den Deckel R3 × Fenster und N-567 gibt es dort seit S5 E-S5-4 nicht mehr). Diese Klasse gibt ihm
    die Kanal-Zeilen — „Sensor" ist der Kanal-Schlüssel, Einheit kWh (der Kanal führt kWh), ``sum`` = Kanalwert
    (``sum + offset``). So steht keine Regel ein zweites Mal im Baum. Synchron wie der Leser selbst; die Zeilen
    werden vorher geladen (``_zeilen_laden``).
    """

    def __init__(self, zeilen: dict[str, list[dict]]):
        super().__init__()
        self._kanal_zeilen = {k: sorted(v, key=lambda z: z["start_ts"]) for k, v in zeilen.items()}
        self._kanal_ts = {k: [z["start_ts"] for z in v] for k, v in self._kanal_zeilen.items()}
        self._kanal_ids = {key: i + 1 for i, key in enumerate(sorted(zeilen))}

    @property
    def is_available(self) -> bool:  # noqa: D102 — keine Verbindung nötig, die Zeilen liegen vor
        return True

    @contextmanager
    def _verbindung(self):
        yield None   # ⇒ der Zweig ohne Datenbank: alles läuft über `_ws_zeilen`

    def get_metadata(self, conn, sensor_id: str) -> Optional[SensorMeta]:
        i = self._kanal_ids.get(sensor_id)
        return SensorMeta(id=i, unit="kWh", has_sum=True) if i is not None else None

    def _ws_zeilen(self, sensor_ids, ts_von, ts_bis, *, short_term=False, types=None) -> dict[str, list[dict]]:
        # Beidseitig inklusiv wie das Original (Docstring `HAStatisticsService._ws_zeilen`).
        out = {}
        for sid in sensor_ids:
            if sid in self._kanal_zeilen:
                ts = self._kanal_ts[sid]
                out[sid] = self._kanal_zeilen[sid][bisect_left(ts, ts_von):bisect_right(ts, ts_bis)]
        return out


async def _zeilen_laden(
    db: AsyncSession, kanaele: Sequence[Kanal], von: int, bis: int, *, jetzt: Optional[int],
) -> dict[str, list[dict]]:
    """Die Zeilen ``start_ts ∈ [von, bis)`` je Kanal samt dem Stand davor — eine Anweisung (``stunden_stapel``)."""
    for k in kanaele:
        if k.art != ART_SUM:
            raise ValueError(f"Kanal {k.key}: die Bilanz-Gruppe kennt nur Mengen-Kanäle (Art sum), nicht {k.art}")
    if not kanaele:
        return {}
    out: dict[str, list[dict]] = {}
    for key, st in (await stunden_stapel(db, list(kanaele), von, bis, jetzt=jetzt)).items():
        zeilen: list[dict] = []
        if st.werte and st.werte[0].change is not None:
            w0 = st.werte[0]   # der Stand davor (HAs Anker): Wert und Zeit aus Zuwachs und Spanne der ersten Zeile
            zeilen.append({"start_ts": float(w0.start_ts - w0.spanne), "sum": w0.wert - w0.change,
                           "state": w0.wert - w0.change})
        zeilen.extend({"start_ts": float(w.start_ts), "sum": w.wert, "state": w.wert} for w in st.werte)
        out[key] = zeilen
    return out


# ── Auswahl der Zähler (dieselbe wie der Tagespfad) ─────────────────────────


async def _mqtt_schluessel(db: AsyncSession, anlage_id: int) -> frozenset[str]:
    """Die Schlüssel mit MQTT-Zählerständen (``snapshot/reader.mqtt_zaehler_keys``) — im Lade-Kontext einer Anfrage EINMAL
    (Fund-Päckchen D: einmal je Lauf statt je Tag; Abfrage-Budget ``test_kanal_stundentage_bereich``)."""
    from backend.services.kanal.lade_kontext import gemerkt
    from backend.services.snapshot.reader import mqtt_zaehler_keys

    async def _laden() -> frozenset[str]:
        return frozenset(await mqtt_zaehler_keys(db, anlage_id))

    return await gemerkt(db, ("mqtt_zaehler_keys", anlage_id), _laden)


async def zaehler_eintraege(db: AsyncSession, anlage, invs_by_id: dict, datum: date) -> list[TabellenEintrag]:
    """Die zugeordneten Zähler des Tages, mit ``schluessel`` = Kanal-Schlüssel (``sensor_key``).

    **Quelle je Feld (R-D2, Entscheid Gernot 22.11.2026, N-813):** jedes Feld wird aus der Quelle gelesen, der es zugeordnet
    ist — die Kanäle tragen je Feld-Schlüssel ihre Quelle (HA-Spiegel oder MQTT-Mitschrift), die Auswahl sagt nur, WELCHE
    Felder zählen. Die HA-Auswahl (``_lts_eintraege``) kennt nur HA-Felder; kommt neben HA-Feldern ein Feld allein über MQTT
    (MQTT-Stände angekommen, kein HA-Sensor — ``keys.feld_hat_zaehler``), gilt die EINE Auswahl über beide Quellen
    (``_snapshot_eintraege``: dieselbe Feldliste, Entweder-oder, Wallbox-Regel und K3 einmal über HA und MQTT). Ein Feld, das
    beiden zugeordnet ist, steht einmal darin (ein Schlüssel, ein Kanal; Vorrang der Quelle im Kanal). Reine HA-Anlagen
    (keine MQTT-Stände bzw. jedes MQTT-Feld auch in der HA-Auswahl) und reine MQTT-Anlagen wählen wie bisher. Die MQTT-
    Schlüssel liest der Kanal-Leser einmal je Anfrage (``_mqtt_schluessel``). Tage ohne Stundenwerte (Bestand,
    ``snapshot/lts_aggregator``) bleiben, wie sie sind (benannte Grenze)."""
    from backend.services.snapshot.aggregator import _snapshot_eintraege
    from backend.services.snapshot.feld_bis_grenze import grenzen
    from backend.services.snapshot.lts_aggregator import _lts_eintraege

    roh = _lts_eintraege(anlage, invs_by_id, datum, grenzen=await grenzen(db, anlage.id),    # K1: bis zur Grenze
                         geloescht=await geloeschte_eauto_felder(db, anlage.id, datum))  # 2s (H59): ohne gelöschte Felder
    mqtt = await _mqtt_schluessel(db, anlage.id)
    if not roh:
        roh, _entity, _quellen = await _snapshot_eintraege(db, anlage, invs_by_id, datum, mqtt_keys=set(mqtt))
    elif mqtt - {e.sensor_key for e in roh}:
        beide, _entity, _quellen = await _snapshot_eintraege(db, anlage, invs_by_id, datum, mqtt_keys=set(mqtt))
        if {e.sensor_key for e in beide} - {e.sensor_key for e in roh}:
            roh = beide
    return [dataclasses.replace(e, schluessel=e.sensor_key) for e in roh]


def bilanz_eintraege(eintraege: Iterable[TabellenEintrag]) -> list[TabellenEintrag]:
    """Nur die Einträge der Bilanz-Gruppe (``BILANZ_ACHSEN``)."""
    return [e for e in eintraege if achse_der_kategorie(e.kategorie) in BILANZ_ACHSEN]


# ── Verworfen heißt bewusst leer (HA-Bauform S4, E-S4-3, S4-R-V4; V-H4-4) ───


@dataclass(frozen=True)
class BewusstLeer:
    """Die Kanäle einer Anlage mit mindestens einer verworfenen Quelle (Werkbank «Werte vor dem Sensorbeginn
    verwerfen», ``kanal/verwerfen.py``): je Schlüssel die erste Zeile und die Abschnitte ``(gueltig_ab, bis, verworfen)``.

    **Die Regel (eine Stelle, gerufen am Bedarf jeder Gruppenwahl):** ein zugeordnetes Feld zählt in ``[von, bis)``
    nicht als benötigt, wenn alle Quellen seines Kanals, die dort gelten (Abschnitt ``[gueltig_ab, nächstes gueltig_ab)``
    schneidet den Zeitraum), ``verworfen_ts`` tragen UND der Kanal vor ``bis`` keine Zeile hat. ``verworfen_ts`` ist die
    Wanduhr der Operation, nicht ``t`` — «vor dem Zeitraum verworfen» folgt aus der zweiten Bedingung (die Operation löscht
    jede Zeile vor ``t``; ein Zeitraum mit Zeilen vor seinem Ende bleibt benötigt). Ohne eine dort geltende Quelle
    (vor dem ersten ``gueltig_ab``) gilt die Regel nicht — die Zeit vor dem Kanal bleibt, was sie war (S3-R1). Folge:
    ein Tag, den nur die Kanäle tragen, behält nach dem Verwerfen EINES Felds seine Gruppe; das Feld fehlt dort wie ein
    nie zugeordnetes (Netz ⇒ N-585/N-734: «nicht erfasst»). Die Schreiber (abgeleitete Kanäle, Kosten) und die Preis-Leser
    fragen die Regel nicht (Entscheid Master E-S4-3 H-1 B).

    **Vor dem Beginn seiner Quelle (R-D1, Entscheid Gernot 22.11.2026, N-816 — wie Home Assistant):** ein zugeordnetes Feld
    zählt in ``[von, bis)`` ebenso nicht als benötigt, wenn seine Quelle erst bei oder nach ``bis`` beginnt — die erste Zeile
    seines Kanals ist der Beginn der Quelle (``beginn``: HA-Statistik nach ``lesen._ha_beginn_sql``, dieselbe Bedingung wie
    die Regel «Anfangsstand 0»; MQTT: erster Stand der ersten Quelle des Kanals, ``lesen._mqtt_beginn_sql``) — oder das Feld noch
    gar keinen Kanal mit Zeile hat, während die Anlage schon Kanäle führt (``kanal_aera``: unmittelbar nach der Zuordnung,
    vor dem ersten Stundenlauf). HA zeigt einen Sensor vor dem Beginn seiner Statistik nicht und die übrigen unverändert;
    hier steht das Feld dort ohne Wert (keine gemessene 0), die übrigen Felder behalten ihre Kanal-Deckung. Eine Lücke in
    einer laufenden Quelle ist davon nicht berührt (Zeilen davor ⇒ benötigt, Zählerlücke wie HA). Im Zweifel (erste Zeile
    nicht als Beginn bestätigt) gilt die Regel nicht. Anders als «verworfen» ist «vor Beginn» kein bewusstes Leer: ein Tag,
    an dem jedes Feld der Gruppe vor seinem Beginn liegt, bleibt ein Bestandstag mit Befund ``tage_ohne_kanal_deckung``
    (``alle_verworfen``).

    **Ein Feld auf «Keine» mit «bleiben» (K1; ``snapshot/feld_bis_grenze.py``)** zählt als Feld mit Zähler
    (``abgeleitet.verfuegbarkeit``) und ist auch nach seiner Grenze benötigt: dort deckt es den Zeitraum mit 0 (Regel-Null,
    Abschnitt 2i, ``kanal/regel_null.py``) — kein Sonderfall hier."""

    kanaele: dict = field(default_factory=dict)
    #: R-D1: je Kanal-Schlüssel, dessen erste Zeile der Beginn seiner Quelle ist, deren ``start_ts``.
    beginn: dict = field(default_factory=dict)
    #: R-D1: die Schlüssel mit mindestens einer Zeile (Mengen und Stände).
    mit_zeile: frozenset = frozenset()
    #: Nachtrag N10: die Schlüssel aus ``beginn``, deren erste Zeile der erste Stand einer MQTT-Quelle ist (bzw. im Lauf
    #: «umgelegte Tage» ab dem ersten Stand zählt) — die Stunde dieses Stands trägt keinen Zuwachs.
    ab_erstem_stand: frozenset = frozenset()
    #: Nachtrag N10: je Schlüssel mit Zeile die erste Zeile (bestätigt oder nicht) — ob ein Feld einen Tag ganz deckt.
    erste: dict = field(default_factory=dict)

    def deckt_ab(self, key: str, von: int) -> bool:
        """N10: führt das Feld ab ``von`` Werte — eine Zeile davor bzw. der bestätigte Beginn spätestens bei ``von``?"""
        e = self.erste.get(key)
        return e is not None and (e < von or (key in self.beginn and self.beginn[key] <= von))

    @property
    def kanal_aera(self) -> bool:
        """Die Anlage führt Kanäle mit Zeilen — erst dann heißt «noch kein Kanal» «Quelle noch nicht begonnen»."""
        return bool(self.mit_zeile)

    def verworfen(self, key: str, von: int, bis: int) -> bool:
        """Der Teil «vor dem Zeitraum verworfen» der Regel (Werkbank bzw. «Daten vor der Änderung löschen»)."""
        k = self.kanaele.get(key)
        if k is None:
            return False
        erste, abschnitte = k
        if erste is not None and erste < bis:
            return False
        gelten = [v for ab, b, v in abschnitte if ab < bis and (b is None or b > von)]
        return bool(gelten) and all(gelten)

    def vor_beginn(self, key: str, von: int, bis: int) -> bool:
        """R-D1: die Quelle des Felds beginnt erst bei oder nach ``bis`` (oder es hat noch keinen Kanal mit Zeile)."""
        b = self.beginn.get(key)
        if b is not None:
            return b >= bis
        return self.kanal_aera and key not in self.mit_zeile

    def leer(self, key: str, von: int, bis: int) -> bool:
        return self.verworfen(key, von, bis) or self.vor_beginn(key, von, bis)

    def geloescht(self, key: str, von: int, bis: int, verworfene: frozenset = frozenset()) -> bool:
        """Teil 2s (H59 = B): hat das Feld in ``[von, bis)`` keine Werte, weil der Anwender sie gelöscht hat — sein Kanal trägt
        eine verworfene Quelle («Daten vor der Änderung löschen», Werkbank) und keine Zeile vor ``bis``? Anders als
        ``verworfen`` auch vor dem ersten ``gueltig_ab`` (Tage ohne Kanal, deren Werte das Löschen ebenso nahm). ``verworfene``
        (``_verworfene_schluessel``): ein Kanal ohne jede Zeile mit verworfener Quelle («Keine» mit «löschen») — ihn lädt
        ``bewusst_leer`` nicht, wenn kein Kanal mit Zeile eine verworfene Quelle trägt."""
        k = self.kanaele.get(key)
        if k is None:
            return key in verworfene and key not in self.mit_zeile
        erste, abschnitte = k
        return any(v for _ab, _b, v in abschnitte) and (erste is None or erste >= bis)

    def ohne(self, eintraege: list, von: int, bis: int) -> list:
        """Die Einträge (``TabellenEintrag``) ohne die in ``[von, bis)`` nicht benötigten Felder."""
        if not self.kanaele and not self.mit_zeile:
            return eintraege
        return [e for e in eintraege if not self.leer(e.schluessel, von, bis)]

    def alle_verworfen(self, eintraege: list, von: int, bis: int) -> bool:
        """Jeder Eintrag ist in ``[von, bis)`` bewusst leer (verworfen) — Weg B F2: der Tag zählt nicht als «ohne
        Kanal-Deckung». Liegen Felder nur vor ihrem Beginn (R-D1), ist der Tag ein gewöhnlicher Bestandstag."""
        return bool(eintraege) and all(self.verworfen(e.schluessel, von, bis) for e in eintraege)


def _anfang_sql() -> str:
    """EINE Anweisung je Anlage: je Mengen-/Stand-Kanal mit Zeile die erste Zeile, ob sie der Beginn ihrer Quelle ist
    (HA oder MQTT, R-D1) und ob der Kanal eine verworfene Quelle hat (S4-R-V4)."""
    from backend.services.kanal.lesen import _quellbeginn_sql

    return f"""
    SELECT x.key, x.erste, {_quellbeginn_sql('x.kid', 'x.erste')},
        EXISTS (SELECT 1 FROM kanal_quelle q WHERE q.kanal_id = x.kid AND q.verworfen_ts IS NOT NULL)
    FROM (SELECT k.id AS kid, k.key AS key,
              (SELECT MIN(s.start_ts) FROM kanal_statistik s WHERE s.kanal_id = k.id
                  AND (CASE k.art WHEN 'stand' THEN s.state ELSE s.sum END) IS NOT NULL) AS erste
          FROM kanal k WHERE k.anlage_id = :a AND k.art IN ('sum', 'stand')) x
    WHERE x.erste IS NOT NULL
    """


async def bewusst_leer(db: AsyncSession, anlage_id: int) -> BewusstLeer:
    """``BewusstLeer`` einer Anlage — eine Abfrage für Beginn und Zeilen aller Kanäle (R-D1), zwei weitere nur für die
    Kanäle mit verworfener Quelle (meist keine). Im Lade-Kontext einer Anfrage einmal."""
    from sqlalchemy import text

    from backend.models.kanal import KanalStatistik
    from backend.services.kanal.lade_kontext import gemerkt

    async def _laden() -> BewusstLeer:
        from backend.services.kanal.lesen import BEGINN_MQTT, ausnahme_ab_erstem_stand

        anfang = (await db.execute(text(_anfang_sql()), {"a": anlage_id})).all()
        a = ausnahme_ab_erstem_stand()        # Nachtrag N4: im Lauf «umgelegte Tage» beginnt ein Kanal mit seiner ersten Zeile
        ab_erstem = a.keys if a is not None and a.anlage_id == anlage_id else frozenset()
        beginn = {key: int(erste) for key, erste, ist_beginn, _v in anfang if ist_beginn or key in ab_erstem}
        mit_zeile = frozenset(key for key, *_r in anfang)
        erster_stand = frozenset(key for key, _e, ist_beginn, _v in anfang
                                 if key in beginn and (ist_beginn == BEGINN_MQTT or (not ist_beginn and key in ab_erstem)))
        kw = dict(beginn=beginn, mit_zeile=mit_zeile, ab_erstem_stand=erster_stand,
                  erste={key: int(e) for key, e, *_r in anfang})
        if not any(v for *_r, v in anfang):
            return BewusstLeer(**kw)
        ids = list((await db.execute(select(KanalQuelle.kanal_id).join(Kanal, Kanal.id == KanalQuelle.kanal_id).where(
            and_(Kanal.anlage_id == anlage_id, KanalQuelle.verworfen_ts.is_not(None))).distinct())).scalars().all())
        if not ids:
            return BewusstLeer(**kw)
        keys = dict((await db.execute(select(Kanal.id, Kanal.key).where(Kanal.id.in_(ids)))).all())
        quellen: dict[int, list] = {}
        for q in (await db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id.in_(ids))
                                   .order_by(KanalQuelle.kanal_id, KanalQuelle.gueltig_ab))).scalars().all():
            quellen.setdefault(q.kanal_id, []).append(q)
        erste = dict((await db.execute(select(KanalStatistik.kanal_id, func.min(KanalStatistik.start_ts))
                                       .where(KanalStatistik.kanal_id.in_(ids)).group_by(KanalStatistik.kanal_id))).all())
        out = {}
        for kid, qs in quellen.items():
            abschnitte = tuple((q.gueltig_ab, qs[i + 1].gueltig_ab if i + 1 < len(qs) else None, q.verworfen_ts is not None)
                               for i, q in enumerate(qs))
            out[keys[kid]] = (erste.get(kid), abschnitte)
        return BewusstLeer(out, **kw)

    from backend.services.kanal.lesen import ausnahme_ab_erstem_stand

    return await gemerkt(db, ("bewusst_leer", anlage_id, ausnahme_ab_erstem_stand()), _laden)


#: **Nachtrag N10 (Konzept Fassung 2 §1, Entscheid Gernot 28.11.2026):** die Regel-Felder — die Felder, nach deren Quelle eine
#: Auswahl-Regel wählt (Wallbox gegen E-Auto, Heimladung nach Quelle, abgeleiteter PV-Anteil; geschlossene Liste je Gerätetyp).
REGEL_FELDER: dict[str, tuple[str, ...]] = {
    "wallbox": ("ladung_kwh", "ladung_pv_kwh", "ladung_netz_kwh"),
    "e-auto": ("ladung_netz_kwh", "ladung_kwh", "ladung_pv_kwh"),
    # Regel 5 (K3: Gesamtzähler vor den feinen Achsen) und Regel 4 (gemessene Betriebsart-Zähler vor dem abgeleiteten Strom
    # je Betriebsart, ``kanal/modus_strom``), Entscheid Master 28.11.2026: die Stromfelder der Wärmepumpe.
    "waermepumpe": ("stromverbrauch_kwh", "strom_heizen_kwh", "strom_warmwasser_kwh", "betriebsart_strom_heizen_kwh",
                    "betriebsart_strom_kuehlen_kwh", "betriebsart_strom_lueften_kwh", "betriebsart_strom_entfeuchten_kwh"),
}
#: Regel 1 (Wallbox-Ladezähler gegen E-Auto) gilt am Tag des Beginns stundengenau (Abschnitt 2l, ``feld_bis_grenze.
#: wallbox_vor_erstem_wert``): leer ist er nur an einem Tag ganz vor dem Beginn. Jedes andere Regel-Feld wechselt an der
#: Tagesgrenze — leer ist es an jedem Tag, den seine Quelle nicht ganz deckt (am Tag des Beginns zählt der bisherige Wert).
STUNDENGENAU = frozenset({("wallbox", "ladung_kwh")})


async def geloeschte_eauto_felder(db, anlage_id: int, datum: date, *, vor_beginn: bool = True) -> frozenset[str]:
    """**Die eine Menge der am Tag leeren Felder** (Nachtrag N10: H59 und R-D1 zusammengeführt). Ein Feld darin steht in der
    Auswahl des Tags wie «Keine» (``snapshot/feld_bis_grenze.ohne_geloeschte``): das Gerät zählt wie ohne dieses Feld.

    * **Teil 2s (H59 = B, Master 26.11.2026):** die Auswahl-Felder der E-Autos, die am Tag ``datum`` keine Werte haben, weil
      der Anwender sie gelöscht hat (``BewusstLeer.geloescht``): «Heim: Netz» gelöscht neben «Ladung gesamt» ⇒ die Ladung
      gesamt — auch nach «Keine» und vor der ersten Statistik-Stunde eines neuen Sensors.
    * **Vor dem Beginn seiner Quelle (R-D1, Gernot 22.11.2026; N10):** ein Regel-Feld (``REGEL_FELDER``), dessen Quelle nach dem
      Tag beginnt (bzw. am Tag, außer ``STUNDENGENAU``) oder das noch keinen Kanal mit Zeile hat (``BewusstLeer.vor_beginn``).
      Beginn ist nur der **bestätigte** (HA-Statistik über die Nachfüll-Marke, MQTT der erste Stand der ersten Quelle); im
      Zweifel ist das Feld nicht leer. Eine frühere Quelle des Felds zählt mit (der Kanal des Felds). Bis die neue Quelle
      liefert, zählt weiter, was vorher galt; danach gilt die Zuordnung (Lücke = Zählerlücke wie HA).

    Die Menge hat eine Tagesart (``feld_bis_grenze.tag_art``): wer die Auswahl je Tag merkt, merkt sie mit. Ohne Gerät mit
    Regel-Feld und ohne verworfene Quelle leer. ``vor_beginn=False``: nur H59 — für die Prüfungen, die bei der Zuordnung von
    heute bleiben (Abdeckungs-Check, MQTT-Topic-Erwartung; Konzept N10 §3: kein Befund kommt hinzu oder verschwindet)."""
    if db is None or not isinstance(getattr(db, "info", None), dict):
        return frozenset()      # keine Sitzung (Attrappe): wie ``zeitpunkt.lade_wechsel``
    geloescht = await _geloeschte_felder(db, anlage_id, datum)
    return geloescht | await _vor_beginn_felder(db, anlage_id, datum) if vor_beginn else geloescht


#: Die Felder eines Geräts, die an Stelle eines Regel-Felds zählen, solange es leer ist (über die Regel-Felder hinaus): beim
#: E-Auto der Fahrverbrauch (Heimlade-Kaskade, N-555).
WEITERE_QUELLEN: dict[str, tuple[str, ...]] = {"e-auto": ("verbrauch_kwh",)}
#: Ein Regel-Feld, an dessen Stelle am Tag seines Beginns nur ein Wert **derselben Größe** treten kann (Entscheid Master H-N10-4):
#: «Heim: PV» — nur der abgeleitete PV-Anteil desselben Geräts; «Ladung gesamt» ist eine andere Größe. Fehlt er an dem Tag,
#: wird das Feld am Tag seines Beginns nicht geleert (es zählt ab seiner ersten Stunde, wie in Home Assistant).
GLEICHE_GROESSE: dict[str, str] = {"ladung_pv_kwh": "abgeleitet:inv:{i}:ladung_pv_kwh"}


async def _regel_schluessel(db, anlage_id: int) -> dict[str, tuple[bool, tuple[str, ...]]]:
    """``{inv:<id>:<feld>: (stundengenau, Geschwister)}`` der Regel-Felder der Geräte der Anlage — Geschwister sind die übrigen
    Felder desselben Geräts, die an seiner Stelle zählen können. Im Lade-Kontext einer Anfrage einmal."""
    from backend.services.kanal.lade_kontext import sitzung_gemerkt

    async def _laden() -> dict[str, tuple[bool, tuple[str, ...]]]:
        rows = (await db.execute(select(Investition.id, Investition.typ).where(and_(
            Investition.anlage_id == anlage_id, Investition.typ.in_(list(REGEL_FELDER)))))).all()
        out = {}
        for i, typ in rows:
            alle = (*REGEL_FELDER[typ], *WEITERE_QUELLEN.get(typ, ()))
            for f in REGEL_FELDER[typ]:
                ersatz = GLEICHE_GROESSE.get(f)
                out[f"inv:{i}:{f}"] = ((typ, f) in STUNDENGENAU, (ersatz.format(i=i),) if ersatz else
                                       tuple(f"inv:{i}:{g}" for g in alle if g != f))
        return out

    return await sitzung_gemerkt(db, ("regel_schluessel", anlage_id), _laden)


async def _vor_beginn_felder(db, anlage_id: int, datum: date) -> frozenset[str]:
    """N10: die Regel-Felder, die am Tag vor dem bestätigten Beginn ihrer Quelle liegen (``geloeschte_eauto_felder``) — und,
    außer ``STUNDENGENAU``, am Tag ihres Beginns, wenn ein Geschwister-Feld desselben Geräts den Tag ganz deckt (dann zählt der
    bisherige Wert den ganzen Tag; ohne bisherigen Wert zählt das Feld ab seiner ersten Stunde, wie in Home Assistant)."""
    from backend.services.kanal.fenster import tagesfenster

    regel = await _regel_schluessel(db, anlage_id)
    if not regel:
        return frozenset()
    leer = await leer_fuer_regeln(db, anlage_id)
    von, bis = tagesfenster(datum)
    frueher = await _fruehere_quelle_bis(db, anlage_id)
    staende = await _mit_staenden(db, anlage_id, leer, regel)
    zugeordnet = await _zugeordnete_felder(db, anlage_id)
    return frozenset(k for k, (stunde, geschwister) in regel.items()
                     if k in zugeordnet and not frueher(k, von) and (
                         (leer.vor_beginn(k, von, bis) and k not in staende) or (
                             not stunde and von < (leer.beginn.get(k) or von) < bis
                             and any(leer.deckt_ab(g, von) for g in geschwister))))


async def _zugeordnete_felder(db, anlage_id: int) -> frozenset[str]:
    """N10 (Entscheid Master H-N10-5): die heute zugeordneten Felder (Sensor aus Home Assistant oder eine Quelle wie MQTT bzw.
    Connector, nicht «Keine») — nur ein zugeordnetes Feld liegt «vor dem Beginn seiner Quelle» (R-D1); ein nie zugeordnetes Feld
    ist kein leeres Regel-Feld (sonst verlangte die Auswahl seinetwegen den abgeleiteten Anteil vor dem Tag, an dem ihn ein Gerät
    braucht, H-2). Je Sitzung bis zum nächsten Schreiben gemerkt."""
    from backend.services.kanal.lade_kontext import sitzung_gemerkt
    from backend.services.snapshot.keys import QUELLE_KEINE_ENERGY

    async def _laden() -> frozenset[str]:
        a = await db.get(Anlage, anlage_id)
        m = (a.sensor_mapping if a is not None else None) or {}
        quellen = m.get("quellen") if isinstance(m.get("quellen"), dict) else {}
        out = set()
        for i, inv in ((m.get("investitionen") or {}) if isinstance(m.get("investitionen"), dict) else {}).items():
            for f, cfg in ((inv.get("felder") or {}) if isinstance(inv, dict) else {}).items():
                if isinstance(cfg, dict) and cfg.get("strategie") == "sensor" and cfg.get("sensor_id"):
                    out.add(f"inv:{i}:{f}")
        for fid, q in quellen.items():
            if isinstance(fid, str) and fid.startswith("inv_energy_") and isinstance(q, dict) \
                    and q.get("quelle") not in (None, QUELLE_KEINE_ENERGY):
                i, _, f = fid[len("inv_energy_"):].partition("_")
                out.add(f"inv:{i}:{f}")
        return frozenset(out)
    return await sitzung_gemerkt(db, ("zugeordnete_felder", anlage_id), _laden)


async def _mit_staenden(db, anlage_id: int, leer: "BewusstLeer", regel: dict) -> frozenset[str]:
    """N10 (Entscheid Master H-N10-4, «im Zweifel nicht leer»): die Regel-Felder ohne Kanal-Zeile, für die eedc Zählerstände führt
    (``sensor_snapshots``, Connector und Bestand) — sie haben Werte, auch wenn ihr Kanal noch keine Zeile trägt
    (``BewusstLeer.vor_beginn``, Zweig «noch kein Kanal»). Je Sitzung bis zum nächsten Schreiben gemerkt."""
    from backend.models.sensor_snapshot import SensorSnapshot
    from backend.services.kanal.lade_kontext import sitzung_gemerkt

    ohne = sorted(k for k in regel if k not in leer.mit_zeile)
    if not ohne or not leer.kanal_aera:
        return frozenset()

    async def _laden() -> frozenset[str]:
        return frozenset((await db.execute(select(SensorSnapshot.sensor_key).where(and_(
            SensorSnapshot.anlage_id == anlage_id, SensorSnapshot.sensor_key.in_(ohne))).distinct())).scalars().all())
    return await sitzung_gemerkt(db, ("mit_staenden", anlage_id, tuple(ohne)), _laden)


async def leer_fuer_regeln(db, anlage_id: int) -> "BewusstLeer":
    """``bewusst_leer`` für die Menge der leeren Felder und den Beginn der Wallbox — außerhalb einer Anfrage je Sitzung bis
    zum nächsten Schreiben gemerkt (``lade_kontext.sitzung_gemerkt``, Nachtrag N10: sie wird je Tag gefragt)."""
    from backend.services.kanal.lade_kontext import sitzung_gemerkt
    from backend.services.kanal.lesen import ausnahme_ab_erstem_stand

    return await sitzung_gemerkt(db, ("leer_fuer_regeln", anlage_id, ausnahme_ab_erstem_stand()),
                                 lambda: bewusst_leer(db, anlage_id))


async def leistung_beginn_der_wallboxen(db, anlage_id: int) -> dict[str, int]:
    """**Nachtrag N10, Regel 6:** ``{inv_id: Unix-Zeit}`` — je Wallbox der bestätigte Beginn ihres Leistungs-Kanals
    (``inv:<id>:leistung_w``, Mittelwert: Spiegel der HA-Statistik bzw. MQTT-Mitschrift) nach derselben Regel wie jeder
    Kanal (``kanal/lesen._quellbeginn_sql``: HA-Statistik über die Nachfüll-Marke, MQTT der erste Stand). Aus der
    Datenbank, kein Abruf an Home Assistant. Ein Kanal ohne bestätigten Beginn fehlt (im Zweifel gilt die Regel wie bisher)."""
    from sqlalchemy import text

    from backend.services.kanal.lesen import _quellbeginn_sql

    if db is None or not isinstance(getattr(db, "info", None), dict):
        return {}               # keine Sitzung (Attrappe): wie ``geloeschte_eauto_felder`` — die Regel gilt wie bisher
    wallboxen = {str(i) for i in (await db.execute(select(Investition.id).where(
        Investition.anlage_id == anlage_id, Investition.typ == "wallbox"))).scalars().all()}
    if not wallboxen:
        return {}
    sql = f"""SELECT x.key, x.erste FROM (SELECT k.id AS kid, k.key AS key, (SELECT MIN(s.start_ts) FROM kanal_statistik s
        WHERE s.kanal_id = k.id AND s.mean IS NOT NULL) AS erste FROM kanal k WHERE k.anlage_id = :a AND k.art = 'mean'
        AND k.key LIKE 'inv%leistung_w') x WHERE x.erste IS NOT NULL AND {_quellbeginn_sql('x.kid', 'x.erste')} IS NOT NULL"""
    out: dict[str, int] = {}
    for key, erste in (await db.execute(text(sql), {"a": anlage_id})).all():
        teile = str(key).split(":")
        if len(teile) == 3 and teile[2] == "leistung_w" and teile[1] in wallboxen:
            out[teile[1]] = int(erste)
    return out


#: Nachtrag N10 (Klasse K, Entscheid Master 28.11.2026): je Sitzung der Beginn der HA-Statistik je Sensor (``db.info``).
_HA_BEGINN = "eedc_n10_ha_beginn"


async def _ha_regel_felder(db, anlage) -> tuple[frozenset, dict[str, int]]:
    """Die Regel-Felder mit einem Sensor aus Home Assistant und je Feld der Beginn seiner HA-Statistik
    (``ha_statistik_rand.erste_zeile``) — je Sitzung und Sensor einmal gelesen (ein Lesen je Lauf, kein Abruf je Tag). Kann der
    Beginn nicht gelesen werden (kein Recorder, Fehler, keine Zeile), fehlt das Feld im Beginn: die Regel gilt dort nicht."""
    import time

    from backend.services.ha_statistics_service import get_ha_statistics_service
    from backend.services.ha_statistik_rand import erste_zeile

    regel = await _regel_schluessel(db, anlage.id)
    invs = (anlage.sensor_mapping or {}).get("investitionen") or {}
    sensor = {}
    for k in regel:
        _x, i, f = k.split(":")
        cfg = ((invs.get(i) or {}).get("felder") or {}).get(f)
        sid = cfg.get("sensor_id") if isinstance(cfg, dict) and cfg.get("strategie") == "sensor" else None
        if sid and not str(sid).startswith(("eingefroren:", "regel_null:")):
            sensor[k] = str(sid)
    merk = db.info.setdefault(_HA_BEGINN, {})
    svc = get_ha_statistics_service()
    beginn: dict[str, int] = {}
    for k, sid in sensor.items():
        if (anlage.id, sid) not in merk:
            try:
                z = await asyncio.to_thread(erste_zeile, svc, sid, time.time() + 3600) if svc.is_available else None
            except Exception:  # noqa: BLE001 — im Zweifel gilt die Regel nicht
                z = None
            merk[(anlage.id, sid)] = None if z is None else int(z["start_ts"])
        if merk[(anlage.id, sid)] is not None:
            beginn[k] = merk[(anlage.id, sid)]
    return frozenset(sensor), beginn


async def leere_felder_tagesweg(db, anlage, datum: date) -> frozenset[str]:
    """**Die Menge der leeren Felder im Tagesweg aus Home Assistant** (Nachtrag N10, Klasse K, Entscheid Master 28.11.2026 —
    Gernots Prämisse «es gilt der zugeordnete Sensor, soweit Home Assistant ihm Statistik führt»): wie
    ``geloeschte_eauto_felder``, aber für ein Feld mit HA-Sensor entscheidet der Beginn seiner HA-Statistik (``_ha_regel_felder``),
    nicht die erste Zeile seines Kanals; ohne lesbaren HA-Beginn ist es nicht leer. MQTT-Felder behalten ihre Definition (erster
    Stand der ersten Quelle). Leser: der Tagesweg (``snapshot/lts_aggregator``: ``aggregate_day``, Neuaufbau, HA-Vergleich)."""
    if db is None or not isinstance(getattr(db, "info", None), dict):
        return frozenset()
    from backend.services.kanal.fenster import tagesfenster

    regel = await _regel_schluessel(db, anlage.id)
    if not regel:
        return await _geloeschte_felder(db, anlage.id, datum)
    ha_felder, ha_beginn = await _ha_regel_felder(db, anlage)
    leer = await leer_fuer_regeln(db, anlage.id)
    von, bis = tagesfenster(datum)
    frueher = await _fruehere_quelle_bis(db, anlage.id)

    def _deckt(g: str) -> bool:
        if g in ha_felder and frueher(g, von):
            return True
        return (ha_beginn.get(g) or bis) <= von if g in ha_felder else leer.deckt_ab(g, von)

    out = set()
    zugeordnet = await _zugeordnete_felder(db, anlage.id)
    for k, (stunde, geschwister) in regel.items():
        if k not in zugeordnet:
            continue                # nie zugeordnet: kein leeres Regel-Feld (R-D1 gilt dem zugeordneten Feld)
        if k in ha_felder and frueher(k, von):
            continue                # eine frühere Quelle des Felds führt am Tag Werte (Feld, nicht Sensor)
        if k not in ha_felder:
            if frueher(k, von):
                continue
            if (leer.vor_beginn(k, von, bis) and k not in await _mit_staenden(db, anlage.id, leer, regel)) or (
                    not stunde and von < (leer.beginn.get(k) or von) < bis
                                                and any(leer.deckt_ab(g, von) for g in geschwister)):
                out.add(k)
            continue
        b = ha_beginn.get(k)
        if b is not None and (b >= bis or (not stunde and von < b < bis and any(_deckt(g) for g in geschwister))):
            out.add(k)
    return await _geloeschte_felder(db, anlage.id, datum) | frozenset(out)


async def wallbox_beginn_tagesweg(db, anlage) -> dict[str, int]:
    """Der Beginn je Wallbox-Ladezähler im Tagesweg aus Home Assistant (Klasse K): mit HA-Sensor der Beginn seiner HA-Statistik
    (erste Stunde, Anfangsstand 0), sonst ``feld_bis_grenze.wallbox_beginn`` (Kanal, MQTT)."""
    from backend.services.snapshot.feld_bis_grenze import wallbox_beginn

    kanal = await wallbox_beginn(db, anlage.id)
    if not isinstance(getattr(db, "info", None), dict):
        return kanal
    ha_felder, ha_beginn = await _ha_regel_felder(db, anlage)
    stunde = [k for k, (s, _g) in (await _regel_schluessel(db, anlage.id)).items() if s]
    frueher = await _fruehere_quelle_bis(db, anlage.id)
    # Führt eine frühere Quelle des Felds bis zum Beginn des heutigen Sensors Werte, ist der Beginn ein Sensorwechsel (die
    # Grenze des Wechsels gilt stundengenau) und kein Beginn des Felds.
    from backend.services.snapshot.feld_bis_grenze import eauto_erster_wert

    eauto = await eauto_erster_wert(db, anlage.id, (await leer_fuer_regeln(db, anlage.id)).erste, ha_beginn)
    return {k: (ha_beginn[k] if k in ha_felder else kanal[k]) for k in stunde
            if (k in ha_felder and k in ha_beginn and not frueher(k, ha_beginn[k] - 1)
                and eauto is not None and eauto < ha_beginn[k])
            or (k not in ha_felder and k in kanal)}


async def _fruehere_quelle_bis(db, anlage_id: int):
    """N10 (Entscheid Master H-N10-4, «eine frühere Quelle des Felds zählt mit»): ``(key, ts) -> bool`` — gilt um ``ts`` für das
    Feld eine frühere Quelle, die Werte führte (ein verzeichneter Wechsel danach mit ``vorher`` HA, MQTT, eingefroren oder
    unbekannt, nicht «Keine» und nicht «Daten vor der Änderung löschen»)? Aus den verzeichneten Wechseln der Sitzung
    (``zuordnung_wechsel.zeitpunkt.lade_wechsel``)."""
    from backend.services.zuordnung_wechsel.abfrage import GRUND_LOESCHEN
    from backend.services.zuordnung_wechsel.quelle import ART_KEINE
    from backend.services.zuordnung_wechsel.zeitpunkt import lade_wechsel

    wechsel = await lade_wechsel(db, anlage_id)

    def _frueher(key: str, ts: int) -> bool:
        z = datetime.fromtimestamp(ts)
        spaetere = [w for w in wechsel.get(key) or () if w.aufgehoben_durch is None and w.ab_ts > z]
        if not spaetere:
            return False
        w = min(spaetere, key=lambda x: (x.ab_ts, x.id or 0))
        art = w.vorher.get("art") if isinstance(w.vorher, dict) else None
        return w.grund != GRUND_LOESCHEN and art != ART_KEINE
    return _frueher


async def _geloeschte_felder(db, anlage_id: int, datum: date) -> frozenset[str]:
    """Teil 2s (H59): die Auswahl-Felder der E-Autos mit gelöschten Werten am Tag (``geloeschte_eauto_felder``). Ohne
    verworfene Quelle leer (keine Abfrage)."""
    from backend.models.investition import Investition
    from backend.services.kanal.fenster import tagesfenster
    from backend.services.snapshot.feld_bis_grenze import EAUTO_AUSWAHL_FELDER

    kandidaten = {k for k in await _verworfene_schluessel(db, anlage_id)
                  if k.startswith("inv:") and k.count(":") == 2 and k.rsplit(":", 1)[1] in EAUTO_AUSWAHL_FELDER}
    if not kandidaten:
        return frozenset()
    autos = {str(i) for i in (await db.execute(select(Investition.id).where(and_(
        Investition.anlage_id == anlage_id, Investition.typ == "e-auto")))).scalars().all()}
    leer = await bewusst_leer(db, anlage_id)
    von, bis = tagesfenster(datum)
    return frozenset(k for k in kandidaten if k.split(":")[1] in autos and leer.geloescht(k, von, bis, frozenset(kandidaten)))


async def _verworfene_schluessel(db: AsyncSession, anlage_id: int) -> frozenset[str]:
    """Die Kanal-Schlüssel der Anlage mit einer verworfenen Quelle — EINE kleine Abfrage, im Lade-Kontext einer Anfrage einmal
    (ohne solchen Kanal fragt ``geloeschte_eauto_felder`` nichts weiter)."""
    from backend.services.kanal.lade_kontext import gemerkt

    async def _laden() -> frozenset[str]:
        return frozenset((await db.execute(select(Kanal.key).join(KanalQuelle, KanalQuelle.kanal_id == Kanal.id).where(and_(
            Kanal.anlage_id == anlage_id, KanalQuelle.verworfen_ts.is_not(None))).distinct())).scalars().all())

    return await gemerkt(db, ("verworfene_schluessel", anlage_id), _laden)


# ── Ergebnisform Tag ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class KanalTag:
    """Ein Tag aus den Kanälen in der Form, die die Tages-Leser aus Tages- und Stundenzeilen lesen."""

    datum: date
    fassung: str
    #: wie ``TagesZusammenfassung.komponenten_kwh`` (Zähler-Teil, ``round(v, 2)`` wie ``baue_zusammenfassung``).
    komponenten_kwh: dict[str, float]
    #: #406-Marken wie ``TagesTabelle.pv_marken`` (``source_provenance`` der Tageszeile).
    pv_marken: dict[str, str]
    #: wie ``TagesZusammenfassung.verworfen`` — die Regelmarke; ``{}`` ohne Befund. In (b) immer ``{}``.
    verworfen: dict[str, float]
    #: wie ``bilanz_aus_stundenrows(Stundenzeilen, verworfen=…)``.
    bilanz: TagesBilanz
    #: Zahl der Stundenzeilen, die die Bilanz trägt (Belegdichte wie im Bestand; (b) rechnet ohne Stunden: 0).
    stunden: int = 0
    nachtrag: dict[str, float] = field(default_factory=dict)
    #: Weg 2 (E4a-2): ``max(0, Σ Geräte − Anlagenzähler)``; sonst ``None``. Bewertet nur unter dem Messpunkt-Vertrag
    #: (N-588, ``pv_verteilung.wandlungsverluste_grund``) — ``verluste_grund`` nennt, warum nicht.
    wandlungsverluste_kwh: Optional[float] = None
    verluste_grund: Optional[str] = None

    @property
    def source_provenance(self) -> dict:
        """Die Marken in der Form, in der ``TagesZusammenfassung.source_provenance`` sie trägt (gelesen wird nur
        ``abgeleitet``, ``core/berechnungen/energie.py::bkw_gemessen_kwh_je_investition``)."""
        return {f"komponenten_kwh.{k}": {"abgeleitet": v} for k, v in self.pv_marken.items()}


def _stundenzeilen(tabelle: TagesTabelle) -> list[SimpleNamespace]:
    """Die Stundenzeilen, wie ``aggregate_day`` sie aus der Tagestabelle schreibt — über dieselben Funktionen
    (``zaehlerwerte_der_stunde`` + ``rund``), nur nicht in die Datenbank."""
    from backend.services.energie_profil.aggregator import rund, zaehlerwerte_der_stunde

    kontext = SimpleNamespace(kwh_pro_stunde=tabelle.stunden)
    zeilen = []
    for h in range(24):
        z = zaehlerwerte_der_stunde(h, kontext)
        zeilen.append(SimpleNamespace(
            stunde=h, pv_kw=rund(z.pv_kw, 3), verbrauch_kw=rund(z.verbrauch_kw, 3),
            einspeisung_kw=rund(z.einspeisung_kw, 3), netzbezug_kw=rund(z.netzbezug_kw, 3),
            batterie_kw=rund(z.batterie_kw, 3), waermepumpe_kw=rund(z.waermepumpe_kw, 3),
            wallbox_kw=rund(z.wallbox_kw, 3), spannen=z.spannen,
        ))
    return zeilen


def _tag_wie_bestand(anlage, invs_by_id: dict, datum: date, eintraege: list[TabellenEintrag],
                     quelle: KanalAlsHaQuelle) -> Optional[KanalTag]:
    """(a) Slot-Tabelle aus dem unveränderten HA-Leser, Tagesrechnung ``baue_tagestabelle`` — wie
    ``lts_aggregator.lts_tagestabelle``."""
    eigene = list(dict.fromkeys(e.schluessel for e in eintraege))
    reihen = quelle.get_hourly_slots_for_day(eigene, datum)
    if not reihen or not any(k in eigene for k in reihen):
        return None
    tabelle = baue_tagestabelle(
        anlage, invs_by_id, datum, eintraege,
        {k: {h: (s.delta, s.n) for h, s in r.slots.items()} for k, r in reihen.items() if k in eigene},
    )
    zeilen = _stundenzeilen(tabelle)
    return KanalTag(
        datum=datum, fassung=FASSUNG_WIE_BESTAND,
        komponenten_kwh={k: round(v, 2) for k, v in tabelle.komponenten_kwh.items()},
        pv_marken=dict(tabelle.pv_marken), verworfen=dict(tabelle.verworfen),
        bilanz=bilanz_aus_stundenrows(zeilen, verworfen=tabelle.verworfen),
        stunden=len(zeilen), nachtrag=dict(tabelle.nachtrag),
    )


def _tag_wie_ha(anlage, invs_by_id: dict, datum: date, eintraege: list[TabellenEintrag],
                deltas: dict[str, Optional[float]], quelle: KanalAlsHaQuelle) -> Optional[KanalTag]:
    """(b) Kanal-Δ über das Tagesfenster, komponiert mit den Layer-Funktionen; kein R3, kein R4."""
    eintraege = resolve_either_or_eintraege(
        eintraege, gruppe_fn=lambda e: e.gruppe, hat_tagesdaten_fn=lambda e: deltas.get(e.schluessel) is not None,
    )
    mit = [e for e in eintraege if deltas.get(e.schluessel) is not None]
    if not mit:
        return None
    alle_invs = list(invs_by_id.values())
    aggregat_key = f"basis:{PV_AGGREGAT_BASIS_FELD}"
    pv_aggregat, einzel_eintraege = _ha_pv_eintraege(mit, deltas, aggregat_key)
    pv_quelle = _ha_pv_quelle(quelle, datum, alle_invs, aggregat_key, pv_aggregat, einzel_eintraege)
    komponenten, kat_summe, eigen_kwh = _ha_komponenten(
        mit, deltas, aggregat_key, pv_quelle, einzel_eintraege, alle_invs)
    pv_marken = _ha_aggregat_aufloesen(
        quelle, datum, alle_invs, aggregat_key, pv_quelle, einzel_eintraege, eigen_kwh, komponenten)
    zeilen = _ha_bilanz_zeilen(kat_summe)
    return KanalTag(
        datum=datum, fassung=FASSUNG_WIE_HA,
        komponenten_kwh={k: round(v, 2) for k, v in komponenten.items()},
        pv_marken=pv_marken, verworfen={}, bilanz=bilanz_aus_stundenrows(zeilen, verworfen={}), stunden=0,
    )


# ── Phasen von _tag_wie_ha (RF-39, 23.10.2026) ─────────────────────────────
# Reiner Umzug in Lesereihenfolge: dieselben Layer-Aufrufe in derselben Reihenfolge, dieselben Additionen und
# Rundungen, `komponenten` ist dasselbe Objekt (Phase 4 nimmt das Aggregat heraus und setzt die Auflösung ein).


def _ha_pv_eintraege(mit: list[TabellenEintrag], deltas: dict[str, Optional[float]], aggregat_key: str):
    """Phase 1: PV-Einträge des Tages — Σ Anlagenzähler-Δ und die Einzelzähler je Investition (mit Δ)."""
    pv_aggregat: Optional[float] = None
    einzel_eintraege: dict[str, list[tuple[TabellenEintrag, float]]] = {}
    for e in mit:
        if e.kategorie != "pv":
            continue
        if e.sensor_key == aggregat_key:
            pv_aggregat = (pv_aggregat or 0.0) + deltas[e.schluessel]
        else:
            einzel_eintraege.setdefault(e.sensor_key.split(":", 2)[1], []).append((e, deltas[e.schluessel]))
    return pv_aggregat, einzel_eintraege


def _ha_pv_quelle(quelle: KanalAlsHaQuelle, datum: date, alle_invs: list, aggregat_key: str,
                  pv_aggregat: Optional[float], einzel_eintraege: dict) -> str:
    """Phase 2: PV-Tages-Präzedenz (Einzel- oder Anlagenzähler) — je Stunde nur mit Aggregat UND Einzelzählern."""
    # ⚑ H1: die PV-Tages-Präzedenz fragt je STUNDE, ob jeder erwartete Erzeuger einen Slot hat
    # (`einzel_deckt_den_tag`). Sie bekommt deshalb die ungefilterten Stunden-Slots derselben Kanäle (kein R3/R4) —
    # nur wenn Aggregat UND Einzelzähler da sind; sonst entscheidet das Vorhandensein allein (dann ist die Wahl
    # stundenunabhängig).
    if einzel_eintraege and pv_aggregat is not None:
        reihen = quelle.get_hourly_slots_for_day(
            [aggregat_key, *[e.schluessel for lst in einzel_eintraege.values() for e, _d in lst]], datum)
        agg = reihen.get(aggregat_key)
        gedeckt: dict[int, set[str]] = {}
        for inv_id, lst in einzel_eintraege.items():
            for e, _d in lst:
                for h in (reihen[e.schluessel].slots if e.schluessel in reihen else ()):
                    gedeckt.setdefault(h, set()).add(inv_id)
        stunden = set(gedeckt) | set(agg.slots if agg else ())
        pv_quelle = waehle_pv_quelle(
            erwartete_ids=erwartete_erzeuger_ids(alle_invs, datum),
            gedeckte_ids_je_slot={h: ergaenze_kinder_deckung(gedeckt.get(h, set()), alle_invs) for h in stunden},
            aggregat_je_slot={h: (agg.slots[h].delta if agg and h in agg.slots else None) for h in stunden},
        )
    else:
        pv_quelle = waehle_pv_quelle(
            erwartete_ids=erwartete_erzeuger_ids(alle_invs, datum),
            gedeckte_ids_je_slot={0: ergaenze_kinder_deckung(einzel_eintraege.keys(), alle_invs)},
            aggregat_je_slot={0: pv_aggregat},
        )
    return pv_quelle


def _ha_komponenten(mit: list[TabellenEintrag], deltas: dict[str, Optional[float]], aggregat_key: str,
                    pv_quelle: str, einzel_eintraege: dict, alle_invs: list):
    """Phase 3: Komponenten und Kategorie-Summen aus den Δ; BKW-Rest der Einzelzähler (oder ihr Eigenwert für
    die Aggregat-Auflösung)."""
    komponenten: dict[str, float] = {}
    kat_summe: dict[str, float] = {}

    def _nimm(kat: str, target: str, wert: float) -> None:
        kat_summe[kat] = kat_summe.get(kat, 0.0) + wert
        komponenten[target] = komponenten.get(target, 0.0) + wert

    for e in mit:
        if e.kategorie == "pv":
            if e.sensor_key == aggregat_key and pv_quelle == QUELLE_AGGREGAT:
                _nimm("pv", e.target_key, deltas[e.schluessel])
            continue
        _nimm(e.kategorie, e.target_key, e.vorzeichen * deltas[e.schluessel])

    eigen_kwh: dict[str, float] = {}
    if einzel_eintraege and pv_quelle in (QUELLE_EINZEL, QUELLE_AGGREGAT):
        einzel = {inv_id: sum(d for _e, d in lst) for inv_id, lst in einzel_eintraege.items()}
        rest = bkw_restwerte(alle_invs, einzel)
        for inv_id, lst in einzel_eintraege.items():
            wert = rest.get(inv_id, einzel[inv_id])
            if pv_quelle == QUELLE_AGGREGAT:
                eigen_kwh[inv_id] = wert
            else:
                _nimm("pv", lst[0][0].target_key, wert)
    return komponenten, kat_summe, eigen_kwh


def _ha_aggregat_aufloesen(quelle: KanalAlsHaQuelle, datum: date, alle_invs: list, aggregat_key: str,
                           pv_quelle: str, einzel_eintraege: dict, eigen_kwh: dict[str, float],
                           komponenten: dict[str, float]) -> dict[str, str]:
    """Phase 4: Auflösung des Anlagenzählers auf die Erzeuger (N-623) IN ``komponenten``; gibt die #406-Marken."""
    pv_marken: dict[str, str] = {}
    if pv_quelle == QUELLE_AGGREGAT and PV_AGGREGAT_BASIS_FELD in komponenten:
        aggregat = komponenten.pop(PV_AGGREGAT_BASIS_FELD)
        # ⚑ H1: `gemessene_tageswerte` fragt je STUNDE — die ungefilterten Slots derselben Kanäle (kein R3/R4).
        schluessel_je_inv = {inv_id: [e.schluessel for e, _d in lst] for inv_id, lst in einzel_eintraege.items()}
        reihen = quelle.get_hourly_slots_for_day(
            [aggregat_key, *[s for lst in schluessel_je_inv.values() for s in lst]], datum)
        agg_reihe = reihen.get(aggregat_key)
        aggregat_je_stunde = {h: s.delta for h, s in (agg_reihe.slots.items() if agg_reihe else ())}
        eigen_stunden: dict[str, set[int]] = {}
        eigen_buendel: dict[str, float] = {}
        for inv_id, keys in schluessel_je_inv.items():
            for k in keys:
                for h, s in (reihen[k].slots.items() if k in reihen else ()):
                    eigen_stunden.setdefault(inv_id, set()).add(h)
                    if s.n > 1:
                        eigen_buendel[inv_id] = eigen_buendel.get(inv_id, 0.0) + abs(s.delta)
        gemessen = gemessene_tageswerte(
            aggregat_kwh=aggregat, aggregat_je_stunde=aggregat_je_stunde, eigen_kwh=eigen_kwh,
            eigen_stunden=eigen_stunden, eigen_buendel_kwh=eigen_buendel, gesperrt=set(),
        )
        aufloesung = loese_aggregat_tag_auf(
            aggregat_kwh=aggregat, gemessen=gemessen, mit_zaehler=set(eigen_kwh),
            investitionen=alle_invs, datum=datum,
        )
        typ_je_id = {inv.id: getattr(inv, "typ", None) for inv in alle_invs}
        for inv_id, wert in aufloesung.werte.items():
            praefix = _TYP_KEY_PREFIX.get(typ_je_id.get(inv_id))
            if praefix is None:
                continue
            komponenten[f"{praefix}{inv_id}"] = wert
            if inv_id in aufloesung.verteilt:
                pv_marken[f"{praefix}{inv_id}"] = ABGELEITET_KWP_ANTEIL
    else:
        komponenten.pop(PV_AGGREGAT_BASIS_FELD, None)
    return pv_marken


def _ha_bilanz_zeilen(kat_summe: dict[str, float]) -> list[SimpleNamespace]:
    """Phase 5: die Zeilen, aus denen ``bilanz_aus_stundenrows`` die Tagesbilanz bildet."""
    # Die Bilanz: dieselbe Layer-Funktion wie am Tag (Regel R7 — Mengen Σ, Gesamtverbrauch nach der HA-Formel,
    # EV = Direktverbrauch + Entladung). Ladung und Entladung tragen getrennte Zeilen, damit das Vorzeichen je
    # Zeile (``batterie_kw``) sie nicht verrechnet; Stundengrößen (Direktverbrauch, Überschuss, Defizit) bleiben 0
    # — sie sind stundengepaart und gehören nicht zur Bilanz-Gruppe (Bauplan §2: abgeleitete Kanäle, S3).
    pv_total = None
    if "pv" in kat_summe or "erzeugung_sonstiges" in kat_summe:
        pv_total = kat_summe.get("pv", 0.0) + kat_summe.get("erzeugung_sonstiges", 0.0)
    ladung = -kat_summe["ladung_batterie"] if "ladung_batterie" in kat_summe else None
    entladung = kat_summe.get("entladung_batterie")
    zeilen = [SimpleNamespace(
        pv_kw=pv_total, verbrauch_kw=None, einspeisung_kw=kat_summe.get("einspeisung"),
        netzbezug_kw=kat_summe.get("netzbezug"), batterie_kw=entladung,
        waermepumpe_kw=kat_summe.get("verbrauch_wp"),
    )]
    if ladung is not None:
        zeilen.append(SimpleNamespace(pv_kw=None, verbrauch_kw=None, einspeisung_kw=None, netzbezug_kw=None,
                                      batterie_kw=-ladung, waermepumpe_kw=None))
    return zeilen


# ── Laden einer Tagesfolge ──────────────────────────────────────────────────


@dataclass
class _Lauf:
    anlage: Any
    invs: list
    eintraege_je_tag: dict[date, list[TabellenEintrag]]
    kanaele: dict[str, Kanal]
    quelle: KanalAlsHaQuelle
    deltas_je_tag: dict[date, dict[str, Optional[float]]]


def _tage(von: date, bis: date) -> list[date]:
    out, d = [], von
    while d <= bis:
        out.append(d)
        d += timedelta(days=1)
    return out


async def _lauf_laden(db: AsyncSession, anlage_id: int, tage: list[date], *, fassung: str,
                      jetzt: Optional[int]) -> _Lauf:
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
    invs = list((await db.execute(select(Investition).where(Investition.anlage_id == anlage_id))).scalars().all())
    eintraege_je_tag: dict[date, list[TabellenEintrag]] = {}
    for tag in tage:
        invs_by_id = {str(i.id): i for i in invs if i.ist_aktiv_an(tag)}
        eintraege_je_tag[tag] = await zaehler_eintraege(db, anlage, invs_by_id, tag)
    keys = list(dict.fromkeys(e.schluessel for lst in eintraege_je_tag.values() for e in lst))
    kanaele = await kanaele_laden(db, anlage_id, keys)
    mengen = [k for k in kanaele.values() if k.art == ART_SUM]
    zeilen: dict[str, list[dict]] = {}
    deltas_je_tag: dict[date, dict[str, Optional[float]]] = {t: {} for t in tage}
    if mengen and tage:
        # Fassung (a) emuliert den Bestandstag und behält dessen Fenster (HA-Bauform S4, Entscheid Master zu E-S4-1
        # H-2 A): ab der Zeile, die Slot 23 des Vortags schließt (Index −1, `slot_konvention.tagesfenster_start_ts`) —
        # bis zum Ende des Kalendertags (`fenster.tagesfenster`, Fassung (b)); der HA-Leser nimmt je Tag nur seine Zeilen.
        von = tagesfenster_start_ts(tage[0])[0]
        bis = tagesfenster(tage[-1])[1]
        zeilen = await _zeilen_laden(db, mengen, von, bis, jetzt=jetzt)
        if fassung == FASSUNG_WIE_HA:
            from backend.services.kanal.lesen import reihe_stapel

            grenzen = [tagesfenster(t)[0] for t in tage] + [tagesfenster(tage[-1])[1]]
            if all(b > a for a, b in zip(grenzen, grenzen[1:])):
                je = await reihe_stapel(db, mengen, grenzen, jetzt=jetzt)
                for key, liste in je.items():
                    for tag, z in zip(tage, liste):
                        deltas_je_tag[tag][key] = z.delta if z.voll else None
    return _Lauf(anlage, invs, eintraege_je_tag, kanaele, KanalAlsHaQuelle(zeilen), deltas_je_tag)


def _tage_bis_soll_ende(tage: list[date], jetzt: Optional[int]) -> list[date]:
    """Nur Tage, deren Fenster vor dem Soll-Ende des Stundenlaufs begonnen hat — ein Tag ohne fällige Stunde hat
    noch keine Tageszeile (der Bestand schreibt den laufenden Tag erst mit seiner ersten Stunde)."""
    if jetzt is None:
        import time as _t
        jetzt = int(_t.time())
    se = soll_ende(jetzt)
    return [t for t in tage if tagesfenster(t)[0] < se]


async def tage_aus_kanaelen(
    db: AsyncSession, anlage_id: int, von: date, bis: date, *, fassung: str = FASSUNG_WIE_HA,
    jetzt: Optional[int] = None,
) -> dict[date, KanalTag]:
    """Je Tag ``von`` … ``bis`` (inklusive, nur Tage mit fälliger Stunde) ein ``KanalTag`` aus den Kanälen.

    Liest jeden Kanal einmal (``stunden_stapel`` über alle Tage; in (b) dazu ``reihe_stapel`` über die
    Tagesgrenzen). Ein Tag ohne Kanalwert fehlt (keine Aussage — wie ein Tag ohne Tageszeile). Wählt NICHT die
    Quelle — das ist ``bilanz_quellenwahl``; die Adapter rechnen, was die Kanäle sagen.
    """
    if fassung not in FASSUNGEN:
        raise ValueError(f"unbekannte Fassung {fassung!r}")
    tage = _tage_bis_soll_ende(_tage(von, bis), jetzt)
    if not tage:
        return {}
    lauf = await _lauf_laden(db, anlage_id, tage, fassung=fassung, jetzt=jetzt)
    out: dict[date, KanalTag] = {}
    for tag in tage:
        invs_by_id = {str(i.id): i for i in lauf.invs if i.ist_aktiv_an(tag)}
        eintraege = [e for e in lauf.eintraege_je_tag[tag] if e.schluessel in lauf.kanaele]
        if not eintraege:
            continue
        if fassung == FASSUNG_WIE_BESTAND:
            erg = _tag_wie_bestand(lauf.anlage, invs_by_id, tag, eintraege, lauf.quelle)
        else:
            erg = _tag_wie_ha(lauf.anlage, invs_by_id, tag, eintraege, lauf.deltas_je_tag[tag], lauf.quelle)
        if erg is not None:
            out[tag] = erg
    return out


# ── Monat (Tagesfenster-Monat, wie `lade_monats_summen_aus_tagen`) ──────────


def _letzter_tag(jahr: int, monat: int) -> date:
    return (date(jahr + 1, 1, 1) if monat == 12 else date(jahr, monat + 1, 1)) - timedelta(days=1)


def monats_summe_aus_tagen(tage: Iterable[KanalTag]) -> TagesMonatsSumme:
    """Ein Monat aus seinen Kanal-Tagen — DIESELBE Faltung wie der Bestand (``monats_aus_tagen.falte_monat``)."""
    tage = sorted(tage, key=lambda t: t.datum)
    return falte_monat(
        stunden_tage=[(t.datum, t.bilanz, t.stunden) for t in tage],
        tageszeilen=[TagesZeile(datum=t.datum, komponenten_kwh=t.komponenten_kwh,
                                source_provenance=t.source_provenance) for t in tage],
    )


async def monats_summen_aus_kanaelen(
    db: AsyncSession, anlage_id: int, *, von: MonatsSchluessel, bis: MonatsSchluessel,
    fassung: str = FASSUNG_WIE_HA, jetzt: Optional[int] = None,
) -> dict[MonatsSchluessel, TagesMonatsSumme]:
    """Je Monat ``von`` … ``bis`` (inklusive) eine ``TagesMonatsSumme`` aus den Kanälen — Fenster
    ``fenster.monatsfenster`` (Σ der Tagesfenster), Faltung ``falte_monat``. Die E-Mobilitäts-Aufteilung
    (``emob_ladung_*_abgeleitet_kwh``) ist NICHT Teil der Bilanz-Gruppe und bleibt hier leer (U5, Auftrag E4c);
    ``tage``/``stunden`` sind die Tage mit Kanalwert bzw. deren Stundenzeilen ((b): 0)."""
    liste = monate(von, bis)
    if not liste:
        return {}
    tage = await tage_aus_kanaelen(db, anlage_id, date(*liste[0], 1), _letzter_tag(*liste[-1]),
                                   fassung=fassung, jetzt=jetzt)
    je_monat: dict[MonatsSchluessel, list[KanalTag]] = {}
    for t in tage.values():
        je_monat.setdefault((t.datum.year, t.datum.month), []).append(t)
    return {m: monats_summe_aus_tagen(je_monat[m]) for m in liste if m in je_monat}


# ── Kalendermonat je Sensor (wie `get_monatswerte`) ─────────────────────────


async def kanal_je_sensor(db: AsyncSession, anlage_id: int) -> dict[str, str]:
    """``{HA-Entity: Kanal-Schlüssel}`` der Spiegel-Kanäle (geltende Quelle = die jüngste ``kanal_quelle``)."""
    zeilen = (await db.execute(
        select(Kanal.key, KanalQuelle.statistic_id, KanalQuelle.familie, KanalQuelle.gueltig_ab)
        .join(KanalQuelle, KanalQuelle.kanal_id == Kanal.id)
        .where(and_(Kanal.anlage_id == anlage_id, Kanal.art == ART_SUM))
        .order_by(Kanal.key, KanalQuelle.gueltig_ab)
    )).all()
    juengste: dict[str, tuple[Optional[str], str]] = {}
    for key, sid, familie, _ab in zeilen:
        juengste[key] = (sid, familie)
    return {sid: key for key, (sid, familie) in juengste.items() if familie == FAMILIE_SPIEGEL and sid}


async def sensor_monatswerte_aus_kanaelen(
    db: AsyncSession, anlage_id: int, sensor_ids: Sequence[str], jahr: int, monat: int, *,
    fassung: str = FASSUNG_WIE_HA, jetzt: Optional[int] = None,
) -> MonatswertResponse:
    """Wie ``HAStatisticsService.get_monatswerte`` (Kalendermonat ``fenster.kalendermonatsfenster``), aus den
    Spiegel-Kanälen der genannten Entities. Ein Sensor ohne Kanal fehlt im Ergebnis (wie ein Sensor, den HA nicht
    kennt). (a) ist der unveränderte ``get_sensor_monatswert`` über die Kanal-Zeilen (R4; ohne Deckel seit HA-Bauform S5
    E-S5-4 — der Monatsleser kennt keinen mehr); (b) ist das Kanal-Δ (``zeitraum``) ohne Regel — nur bei voller
    Abdeckung."""
    if fassung not in FASSUNGEN:
        raise ValueError(f"unbekannte Fassung {fassung!r}")
    zuordnung = await kanal_je_sensor(db, anlage_id)
    gefragt = {sid: zuordnung[sid] for sid in sensor_ids if sid in zuordnung}
    kanaele = await kanaele_laden(db, anlage_id, list(gefragt.values()))
    von, bis = kalendermonatsfenster(jahr, monat)
    sensoren: list[SensorMonatswert] = []
    if fassung == FASSUNG_WIE_BESTAND:
        zeilen = await _zeilen_laden(db, [kanaele[k] for k in gefragt.values() if k in kanaele], von, bis, jetzt=jetzt)
        quelle = KanalAlsHaQuelle(zeilen)
        # Wie jeder Aufruf des HA-Lesers aus einer async-Funktion: im Thread (Wächter `test_ha_last_und_index.py`).
        # Hier liest er keine Recorder-Datei, sondern die vorab geladenen Kanal-Zeilen — reine Rechnung.
        antwort = await asyncio.to_thread(quelle.get_monatswerte, list(gefragt.values()), jahr, monat)
        zurueck = {key: sid for sid, key in gefragt.items()}
        sensoren = [w.model_copy(update={"sensor_id": zurueck[w.sensor_id]}) for w in antwort.sensoren]
    else:
        je = await zeitraum_stapel(db, [kanaele[k] for k in gefragt.values() if k in kanaele], von, bis, jetzt=jetzt)
        for sid, key in gefragt.items():
            z = je.get(key)
            if z is None or not z.voll:
                continue
            sensoren.append(SensorMonatswert(
                sensor_id=sid, start_wert=round(z.wert_von, 3), end_wert=round(z.wert_bis, 3),
                differenz=round(z.delta, 2), verworfen_kwh=0.0,
                # Stunden des gedeckten Zeitraums (≥ 1) — N-585 liest nur „0 = keine Messung" daraus.
                intervalle=max(1, round((z.gedeckt_bis - z.gedeckt_von) / _STUNDE)),
            ))
    return MonatswertResponse(jahr=jahr, monat=monat, monat_name=HAStatisticsService.MONAT_NAMEN[monat],
                              sensoren=sensoren, abfrage_zeitpunkt=datetime.now())


__all__ = [
    "BILANZ_ACHSEN", "BewusstLeer", "FASSUNGEN", "FASSUNG_WIE_BESTAND", "FASSUNG_WIE_HA", "KanalAlsHaQuelle", "KanalTag",
    "bewusst_leer", "bilanz_eintraege", "kanal_je_sensor", "monats_summe_aus_tagen", "monats_summen_aus_kanaelen",
    "sensor_monatswerte_aus_kanaelen", "tage_aus_kanaelen", "zaehler_eintraege",
]
