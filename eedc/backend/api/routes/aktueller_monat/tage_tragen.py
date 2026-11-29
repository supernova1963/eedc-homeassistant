"""Nachtrag N5 «Ein Sensor je Feld» (27.11.2026, Regel Gernot «der Monat ist die Summe der Tage») — wann die Tagesebene
den Monat in *Cockpit → Monat* trägt. Ausgelagert aus ``aktueller_monat/__init__.py`` (Dateilängen-Wächter); die Route
ruft beide Funktionen über ihren Namen im Paket (die Proben tauschen sie dort).

* ``_tage_tragen`` — die Felder, deren Tage am Monatsersten beginnen: für sie gewinnt die Tagesebene
  (``core/berechnungen/datenquellen.merge_datenquellen(tage_tragen=…)``).
* ``_behaltene_werte_im_monat`` — ein vergangener Monat ohne Abschluss, in den behaltene Werte eines Felds reichen, liest
  die Tagesebene (``_summen_der_tagesebene``).
* Nachtrag N6: ``_wp_tage_gleich`` (Punkt 1 — Strom und Wärme eines Geräts aus denselben Tagen), ``_zwischenstand`` (Punkt 2 —
  eine gespeicherte Monatszeile im laufenden Monat ist ein Zwischenstand), ``_nur_tragende`` (Punkt 4 — ein vergangener Monat
  ohne Abschluss folgt den Tagen unter derselben Bedingung wie der laufende).
"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.routes.aktueller_monat.schemas import DatenquelleInfo


#: Die Felder der Tagesebene aus der Strom-Bilanz (``lade_monats_summen``); alle übrigen kommen aus dem Wärme-Leser.
_TAGESEBENE_BILANZ = frozenset({"einspeisung_kwh", "netzbezug_kwh", "pv_erzeugung_kwh", "bkw_erzeugung_kwh",
                                "speicher_ladung_kwh", "speicher_entladung_kwh"})


#: Die Rohgrößen eines Wärme/Klima-Geräts aus den Tagen (``waerme_verlauf.WaermeMonatsMengenJeGeraet``), die *Cockpit → Monat*
#: miteinander paart: Strom und Wärme, Heizung und Warmwasser, Strom je Funktion, Kälte (Arbeitszahl, Anteile, Ersparnis).
_WP_ROHFELDER = ("strom_kwh", "waerme_kwh", "heizung_kwh", "warmwasser_kwh", "strom_heizen_kwh", "strom_warmwasser_kwh",
                 "kaelte_kwh")


def _wp_tage_gleich(mengen) -> bool:
    """Nachtrag N6 (Punkt 1, R2): stammen alle gemessenen Rohgrößen des Geräts aus **denselben Tagen** (Beginn, Lücken und
    letzter Tag je Größe gleich)? Gemessen vorher: 04.07. 12:20 Strom 25,5 / Wärme 64,8 (der heutige Strom, die Wärme ohne den
    heutigen Tag; Arbeitszahl 2,54 statt 3,0); Strom erst ab 02.07., Wärme ab 01.07.: 14,4 / 64,8."""
    tage = getattr(mengen, "tage", None) or {}
    je = [tage[f] for f in _WP_ROHFELDER if f in tage]
    return bool(je) and all(t == je[0] for t in je)


def _wp_beginn(k: str, wp_mengen: Optional[dict], wp_von: Optional[date]) -> Optional[date]:
    """Der erste Tag, ab dem ein Wärme/Klima-Feld der Tagesebene (``inv_<id>_<feld>`` bzw. der Kühlanteil aller Geräte) trägt —
    der erste Tag seines Geräts (aller Geräte), wenn dessen Größen aus denselben Tagen stammen; sonst ``None`` (trägt nicht).
    Ohne Mengen (``wp_mengen`` ``None``) der gemeinsame Beginn ``wp_von`` wie in N5."""
    if wp_mengen is None:
        return wp_von
    if k == "wp_modus_kuehlen_kwh":
        geraete = list(wp_mengen.values())
    else:
        teile = k.split("_", 2)
        geraete = [wp_mengen[teile[1]]] if len(teile) == 3 and teile[0] == "inv" and teile[1] in wp_mengen else []
    if not geraete or not all(_wp_tage_gleich(m) for m in geraete):
        return None
    return max(min(t for f in m.tage.values() for t in f) for m in geraete)


#: N7 (Q1): die Abdeckung je Feld der Tagesebene (``TagesMonatsSumme.abdeckung_je_feld``) — Einspeisung und Netzbezug mit
#: eigener, die übrigen Felder der Strom-Bilanz mit der der Stundenzeilen.
_ABDECKUNG = {"einspeisung_kwh": "einspeisung", "netzbezug_kwh": "netzbezug"}


def _ende_der_spur(k: str, info: DatenquelleInfo, summe) -> Optional[datetime]:
    """N7 (Q1): bis wohin die Tagesspur eines Felds reicht (exklusiv) — im Bestand das Ende der Tage mit Stundenzeilen, die
    das Feld tragen (``abdeckung_je_feld``; Lab 3 Oktober: Netzbezug nur am 01.10., die übrigen 30 Tageszeilen leer), sonst
    (Kanal-Monat ohne Stundenzeilen, Wärme/Klima) das Ende der Abdeckung der Quelle."""
    from datetime import timedelta

    eigen = (getattr(summe, "abdeckung_je_feld", None) or {}).get(_ABDECKUNG.get(k, "stunden")) \
        if k in _TAGESEBENE_BILANZ else None
    if eigen is not None:
        return datetime.combine(eigen[1], time.min) + timedelta(days=1)
    return info.abdeckung_bis


def _tage_tragen(tagesebene: dict[str, tuple[float, DatenquelleInfo]], monat_start: datetime, summe,
                 wp_von: Optional[date], wp_mengen: Optional[dict] = None, *,
                 monat_ende: Optional[datetime] = None) -> frozenset[str]:
    """Nachtrag N5: die Felder der Tagesebene, deren Tage den Monat ab seinem Ersten tragen — für sie ist der Monat die
    Summe der Tage (``merge_datenquellen(tage_tragen=…)``). Ein Feld, dessen Spur später beginnt, bleibt bei der Regel
    davor (N-472: ein Bruchstück, das die Komponenten-Werte ersetzen). Der Beginn je Leser: die Bilanz-Felder ab dem
    ersten Tag der Strom-Bilanz (bzw. dem eigenen späteren Beginn eines Basis-Zählers, ``_feld_quelle_tagesebene``),
    die Wärme/Klima-Felder ab dem ersten Tag des Wärme-Lesers — die gemeinsame Abdeckung der Herkunft gilt beiden
    zusammen und sagt das nicht. **N6 (Punkt 1):** ein Wärme/Klima-Feld trägt dazu nur, wenn Strom und Wärme seines Geräts aus
    denselben Tagen stammen (``_wp_tage_gleich``); sonst gilt für alle Größen des Geräts der Weg davor.

    **Nachtrag N7 (Q1, Nachmessung 8 S1):** ``monat_ende`` (Beginn des Folgemonats) — im **vergangenen** Monat trägt ein Feld nur,
    wenn seine Tagesspur auch bis zum Monatsletzten reicht (Ende der eigenen Abdeckung, ``info.abdeckung_bis``); sonst gilt der
    Weg wie in 4.3.2. Gemessen vorher: Netz-Zähler ohne Statistik ab Juni — Netzbezug «—» → 0,4 kWh (eine Stunde des Mai),
    Autarkie 99,9 %; Lab 3 Oktober «—» → 3,17 (nur der 01.10.); eedc hat nur den 01.06. — PV 540 → 18. Der laufende Monat
    (``monat_ende`` ``None``) bleibt, wie er ist."""
    def _ab(t: Optional[date]) -> Optional[datetime]:
        return datetime.combine(t, time.min) if t is not None else None

    bilanz_ab = _ab(getattr(summe, "erster_tag", None))
    out = set()
    for k, (_, info) in tagesebene.items():
        if monat_ende is not None and (_ende_der_spur(k, info, summe) or monat_start) < monat_ende:
            continue
        if k in _TAGESEBENE_BILANZ:
            ab = max((t for t in (bilanz_ab, info.abdeckung_von) if t is not None), default=None)
        else:
            # Wärme/Klima: der Wärme-Leser nennt nur EINEN Beginn für alle Größen eines Geräts (Strom aus der
            # Tageszeile, Wärme ggf. aus dem Kanal) — sie tragen den Monat nur, wenn auch die Strom-Bilanz der Tage
            # am Monatsersten beginnt.
            beginn = _wp_beginn(k, wp_mengen, wp_von)
            ab = None if beginn is None or bilanz_ab is None else max(_ab(beginn), bilanz_ab)
        if ab is not None and ab <= monat_start:
            out.add(k)
    return frozenset(out)


async def _tages_quote(db: AsyncSession, anlage_id: int, jahr: int, monat: int, summen: Optional[dict]) -> Optional[float]:
    """H3 (aus ``__init__`` hierher, Dateilängen-Wächter N6): der PV-Anteil der Heimladung aus der Tagesebene des Monats — dieselbe Summe wie die Monats-Fakten."""
    from backend.services.kanal.bilanz_leser import lade_monats_summen

    if summen is None:
        summen = await lade_monats_summen(db, anlage_id, von=(jahr, monat), bis=(jahr, monat))
    s = summen.get((jahr, monat))
    return s.abgeleiteter_pv_anteil if s is not None else None


async def _summen_vergangen(db: AsyncSession, anlage_id: int, jahr: int, monat: int) -> Optional[dict]:
    """Nachtrag N6 (Punkt 4, R4): die Summe der Tage eines **vergangenen** Monats, in dem die fünfte Quelle nicht gilt
    (``_summen_der_tagesebene`` ``None``) — damit er den Tagen unter derselben Bedingung folgt wie der laufende
    (``_tage_tragen``: Tage ab dem Monatsersten). Gemessen vorher: MQTT-Modul neben HA-Modul, Oktober vergangen 75,0 (die
    HA-Monatsstatistik, das MQTT-Modul fehlt) gegen Energieprofil → Monat 255,0; im laufenden Monat galten die Tage. Die
    Tagesebene zählt dort nur für die Felder, die sie trägt (Aufrufer); die Wärmepumpe liest sie im vergangenen Monat nicht
    (``lade_waerme_monatsmengen_je_geraet`` nur im laufenden Monat, wie bisher)."""
    from backend.services.kanal.bilanz_leser import lade_monats_summen

    return await lade_monats_summen(db, anlage_id, von=(jahr, monat), bis=(jahr, monat))


#: Nachtrag N6 (Punkt 2): die Geräte-Felder, aus denen ``aggregation._typ_aggregation`` einen Anlagenwert bildet, der einen
#: gespeicherten Zwischenstand ersetzt (``ersetzbar``) — je Anlagenfeld: Gerätetyp (``None``: jedes Gerät mit diesem Feld — nur
#: PV-Module und Balkonkraftwerke tragen ``pv_erzeugung_kwh``; eine Frage «liefert eine Quelle ein Gerätefeld?», keine Summe) und
#: Gerätefeld. ``ladung_kwh`` tragen auch Wallbox und E-Auto — dort zählt nur der Speicher.
_TEILE = {"pv_erzeugung_kwh": (None, "pv_erzeugung_kwh"),
          "bkw_erzeugung_kwh": ("balkonkraftwerk", "pv_erzeugung_kwh"),
          "speicher_ladung_kwh": ("speicher", "ladung_kwh"),
          "speicher_entladung_kwh": ("speicher", "entladung_kwh")}


def _zwischenstand(saved: dict, frisch: dict, tage_tragen: frozenset[str], investitionen) -> frozenset[str]:
    """Nachtrag N6 (Punkt 2, R3; BERECHNUNGEN: «im laufenden Monat schlägt … den gespeicherten Zwischenstand»): die gespeicherten
    Felder des **laufenden** Monats, deren Tage den Monat tragen und die eine frischere Quelle (Connector, MQTT, HA-Statistik)
    ersetzen würde — selbst oder über die Geräte-Felder der Aggregation. Für sie gilt die Summe der Tage statt des
    Zwischenstands (``merge_datenquellen(zwischenstand=…)``), nicht die HA-Monatsstatistik der Geräte. Gemessen vorher (Wechsel am
    15.11. «bleiben», MQTT-Modul daneben, gespeichert Modul 1 = 100): *Cockpit → Monat* 226,8 gegen die Tage 820,8. Ein
    gespeichertes Feld ohne frischere Quelle (ohne Home Assistant; die Wärmepumpe, deren Monat die HA-Statistik hier nicht
    liefert) bleibt, wie es war."""
    out = set()
    for k in tage_tragen & set(saved):
        typ, feld = _TEILE.get(k, ("", ""))
        if k in frisch or (feld and any(f"inv_{i.id}_{feld}" in frisch for i in investitionen or ()
                                        if typ is None or i.typ == typ)):
            out.add(k)
    return frozenset(out)


#: Nachtrag N7 (Q8): die gespeicherten Wärmepumpen-Summen der Anlage und das Gerätefeld der Tagesebene, aus dem sie entstehen;
#: der Kühlanteil (Teilmenge des Stroms) geht mit.
_WP_SUMMEN = {"wp_strom_kwh": "stromverbrauch_kwh", "wp_waerme_kwh": "waerme_kwh"}
_WP_MIT = ("wp_modus_kuehlen_kwh",)


def _ohne_wp_zwischenstand(saved: dict, frisch: dict, tage_tragen: frozenset[str], investitionen, jahr: int,
                           monat: int) -> dict:
    """Nachtrag N7 (Q8, Nachmessung 8 S8): eine im **laufenden** Monat gespeicherte Monatszeile ist auch für die Wärmepumpe ein
    Zwischenstand (dieselbe Regel wie ``_zwischenstand``) — mit der Bedingung aus N6 Punkt 1: jede im Monat aktive Wärmepumpe
    trägt Strom **und** Wärme aus den Tagen (beide Gerätefelder in ``tage_tragen``, also aus denselben Tagen), und eine
    frischere Quelle liefert Werte eines ihrer Gerätefelder. Dann fallen die gespeicherten Anlagen-Summen (Strom, Wärme,
    Kühlanteil) aus dem Merge, und die Summe der Tage der Geräte gilt. Gemessen vorher (F1 mit Home Assistant, Uhr 04.07.):
    gespeichert 7,2 / 21,6 neben Σ Tage 21,6 / 64,8. Sonst ``saved`` unverändert."""
    if not any(k in saved for k in _WP_SUMMEN):
        return saved
    wps = [i for i in investitionen or () if i.typ == "waermepumpe" and i.aktiv and i.ist_aktiv_im_monat(jahr, monat)]
    teile = [f"inv_{i.id}_{f}" for i in wps for f in _WP_SUMMEN.values()]
    if not wps or not all(t in tage_tragen for t in teile) or not any(t in frisch for t in teile):
        return saved
    return {k: v for k, v in saved.items() if k not in _WP_SUMMEN and k not in _WP_MIT}


async def _behaltene_werte_im_monat(db: AsyncSession, anlage_id: int, jahr: int, monat: int) -> bool:
    """Nachtrag N5 (Punkt 4): reichen behaltene Werte eines Felds («Bisherige Werte bleiben», Zeile eingefroren → HA mit
    ``ab_ts`` nach dem Monatsersten) in diesen vergangenen Monat, trägt die Tagesebene ihn — die HA-Statistik des
    zugeordneten Sensors kennt die Zeit davor nicht (Regel: der Sensor gilt ab dem ersten Wert seiner Statistik, Werte
    davor behält der Anwender). Gemessen: Lab Anl. 7/8 Oktober zeigten seit dem Vorhaben nichts (v4.3.2: 69,24 / 138,48 aus
    dem damals zugeordneten Sensor), die Tage tragen 622,08 / 414,72."""
    from backend.models.zuordnung_wechsel import ZuordnungWechsel
    from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN, ART_HA

    rows = (await db.execute(select(ZuordnungWechsel).where(and_(
        ZuordnungWechsel.anlage_id == anlage_id, ZuordnungWechsel.aufgehoben_durch.is_(None),
        ZuordnungWechsel.ab_ts > datetime(jahr, monat, 1))))).scalars().all()
    return any((r.vorher or {}).get("art") == ART_EINGEFROREN and (r.nachher or {}).get("art") == ART_HA for r in rows)
