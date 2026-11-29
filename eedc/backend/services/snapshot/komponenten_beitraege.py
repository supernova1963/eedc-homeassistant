"""
Per-Typ-Komponenten-Beitrag-Helper (v3.33.0).

Single Source of Truth dafür, welche Sensor-Felder (per Investitions-Typ)
in `TagesZusammenfassung.komponenten_kwh` einfließen und mit welchem
Vorzeichen — gemeinsam genutzt von Snapshot-Aggregator
(`services.snapshot.aggregator.get_komponenten_tageskwh`) und LTS-Aggregator
(`services.snapshot.lts_aggregator.get_komponenten_tageskwh_lts`).

Hintergrund (Issue #290): Vor v3.33.0 lief die LTS-Variante über eine
generische Schleife über alle gemappten Felder. Speicher mit
`ladung_netz_kwh`-Mapping, Wallbox mit `ladung_pv_kwh`/`ladung_netz_kwh`,
E-Auto mit Split-Sensoren und Wärmepumpe mit thermischen oder Counter-
Sensoren produzierten dadurch Doppelzählungen (Faktor 2–10×). Die Per-Typ-
Whitelist hier spiegelt exakt die Snapshot-Variante als semantische
Wahrheit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Iterable, Optional

from backend.core.berechnungen.betriebsart_gemessen import (
    MODI_OHNE_BEWERTETE_NUTZENERGIE,
    betriebsart_strom_felder_belegt,
)
from backend.core.berechnungen.energie import V2H_KOMPONENTEN_PREFIX
from backend.core.field_definitions import (
    SONSTIGES_KATEGORIE_UNGEPFLEGT,
    feine_strom_achsen,
    groesse_gibt_es_am_geraet,
    sonstiges_feld_reihenfolge,
    wp_strom_stufe,
)
from backend.services.snapshot.keys import (
    BASIS_ZAEHLER_FELDER, PV_AGGREGAT_BASIS_FELD, _categorize_counter,
)

# Das Feld, mit dem ein Erzeuger seinen EIGENEN kumulativen PV-Zähler trägt.
# Gegenspieler des Anlagen-Aggregats `basis:pv_gesamt` (s. `basis_beitraege`).
_PV_JE_INVESTITION_FELD = "pv_erzeugung_kwh"


# Investitions-Typ → Komponenten-Key-Präfix in komponenten_kwh.
# Spiegel zu PV_KOMPONENTEN_PREFIXE in core/berechnungen/energie.py +
# frontend/src/lib/constants.ts.
_TYP_KEY_PREFIX: dict[str, str] = {
    "pv-module": "pv_",
    "balkonkraftwerk": "bkw_",
    "speicher": "batterie_",
    "waermepumpe": "waermepumpe_",
    "wallbox": "wallbox_",
    "e-auto": "eauto_",
    "sonstiges": "sonstige_",
}


@dataclass(frozen=True)
class KomponentenBeitrag:
    """Ein Sensor-Beitrag zu einem Komponenten-Key in komponenten_kwh.

    - `feld`: das Mapping-Feld (z. B. `ladung_kwh`, `stromverbrauch_kwh`)
    - `target_key`: der Ziel-Schlüssel im JSON-Feld
      (z. B. `wallbox_2`, `einspeisung`)
    - `vorzeichen`: +1 oder -1 (Speicher-Entladung, Sonstiges-Verbraucher)
    - `fallback_gruppe`: optional — Either-Or-Markierung für E-Auto
      (mehrere Beiträge mit identischer Gruppe; der Aggregator nimmt
      nur den ersten, der ein Delta != None liefert).
    """

    feld: str
    target_key: str
    vorzeichen: int = +1
    fallback_gruppe: Optional[str] = None


def _is_sensor_mapping(cfg) -> bool:
    """True wenn ein Feld-Mapping als gültiger Sensor konfiguriert ist."""
    return (
        isinstance(cfg, dict)
        and cfg.get("strategie") == "sensor"
        and bool(cfg.get("sensor_id"))
    )


def pv_je_investition_belegt_in_map(
    investitionen_map: dict,
    mqtt_felder_je_investition: Optional[dict[str, set[str]]] = None,
) -> bool:
    """Wie `pv_je_investition_belegt`, aber auf `sensor_mapping["investitionen"]`.

    Zwei Einstiege, weil die Aufrufer verschieden tief stehen: die Aggregatoren
    halten das ganze `sensor_mapping`, `mqtt_hourly_eintraege` bekommt nur den
    Teilbaum durchgereicht. Eine der beiden Formen nachzubauen wäre die
    Kopie, die hier vermieden werden soll.
    """
    if isinstance(investitionen_map, dict):
        for inv_data in investitionen_map.values():
            if not isinstance(inv_data, dict):
                continue
            felder = inv_data.get("felder") or {}
            if _is_sensor_mapping(felder.get(_PV_JE_INVESTITION_FELD)):
                return True
    for felder_vorhanden in (mqtt_felder_je_investition or {}).values():
        if _PV_JE_INVESTITION_FELD in felder_vorhanden:
            return True
    return False


def pv_je_investition_belegt(
    sensor_mapping: dict,
    mqtt_felder_je_investition: Optional[dict[str, set[str]]] = None,
) -> bool:
    """Trägt mindestens ein Erzeuger einen EIGENEN kumulativen PV-Zähler?

    Die Frage entscheidet, ob der Anlagen-Zählerstand `basis:pv_gesamt` auf der
    Tages-/Stundenebene mitzählt (s. `basis_beitraege`). Sie ist bewusst
    **quellen-übergreifend** gestellt: ein Erzeuger kann seinen Zähler als
    HA-Sensor im `sensor_mapping` haben **oder** ihn per MQTT publizieren, ohne
    im Mapping aufzutauchen — der MQTT-/Standalone-Pfad leitet Verfügbarkeit
    seit #317 ausdrücklich aus den gesehenen Topics ab
    (`mqtt_hourly_eintraege`). Wer nur das Mapping befragt, zählt bei einer
    gemischten Installation (Aggregat aus HA, Strings aus MQTT) doppelt.

    Args:
        sensor_mapping: `anlage.sensor_mapping`.
        mqtt_felder_je_investition: `{inv_id: {feld, …}}` der zuletzt per MQTT
            gesehenen Felder — optional, weil der HA-LTS-Pfad keine MQTT-Zähler
            kennt und dort auch keine sehen kann.
    """
    return pv_je_investition_belegt_in_map(
        (sensor_mapping or {}).get("investitionen") or {},
        mqtt_felder_je_investition,
    )


def pv_je_investition_in_sensor_keys(sensor_keys: Iterable[str]) -> bool:
    """Trägt einer der `sensor_key`s einen eigenen PV-Zähler je Erzeuger?

    Die Form, die die beiden Snapshot-Aufrufer brauchen: sie halten die
    MQTT-Keys bereits als flache `inv:<id>:<feld>`-Liste und müssen die
    Alles-oder-nichts-Frage stellen, **bevor** sie den Basis-Beitrag bauen
    (s. `basis_beitraege`).
    """
    suffix = f":{_PV_JE_INVESTITION_FELD}"
    return any(
        sk.startswith("inv:") and sk.endswith(suffix) for sk in sensor_keys
    )


#: Abschnitt 2l: die drei Antworten der Wallbox-Regel (``wallbox_deckung``).
DECKT, BIS_GRENZE, NICHT = "deckt", "bis_grenze", "nicht"


@dataclass(frozen=True)
class WallboxDeckung:
    """Die Antwort der Wallbox-Regel eines Tags: ``art`` ``deckt`` (das E-Auto zählt nicht) · ``bis_grenze`` (das E-Auto zählt
    in der Kategorie nur in ``spannen``, ``feld_bis_grenze.zaehlt_das_eauto``) · ``nicht`` (das E-Auto zählt den ganzen Tag).
    ``auf_keine``: eine Wallbox in Betrieb steht an diesem Tag (ganz oder teilweise) auf «Keine» mit «bleiben» — die Ladeblöcke
    bleiben dann in Stufe 3 (``emob_ladebloecke_speicher``)."""

    art: str
    spannen: tuple = ()
    auf_keine: bool = False

    @property
    def stufe3(self) -> bool:
        """Bilden die Ladeblöcke an diesem Tag Blöcke (Wallbox mit Zähler, ganz oder bis zur Grenze, oder auf «Keine»)?"""
        return self.art != NICHT or self.auf_keine


def basis_beitraege(
    sensor_mapping: dict,
    *,
    ist_verfuegbar: Optional[Callable[[str], bool]] = None,
) -> list[KomponentenBeitrag]:
    """Basis-Zähler aus dem `basis`-Mapping (`BASIS_ZAEHLER_FELDER`).

    Liefert für jeden konfigurierten Basis-Zähler einen `+1`-Beitrag mit
    Target-Key = Feldname (`einspeisung` / `netzbezug` / `pv_gesamt`).

    ⛔ **`pv_gesamt` wird hier NICHT MEHR verdrängt** (#406, 2026-09-04). Bis
    dahin galt alles-oder-nichts (Stufe 1 zu F-7, 2026-08-07): der
    Anlagen-Zählerstand fiel heraus, sobald irgendein Erzeuger einen eigenen
    `pv_erzeugung_kwh`-Zähler **zugeordnet** hatte. Diese Bedingung fragte die
    **Konfiguration**, nicht die **Daten** — und daran brachen zwei Lagen: der
    Wechseltag (Zähler zugeordnet, liefert für die früheren Stunden nichts ⇒
    21 Stunden gemessene PV weg) und der gemischte Fall (ein Erzeuger ohne
    Zähler ⇒ Anlagensumme dauerhaft zu klein).

    **Wer jetzt entscheidet:** `core/berechnungen/pv_tages_praezedenz.py`, und
    zwar **nach** dem Lesen der Deltas, je Tag: liefern alle erwarteten
    Erzeuger den ganzen Tag, gewinnen sie; sonst trägt das Aggregat. Diese
    Funktion liefert nur noch die **Kandidaten** — beide Quellen —, die Wahl
    fällt in den Aggregatoren.

    ⛔ **Was sich dabei NICHT ändert: beide zusammen zählen nie.** Das ist der
    tragende Teil der alten Begründung und er gilt weiter: `komponenten_kwh`
    kennt nur einen flachen Keyspace, `summe_pv_bkw_kwh` summiert **alles** mit
    Präfix `pv_`. Stünde `pv_gesamt` neben `pv_7`, wäre die Anlagensumme neben
    ihrem eigenen Summanden gebucht — die Doppelzähl-Klasse aus #290/#298. Der
    Unterschied zu vorher ist *auflösen statt verdrängen*, nicht *addieren*:
    auf der Tagesebene wird das Aggregat über `resolve_pv_je_modul` in seine
    Bestandteile zerlegt und als `pv_<id>` gebucht, nie als `pv_gesamt` daneben.

    ⚠ **Folge für die Oberfläche:** Die Warnung
    `datenquellen_validierung.finde_aggregat_teilweise_verdraengt` beschrieb
    genau die Lage, die dieser Bau behebt — sie ist mit #406 zurückgenommen.
    `pv_je_investition_belegt` bleibt trotzdem: die Zuordnungs-Fläche und der
    Daten-Checker fragen weiter, **ob** ein Erzeuger einen eigenen Zähler hat.

    Args:
        sensor_mapping: `anlage.sensor_mapping`.
        ist_verfuegbar: optionales Verfügbarkeits-Prädikat `feld -> bool`,
            symmetrisch zu `investition_beitraege`. Default (None) = HA-Sensor-
            Mapping. Der Tagespfad reicht seit N-328b „HA-Sensor **oder**
            MQTT-Zählerstände" durch (`keys.feld_hat_zaehler`) — ohne das blieb
            die Basis einer reinen MQTT-Anlage in *Cockpit → Tag* leer,
            während der Stundenpfad sie längst füllte.
    """
    beitraege: list[KomponentenBeitrag] = []
    basis = (sensor_mapping or {}).get("basis", {}) or {}
    if ist_verfuegbar is None:
        def ist_verfuegbar(feld: str) -> bool:
            return _is_sensor_mapping(basis.get(feld))
    for feld in BASIS_ZAEHLER_FELDER:
        if ist_verfuegbar(feld):
            beitraege.append(KomponentenBeitrag(feld=feld, target_key=feld))
    return beitraege


def wallbox_deckung(
    investitionen: Iterable,
    sensor_mapping: Optional[dict],
    *,
    ist_verfuegbar: Optional[Callable[[Any, str], bool]] = None,
    datum: Optional[date] = None,
) -> "WallboxDeckung":
    """Trägt irgendeine Wallbox der Anlage einen kWh-Ladezähler — den ganzen Tag, bis zur Grenze, oder nicht? (N-196;
    dreiwertig seit Abschnitt 2l)

    Die strukturelle Quellen-Regel der E-Mob-Fläche, hier für den **Zähler**-
    pfad. Sie existierte bis 2026-08-08 nur im Leistungspfad
    (`services/live_sensor_config.py`) und auf der Monatsebene
    (`eauto_wirtschaftlichkeit.get_emob_heimladung_canonical`) — der Zählerpfad
    schützte allein über ``parent_investition_id``.

    Bewusst **strukturell** (gibt es einen Wallbox-Ladezähler?) und nicht
    magnitudenabhängig (wer misst mehr?): bei Streudaten wählt der Vergleich
    die falsche Quelle, das war der Befund von #262.

    Args:
        investitionen: alle Investitionen der Anlage.
        sensor_mapping: ``anlage.sensor_mapping``.
        ist_verfuegbar: ``(inv, feld) -> bool`` für den MQTT-/Standalone-Pfad,
            der seine Verfügbarkeit nicht aus dem Sensor-Mapping zieht.
        datum: der Tag. **N-555 (Konzept Regel 6): nur eine Wallbox in Betrieb
            zählt.** Hier stand bis 25.09.2026 *„Aktivität spielt für die Existenz
            eines Zählers keine Rolle, und ein stillgelegtes Gerät hat keine
            Tageswerte mehr"* — die zweite Hälfte stimmt, die erste nicht: eine
            stillgelegte oder noch nicht angeschaffte Wallbox mit zugeordnetem
            Zähler nahm dem E-Auto seine Tages-Ladung, obwohl sie an diesem Tag
            nichts gemessen hat (Stecker-Laden vor der Wallbox, nach ihrem
            Ausbau). ``None`` ⇒ ohne Zeitbezug wie bisher (Einstufung der Fläche).

        **Abschnitt 2l (K1 «Keine», Tag der Grenze stundengenau):** trägt der Eintrag der Wallbox an diesem Tag Spannen der
        Regel-Null (``feld_bis_grenze.SPANNEN``, Tag ``t``), deckt sie nur die Stunden außerhalb — Antwort ``bis_grenze`` mit den
        Spannen, in denen das E-Auto in der Kategorie zählt (``feld_bis_grenze.zaehlt_das_eauto``). Steht eine Wallbox in Betrieb
        den ganzen Tag in einer Spanne (``ohne_sensor``) oder teilweise, ist ``auf_keine`` gesetzt (Ladeblöcke, Stufe 3 bleibt).
        Mehrere Wallboxen: deckt eine den ganzen Tag, ``deckt``; sonst zählt das E-Auto nur, wo keine Wallbox zählt (Schnitt).
    """
    from backend.services.snapshot.feld_bis_grenze import ohne_sensor, spannen_am_eintrag

    inv_map = ((sensor_mapping or {}).get("investitionen") or {})
    teil: list[tuple] = []
    auf_keine = False
    for inv in investitionen or ():
        if getattr(inv, "typ", None) != "wallbox":
            continue
        if datum is not None and hasattr(inv, "ist_aktiv_an") and not inv.ist_aktiv_an(datum):
            continue
        cfg = ((inv_map.get(str(getattr(inv, "id", ""))) or {}).get("felder") or {}).get("ladung_kwh")
        if ohne_sensor(cfg):
            auf_keine = True
            continue    # K1 «Keine», Abschnitt 2i: Tag ganz nach der Grenze (Zuordnung des Tags) — Wallbox ohne Sensor
        if not (ist_verfuegbar(inv, "ladung_kwh") if ist_verfuegbar is not None else _is_sensor_mapping(cfg)):
            continue
        spannen = spannen_am_eintrag(cfg)
        if not spannen:
            return WallboxDeckung(DECKT)
        teil.append(spannen)
        auf_keine = True
    if teil:
        return WallboxDeckung(BIS_GRENZE, _schnitt(teil), True)
    return WallboxDeckung(NICHT, (), auf_keine)


def _schnitt(teil: list[tuple]) -> tuple:
    """Die Spannen, in denen KEINE der teilweise deckenden Wallboxen zählt (Schnitt der Spannen; meist eine Wallbox)."""
    aus = list(teil[0])
    for weitere in teil[1:]:
        neu = []
        for g1, e1 in aus:
            for g2, e2 in weitere:
                enden = [x for x in (e1, e2) if x is not None]
                g, e = max(g1, g2), (min(enden) if enden else None)
                if e is None or g < e:
                    neu.append((g, e))
        aus = neu
    return tuple(aus)


def wallbox_deckt_ladung_ab(
    investitionen: Iterable,
    sensor_mapping: Optional[dict],
    *,
    ist_verfuegbar: Optional[Callable[[Any, str], bool]] = None,
    datum: Optional[date] = None,
) -> bool:
    """Deckt eine Wallbox die Ladung den ganzen Tag ab? (``wallbox_deckung`` = ``deckt``) — für die Auswahl der Beiträge:
    bei ``bis_grenze`` steht das E-Auto in der Auswahl, gelesen nur in seinen Spannen (``fenster_des_beitrags``)."""
    return wallbox_deckung(investitionen, sensor_mapping, ist_verfuegbar=ist_verfuegbar, datum=datum).art == DECKT


def fenster_des_beitrags(inv, beitrag, deckung: "WallboxDeckung") -> tuple:
    """Abschnitt 2l: die Spannen, in denen ein Heimlade-Beitrag eines E-Autos in der E-Mob-Kategorie zählt — nur bei
    ``bis_grenze`` und nur auf dem Schlüssel ``eauto_<id>`` (V2H gehört nicht der Wallbox-Regel); sonst ``()`` (zählt immer)."""
    if deckung.art != BIS_GRENZE or getattr(inv, "typ", None) != "e-auto":
        return ()
    return deckung.spannen if str(beitrag.target_key).startswith("eauto_") else ()


def eauto_heimlade_felder_nach_quelle(
    hat_quelle: Callable[[str], bool],
) -> tuple[str, ...]:
    """Die Felder, die am Tag/in der Stunde die Heimladung EINES E-Autos tragen.

    Die eine Reihenfolge (N-555, Konzept Regel 6; Fable-Runde 6, C3), gewählt
    nach der **Quelle** eines Felds, nie nach seinen Tagesdaten:

    1. „Heim: Netz" hat eine Quelle ⇒ „Heim: PV" + „Heim: Netz" (die PV-Zeile nur,
       wenn sie selbst eine hat) — dieselbe Lesart wie der Monat
       (`get_emob_pv_netz_kwh`: ein Netz-Wert gewinnt vor `Total − PV`).
    2. Sonst der alte Gesamtwert ``ladung_kwh`` (er lebt: Zuordnungs-Assistent bis
       04.04.2026, MQTT-Topic, „Aus HA laden").
    3. Sonst „Heim: PV" allein (Netz 0, wie im Monat).
    4. Sonst der **Fahrverbrauch** ``verbrauch_kwh`` — die erlaubte Schätzung ohne
       jede Heimlade-Quelle; er fällt in der Stunde an, in der sein Zähler steigt.

    Neben einer Wallbox mit Zähler in Betrieb ruft der Aufrufer diese Funktion
    gar nicht (``wallbox_deckt_ladung``): dort zählt die Wallbox, und keines dieser
    Felder zusätzlich — auch nicht in der Stunde.
    """
    if hat_quelle("ladung_netz_kwh"):
        return tuple(f for f in ("ladung_pv_kwh", "ladung_netz_kwh") if hat_quelle(f))
    if hat_quelle("ladung_kwh"):
        return ("ladung_kwh",)
    if hat_quelle("ladung_pv_kwh"):
        return ("ladung_pv_kwh",)
    if hat_quelle("verbrauch_kwh"):
        return ("verbrauch_kwh",)
    return ()


def investition_beitraege(
    inv,
    sensor_mapping_for_inv: dict,
    *,
    ist_verfuegbar: Optional[Callable[[str], bool]] = None,
    wallbox_deckt_ladung: bool = False,
    kandidaten: Optional[Iterable[str]] = None,
    auswahl_verfuegbar: Optional[Callable[[str], bool]] = None,
) -> list[KomponentenBeitrag]:
    """Per-Typ-Beiträge einer Investition zur `komponenten_kwh`.

    Quelle der Wahrheit ist die Snapshot-Variante
    (`services.snapshot.aggregator.get_komponenten_tageskwh:444-516`).
    Diese Funktion ist die einzige Stelle, wo die Per-Typ-Auswahl lebt.

    Args:
        inv: Investitions-Objekt mit Attributen `id`, `typ`, `parameter`,
            `parent_investition_id` (für E-Auto: Skip wenn parent vorhanden).
        sensor_mapping_for_inv: `{"felder": {feld: {strategie, sensor_id, ...}}}`
            Dict aus `sensor_mapping["investitionen"][str(inv.id)]`.
        ist_verfuegbar: optionales Verfügbarkeits-Prädikat `feld -> bool`. Default
            (None) = HA-Sensor-Mapping (`_is_sensor_mapping`). Der MQTT-/Standalone-
            Pfad (#317) reicht „MQTT-Key vorhanden" durch, damit Whitelist +
            Either-Or + parent-Skip quellen-agnostisch über DIESELBE Funktion
            laufen statt über rohe `_categorize_counter`-Aufrufe.
        kandidaten: alle Feldnamen, die dieses Gerät tragen **kann** — inklusive
            der Innengerät-Kopien mit `-<id>`-Suffix
            (`snapshot/keys.zaehler_feld_kandidaten`). Nur K3 Regel 4 (R-1)
            braucht sie: ein Betriebsart-Zähler kann je Innengerät sitzen, und
            dann gibt es sein Gerätefeld gar nicht. Default (None) = die
            Schlüssel des Mapping-Dicts — bitgleich zu vor dem 15.09.2026, weil
            die übrigen Zweige nur exakte Feldnamen kennen.
        auswahl_verfuegbar: N-555 — die Verfügbarkeit, nach der die Heimlade-Felder
            eines E-Autos **gewählt** werden (HA-Sensor **oder** MQTT, also
            `feld_hat_zaehler`). Der Stundenpfad sammelt HA- und MQTT-Einträge in
            zwei Durchgängen, jeder mit seiner eigenen ``ist_verfuegbar``; ohne
            gemeinsame Wahl nähme der HA-Durchgang „Heim: PV/Netz" und der
            MQTT-Durchgang daneben den Fahrverbrauch. Default: ``ist_verfuegbar``.

    Returns:
        Liste der Beiträge. Leer wenn keinem der zulässigen Felder ein
        Sensor/MQTT-Key zugeordnet ist (oder wenn E-Auto-Skip greift).
    """
    typ = getattr(inv, "typ", None)
    prefix = _TYP_KEY_PREFIX.get(typ)
    if prefix is None:
        return []

    felder = (sensor_mapping_for_inv or {}).get("felder", {}) or {}
    if ist_verfuegbar is None:
        def ist_verfuegbar(feld: str) -> bool:
            return _is_sensor_mapping(felder.get(feld))
    inv_id_str = str(getattr(inv, "id", ""))
    target_key = f"{prefix}{inv_id_str}"

    def _add(feld: str, vorzeichen: int = +1, fallback_gruppe: Optional[str] = None,
             ziel: Optional[str] = None):
        if ist_verfuegbar(feld):
            beitraege.append(
                KomponentenBeitrag(
                    feld=feld,
                    target_key=ziel or target_key,
                    vorzeichen=vorzeichen,
                    fallback_gruppe=fallback_gruppe,
                )
            )

    beitraege: list[KomponentenBeitrag] = []

    if typ in ("pv-module", "balkonkraftwerk"):
        # Ein Balkonkraftwerk trägt GENAU EINEN Ziel-Key: `bkw_{id}`, Erzeugung.
        # Paket D gab ihm kurzzeitig einen zweiten (`batterie_{id}`) für die
        # BKW-eigenen Speicher-Felder — zurückgenommen mit dem Kanon-Entscheid am
        # selben Tag: ein BKW-Akku wird als eigene Speicher-Investition mit
        # Parent Balkonkraftwerk erfasst und läuft damit durch den `speicher`-Zweig
        # unten, mitsamt Live-Leistung, SoC und Energiefluss-Knoten.
        # Warum die Speicher-Hälfte NIE auf `bkw_{id}` durfte, bleibt wissenswert:
        # dieser Präfix steht in PV_KOMPONENTEN_PREFIXE und wird als *Erzeugung*
        # summiert (`summe_pv_bkw_kwh`, nur-positiv) — eine Entladung landete dort
        # als PV-Erzeugung, eine Ladung hätte die BKW-Erzeugung still gekürzt,
        # exakt die Klasse des BKW-Bugs vom 2026-05-19 (Rainer-PN).
        _add("pv_erzeugung_kwh")

    elif typ == "speicher":
        # ladung_netz_kwh ist semantisch Teilmenge von ladung_kwh — NICHT
        # zusätzlich aufaddieren (sonst Doppelzählung für Arbitrage-Anwender).
        # Vorzeichen-Konvention der batterie_*-Komponente: ENTLADUNG positiv
        # (Quelle), LADUNG negativ (Senke) — identisch zur batterie_kw-Spalte
        # (SoT: core.berechnungen.batterie_kw_spalte). So sind komponenten_kwh
        # (Boundary) und der Live-/komponenten-JSON-Pfad (−serie_sum) vorzeichen-
        # gleich; beide Achse-2-/TZ-Invarianten bleiben konsistent.
        _add("ladung_kwh", vorzeichen=-1)
        _add("entladung_kwh", vorzeichen=+1)

    elif typ == "waermepumpe":
        # Nur elektrischer Verbrauch. heizenergie_kwh/warmwasser_kwh sind
        # *thermische* Werte (~ Strom × COP) und gehören nicht in die
        # Bilanz. wp_starts_anzahl/wp_betriebsstunden sind reine Counter
        # (eigener Pfad in `get_daily_counter_deltas_by_inv`).
        #
        # ⭐ **K3 — ein Erfassungsweg, den es nicht gibt, entwertet keinen, den
        # es gibt** (SOLL Wärme/Klima §3.2, Befunde W-1 + W-1b).
        #
        # Bis 2026-08-26 entschied allein das Kennzeichen
        # `getrennte_strommessung`: war es gesetzt, wurde `stromverbrauch_kwh`
        # **nie** gelesen. Zwei Folgen, und die zweite ist die teurere:
        #
        #   * Nur der Gesamtzähler zugeordnet ⇒ die Investition trug **gar
        #     nichts** bei, der Block *Wärme/Klima* verschwand. Gemeldet von
        #     OB73-gif (#263), von ihm selbst aufgelöst, indem er das
        #     Kennzeichen wieder ausschaltete.
        #   * Gesamt **+ nur Heizen** zugeordnet ⇒ nur Heizen zählte. Der
        #     Warmwasser-Anteil fehlte **still** — in der WP-Zahl, in den
        #     Kosten, im Anteil am Haushalt. Kein Melder; getroffen ist der
        #     normale Einrichtungsweg (erst Heizen zuordnen, dann Warmwasser).
        #
        # **Die Regel entscheidet jetzt am Zähler, nicht am Kennzeichen:**
        #
        #   1. Ein zugeordneter **Gesamtzähler ist die Menge** (K1: *„Die
        #      Gesamtmenge ist immer die Wahrheit."*). Die feinen Achsen sind
        #      die Aufteilung darunter und laufen deshalb NICHT zusätzlich in
        #      denselben Ziel-Key — das wäre die Doppelzählung.
        #   2. Sonst trägt, was gemessen ist — eine (auch unvollständige)
        #      Aufteilung ohne Gesamtzähler ist die einzige Messung, die es
        #      gibt. Sie zu verwerfen hieße den Block verschwinden zu lassen,
        #      und das ist genau der Befund, der hier repariert wurde.
        #
        # ⛔ **Hier stand bis zum 14.09.2026 eine erste Stufe davor: „Die feine
        # Aufteilung ist vollständig ⇒ sie IST die Gesamtmenge, der
        # Gesamtzähler wird verworfen."** Sie ist mit WK-16d entfallen, weil sie
        # eine Messung verwarf: Was der Gesamtzähler **mehr** misst als die
        # beiden Achsen (Standby, Steuerung, Umwälzpumpen), fiel damit aus Tag,
        # Monat, Kosten und CO₂ heraus. Doppelzählung entsteht beim **Addieren**,
        # nicht beim **Ersetzen** — und ersetzt wird hier, genau wie vorher.
        #
        # ⚠ **Die Aufteilung geht nicht verloren, sie steht nur woanders:**
        # `aggregator.get_tagesdetail_kwh` trägt `strom_heizen_kwh`/
        # `strom_warmwasser_kwh` als eigene Ausgabe-Keys. „Aufteilung daneben,
        # nie an ihrer Stelle" (K1) heißt Detail-Pfad, nicht Bilanz-Pfad.
        # ⭐ **Die Stufenregel steht seit dem 13.09.2026 in `field_definitions`**
        # ({@link wp_strom_stufe}) und nicht mehr hier: Der Monatspfad
        # (`get_wp_strom_kwh`) stellt dieselbe Frage, und zwei Fassungen
        # nebeneinander wären die F-56-Klasse. Was hier bleibt, sind die
        # **Eingänge** dieser Ebene — der Tag fragt „ist ein Zähler zugeordnet?",
        # der Monat „steht ein Wert in der Zeile?".
        #
        # ⚠ **Deshalb bleiben `gesamt_kwh`/`feine_summe_kwh` hier leer.** Auf
        # der Zuordnungs-Ebene gibt es keine Werte, also auch keinen
        # Widerspruch „Gesamtzähler kleiner als die Summe" zu prüfen — den
        # meldet der Daten-Checker an der Monatszeile, wo die Zahlen stehen.
        #
        # ⭐ **K3 Regel 4 seit dem 15.09.2026 (R-1, N-486):** Ist weder ein
        # Gesamtzähler noch eine feine Achse zugeordnet, tragen die **gemessenen
        # Betriebsart-Zähler**. Sie sind sonst eine Teilmenge von
        # `stromverbrauch_kwh` und dürfen deshalb keinen eigenen Beitrag leisten
        # (`_SNAPSHOT_OHNE_KOMPONENTEN_BEITRAG`) — in dieser Lage gibt es die
        # Menge, deren Teilmenge sie wären, aber gar nicht. Ohne diesen Zweig
        # trug ein Gerät mit nur Betriebsart-Zählern **nichts** bei: kein
        # `waermepumpe_<id>` in der Tagesbilanz, kein Tageswert, keine Kennzahl.
        params = getattr(inv, "parameter", None) or {}
        if not isinstance(params, dict):
            params = {}
        fein_belegt = [f for f in feine_strom_achsen(params) if ist_verfuegbar(f)]
        betriebsart_belegt = betriebsart_strom_felder_belegt(
            kandidaten if kandidaten is not None else felder.keys(), ist_verfuegbar,
        )
        _stufe = wp_strom_stufe(
            hat_gesamtzaehler=ist_verfuegbar("stromverbrauch_kwh"),
            hat_feine_achsen=bool(fein_belegt),
            hat_betriebsart_zaehler=bool(betriebsart_belegt),
        )
        if _stufe == "gesamt":
            _add("stromverbrauch_kwh")
        elif _stufe == "betriebsart":
            for feld in betriebsart_belegt:
                _add(feld)
        else:
            for feld in fein_belegt:
                _add(feld)
            # ⭐ **W-16 am Tag (R-1-Folge, 15.09.2026).** Die **gemessenen**
            # funktionsfremden Teilmengen (Kühlen · Lüften · Entfeuchten) stehen
            # NEBEN den beiden Achsen, nicht darin — genau das rechnet
            # `wp_feine_summe_kwh` an der Monatszeile seit W-16. Der Tag ließ sie
            # weg und lieferte damit eine **kleinere** Menge als der Monat für
            # denselben Bestand (gemessen r28/Anlage 2, 15.07.2026: `0,921`
            # statt `5,398` kWh — 4,5 kWh gemessener Kühlstrom fielen aus
            # Tagesbilanz, Kosten und CO₂; der Prüfstand-Seed schreibt in
            # `komponenten_kwh` schon die 5,399).
            #
            # ⛔ **Heizen gehört NICHT dazu.** `betriebsart_strom_heizen_kwh`
            # steht IN `strom_heizen_kwh`; beide zu addieren wäre die
            # Doppelzählung von W-16b. Welche drei Betriebsarten gemeint sind,
            # sagt `MODI_OHNE_BEWERTETE_NUTZENERGIE` — eine Aufzählung hier wäre
            # die zweite Stelle.
            for feld in betriebsart_strom_felder_belegt(
                kandidaten if kandidaten is not None else felder.keys(),
                ist_verfuegbar,
                modi=MODI_OHNE_BEWERTETE_NUTZENERGIE,
            ):
                _add(feld)

    elif typ == "wallbox":
        # ladung_pv_kwh / ladung_netz_kwh sind Teilmengen von ladung_kwh —
        # NICHT zusätzlich addieren (sonst Doppelzählung wie bei Gernots
        # Wallbox: 14 + 9,24 = 23,24 statt korrekt 14).
        _add("ladung_kwh")

    elif typ == "e-auto":
        # ⭐ #110 V2H-Tageswert (Konzept §2, B3): die Rückspeisung ins Haus auf einen EIGENEN Ziel-Schlüssel
        # `v2h_<id>` (Vorzeichen +1, Quelle) — `eauto_<id>` trägt weiter nur die Heimladung. Sie steht VOR dem
        # Parent-Skip und vor der Wallbox-Regel: beide Regeln betreffen die LADUNG; die Wallbox hat kein
        # V2H-Feld, das Auto ist der einzige Träger. Nur, wo die Registry die Größe am Gerät kennt
        # (`bedingung: v2h_faehig`, über `groesse_gibt_es_am_geraet`) — dieselbe Bedingung, unter der die
        # Zuordnungs-Fläche das Feld anbietet und der Monatsabschluss es abfragt.
        if groesse_gibt_es_am_geraet(typ, "v2h_entladung_kwh", getattr(inv, "parameter", None)):
            _add("v2h_entladung_kwh", ziel=f"{V2H_KOMPONENTEN_PREFIX}{inv_id_str}")
        # Wenn parent_investition_id gesetzt ist, misst die Wallbox bereits
        # die Ladung — wir überspringen das E-Auto, damit nicht doppelt
        # gezählt wird (spiegelt Live-Pfad).
        if getattr(inv, "parent_investition_id", None) is not None:
            return beitraege
        # N-196: dieselbe STRUKTURELLE Regel wie im Leistungspfad
        # (`live_sensor_config.py`, F-14/#356) — trägt eine Wallbox die
        # Ladeenergie, ist sie die Quelle, auch ohne gesetzten Parent.
        #
        # Der Zählerpfad kannte bis 2026-08-08 nur die Parent-Bedingung eine
        # Zeile höher. Ein E-Auto mit eigenem kWh-Zähler **ohne** Parent lief
        # deshalb an ihr vorbei und schrieb denselben Ladevorgang ein zweites
        # Mal in `komponenten_kwh` — genau die Masche, durch die F-14 im
        # Leistungspfad fiel (29,32 statt 12,00 kWh an einem Tag).
        #
        # ⚠ **Ohne heute messbaren Schaden, und das steht hier bewusst:** an
        # der einzigen vermessenen Anlage hat das E-Auto gar keinen kWh-Zähler
        # gemappt, die Doppelzählung lief dort über `leistung_w`. Das ist ein
        # Argument für Symmetrie, nicht gegen sie — eine Regel, die nur einer
        # von zwei Pfaden kennt, ist die nächste Drift-Quelle.
        if wallbox_deckt_ladung:
            return beitraege
        # ⭐ N-555 (Konzept Regel 6): die Heimladung DIESES Autos aus seinen
        # Heimlade-Feldern, sein Fahrverbrauch nur, wenn keines davon eine Quelle
        # hat. Gewählt wird nach der QUELLE (`ist_verfuegbar` = `feld_hat_zaehler`),
        # nicht nach den Tagesdaten — Tag, Stunde und Monat fragen dasselbe.
        #
        # ⛔ Hier stand bis 25.09.2026 eine Either-Or-Gruppe `ladung_kwh` →
        # `verbrauch_kwh`, aufgelöst nach „hat der Sensor heute Daten". Zwei
        # Folgen: „Heim: PV"/„Heim: Netz" gingen am Tag gar nicht in die Ladung
        # des Autos ein (nur in die PV/Netz-Keys), und ein stummer Ladezähler
        # ließ den Fahrverbrauch einspringen, obwohl die Ladung gemessen wird.
        for feld in eauto_heimlade_felder_nach_quelle(auswahl_verfuegbar or ist_verfuegbar):
            _add(feld)

    elif typ == "sonstiges":
        # Pro Investition genau ein Komponenten-Wert, immer mit positivem
        # Vorzeichen — auch bei Verbraucher-Kategorie. Die Seite leitet das
        # Frontend aus `inv.parameter.kategorie` ab. Wahl primary/secondary
        # spiegelt Snapshot-Variante.
        # ⚑ **N-259 (Melder rapahl, 16.08.2026): der Verbrauchs-Feldname war
        # falsch.** Hier stand `verbrauch_kwh` — ein Name, den die Feld-Registry
        # für diesen Typ **nicht kennt**. Ein *Sonstiges*-Verbraucher heißt dort
        # `verbrauch_sonstig_kwh`, und genau diesen Key legt die
        # Zuordnungsfläche ins `sensor_mapping`. `_add("verbrauch_kwh")` prüfte
        # also auf ein Feld, das nie belegt ist ⇒ **kein Beitrag, kein
        # `sonstige_<id>` in `komponenten_kwh`, kein Stunden- und kein
        # Tageswert.** Der Monat kam trotzdem an (`get_sonstiges_verbrauch_kwh`
        # liest beide Namen) — deshalb sah es nach „Tageswert fehlt" statt nach
        # „Feld wird nirgends gefunden" aus.
        # Der Sonstiges-**Erzeuger** war nie betroffen: `erzeugung_kwh` heißt in
        # beiden Welten gleich.
        # Der Legacy-Name bleibt als zweiter Kandidat derselben Either-Or-Gruppe
        # stehen (Altbestand im Mapping), er kann nicht zusätzlich zählen.
        params = getattr(inv, "parameter", None)
        kategorie = (
            params.get("kategorie", SONSTIGES_KATEGORIE_UNGEPFLEGT)
            if isinstance(params, dict)
            else SONSTIGES_KATEGORIE_UNGEPFLEGT
        )
        reihenfolge = sonstiges_feld_reihenfolge(kategorie)
        gruppe = f"sonstiges_either_or_{inv_id_str}"
        for feld in reihenfolge:
            _add(feld, fallback_gruppe=gruppe)

    return beitraege


# ── Was die Zuordnung für EINEN Tag verspricht (N-57) ───────────────────────


def erwartete_komponenten_keys(
    sensor_mapping: dict,
    investitionen_by_id: dict,
    tag: date,
    *,
    grenzen: Optional[dict] = None,
    leer: frozenset = frozenset(),
) -> dict[str, Any]:
    """`{target_key: Investition | None}` — was die Zuordnung für **diesen Tag**
    verspricht. Basis-Zähler (Einspeisung/Netzbezug) tragen `None`.

    ``grenzen`` (K1, Abschnitt 2h; ``feld_bis_grenze.grenzen``): die Zuordnung des Tags — ein Feld auf «Keine» mit
    «bleiben» verspricht bis zu seiner Grenze, wie die Auswahl des Tagesweges. Ohne: wie vorher. ``leer`` (Nachtrag N10,
    ``kanal/bilanz_adapter.geloeschte_eauto_felder``): die am Tag leeren Felder stehen wie «Keine» — vor dem Beginn ihrer
    Quelle verspricht das Gerät, was der Tagesweg dann zählt (die Wallbox nichts, das E-Auto seine Ladung).

    **Tagesabhängig, und das ist der Punkt:** `energie_profil.aggregator.
    aggregate_day` lädt seine Investitionen mit `aktiv_am_tag(datum)`. Eine
    Komponente, die an diesem Tag noch nicht angeschafft, bereits stillgelegt
    oder auf `aktiv=False` gesetzt war, bekommt vom Lauf nichts geschrieben —
    also darf ihr Key für diesen Tag auch nichts versprechen. Wer die Menge
    einmal für ein ganzes Fenster baut, meldet für solche Tage eine Lücke und
    bietet eine Reparatur an, die der Lauf nicht einlösen kann (N-57,
    dietmar1968, Forum simon42 #89667/83).

    Der Filter ist `Investition.ist_aktiv_an(tag)` — die In-Memory-Zwillings-
    Definition von `utils.investition_filter.aktiv_am_tag` (dort im Docstring
    als identisch festgehalten), weil die Investitionen hier bereits geladen
    sind und keine zweite Query brauchen.

    Zwei Konsumenten, damit Versprechen und Rückmeldung dieselbe Menge
    benutzen: der Daten-Checker (`daten_checker.datenquelle.tage.
    _check_leere_tage_trotz_zaehler`) und die Tages-Reparatur
    (`repair_orchestrator._execute_reaggregate_day`, N-58).
    """
    from backend.services.snapshot.feld_bis_grenze import mapping_am_tag, ohne_geloeschte

    sensor_mapping = ohne_geloeschte(mapping_am_tag(sensor_mapping, grenzen, tag), leer)
    erwartet: dict[str, Any] = {
        b.target_key: None for b in basis_beitraege(sensor_mapping)
    }
    # N-555: dieselbe Wallbox-Regel wie der Lauf — sonst verspräche die Menge
    # eine E-Auto-Ladung, die der Tag neben einer Wallbox nie schreibt.
    from backend.services.snapshot.feld_bis_grenze import slots_der_spannen

    deckung = wallbox_deckung(investitionen_by_id.values(), sensor_mapping, datum=tag)
    _wb_deckt = deckung.art == DECKT
    investitionen = (sensor_mapping or {}).get("investitionen") or {}
    for inv_id_str, inv_data in investitionen.items():
        if not isinstance(inv_data, dict):
            continue
        inv = investitionen_by_id.get(str(inv_id_str))
        if inv is None:
            continue
        if not inv.ist_aktiv_an(tag):
            continue
        for b in investition_beitraege(inv, inv_data, wallbox_deckt_ladung=_wb_deckt):
            fenster = fenster_des_beitrags(inv, b, deckung)
            if fenster and not slots_der_spannen(fenster, tag):
                continue    # Abschnitt 2l: am Tag der Grenze trägt das E-Auto in der Tageszeile keinen Slot (Grenze 00:00)
            erwartet[b.target_key] = inv
    return erwartet


#: Anwender-Name des Anlagen-Zählers `basis:pv_gesamt` — derselbe wie in der
#: Zuordnungs-Fläche („PV gesamt"). Bis F-75 fiel er auf den Präfix zurück und
#: hieß in der Reparatur-Rückmeldung „pv".
PV_AGGREGAT_LABEL: str = "PV gesamt"


def geschriebener_wert_fuer(key: str, geschrieben: dict) -> Optional[float]:
    """Der geschriebene kWh-Wert zu einem **versprochenen** Key — oder ``None``.

    Gegenstück zu `erwartete_komponenten_keys`: dort steht, was die Zuordnung
    verspricht, hier, was der Lauf davon eingelöst hat. Wer beides selbst
    vergleicht, läuft in **F-75** (Frank85, T89667 #340): das Versprechen für
    den Anlagen-Zähler heißt ``pv_gesamt``, der Tagespfad löst ihn aber seit
    #406 in die Erzeuger auf — ``loese_pv_tageswerte_auf`` sagt es wörtlich,
    *„``pv_gesamt`` verlässt die Funktion in keinem Fall"* — und schreibt
    ``pv_<id>``/``bkw_<id>``. Ein wörtlicher Abgleich fand das Versprechen nie
    erfüllt und meldete „ohne Wert blieb: pv" für **jede** Anlage mit
    zugeordnetem Gesamtzähler, obwohl der Wert dastand (im Cockpit sichtbar).

    Erfüllt ist ``pv_gesamt``, sobald irgendein Erzeuger-Key einen Zahlenwert
    trägt; der Wert ist deren Summe — dieselbe Bildung wie ``pv_kwh_neu`` in
    der Reparatur-Antwort (`summe_pv_bkw_kwh`), damit eine Antwort nicht zwei
    PV-Zahlen nennt. Eine gemessene ``0.0`` ist ein geschriebener Wert
    ([[feedback_legacy_felder]]: ``is not None`` statt Wahrheitswert).
    """
    from backend.core.berechnungen.energie import (
        PV_KOMPONENTEN_PREFIXE, summe_pv_bkw_kwh,
    )

    def _zahl(v: Any) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    if key == PV_AGGREGAT_BASIS_FELD:
        if not any(
            str(k).startswith(PV_KOMPONENTEN_PREFIXE) and _zahl(v)
            for k, v in (geschrieben or {}).items()
        ):
            return None
        return float(summe_pv_bkw_kwh(geschrieben))
    wert = (geschrieben or {}).get(key)
    return float(wert) if _zahl(wert) else None


def komponenten_key_label(key: str, inv: Any = None) -> str:
    """Anwender-Name eines Komponenten-Keys (`pv_7` → „Dach Süd").

    Geteilt von Daten-Checker-Meldung und Reparatur-Rückmeldung — ein Anwender
    darf dieselbe Komponente nicht in zwei Sichten verschieden heißen sehen.
    Ohne Bezeichnung bleibt der Präfix (`waermepumpe_7` → „waermepumpe").
    """
    if key in ("einspeisung", "netzbezug"):
        return key.capitalize()
    if key == PV_AGGREGAT_BASIS_FELD:
        return PV_AGGREGAT_LABEL
    bezeichnung = getattr(inv, "bezeichnung", None) if inv is not None else None
    if bezeichnung:
        # #110: `v2h_<id>` und `eauto_<id>` gehören demselben Auto — die Meldung muss sagen, welcher Wert fehlt.
        return f"{bezeichnung} (V2H)" if key.startswith(V2H_KOMPONENTEN_PREFIX) else bezeichnung
    praefix, _, _rest = key.rpartition("_")
    return praefix or key


# ── Hourly-Normalisierung (Phase C v3.35.0, Issue #298) ─────────────────────
#
# Pattern-Klasse: Aggregator-Drift bei parallelen Pfaden ([[feedback_aggregator_symmetrie]],
# Audit-§6.2). Vor v3.35.0 sammelten die beiden Hourly-Aggregatoren
# (`snapshot.aggregator.get_hourly_kwh_by_category` +
# `snapshot.lts_aggregator.get_hourly_kwh_by_category_lts`) ihre Counter-
# Einträge, indem sie `keys._categorize_counter` ROH pro gemapptem Feld
# aufriefen. Das umging die Either-Or- + parent-Skip-Whitelist, die der Daily-
# Pfad seit v3.33.0 über `investition_beitraege` zentral hat — Folge: ein
# E-Auto mit BEIDEN Gesamt-Zählern (`verbrauch_kwh` UND `ladung_kwh`, evcc-
# Muster, #262 junky84) wurde in der Stunden-Bilanz doppelt gezählt
# (`_categorize_counter` mappt beide auf `verbrauch_eauto`), während der Daily-
# Pfad nur einen nahm.
#
# Variante 2 (PLAN §3 C.1): NICHT `_categorize_counter` patchen (sechster
# Schutz), sondern die Feld-Auswahl strukturell durch DIESELBE Normalisierung
# wie der Daily-Pfad routen — `investition_beitraege`/`basis_beitraege` sind
# damit die einzige Whitelist+Either-Or+parent-Skip-Quelle für Daily UND
# Hourly. `_categorize_counter` ist hier auf seine reine Aufgabe reduziert:
# Feld → Energiefluss-Kategorie (kein Whitelist-Gatekeeper mehr).


@dataclass(frozen=True)
class HourlyEintrag:
    """Ein normalisierter Counter-Eintrag für die Hourly-Aggregation.

    - `feld`: das Mapping-Feld (z. B. `ladung_kwh`) — zum Auflösen der
      `sensor_id`/`entity_id` aus dem jeweiligen Mapping-Dict.
    - `kategorie`: Energiefluss-Kategorie (`_categorize_counter`-Rückgabe,
      z. B. `verbrauch_eauto`, `ladung_batterie`).
    - `fallback_gruppe`: optionale Either-Or-Markierung (identisch zur
      `KomponentenBeitrag.fallback_gruppe` des Daily-Pfads). Der Aggregator
      nimmt pro Gruppe nur den ersten Eintrag mit Tages-Sensordaten — exakt
      wie `get_komponenten_tageskwh{,_lts}`.
    """

    feld: str
    kategorie: str
    fallback_gruppe: Optional[str] = None


def basis_hourly_eintraege(sensor_mapping: dict) -> list[HourlyEintrag]:
    """Hourly-Einträge der Basis-Zähler (Einspeisung/Netzbezug/PV gesamt).

    Spiegelt `basis_beitraege` auf die Energiefluss-Kategorie-Ebene. ⛔ Seit
    #406 gibt es hier **keine** Verdrängung mehr durchzureichen: `pv_gesamt`
    ist immer Kandidat, die Wahl zwischen Aggregat und Einzelzählern fällt im
    Aggregator über `core/berechnungen/pv_tages_praezedenz.py`.
    """
    out: list[HourlyEintrag] = []
    for b in basis_beitraege(sensor_mapping):
        kat = _categorize_counter(b.feld, None, None)
        if kat:
            out.append(HourlyEintrag(feld=b.feld, kategorie=kat,
                                     fallback_gruppe=b.fallback_gruppe))
    return out


def investition_hourly_eintraege(
    inv,
    sensor_mapping_for_inv: dict,
    *,
    ist_verfuegbar: Optional[Callable[[str], bool]] = None,
    kandidaten: Optional[Iterable[str]] = None,
    wallbox_deckt_ladung: bool = False,
    auswahl_verfuegbar: Optional[Callable[[str], bool]] = None,
) -> list[HourlyEintrag]:
    """Hourly-Einträge einer Investition — Whitelist + Either-Or + parent-Skip
    aus `investition_beitraege` (Daily-SoT), gemappt auf die Energiefluss-
    Kategorie via `_categorize_counter`.

    Dadurch konsumieren Daily- und Hourly-Pfad dieselbe einzige Auflösungs-
    Quelle (Issue #298 / Audit-§6.2). Felder, deren Kategorie `None` ist,
    werden weggelassen (defensiv; `investition_beitraege` emittiert ohnehin nur
    Felder mit gültiger Kategorie).

    `ist_verfuegbar` wird an `investition_beitraege` durchgereicht — der MQTT-/
    Standalone-Pfad (#317) nutzt das, um dieselbe Normalisierung quellen-agnostisch
    zu fahren.

    `wallbox_deckt_ladung` (N-555, Konzept Regel 6): dieselbe Wallbox-Regel wie am
    Tag. Bis 25.09.2026 fehlte sie in der Stunde — neben einer Wallbox mit Zähler
    zählte das Feld „Verbrauch" des E-Autos in jeder Stunde zusätzlich als Ladung
    (N-196 kannte nur den Tag), und Σ Stunden ≠ Tag.
    """
    typ = getattr(inv, "typ", None)
    parameter = getattr(inv, "parameter", None)
    out: list[HourlyEintrag] = []
    for b in investition_beitraege(
        inv, sensor_mapping_for_inv,
        ist_verfuegbar=ist_verfuegbar, kandidaten=kandidaten,
        wallbox_deckt_ladung=wallbox_deckt_ladung,
        auswahl_verfuegbar=auswahl_verfuegbar,
    ):
        kat = _categorize_counter(b.feld, typ, parameter)
        if kat:
            out.append(HourlyEintrag(feld=b.feld, kategorie=kat,
                                     fallback_gruppe=b.fallback_gruppe))
    return out


def mqtt_hourly_eintraege(
    mqtt_sensor_keys: Iterable[str],
    investitionen_by_id: dict,
    investitionen_map: dict,
    *,
    wallbox_deckt_ladung: bool = False,
    auswahl_je_inv: Optional[Callable[[str], Callable[[str], bool]]] = None,
) -> list[tuple[str, str, Optional[str]]]:
    """MQTT-/Standalone-Counter normalisiert wie der HA-gemappte Pfad (#317).

    Geteilte Quelle für die beiden Snapshot-Hourly-Konsumenten
    (`snapshot.aggregator.get_hourly_kwh_by_category` +
    `snapshot.reaggregator.get_reaggregate_preview`). Vor #317 hängten beide
    MQTT-Zweige ihre Einträge mit `fallback_gruppe=None` an — ein E-Auto, das
    via MQTT BEIDE Gesamt-Zähler publiziert (`ladung_kwh` UND `verbrauch_kwh`,
    evcc-Bridge), wurde so in der Stunden-Bilanz doppelt gezählt (gleiche
    #298-Klasse, nur auf dem MQTT-Pfad). Inv-Keys laufen jetzt durch
    `investition_hourly_eintraege` mit „MQTT-Key vorhanden" als Verfügbarkeits-
    Quelle → Whitelist + Either-Or + parent-Skip greifen identisch zum HA-Pfad.

    Basis-Keys haben keinen Either-Or-Partner und werden direkt kategorisiert
    (`fallback_gruppe=None`). ⛔ **`basis:pv_gesamt` fällt hier seit #406 nicht
    mehr heraus**: Bis 2026-09-04 verdrängte ein zugeordneter Erzeuger-Zähler
    das Aggregat (Stufe 1 zu F-7) — eine **Konfigurations**frage an Daten, die
    sie nicht beantworten kann. Die Wahl fällt jetzt im Aggregator, nach dem
    Lesen der Deltas, je Tag: `core/berechnungen/pv_tages_praezedenz.py`.

    ⚠ Sie ist auch weiterhin **keine** Either-Or-Gruppe: `resolve_either_or_eintraege`
    ist 1-aus-n und würde bei zwei Modulen plus Aggregat eines der beiden
    Module verlieren. Die Präzedenz ist n-gegen-1 und kennt beide Seiten.

    Args:
        mqtt_sensor_keys: bereits via `_mqtt_key_to_sensor_key` aufgelöste,
            seen-gefilterte Sensor-Keys (`basis:<feld>` / `inv:<id>:<feld>`).
        investitionen_by_id: `{str(inv_id): Investition}` (für typ/parameter/parent).
        investitionen_map: `sensor_mapping["investitionen"]` (inv_data für typ-
            unabhängige Felder; Verfügbarkeit kommt aus den MQTT-Keys).

    Returns:
        `[(sensor_key, kategorie, fallback_gruppe)]` — entity_id ist beim Aufrufer
        immer None (MQTT-Fallback im Snapshot-Reader).
    """
    basis_felder: set[str] = set()
    inv_felder: dict[str, set[str]] = {}
    for sk in mqtt_sensor_keys:
        if sk.startswith("basis:"):
            basis_felder.add(sk.split(":", 1)[1])
        elif sk.startswith("inv:"):
            _, inv_id, feld = sk.split(":", 2)
            inv_felder.setdefault(inv_id, set()).add(feld)

    # N-529 (18.09.2026): beide Mengen SORTIERT durchlaufen. `basis_felder` ist ein `set[str]`,
    # und Python randomisiert String-Hashes je Prozess — die Reaggregate-Vorschau stand nach
    # jedem Add-on-Neustart in anderer Zeilenfolge (gemessen: dieselben 225 Grenzen, andere
    # Abfolge). Die inv-Keys kommen schon sortiert (`mqtt_sks_alle`), ihre Feld-Mengen gehen
    # als Kandidaten in einen Helfer, der selbst sortiert; die Liste hier macht die Funktion
    # trotzdem für sich allein deterministisch, ohne dass ein Leser das nachschlagen muss.
    out: list[tuple[str, str, Optional[str]]] = []
    for feld in sorted(basis_felder):
        kat = _categorize_counter(feld, None, None)
        if kat:
            out.append((f"basis:{feld}", kat, None))

    for inv_id, felder_vorhanden in inv_felder.items():
        inv = investitionen_by_id.get(inv_id) or investitionen_by_id.get(str(inv_id))
        if inv is None:
            continue
        inv_data = (investitionen_map or {}).get(inv_id) \
            or (investitionen_map or {}).get(str(inv_id)) or {}
        for he in investition_hourly_eintraege(
            inv, inv_data,
            ist_verfuegbar=lambda feld, _s=felder_vorhanden: feld in _s,
            # K3 Regel 4 (R-1): ein per MQTT gespeister Betriebsart-Zähler steht
            # in KEINEM `felder`-Dict — seine Kandidaten sind genau die Keys,
            # die der Broker geliefert hat (N-328b, eine Ebene weiter).
            kandidaten=sorted(felder_vorhanden),
            wallbox_deckt_ladung=wallbox_deckt_ladung,
            auswahl_verfuegbar=auswahl_je_inv(str(inv_id)) if auswahl_je_inv else None,
        ):
            out.append((f"inv:{inv_id}:{he.feld}", he.kategorie, he.fallback_gruppe))
    return out


def resolve_either_or_eintraege(eintraege, gruppe_fn, hat_tagesdaten_fn):
    """Either-Or-Auflösung auf TAGES-Ebene — single source für alle drei
    Hourly-Counter-Konsumenten (snapshot-/lts-Aggregator + reaggregator-
    Vorschau), Issue #298.

    Pro `fallback_gruppe` überlebt der ERSTE Eintrag, dessen Sensor an diesem
    Tag überhaupt Daten liefert (`hat_tagesdaten_fn(eintrag) -> bool`); die
    übrigen Gruppen-Mitglieder fallen raus. Einträge ohne Gruppe
    (`gruppe_fn(eintrag)` falsy — z. B. MQTT-Quellen) bleiben unberührt.

    Spiegelt exakt die Daily-Auflösung (`get_komponenten_tageskwh{,_lts}`):
    Tages-Ebene statt pro Stunde, damit die Sensor-Wahl über alle 24 Slots
    stabil bleibt und Σ Hourly == Tages-Boundary gilt. Reihenfolge-erhaltend
    (primärer Beitrag zuerst — z. B. E-Auto `ladung_kwh` vor `verbrauch_kwh`).

    Args:
        eintraege: beliebige Eintrags-Sequenz (Tupel/Objekte).
        gruppe_fn: extrahiert die `fallback_gruppe` eines Eintrags (oder None).
        hat_tagesdaten_fn: Tages-Verfügbarkeit des Sensors eines Eintrags.
    """
    out = []
    genommen: set[str] = set()
    for e in eintraege:
        grp = gruppe_fn(e)
        if grp and grp in genommen:
            continue
        if grp:
            if not hat_tagesdaten_fn(e):
                continue
            genommen.add(grp)
        out.append(e)
    return out


def loese_pv_tageswerte_auf(
    komponenten: dict[str, float],
    investitionen_by_id: dict,
    datum: date,
) -> tuple[dict[str, float], dict[str, str]]:
    """Präzedenz + Auflösung der PV-Tageswerte in `komponenten_kwh` (#406).

    ⚠ **Nicht mehr der Weg der Tagestabelle (N-623, 04.10.2026).** Diese Funktion
    sieht nur die fertigen Keys — welche davon gemessen sind, weiß sie nicht mehr:
    im Aggregat-Fall standen dort keine Einzelwerte, und jeder Erzeuger bekam den
    kWp-Anteil. `snapshot/tages_tabelle.py::baue_tagestabelle` (HA- und
    Snapshot-Pfad) löst den Aggregat-Tag seither mit den Tageswerten der Zähler
    selbst auf (`pv_tages_praezedenz.loese_aggregat_tag_auf`). Hier ruft nur noch
    der Boundary-Diff `snapshot/aggregator.py::get_komponenten_tageskwh`.

    **Die zweite Hälfte zu `pv_tages_praezedenz`, auf der Tagesebene.** Der
    Aufrufer hat beide Quellen eingesammelt — den Anlagen-Zähler unter
    `pv_gesamt` und die Erzeuger unter `pv_<id>`/`bkw_<id>`. Hier fällt die
    Wahl, und das Aggregat verschwindet in jedem Fall aus dem Ergebnis:

    * **Einzel** (alle erwarteten Erzeuger haben einen Tageswert) → unverändert,
      `pv_gesamt` fällt weg. Bitgleich zum Verhalten vor #406.
    * **Aggregat** → `resolve_pv_je_modul` **löst es auf**: gemessene Erzeuger
      behalten ihren Wert, die übrigen bekommen den kWp-gewichteten Anteil am
      **Rest**. Σ der geschriebenen Keys == Aggregat.
    * **Keine** → nichts.

    ⛔ **Warum aufgelöst und nicht danebengestellt:** `komponenten_kwh` hat einen
    flachen Keyspace, `summe_pv_bkw_kwh` summiert alles mit `pv_`/`bkw_`. Ein
    `pv_gesamt` neben `pv_7` wäre die Anlagensumme neben ihrem eigenen
    Summanden (#290/#298) — der tragende Teil der alten Regel von 2026-08-07,
    und er gilt unverändert.

    ⭐ **Es ist DIESELBE Funktion wie im Monat**, nicht eine nachgebaute Regel:
    `resolve_pv_je_modul` ist der P7-SoT der Monatsebene. Der Tag ruft ihn mit
    Tageswerten. Eine zweite Formel wäre die F-56-Klasse.

    ⚠ **Der kWp-Schlüssel ist eine Tages-Aussage.** Über einen Tag mittelt sich
    der Ost/West-Unterschied weitgehend aus, über eine Stunde nicht — deshalb
    verteilt der **Stunden**pfad nichts, sondern wählt nur die Summe. Was dort
    nicht zugeordnet werden kann, steht im Chart als „PV (übrige)".

    Returns:
        `(komponenten_neu, abgeleitet_je_subkey)` — die Marken sagen je Key,
        dass der Wert eine **Zerlegung** ist und keine Messung
        (`ABGELEITET_KWP_ANTEIL`, dieselbe Marke wie im Monatspfad, #352).
    """
    from backend.core.berechnungen.pv_verteilung import (
        QUELLE_VERTEILT,
        PvModul,
        resolve_pv_je_modul,
    )
    from backend.core.berechnungen.pv_tages_praezedenz import (
        QUELLE_AGGREGAT,
        erwartete_erzeuger_ids,
        waehle_pv_quelle,
    )
    from backend.core.berechnungen.erzeuger_traeger import (
        BKW_TYP,
        PV_MODUL_TYP,
        abgetretene_bkw_ids,
        modul_kinder,
    )
    from backend.core.investition_kennwerte import get_erzeuger_kwp
    from backend.services.provenance import ABGELEITET_KWP_ANTEIL
    from backend.services.snapshot.keys import PV_AGGREGAT_BASIS_FELD

    out = dict(komponenten)
    aggregat = out.pop(PV_AGGREGAT_BASIS_FELD, None)

    erwartete = erwartete_erzeuger_ids(investitionen_by_id.values(), datum)

    def _key(inv) -> Optional[str]:
        praefix = _TYP_KEY_PREFIX.get(getattr(inv, "typ", None))
        return f"{praefix}{inv.id}" if praefix else None

    # ⛔ N-615: Zeitfilter VOR dem Selektor (ADR-002/P11, Abgrenzung (a)) —
    # dieselbe Menge wie `erwartete_erzeuger_ids` darüber. Bis 03.10.2026 lief
    # `abgetretene_bkw_ids` hier über ALLE Investitionen: an einem Tag vor der
    # Anschaffung der Modul-Kinder landete der Wert des Balkonkraftwerks per
    # kWp-Anteil bei Kindern, die es noch nicht gab (3,0 kWh → 1,5 + 1,5).
    # Der Schreibpfad (`aggregate_day`) lädt seine Investitionen ohnehin mit
    # `aktiv_am_tag` — für ihn ändert sich nichts; die Regel gehört trotzdem
    # hierher und nicht an jeden Aufrufer.
    am_tag = [
        inv for inv in investitionen_by_id.values()
        if getattr(inv, "typ", None) in (PV_MODUL_TYP, BKW_TYP) and inv.ist_aktiv_an(datum)
    ]
    marken: dict[str, str] = {}

    # ── N-536, Stufe 2: das Balkonkraftwerk ist das Aggregat SEINER Kinder ──
    #
    # Vor dem Anlagen-Aggregat und mit derselben Formel: gemessene Kinder
    # behalten ihren Wert, die übrigen bekommen den kWp-gewichteten Anteil am
    # Rest. Danach trägt das Gerät selbst **0** — nicht gelöscht, denn
    # `erzeuger_kwh_je_investition` (#350) zeigt Erzeuger je Gerät in
    # *Cockpit → Tag*, und ein fehlender Key ist dort etwas anderes als eine
    # abgetretene Null.
    #
    # ⚠ Der Key wird in BEIDEN Keyspaces gesucht: derselbe Tag kann vom
    # Boundary-Pfad (`bkw_<id>`) oder vom Live-Pfad (`pv_<id>` für jeden
    # Erzeuger) geschrieben sein. Genau dieser Mismatch war der
    # BKW-Doppelzählungs-Bug vom 2026-05-19 (`core/berechnungen/energie.py`).
    for bkw_id in abgetretene_bkw_ids(am_tag):
        bkw_key = next(
            (k for k in (f"bkw_{bkw_id}", f"pv_{bkw_id}") if k in out), None
        )
        if bkw_key is None:
            continue
        bkw_wert = out.get(bkw_key)
        if not isinstance(bkw_wert, (int, float)):
            continue
        kinder = [k for k in modul_kinder(bkw_id, am_tag) if _key(k) is not None]
        if not kinder:
            continue
        aufgeloest_bkw = resolve_pv_je_modul(
            aggregat_kwh=float(bkw_wert),
            module=[
                PvModul(
                    inv_id=kind.id,
                    leistung_kwp=get_erzeuger_kwp(kind),
                    eigen_kwh=out.get(_key(kind)),
                )
                for kind in kinder
            ],
        )
        for kind in kinder:
            wert = aufgeloest_bkw.get(kind.id)
            if wert is None:
                continue
            out[_key(kind)] = wert.pv_erzeugung_kwh
            if wert.quelle == QUELLE_VERTEILT:
                marken[_key(kind)] = ABGELEITET_KWP_ANTEIL
        out[bkw_key] = 0.0

    erzeuger = [
        inv for inv in investitionen_by_id.values()
        if str(inv.id) in erwartete
    ]
    gedeckte = {
        str(inv.id) for inv in erzeuger
        if (k := _key(inv)) is not None and k in out
    }

    quelle = waehle_pv_quelle(
        erwartete_ids=erwartete,
        gedeckte_ids_je_slot={0: gedeckte},
        aggregat_je_slot={0: aggregat},
    )
    if quelle != QUELLE_AGGREGAT or aggregat is None:
        return out, marken

    aufgeloest = resolve_pv_je_modul(
        aggregat_kwh=aggregat,
        module=[
            PvModul(
                inv_id=inv.id,
                leistung_kwp=get_erzeuger_kwp(inv),
                eigen_kwh=out.get(_key(inv)),
            )
            for inv in erzeuger
            if _key(inv) is not None
        ],
    )
    for inv in erzeuger:
        k = _key(inv)
        wert = aufgeloest.get(inv.id)
        if k is None or wert is None:
            continue
        out[k] = wert.pv_erzeugung_kwh
        if wert.quelle == QUELLE_VERTEILT:
            marken[k] = ABGELEITET_KWP_ANTEIL
    return out, marken
