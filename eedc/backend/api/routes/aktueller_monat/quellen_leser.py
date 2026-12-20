"""Cockpit → Monat: Leser der Quellen-Kaskade ohne Uhr und ohne Test-Naht (RF-12).

Aus ``__init__.py`` wortgleich herausgelöst (Serie „Funktion vor Datei", RF-12 — die Datei lag über 900 netto): der
gespeicherte Zweig (``_collect_saved_data``, ADR-002/P10), die Kanal-Leser des Kalendermonats (HA-Bauform E4a-2/E4c/E4d),
die Regeln der gemessenen 0 (N-585, E4d, N-881) und die Wandlungsverluste (N-588). Hier steht nur, was kein Test am Paketmodul
tauscht und was weder die Uhr noch einen Sammler liest; Sammler, Endpunkt, Orchestrator und seine Phasen bleiben in
``__init__.py`` (Modul-Docstring dort), das diese Namen importiert und ruft.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.routes.aktueller_monat.schemas import DatenquelleInfo
from backend.core.field_definitions import basis_feld_key, ist_zaehler_differenz_feld
from backend.models.anlage import Anlage
from backend.services.monats_fakten import NETZFELDER, MonatsFakt, netzfeld_ist_erfasst


#: N-585 — die Basis-Zähler (Einspeisung, Netzbezug, Anlagen-PV-Zähler), deren **gemessene 0** ein Monatswert ist.
_NULL_IST_MESSWERT_BASIS = frozenset({"einspeisung_kwh", "netzbezug_kwh", "pv_erzeugung_kwh"})


def _null_ist_messwert(feld_name: str) -> bool:
    """Gilt eine gemessene 0 dieses Felds als Wert? Basis-Zähler und **jedes Gerätefeld, das ein Zählerfeld ist**
    (``ist_zaehler_differenz_feld``, Innengeräte-Keys über ``basis_feld_key``), für jeden Gerätetyp.

    ⭐ **N-881 (Grundregel Quellentreue, 17.12.2026):** eine 0 der Quelle ist eine 0 — auch an einem PV-String, einem
    Wechselrichter und einem Sonstiges-Gerät. Steht der Zähler eines Strings, während der Anlagenzähler läuft, zeigt
    Cockpit → Monat die Summe der Strings (der stehende mit 0), nicht einen Anteil am Anlagenwert. Ein eingefrorener
    Sensor ist ein Fehler der Quelle; ihn benennt der Daten-Checker. Bis 17.12.2026 galt die 0 nur für die Typen
    Speicher, Balkonkraftwerk, Wallbox, E-Auto und (seit HA-Bauform E4d) Wärmepumpe (Bauplan N-585 «Nicht in diesem
    Bau»: «eine String-0 neben dem Anlagenzähler nähme dem String dessen Rest»). Ein Feld, das kein Zählerfeld ist (eine
    Preis-Spreizung, eine Temperatur), kommt weiter nur mit Werten über 0.
    """
    if feld_name in _NULL_IST_MESSWERT_BASIS:
        return True
    if feld_name.startswith("inv_"):
        teile = feld_name[len("inv_"):].split("_", 1)
        return len(teile) == 2 and ist_zaehler_differenz_feld(basis_feld_key(teile[1]))
    return False


def _sensor_to_feld(anlage: Anlage) -> dict[str, str]:
    """``{sensor_id: feld}`` der HA-Zuordnung (Basis-Zähler und Gerätefelder) — der HA-Weg des Monats."""
    mapping = anlage.sensor_mapping or {}
    basis = mapping.get("basis", {})
    inv_mapping = mapping.get("investitionen", {})
    # Sensor-IDs sammeln und Rückmapping erstellen: sensor_id → feld_name
    sensor_to_feld: dict[str, str] = {}

    basis_feld_map = {
        "einspeisung": "einspeisung_kwh",
        "netzbezug": "netzbezug_kwh",
        "pv_gesamt": "pv_erzeugung_kwh",
    }
    for mapping_key, feld_name in basis_feld_map.items():
        feld_mapping = basis.get(mapping_key)
        if feld_mapping and feld_mapping.get("strategie") == "sensor" and feld_mapping.get("sensor_id"):
            sensor_to_feld[feld_mapping["sensor_id"]] = feld_name

    for inv_id_str, inv_data in inv_mapping.items():
        felder = inv_data.get("felder", {})
        for feld_key, feld_config in felder.items():
            if feld_config and feld_config.get("strategie") == "sensor" and feld_config.get("sensor_id"):
                sensor_to_feld[feld_config["sensor_id"]] = f"inv_{inv_id_str}_{feld_key}"

    return sensor_to_feld


async def _keine_felder(db: AsyncSession, anlage: Anlage, jahr: int, monat: int,
                        typ_je_inv: dict[str, str]) -> dict[str, str]:
    """K1 «Keine», Abschnitt 2i: ``{Kanal-Schlüssel: feld}`` der Felder auf «Keine» mit «bleiben» — sie stehen in der
    Kanal-Antwort des Monats unter ihrem Schlüssel (``bilanz_leser._bilanz_sensoren``), weil sie keine Entität haben.
    Abschnitt 2q (H50), Teil 2s (Q1): ohne die Felder, die im Kalendermonat als «ohne Sensor» gelten — dieselbe Antwort wie
    die E-Mob-Gruppe (``kanal/geraete_leser.ohne_sensor_im_monat``)."""
    from backend.services.kanal.geraete_leser import ohne_sensor_im_monat
    from backend.services.snapshot.feld_bis_grenze import felder_bis_grenze, grenzen

    zeitraum = (int(datetime(jahr, monat, 1).timestamp()), int(datetime(jahr + (monat == 12), monat % 12 + 1, 1).timestamp()))
    basis = {"einspeisung": "einspeisung_kwh", "netzbezug": "netzbezug_kwh", "pv_gesamt": "pv_erzeugung_kwh"}
    keine = felder_bis_grenze(anlage.sensor_mapping, await grenzen(db, anlage.id))
    ohne = await ohne_sensor_im_monat(db, anlage.id, zeitraum, jahr, monat) if keine else frozenset()
    out: dict[str, str] = {}
    for key in keine:
        if key in ohne:
            continue
        t = key.split(":")
        feld = basis.get(t[1]) if t[0] == "basis" and len(t) == 2 else (f"inv_{t[1]}_{t[2]}" if len(t) == 3 else None)
        if feld:
            out[key] = feld
    return out


async def _mit_keine_feldern(db: AsyncSession, anlage_id: int, jahr: int, monat: int,
                             ha_stats: dict[str, tuple[float, DatenquelleInfo]], keine: dict[str, str]):
    """K1 «Keine», Abschnitt 2i: liest der Monat die Bilanz aus HA (Kanal-Ersatz nicht voll), fehlt dort ein Feld auf «Keine»
    mit «bleiben» (es hat keine Entität) — sein Wert ist das Δ seines Kanals über den Kalendermonat (vor der Grenze das
    Gespeicherte, danach die Regel-Null; nur bei voller Auflösung). Abschnitt 2n (M4): auch ein Stand-Feld, dessen
    Monatswert eine Zählerdifferenz ist (Kilometer, Ladevorgänge — ``kanal/feld_leser.kanal_monatszeitraeume``)."""
    if not keine:
        return ha_stats
    from backend.services.kanal.feld_leser import kanal_monatszeitraeume

    bis = datetime(jahr + (monat == 12), monat % 12 + 1, 1)
    quelle = next(iter(ha_stats.values()))[1]
    out = dict(ha_stats)
    for key, z in (await kanal_monatszeitraeume(db, anlage_id, keine, datetime(jahr, monat, 1), bis)).items():
        out[keine[key]] = (round(z.delta, 2), quelle)
    return out


async def _ha_statistik_aus_kanaelen(
    db: AsyncSession, anlage: Anlage, investitionen, jahr: int, monat: int,
    ha_stats: dict[str, tuple[float, DatenquelleInfo]],
) -> dict[str, tuple[float, DatenquelleInfo]]:
    """HA-Bauform E4a-2 (Umschaltstelle 3, B-2): decken die Spiegel ALLER Bilanz-Sensoren den Kalendermonat voll,
    gilt ihr Kanal-Δ statt des HA-Lesers — ohne Deckel, ohne Rücksprung-Verwurf (R-5, HA-Teil). Nur wo der HA-Weg
    überhaupt geliefert hat (HA erreichbar); dieselbe Regel für die gemessene 0 (N-585) wie dort."""
    if not ha_stats:
        return ha_stats
    out, _ersetzt = await _ha_statistik_aus_kanaelen_mit_marke(db, anlage, investitionen, jahr, monat, ha_stats)
    return out


async def _ha_statistik_aus_kanaelen_mit_marke(
    db: AsyncSession, anlage: Anlage, investitionen, jahr: int, monat: int,
    ha_stats: dict[str, tuple[float, DatenquelleInfo]],
) -> tuple[dict[str, tuple[float, DatenquelleInfo]], bool]:
    """Wie ``_ha_statistik_aus_kanaelen``, dazu die Marke „die Bilanz-Gruppe kam aus den Kanälen" (HA-Bauform E4c:
    der Sonstiges-Erzeuger des Monats ohne Abschluss zählt nur dann, Lesart 1)."""
    if not ha_stats:
        return ha_stats, False
    from backend.services.kanal.bilanz_leser import kanal_kalendermonate

    ersatz = (await kanal_kalendermonate(db, anlage.id, [(jahr, monat)])).get((jahr, monat))
    typ_je_inv = {str(i.id): i.typ for i in investitionen}
    keine = await _keine_felder(db, anlage, jahr, monat, typ_je_inv)
    if not ersatz:
        return await _mit_keine_feldern(db, anlage.id, jahr, monat, ha_stats, keine), False
    sensor_to_feld = {**_sensor_to_feld(anlage), **keine}
    quelle = next(iter(ha_stats.values()))[1]
    out = dict(ha_stats)
    for sid, w in ersatz.items():
        feld = sensor_to_feld.get(sid)
        if not feld:
            continue
        if w.differenz > 0 or (w.differenz == 0 and w.intervalle >= 1 and _null_ist_messwert(feld)):
            out[feld] = (w.differenz, quelle)
        else:
            out.pop(feld, None)
    # Abschnitt 2n (M4): ein Feld auf «Keine» außerhalb der Bilanz-Gruppe (Kilometer, Ladevorgänge) trägt die Antwort der
    # Bilanz-Kanäle nicht — sein Wert kommt wie ohne Ersatz aus seinem Kanal.
    return await _mit_keine_feldern(db, anlage.id, jahr, monat, out,
                                    {k: f for k, f in keine.items() if k not in ersatz}), True


def _kanal_quelle(
    ha_stats: dict[str, tuple[float, DatenquelleInfo]], ohne_ha: Optional[DatenquelleInfo],
) -> Optional[DatenquelleInfo]:
    """Die Herkunft der Kanal-Gruppen: auf dem HA-Weg die der HA-Statistik (wie bisher), ohne antwortende HA-Statistik
    die, die der Aufrufer für diesen Fall hereinreicht (N-750, ``ohne_ha``) — ``None``: kein Weg, die Gruppen bleiben
    aus (der Zustand vor N-750 für jeden Aufrufer, der ``ohne_ha`` nicht setzt). Die Uhr liest der Aufrufer (Modul-
    Docstring)."""
    if ha_stats:
        return next(iter(ha_stats.values()))[1]
    return ohne_ha


async def _geraete_aus_kanaelen(
    db: AsyncSession, anlage: Anlage, investitionen, jahr: int, monat: int,
    ha_stats: dict[str, tuple[float, DatenquelleInfo]], *, monats_fakt, bilanz_ersetzt: bool,
    sonstige_erzeuger: Optional[dict] = None, ohne_ha: Optional[DatenquelleInfo] = None,
):
    """HA-Bauform E4c (U5/U6): die E-Mob- und die Sonstiges-Gruppe des Kalendermonats aus den Kanälen.

    Nur wo der Monat für die Gruppe KEINE Zeile trägt (gespeichert schlägt gerechnet, P8). ⭐ **N-750 (16.10.2026):**
    nicht mehr nur auf dem HA-Weg — die Weiche ist die Kanal-Deckung der Gruppe, nicht die Antwort der HA-Statistik in
    dieser Anfrage (ADR-002 P14, wie ``monats_fakten/laden.py``). Ohne HA-Statistik ruft der Aufrufer sie im laufenden
    Monat mit leerem ``ha_stats`` und der Herkunft ``ohne_ha`` (``_quellen_des_monats``, ``_kanal_quelle``). Je Gruppe
    die Quellenwahl des Lesers (``kanal/geraete_leser.geraete_kalendermonate``):

    * **E-Mob** gedeckt ⇒ die Gerätefelder (``inv_<id>_<feld>``) sind das Kanal-Δ des Kalendermonats (ohne Deckel, ohne
      Rücksprung-Verwurf, wie die Bilanz-Gruppe B-2), und der PV-Anteil der Heimladung ist der des abgeleiteten Kanals
      — dieselbe Aufteilung wie die Monats-Fakten (N-631: vorher stand die ganze Ladung als Netz, weil dieser Weg keine
      Quote kannte). Die Regeln (Wallbox-Regel, Pool, Dienstwagen) entscheidet weiter ``emob_heimladung_pool``.
    * **Sonstiges** — Verbraucher aus ihrer Gruppe (Entweder-oder W2-R4), Erzeuger aus den Kanal-Werten der
      Bilanz-Gruppe (nur wenn die Bilanz-Gruppe den Monat aus den Kanälen nahm, ``bilanz_ersetzt``) — als Zeilen durch
      dieselbe Faltung wie der Fakt (``monats_fakten.sonstiges_aus_zeilen``). Vorher führte Cockpit → Monat Sonstiges
      nur aus dem Monats-Fakt, ohne Abschluss also gar nicht (EV/Autarkie ohne BHKW). Ohne HA-Statistik trägt die
      fünfte Quelle die Bilanz (``lade_monats_summen``, Weg 2); die Erzeuger kommen dann aus DERSELBEN Summe
      (``sonstige_erzeuger``, ``TagesMonatsSumme.sonstige_erzeuger_je_inv`` — leer, wo sie den Bestand liest), wie in
      den Monats-Fakten (``laden._falte_kanal_gruppen``).

    Returns: ``(ha_stats', emob, sonstiges, emob_zeilen)`` — ``emob`` = ``(gedeckt, quote)``, ``sonstiges`` =
    ``SonstigesFakten`` oder ``None``, ``emob_zeilen`` = die Kanal-Zeilen der E-Mob-Gruppe je Gerät, wenn sie den Monat
    deckt (sonst ``{}``) — N-771 Rest 2 (E6): aus ihnen bekommt die Wallbox ohne Abschluss ihren Anteil zum
    Wallbox-Tarif (``finanzen.komponenten_anteile_des_monats``).

    **Phasenform (RF-69, 5.11.2026, Bauform RF-1):** Kopf (Quelle je Gruppe ``_kanal_quelle``, Typ-Tor, Leser-Aufruf,
    Zeilen des Monats) · ``_emob_aus_kanaelen`` (E-Mob-Gerätefelder, Quote) · ``_sonstiges_aus_kanaelen`` (Verbraucher aus
    der Gruppe, Erzeuger aus der Bilanz-Gruppe bzw. der fünften Quelle, Faltung ``sonstiges_aus_zeilen``). Signatur,
    Rückgabe und die Reihenfolge der Leser-Aufrufe sind unverändert.
    """
    quelle = _kanal_quelle(ha_stats, ohne_ha)
    typen = {getattr(i, "typ", None) for i in investitionen}
    if quelle is None or not typen & {"e-auto", "wallbox", "sonstiges"}:
        return ha_stats, (False, None), None, {}
    from backend.services.kanal.geraete_leser import geraete_kalendermonate

    g = (await geraete_kalendermonate(db, anlage.id, [(jahr, monat)])).get((jahr, monat))
    zeilen_typen = set(monats_fakt.meta.typen_mit_zeile) if monats_fakt is not None else set()
    emob_zeile = monats_fakt is not None and bool(
        monats_fakt.emob.ladedaten_je_inv or monats_fakt.emob.dienstlich_ladedaten_je_inv)
    out = dict(ha_stats)
    typ_je_inv = {str(i.id): i.typ for i in investitionen}

    emob, emob_zeilen = _emob_aus_kanaelen(g, emob_zeile, out, typ_je_inv, quelle)

    sonstiges = None
    if "sonstiges" not in zeilen_typen:
        sonstiges = _sonstiges_aus_kanaelen(
            g, investitionen, jahr, monat, out, quelle,
            bilanz_ersetzt=bilanz_ersetzt, sonstige_erzeuger=sonstige_erzeuger,
        )
    return out, emob, sonstiges, emob_zeilen


def _emob_aus_kanaelen(g, emob_zeile: bool, out: dict, typ_je_inv: dict[str, str], quelle: DatenquelleInfo):
    """E-Mob-Gruppe (RF-69): deckt der Kanal den Monat und trägt der Monat keine E-Mob-Zeile, schreibt sie die
    Gerätefelder nach ``out`` (gemessene 0 nach N-585) — Rückgabe ``(emob, emob_zeilen)`` wie am Orchestrator."""
    emob = (False, None)
    emob_zeilen: dict[int, dict] = {}
    if g is not None and g.emob.kanal and not emob_zeile:
        emob_zeilen = {int(i): dict(z) for i, z in g.emob.zeilen.items()}
        for inv_id, zeile in g.emob.zeilen.items():
            for feld, wert in zeile.items():
                key = f"inv_{inv_id}_{feld}"
                wert = round(wert, 2)
                if wert > 0 or (wert == 0 and _null_ist_messwert(key)):
                    out[key] = (wert, quelle)
                else:
                    out.pop(key, None)
        for inv_id, feld in _ohne_felder_vor_beginn(emob_zeilen, typ_je_inv) or ():
            out.pop(f"inv_{inv_id}_{feld}", None)
        emob = (True, g.emob.quote)
    return emob, emob_zeilen


def _ohne_felder_vor_beginn(emob_zeilen: dict, typ_je_inv: dict[str, str]) -> frozenset:
    """**Nachtrag N11 (Fund 1, Monat des Beginns = Summe der Tage):** die Regel-Felder (und der Fahrverbrauch) der Geräte der
    E-Mob-Gruppe, die in ihrer Kanal-Zeile des Monats NICHT stehen — sie standen an keinem Tag des Monats in der Auswahl (vor dem
    bestätigten Beginn ihrer Quelle, am Tag des Beginns tagesgenau; ``kanal/geraete_leser._monat_aus_tagen``). Ihr HA-Monatswert
    und ihre bloße Zuordnung gelten dann im Monat nicht: sonst nähme die Monatsregel N-555 («Heim: Netz» vor «Heim: gesamt») den
    Teilmonat des neuen Felds statt der Summe der Tage (gemessen: November 18,0 statt Σ Tage 72,0). ``{(inv_id, feld)}``."""
    from backend.services.kanal.bilanz_adapter import REGEL_FELDER, WEITERE_QUELLEN

    out = set()
    for inv_id, zeile in emob_zeilen.items():
        typ = typ_je_inv.get(str(inv_id))
        for feld in (*REGEL_FELDER.get(typ, ()), *WEITERE_QUELLEN.get(typ, ())):
            if feld not in zeile:
                out.add((int(inv_id), feld))
    return frozenset(out)


def felder_der_tage(heimlade_quellen: frozenset, ha_felder_mit_daten: set, emob_zeilen: dict,
                    investitionen) -> tuple[frozenset, set]:
    """N11 (Fund 1): die Heimlade-Quellen des laufenden Monats und die HA-Felder mit Daten ohne die Felder, die im Monat an keinem
    Tag in der Auswahl standen (``_ohne_felder_vor_beginn``) — für die eine Funktion (``emob_heimladung_pool``)."""
    weg = _ohne_felder_vor_beginn(emob_zeilen, {str(i.id): i.typ for i in investitionen}) or frozenset()
    if not weg:
        return heimlade_quellen, ha_felder_mit_daten
    return (frozenset(q for q in heimlade_quellen if (int(q[0]), q[1]) not in weg),
            {k for k in ha_felder_mit_daten if not any(k == f"inv_{i}_{f}" for i, f in weg)})


def _sonstiges_aus_kanaelen(g, investitionen, jahr: int, monat: int, out: dict, quelle: DatenquelleInfo, *,
                            bilanz_ersetzt: bool, sonstige_erzeuger: Optional[dict]):
    """Sonstiges-Gruppe (RF-69) eines Monats ohne Sonstiges-Zeile: Verbraucher aus ihrer Gruppe, Erzeuger aus der
    Bilanz-Gruppe (``bilanz_ersetzt``) oder aus ``sonstige_erzeuger`` — ``SonstigesFakten`` oder ``None``; die Summen
    über 0 schreibt sie nach ``out``."""
    from backend.services.monats_fakten import sonstiges_aus_zeilen
    from backend.services.snapshot.keys import KUMULATIVE_ZAEHLER_FELDER, _categorize_counter

    sonstiges = None
    zeilen: dict[int, dict] = {}
    if g is not None and g.sonstiges.kanal:
        zeilen.update({i: dict(z) for i, z in g.sonstiges.zeilen.items()})
    if bilanz_ersetzt:
        for inv in investitionen:
            if inv.typ != "sonstiges" or not inv.ist_aktiv_im_monat(jahr, monat):
                continue
            params = inv.parameter if isinstance(inv.parameter, dict) else {}
            for feld in KUMULATIVE_ZAEHLER_FELDER.get("sonstiges", ()):
                key = f"inv_{inv.id}_{feld}"
                if key in out and _categorize_counter(feld, "sonstiges", params) == "erzeugung_sonstiges":
                    zeilen.setdefault(inv.id, {})[feld] = out[key][0]
    elif sonstige_erzeuger:
        for inv_id, kwh in sonstige_erzeuger.items():
            zeilen.setdefault(int(inv_id), {})["erzeugung_kwh"] = kwh
    if zeilen:
        sonstiges = sonstiges_aus_zeilen(investitionen, (jahr, monat), zeilen)
        for feld, wert in (("sonstiges_erzeugung_kwh", sonstiges.erzeugung_kwh),
                           ("sonstiges_abgabe_kwh", sonstiges.abgabe_kwh)):
            if wert > 0:
                out[feld] = (round(wert, 2), quelle)
    return sonstiges


async def _wp_aus_kanaelen(
    db: AsyncSession, anlage: Anlage, investitionen, jahr: int, monat: int,
    ha_stats: dict[str, tuple[float, DatenquelleInfo]], *, monats_fakt, ohne_ha: Optional[DatenquelleInfo] = None,
):
    """HA-Bauform E4d (U4, N-630): die WP-Gruppe des Kalendermonats aus den Kanälen.

    Nur, wo der Monat KEINE WP-Zeile trägt (gespeichert schlägt gerechnet, P8). ⭐ **N-750 (16.10.2026):** nicht mehr nur
    auf dem HA-Weg — ohne HA-Statistik ruft der Aufrufer sie im laufenden Monat mit leerem ``ha_stats`` und der Herkunft
    ``ohne_ha`` (Docstring ``_geraete_aus_kanaelen``). Deckt die WP-Gruppe den Kalendermonat (``kanal/wp_leser.wp_kalendermonate``):

    * die Gerätefelder (``inv_<id>_<feld>``: Strom, Wärme je Feld, Betriebsart-Strom, Kälte) sind das Kanal-Δ des
      Kalendermonats — ohne Deckel, ohne Rücksprung-Verwurf, wie die Bilanz-Gruppe (B-2); K3/D1 fallen danach wie für
      jede Quelle in ``aggregiere_typen``;
    * die WP-Feldgruppe (``WpFakten``: Funktionsmengen, Betriebsart-Strom, Kälte, Strom je Betriebsart, Abdeckung,
      Mengen je Gerät) entsteht aus denselben Zeilen über die Faltung der Monats-Fakten (``monats_fakten.wp_aus_zeilen``)
      — vorher führte Cockpit → Monat sie nur aus dem Monats-Fakt, ohne Abschluss also gar nicht (N-630).

    Returns: ``(ha_stats', wp, zeilen)`` — ``wp`` = ``WpFakten`` oder ``None``, ``zeilen`` = die Kanal-Zeilen je Gerät.
    """
    quelle = _kanal_quelle(ha_stats, ohne_ha)
    if quelle is None or not any(getattr(i, "typ", None) == "waermepumpe" for i in investitionen):
        return ha_stats, None, {}
    if monats_fakt is not None and "waermepumpe" in monats_fakt.meta.typen_mit_zeile:
        return ha_stats, None, {}
    from backend.core.betriebsmodus import MODUS_ABDECKUNG_FELD, MODUS_STROM_FELD
    from backend.services.energie_profil.modus_split_monat import zeilen_mit_split_der_stundenzeilen
    from backend.services.kanal.wp_leser import wp_kalendermonate
    from backend.services.monats_fakten import wp_aus_zeilen

    z = (await wp_kalendermonate(db, anlage.id, [(jahr, monat)])).get((jahr, monat))
    if z is None or not z.kanal:
        return ha_stats, None, {}
    abgeleitet = set(MODUS_STROM_FELD.values()) | {MODUS_ABDECKUNG_FELD}
    out = dict(ha_stats)
    for inv_id, zeile in z.zeilen.items():
        for feld, wert in zeile.items():
            if feld in abgeleitet:
                continue                      # Teilmengen und Abdeckung sind keine Felder der Quellen-Kaskade
            key = f"inv_{inv_id}_{feld}"
            wert = round(wert, 2)
            if wert > 0 or (wert == 0 and _null_ist_messwert(key)):
                out[key] = (wert, quelle)
            else:
                out.pop(key, None)
    # V-1: ein Gerät ohne abgeleiteten Kanal trägt den Split der Stundenzeilen (dieselbe Weiche wie die Monats-Fakten).
    zeilen = await zeilen_mit_split_der_stundenzeilen(db, anlage.id, (jahr, monat), z,
                                                      inv_by_id={i.id: i for i in investitionen})
    return out, wp_aus_zeilen(investitionen, (jahr, monat), zeilen), zeilen


def _wp_sicht(monats_fakt, wp):
    """Der Monats-Fakt, wie ihn die WP-Abschnitte lesen: mit der WP-Gruppe aus den Kanälen, wo es sie gibt (E4d).
    ⚠ Nur für die Wärme/Klima-Abschnitte — sie lesen ausschließlich ``.wp``; jede andere Gruppe bleibt der Fakt."""
    if wp is None:
        return monats_fakt
    if monats_fakt is not None:
        import dataclasses

        return dataclasses.replace(monats_fakt, wp=wp)
    from types import SimpleNamespace

    return SimpleNamespace(wp=wp)


def _collect_saved_data(
    fakt: Optional[MonatsFakt], *, null_ist_wert: bool = False,
) -> dict[str, tuple[float, DatenquelleInfo]]:
    """Der **gespeicherte** Zweig der Quellen-Kaskade (Konfidenz 85 %).

    Faltet nichts mehr selbst: die Mengen kommen aus den Monats-Fakten
    (ADR-002/**P10**), wo Zeitfilter (``aktiv`` · Anschaffung · Stilllegung),
    Dienstwagen-Filter, P7-Auflösung der PV und der Monatstarif genau einmal
    gelten. Übrig bleibt hier die **Merge-Semantik**:

    - ⭐ **N-881 Teil 2 (Entscheid Gernot 17.12.2026): im abgeschlossenen Monat ist eine 0 des Monatsabschlusses 0**
      («Wenn der Monatsabschluss (manuell oder Import) = 0 ist, dann zeigt Monat und Jahr 0»). Mit ``null_ist_wert``
      (der Aufrufer setzt es für jeden Monat außer dem laufenden) steht ein Feld auch mit 0 im Zweig, wenn seine Zeile
      einen Wert trägt — die Marken der Fakten (``MetaFakten.mengen_mit_wert``, ``WpFakten.strom_gemessen``/
      ``waerme_gemessen``); ohne Marke (kein Feld in der Zeile) bleibt es frei, und HA-Statistik, Connector oder Kanal
      füllen es wie bisher. Im **laufenden** Monat bleibt das ``> 0``-Gate: dort ist der gespeicherte Wert ein
      Zwischenstand, und ein gespeichertes Feld sperrt die Geräte-Werte der stärkeren Quellen (``direct_fields`` in
      ``aggregation.aggregiere_typen``) — eine 0 würde den laufenden Zähler verdecken.
    - Die ``> 0``-Gates ohne Marke sind keine Rechenregel, sondern die Präzedenz-Regel der Kaskade: ein Feld, das
      ``saved`` nicht setzt, darf von einer stärkeren Quelle (Connector · MQTT · HA-Statistics) kommen. Ohne Marke
      stehen hier der Kühlanteil, die Heimladung und die Kosten der externen Ladung: die Heimladung entscheidet der
      Pool (``aggregation.emob_heimladung_pool``, dort gilt die gespeicherte 0 im abgeschlossenen Monat); Kühlanteil
      und externe Kosten eines abgeschlossenen Monats füllt keine andere Quelle (gemessen 17.12.2026, Nacharbeit
      N-881 Teil 2).
    - Einspeisung/Netzbezug kommen weiter direkt von der ``Monatsdaten``-Zeile
      und **nur, wenn sie dort erfasst sind** (``netzfeld_ist_erfasst``, N-734):
      die Spalten sind ``NOT NULL`` mit Default 0, eine Zeile ohne gelieferte
      Netzwerte (Import nur mit Wallbox-/PV-Daten) stünde sonst mit 0,0 da —
      und eine 0,0 aus der schwächsten Quelle sperrte HA-Statistik und
      Tagesebene. Eine **gelieferte** 0 (Herkunftseintrag) bleibt ein Wert.

    Zwei Zahlen ändern sich dadurch sichtbar (beide gewollt, ``C1c``):
    die PV ist **P7-aufgelöst** (das Anlagen-Aggregat füllt Modul-Lücken, statt
    dass der Monatsbericht bei reiner Aggregat-Pflege gar keine PV zeigt), und
    der BKW-Eigenverbrauch fällt ohne Messwert **nicht** mehr auf die volle
    Erzeugung zurück (der alte D5-Quirk, divergent zu Komponenten/Übersicht).
    """
    resolved: dict[str, tuple[float, DatenquelleInfo]] = {}
    if fakt is None:
        return resolved

    md = fakt.meta.monatsdaten
    quelle = DatenquelleInfo(
        quelle="gespeichert", konfidenz=85,
        zeitpunkt=(
            md.updated_at.isoformat()
            if md is not None and getattr(md, "updated_at", None) else None
        ),
    )

    if md is not None:
        for feld in NETZFELDER:
            if netzfeld_ist_erfasst(md, feld):
                resolved[feld] = (getattr(md, feld), quelle)

    mit_wert = fakt.meta.mengen_mit_wert if null_ist_wert else frozenset()
    for feld, wert, hat_wert in (
        # Module (P7-aufgelöst) + BKW — die PV-Achse der Anlage.
        ("pv_erzeugung_kwh", fakt.erzeugung.pv_kwh, "pv" in mit_wert),
        ("speicher_ladung_kwh", fakt.speicher.ladung_kwh, "speicher_ladung" in mit_wert),
        ("speicher_entladung_kwh", fakt.speicher.entladung_kwh, "speicher_entladung" in mit_wert),
        # #183: bei getrennter Strommessung ist der Gesamt-Strom bereits im
        # Resolver summiert; `waerme` = waerme_kwh oder Heiz+WW.
        ("wp_strom_kwh", fakt.wp.strom_kwh, null_ist_wert and fakt.wp.strom_gemessen),
        ("wp_waerme_kwh", fakt.wp.waerme_kwh, null_ist_wert and fakt.wp.waerme_gemessen),
        # #263 K-2 (E-B): der Kühlanteil — Teilmenge von `wp_strom_kwh`, hier
        # nur mitgeführt, damit die Ersparnis-Rechnung ihn herausnehmen kann.
        ("wp_modus_kuehlen_kwh", fakt.wp.modus_strom_kuehlen_kwh, False),
        # Heimladungs-Trias aus EINER Quelle (#262) — Dienstwagen sind in der
        # Schicht bereits heraus ([[feedback_dienstwagen_alle_checks]]).
        ("emob_ladung_kwh", fakt.emob.ladung_kwh, False),
        ("emob_km", fakt.emob.km, "eauto_km" in mit_wert),
        ("emob_verbrauch_kwh", fakt.emob.fahrverbrauch_kwh, "eauto_verbrauch" in mit_wert),
        ("emob_pv_ladung_kwh", fakt.emob.ladung_pv_kwh, False),
        ("emob_ladung_extern_euro", fakt.emob.extern_euro, False),
        ("bkw_erzeugung_kwh", fakt.bkw.erzeugung_kwh, "bkw_erzeugung" in mit_wert),
        ("bkw_eigenverbrauch_kwh", fakt.bkw.eigenverbrauch_gemessen_kwh, "bkw_eigenverbrauch" in mit_wert),
        # Sonstiger Erzeuger (BHKW) speist hinter den Hauszähler.
        ("sonstiges_erzeugung_kwh", fakt.sonstiges.erzeugung_kwh, "sonstiges_erzeugung" in mit_wert),
        # §9.2: Abgabe an Dritte — wird in der Bilanz unten vom Eigenverbrauch abgezogen.
        ("sonstiges_abgabe_kwh", fakt.sonstiges.abgabe_kwh, "sonstiges_abgabe" in mit_wert),
    ):
        if wert > 0 or hat_wert:
            resolved[feld] = (wert, quelle)
    # N-878 (E-11b): ein PV-Teil mit Wert ist auch als 0 ein Wert («0 %»); ohne Wert bleibt das Feld leer («—»).
    if fakt.emob.ladung_mit_pv_wert_kwh > 0 and "emob_pv_ladung_kwh" not in resolved:
        resolved["emob_pv_ladung_kwh"] = (fakt.emob.ladung_pv_kwh, quelle)
    return resolved


def _wp_gemessene_null_aus_fakt(resolved: dict, fakt: Optional[MonatsFakt]) -> None:
    """HA-Bauform E4d (Bauplan §8a, Rest N-585): die GEMESSENE 0 der Wärmepumpe aus der Monatszeile — als LETZTE Quelle.

    Die Zeile trägt Strom bzw. Wärme mit 0 (``WpFakten.strom_gemessen``/``waerme_gemessen``): „kein Betrieb im
    Zeitraum", kein fehlender Zähler. Im **abgeschlossenen** Monat steht diese 0 seit N-881 Teil 2 schon im
    gespeicherten Zweig (``_collect_saved_data(null_ist_wert=True)``) und gewinnt dort; diese Funktion ändert dann
    nichts mehr. Sie bleibt für den **laufenden** Monat, in dem der gespeicherte Wert ein Zwischenstand ist: dort erst
    NACH der Kaskade und NACH der Aggregation der Gerätefelder — nur ein Feld, das keine Quelle gefüllt hat, bekommt
    die gemessene 0 der Zeile. Ändert ``resolved`` an Ort und Stelle."""
    if fakt is None:
        return
    md = fakt.meta.monatsdaten
    quelle = DatenquelleInfo(
        quelle="gespeichert", konfidenz=85,
        zeitpunkt=md.updated_at.isoformat() if md is not None and getattr(md, "updated_at", None) else None,
    )
    for feld, wert, gemessen in (
        ("wp_strom_kwh", fakt.wp.strom_kwh, fakt.wp.strom_gemessen),
        ("wp_waerme_kwh", fakt.wp.waerme_kwh, fakt.wp.waerme_gemessen),
    ):
        if feld not in resolved and wert == 0 and gemessen:
            resolved[feld] = (0.0, quelle)


async def _wandlungsverluste_des_monats(
    db: AsyncSession, anlage_id: int, jahr: int, monat: int, fakt,
) -> tuple[Optional[float], Optional[float], Optional[str]]:
    """Wandlungsverluste, ihr Bezug (Σ String-Zähler) und der Messpunkt-Vertrag (``verluste_grund``) des Monats —
    HA-Bauform E4b, N-588. Bewertet werden sie in dieser Route über ``eigenverbrauch_ohne_verluste_kwh`` (Ersparnis,
    USt); die Bilanz (EV, Autarkie, Quote) bleibt.

    Quelle ist der Kanal-Monat (W2-R3), unabhängig davon, welche der Quellen dieser Route die Mengen trägt. Mit
    Monats-Fakt aus den Fakten (die den Kanal-Monat seit E4b auch für abgeschlossene Monate lesen); ohne Fakt — der
    laufende Monat ohne Zeile, ein Monat nur aus HA — direkt aus ``kanal_monate`` für diesen einen Monat, und nur, wenn
    die Anlage einen Anlagenzähler-Kanal hat. Ohne Anlagenzähler oder ohne Kanal-Deckung ``(None, None, None)``."""
    if fakt is not None:
        e = fakt.erzeugung
        return e.wandlungsverluste_kwh, e.wandlungsverluste_bezug_kwh, e.verluste_grund
    from backend.services.kanal.bilanz_leser import hat_anlagenzaehler_kanal, kanal_monate

    if not await hat_anlagenzaehler_kanal(db, anlage_id):
        return None, None, None
    summe = (await kanal_monate(db, anlage_id, von=(jahr, monat), bis=(jahr, monat))).get((jahr, monat))
    if summe is None:
        return None, None, None
    return summe.wandlungsverluste_kwh, summe.wandlungsverluste_bezug_kwh, summe.verluste_grund


#: N-838 — die Monatsfelder mit Grund-Satz (``core/monatswert_grund``) und ihr Basis-Zähler; PV zählt dazu jedes Gerätefeld
#: ``pv_erzeugung_kwh``.
_GRUND_BASIS = {"pv_erzeugung_kwh": "pv_gesamt", "einspeisung_kwh": "einspeisung", "netzbezug_kwh": "netzbezug"}
_GRUND_FELDER = tuple(_GRUND_BASIS)


async def zugeordnete_grundzaehler(db: AsyncSession, anlage: Anlage) -> dict[str, frozenset[str]]:
    """Je Monatsfeld mit Grund-Satz (PV, Einspeisung, Netzbezug) die Kanal-Schlüssel seiner heute zugeordneten Zähler —
    die eine Regel ``snapshot.keys.feld_hat_zaehler`` (HA-Sensor oder angekommene MQTT-Zählerstände; «Keine» schlägt
    beides), dieselbe wie der Grund des Tageswerts. PV: der Anlagenzähler ``basis:pv_gesamt`` und jedes Gerätefeld
    ``inv:<id>:pv_erzeugung_kwh``. Ein Feld ohne zugeordneten Zähler fehlt im Ergebnis."""
    from backend.services.snapshot.keys import feld_hat_zaehler, quellen_aus_mapping
    from backend.services.snapshot.reader import mqtt_zaehler_keys

    mapping = anlage.sensor_mapping or {}
    basis = mapping.get("basis") if isinstance(mapping.get("basis"), dict) else {}
    inv = mapping.get("investitionen") if isinstance(mapping.get("investitionen"), dict) else {}
    quellen, mqtt = quellen_aus_mapping(mapping), await mqtt_zaehler_keys(db, anlage.id)
    out: dict[str, set[str]] = {}
    for f, b in _GRUND_BASIS.items():
        if feld_hat_zaehler(basis.get(b), f"basis:{b}", quellen, mqtt):
            out.setdefault(f, set()).add(f"basis:{b}")
    pv = {k for k in (*quellen, *mqtt) if k.startswith("inv:") and k.endswith(":pv_erzeugung_kwh")}
    pv |= {f"inv:{i}:pv_erzeugung_kwh" for i, d in inv.items()
           if isinstance(d, dict) and "pv_erzeugung_kwh" in (d.get("felder") or {})}
    for k in sorted(pv):
        if feld_hat_zaehler(((inv.get(k.split(":")[1]) or {}).get("felder") or {}).get("pv_erzeugung_kwh"), k, quellen, mqtt):
            out.setdefault("pv_erzeugung_kwh", set()).add(k)
    return {f: frozenset(keys) for f, keys in out.items()}


async def zugeordnete_grundfelder(db: AsyncSession, anlage: Anlage) -> frozenset[str]:
    """N-838: welche der Monatsfelder mit Grund-Satz (PV, Einspeisung, Netzbezug) heute einen Zähler haben
    (``zugeordnete_grundzaehler``). Damit rät der Grund-Satz einem zugeordneten Feld nicht mehr «den Zähler zuordnen»."""
    return frozenset(await zugeordnete_grundzaehler(db, anlage))
