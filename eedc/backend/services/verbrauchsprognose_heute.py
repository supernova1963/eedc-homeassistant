"""Verbrauchsprognose heute — die eine Zahl, die *Cockpit → Live* und der
HA-/MQTT-Export gemeinsam tragen (#395, OB73-gif: „Kannst Du die Prognose des
Tagesverbrauchs auch über MQTT ausgeben?").

**Was diese Zahl ist.** Die Summe des stündlichen Verbrauchsprofils, das
*Cockpit → Live* unter „Heute" als *Verbrauchsprognose* zeigt — das
**individuelle** Profil der Anlage (Werktag oder Wochenende, aus der eigenen
Historie), bei einer Wärmepumpe mit der Temperaturkorrektur aus dem Forecast.
Es ist der **Gesamt**verbrauch: Haus + Batterie + Wärmepumpe + Wallbox +
Sonstige — so steht es im Tooltip der Kachel, und so heißt es hier. Eine
Prognose nur für den Haushalt gibt es in eedc nicht; sie wäre eine zweite
Zahl, die niemand anzeigt.

**Warum ein eigener Dienst und nicht ein Griff in die Route.** Bis hierher
lebte die Profilwahl (Werktag/Wochenende, Wärmepumpen-Profil, Referenz-
temperatur) nur in ``get_live_wetter``. Der Export hätte sie ein zweites Mal
gebraucht — zwei Fassungen derselben Wahl sind die Klasse, aus der N-332
entstand (zwei „Grundlast"-Zahlen unter einem Namen). Deshalb steht die Wahl
hier **einmal**, und die Route ruft sie.

**Und für morgen** (N-591, #420): ``verbrauchsprognose_morgen`` ruft denselben
Rechenkern (``_rechne_tagesprognose``) mit der Profilwahl für den Wochentag von
morgen und den Stundentemperaturen von morgen — kein zweiter Nachbau.

⛔ **Nur aus einem individuellen Profil, nie aus dem BDEW-Standardprofil.**
Dieselbe Regel wie beim Grundlast-Sensor (N-332): Ein Modellwert, der als
Sensor in eine Automation läuft, ist die teuerste Sorte Zahl — er sieht aus
wie eine Messung und ist eine Annahme. Ohne eigene Historie gibt es hier
**keinen** Wert und damit keinen Sensor; die Anzeige zeigt in dieser Lage
das Standardprofil und **sagt es dazu** — das kann ein Sensor nicht.

⚠ **Zwei Verbrauchsprognosen gibt es im Baum**, und das ist bekannt: Diese
hier (7-Tage-Profil des Live-Pfads) und ``verbrauch_prognose_service``
(gewichtetes 8-Wochen-Profil für *Auswertungen → Prognose* und „Speicher
voll um"). Der Sensor folgt der Zahl, die der Anwender **sieht** — der
Kachel in *Cockpit → Live*. Wer beide zusammenführen will, tut das nicht
hier (Register N-392, Verdacht).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.services.live_power_service import get_live_power_service
from backend.utils.investition_filter import aktiv_jetzt

logger = logging.getLogger(__name__)


@dataclass
class ProfilWahl:
    """Das für heute gewählte Verbrauchsprofil — oder das Standardprofil."""

    ind_stunden_profil: Optional[dict] = None
    profil_typ: str = "bdew_h0"  # individuell_werktag · individuell_wochenende · bdew_h0
    profil_tage: Optional[int] = None
    profil_slots: Optional[int] = None
    wp_profil: Optional[dict] = None
    #: N-594: Warmwasser- und Kühl-Anteil des Tagtyps — **Teilmengen** von ``wp_profil`` (je Stunde ≤), vom Lerner
    #: nur geliefert, wenn die Lernwoche eine davon trägt. Sie bleiben bei der Temperaturkorrektur fest
    #: (``heizgradtage.wp_strom_skaliert``).
    wp_ww_profil: Optional[dict] = None
    wp_kuehlen_profil: Optional[dict] = None
    #: K3-6 («App: Prognose-Seiten» C3): der gelernte Anteil «Wallbox und E-Auto-Heimladung» des Tagtyps (kW je Slot) —
    #: vom Lerner nur geliefert, wenn die Lernwoche Stunden der Wallbox trägt; ``None`` sonst.
    wallbox_profil: Optional[dict] = None
    #: Heizgradtage der Lernwoche (Mittel der Tages-Heizgradtage, N-593) —
    #: bis 01.10.2026 ``referenz_temp_c`` (Mittel aller Stundentemperaturen).
    referenz_hdd_kd: Optional[float] = None
    #: Woher die History stammt, aus der das Profil gelernt wurde („ha", „mqtt").
    #: ⛔ **Nachgetragen am 2026-09-06, und das Fehlen war ein Produktionsfehler.**
    #: Beim Herausziehen dieser Funktion aus ``get_live_wetter`` (#395, `365087e4`,
    #: ausgeliefert mit v4.0.40) wanderte ``ind_profil_data`` hierher — die Route
    #: las die Variable aber weiter, und sie existierte dort nicht mehr. Ergebnis:
    #: ``NameError`` **im Antwort-Dict des Erfolgspfads**, also bei JEDEM Anwender,
    #: sobald der Wetterabruf gelang. Die Route fing ihn als
    #: ``grund="abruf_fehlgeschlagen"`` und wies damit auf den Wetterdienst,
    #: waehrend der Fehler bei uns lag.
    #: *Wer eine lokale Variable in einen Rueckgabewert verschiebt, verschiebt
    #: ALLE ihre Leser mit — auch die, die weit unten im selben Dict stehen.*
    quelle: Optional[str] = None

    @property
    def ist_individuell(self) -> bool:
        return self.profil_typ.startswith("individuell")


async def waehle_verbrauchsprofil(
    anlage: Anlage,
    db: AsyncSession,
    now: datetime,
) -> ProfilWahl:
    """Wählt das Tagesprofil (Werktag/Wochenende) samt Wärmepumpen-Anteil.

    Herausgezogen aus ``get_live_wetter`` — die Route ruft diese Funktion, der
    Export auch. ``now`` kommt vom Aufrufer: die Funktion liest keine Uhr
    (N-167 — Proben, die die echte Uhr lesen, sind vier von 24 Stunden rot).
    """
    service = get_live_power_service()
    ind_profil_data = await service.get_verbrauchsprofil(anlage, db)

    wahl = ProfilWahl()
    if not ind_profil_data:
        return wahl
    # Die Herkunft gilt fuer das gelernte Profil als Ganzes — sie steht deshalb
    # VOR der Werktag/Wochenende-Weiche und nicht in einem ihrer Zweige.
    wahl.quelle = ind_profil_data.get("quelle")

    ist_wochenende = now.weekday() >= 5
    if ist_wochenende and ind_profil_data.get("wochenende"):
        wahl.ind_stunden_profil = ind_profil_data["wochenende"]
        wahl.profil_typ = "individuell_wochenende"
        wahl.profil_tage = ind_profil_data["tage_wochenende"]
        wahl.profil_slots = ind_profil_data.get("slots_wochenende")
    elif not ist_wochenende and ind_profil_data.get("werktag"):
        wahl.ind_stunden_profil = ind_profil_data["werktag"]
        wahl.profil_typ = "individuell_werktag"
        wahl.profil_tage = ind_profil_data["tage_werktag"]
        wahl.profil_slots = ind_profil_data.get("slots_werktag")

    tagtyp = "wochenende" if ist_wochenende else "werktag"
    wahl.wp_profil = ind_profil_data.get(f"wp_{tagtyp}")
    wahl.wp_ww_profil = ind_profil_data.get(f"wp_ww_{tagtyp}")
    wahl.wp_kuehlen_profil = ind_profil_data.get(f"wp_kuehlen_{tagtyp}")
    wahl.wallbox_profil = ind_profil_data.get(f"wallbox_{tagtyp}")
    wahl.referenz_hdd_kd = ind_profil_data.get("referenz_hdd_kd")
    return wahl


@dataclass
class VerbrauchsprognoseHeute:
    """Die Tageszahl samt ihrer Grundlage — für Sensor-Attribut und Rechenweg.

    ⭐ **Die drei Stundenreihen kamen am 21.09.2026 dazu (S3/P1).** Bis dahin
    verließ nur die Tagessumme diesen Dienst — die Reihe, aus der sie gebildet
    wird, blieb in der Funktion liegen. Genau sie ist aber der Rohstoff der
    Stufe 3: die **Überschuss-Prognose je Stunde** ist die Differenz aus der
    PV-Reihe (gibt es als Attribut längst) und dieser hier, und sie ist die
    Größe, die eine Wallbox, eine Wärmepumpe und eine Speicher-Arbitrage
    brauchen und keines dieser Systeme selbst bilden kann.

    ``wp_stunden_kwh`` ist der **temperaturkorrigierte** Wärmepumpen-Anteil
    derselben Reihe (``None`` ohne WP-Profil) — er ist eine **Teilmenge** von
    ``stunden_kwh``, kein Summand daneben. ``temperatur_c`` reist mit, weil
    P8 die Stunde des Tagesmaximums braucht und ein zweiter Forecast-Abruf
    dafür weder nötig noch erlaubt wäre (derselbe Cache, dieselbe Wahrheit).
    """

    summe_kwh: float
    profil_typ: str
    profil_tage: Optional[int]
    profil_slots: Optional[int]
    #: Der Kalendertag der Prognose (ISO) — gesetzt für „morgen" (N-591), damit
    #: eine Automation nach Mitternacht einen stehengebliebenen Wert erkennt
    #: (Präzedenz N-104); `None` für „heute", dort ist der Tag die Gegenwart.
    datum: Optional[str] = None
    #: 24 Stunden-kWh (1 h × kW); Index = Stunde in der Prozesszone.
    stunden_kwh: list[float] = field(default_factory=list)
    #: derselbe Zeitraster, nur der WP-Anteil — `None` ohne WP-Profil.
    wp_stunden_kwh: Optional[list[float]] = None
    #: die Temperaturvorhersage je Stunde, so wie sie in die Korrektur ging.
    temperatur_c: list[Optional[float]] = field(default_factory=list)
    #: ⭐ **Das Stunden-LABEL je Position** (N-544, 22.09.2026) — die Zahl aus
    #: `profil[i]["zeit"]`, also die Stunde, für die der Forecast den Wert
    #: ausgibt. Bis hierher trug das Ergebnis nur **Positionslisten**, und jeder
    #: Leser musste „Position i = Stunde i" annehmen. Wer eine dieser Reihen auf
    #: eine Slot-Achse legt, braucht das Label; die Positionsannahme macht eine
    #: Aussage über die Länge des Tages, die das Label nicht macht.
    #: ⚠ **Hier stand bis 01.10.2026, an den DST-Tagen habe der Tag 23 bzw. 25
    #: Einträge.** Für OpenMeteo gemessen (historische Forecast-API, 26.10.2025
    #: und 29.03.2026, Berlin): **24** Einträge mit einer **festen** UTC-
    #: Verschiebung je Antwort — ab der Umstellung steht die Beschriftung eine
    #: Stunde neben der Wanduhr, und keine Stunde kommt doppelt. Die Regel „über
    #: die gelieferte Länge rechnen, nie auf 24 auffüllen" bleibt richtig; nur
    #: ihre Begründung war eine Annahme (N-591, Vorlage §7 N-a).
    #: Liefert eine Quelle Wanduhrzeiten (wie die Börse, `strompreis_markt_service`:
    #: „die erste gewinnt"), kommt `2` am Ende der Sommerzeit zweimal vor. Die
    #: Liste gibt dann beide wieder; welche gewinnt, entscheidet der Leser (der Fenster-Kontext
    #: nimmt die erste).
    stunden_label: list[int] = field(default_factory=list)
    #: K3-6: der gelernte Anteil «Wallbox und E-Auto-Heimladung» je Position (kWh, dasselbe Label wie ``stunden_kwh``;
    #: ein Slot ohne Wallbox-Stunde in der Lernwoche ist 0) — ``None`` ohne diesen Anteil. ⚠ Teilmenge von
    #: ``stunden_kwh``, kein Summand; kein Sensor liest ihn (Leser: ``ueberschuss_vor_dem_auto``).
    wallbox_stunden_kwh: Optional[list[float]] = None


def ueberschuss_vor_dem_auto(
    vp: Optional[VerbrauchsprognoseHeute], pv_kwh: Optional[list[float]],
) -> Optional[float]:
    """K3-6 — der erwartete Überschuss, wenn das Auto heute nicht lädt: Σ max(0; PV − max(0; Verbrauch − Wallbox-Anteil))
    je Stunde (Layer ``heute_steuern.ueberschuss_vor_dem_auto_kwh``), gepaart wie «Überschuss-Prognose heute» (Position
    ``i`` der PV-Reihe ↔ Position ``i`` der Verbrauchsreihe). ``None`` ohne Verbrauchsprognose, ohne PV-Reihe oder ohne
    gelernten Wallbox-Anteil (keine Wallbox, keine Stundenwerte der Wallbox in der Lernwoche)."""
    from backend.core.berechnungen.heute_steuern import ueberschuss_vor_dem_auto_kwh

    if vp is None or not pv_kwh or vp.wallbox_stunden_kwh is None:
        return None
    return ueberschuss_vor_dem_auto_kwh(pv_kwh, vp.stunden_kwh, vp.wallbox_stunden_kwh)


def summe_verbrauchsprofil_kwh(profil: list[dict]) -> float:
    """Σ der 24 Stunden-kW = kWh des Tages — dieselbe Rechnung wie die Kachel
    (``SolarAussicht3Tage``: ``reduce((s, v) => s + v.verbrauch_kw, 0)``)."""
    return round(sum(float(p.get("verbrauch_kw") or 0.0) for p in profil), 1)


async def verbrauchsprognose_heute(
    anlage: Anlage,
    db: AsyncSession,
    now: Optional[datetime] = None,
) -> Optional[VerbrauchsprognoseHeute]:
    """Die Verbrauchsprognose für heute — ``None``, wenn es keine eigene gibt.

    ``None`` in drei Lagen, alle drei ohne Sensor: kein Standort (kein
    Forecast, keine Temperaturkorrektur — die Anzeige zeigt dann auch
    nichts), Forecast nicht erreichbar, oder **kein individuelles Profil**
    (dann stünde nur das Standardprofil zur Verfügung, s. Modul-Docstring).

    Rechnet bitgleich den Weg der Anzeige: derselbe gecachte Forecast
    (``_lade_forecast_gecached``, gleicher Cache-Schlüssel), dieselbe
    Profilwahl, dieselbe Formel (``_berechne_verbrauchsprofil``).
    """
    if not anlage.latitude or not anlage.longitude:
        return None

    now = now or datetime.now(ZoneInfo("Europe/Berlin"))
    wahl = await waehle_verbrauchsprofil(anlage, db, now)
    if not wahl.ist_individuell:
        return None

    # Lokale Importe: die Route importiert diesen Dienst — ein Import auf
    # Modulebene wäre zirkulär. Dieselbe Bauform wie `_helpers._get_wetter_ist`.
    from backend.api.routes.live_wetter import (
        _get_pv_orientierungsgruppen,
        _lade_forecast_gecached,
        live_wetter_cache_key,
    )

    pv_result = await db.execute(
        select(Investition).where(
            Investition.anlage_id == anlage.id,
            Investition.typ.in_(["pv-module", "balkonkraftwerk"]),
            aktiv_jetzt(),
        )
    )
    gruppen = _get_pv_orientierungsgruppen(list(pv_result.scalars().all()))
    kwp = sum(g["kwp"] for g in gruppen) if gruppen else (anlage.leistung_kwp or 10.0)
    wetter_modell_key = getattr(anlage, "wetter_modell", "auto") or "auto"
    cache_key = live_wetter_cache_key(
        anlage.latitude, anlage.longitude, gruppen, wetter_modell_key
    )

    try:
        geladen = await _lade_forecast_gecached(anlage, gruppen, cache_key)
    except Exception as e:  # noqa: BLE001 — der Export darf am Wetter nicht sterben
        logger.debug("Verbrauchsprognose heute: Forecast nicht verfügbar (%s)", e)
        return None
    if geladen is None:
        return None
    data, _multi_gti, _vollstaendig = geladen
    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [None] * len(times))

    # Für das Verbrauchsprofil zählt allein die Temperatur je Stunde (Wärme-
    # pumpen-Korrektur). GTI/GHI bleiben bewusst leer — der PV-Anteil dieser
    # Rechnung ist hier nicht die Frage und hat mit dem Kanon seine eigene SoT.
    stunden = [
        {"zeit": f"{int(t[11:13]):02d}:00", "temperatur_c": temps[i] if i < len(temps) else None}
        for i, t in enumerate(times)
    ]
    return _rechne_tagesprognose(wahl, stunden, kwp)


def _stundenwert(profil: Optional[dict], h: int) -> float:
    """Wert der Stunde ``h`` eines gelernten Profils — Schlüssel ``int`` oder ``str`` (Cache/JSON), fehlend ⇒ 0."""
    if not profil:
        return 0.0
    return float(profil.get(h, profil.get(str(h), 0.0)) or 0.0)


def _rechne_tagesprognose(
    wahl: ProfilWahl,
    stunden: list[dict],
    kwp: float,
    datum: Optional[str] = None,
) -> Optional[VerbrauchsprognoseHeute]:
    """Der Rechenkern von heute UND morgen (N-591): Profil, WP-Reihe, Summe.

    Herausgezogen aus ``verbrauchsprognose_heute``, damit „morgen" nicht eine
    zweite Fassung derselben Rechnung wird — beide Tage unterscheiden sich nur
    in der Profilwahl (Wochentag) und in den Stundentemperaturen, die sie
    hereinreichen. ``stunden`` sind die Stunden **eines** Tages
    (``[{"zeit": "HH:00", "temperatur_c": …}]``); GTI/GHI bleiben leer, der
    PV-Anteil dieser Rechnung ist hier nicht die Frage.
    """
    # Lokaler Import: die Route importiert diesen Dienst (zirkulär).
    from backend.api.routes.live_wetter import _berechne_verbrauchsprofil

    profil, _pv, _grundlast, _ist_ind = _berechne_verbrauchsprofil(
        stunden, kwp, individuelles_profil=wahl.ind_stunden_profil,
        wp_profil=wahl.wp_profil, referenz_hdd_kd=wahl.referenz_hdd_kd,
        wp_ww_profil=wahl.wp_ww_profil, wp_kuehlen_profil=wahl.wp_kuehlen_profil,
    )
    if not profil:
        return None

    # ── Die Reihen, aus denen die Summe entsteht (S3/P1) ────────────────────
    #
    # ⚠ **Die Länge ist die des Forecasts, nicht 24.** Wer hier auf 24
    # auffüllt oder kürzt, erfindet eine Stunde oder verliert eine; die
    # Aufrufer rechnen über die Länge. ⚠ Die frühere Begründung („am Ende der
    # Sommerzeit hat ein Tag 23 oder 25 Stunden") ist am 01.10.2026 gemessen
    # widerlegt (Vorlage N-591 §2/§7 N-a): Open-Meteo liefert mit
    # `timezone=Europe/Berlin` auch an beiden Umstellungstagen **24** Werte mit
    # einem für die ganze Antwort festen `utc_offset_seconds` — ab der
    # Umstellung steht jede Beschriftung eine Stunde neben der Wanduhr. Die
    # Regel bleibt trotzdem richtig: eedc nimmt, was geliefert wird.
    temperaturen = [s.get("temperatur_c") for s in stunden]
    wp_reihe: Optional[list[float]] = None
    if wahl.wp_profil and wahl.referenz_hdd_kd is not None:
        # ⛔ **Dieselbe Skalierung wie in `_berechne_verbrauchsprofil`, und
        # zwar aus demselben Layer-Helfer** (`wp_tagesfaktor`, N-593: EIN
        # Faktor je Tag aus dem Tagesmittel, gleich für alle Stunden). Ein
        # eigener Faktor hier hiesse: die Kachel in Cockpit → Live und das
        # Heizfenster-Attribut daneben nennen verschiedene Heizstrom-Mengen
        # für dieselbe Stunde. Eine Stunde ohne Temperatur bleibt unkorrigiert
        # — dieselbe Regel wie dort. N-594: skaliert wird nur der
        # wetterabhängige Teil (`wp_strom_skaliert`, ebenfalls aus dem Layer).
        from backend.core.berechnungen.heizgradtage import wp_strom_skaliert, wp_tagesfaktor

        faktor = wp_tagesfaktor(wahl.referenz_hdd_kd, temperaturen)
        wp_reihe = []
        for i, eintrag in enumerate(profil):
            h = int(eintrag["zeit"].split(":")[0])
            roh = _stundenwert(wahl.wp_profil, h)
            temp = temperaturen[i] if i < len(temperaturen) else None
            wp_reihe.append(round(wp_strom_skaliert(
                roh, faktor if temp is not None else 1.0, wahl.referenz_hdd_kd,
                warmwasser_kw=_stundenwert(wahl.wp_ww_profil, h),
                kuehlen_kw=_stundenwert(wahl.wp_kuehlen_profil, h),
            ), 2))

    return VerbrauchsprognoseHeute(
        datum=datum,
        summe_kwh=summe_verbrauchsprofil_kwh(profil),
        profil_typ=wahl.profil_typ,
        profil_tage=wahl.profil_tage,
        profil_slots=wahl.profil_slots,
        stunden_kwh=[round(float(p.get("verbrauch_kw") or 0.0), 2) for p in profil],
        wp_stunden_kwh=wp_reihe,
        temperatur_c=temperaturen[:len(profil)],
        # N-544: dasselbe Label, das `_berechne_verbrauchsprofil` intern zum
        # Nachschlagen im individuellen Profil benutzt (`live_wetter.py`:
        # `h = int(s["zeit"].split(":")[0])`). Es hier mitzugeben ist die einzige
        # Stelle, an der es entstehen kann — der Forecast-Zeitstempel verlässt
        # den Dienst sonst nicht.
        stunden_label=[int(p["zeit"].split(":")[0]) for p in profil],
        # K3-6: der Wallbox-Anteil nach demselben Label wie die Verbrauchsreihe (``_stundenwert``: fehlender Slot ⇒ 0).
        wallbox_stunden_kwh=(
            [round(_stundenwert(wahl.wallbox_profil, int(p["zeit"].split(":")[0])), 2) for p in profil]
            if wahl.wallbox_profil else None
        ),
    )


async def verbrauchsprognose_morgen(
    anlage: Anlage,
    db: AsyncSession,
    now: Optional[datetime] = None,
    skip_jitter: bool = False,
) -> Optional[VerbrauchsprognoseHeute]:
    """Die Verbrauchsprognose für **morgen** — dieselbe Rechnung wie „heute" (N-591).

    *„Wer die Batterie zur günstigsten Stunde so laden will, dass sie über die
    Nacht reicht, kennt nur den Verbrauch bis Mitternacht"* (#420, OB73-gif).
    Modell (a), Entscheid Gernot 01.10.2026: das individuelle Profil der
    Anlage, der Wärmepumpen-Anteil mit der Temperaturvorhersage von morgen.

    * **Profilwahl:** der Wochentag von **morgen** entscheidet (Freitag ⇒
      Wochenend-Profil für Samstag). Gelernt bleibt das Profil der letzten
      7 Tage — dasselbe wie für heute.
    * **Temperaturen:** aus dem Abruf, den der Prognose-Kanon ohnehin macht
      (``solar_forecast_service.stunden_temperatur_tag`` mit Neigung/
      Ausrichtung der stärksten Kanon-Orientierungsgruppe ⇒ Cache-Treffer).
      ⛔ Nicht über ``_lade_forecast_gecached``: der Live-Abruf holt mit
      ``forecast_days: 1`` nur heute, und ihn zu verlängern änderte Route,
      Multi-String-Abruf und Cache-Inhalt mit.
    * **Länge:** so viele Stunden, wie der Forecast für morgen hat — nie
      aufgefüllt, nie gekürzt.

    ``None`` (kein Sensor) ohne Standort, ohne individuelles Profil für den
    Tagestyp von morgen (N-332 — nie BDEW), ohne erreichbaren Forecast oder
    ohne einen einzigen Eintrag für morgen (ADR-002/P4).
    """
    if not anlage.latitude or not anlage.longitude:
        return None

    now = now or datetime.now(ZoneInfo("Europe/Berlin"))
    morgen = now + timedelta(days=1)
    wahl = await waehle_verbrauchsprofil(anlage, db, morgen)
    if not wahl.ist_individuell:
        return None

    from backend.services import solar_forecast_service as sfs
    from backend.services.prognose_kanon import KANON_MIN_DAYS, pv_invs_im_horizont
    from backend.services.pv_orientation import orientierungs_gruppen

    # Die Gruppen so, wie der Kanon sie für seinen Fan-out bildet
    # (`kanon_tagesprognose`: Horizont heute … heute + days − 1, days = 4 im
    # Export) — die stärkste zuerst. Ohne Gruppe 35°/Süd wie der Kanon.
    heute = now.date()
    invs = await pv_invs_im_horizont(
        db, anlage, heute, heute + timedelta(days=KANON_MIN_DAYS - 1)
    )
    gruppen = orientierungs_gruppen(invs)
    neigung, ausrichtung = (
        (gruppen[0].neigung, gruppen[0].ausrichtung) if gruppen else (35, 0)
    )
    kwp = sum(g.kwp for g in gruppen) if gruppen else (anlage.leistung_kwp or 10.0)
    wetter_modell = getattr(anlage, "wetter_modell", None) or "auto"

    tag = morgen.date().isoformat()
    try:
        stunden = await sfs.stunden_temperatur_tag(
            anlage.latitude, anlage.longitude, neigung, ausrichtung, tag,
            wetter_modell=wetter_modell, skip_jitter=skip_jitter,
        )
    except Exception as e:  # noqa: BLE001 — der Export darf am Wetter nicht sterben
        logger.debug("Verbrauchsprognose morgen: Forecast nicht verfügbar (%s)", e)
        return None
    if not stunden:
        return None

    return _rechne_tagesprognose(wahl, stunden, kwp, datum=tag)
