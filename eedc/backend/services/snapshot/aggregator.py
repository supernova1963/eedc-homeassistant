"""
Snapshot-Aggregator.

Liest Boundary-Snapshots aus `sensor_snapshots` (mit Self-Healing über
`reader.get_snapshot()`) und liefert stündliche kWh-Werte nach Energiefluss-
Kategorie, stündliche Counter-Inkremente pro Feld und Tages-Counter-Deltas
pro Investition. Eine Lücke zwischen zwei Ständen bleibt leer, die erste Stunde
danach trägt die Menge (N-817, wie HA; bis 23.11.2026 linear gefüllt, #145).

Slot-Konvention seit Etappe 3c P2 (KONZEPT-ENERGIEPROFIL-3C.md):
- Hourly-Konsumenten gehen über `BoundaryRange.for_hourly_slots()` —
  einheitlich Backward (Issue #144), Slot h = `snap[h] − snap[h-1]`.
- Tages-Counter-Konsumenten nutzen Boundary-Diff über das HA-Tagesfenster
  `[Heute 00:00, Folgetag 00:00)`, identisch zum HA Energy Dashboard.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field as dc_field
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.betriebsart_gemessen import (
    geraetefeld_oder_innengeraete,
)
from backend.core.berechnungen.zaehler_naht import gehobene_staende, hebung_am, trennende, ueber_naht
from backend.core.betriebsmodus import BETRIEBSART_NUTZENERGIE_FELD, HEIZEN, KUEHLEN
from backend.core.field_definitions import FEINE_STROM_FELDER, WP_GESAMT_STROM_FELDER
from backend.core.tageswert_grund import (
    GRUND_KEINE_ZAEHLERSTAENDE,
    GRUND_NICHT_ZUGEORDNET,
    GRUND_RANG,
    GRUND_ZAEHLER_RUECKSPRUNG,
)
from backend.services.snapshot.boundary_range import BoundaryRange, tagesfenster_fuer
from backend.services.snapshot.keys import (
    _categorize_counter,
    KUMULATIVE_COUNTER_FELDER,
    FLOAT_COUNTER_FELDER,
    extract_quellen_energy,
    feld_hat_zaehler,
    innengeraet_felder,
    zaehler_feld_kandidaten,
)
from backend.services.snapshot.komponenten_beitraege import (
    DECKT,
    basis_beitraege,
    fenster_des_beitrags,
    investition_beitraege,
    loese_pv_tageswerte_auf,
    wallbox_deckt_ladung_ab,
    wallbox_deckung,
)
from backend.services.snapshot.reader import (
    TAGESRESET_TOLERANZ_KWH,
    erster_stand_im_fenster,
    get_snapshot,
    letzter_stand_im_fenster,
    letzter_stand_vor,
    mqtt_zaehler_keys,
    reihe_im_fenster,
    tageswert_ueber_abschnitte,
)
from backend.services.zuordnung_wechsel.zeitpunkt import fortsetzungs_naehte
from backend.services.snapshot.tages_tabelle import (
    TabellenEintrag,
    TagesTabelle,
    baue_tagestabelle,
)

logger = logging.getLogger(__name__)


def _investitionen_mit_mapping(sensor_mapping: dict, investitionen_by_id: dict):
    """Jede Investition der Anlage — samt ihrem *womöglich fehlenden* Mapping-Eintrag.

    ⛔ **Warum nicht über `sensor_mapping["investitionen"]` aufzählen** (so lief
    es bis 2026-08-27, in fünf Schleifen dieses Moduls): Auf einer reinen
    MQTT-Anlage steht dort für das Gerät **gar kein Eintrag**.
    `datenquellen_mapping_sync._inv_eintrag` legt den Teilbaum ausdrücklich nur
    bei einer HA-Wahl an (`anlegen=ist_ha`) — eine Inbound-, Gateway- oder
    „keine"-Wahl hinterlässt bewusst kein leeres Gerüst.

    Die Folge war nicht „falsch geprüft", sondern **unsichtbar**: Wärme,
    getrennte Strommessung, Speicher-Netzladung, E-Mob-Anteile und
    Kompressor-Starts blieben in *Cockpit → Tag* leer, obwohl ihre Snapshots
    geschrieben wurden (`writer.py`, `SnapshotSource.MQTT_INBOUND`) — N-328b,
    gemeldet als #396 (gruaGit).

    Die Investitionsliste ist die vollständige Menge und dabei die *bessere*
    Grenze: Sie trägt die Zeitfilterung des Aufrufers (`aktiv_am_tag`), die das
    `sensor_mapping` gar nicht kennt.

    Yields:
        ``(inv_id_str, investition, inv_data)`` — `inv_data` ist ``{}``, wenn
        die Investition keinen Mapping-Eintrag hat.
    """
    investitionen_map = sensor_mapping.get("investitionen", {}) or {}
    for inv_id_str, inv in investitionen_by_id.items():
        if inv is None:
            continue
        inv_data = investitionen_map.get(str(inv_id_str))
        yield str(inv_id_str), inv, inv_data if isinstance(inv_data, dict) else {}


async def _tageswert_aus_raendern(
    db: AsyncSession,
    anlage_id: int,
    sensor_key: str,
    s0: float,
    s1: float,
    ts_start: datetime,
    ts_ende: datetime,
    datum: date,
) -> Optional[float]:
    """Tageswert eines kumulativen Zählers — aus seinen zwei Randständen, und
    bei einem **Rücksprung** aus seiner ganzen Standreihe (SOLL §3.1).

    **Der eine Ort für die Tagesfenster-Regel.** Es gibt zwei Aufrufer, und sie
    hatten die Regel bis 2026-08-26 doppelt: `get_komponenten_tageskwh` (Bilanz)
    und `_tagesdetail_boundary_diff` (Detailzeilen). Genau die F-56-Klasse — und
    an diesem Feld ist sie schon einmal gedriftet.

    ⛔ **Hier stand bis 2026-08-26 `return max(0.0, s1)` für den erkannten
    Reset.** Das war eine **Behauptung ohne Wissen**: Springt der Zähler über
    das Tagesfenster zurück, ist der Tageswert **nicht** der Reststand danach.
    Die Funktion reklamierte im eigenen Docstring „P4: keine Aussage statt
    einer 0" und schrieb dann eine.

    ⛔ **Und der Tag summiert die Reihe NICHT, obwohl der Monat es seit dem
    28.08.2026 tut** (`reader.delta_mit_weg`, N-341). Das ist kein Versehen und
    keine Restschuld:

    * Die **Monatsschicht** las bei einem zurückgesetzten Zähler eine *falsche*
      Zahl (5,6 statt 140 kWh) und zeigte sie an. Dort ist die Summe aus der
      Reihe die Reparatur.
    * Der **Tag** lehnt bereits ab, und diese Ablehnung ist eine abgenommene
      Entscheidung: `soll-waerme-klima.md` §3.1 — *„Ein Zähler mit Tages-Reset
      wird erkannt und abgelehnt, statt still falsche Werte zu erzeugen"* —,
      festgehalten in vier Proben
      (`test_soll_waerme_klima_achse3_aufloesung.py::test_iii1*`).

    Der Weg hierher führt über diese Datei zu `get_betriebsart_strom_tageswerte`
    und damit auf die **Wärme/Klima-Fläche**, wo eine Betriebsart-Teilmenge mit
    3 % Abschlag gegen eine exakte Gesamtmenge stünde (Kanon-Regel K1). Wer den
    Tag umstellen will, entscheidet **zuerst** §3.1 um — nicht diese Zeile.

    ⚠ **Die Stunden-Variante (`get_hourly_kwh_by_category`) bleibt unberührt und
    hat recht.** Dort geht es um den **Slot über Mitternacht**: s0 ist der
    Tagesendwert, s1 die Energie seit dem Reset — eine sinnvolle Zahl für
    *diese Stunde*. Über den **ganzen Tag** kann dieselbe Rechnung nichts
    retten, weil das Fenster zwischen zwei Resets liegt. Gleiche Formel,
    verschiedene Fenster, verschiedene Wahrheit.

    ⭐ **Zwei Erkennungswege, weil ein Reset drei verschiedene Spuren
    hinterlässt:**

    1. **Randdifferenz negativ** — der Rücksprung liegt zwischen den Rändern und
       ist an ihnen selbst ablesbar.
    2. **Monotonie der Zwischenstände verletzt** (`tageswert_aus_reihe`) —
       ein Zwischenstand liegt über dem End- oder unter dem Startstand.

    Weg 2 läuft **immer**, nicht nur bei verdächtig kleinem Delta. Der Grund ist
    der dritte Fall: Werden **beide** Ränder eines Tagesreset-Zählers vor dem
    Reset abgetastet, ist ``d = heutiger Tagesstand − gestriger Tagesstand`` —
    **positiv, plausibel und still falsch**. Weg 1 sieht davon nichts, und ein
    „nur bei d ≈ 0 nachsehen" hätte ihn ebenfalls durchgelassen.
    """
    # ⛔ **Hier stand die Regel bis 10.09.2026 ein ZWEITES Mal ausgeschrieben** —
    # mit dem Literal `-0.01`, während `reader.delta` dieselbe Schwelle als
    # Konstante `TAGESRESET_TOLERANZ_KWH` führte. Zwei Stellen, beide mit dem
    # Anspruch „der eine Ort", formal schon auseinander: genau die F-56-Form,
    # vor der dieser Docstring warnt. Die Regel selbst steht jetzt als reine
    # Funktion in `reader.tageswert_aus_reihe`; hier wird geladen und
    # protokolliert.
    from backend.services.zuordnung_wechsel.zeitpunkt import fortsetzungs_naehte

    reihe = await reihe_im_fenster(db, anlage_id, sensor_key, ts_start, ts_ende)
    zwischenstaende = [w for _ts, w in reihe]
    # Sensorwechsel B-3: über eine Fortsetzungs-Naht keine Differenz — Summe der Abschnitte (ohne Naht wörtlich
    # `tageswert_aus_reihe`).
    wert = tageswert_ueber_abschnitte([(ts_start, s0), *reihe, (ts_ende, s1)],
                                      await fortsetzungs_naehte(db, anlage_id, sensor_key))
    if wert is None:
        logger.info(
            f"Zähler-Rücksprung im Tagesfenster für anlage={anlage_id} "
            f"key={sensor_key} ({datum}): {s0:.3f} → {s1:.3f} über "
            f"{len(zwischenstaende)} Zwischenstände → keine Tagesaussage"
        )
        return None
    return wert


def stunden_slot_delta(
    s0: float,
    s1: float,
    *,
    sensor_key: str,
    datum: date,
    slot_idx: int,
) -> Optional[float]:
    """Die Menge **eines Stunden-Slots** aus zwei Zählerständen — die Regel selbst.

    ⭐ **Warum sie eine Funktion ist** (11.09.2026, Wärme/Klima Bauschnitt 5): Sie
    stand inline in `get_hourly_kwh_by_category`, und der Tag-Verlauf braucht
    für die Stundenform seiner Zähler **dieselbe** Regel. Abgeschrieben wäre sie
    die F-56-Klasse — und die Gegenprüfung hat genau diese Divergenz zwischen
    Kachel-Stunden und Verlaufs-Stunden als Einwand gebracht.

    ⚠ **Dieselbe Schwelle wie im Tagesfenster, aber eine ANDERE Frage** — und
    deshalb bewusst eine andere Antwort. Der Tag lehnt einen zurückgesetzten
    Zähler ab (`tageswert_aus_reihe`); der Slot über Mitternacht wertet ihn mit
    `s1` (der Energie seit dem Reset), weil das für DIESE Stunde die richtige
    Zahl ist. *Gleiche Formel, verschiedene Fenster, verschiedene Wahrheit* —
    s. Docstring von `_tageswert_aus_raendern`. Geteilt wird nur die
    **Schwelle**, seit 10.09.2026 als Konstante statt als Literal.

    Returns:
        Menge in kWh (≥ 0), oder ``None`` für einen Rücksprung, der kein
        Tagesreset ist (protokolliert).
    """
    wert, art = stunden_slot_art(s0, s1)
    if art == SLOT_RUECKSPRUNG:
        logger.warning(
            f"Negatives Delta bei {sensor_key} ({datum} Slot{slot_idx}): {wert:.3f}"
        )
        return None
    return wert


#: Art eines Stunden-Slots aus zwei Zählerständen (`stunden_slot_art`).
SLOT_MENGE = "menge"
SLOT_TAGESRESET = "tagesreset"
SLOT_RUECKSPRUNG = "ruecksprung"


def stunden_slot_art(s0: float, s1: float) -> tuple[float, str]:
    """Die Regel von {@link stunden_slot_delta} — mit der **Art** des Ergebnisses.

    ``(menge, "menge")`` im Regelfall (≥ 0 geklemmt), ``(s1, "tagesreset")``
    für den Tagesreset eines `utility_meter` (s1 < 0,5 ∧ s0 > 0,5: s0 ≈
    Tagesendwert, s1 ≈ Energie seit dem Reset — eine **Menge** für diese
    Stunde, R4), ``(s1 − s0, "ruecksprung")`` für jeden anderen Rücksprung (das
    negative Rohdelta — der Aufrufer verwirft es und bucht den Betrag nach
    ``verworfen``, R4).

    Eine Funktion statt zweier Fassungen: `stunden_slot_delta` (Tag-Verlauf,
    Wärme/Klima) und die Snapshot-Tagestabelle lesen dieselbe Schwelle.
    """
    d = s1 - s0
    if d < -TAGESRESET_TOLERANZ_KWH:
        # Tagesreset-Zähler (HA utility_meter mit daily cycle): s0 ≈ Tagesendwert,
        # s1 ≈ 0 nach Mitternachts-Reset. Slot wird mit s1 (Energie seit Reset)
        # gewertet statt verworfen, sonst bliebe Slot 0 dauerhaft None und
        # ist_unvollstaendig=True würde irreführend triggern.
        if s1 < 0.5 and s0 > 0.5:
            return max(0.0, s1), SLOT_TAGESRESET
        return d, SLOT_RUECKSPRUNG
    return max(0.0, d), SLOT_MENGE


async def _zaehlwerk_tag(db: AsyncSession, anlage_id: int, sensor_key: str, tag_start: datetime, tag_ende: datetime,
                         snap_start: float, snap_ende: float) -> float:
    """Tages-Δ eines Zählwerks (L7): ohne Fortsetzungs-Naht im Tag wörtlich ``Ende − Anfang``; mit Naht je Abschnitt
    (``zaehler_naht.zaehlwerk_menge`` über die Reihe des Tages, B-3)."""
    from backend.core.berechnungen.zaehler_naht import zaehlwerk_menge

    naehte = await fortsetzungs_naehte(db, anlage_id, sensor_key)
    if not ueber_naht(tag_start, tag_ende, naehte):
        return snap_ende - snap_start
    reihe = await reihe_im_fenster(db, anlage_id, sensor_key, tag_start, tag_ende)
    return zaehlwerk_menge([(tag_start, snap_start), *reihe, (tag_ende, snap_ende)], naehte)


async def get_hourly_kwh_by_category(
    db: AsyncSession,
    anlage,
    investitionen_by_id: dict,
    datum: date,
) -> dict[int, dict[str, Optional[float]]]:
    """Stündliche kWh je Energiefluss-Kategorie aus Zähler-Snapshots — Wrapper
    über {@link snapshot_tagestabelle} (Format ``{h: {"pv", "einspeisung",
    "netzbezug", "batterie_netto", "wp", "wallbox", "verbrauch_sonstiges",
    "verbrauch", "spannen", …}}``). ``{}``, wenn kein Zähler zugeordnet ist."""
    tabelle = await snapshot_tagestabelle(db, anlage, investitionen_by_id, datum)
    return tabelle.stunden if tabelle is not None else {}


async def _vor_beginn_des_tags(db: AsyncSession, anlage_id: int, datum: date) -> frozenset:
    """N10 (T1): die am Tag leeren Felder ohne die gelöschten (H59) — die Felder vor dem Beginn ihrer Quelle."""
    from backend.services.kanal.bilanz_adapter import _geloeschte_felder, geloeschte_eauto_felder

    leer = await geloeschte_eauto_felder(db, anlage_id, datum)
    return leer - await _geloeschte_felder(db, anlage_id, datum) if leer else frozenset()


async def _mapping_des_tags(db: AsyncSession, anlage, datum: date) -> tuple[dict, dict]:
    """``(sensor_mapping, quellen_energy)`` des Tags (K1, ``feld_bis_grenze.mapping_am_tag``)."""
    from backend.services.kanal.bilanz_adapter import geloeschte_eauto_felder
    from backend.services.snapshot.feld_bis_grenze import grenzen, mapping_am_tag, ohne_geloeschte
    from backend.services.snapshot.keys import quellen_aus_mapping

    mapping = ohne_geloeschte(mapping_am_tag(anlage.sensor_mapping or {}, await grenzen(db, anlage.id), datum),
                              await geloeschte_eauto_felder(db, anlage.id, datum))       # 2s (H59): ohne gelöschte Felder
    return mapping, quellen_aus_mapping(mapping)


async def _snapshot_eintraege(
    db: AsyncSession, anlage, investitionen_by_id: dict, datum: date, *, mqtt_keys: Optional[set[str]] = None,
) -> tuple[list[TabellenEintrag], dict[str, Optional[str]], dict]:
    """Die zugeordneten Zähler des Tages — HA-Sensor **oder** MQTT, eine Auswahl.

    Dieselbe Auswahl wie der Tageswert bisher (`get_komponenten_tageskwh`):
    `basis_beitraege`/`investition_beitraege` mit ``feld_hat_zaehler`` über
    HA-Zuordnung **und** MQTT-Keys (jede Historie, ``seit=None``) und den
    Innengerät-Kandidaten (K3 Regel 4). Bis „Zählerlücken wie HA" las die
    Stunde eine zweite Liste (`*_hourly_eintraege`, MQTT nur der letzten
    7 Tage) — dieselbe Auswahl zweimal, mit zwei Grenzen.

    ``mqtt_keys``: die MQTT-Schlüssel, wenn der Aufrufer sie schon gelesen hat (Fund-Päckchen D: der Kanal-Leser liest sie
    einmal je Lauf statt je Tag, ``kanal/bilanz_adapter.zaehler_eintraege``); sonst EINE Abfrage hier.

    Returns:
        ``(eintraege, entity_je_key, quellen_energy)`` — ``entity_je_key`` ist
        die HA-Entity je ``sensor_key`` (``None`` für MQTT-only) für den
        Self-Healing-Weg von `get_snapshot`.

    K1 (Abschnitt 2h): die Zuordnung des Tags (``feld_bis_grenze.mapping_am_tag``) — ein Feld auf «Keine» mit «bleiben»
    bleibt bis zu seiner Grenze in der Auswahl; ``quellen_energy`` trägt dort ``eingefroren`` (nur Gespeichertes).
    """
    sensor_mapping, quellen_energy = await _mapping_des_tags(db, anlage, datum)
    if mqtt_keys is None:
        mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)  # N-328b, jede Historie
    eintraege: list[TabellenEintrag] = []
    entity_je_key: dict[str, Optional[str]] = {}

    def _sid(cfg) -> Optional[str]:
        return cfg.get("sensor_id") if isinstance(cfg, dict) else None

    basis_map = sensor_mapping.get("basis", {}) or {}
    for b in basis_beitraege(
        sensor_mapping,
        ist_verfuegbar=lambda feld: feld_hat_zaehler(
            basis_map.get(feld), f"basis:{feld}", quellen_energy, mqtt_keys,
        ),
    ):
        kat = _categorize_counter(b.feld, None, None)
        if not kat:
            continue
        sk = f"basis:{b.feld}"
        eintraege.append(TabellenEintrag(sk, kat, b.fallback_gruppe, sk, b.target_key, b.vorzeichen))
        entity_je_key[sk] = _sid(basis_map.get(b.feld))

    _wb_map = (sensor_mapping.get("investitionen") or {})
    deckung = wallbox_deckung(
        investitionen_by_id.values(), sensor_mapping,
        ist_verfuegbar=lambda inv, feld: feld_hat_zaehler(
            ((_wb_map.get(str(inv.id)) or {}).get("felder") or {}).get(feld),
            f"inv:{inv.id}:{feld}", quellen_energy, mqtt_keys,
        ),
        datum=datum,
    )
    _wb_deckt = deckung.art == DECKT
    for inv_id_str, inv, inv_data in _investitionen_mit_mapping(
        sensor_mapping, investitionen_by_id
    ):
        felder = inv_data.get("felder", {}) or {}
        for b in investition_beitraege(
            inv, inv_data, wallbox_deckt_ladung=_wb_deckt,
            ist_verfuegbar=lambda feld, _id=inv_id_str, _f=felder: feld_hat_zaehler(
                _f.get(feld), f"inv:{_id}:{feld}", quellen_energy, mqtt_keys,
            ),
            kandidaten=zaehler_feld_kandidaten(inv_id_str, felder, mqtt_keys),
        ):
            kat = _categorize_counter(
                b.feld, getattr(inv, "typ", None), getattr(inv, "parameter", None),
            )
            if not kat:
                logger.warning(
                    "Anlage %s, %s: Feld %s (inv %s) hat keine Energiefluss-Kategorie "
                    "— zählt weder in der Stunde noch im Tag",
                    anlage.id, datum, b.feld, inv_id_str,
                )
                continue
            sk = f"inv:{inv_id_str}:{b.feld}"
            eintraege.append(TabellenEintrag(sk, kat, b.fallback_gruppe, sk, b.target_key, b.vorzeichen,
                                             fenster_des_beitrags(inv, b, deckung)))
            entity_je_key[sk] = _sid(felder.get(b.feld))
    return eintraege, entity_je_key, quellen_energy


async def slots_aus_staenden(
    db: AsyncSession, anlage_id: int, sk: str, entity_id: Optional[str], rng: BoundaryRange, quellen_energy,
) -> tuple[dict[int, tuple[float, int]], bool]:
    """Die Slots ``{h: (menge, n)}`` EINES Zählers aus seinen 25 Ständen (T3, R4, B-3, N-817) und ob ein Tagesreset darin
    war — die Slot-Bildung von {@link snapshot_tagestabelle}, auch für ein Feld, das allein über MQTT kommt, an einem Tag
    aus HAs Statistik (``lts_aggregator.lts_tagestabelle``, Fund-Päckchen F: Quelle je Feld an Tagen ohne Stundenwerte).

    Eine Lücke zwischen zwei Ständen bleibt leer; ihre Menge steht im ersten Slot danach als Bündel mit Spanne ``n``
    (N-817, wie HA)."""
    staende: dict[int, Optional[float]] = {}
    for offset in rng.boundary_offsets:
        staende[offset] = await get_snapshot(
            db, anlage_id, sk, entity_id, rng.boundary_at(offset),
            quellen_energy=quellen_energy,
        )
    alle_naehte = await fortsetzungs_naehte(db, anlage_id, sk)     # B-3
    # U2 a1 (F5): eine Naht mit Rand-Ständen hebt die Stände beim Laden und teilt nicht; geteilt wird nur an den übrigen.
    staende = gehobene_staende(staende, rng.boundary_at, alle_naehte)
    naehte = trennende(alle_naehte)

    vorher: Optional[tuple[datetime, float]] = None
    if staende.get(-1) is not None:
        vorher = (rng.boundary_at(-1), staende[-1])
    elif any(staende.get(h) is not None for h in range(24)):
        vorher = await letzter_stand_vor(             # T3: Anker vor dem Fenster
            db, anlage_id, sk, rng.boundary_at(-1),
            sensor_id=entity_id, quellen_energy=quellen_energy,
        )
        if vorher is not None and len(naehte) != len(alle_naehte):
            vorher = (vorher[0], vorher[1] + hebung_am(vorher[0], alle_naehte))
    slots: dict[int, tuple[float, int]] = {}
    tagesreset = False
    for h in range(24):
        stand = staende.get(h)
        if stand is None:
            continue                                # N-817: Lücke — die Menge trägt der nächste Stand als Bündel
        ts_h = rng.boundary_at(h)
        if vorher is not None:
            # B-3: der Naht-Slot zählt nur den neuen Abschnitt — mit Ständen zur vollen Stunde nichts.
            wert, art = ((0.0, SLOT_MENGE) if ueber_naht(vorher[0], ts_h, naehte)
                         else stunden_slot_art(vorher[1], stand))
            tagesreset = tagesreset or art == SLOT_TAGESRESET
            if round(wert, 3) == 0:
                n = 1                               # R2: 0 über n Stunden ist 0 je Stunde
            elif vorher[0] == rng.boundary_at(h - 1):
                n = 1                               # Nachbarstand
            else:
                n = max(1, round((ts_h.timestamp() - vorher[0].timestamp()) / 3600))
            slots[h] = (wert, n)
        vorher = (ts_h, stand)
    return slots, tagesreset


async def snapshot_tagestabelle(
    db: AsyncSession,
    anlage,
    investitionen_by_id: dict,
    datum: date,
    *,
    zusatz_schluessel: Optional[dict[str, Optional[str]]] = None,
) -> Optional[TagesTabelle]:
    """Stunden **und** Tag aus Zähler-Snapshots (Standalone/MQTT) — T3, E1, E5.

    ⭐ **Zählerlücken wie HA auf dem Snapshot-Pfad (Vorlage Fassung 7).** Je
    Zähler die 25 Stände Vortag 23:00 … heute 23:00 (`get_snapshot`, mit
    Self-Healing), dann:

    * **Lücke zwischen zwei Ständen (N-817, Entscheid Gernot 22./23.11.2026 —
      wie HA):** die Stunden ohne Stand bleiben leer; die Menge der Lücke steht
      in der ersten Stunde danach als **Bündel** mit Spanne (Stand danach −
      letzter Stand davor, ``n`` aus den Zeitstempeln). Bis 23.11.2026 füllte
      `_fill_gaps_linear` (#145) die Stände dazwischen linear — Stundenmengen,
      die keine Quelle führt. Σ Stunden = Tageswert bleibt (die Randstände trägt
      das Bündel).
    * **T3:** fehlt der Stand am Fensterbeginn, trägt der letzte vorhandene
      Stand davor (`reader.letzter_stand_vor`, beliebig weit zurück). Der
      erste belegte Slot ist dann ein **Bündel** mit Spanne aus den
      Zeitstempeln; die Slots davor bleiben leer.
    * **R4:** der Tagesreset (s1 < 0,5 ∧ s0 > 0,5) ist in der Stunde eine
      Menge; jeder andere Rücksprung wird verworfen. Der **Tageswert** eines
      Zählers mit Tagesreset bleibt abgelehnt (Rücksprung-Entscheid 28.08.,
      SOLL Wärme/Klima §3.1) — seine Stunden zählen, `komponenten_kwh` trägt
      für seinen Ziel-Key keine Aussage.
    * Danach dieselbe Rechnung wie der HA-Pfad (`tages_tabelle.baue_tagestabelle`).

    **E5:** `komponenten_kwh` ist damit Σ der Stunden — also im Stundenfenster
    [Vortag 23:00, 23:00) wie im HA-Pfad, nicht mehr im Kalendertag. Die
    Tageszeile trägt die Regelmarke (R9); `boundary_range.tageszeile_ist_rueckwaerts`
    liest daran ab, dass ihre Teilmengen im selben Fenster zu lesen sind.

    ``zusatz_schluessel`` (N-555 Stufe 3, Anhang D, D-6): ``{sensor_key: entity}`` der
    Heimlade-Zähler je Auto — dieselbe Slot-Bildung (T3, E1, R4), Ergebnis roh in
    ``TagesTabelle.zusatz_slots``; die Rechnung der Tabelle sieht sie nicht.
    """
    eintraege, entity_je_key, quellen_energy = await _snapshot_eintraege(
        db, anlage, investitionen_by_id, datum,
    )
    if not eintraege:
        return None
    from backend.services.snapshot.eingefroren import snapshot_slots, trenne

    eintraege, eingefroren = await trenne(db, anlage.id, datum, eintraege)   # H15: eingefrorene Felder aus dem Gespeicherten

    rng = BoundaryRange.for_hourly_slots(datum)
    slots_je_key: dict[str, dict[int, tuple[float, int]]] = {}
    tagesreset: set[str] = set()
    eigene_keys = list(dict.fromkeys(e.schluessel for e in eintraege))
    zusatz = {
        k: v for k, v in (zusatz_schluessel or {}).items() if k not in set(eigene_keys)
    }
    for sk in [*eigene_keys, *zusatz]:
        entity_id = entity_je_key.get(sk) if sk not in zusatz else zusatz[sk]
        slots, reset = await slots_aus_staenden(db, anlage.id, sk, entity_id, rng, quellen_energy)
        if sk in eingefroren:
            slots = await snapshot_slots(db, anlage, datum, eingefroren[sk], slots)
        if reset:
            tagesreset.add(sk)
        if slots:
            slots_je_key[sk] = slots

    zusatz_slots = {k: slots_je_key.pop(k) for k in list(zusatz) if k in slots_je_key}
    # Abschnitt 2l: ein Fahrzeug-Zähler, der zugleich in der Kategorie steht (E-Auto neben einer Wallbox auf «Keine»), gibt
    # den Ladeblöcken seine Sprünge ebenso — aus demselben Lesen, ungeschnitten.
    zusatz_slots.update({k: slots_je_key[k] for k in (zusatz_schluessel or {}) if k in slots_je_key})
    if not slots_je_key:
        return None
    tabelle = baue_tagestabelle(
        anlage, investitionen_by_id, datum, eintraege, slots_je_key,
        ohne_tageswert=frozenset(tagesreset - set(zusatz)),
    )
    tabelle.zusatz_slots = zusatz_slots
    return tabelle


async def get_daily_counter_deltas_by_inv(
    db: AsyncSession,
    anlage,
    investitionen_by_id: dict,
    datum: date,
) -> dict[str, dict[str, float]]:
    """
    Berechnet Tages-Differenzen reiner Counter (KUMULATIVE_COUNTER_FELDER)
    pro Investition aus Snapshot-Differenzen.

    Im Gegensatz zu kWh-Energiezählern, deren stündliches Muster für
    Heatmaps und Bilanz relevant ist, sind Counter wie WP-Kompressor-Starts
    auf Tagesebene aussagekräftig (Wartungs-/Auslegungs-KPI). Daher reicht
    der Tages-Wert: snapshot(Folgetag 00:00) − snapshot(Tag 00:00).

    Returns:
        {feld: {inv_id_str: wert}} z.B. {"wp_starts_anzahl": {"5": 12}}.
        Zähl-Counter (Starts) sind int, Float-Counter (Betriebsstunden,
        FLOAT_COUNTER_FELDER) bleiben gebrochen. Investitionen ohne gemappten
        Counter werden weggelassen.

    K1 (Abschnitt 2h): die Zuordnung des Tags — ein Stand-Feld auf «Keine» mit «bleiben» zählt bis zu seiner Grenze aus den
    gespeicherten Ständen (``_mapping_des_tags``).
    """
    sensor_mapping, quellen_energy = await _mapping_des_tags(db, anlage, datum)  # C2b-Read-Through
    # N-328b: MQTT-gespeiste Zähler mitzählen. `seit=None` — ein Tag im Frühjahr
    # darf nicht daran scheitern, dass das Topic heute schweigt.
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)

    tag_start = datetime.combine(datum, datetime.min.time())
    tag_ende = tag_start + timedelta(days=1)

    result: dict[str, dict[str, float]] = {}
    grenzen = None

    for inv_id_str, inv, inv_data in _investitionen_mit_mapping(
        sensor_mapping, investitionen_by_id
    ):
        counter_felder = KUMULATIVE_COUNTER_FELDER.get(inv.typ, ())
        if not counter_felder:
            continue
        felder = inv_data.get("felder", {}) or {}
        for feld in counter_felder:
            config = felder.get(feld)
            sensor_key = f"inv:{inv_id_str}:{feld}"
            if not feld_hat_zaehler(config, sensor_key, quellen_energy, mqtt_keys):
                continue
            if grenzen is None:     # Teil 2t (Q4): Werkbank-Grenze — davor führt das Feld keine Werte (``werkbank_grenzen``)
                from backend.services.kanal.verwerfen import werkbank_grenzen
                grenzen = await werkbank_grenzen(db, anlage.id)
            g = grenzen.get(sensor_key)
            if g is not None and g >= tag_ende.timestamp():
                continue
            anfang = max(tag_start, datetime.fromtimestamp(g)) if g else tag_start
            sensor_id = config.get("sensor_id") if isinstance(config, dict) else None
            snap_start = await get_snapshot(
                db, anlage.id, sensor_key, sensor_id, anfang,
                quellen_energy=quellen_energy,
            )
            snap_ende = await get_snapshot(
                db, anlage.id, sensor_key, sensor_id, tag_ende,
                quellen_energy=quellen_energy,
            )
            if snap_start is None or snap_ende is None:
                continue
            delta_count = await _zaehlwerk_tag(db, anlage.id, sensor_key, anfang, tag_ende, snap_start, snap_ende)
            if delta_count < 0:
                # Counter-Reset (Firmware-Update o.ä.) — als 0 werten, nicht als Lücke
                logger.warning(
                    f"Negatives Counter-Delta {feld} für anlage={anlage.id} "
                    f"inv={inv_id_str} ({datum}): {delta_count:.1f} → 0"
                )
                delta_count = 0
            # Stunden-Counter (#238) gebrochen lassen, Zähl-Counter int runden —
            # konsistent mit dem Stunden-Aggregator (Drift-Vermeidung).
            result.setdefault(feld, {})[inv_id_str] = (
                round(delta_count, 3) if feld in FLOAT_COUNTER_FELDER
                else int(round(delta_count))
            )

    return result


async def get_komponenten_tageskwh(
    db: AsyncSession,
    anlage,
    investitionen_by_id: dict,
    datum: date,
    *,
    marken_out: Optional[dict[str, str]] = None,
) -> dict[str, float]:
    """
    Tagesgesamt pro Komponente aus Snapshot-Boundary-Diff (Etappe 3c P3, E2).

    Liefert `{komponenten_key: tages_kwh}` über das HA-Tagesfenster
    `[Heute 00:00, Folgetag 00:00)`. Identisch zur HA-Energy-Dashboard-Rechnung
    `snap[Folgetag 00:00] − snap[Tag 00:00]`. Ersetzt die ältere
    `Σ-Hourly`-Berechnung im aggregate_day-Pfad für `TagesZusammenfassung.komponenten_kwh`.

    Komponenten-Key folgt der Live-Pfad-Konvention (`live_tagesverlauf_service`):
        pv-module        → "pv_<inv_id>"            ← inv:<id>:pv_erzeugung_kwh
        balkonkraftwerk  → "bkw_<inv_id>"           ← inv:<id>:pv_erzeugung_kwh
        speicher         → "batterie_<inv_id>"      ← (ladung − entladung)_kwh
        waermepumpe      → "waermepumpe_<inv_id>"   ← stromverbrauch_kwh (bzw.
                                                       strom_heizen + strom_warmwasser
                                                       bei getrennte_strommessung).
                                                       Nur elektrisch — heizenergie_kwh
                                                       und warmwasser_kwh sind thermische
                                                       Werte und gehören nicht in die
                                                       Bilanz (~ Strom × COP).
        wallbox          → "wallbox_<inv_id>"       ← inv:<id>:ladung_kwh
        e-auto           → "eauto_<inv_id>"         ← ladung_kwh oder verbrauch_kwh
        sonstiges        → "sonstige_<inv_id>"      ← (erzeugung − verbrauch)_kwh

    Plus Basis-Schlüssel (ohne Investition):
        einspeisung → "einspeisung" (≥ 0)
        netzbezug   → "netzbezug" (≥ 0)

    ⚑ `marken_out` (optional): nimmt die Herkunfts-Marken der PV-Auflösung auf
    (`{komponenten_key: ABGELEITET_*}`). Nur `aggregate_day` braucht sie, um sie
    in `source_provenance` zu schreiben — die übrigen Konsumenten lesen bloß
    Zahlen. Als Out-Parameter statt als zweitem Rückgabewert, weil die Funktion
    sieben Aufrufer hat und ein Tupel jeden davon anfassen müsste.

    Investitionen ohne gemappten Counter erscheinen NICHT im Dict — der Aufrufer
    behält seine eigene Live-Σ-Variante als Fallback für solche Keys (typisch:
    WP-Suffix-Keys wie `waermepumpe_2_heizen` aus dem Live-Pfad ohne separates
    `heizenergie_kwh`-Mapping).
    """
    sensor_mapping, quellen_energy = await _mapping_des_tags(db, anlage, datum)  # C2b-Read-Through; K1 2i: des Tags
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)  # N-328b
    rng = BoundaryRange.for_day_total(datum)
    start_off, end_off = rng.boundary_offsets  # (0, 24)
    ts_start = rng.boundary_at(start_off)
    ts_ende = rng.boundary_at(end_off)

    async def _diff(sensor_key: str, sensor_id: Optional[str]) -> Optional[float]:
        s0 = await get_snapshot(
            db, anlage.id, sensor_key, sensor_id, ts_start,
            quellen_energy=quellen_energy,
        )
        s1 = await get_snapshot(
            db, anlage.id, sensor_key, sensor_id, ts_ende,
            quellen_energy=quellen_energy,
        )
        if s0 is None or s1 is None:
            return None
        return await _tageswert_aus_raendern(
            db, anlage.id, sensor_key, s0, s1, ts_start, ts_ende, datum,
        )

    def _cfg_for(feld: str, mapping_quelle: dict):
        return (
            (mapping_quelle.get("felder", {}) or {}).get(feld)
            if "felder" in mapping_quelle else mapping_quelle.get(feld)
        )

    def _sensor_id_for(beitrag, mapping_quelle: dict) -> Optional[str]:
        cfg = _cfg_for(beitrag.feld, mapping_quelle)
        return cfg.get("sensor_id") if isinstance(cfg, dict) else None

    async def _apply_beitraege(beitraege, sensor_key_fn, mapping_quelle, result):
        """Wendet Beiträge auf result an — mit Either-Or-Fallback-Gruppen-Logik."""
        gruppe_genommen: set[str] = set()
        for b in beitraege:
            # Either-Or: pro Gruppe nur den ersten Beitrag mit verfügbarem Delta nehmen
            if b.fallback_gruppe and b.fallback_gruppe in gruppe_genommen:
                continue
            # ⛔ Hier stand bis 2026-08-27 `if not sid: continue` — die Stelle,
            # die einen MQTT-Zähler aus der Tagesbilanz warf (N-328b). Die
            # Verfügbarkeit entscheidet jetzt DAS PRÄDIKAT beim Bau der
            # Beiträge; `sensor_id` ist danach nur noch der HA-Self-Heal-Weg
            # und darf None sein (`get_snapshot` fällt dann über den
            # `sensor_key` auf MQTT zurück).
            sid = _sensor_id_for(b, mapping_quelle)
            d = await _diff(sensor_key_fn(b.feld), sid)
            if d is None:
                continue
            if b.fallback_gruppe:
                gruppe_genommen.add(b.fallback_gruppe)
            result[b.target_key] = result.get(b.target_key, 0.0) + b.vorzeichen * d

    result: dict[str, float] = {}

    # 1. Basis: einspeisung + netzbezug + PV gesamt.
    #
    # ⛔ **Hier stand bis 2026-08-27**: „Anders als der Hourly-Pfad braucht diese
    # Funktion KEINE MQTT-Gegenprobe … ein rein per MQTT gespeister Zähler je
    # Erzeuger existiert hier also gar nicht." Der Satz beschrieb den **Defekt**
    # und begründete ihn: Weil MQTT hier nicht existierte, blieb die Tagesbilanz
    # einer Standalone-Anlage leer, während der Stundenpfad daneben gefüllt war
    # (N-328b/#396).
    # ⛔ **Und bis #406 stand hier die Alles-oder-nichts-Regel**: `pv_gesamt`
    # fiel weg, sobald ein Erzeuger einen eigenen Zähler ZUGEORDNET hatte. Beide
    # Quellen kommen jetzt herein; die Wahl fällt unten in `loese_pv_tageswerte_auf`
    # — nach dem Lesen, an den Daten. Doppelt gezählt wird trotzdem nie: das
    # Aggregat verlässt die Funktion entweder aufgelöst oder gar nicht.
    basis_map = sensor_mapping.get("basis", {}) or {}
    await _apply_beitraege(
        basis_beitraege(
            sensor_mapping,
            ist_verfuegbar=lambda feld: feld_hat_zaehler(
                basis_map.get(feld), f"basis:{feld}", quellen_energy, mqtt_keys,
            ),
        ),
        lambda feld: f"basis:{feld}",
        basis_map,
        result,
    )

    # 2. Investitionen — Per-Typ-Auswahl im Helper
    # N-196: strukturelle Quellen-Regel der E-Mob-Fläche, einmal je Lauf —
    # dieselbe Regel, die der Leistungspfad seit #356 kennt.
    # N-555 (Konzept Regel 6): „Wallbox mit Zähler" heißt HA-Sensor **oder**
    # MQTT-Zählerstände (dieselbe Frage wie für jedes andere Feld) und **in
    # Betrieb** an diesem Tag. Bis 25.09.2026 sah diese Zeile nur HA-Sensoren.
    _wb_map = (sensor_mapping.get("investitionen") or {})
    _wb_deckt = wallbox_deckt_ladung_ab(
        investitionen_by_id.values(), sensor_mapping,
        ist_verfuegbar=lambda inv, feld: feld_hat_zaehler(
            ((_wb_map.get(str(inv.id)) or {}).get("felder") or {}).get(feld),
            f"inv:{inv.id}:{feld}", quellen_energy, mqtt_keys,
        ),
        datum=datum,
    )
    for inv_id_str, inv, inv_data in _investitionen_mit_mapping(
        sensor_mapping, investitionen_by_id
    ):
        felder = inv_data.get("felder", {}) or {}
        await _apply_beitraege(
            investition_beitraege(
                inv, inv_data, wallbox_deckt_ladung=_wb_deckt,
                ist_verfuegbar=lambda feld, _id=inv_id_str, _f=felder: feld_hat_zaehler(
                    _f.get(feld), f"inv:{_id}:{feld}", quellen_energy, mqtt_keys,
                ),
                # K3 Regel 4 (R-1) fragt auch nach Innengerät-Kopien, und die
                # stehen bei einer MQTT-Anlage nur in den Topics (N-328b).
                kandidaten=zaehler_feld_kandidaten(inv_id_str, felder, mqtt_keys),
            ),
            lambda feld, _id=inv_id_str: f"inv:{_id}:{feld}",
            inv_data,
            result,
        )

    # 3. PV-Präzedenz je Tag (#406): Einzelzähler schlagen das Aggregat, sobald
    # sie den Tag VOLLSTÄNDIG tragen — sonst löst das Aggregat sich in die
    # Erzeuger auf. `pv_gesamt` steht danach in keinem Fall mehr im Ergebnis.
    result, marken = loese_pv_tageswerte_auf(result, investitionen_by_id, datum)
    if marken_out is not None:
        marken_out.update(marken)

    return result


@dataclass(frozen=True)
class TagesRandMenge:
    """Ein Tageswert **und** das Fenster, das ihn wirklich trägt (R-4/N-491).

    ``ab_tagesbeginn``/``bis_tagesende`` sind ``True``, solange beide
    Tagesränder standen — dann ist ``seit``/``bis`` genau das angefragte
    Fenster und die Zahl ist der volle Tag. Steht einer der beiden nicht, rückt
    er auf den ersten bzw. letzten Stand **im** Tag, und die Marke sagt es
    (ADR-002/**P4**: keine Hochrechnung, aber auch kein Verschweigen).

    ⭐ **Der Zwilling zu** {@link
    backend.services.snapshot.reader.MengeSeit} **eine Zeitebene tiefer.** Der
    Monat hat die Frage am 14.09.2026 beantwortet (N-472, „MQTT (14.–30.09.)");
    der Tag stellte sie bis zum 15.09.2026 nicht und lieferte am ersten Tag nach
    einer Zuordnung **gar keine** Zahl je Gerät.
    """

    wert_kwh: float
    seit: datetime
    bis: datetime
    ab_tagesbeginn: bool
    bis_tagesende: bool


async def _tagesdetail_boundary_diff_mit_grund(
    db: AsyncSession,
    anlage,
    quellen_energy,
    sensor_key: str,
    sensor_id: Optional[str],
    ts_start: datetime,
    ts_ende: datetime,
    datum: date,
    *,
    rueckfall_tagesrand: bool = False,
) -> tuple[Optional["TagesRandMenge"], Optional[str]]:
    """Boundary-Diff eines kumulativen kWh-Zählers über das HA-Tagesfenster.

    **Warum als Modul-Funktion und nicht als Closure** (#263): Sie hat zwei
    Aufrufer — `get_tagesdetail_kwh` und `get_betriebsart_strom_tageswerte`.
    Beide brauchen dieselbe Tagesreset-Behandlung; sie ein zweites Mal
    hinzuschreiben wäre die F-56-Klasse (*„eine Regel, die an zwei Stellen
    nachgebaut wird, driftet"*), und ausgerechnet an diesem Feld ist sie schon
    einmal gedriftet.

    Args:
        rueckfall_tagesrand: **R-4** (15.09.2026). Ohne den Schalter ist das
            Ergebnis bitgleich zu vorher, nur um die Fenster-Marke ergänzt. Mit
            ihm gilt zusätzlich: *fehlt ein Tagesrand, rückt er auf den ersten
            bzw. letzten Stand **im** Tag* — und die Zahl sagt, ab wann bzw. bis
            wann sie gilt.

            ⛔ **Er greift ausschließlich bei einem fehlenden RAND**, nie bei
            einem Zählerrücksprung: dessen ``None`` ist eine *Entscheidung über
            Datenqualität* (N-341), und ein engeres Fenster machte daraus eine
            kleinere, ebenso falsche Zahl. Die Struktur schützt davor von
            selbst — gefragt wird nur der Rand, der wirklich fehlt; stehen
            beide, entscheidet weiterhin allein
            {@link _tageswert_aus_raendern}.

            ⛔ **Und er ist ein Schalter, kein Default.** Der zweite Leser
            dieser Funktion ist über ``get_komponenten_tageskwh`` der
            **gespeicherte** Tageswert (``TagesZusammenfassung.komponenten_kwh``);
            dort wäre eine Menge „seit 11 Uhr" ein Tageswert wie jeder andere —
            dieselbe Klasse wie F-66 eine Zeitebene höher. Nur die **Anzeige**
            bekommt den Rückfall, weil sie ihn beschriften kann.
    """
    s0 = await get_snapshot(
        db, anlage.id, sensor_key, sensor_id, ts_start,
        quellen_energy=quellen_energy,
    )
    s1 = await get_snapshot(
        db, anlage.id, sensor_key, sensor_id, ts_ende,
        quellen_energy=quellen_energy,
    )
    von, bis = ts_start, ts_ende
    if rueckfall_tagesrand and (s0 is None or s1 is None):
        if s0 is None:
            # ⭐ Zählerlücken wie HA (R1, §2 Wärme/Klima-Tagesleser): fehlt der
            # Stand am Fensterbeginn, trägt zuerst der LETZTE STAND DAVOR —
            # beliebig weit zurück, wie HA eine Stunde rechnet. Die Energie
            # einer Lücke über Mitternacht gehört dann zu diesem Tag (wie im
            # HA-Dashboard und wie in der Stunden-Tabelle desselben Tages).
            # Erst wenn es davor keinen Stand gibt (die Reihe beginnt im
            # Fenster), rückt der Rand auf den ersten Stand im Fenster.
            anker = await letzter_stand_vor(
                db, anlage.id, sensor_key, ts_start,
                sensor_id=sensor_id, quellen_energy=quellen_energy,
            )
            if anker is not None:
                von, s0 = anker
            else:
                von_neu = await erster_stand_im_fenster(
                    db, anlage.id, sensor_key, ts_start, ts_ende,
                )
                if von_neu is not None:
                    s0 = await get_snapshot(
                        db, anlage.id, sensor_key, sensor_id, von_neu,
                        quellen_energy=quellen_energy,
                    )
                    von = von_neu
        if s1 is None:
            bis_neu = await letzter_stand_im_fenster(
                db, anlage.id, sensor_key, von, ts_ende,
            )
            # ⚠ **Echt größer, nicht „größer gleich".** Ein einziger Stand im
            # Tag ist kein Fenster: ``_tageswert_aus_raendern(s, s)`` lieferte
            # eine gemessene **0**, und die sähe aus wie „nichts gelaufen"
            # (ADR-002/P4, F-42-Klasse). Gemessen am Sprengsatz S20.
            if bis_neu is not None and bis_neu > von:
                s1 = await get_snapshot(
                    db, anlage.id, sensor_key, sensor_id, bis_neu,
                    quellen_energy=quellen_energy,
                )
                bis = bis_neu
    # ⛔ **Hier stand bis zum 15.09.2026 zusätzlich ``or bis <= von``.** Der
    # Sprengsatz S20 blieb daran **still**, und die Nachschau gab ihm recht: Der
    # Zweig ist unerreichbar — ``von`` rückt nur vor, wenn ``s0`` fehlte, und
    # ``bis`` nur zurück, wenn ``bis_neu > von`` gilt. Eine tote Klausel, die
    # kein Sprengsatz treffen kann, ist keine Absicherung, sondern Rauschen;
    # die echte Kante bewacht die Zeile ``bis_neu > von`` oben.
    if s0 is None or s1 is None:
        return None, GRUND_KEINE_ZAEHLERSTAENDE
    wert = await _tageswert_aus_raendern(
        db, anlage.id, sensor_key, s0, s1, von, bis, datum,
    )
    # W-18: `_tageswert_aus_raendern` gibt bei einem Rücksprung bewusst `None`
    # zurück und schreibt eine Logzeile — die kein Anwender sieht. Hier bekommt
    # derselbe Zustand einen Namen, damit die Oberfläche ihn aussprechen kann.
    if wert is None:
        return None, GRUND_ZAEHLER_RUECKSPRUNG
    return TagesRandMenge(
        wert_kwh=wert, seit=von, bis=bis,
        # Ein Anker VOR dem Fenster deckt den Tagesbeginn (R1) — keine
        # Einschränkung auszuweisen (G3: eedc markiert nicht mehr als HA).
        ab_tagesbeginn=von <= ts_start, bis_tagesende=bis == ts_ende,
    ), None


async def _tagesdetail_boundary_diff(
    db: AsyncSession,
    anlage,
    quellen_energy,
    sensor_key: str,
    sensor_id: Optional[str],
    ts_start: datetime,
    ts_ende: datetime,
    datum: date,
    *,
    rueckfall_tagesrand: bool = False,
) -> Optional[float]:
    """Nur der Wert — für Aufrufer, die den Grund nicht brauchen.

    ⚠ **Kein zweiter Rechenweg**: ein Durchreicher auf
    {@link _tagesdetail_boundary_diff_mit_grund}. Die Tagesreset-Behandlung
    steht weiterhin genau einmal im Baum (F-56).
    """
    menge, _grund = await _tagesdetail_boundary_diff_mit_grund(
        db, anlage, quellen_energy, sensor_key, sensor_id,
        ts_start, ts_ende, datum, rueckfall_tagesrand=rueckfall_tagesrand,
    )
    return menge.wert_kwh if menge is not None else None


async def get_betriebsart_strom_tageswerte(
    db: AsyncSession,
    anlage,
    investitionen_by_id: dict,
    datum: date,
    *,
    rueckwaerts: bool = False,
    kanal_tag: bool = False,
    naht=None,
) -> dict[str, dict[str, float]]:
    """Tages-kWh der **gemessenen** Betriebsart-Zähler, je Wärmepumpe (#263).

    ``kanal_tag``: Kanal-Tag ⇒ Kalendertag (``tagesfenster_fuer``, HA-Bauform S4, Bauplan §10a (1)). ``naht``: das Fenster
    eines Bestandstags an einer Naht (``kanal/tagesnaht.NahtFenster``, Nachtrag N2, H64 = A).

    ⛔ **``rueckwaerts`` ist keine Stilfrage (N-434, 11.09.2026).** Diese Werte
    sind **Teilmengen** eines Bezugs, und der Bezug steht in
    ``TagesZusammenfassung.komponenten_kwh`` — im HA-Add-on als Σ der 24
    LTS-Slots, also im Fenster [Vortag 23:00, Heute 23:00). Im bisherigen
    Tagesfenster [00:00, 24:00) gelesen, stand die Differenz zweier Randstunden
    als „nicht aufgeteilt" in der Tagesaufteilung (gemessen: 1,8 von 7,0 kWh an
    einem Gerät, das nur heizt) — oder die Aufteilung verschwand ganz. Der
    Aufrufer entscheidet über ``tageszeile_ist_rueckwaerts`` an der Herkunft
    DERSELBEN Tageszeile, aus der er den Bezug nimmt.

    **Warum je Investition und nicht als anlagenweite Σ** — anders als jedes
    andere Feld in `get_tagesdetail_kwh`: Die Regel *gemessen schlägt
    abgeleitet* gilt **ganz oder gar nicht je Zeile**
    (`core/berechnungen/betriebsart_gemessen.py`). Eine Anlage darf eine
    Klimaanlage mit Betriebsart-Zählern und eine Wärmepumpe ohne haben; erst
    die Auflösung je Gerät entscheidet, welcher der beiden Wege für dieses
    Gerät gilt. Eine vorab gebildete Summe hätte diese Entscheidung schon
    verloren.

    ⚠ **Die Feldnamen bleiben unangetastet — samt Innengerät-Suffix**
    (`betriebsart_strom_kuehlen_kwh-3`). Das Ergebnis-Dict geht unverändert in
    `modus_strom_zeile()`, und dort löst `_aufgeloest` die Regel *Gerätefeld
    gewinnt, sonst Σ Innengeräte* auf. Sie hier vorab zu summieren würde genau
    diese Regel ein zweites Mal implementieren — und „Gerätefeld + Innengeräte"
    wäre die Doppelzählungs-Klasse, die der Modul-Kopf dort ausdrücklich
    ausschließt.

    Returns:
        ``{inv_id_str: {feldname: kwh}}`` — nur Wärmepumpen mit mindestens
        einem gemappten Betriebsart-Zähler **und** vorhandenen Snapshots.
        Fehlt beides, fehlt der Eintrag (P4: keine Aussage statt einer 0).
    """
    from backend.core.betriebsmodus import ist_betriebsart_strom_feld
    from backend.services.kanal.bilanz_adapter import geloeschte_eauto_felder

    sensor_mapping = anlage.sensor_mapping or {}
    quellen_energy = extract_quellen_energy(anlage)  # C2b-Read-Through
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)  # N-328b
    # N10 (Regel 4): ein am Tag leerer Betriebsart-Zähler (vor seinem bestätigten Beginn, am Tag des Beginns neben einem
    # Stromzähler, der den Tag deckt) misst den Tag nicht — dort zählt der abgeleitete Strom je Betriebsart.
    leer = await geloeschte_eauto_felder(db, anlage.id, datum)
    # Dieselbe Tabelle wie `get_tagesdetail_kwh` (N-444): das Fenster eines Typs
    # steht EINMAL im Baum. Verhalten bitgleich zur früheren lokalen Weiche —
    # `waermepumpe` ist dort „bedingt", und dieser Aufrufer liest nur Wärmepumpen.
    rng = tagesfenster_fuer(
        "waermepumpe", datum, tageszeile_rueckwaerts=rueckwaerts, kanal_tag=kanal_tag,
        naht=naht.fuer("waermepumpe") if naht is not None else (False, False),
    )
    start_off, end_off = rng.boundary_offsets  # (-1, 23) bzw. (0, 24)
    ts_start = rng.boundary_at(start_off)
    ts_ende = rng.boundary_at(end_off)

    ergebnis: dict[str, dict[str, float]] = {}
    for inv_id_str, inv, inv_data in _investitionen_mit_mapping(
        sensor_mapping, investitionen_by_id
    ):
        if getattr(inv, "typ", None) != "waermepumpe":
            continue
        felder = inv_data.get("felder", {}) or {}
        # N-328b: Die Feldnamen kommen aus BEIDEN Ablagen. Ein per MQTT
        # gespeister Betriebsart-Zähler steht nicht in `felder` — sein
        # `sensor_key` steht in `mqtt_keys`, und nur dort. Wer allein über
        # `felder` iteriert, sieht ihn nie.
        praefix = f"inv:{inv_id_str}:"
        kandidaten = zaehler_feld_kandidaten(inv_id_str, felder, mqtt_keys)
        je_inv: dict[str, float] = {}
        for feld in sorted(kandidaten):
            if not ist_betriebsart_strom_feld(feld):
                continue
            cfg = felder.get(feld)
            if praefix + feld in leer or not feld_hat_zaehler(cfg, praefix + feld, quellen_energy, mqtt_keys):
                continue
            # R-4: derselbe Rückfall wie in `get_tagesdetail_kwh` — die
            # Teilmengen eines Tages müssen im selben Fenster stehen wie ihr
            # Bezug, und der bekommt ihn seit dem 15.09.2026 auch. Ohne das
            # fiele am ersten Tag nach einer Zuordnung die ganze Aufteilung in
            # den Rest *nicht aufgeteilt*, obwohl sie gemessen ist.
            d = await _tagesdetail_boundary_diff(
                db, anlage, quellen_energy,
                praefix + feld, cfg.get("sensor_id") if isinstance(cfg, dict) else None,
                ts_start, ts_ende, datum, rueckfall_tagesrand=True,
            )
            if d is None:
                continue
            je_inv[feld] = d
        if je_inv:
            ergebnis[str(inv_id_str)] = je_inv
    return ergebnis


async def get_wp_strom_stufe_je_investition(
    db: AsyncSession,
    anlage,
    investitionen_by_id: dict,
    tag: Optional[date] = None,
) -> dict[str, str]:
    """Welche **K3-Stufe** trägt der Tagesbezug je Wärmepumpe? (N-462)

    ``{inv_id_str: "fein" | "gesamt"}`` — dieselbe Frage und **derselbe
    Eingang**, mit dem ``investition_beitraege`` den Tageswert in
    ``TagesZusammenfassung.komponenten_kwh`` gelegt hat: ``feld_hat_zaehler``
    über HA-Mapping **und** MQTT-Keys. ⭐ Seit WK-16d ist das genau **ein**
    Feld — ``stromverbrauch_kwh`` —, weil ein zugeordneter Gesamtzähler die
    Menge ist (K1) und die Registry-Achsen an der Stufe nichts mehr entscheiden.

    ⛔ **Warum das eine eigene Funktion ist und keine Ableitung aus dem
    Kennzeichen.** ``funktionsfremd_abzug_kwh`` fragt *„steht der funktionsfremde
    Anteil überhaupt im Nenner?"* (SOLL-§9-E7/Option A). Der Nenner des
    Tagesstapels ist ``komponenten_kwh[waermepumpe_<id>]``, und ob darin die
    feine Summe oder der Gesamtzähler steht, entscheidet K3 — nicht
    ``getrennte_strommessung``. **Gemessen** (13.09.2026): derselbe Bezug,
    derselbe abgeleitete Split, Tages-Arbeitszahl **3,00 mit** und **3,75 ohne**
    gesetztes Kennzeichen — 20 % Unterschied durch einen Schalter, der in dieser
    Lage nichts misst. Klasse **N-450**: *„denselben Layer zu rufen genügt nicht,
    es müssen dieselben EINGÄNGE sein."*

    ⚠ **Die Antwort hängt an der Zuordnung — seit Nachtrag N10 an der Zuordnung des Tags** (``tag``): vor dem Beginn
    der Quelle eines Stromfelds steht es dort wie «Keine» (``_mapping_des_tags``, Regel 5) — dieselbe Stufe wie der
    Tagesweg (``investition_beitraege`` über dieselbe Zuordnung), sonst gingen Tagesweg und Nenner-Abzug der Arbeitszahl
    auseinander (Klasse N-462). Ohne ``tag`` die heutige Zuordnung; ``waerme_verlauf.stufe_je_tag`` fragt je Tag nur dort
    nach, wo ein Stromfeld leer ist.
    """
    from backend.core.berechnungen.betriebsart_gemessen import (
        betriebsart_strom_felder_belegt,
    )
    from backend.core.field_definitions import feine_strom_achsen, wp_strom_stufe

    if tag is not None and await _wp_feld_leer(db, anlage, investitionen_by_id, tag):
        sensor_mapping, quellen_energy = await _mapping_des_tags(db, anlage, tag)
    else:
        sensor_mapping = anlage.sensor_mapping or {}
        quellen_energy = extract_quellen_energy(anlage)
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)

    ergebnis: dict[str, str] = {}
    for inv_id_str, inv, inv_data in _investitionen_mit_mapping(
        sensor_mapping, investitionen_by_id
    ):
        if getattr(inv, "typ", None) != "waermepumpe":
            continue
        felder = inv_data.get("felder", {}) or {}
        praefix = f"inv:{inv_id_str}:"

        def _belegt(feld: str, _f=felder, _p=praefix) -> bool:
            return feld_hat_zaehler(
                _f.get(feld), _p + feld, quellen_energy, mqtt_keys,
            )

        # K3 Regel 4 (R-1): dieselben zwei Eingänge wie in der Beitragsschicht.
        # Die Stufe entscheidet den Nenner-Abzug (E7/Option A) — steht dort
        # „betriebsart", IST die Menge die Σ der Betriebsart-Zähler und der
        # funktionsfremde Anteil steckt darin, muss also abgezogen werden.
        ergebnis[str(inv_id_str)] = wp_strom_stufe(
            hat_gesamtzaehler=_belegt("stromverbrauch_kwh"),
            hat_feine_achsen=any(
                _belegt(f) for f in feine_strom_achsen(
                    getattr(inv, "parameter", None) or {}
                )
            ),
            hat_betriebsart_zaehler=bool(betriebsart_strom_felder_belegt(
                zaehler_feld_kandidaten(inv_id_str, felder, mqtt_keys), _belegt,
            )),
        )
    return ergebnis


async def _wp_feld_leer(db: AsyncSession, anlage, investitionen_by_id: dict, tag: date) -> bool:
    """N10: ist am Tag ein Stromfeld einer Wärmepumpe leer (``kanal/bilanz_adapter.geloeschte_eauto_felder``)? Nur dann fragt
    die Stufe die Zuordnung des Tags; sonst bleibt sie die der heutigen Zuordnung (bitgleich wie vorher)."""
    from backend.services.kanal.bilanz_adapter import geloeschte_eauto_felder

    wp = tuple(f"inv:{i}:" for i, inv in investitionen_by_id.items() if getattr(inv, "typ", None) == "waermepumpe")
    return bool(wp) and any(k.startswith(wp) for k in await geloeschte_eauto_felder(db, anlage.id, tag))


async def get_wp_strom_stufe_je_tag(db: AsyncSession, anlage, investitionen_by_id: dict, tage) -> dict[date, dict[str, str]]:
    """``get_wp_strom_stufe_je_investition`` je Tag (Nachtrag N10, Regel 5) — einmal die heutige Zuordnung, je Tag nur dort
    neu, wo ein Stromfeld leer ist."""
    basis = await get_wp_strom_stufe_je_investition(db, anlage, investitionen_by_id)
    out: dict[date, dict[str, str]] = {}
    for t in tage:
        out[t] = (await get_wp_strom_stufe_je_investition(db, anlage, investitionen_by_id, tag=t)
                  if await _wp_feld_leer(db, anlage, investitionen_by_id, t) else basis)
    return out


@dataclass(frozen=True)
class TagesDetail:
    """Die Tages-Detailwerte **und warum die fehlenden fehlen** (W-18).

    ⛔ **Warum das ein Rückgabetyp ist und kein zweiter Aufruf.** Der Grund
    entsteht aus derselben Zuordnung, denselben Snapshots und derselben
    Tagesreset-Behandlung wie der Wert. Eine zweite Funktion, die dieselben
    Regeln noch einmal abläuft, wäre die F-56-Klasse — und sie würde
    zuverlässig genau dann driften, wenn eine der drei Regeln sich ändert.
    """

    #: ``{ausgabe_key: Σ_kwh}`` — wie bisher, nur Felder mit Wert.
    werte: dict[str, float]
    #: ``{ausgabe_key: grund}`` für Keys **ohne** Wert. Nie beides zugleich.
    grund_je_feld: dict[str, str]
    #: ``{ausgabe_key: {inv_id: kwh}}`` — dieselben Werte **je Gerät**; ``werte``
    #: ist ihre Summe. Bauschnitt 6: Die Tages-Kühlzahl muss ihren Zähler auf
    #: die Geräte einschränken, die ihren Nenner tragen (R2 beidseitig) — aus
    #: der Summe allein ist das nicht ablesbar (gemessen: 6,0 statt 3,0, wenn ein
    #: Gerät aus dem Tages-Stapel fällt, seine Kälte aber mitgezählt wird).
    werte_je_inv: dict[str, dict[str, float]] = dc_field(default_factory=dict)
    #: ``{ausgabe_key: {inv_id: {feld: kwh}}}`` — die Feldwerte, die je Gerät
    #: in ``geraetefeld_oder_innengeraete`` gingen (Gerätefeld und/oder
    #: Innengerät-Kopien, nur Felder mit Tageswert). Bauschnitt 6b (N-437): Der
    #: Stunden-Verlauf liest die Formen **genau dieser** Felder und löst je
    #: Stunde mit derselben Regel auf — sonst nähme die Stunde eine andere
    #: Quelle als der Tag (gemessen: Gerätefeld mit Rücksprung, Wert aus den
    #: Innengeräten, Form aus dem Gerätefeld ⇒ Stunde 14 leer).
    felder_je_inv: dict[str, dict[str, dict[str, float]]] = dc_field(default_factory=dict)
    #: **Ab wann / bis wann die Zahlen wirklich gemessen sind** (R-4, N-491) —
    #: der früheste und der späteste Rand über alle Felder, die den Tag **nicht**
    #: von 0 bis 24 Uhr abdecken. ``None``, solange jedes gelesene Feld beide
    #: Tagesränder hatte (der Regelfall; dann gibt es nichts auszuweisen).
    #:
    #: ⚠ **Eine Marke für den ganzen Block, nicht je Feld.** Sie beantwortet die
    #: Frage *„deckt diese Sicht den ganzen Tag ab?"*; je Feld beantwortet sie
    #: dieselbe Frage n-mal und zwänge die Oberfläche zu n Fußnoten. Die
    #: Marke ist absichtlich die **weiteste** Einschränkung (spätestes ``von``,
    #: frühestes ``bis``) — sie warnt damit eher zu viel als zu wenig (P4).
    abdeckung_von: Optional[datetime] = None
    abdeckung_bis: Optional[datetime] = None
    #: Fund-Päckchen A (A1): je Gerät und gelesenem Feld der gemessene Zeitraum ``(von, bis)`` — ``None`` heißt
    #: Tagesrand. Die Arbeitszahl des Tages fragt damit, ob Wärme und Strom eines Geräts denselben Zeitraum decken
    #: (``waermepumpe_kennzahl.zeitraum_versetzt``); die Marke oben beantwortet nur den Block.
    fenster_je_inv: dict[str, dict[str, tuple]] = dc_field(default_factory=dict)


#: **(typ, mapping-feld) → semantischer Ausgabe-Key** — die Feldmenge, die
#: `get_tagesdetail_kwh` erhebt und die der Bereichs-Leser des Wärme/Klima-
#: Verlaufs teilt.
#:
#: ⭐ **Warum sie eine Modul-Konstante ist** (10.09.2026): Sie stand als lokale
#: Variable in `get_tagesdetail_kwh` und war damit für jeden anderen Leser
#: unerreichbar — obwohl `core/berechnungen/waermepumpe_kennzahl.py` künftige
#: Leser ausdrücklich hierher schickt (*„die AUSGABE-Tabelle … erweitern, damit
#: ihn niemand neu suchen muss"*, Weg zur Tages-Kühlzahl). Der Monats-Verlauf
#: brauchte dieselbe Menge für 28–31 Tage; eine zweite Liste hätte bedeutet,
#: dass **Bauschnitt 6** (Kälte je Tag) an zwei Stellen gebaut werden muss.
#:
#: Alle Felder liegen in `KUMULATIVE_ZAEHLER_FELDER`, sind also per
#: Boundary-Diff erhebbar. Wichtig: speicher- und emob-`ladung_netz_kwh` sind
#: verschiedene Begriffe → getrennte Ausgabe-Keys (sonst Vermischung). Wallbox
#: und E-Auto fließen in DENSELBEN emob-Key (Σ).
TAGESDETAIL_AUSGABE: dict[tuple[str, str], str] = {
    ("waermepumpe", "strom_heizen_kwh"): "wp_strom_heizen_kwh",
    ("waermepumpe", "strom_warmwasser_kwh"): "wp_strom_warmwasser_kwh",
    # R-4/N-482: der **Gesamt**-Stromzähler je Gerät. Er steht hier nicht, weil
    # die Tagessicht ihn als eigene Zeile zeigte — er steht hier, damit der Tag
    # K3 an denselben Werten entscheiden kann wie der Monat, wenn der
    # aggregierte Tageswert (`komponenten_kwh`) für ein Gerät fehlt: ein
    # zugeordneter, an diesem Tag **stummer** Gesamtzähler ließ bis zum
    # 15.09.2026 die feinen Achsen nicht tragen, weil die Beitragsschicht
    # 1-aus-n an der *Zuordnung* entscheidet.
    ("waermepumpe", "stromverbrauch_kwh"): "wp_strom_gesamt_kwh",
    # R-2/N-487: die gemessene **Nutzenergie Heizbetrieb**. Bis zum 15.09.2026
    # mappte diese Tabelle von den vier Nutzenergie-Feldern nur KUEHLEN — ein
    # Gerät, das seine Heizwärme je Betriebsart misst, zeigte sie in Monat und
    # Jahr und im Tag nicht, und der Kasten nannte dort „Wärmemengenzähler
    # zuordnen", obwohl er zugeordnet war. Die Weiche darüber (D1-Stufe 3,
    # `waermepumpe_kennzahl.heizwaerme_kwh`) ist dieselbe wie im Monat; sie
    # steht NICHT in `WAERME_AUSGABE_KEYS`, weil dort summiert wird und diese
    # Menge die Heizwärme **ersetzt**, statt sie zu ergänzen.
    ("waermepumpe", BETRIEBSART_NUTZENERGIE_FELD[HEIZEN]):
        "wp_betriebsart_heizen_kwh",
    # thermische Wärme (nur mit Wärmemengenzähler-Sensor; in der Bilanz
    # ausgeschlossen, hier für Tages-JAZ/Wärme).
    ("waermepumpe", "heizenergie_kwh"): "wp_heizung_kwh",
    ("waermepumpe", "warmwasser_kwh"): "wp_warmwasser_kwh",
    # N-391: der gemeinsame Wärmemengenzähler. Er ist der **Gesamtwert** über
    # den beiden Achsen (D1) — deshalb steht er NICHT in `WAERME_AUSGABE_KEYS`
    # (dort wird summiert; er würde dieselbe Wärme ein zweites Mal in die Linie
    # legen). Der Tag löst ihn mit derselben Vorrangregel auf wie der Monat.
    ("waermepumpe", "waerme_kwh"): "wp_waerme_kwh",
    # Kälte (Bauschnitt 6): eine **eigene Rolle**, kein Wärme-Sonderfall —
    # deshalb NICHT in `WAERME_AUSGABE_KEYS` (Konzept Wärme/Klima §8). Das Feld
    # gibt es auch je Innengerät; `get_tagesdetail_kwh` und der Bereichs-Leser
    # lösen den Suffix mit `geraetefeld_oder_innengeraete` auf.
    ("waermepumpe", BETRIEBSART_NUTZENERGIE_FELD[KUEHLEN]): "wp_kaelte_kwh",
    # P-433-3 S2 (G2): der Heizstab-Zähler — eine **Teilmenge** des Gerätestroms (H-B), deshalb weder in
    # `WAERME_AUSGABE_KEYS` noch in `WP_STROM_AUSGABE_ZU_FELD` (K3 entscheidet ohne ihn). Er trägt nur die
    # Ausweis-Zahl „AZ ohne Zusatzheizung" des Tages (`tag-detail`).
    ("waermepumpe", "heizstab_strom_kwh"): "wp_heizstab_kwh",
    # N-770/N-771 (Bauplan F5, für E3): der Netzbezug zum Komponenten-Tarif — Teilmenge wie der Heizstab, weder Wärme
    # noch WP-Strom-Ausgabe. Die Stundenwerte tragen später die Slot-Kosten der Tagessicht.
    ("waermepumpe", "netzbezug_eigener_tarif_kwh"): "wp_netz_eigener_tarif_kwh",
    ("wallbox", "netzbezug_eigener_tarif_kwh"): "wallbox_netz_eigener_tarif_kwh",
    ("speicher", "ladung_netz_kwh"): "speicher_ladung_netz_kwh",
    ("wallbox", "ladung_pv_kwh"): "emob_ladung_pv_kwh",
    ("wallbox", "ladung_netz_kwh"): "emob_ladung_netz_kwh",
    ("e-auto", "ladung_pv_kwh"): "emob_ladung_pv_kwh",
    ("e-auto", "ladung_netz_kwh"): "emob_ladung_netz_kwh",
}

#: Die Wärme-Ausgabekeys — die Teilmenge, die der Verlauf als Linie zeichnet.
WAERME_AUSGABE_KEYS: frozenset[str] = frozenset(
    {"wp_heizung_kwh", "wp_warmwasser_kwh"}
)

#: **Ausgabe-Key → Registry-Feld** für die drei Strom-Größen einer Wärmepumpe —
#: der Rückweg aus der Tabelle oben.
#:
#: ⭐ **Wozu (R-4):** ``wp_strom_aufteilung`` beantwortet K3 an **Registry**-
#: Feldnamen, weil sie für eine Monatszeile geschrieben ist. Damit der Tag
#: dieselbe Funktion rufen kann statt die Regel nachzubauen, braucht er genau
#: diese Rückabbildung. Sie wird **abgeleitet** und nicht getippt: eine zweite
#: Liste neben der Tabelle wäre die F-56-Form.
WP_STROM_AUSGABE_ZU_FELD: dict[str, str] = {
    ausgabe: feld
    for (typ, feld), ausgabe in TAGESDETAIL_AUSGABE.items()
    if typ == "waermepumpe"
    and (feld in WP_GESAMT_STROM_FELDER or feld in FEINE_STROM_FELDER)
}


@dataclass
class _TagesDetailKontext:
    """RF-72 (Bauform RF-1): die geteilten Eingänge von ``get_tagesdetail_kwh`` und die Sammler, die die Phasen in
    derselben Reihenfolge füllen wie bisher die eine Schleife (Werte, Gründe, je Gerät, je Feld, Abdeckung)."""

    db: AsyncSession
    anlage: object
    datum: date
    quellen_energy: dict
    mqtt_keys: object
    tageszeile_rueckwaerts: bool
    kanal_tag: bool
    #: Nachtrag N2 (H64 = A): das Fenster eines Bestandstags an einer Naht (``kanal/tagesnaht.NahtFenster``) — ``None``: keine.
    naht: Any = None
    #: Nachtrag N10 (T1, Entscheid Master H-N10-4): die Felder vor dem Beginn ihrer Quelle — zugeordnet, aber ohne Werte am Tag
    #: (Grund «keine Zählerstände», nicht «nicht zugeordnet»).
    vor_beginn: frozenset = frozenset()
    summen: dict = dc_field(default_factory=dict)
    # W-18: Warum ein Ausgabe-Key FEHLT — je Key der Zustand, der ihn verhindert
    # hat. Er entsteht in **derselben** Schleife wie der Wert; eine zweite
    # Schleife mit denselben Regeln wäre die F-56-Klasse.
    grund_kandidat: dict = dc_field(default_factory=dict)
    je_inv: dict = dc_field(default_factory=dict)
    felder_je: dict = dc_field(default_factory=dict)
    abdeckung_von: Optional[datetime] = None
    abdeckung_bis: Optional[datetime] = None
    fenster_je: dict = dc_field(default_factory=dict)

    async def diff(
        self, sensor_key: str, sensor_id: Optional[str], *, rng: BoundaryRange,
    ) -> tuple[Optional["TagesRandMenge"], Optional[str]]:
        """Zwei Randstände des Feldes im Fenster ``rng`` (RF-72: bis 5.11.2026 die Closure ``_diff``)."""
        start_off, end_off = rng.boundary_offsets
        return await _tagesdetail_boundary_diff_mit_grund(
            self.db, self.anlage, self.quellen_energy, sensor_key, sensor_id,
            rng.boundary_at(start_off), rng.boundary_at(end_off),
            self.datum, rueckfall_tagesrand=True,
        )


def _fenster_je_typ(ctx: _TagesDetailKontext, typ: Optional[str]) -> BoundaryRange:
    """Phase von ``get_tagesdetail_kwh`` (RF-72): das Tagesfenster, in dem dieser Gerätetyp gelesen wird —
    ``tagesfenster_fuer`` (N-435 · N-444, SOLL §3.3/S1a; an einem Kanal-Tag der Kalendertag, HA-Bauform S4)."""
    # ⛔ **Jeder Typ liest im Fenster SEINES Bezugs (N-435 · N-444, SOLL §3.3/S1a).**
    # Ein Tagesdetail ist eine Teilmenge, ein Anteil oder ein Quotient — Zähler
    # und Bezug müssen denselben Zeitraum abdecken, sonst ist die Zahl eine
    # Rechnung über zwei Tage. Welches Fenster ein Typ trägt, steht **einmal** in
    # `boundary_range.TAGESFENSTER_JE_TYP`; hier wird es nur je Investition
    # abgefragt (keine zusätzliche DB-Abfrage — weiterhin zwei Randstände je Feld).
    #
    # ⚠ **Es ist NICHT „alle rückwärts".** Die Wärmepumpe bleibt bedingt: ihr
    # Bezug `komponenten_kwh` ist im HA-Add-on Σ der LTS-Slots [Vortag 23:00,
    # 23:00), im Snapshot-Pfad [00:00, 24:00) — über das falsche Fenster gelesen
    # war die Arbeitszahl um die Differenz zweier Randstunden verfälscht
    # (gemessen: 2,23 statt 4,04 an einer Wärmepumpe, die jede Stunde 3,0 macht).
    # Speicher, Wallbox und E-Auto hängen dagegen an den **Stundenzeilen**, und
    # die liegen seit N-382 unbedingt rückwärts — dort ist der Versatz in JEDER
    # Installation da.
    #
    # ⭐ **Hier stand bis N-444: „Speicher- und E-Mob-Felder behalten [0, 24) …
    # Verdacht V-4, aber nicht gemessen".** Gemessen ist er seit dem 12.09.2026
    # (Demo-DB, 187 Tage): an 18 von 182 Tagen weicht die Speicher-Ladung
    # zwischen den Fenstern um mehr als 5 % ab, am 25.11.2025 um +131,9 %
    # (1,11 gegen 2,58 kWh). Die Netzladung konnte dadurch größer sein als ihr
    # eigener Bezug — im Client still auf 100 % gekappt.
    #
    # Das Fenster hängt am Bezug DIESES Typs, nicht am Aufrufweg (S1a).
    # HA-Bauform S4 (§10a (1)): an einem Kanal-Tag folgt jeder Typ seinem Bezug in den Kalendertag.
    return tagesfenster_fuer(
        typ, ctx.datum, tageszeile_rueckwaerts=ctx.tageszeile_rueckwaerts, kanal_tag=ctx.kanal_tag,
        naht=ctx.naht.fuer(typ) if ctx.naht is not None else (False, False),
    )


def _merke_grund(ctx: _TagesDetailKontext, out_key: str, grund: str) -> None:
    """Phase von ``get_tagesdetail_kwh`` (RF-72, W-18): je Ausgabe-Key der aussagekräftigste Grund
    (``GRUND_RANG``) — RF-72: bis 5.11.2026 die gleichnamige Closure."""
    # ⚠ **Der schwächste Grund gewinnt, und das ist Absicht.** Ein Ausgabe-Key
    # kann mehrere Geräte tragen (`emob_ladung_pv_kwh` = Wallbox + E-Auto).
    # Liefert eines davon einen Wert, ist die Zahl da und es gibt nichts zu
    # erklären; nur wenn KEIN Gerät geliefert hat, wird ein Grund genannt — und
    # dann der aussagekräftigste: „zugeordnet, aber leer" schlägt „nicht
    # zugeordnet", denn das ist der Fall, den der Anwender nicht selbst sieht.
    vorher = ctx.grund_kandidat.get(out_key)
    if vorher is None or GRUND_RANG[grund] > GRUND_RANG[vorher]:
        ctx.grund_kandidat[out_key] = grund


def _gruende(ctx: _TagesDetailKontext) -> dict[str, str]:
    """Phase von ``get_tagesdetail_kwh`` (RF-72, W-18): die Gründe nur für Keys OHNE Wert."""
    # Ein Key mit Wert braucht keine Erklärung — und ein Grund neben einer
    # vorhandenen Zahl wäre ein Widerspruch auf der Fläche.
    return {k: g for k, g in ctx.grund_kandidat.items() if k not in ctx.summen}


def _wallbox_deckt(ctx: _TagesDetailKontext, sensor_mapping: dict, investitionen_by_id: dict):
    """Phase von ``get_tagesdetail_kwh`` (RF-72): N-555 — deckt eine Wallbox mit Zähler die Ladung ab? Abschnitt 2l: die
    dreiwertige Antwort (``komponenten_beitraege.wallbox_deckung``)."""
    # N-555 (Konzept Regel 6, „PV/Netz folgt"): dieselbe Wallbox-Regel wie
    # `komponenten_kwh`. Ist eine Wallbox mit Zähler in Betrieb, zählen die
    # Heim-PV/-Netz-Zähler der Autos nicht zusätzlich — bis 25.09.2026 flossen
    # Wallbox- und Auto-PV hier in denselben Key, der PV-Anteil zählte doppelt.
    _inv_map = (sensor_mapping.get("investitionen") or {})
    return wallbox_deckung(
        investitionen_by_id.values(), sensor_mapping,
        ist_verfuegbar=lambda i, f: feld_hat_zaehler(
            ((_inv_map.get(str(i.id)) or {}).get("felder") or {}).get(f),
            f"inv:{i.id}:{f}", ctx.quellen_energy, ctx.mqtt_keys,
        ),
        datum=ctx.datum,
    )


def _im_eauto_fenster(rng: BoundaryRange, spannen: tuple) -> Optional[BoundaryRange]:
    """Abschnitt 2l: das Fenster eines E-Autos am Tag der Grenze — der Teil von ``rng``, in dem es in der Kategorie zählt
    (``feld_bis_grenze.eauto_fenster``); ``None``, wenn keiner."""
    from backend.services.snapshot.feld_bis_grenze import eauto_fenster

    null = datetime.combine(rng.datum, datetime.min.time())
    von, bis = rng.boundary_at(rng.boundary_offsets[0]), rng.boundary_at(rng.boundary_offsets[-1])
    teile = eauto_fenster(spannen, int(von.timestamp()), int(bis.timestamp()))
    if not teile:
        return None
    a, b = teile[0][0], teile[-1][1]
    return BoundaryRange(datum=rng.datum, boundary_offsets=tuple(
        round((datetime.fromtimestamp(t) - null).total_seconds() / 3600) for t in (a, b)), slot_pairs=())


def _abdeckung(ctx: _TagesDetailKontext, menge: "TagesRandMenge", inv_id_str: str, feld: str) -> None:
    """R-4: die weiteste Einschränkung über alle gelesenen Felder (RF-72: Teil von ``_geraet_oder_innengeraete``); dazu
    der Zeitraum dieses Felds (A1, ``TagesDetail.fenster_je_inv``)."""
    ctx.fenster_je.setdefault(inv_id_str, {})[feld] = (
        None if menge.ab_tagesbeginn else menge.seit, None if menge.bis_tagesende else menge.bis,
    )
    if not menge.ab_tagesbeginn:
        ctx.abdeckung_von = (
            menge.seit if ctx.abdeckung_von is None
            else max(ctx.abdeckung_von, menge.seit)
        )
    if not menge.bis_tagesende:
        ctx.abdeckung_bis = (
            menge.bis if ctx.abdeckung_bis is None
            else min(ctx.abdeckung_bis, menge.bis)
        )


def _kanal_rand_menge(z) -> "TagesRandMenge":
    """Sensorwechsel B-5, Bauplan §9 Nr. 24: **die Abdeckungs-Marke folgt der Quelle des Werts.** Kommt der Wert eines
    Zählers aus dem Kanal (``kanal/feld_leser.kanal_feldzeitraeume``), entsteht seine Marke aus ``gedeckt_von``/
    ``gedeckt_bis`` des Kanal-Zeitraums nach derselben Regel wie bei der Reihe (``_tagesdetail_boundary_diff_mit_grund``):
    ein Stand vor dem Fenster deckt den Tagesbeginn (R1), ein letzter Stand vor dem Fensterende nennt «gemessen bis».
    ``voll`` ist eine Auflösungsregel, keine Deckung — ohne diese Marke verschwiege die Sicht, dass der Wert an einem Tag
    mit einem Stand je Tag nur bis 00:00 reicht (ADR-002/P4)."""
    return TagesRandMenge(
        wert_kwh=z.delta, seit=datetime.fromtimestamp(z.gedeckt_von), bis=datetime.fromtimestamp(z.gedeckt_bis),
        ab_tagesbeginn=z.gedeckt_von <= z.von, bis_tagesende=z.gedeckt_bis >= z.bis,
    )


async def _geraet_oder_innengeraete(
    ctx: _TagesDetailKontext, inv_id_str: str, feld: str, out_key: str, felder: dict, kandidaten,
    rng_typ: BoundaryRange, kanal: dict,
) -> tuple[Optional[float], dict[str, float]]:
    """Phase von ``get_tagesdetail_kwh`` (RF-72): ein Feld EINES Geräts — Gerätefeld und seine Innengerät-Kopien
    je mit Zähler (N-328b) als Randstand-Differenz im Fenster ``rng_typ``, W-18-Grund je fehlendem Feld, Abdeckung;
    dann die EINE Regel ``geraetefeld_oder_innengeraete`` (Gerätefeld ODER Σ Innengeräte, nie addiert).
    **Kanal vor Reihe** (Sensorwechsel B-5): trägt der eigene Kanal eines Zählers das Fenster voll (``kanal``, aus
    ``kanal/feld_leser.kanal_feldzeitraeume`` über dasselbe Fenster), gilt sein Δ statt der Randstand-Differenz — je Zähler;
    die Abdeckungs-Marke dann aus dem Kanal-Zeitraum (``_kanal_rand_menge``, §9 Nr. 24).
    Rückgabe ``(Tageswert des Geräts oder None, gelesene Felder)``."""
    # ⭐ Bauschnitt 6: Gerätefeld UND seine Innengerät-Kopien (Suffix
    # `-<id>`). Bis dahin las diese Schleife allein den exakten Key — ein
    # Multisplit mit Kälte je Innengerät bekam deshalb keine Zahl und den
    # Grund „nicht zugeordnet", obwohl beide Zähler zugeordnet waren
    # (gemessen 11.09.2026). Für Felder ohne Innengerät-Kopien ist die
    # Liste leer und die Schleife bitgleich zu vorher.
    werte_geraet: dict[str, float] = {}
    for k in (feld, *innengeraet_felder(feld, kandidaten)):
        cfg = felder.get(k)
        sensor_key = f"inv:{inv_id_str}:{k}"
        # ⛔ N-328b: Hier entschied bis 2026-08-27 `strategie == "sensor"`,
        # ob das Feld überhaupt erhoben wird — und wer per MQTT misst,
        # bekam von W-18 den Grund „Kein Zähler zugeordnet" zu lesen,
        # obwohl seine Zählerstände in der Datenbank standen. Der Grund
        # war damit nicht nur nutzlos, sondern **falsch**: Er riet zu
        # einer Zuordnung, die es gar nicht braucht.
        if not feld_hat_zaehler(cfg, sensor_key, ctx.quellen_energy, ctx.mqtt_keys):
            # N10 (T1): ein Feld vor dem Beginn seiner Quelle ist zugeordnet und hat an diesem Tag nur keine Werte
            _merke_grund(ctx, out_key, GRUND_KEINE_ZAEHLERSTAENDE if sensor_key in ctx.vor_beginn else GRUND_NICHT_ZUGEORDNET)
            continue
        if sensor_key in kanal:
            werte_geraet[k] = kanal[sensor_key].delta
            _abdeckung(ctx, _kanal_rand_menge(kanal[sensor_key]), inv_id_str, k)  # die Marke folgt der Quelle (§9 Nr. 24)
            continue
        menge, grund = await ctx.diff(
            sensor_key, cfg.get("sensor_id") if isinstance(cfg, dict) else None,
            rng=rng_typ,
        )
        if menge is None:
            _merke_grund(ctx, out_key, grund or GRUND_KEINE_ZAEHLERSTAENDE)
            continue
        werte_geraet[k] = menge.wert_kwh
        # R-4: die weiteste Einschränkung über alle gelesenen Felder.
        _abdeckung(ctx, menge, inv_id_str, k)
    # Die EINE Regel für Gerät vs. Innengeräte — dieselbe, mit der der
    # Monat und der Nenner (Zweig 1, `modus_strom_zeile`) auflösen.
    return geraetefeld_oder_innengeraete(werte_geraet, feld), werte_geraet


async def _typ_summe(ctx: _TagesDetailKontext, inv_id_str: str, inv, inv_data: dict, wb_deckung) -> None:
    """Phase von ``get_tagesdetail_kwh`` (RF-72): die Ausgabe-Keys EINES Geräts in die Summe seines Typs — E-Auto
    mit Wallbox-Parent oder mit deckender Wallbox übersprungen (N-555-Doppelzählschutz), Fenster des Typs, je
    Ausgabe-Key ``_geraet_oder_innengeraete``; Σ, je Gerät und je Feld in derselben Reihenfolge wie bisher."""
    typ = getattr(inv, "typ", None)
    # E-Auto mit parent (Wallbox misst die Ladung) → Skip, sonst Doppelzählung
    # (spiegelt investition_beitraege/Live-Pfad).
    if typ == "e-auto" and getattr(inv, "parent_investition_id", None) is not None:
        return
    if typ == "e-auto" and wb_deckung.art == DECKT:
        return
    rng_typ = _fenster_je_typ(ctx, typ)
    if typ == "e-auto" and wb_deckung.spannen:         # Abschnitt 2l: am Tag der Grenze nur die Stunden des E-Autos
        rng_typ = _im_eauto_fenster(rng_typ, wb_deckung.spannen)
        if rng_typ is None:
            return
    felder = inv_data.get("felder", {}) or {}
    kandidaten = zaehler_feld_kandidaten(inv_id_str, felder, ctx.mqtt_keys)
    # Sensorwechsel B-5: die Feld-Auskunft «Kanal vor Reihe» für alle Zähler dieses Geräts über dasselbe Fenster.
    from backend.services.kanal.feld_leser import kanal_feldzeitraeume

    start_off, end_off = rng_typ.boundary_offsets
    kanal = await kanal_feldzeitraeume(ctx.db, ctx.anlage.id, [
        f"inv:{inv_id_str}:{k}" for (t, feld) in TAGESDETAIL_AUSGABE if t == typ
        for k in (feld, *innengeraet_felder(feld, kandidaten))
    ], rng_typ.boundary_at(start_off), rng_typ.boundary_at(end_off))
    for (t, feld), out_key in TAGESDETAIL_AUSGABE.items():
        if t != typ:
            continue
        d, werte_geraet = await _geraet_oder_innengeraete(
            ctx, inv_id_str, feld, out_key, felder, kandidaten, rng_typ, kanal,
        )
        if d is None:
            continue
        ctx.summen[out_key] = ctx.summen.get(out_key, 0.0) + d
        geraete = ctx.je_inv.setdefault(out_key, {})
        geraete[inv_id_str] = geraete.get(inv_id_str, 0.0) + d
        ctx.felder_je.setdefault(out_key, {}).setdefault(inv_id_str, {}).update(werte_geraet)


async def get_tagesdetail_kwh(
    db: AsyncSession,
    anlage,
    investitionen_by_id: dict,
    datum: date,
    *,
    tageszeile_rueckwaerts: bool = False,
    kanal_tag: bool = False,
    naht=None,
) -> "TagesDetail":
    """Tages-kWh für Felder, die `get_komponenten_tageskwh` bewusst NICHT separat
    ausweist, die aber Cockpit/Tag für die Detailzeilen braucht (D1 „maximal
    erheben", SPEC-COCKPIT-TAG-JAHR Abschnitt F):

      - WP `strom_heizen_kwh` / `strom_warmwasser_kwh` (getrennte Strommessung) —
        in der Bilanz zu EINEM `waermepumpe_<id>`-Key zusammengefasst.
      - Speicher `ladung_netz_kwh` (Arbitrage) — in der Bilanz bewusst
        ausgeschlossen (Teilmenge von `ladung_kwh`, Doppelzähl-Schutz).

    Boundary-Diff **im Fenster des jeweiligen Bezugs** — je Gerätetyp aus
    {@link tagesfenster_fuer} (SOLL §3.3/S1a, N-444), Tagesreset-Behandlung
    identisch zu `get_komponenten_tageskwh`. Summe
    über alle aktiven Investitionen des Typs. Liefert `{feld: Σ_kwh}` nur für
    tatsächlich als Sensor gemappte Felder mit Snapshot-Daten — fehlt das
    Mapping/der Snapshot, fehlt das Feld (Aufrufer lässt es weg, kein „—"-Clutter).

    ⛔ **Seit W-18 liefert sie zusätzlich den GRUND** ({@link TagesDetail}).
    „Fehlt das Feld, fehlt es eben" war die Bauform, die dietmar1968 einen
    falschen Ratschlag gezeigt hat: Der Client hängte an jedes „—" denselben
    fest verdrahteten Satz *„Sensor zuordnen"* — auch dem Anwender, der
    zugeordnet hatte. Die Erhebung **weiß**, welcher der drei Zustände vorliegt;
    sie hat es bisher nur nicht gesagt.

    Form (RF-72, Bauform RF-1): Orchestrator über den Kontext ``_TagesDetailKontext`` — ``_wallbox_deckt`` (N-555),
    je Gerät mit Zuordnung ``_typ_summe`` (Überspringen N-555, ``_fenster_je_typ`` N-435/N-444, je Ausgabe-Key
    ``_geraet_oder_innengeraete`` mit ``_merke_grund``/``_abdeckung``), am Ende ``_gruende`` (W-18, nur Keys ohne Wert).
    """
    sensor_mapping, quellen_energy = await _mapping_des_tags(db, anlage, datum)  # C2b-Read-Through; K1 2i: des Tags
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)  # N-328b
    # Jeder Typ liest im Fenster SEINES Bezugs (N-435 · N-444) — Begründung in `_fenster_je_typ`.
    ctx = _TagesDetailKontext(
        db=db, anlage=anlage, datum=datum, quellen_energy=quellen_energy, mqtt_keys=mqtt_keys,
        tageszeile_rueckwaerts=tageszeile_rueckwaerts, kanal_tag=kanal_tag, naht=naht,
        vor_beginn=await _vor_beginn_des_tags(db, anlage.id, datum),
    )
    _wb_deckt = _wallbox_deckt(ctx, sensor_mapping, investitionen_by_id)
    for inv_id_str, inv, inv_data in _investitionen_mit_mapping(
        sensor_mapping, investitionen_by_id
    ):
        await _typ_summe(ctx, inv_id_str, inv, inv_data, _wb_deckt)

    return TagesDetail(
        werte=ctx.summen,
        grund_je_feld=_gruende(ctx),
        werte_je_inv=ctx.je_inv,
        felder_je_inv=ctx.felder_je,
        abdeckung_von=ctx.abdeckung_von,
        abdeckung_bis=ctx.abdeckung_bis,
        fenster_je_inv=ctx.fenster_je,
    )


async def get_hourly_counter_sum_by_feld(
    db: AsyncSession,
    anlage,
    investitionen_by_id: dict,
    datum: date,
    feld: str,
) -> dict[int, Optional[float]]:
    """
    Berechnet Stunden-Counter-Summen für ein bestimmtes Feld (z.B. 'wp_starts_anzahl'),
    summiert über alle Investitionen mit gemapptem Counter.

    Zähl-Counter (Starts) werden ganzzahlig summiert; Float-Counter aus
    FLOAT_COUNTER_FELDER (z.B. Betriebsstunden, #238 — 0..1 h pro WP und Stunde)
    behalten ihre Nachkommastellen (3 Stellen). Diese Entscheidung teilt sich der
    Stunden-Aggregator mit dem Tages-Aggregator, damit Tages- und Stundensicht
    nicht auseinanderdriften.

    Backward-Konvention nach Issue #144 (an kWh-Pfad angeglichen, Etappe 3c P2):
    Slot h = `snap[h] − snap[h-1]` = Inkremente [Vortag-23 + h, ..., Heute-h)
    aufgelaufen seit dem vorherigen Stundenboundary.

    Für jede Stunde h (0..23) wird das Inkrement pro Investition aus zwei
    Snapshots gebildet und über alle Investitionen aufaddiert. Negative Deltas
    (Counter-Reset) werden als 0 gewertet.

    **Lücke (Fund-Päckchen F, F6, wie N-817):** eine Stunde ohne Stand am Ende bleibt leer; die erste Stunde mit Stand
    trägt die Menge seit dem letzten Stand davor (Bündel). Bis 23.11.2026 reskalierte ``aggregate_day`` die Stunden auf
    den Tageswert (``verteile_counter_auf_stunden``) — auch an Tagen ohne Lücke, weil der Tageswert den Kalendertag liest
    und die Stunden das Fenster ``[Vortag 23:00, 23:00)``.

    Returns:
        ``CounterStunden`` ``{h: count}`` für h in 0..23 (``None`` = kein Stand am Slot-Ende bzw. noch keiner davor) mit
        ``fenster`` (Menge im Fenster der Stunden, Bezug der Invariante). Fehlt der Counter komplett (kein Mapping), wird
        ein leeres Dict zurückgegeben.
    """
    sensor_mapping = anlage.sensor_mapping or {}
    quellen_energy = extract_quellen_energy(anlage)  # C2b-Read-Through
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)  # N-328b

    relevant_invs: list[tuple[str, Optional[str]]] = []  # (sensor_key, sensor_id)
    for inv_id_str, inv, inv_data in _investitionen_mit_mapping(
        sensor_mapping, investitionen_by_id
    ):
        if feld not in KUMULATIVE_COUNTER_FELDER.get(inv.typ, ()):
            continue
        felder = inv_data.get("felder", {}) or {}
        config = felder.get(feld)
        sensor_key = f"inv:{inv_id_str}:{feld}"
        if not feld_hat_zaehler(config, sensor_key, quellen_energy, mqtt_keys):
            continue
        relevant_invs.append(
            (sensor_key, config.get("sensor_id") if isinstance(config, dict) else None)
        )

    if not relevant_invs:
        return {}

    rng = BoundaryRange.for_hourly_slots(datum)
    snaps_per_inv: dict[str, dict[int, Optional[float]]] = {}
    alle_je = {sk: await fortsetzungs_naehte(db, anlage.id, sk) for sk, _ in relevant_invs}   # B-3
    naehte_je = {sk: trennende(n) for sk, n in alle_je.items()}       # U2 a1 (F5): Nähte mit Rand-Ständen heben beim Laden
    for sensor_key, entity_id in relevant_invs:
        snaps: dict[int, Optional[float]] = {}
        for offset in rng.boundary_offsets:
            ts = rng.boundary_at(offset)
            snaps[offset] = await get_snapshot(
                db, anlage.id, sensor_key, entity_id, ts,
                quellen_energy=quellen_energy,
            )
        snaps_per_inv[sensor_key] = gehobene_staende(snaps, rng.boundary_at, alle_je[sensor_key])

    # Plausibilitäts-Cap pro Stunde: Counter wie WP-Kompressor-Starts haben
    # physikalische Obergrenzen (Mindeststillstand-/-laufzeit), realistisch
    # max. ~20/h. HA-Statistics-Spikes nach Restarts (sum=NULL → state-Fallback,
    # #184) können dagegen Werte in der Größenordnung 10⁴ produzieren, die in
    # einer einzelnen Stunden-Zelle stehenbleiben, während der Tages-Pfad sie
    # über die Boundary-Diff wegfrisst (→ sichtbar als Drift zwischen Tagestab
    # und Stundentab, Forum-Befund Martin 2026-05-11). Ein Bündel über n Stunden
    # (F6) hat die Grenze n-fach.
    as_float = feld in FLOAT_COUNTER_FELDER
    summe: dict[int, float] = {}
    for sensor_key, _ in relevant_invs:
        for slot_idx, d in _counter_slots(snaps_per_inv[sensor_key], rng, naehte_je[sensor_key]).items():
            if d > MAX_PLAUSIBLE_COUNTER_PER_HOUR * _spanne_des_slots(slot_idx, snaps_per_inv[sensor_key]):
                logger.warning(
                    f"Unplausibler Counter-Spike {feld} für anlage={anlage.id} "
                    f"key={sensor_key} ({datum} h={slot_idx}): {d:.0f} > "
                    f"{MAX_PLAUSIBLE_COUNTER_PER_HOUR} je Stunde → 0"
                )
                d = 0
            summe[slot_idx] = summe.get(slot_idx, 0.0) + (d if as_float else int(round(d)))
    result = CounterStunden({h: (None if h not in summe else (round(summe[h], 3) if as_float else int(summe[h])))
                             for h in range(24)})
    result.fenster = _counter_fenster(snaps_per_inv, rng, naehte_je, as_float)
    return result


#: Höchstmenge eines Counters je Stunde (WP-Starts, Betriebsstunden) — darüber ein Spike (#184), der Slot zählt 0.
MAX_PLAUSIBLE_COUNTER_PER_HOUR = 200


class CounterStunden(dict):
    """``{h: Wert}`` der Stunden eines Counters (wie bisher ein ``dict``) samt ``fenster``: die Menge im Fenster der
    Stunden ``[Vortag 23:00, 23:00)`` aus den Rand-Ständen (Fund-Päckchen F, F6) — der Bezug der Invariante
    ``pruefe_counter_konsistent``; ``None``, wenn ein Rand-Stand fehlt oder eine Naht im Fenster liegt (dann keine Prüfung)."""

    fenster: Optional[float] = None


def _spanne_des_slots(slot_idx: int, snaps: dict[int, Optional[float]]) -> int:
    """Die Stunden, die der Slot trägt: 1 bis zum letzten Stand davor (Bündel nach einer Lücke, F6)."""
    n = 1
    while slot_idx - n >= -1 and snaps.get(slot_idx - n) is None:
        n += 1
    return n


def _counter_slots(snaps: dict[int, Optional[float]], rng: BoundaryRange, naehte) -> dict[int, float]:
    """Die Slot-Mengen EINES Counters (Fund-Päckchen F, F6, Entscheid Master 23.11.2026 — wie N-817): ohne Stand am
    Slot-Ende kein Wert; nach einer Lücke trägt der erste Slot mit Stand die Menge seit dem letzten Stand davor (Bündel,
    keine Verteilung, keine Reskalierung). Ein Rücksprung (Counter-Reset) und ein Slot über eine Naht (B-3) zählen 0."""
    out: dict[int, float] = {}
    anker: Optional[int] = None
    for slot_idx, prev_off, curr_off in rng.slot_pairs:
        if snaps.get(prev_off) is not None:
            anker = prev_off
        s1 = snaps.get(curr_off)
        if anker is None or s1 is None:
            continue
        d = s1 - snaps[anker]
        if d < 0 or ueber_naht(rng.boundary_at(anker), rng.boundary_at(curr_off), naehte):
            d = 0  # Counter-Reset → 0 (Warnung wäre redundant zur Tages-Aggregation); B-3: Naht-Slot 0
        out[slot_idx] = d
    return out


def _counter_fenster(snaps_per_inv: dict, rng: BoundaryRange, naehte_je: dict, as_float: bool) -> Optional[float]:
    """Σ (Stand 23:00 − Stand Vortag 23:00) je Counter — die Menge im Fenster der Stunden (F6); ``None`` ohne beide
    Rand-Stände oder mit einer Naht im Fenster."""
    summe = 0.0
    for sk, snaps in snaps_per_inv.items():
        s0, s1 = snaps.get(-1), snaps.get(23)
        if s0 is None or s1 is None or ueber_naht(rng.boundary_at(-1), rng.boundary_at(23), naehte_je[sk]):
            return None
        summe += max(0.0, s1 - s0)
    return round(summe, 3) if as_float else float(int(round(summe)))
