"""
Open-Meteo Solar Forecast Service

Bietet direkte PV-Ertragsprognosen basierend auf:
- Global Tilted Irradiance (GTI) - Strahlung auf geneigter Fläche
- Anlagenleistung, Neigung, Ausrichtung
- Temperaturkorrektur

Vorteile gegenüber Standard Open-Meteo:
- GTI-Berechnung integriert (tilt/azimuth Parameter)
- Optimiert für PV-Anwendungen
- Bis 16 Tage Prognose

API-Dokumentation: https://open-meteo.com/en/docs
"""

import asyncio
import logging
import random
from datetime import date, datetime
from math import acos, cos, degrees, radians, sin, tan
from typing import Optional, List

from backend.services.wetter.utils import wetter_symbol_aus_tag
from backend.services.wetter.cache import (
    snapshot_days,
    _cache_get, _cache_set, _error_cache_check, _error_cache_set,
    FORECAST_CACHE_TTL, JITTER_MAX_SECONDS,
    ERROR_TTL_RATE_LIMIT, ERROR_TTL_SERVER_ERROR, ERROR_TTL_NETWORK,
)
from backend.services.wetter.models import WETTER_MODELLE, MODELL_ANZEIGE


from dataclasses import dataclass, field, replace
from zoneinfo import ZoneInfo

import httpx

from backend.core.berechnungen.slot_konvention import openmeteo_preceding_hour_slot
from backend.core.config import settings
from backend.services.pv_orientation import DEFAULT_SYSTEM_LOSSES

logger = logging.getLogger(__name__)

# Konstanten
OPEN_METEO_FORECAST_URL = settings.open_meteo_solar_api_url
MJ_TO_KWH = 1 / 3.6  # 1 MJ = 0.2778 kWh
SECONDS_TO_HOURS = 1 / 3600

# Korrekturfaktoren (DEFAULT_SYSTEM_LOSSES: zentral in pv_orientation.py)
TEMP_COEFFICIENT = 0.004  # -0.4%/°C über 25°C (typisch für Silizium)
SNOW_LOSS_FACTOR = 0.1  # 10% Verlust bei Schnee
#: Ersatzweg eines Prognose-Tags ohne Stundenwerte (``_prognose_tag``): GTI ≈ GHI × 1,1 — «~10 % mehr durch optimale
#: Neigung». Eine **Annahme** (Päckchen Z2, 9.11.2026 benannt; BERECHNUNGEN §4.1): sie kennt weder Neigung noch
#: Ausrichtung der Anlage und gilt nur, wenn die stündliche Rechnung keinen Ertrag ergab.
GTI_AUS_GHI_FAKTOR = 1.1

# Timezone für Solar-Noon-Berechnung
_BERLIN_TZ = ZoneInfo("Europe/Berlin")

# WETTER_MODELLE und MODELL_ANZEIGE werden aus wetter.models importiert


def _solar_noon_hour(datum: str, longitude: float) -> float:
    """
    Berechnet Solar Noon in lokaler Stunde (Europe/Berlin).

    Nutzt die Equation of Time (Spencer, 1971) — genau auf ~2 Minuten.

    Args:
        datum: Datum als ISO-String (YYYY-MM-DD)
        longitude: Längengrad des Standorts

    Returns:
        Solar Noon als float (z.B. 12.4 = 12:24)
    """
    d = date.fromisoformat(datum)
    # CET (+1) oder CEST (+2)?
    tz_offset = datetime(d.year, d.month, d.day, 12, tzinfo=_BERLIN_TZ).utcoffset()
    tz_hours = tz_offset.total_seconds() / 3600 if tz_offset else 1.0

    # Equation of Time (Spencer, 1971)
    day_of_year = d.timetuple().tm_yday
    B = radians(360 / 365 * (day_of_year - 81))
    EoT_minutes = 9.87 * sin(2 * B) - 7.53 * cos(B) - 1.5 * sin(B)

    # Solar Noon = 12:00 UTC - EoT + Längengradkorrektur, dann in lokale Zeit
    # Referenzmeridian = tz_hours * 15° (CET=15°, CEST=30°)
    timezone_meridian = tz_hours * 15
    solar_noon = 12.0 - EoT_minutes / 60 + (timezone_meridian - longitude) / 15

    return solar_noon


def sonnenauf_unter_stunde(
    datum: str, latitude: float, longitude: float
) -> tuple[float, float]:
    """Sonnenauf- und -untergang als lokale Stunde (Europe/Berlin, float).

    Konsistent zu :func:`_solar_noon_hour` (gleiche Solar-Noon-Basis). Der halbe
    Tagbogen folgt aus dem Stundenwinkel ``H = arccos(-tan φ · tan δ)`` mit der
    Sonnendeklination δ (Cooper, 1969). Damit wandert das Tag-Fenster
    saisonal — ohne externen Abruf, rein deterministisch.

    Polarnähe: geht die Sonne nicht auf, sind beide Werte = Solar Noon (kein
    Tag-Fenster); geht sie nicht unter, ist das Fenster (0, 24).

    Args:
        datum: ISO-Datum (YYYY-MM-DD).
        latitude: Breitengrad des Standorts.
        longitude: Längengrad des Standorts.

    Returns:
        (sonnenaufgang_stunde, sonnenuntergang_stunde) als float.
    """
    d = date.fromisoformat(datum)
    noon = _solar_noon_hour(datum, longitude)
    decl = radians(23.45) * sin(radians(360 / 365 * (d.timetuple().tm_yday - 81)))
    cos_h = -tan(radians(latitude)) * tan(decl)
    if cos_h >= 1.0:   # Polarnacht — Sonne bleibt unter dem Horizont
        return (noon, noon)
    if cos_h <= -1.0:  # Polartag — Sonne bleibt über dem Horizont
        return (0.0, 24.0)
    halber_tagbogen_h = degrees(acos(cos_h)) / 15.0
    return (noon - halber_tagbogen_h, noon + halber_tagbogen_h)


def sonnenfenster_der_anlage(latitude: Optional[float], longitude: Optional[float]):
    """``Datum → (Sonnenauf, -untergang)`` am Ort der Anlage für ``core.berechnungen.spannen`` (PR-2), oder ``None``
    ohne Koordinaten — dann gilt dort jede Stunde als Stunde mit Sonne."""
    if latitude is None or longitude is None:
        return None
    return lambda tag: sonnenauf_unter_stunde(tag.isoformat(), latitude, longitude)


@dataclass
class PVStringConfig:
    """Konfiguration eines PV-Strings."""
    name: str
    kwp: float
    neigung: int  # 0-90°
    ausrichtung: int  # -180 bis 180° (0=Süd, -90=Ost, 90=West, 180=Nord)


@dataclass
class SolarPrognoseTag:
    """Prognose für einen Tag."""
    datum: str
    pv_ertrag_kwh: float
    gti_kwh_m2: float  # Global Tilted Irradiance
    ghi_kwh_m2: float  # Global Horizontal Irradiance (zum Vergleich)
    sonnenstunden: float
    temperatur_max_c: Optional[float]
    temperatur_min_c: Optional[float]
    bewoelkung_prozent: Optional[int]
    niederschlag_mm: Optional[float]
    schnee_cm: Optional[float]
    wetter_symbol: str = "unknown"
    pv_ertrag_morgens_kwh: Optional[float] = None   # vor 12:00
    pv_ertrag_nachmittags_kwh: Optional[float] = None  # ab 12:00
    datenquelle: str = "best_match"  # Welches Wettermodell die Daten lieferte
    stunden_kw: Optional[List[float]] = None  # 24 Werte (kW pro Stunde), für Tagesprognose
    # Stündliche Wetterdaten je Backward-Slot — für die Korrekturprofil-Kaskade
    # (klassifiziere_stunde) im Export-/Day+1–3-Pfad. Defaults None: Leser
    # müssen fehlende Felder tolerieren (alte Cache-Einträge enthalten den
    # stündlichen weather_code nicht — Versions-Skew-Leitplanke).
    stunden_bewoelkung: Optional[List[Optional[float]]] = None
    stunden_niederschlag: Optional[List[Optional[float]]] = None
    stunden_wetter_code: Optional[List[Optional[int]]] = None


@dataclass
class SolarPrognoseResponse:
    """Vollständige Solar-Prognose."""
    anlage_id: Optional[int]
    kwp_gesamt: float
    neigung: int
    ausrichtung: int
    system_losses_prozent: float
    prognose_zeitraum: dict
    summe_kwh: float
    durchschnitt_kwh_tag: float
    tageswerte: List[SolarPrognoseTag]
    string_prognosen: Optional[List[dict]]  # Pro String, falls mehrere
    datenquelle: str
    abgerufen_am: str


def azimuth_to_openmeteo(ausrichtung_grad: int) -> int:
    """
    Konvertiert Ausrichtung in Open-Meteo Format.

    EEDC/PVGIS:  0=Süd, -90=Ost, 90=West, 180/-180=Nord
    Open-Meteo:  0=Süd, -90=Ost, 90=West, 180=Nord

    Gleiche Konvention - keine Umrechnung nötig!
    """
    return ausrichtung_grad


async def fetch_gti_forecast(
    latitude: float,
    longitude: float,
    neigung: int = 35,
    ausrichtung: int = 0,
    days: int = 7,
    timeout: float = 30.0,
    model: Optional[str] = None,
    skip_jitter: bool = False,
) -> Optional[dict]:
    """
    Ruft GTI-Prognose (Global Tilted Irradiance) von Open-Meteo ab.

    GTI = Strahlung auf geneigter Fläche, optimiert für PV-Module.

    Args:
        latitude: Breitengrad
        longitude: Längengrad
        neigung: Modulneigung in Grad (0=horizontal, 90=vertikal)
        ausrichtung: Azimut in Grad (0=Süd, -90=Ost, 90=West)
        days: Anzahl Vorhersagetage (max 16)
        timeout: Timeout in Sekunden

    Returns:
        dict mit stündlichen GTI-Werten und Wetterdaten oder None
    """
    if not settings.open_meteo_solar_enabled:
        logger.debug("Open-Meteo Solar ist deaktiviert")
        return None

    days = min(days, 16)  # API-Maximum

    # E15: abgerufen und gecacht wird IMMER der volle Snapshot des Modells (das
    # Ergebnis ist ein echtes Präfix), zugeschnitten wird lokal in
    # `get_solar_prognose`. Sonst hat jeder Horizont seinen eigenen Cache-
    # Eintrag und damit seinen eigenen Snapshot desselben Tages (N20/N33) —
    # Begründung am SoT: `services/wetter/cache.snapshot_days`.
    abruf_days = snapshot_days(model)

    # Cache prüfen (GTI-Forecast → 60 Min TTL)
    model_key = model or "auto"
    cache_key = (
        f"gti:{latitude:.2f}:{longitude:.2f}:{neigung}:{ausrichtung}"
        f":{abruf_days}:{model_key}"
    )
    cached = _cache_get(cache_key)
    if cached is not None:
        logger.debug(f"Open-Meteo Solar: Cache-Hit ({abruf_days} Tage, {model_key})")
        return cached

    # Negative Cache: kürzlich fehlgeschlagen → API-Call überspringen
    if _error_cache_check(cache_key):
        logger.debug(
            f"Open-Meteo Solar: Negative-Cache-Hit ({abruf_days} Tage, {model_key})"
        )
        return None

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join([
            "global_tilted_irradiance",
            "shortwave_radiation",  # GHI zum Vergleich
            "direct_radiation",
            "diffuse_radiation",
            "temperature_2m",
            "cloud_cover",
            "precipitation",
            "snowfall",
            "sunshine_duration",
            "weather_code",  # für klassifiziere_stunde (Kaskaden-Parität zum Live-Pfad)
        ]),
        "daily": ",".join([
            "shortwave_radiation_sum",
            "sunshine_duration",
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_sum",
            "snowfall_sum",
            "weather_code",
        ]),
        "tilt": neigung,
        "azimuth": azimuth_to_openmeteo(ausrichtung),
        "timezone": "Europe/Berlin",
        "forecast_days": abruf_days,
    }

    if model is not None:
        params["models"] = model

    # Random-Jitter vor API-Call (entfällt bei Prefetch)
    if not skip_jitter:
        await asyncio.sleep(random.uniform(1, JITTER_MAX_SECONDS))

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(OPEN_METEO_FORECAST_URL, params=params)
            response.raise_for_status()
            data = response.json()

            model_info = f", Modell={model}" if model else ""
            logger.info(
                f"Open-Meteo Solar: {abruf_days} Tage @ ({latitude}, {longitude}), "
                f"Neigung={neigung}°, Azimut={ausrichtung}°{model_info}"
                f" (Anfrage: {days} Tage)"
            )

            _cache_set(cache_key, data, FORECAST_CACHE_TTL)
            return data

    except httpx.TimeoutException:
        logger.error("Open-Meteo Solar: Timeout")
        _error_cache_set(cache_key, ERROR_TTL_NETWORK)
        return None
    except httpx.HTTPStatusError as e:
        status = e.response.status_code
        ttl = ERROR_TTL_RATE_LIMIT if status == 429 else ERROR_TTL_SERVER_ERROR
        logger.error(f"Open-Meteo Solar: HTTP-Fehler {status}")
        _error_cache_set(cache_key, ttl)
        return None
    except Exception as e:
        logger.error(f"Open-Meteo Solar: Fehler: {type(e).__name__}: {e}")
        _error_cache_set(cache_key, ERROR_TTL_NETWORK)
        return None


def _temperaturen_des_tages(data: Optional[dict], tag: str) -> list[dict]:
    """Die Stundeneinträge einer Antwort für ``tag`` (``YYYY-MM-DD``) — in
    gelieferter Reihenfolge, ohne Auffüllen und ohne Kürzen (N-591)."""
    hourly = (data or {}).get("hourly") or {}
    zeiten = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    return [
        {"zeit": f"{int(ts[11:13]):02d}:00", "temperatur_c": temps[i] if i < len(temps) else None}
        for i, ts in enumerate(zeiten)
        if ts[:10] == tag
    ]


async def stunden_temperatur_tag(
    latitude: float,
    longitude: float,
    neigung: int,
    ausrichtung: int,
    tag: str,
    wetter_modell: str = "auto",
    skip_jitter: bool = False,
) -> Optional[list[dict]]:
    """Die stündliche Temperaturvorhersage eines Tages — für die
    Verbrauchsprognose von morgen (N-591).

    **Kein eigener Abruf, kein eigener Cache-Eintrag.** Gelesen wird die
    Antwort von ``fetch_gti_forecast``, die der Prognose-Kanon für seine
    Orientierungsgruppen ohnehin holt (E15: ``days`` hängt am Modell, nicht am
    Aufrufer). Der Aufrufer übergibt deshalb Neigung/Ausrichtung der
    **stärksten Orientierungsgruppe des Kanons** — nur so trifft der Abruf
    dessen Eintrag. Die Temperatur selbst hängt nicht von der Dachfläche ab.

    ⚠ **Warum nicht ``get_solar_prognose``:** dessen Parser hält je Tag nur
    Höchst- und Tiefsttemperatur (``SolarPrognoseTag.temperatur_max_c``/
    ``_min_c``) — die Wärmepumpen-Korrektur braucht das Tagesmittel aus den
    Stunden (KONZEPT-EEDC-AT-HA §12: „Prognose-Parser hält je Tag nur die
    Höchsttemperatur").

    **Modell der Anlage zuerst, best_match bei Lücken** (F-36-Regel, wie
    ``_merge_nach_abdeckung``): fehlt im gewählten Modell für ``tag`` auch nur
    eine Stundentemperatur, wird best_match gefragt und gewinnt, wenn es
    **mehr** Stunden trägt; bei Gleichstand bleibt das gewählte Modell.

    Returns:
        ``[{"zeit": "HH:00", "temperatur_c": float|None}, …]`` — so viele
        Einträge, wie die Antwort für ``tag`` hat (nie auf 24 aufgefüllt oder
        gekürzt), oder ``None``, wenn es keine gibt.
    """
    model_name, _ = WETTER_MODELLE.get(wetter_modell, (None, 16))

    def _abdeckung(eintraege: list[dict]) -> int:
        return sum(1 for e in eintraege if e["temperatur_c"] is not None)

    eintraege: list[dict] = []
    if model_name is not None:
        data = await fetch_gti_forecast(
            latitude, longitude, neigung, ausrichtung, 2,
            model=model_name, skip_jitter=skip_jitter,
        )
        eintraege = _temperaturen_des_tages(data, tag)

    if not eintraege or _abdeckung(eintraege) < len(eintraege):
        fallback = _temperaturen_des_tages(
            await fetch_gti_forecast(
                latitude, longitude, neigung, ausrichtung, 2,
                model=None, skip_jitter=skip_jitter,
            ),
            tag,
        )
        if (not eintraege and fallback) or _abdeckung(fallback) > _abdeckung(eintraege):
            eintraege = fallback

    return eintraege or None


def berechne_pv_ertrag(
    gti_wh_m2: float,
    kwp: float,
    temperatur_c: Optional[float] = None,
    system_losses: float = DEFAULT_SYSTEM_LOSSES,
    schnee_cm: Optional[float] = None
) -> float:
    """
    Berechnet PV-Ertrag aus GTI.

    Formel:
    Ertrag = GTI [kWh/m²] × kWp × (1 - Systemverluste) × Temperaturkorrektur × Schneekorrektur

    Die Formel basiert darauf, dass 1 kWp unter STC (1000 W/m² Einstrahlung)
    1 kW Leistung produziert. Bei GTI in kWh/m² pro Stunde:
    Ertrag [kWh] = GTI [kWh/m²] × kWp

    Args:
        gti_wh_m2: Global Tilted Irradiance in Wh/m² (stündlich = W/m² für 1h)
        kwp: Anlagenleistung in kWp
        temperatur_c: Lufttemperatur in °C
        system_losses: Systemverluste (0-1)
        schnee_cm: Schneehöhe für Schnee-Verlustabschätzung

    Returns:
        Ertrag in kWh
    """
    if gti_wh_m2 <= 0 or kwp <= 0:
        return 0.0

    # GTI von Wh/m² in kWh/m² umrechnen
    # WICHTIG: Stündliche Werte sind in W/m², was für 1 Stunde = Wh/m² entspricht
    gti_kwh_m2 = gti_wh_m2 / 1000.0

    # Basis-Ertrag: GTI [kWh/m²] × kWp × (1 - Verluste)
    # Bei STC (1 kWh/m² = 1000 Wh/m²) produziert 1 kWp genau 1 kWh
    ertrag = gti_kwh_m2 * kwp * (1 - system_losses)

    # Temperaturkorrektur (Module werden ~25-30°C wärmer als Luft bei voller Sonne)
    if temperatur_c is not None:
        # Modultemperatur schätzen: Lufttemp + Aufheizung durch Einstrahlung
        # Bei niedriger Einstrahlung weniger Aufheizung
        aufheizung = min(25, gti_wh_m2 / 40)  # ~25°C bei 1000 W/m²
        modul_temp = temperatur_c + aufheizung
        if modul_temp > 25:
            temp_verlust = (modul_temp - 25) * TEMP_COEFFICIENT
            ertrag *= (1 - temp_verlust)

    # Schneeverlust (vereinfacht)
    if schnee_cm is not None and schnee_cm > 0:
        # Bei leichtem Schnee rutscht er ab, bei viel Schnee bedeckt er die Module
        if schnee_cm > 5:
            ertrag *= (1 - SNOW_LOSS_FACTOR)

    return max(0, ertrag)


def _auf_horizont_kuerzen(
    prognose: Optional[SolarPrognoseResponse], days: int
) -> Optional[SolarPrognoseResponse]:
    """Schneidet eine Prognose auf die ersten ``days`` Tage zu (Gegenstück zu E15).

    Seit ``fetch_gti_forecast`` immer den vollen Modell-Snapshot abruft (EIN
    Cache-Eintrag je Standort/Modell statt einem je Horizont), liefert
    ``_build_prognose`` mehr Tage, als der Aufrufer angefragt hat. Hier fällt
    der Überhang wieder weg — **rein als Präfix**: die Tageswerte selbst sind
    unberührt, nur die Aggregate darüber werden über den verbliebenen Ausschnitt
    neu gebildet. Für jeden Aufrufer sieht die Antwort damit exakt so aus wie
    vor der Vereinheitlichung.
    """
    if prognose is None or len(prognose.tageswerte) <= days:
        return prognose

    tageswerte = prognose.tageswerte[:days]
    summe = sum(t.pv_ertrag_kwh for t in tageswerte)
    return replace(
        prognose,
        tageswerte=tageswerte,
        prognose_zeitraum={
            "von": tageswerte[0].datum,
            "bis": tageswerte[-1].datum,
        },
        summe_kwh=round(summe, 1),
        durchschnitt_kwh_tag=round(summe / len(tageswerte), 2),
    )


async def get_solar_prognose(
    latitude: float,
    longitude: float,
    kwp: float,
    neigung: int = 35,
    ausrichtung: int = 0,
    days: int = 7,
    system_losses: float = DEFAULT_SYSTEM_LOSSES,
    wetter_modell: str = "auto",
    skip_jitter: bool = False,
) -> Optional[SolarPrognoseResponse]:
    """PV-Ertragsprognose (GTI) über genau ``days`` Tage.

    Dünner Zuschnitt über ``_solar_prognose_snapshot``: der Abruf darunter holt
    immer den vollen Modell-Snapshot (E15, siehe ``cache.snapshot_days``), diese
    Funktion gibt daraus den angefragten Horizont zurück.
    """
    return _auf_horizont_kuerzen(
        await _solar_prognose_snapshot(
            latitude, longitude, kwp, neigung, ausrichtung, days,
            system_losses, wetter_modell, skip_jitter,
        ),
        days,
    )


def _hat_nutzbares_gti(data: Optional[dict]) -> bool:
    """Trägt die Antwort überhaupt einen GTI-Wert? (A30)

    Ein Wettermodell kann bei Open-Meteo mit HTTP 200 antworten und trotzdem
    für JEDE Stunde ``null`` liefern — dann rechnet ``_build_prognose`` einen
    0-kWh-Tag, der wie eine Prognose aussieht, aber keine ist. Am 2026-07-28
    gemessen für ``ecmwf_ifs04`` (München, 3 Tage): 0 von 72 Stundenwerten
    gesetzt, auch ``temperature_2m`` und ``shortwave_radiation_sum`` leer — das
    Modell läuft bei Open-Meteo nicht mehr, der Name wird aber weiter
    akzeptiert. Ein leeres Ergebnis ist deshalb wie „kein Ergebnis" zu
    behandeln, damit die bestehende best_match-Kaskade greift.
    """
    if not data:
        return False
    werte = (data.get("hourly") or {}).get("global_tilted_irradiance") or []
    return any(v is not None for v in werte)


def _gti_abdeckung_je_tag(data: Optional[dict]) -> dict[str, int]:
    """Wie viele Stunden je Tag überhaupt einen GTI-Wert tragen (F-36).

    Dieselbe Frage wie ``_hat_nutzbares_gti``, nur eine Ebene tiefer: dort
    „trägt die **Antwort** einen Wert", hier „trägt der **Tag** welche". Die
    obere Frage reicht nicht, weil ein Modell mitten in einem Tag enden kann —
    die Antwort ist dann nutzbar, der letzte Tag aber nicht.

    **Der Anlass** (Gernot, 2026-08-18, seine eigene Anlage): *Cockpit → Live*
    zeigte für den Folgetag **0,3 kWh** und eine Temperatur von „—", zwischen
    12,4 kWh davor und 62,6 kWh danach. Am Modell gemessen (``models=icon_d2``,
    48 h): der letzte GTI- **und** Temperaturwert stand auf ``19.08. 08:00``,
    danach ``None`` — 15 Stunden fehlten, darunter der gesamte Ertragszeitraum.
    Das war keine Wetterlage, das war der Modellhorizont.

    ⚑ **Die Lücke war bekannt und wurde umgangen statt geschlossen.** Der
    Docstring von ``wetter/cache.snapshot_days`` beschreibt sie seit dem
    2026-07-28 wörtlich: die Kaskade bilde ``primary_dates`` aus der
    Primär-Antwort und lasse den Fallback „nur die FEHLENDEN Tage auffüllen".
    Die damalige Antwort darauf war, das Abruf-Fenster auf den Modellhorizont
    zu begrenzen (``min(16, max_je_modell)``). Das beseitigt die **ganz
    leeren** Tage jenseits des Horizonts — den **angeschnittenen Tag am Rand**
    des Horizonts lässt es stehen, denn der liegt ja im Fenster. Genau er ist
    hier der Fall: bei ``icon_d2`` (2 Tage) ist es der zweite.

    Gezählt werden Stunden mit einem Wert, nicht Stunden mit Ertrag: nachts ist
    GTI ``0.0`` und damit **vorhanden**. Ein vollständiger Tag hat 24.
    """
    if not data:
        return {}
    hourly = data.get("hourly") or {}
    zeiten = hourly.get("time") or []
    werte = hourly.get("global_tilted_irradiance") or []
    abdeckung: dict[str, int] = {}
    for i, ts in enumerate(zeiten):
        tag = ts[:10]
        abdeckung.setdefault(tag, 0)
        if i < len(werte) and werte[i] is not None:
            abdeckung[tag] += 1
    return abdeckung


def _merge_nach_abdeckung(
    primary_prognose: SolarPrognoseResponse,
    fallback_prognose: SolarPrognoseResponse,
    primary_abdeckung: dict[str, int],
    fallback_abdeckung: dict[str, int],
) -> list:
    """Führt beide Tagesreihen zusammen — je Tag gewinnt die bessere Abdeckung.

    **F-36.** Hier stand die Regel „Primary hat Vorrang, Fallback füllt auf",
    umgesetzt als ``if tag.datum not in primary_dates``. Sie prüfte, **OB** ein
    Primary-Tag existiert — nicht, **ob er vollständig ist**. Ein zur Hälfte
    gelieferter Randtag verdrängte damit den vollständigen best_match-Tag, der
    danebenlag und einsatzbereit war; übrig blieb ein Ertrag nahe 0, der wie
    eine Prognose aussah.

    Der Vorrang hängt jetzt an der **Abdeckung**: Primary gewinnt bei
    Gleichstand (das ist der Normalfall — beide vollständig — und hält das
    bisherige Verhalten bitgleich), der Fallback gewinnt, wo er **mehr**
    Stunden trägt. Kein Schwellenwert, keine Stundenkonstante: verglichen wird
    gegen die tatsächlich vorliegende Alternative.

    ⚠ **Ein Tag, den auch der Fallback nur angeschnitten liefert, bleibt
    angeschnitten** — dann gibt es schlicht nichts Besseres. Er trägt dann die
    Quelle mit der besseren Abdeckung, und die unvollständigen Felder bleiben
    ``None`` statt zu 0 zu werden (ADR-002/P4).
    """
    beste: dict[str, tuple[int, object]] = {}
    for tag in fallback_prognose.tageswerte:
        beste[tag.datum] = (fallback_abdeckung.get(tag.datum, 0), tag)
    for tag in primary_prognose.tageswerte:
        vorhanden = beste.get(tag.datum)
        eigene = primary_abdeckung.get(tag.datum, 0)
        # `>=`: bei Gleichstand behält das gewählte Modell den Vorrang.
        if vorhanden is None or eigene >= vorhanden[0]:
            beste[tag.datum] = (eigene, tag)
    return [eintrag[1] for _, eintrag in sorted(beste.items())]


def _prognose_mit_tagen(
    basis: SolarPrognoseResponse,
    tage: list,
) -> SolarPrognoseResponse:
    """Baut eine Response aus ``basis`` mit ausgetauschter Tagesreihe.

    Summe, Durchschnitt, Zeitraum **und** die Quellenangabe werden aus den
    übergebenen Tagen neu gebildet — sonst behauptete die Kopfzeile ein Modell,
    das nach dem Merge gar nicht mehr jeden Tag trägt. Beide Merge-Stellen
    (Kaskade und der nachgeholte Fallback im Ein-Abruf-Zweig) rufen ihn; eine
    zweite Kopie dieser fünf Felder wäre die Klasse, gegen die der vierte
    ADR-001-Nachtrag geschrieben ist.
    """
    summe = sum(t.pv_ertrag_kwh for t in tage)
    quellen = list(dict.fromkeys(t.datenquelle for t in tage))
    return replace(
        basis,
        prognose_zeitraum={"von": tage[0].datum, "bis": tage[-1].datum},
        summe_kwh=round(summe, 1),
        durchschnitt_kwh_tag=round(summe / len(tage), 2),
        tageswerte=tage,
        datenquelle=" + ".join(MODELL_ANZEIGE.get(q, q) for q in quellen),
    )


async def _modell_gti_oder_none(*args, **kwargs) -> Optional[dict]:
    """``fetch_gti_forecast`` für ein GEWÄHLTES Modell; GTI-los zählt als ``None``.

    Bewusst nur für den Modell-Abruf: best_match bleibt unangetastet, damit die
    Kontrollprobe „``wetter_modell='auto'`` ändert sich nicht" wörtlich gilt.
    """
    data = await fetch_gti_forecast(*args, **kwargs)
    return data if _hat_nutzbares_gti(data) else None


async def _solar_prognose_snapshot(
    latitude: float,
    longitude: float,
    kwp: float,
    neigung: int = 35,
    ausrichtung: int = 0,
    days: int = 7,
    system_losses: float = DEFAULT_SYSTEM_LOSSES,
    wetter_modell: str = "auto",
    skip_jitter: bool = False,
) -> Optional[SolarPrognoseResponse]:
    """
    Berechnet PV-Ertragsprognose basierend auf GTI.

    Bei wetter_modell != "auto" wird eine Kaskade verwendet:
    bevorzugtes Modell (begrenzte Tage) + best_match Fallback für den Rest.
    Liefert das gewählte Modell GAR KEIN GTI (``_hat_nutzbares_gti``), gilt es
    als ausgefallen und best_match trägt den ganzen Horizont — sichtbar an
    ``datenquelle``, nicht still.

    Liefert den vollen Snapshot (≥ ``days`` Tage) — den Zuschnitt macht
    ``get_solar_prognose``.

    Args:
        latitude: Breitengrad
        longitude: Längengrad
        kwp: Anlagenleistung in kWp
        neigung: Modulneigung (0-90°)
        ausrichtung: Azimut (0=Süd)
        days: Anzahl Vorhersagetage
        system_losses: Systemverluste (0-1)
        wetter_modell: Wettermodell-Key aus WETTER_MODELLE

    Returns:
        SolarPrognoseResponse mit Tageswerten oder None
    """
    model_name, max_days = WETTER_MODELLE.get(wetter_modell, (None, 16))

    if wetter_modell == "auto" or days <= max_days:
        # Einfacher Fall: ein Call reicht
        datenquelle_tag = wetter_modell if wetter_modell != "auto" else "best_match"
        if model_name is None:
            data = await fetch_gti_forecast(
                latitude, longitude, neigung, ausrichtung, days,
                model=None, skip_jitter=skip_jitter,
            )
        else:
            data = await _modell_gti_oder_none(
                latitude, longitude, neigung, ausrichtung, days,
                model=model_name, skip_jitter=skip_jitter,
            )
            if data is None:
                # Innerhalb des Modell-Horizonts gibt es keine Kaskade, die
                # einspränge — den best_match-Fallback deshalb hier holen. Ohne
                # ihn verlöre ein Nutzer mit ausgefallenem Modell nicht die
                # Modellwahl, sondern die Prognose komplett (A30).
                logger.warning(
                    "Wettermodell %s lieferte kein GTI (%s Tage) — nutze best_match",
                    wetter_modell, days,
                )
                data = await fetch_gti_forecast(
                    latitude, longitude, neigung, ausrichtung, days,
                    model=None, skip_jitter=skip_jitter,
                )
                datenquelle_tag = "best_match"
        if not data:
            return None
        # F-36: auch hier kann der LETZTE Tag angeschnitten sein — bei
        # `days == max_days` liegt er genau auf dem Modellrand. In diesem Zweig
        # steht kein Fallback bereit, er wird deshalb nachgeholt, und zwar nur
        # dann: ein zusätzlicher Abruf im Bedarfsfall statt einer Kaskade für
        # alle. Ohne das wäre der Fix an einer Stelle blind — dieselbe Sorte
        # halber Reparatur, die diesen Befund überhaupt hervorgebracht hat.
        if model_name is not None and datenquelle_tag != "best_match":
            abdeckung = _gti_abdeckung_je_tag(data)
            angeschnitten = [t for t, n in abdeckung.items() if 0 < n < 24]
            if angeschnitten:
                logger.info(
                    "Wettermodell %s deckt %s nicht ganz ab — best_match zum Vergleich",
                    wetter_modell, ", ".join(sorted(angeschnitten)),
                )
                fallback_data = await fetch_gti_forecast(
                    latitude, longitude, neigung, ausrichtung, days,
                    model=None, skip_jitter=skip_jitter,
                )
                primary_prognose = _build_prognose(
                    data, kwp, neigung, ausrichtung, days, system_losses,
                    longitude, datenquelle_tag=datenquelle_tag,
                )
                fallback_prognose = _build_prognose(
                    fallback_data, kwp, neigung, ausrichtung, days,
                    system_losses, longitude, datenquelle_tag="best_match",
                ) if fallback_data else None
                if primary_prognose and fallback_prognose:
                    return _prognose_mit_tagen(
                        primary_prognose,
                        _merge_nach_abdeckung(
                            primary_prognose,
                            fallback_prognose,
                            abdeckung,
                            _gti_abdeckung_je_tag(fallback_data),
                        ),
                    )
        return _build_prognose(data, kwp, neigung, ausrichtung, days, system_losses,
                               longitude, datenquelle_tag=datenquelle_tag)

    # Kaskade: bevorzugtes Modell + best_match Fallback (parallel)
    primary_coro = _modell_gti_oder_none(
        latitude, longitude, neigung, ausrichtung, max_days,
        model=model_name, skip_jitter=skip_jitter,
    )
    fallback_coro = fetch_gti_forecast(
        latitude, longitude, neigung, ausrichtung, days,
        model=None, skip_jitter=skip_jitter,
    )
    primary_data, fallback_data = await asyncio.gather(primary_coro, fallback_coro)

    if not primary_data and not fallback_data:
        return None

    if not primary_data:
        # Bevorzugtes Modell hat keine Daten → nur Fallback
        logger.warning(f"Wettermodell {wetter_modell} lieferte keine Daten, nutze best_match")
        return _build_prognose(fallback_data, kwp, neigung, ausrichtung, days,
                               system_losses, longitude, datenquelle_tag="best_match")

    if not fallback_data:
        # Nur bevorzugtes Modell verfügbar
        return _build_prognose(primary_data, kwp, neigung, ausrichtung, max_days,
                               system_losses, longitude, datenquelle_tag=wetter_modell)

    # Beide verfügbar → zusammenführen.
    # (`primary_dates` stand hier bis F-36 und war der ganze Fehler: eine Menge
    # von Datumsstrings sagt nichts darüber, wie viel von einem Tag da ist.)
    # Primary verarbeiten
    primary_prognose = _build_prognose(
        primary_data, kwp, neigung, ausrichtung, max_days,
        system_losses, longitude, datenquelle_tag=wetter_modell
    )
    # Fallback verarbeiten
    fallback_prognose = _build_prognose(
        fallback_data, kwp, neigung, ausrichtung, days,
        system_losses, longitude, datenquelle_tag="best_match"
    )

    if not primary_prognose:
        return fallback_prognose
    if not fallback_prognose:
        return primary_prognose

    # Tage mergen: je Tag gewinnt die bessere GTI-Abdeckung (F-36).
    # Vorher hing der Vorrang an `tag.datum not in primary_dates` — an der
    # EXISTENZ eines Primary-Tages statt an seiner Vollständigkeit.
    merged_tage = _merge_nach_abdeckung(
        primary_prognose,
        fallback_prognose,
        _gti_abdeckung_je_tag(primary_data),
        _gti_abdeckung_je_tag(fallback_data),
    )

    return _prognose_mit_tagen(primary_prognose, merged_tage)


def _build_prognose(
    data: dict,
    kwp: float,
    neigung: int,
    ausrichtung: int,
    days: int,
    system_losses: float,
    longitude: float,
    datenquelle_tag: str = "best_match",
) -> Optional[SolarPrognoseResponse]:
    """Baut SolarPrognoseResponse aus Open-Meteo API-Daten."""
    hourly = data.get("hourly", {})
    daily = data.get("daily", {})

    # Stündliche GTI-Werte
    timestamps = hourly.get("time", [])
    gti_values = hourly.get("global_tilted_irradiance", [])
    ghi_values = hourly.get("shortwave_radiation", [])
    temp_values = hourly.get("temperature_2m", [])
    snow_values = hourly.get("snowfall", [])

    # Nach Tagen gruppieren und Ertrag berechnen
    daily_data = {}
    cloud_values = hourly.get("cloud_cover", [])
    precip_values = hourly.get("precipitation", [])
    # Alte (L2-persistente) Cache-Einträge enthalten den stündlichen
    # weather_code noch nicht → .get-Fallback, Leser tolerieren None.
    code_values = hourly.get("weather_code", [])
    solar_noon_cache: dict[str, float] = {}  # Tag → Solar Noon (Stunde als float)
    reihen = _StundenReihen(
        gti_values, ghi_values, temp_values, snow_values,
        cloud_values, precip_values, code_values,
    )

    for i, timestamp in enumerate(timestamps):
        _stunde_aufnehmen(
            daily_data, solar_noon_cache, reihen, i, timestamp,
            kwp, system_losses, longitude,
        )

    # Tageswerte aus daily-Daten ergänzen
    tageswerte, summe_kwh = _tageswerte_bauen(
        daily, daily_data, kwp, system_losses, datenquelle_tag,
    )

    if not tageswerte:
        return None

    return SolarPrognoseResponse(
        anlage_id=None,  # Wird vom Aufrufer gesetzt
        kwp_gesamt=kwp,
        neigung=neigung,
        ausrichtung=ausrichtung,
        system_losses_prozent=round(system_losses * 100, 1),
        prognose_zeitraum={
            "von": tageswerte[0].datum,
            "bis": tageswerte[-1].datum,
        },
        summe_kwh=round(summe_kwh, 1),
        durchschnitt_kwh_tag=round(summe_kwh / len(tageswerte), 2),
        tageswerte=tageswerte,
        string_prognosen=None,
        datenquelle=MODELL_ANZEIGE.get(datenquelle_tag, datenquelle_tag),
        abgerufen_am=datetime.now().isoformat(),
    )


# ── Phasen von _build_prognose (RF-38, 23.10.2026) ──────────────────────────
# Reiner Umzug: Reihenfolge der Additionen, Rundungen und die
# `is not None`-Regeln (0 ist ein Wert) stehen wörtlich wie vor dem Schnitt.


@dataclass(frozen=True)
class _StundenReihen:
    """Die stündlichen Open-Meteo-Reihen einer Antwort — von den Phasen nur gelesen."""
    gti_values: list
    ghi_values: list
    temp_values: list
    snow_values: list
    cloud_values: list
    precip_values: list
    code_values: list


@dataclass(frozen=True)
class _TagesReihen:
    """Die täglichen Open-Meteo-Reihen einer Antwort — von den Phasen nur gelesen."""
    daily_temp_max: list
    daily_temp_min: list
    daily_sunshine: list
    daily_precip: list
    daily_snow: list
    daily_weather_code: list
    daily_radiation: list


def _stunde_aufnehmen(
    daily_data: dict,
    solar_noon_cache: dict[str, float],
    reihen: _StundenReihen,
    i: int,
    timestamp: str,
    kwp: float,
    system_losses: float,
    longitude: float,
) -> None:
    """Eine Stunde der Antwort in ihren Tag aufnehmen (Summen, Wetter je Slot, Ertrag)."""
    tag = timestamp[:10]

    if tag not in daily_data:
        daily_data[tag] = {
            "gti_sum_wh": 0,
            "ghi_sum_wh": 0,
            "ertrag_sum_kwh": 0,
            "ertrag_morgens_kwh": 0,
            "ertrag_nachmittags_kwh": 0,
            "temp_max": None,
            "snow_sum": 0,
            "cloud_values": [],  # Für Durchschnittsberechnung
            "stunden_kw": [0.0] * 24,  # Stündliche PV-Leistung (kW)
            # Stündliches Wetter je Slot (für die Korrekturprofil-Kaskade)
            "stunden_bewoelkung": [None] * 24,
            "stunden_niederschlag": [None] * 24,
            "stunden_wetter_code": [None] * 24,
        }
        # Solar Noon für diesen Tag berechnen
        solar_noon_cache[tag] = _solar_noon_hour(tag, longitude)

    day = daily_data[tag]

    # GTI summieren (Werte sind W/m², für 1h = Wh/m²)
    gti = reihen.gti_values[i] if i < len(reihen.gti_values) else 0
    ghi = reihen.ghi_values[i] if i < len(reihen.ghi_values) else 0
    temp = reihen.temp_values[i] if i < len(reihen.temp_values) else None
    snow = reihen.snow_values[i] if i < len(reihen.snow_values) else 0

    if gti is not None:
        day["gti_sum_wh"] += gti

    if ghi is not None:
        day["ghi_sum_wh"] += ghi

    if snow is not None:
        day["snow_sum"] += snow

    # Bewölkung sammeln für Tagesdurchschnitt
    cloud = reihen.cloud_values[i] if i < len(reihen.cloud_values) else None
    if cloud is not None:
        day["cloud_values"].append(cloud)

    # Stündliches Wetter je Backward-Slot (gleiches Slot-Mapping wie GTI,
    # #297: preceding-hour-Wert@Stunde IST bereits Slot Stunde).
    w_stunde = int(timestamp[11:13]) if len(timestamp) >= 13 else None
    if w_stunde is not None and 0 <= w_stunde < 24:
        w_slot = openmeteo_preceding_hour_slot(w_stunde)
        day["stunden_bewoelkung"][w_slot] = cloud
        day["stunden_niederschlag"][w_slot] = (
            reihen.precip_values[i] if i < len(reihen.precip_values) else None
        )
        day["stunden_wetter_code"][w_slot] = (
            reihen.code_values[i] if i < len(reihen.code_values) else None
        )

    # Stündlichen Ertrag berechnen
    if gti is not None and gti > 0:
        _stunden_ertrag_aufnehmen(
            day, solar_noon_cache, tag, timestamp, gti, temp, snow,
            kwp, system_losses,
        )

    # Temperatur-Maximum
    if temp is not None:
        if day["temp_max"] is None or temp > day["temp_max"]:
            day["temp_max"] = temp


def _stunden_ertrag_aufnehmen(
    day: dict,
    solar_noon_cache: dict[str, float],
    tag: str,
    timestamp: str,
    gti: float,
    temp: Optional[float],
    snow: Optional[float],
    kwp: float,
    system_losses: float,
) -> None:
    """Ertrag einer Stunde mit GTI > 0: Tagessumme, kW-Slot, Vor-/Nachmittag."""
    stunden_ertrag = berechne_pv_ertrag(
        gti_wh_m2=gti,
        kwp=kwp,
        temperatur_c=temp,
        system_losses=system_losses,
        schnee_cm=snow
    )
    day["ertrag_sum_kwh"] += stunden_ertrag
    # Stündliche kW-Werte sammeln.
    # OpenMeteo-GTI ist preceding-hour-Mittel: Wert@stunde deckt [stunde-1,
    # stunde) ab = bereits Backward-Slot stunde. KEIN Shift (Issue #297),
    # siehe core/berechnungen/slot_konvention.py.
    stunde = int(timestamp[11:13]) if len(timestamp) >= 13 else 12
    if 0 <= stunde < 24:
        slot = openmeteo_preceding_hour_slot(stunde)
        day["stunden_kw"][slot] += stunden_ertrag
    # Vor-/Nachmittag-Split an Solar Noon (proportional)
    noon = solar_noon_cache.get(tag, 12.4)
    noon_hour = int(noon)
    if stunde < noon_hour:
        day["ertrag_morgens_kwh"] += stunden_ertrag
    elif stunde > noon_hour:
        day["ertrag_nachmittags_kwh"] += stunden_ertrag
    else:
        # Stunde enthält Solar Noon — proportional aufteilen
        frac_vm = noon - noon_hour  # z.B. 0.4 bei 12:24
        day["ertrag_morgens_kwh"] += stunden_ertrag * frac_vm
        day["ertrag_nachmittags_kwh"] += stunden_ertrag * (1 - frac_vm)


def _tageswerte_bauen(
    daily: dict,
    daily_data: dict,
    kwp: float,
    system_losses: float,
    datenquelle_tag: str,
) -> tuple[list, float]:
    """Je daily-Tag ein SolarPrognoseTag; dazu die Summe der UNgerundeten Tageserträge."""
    daily_dates = daily.get("time", [])
    daily_temp_max = daily.get("temperature_2m_max", [])
    daily_temp_min = daily.get("temperature_2m_min", [])
    daily_sunshine = daily.get("sunshine_duration", [])
    daily_precip = daily.get("precipitation_sum", [])
    daily_snow = daily.get("snowfall_sum", [])
    daily_weather_code = daily.get("weather_code", [])
    daily_radiation = daily.get("shortwave_radiation_sum", [])
    tr = _TagesReihen(
        daily_temp_max, daily_temp_min, daily_sunshine, daily_precip,
        daily_snow, daily_weather_code, daily_radiation,
    )

    tageswerte = []
    summe_kwh = 0.0

    for i, datum in enumerate(daily_dates):
        day = daily_data.get(datum, {})
        tag_wert, ertrag = _prognose_tag(
            i, datum, day, tr, kwp, system_losses, datenquelle_tag,
        )
        tageswerte.append(tag_wert)

        summe_kwh += ertrag

    return tageswerte, summe_kwh


def _prognose_tag(
    i: int,
    datum: str,
    day: dict,
    tr: _TagesReihen,
    kwp: float,
    system_losses: float,
    datenquelle_tag: str,
) -> tuple[SolarPrognoseTag, float]:
    """Ein Prognose-Tag aus seinen Stunden-Summen und der i-ten daily-Zeile (Ertrag ungerundet daneben)."""
    gti_kwh = day.get("gti_sum_wh", 0) / 1000
    ghi_kwh = day.get("ghi_sum_wh", 0) / 1000
    ertrag = day.get("ertrag_sum_kwh", 0)

    # Falls stündliche Berechnung fehlgeschlagen, aus Tagessumme schätzen
    if ertrag == 0 and i < len(tr.daily_radiation):
        rad_mj = tr.daily_radiation[i] or 0
        ghi_kwh = rad_mj * MJ_TO_KWH
        # Grobe GTI-Schätzung aus GHI (abhängig von Neigung)
        gti_kwh = ghi_kwh * GTI_AUS_GHI_FAKTOR  # Annahme, s. Konstante
        ertrag = gti_kwh * kwp * (1 - system_losses)

    sonnenstunden = 0
    if i < len(tr.daily_sunshine) and tr.daily_sunshine[i] is not None:
        sonnenstunden = tr.daily_sunshine[i] * SECONDS_TO_HOURS

    ertrag_morgens = day.get("ertrag_morgens_kwh", 0)
    ertrag_nachmittags = day.get("ertrag_nachmittags_kwh", 0)

    return SolarPrognoseTag(
        datum=datum,
        pv_ertrag_kwh=round(ertrag, 2),
        gti_kwh_m2=round(gti_kwh, 2),
        ghi_kwh_m2=round(ghi_kwh, 2),
        sonnenstunden=round(sonnenstunden, 1),
        temperatur_max_c=tr.daily_temp_max[i] if i < len(tr.daily_temp_max) else None,
        temperatur_min_c=tr.daily_temp_min[i] if i < len(tr.daily_temp_min) else None,
        bewoelkung_prozent=(
            round(sum(day.get("cloud_values", [])) / len(day["cloud_values"]))
            if day.get("cloud_values") else None
        ),
        niederschlag_mm=tr.daily_precip[i] if i < len(tr.daily_precip) else None,
        schnee_cm=tr.daily_snow[i] if i < len(tr.daily_snow) else None,
        wetter_symbol=wetter_symbol_aus_tag(
            tr.daily_weather_code[i] if i < len(tr.daily_weather_code) else None,
            round(sum(day.get("cloud_values", [])) / len(day["cloud_values"])) if day.get("cloud_values") else None,
            tr.daily_precip[i] if i < len(tr.daily_precip) else None,
        ),
        pv_ertrag_morgens_kwh=round(ertrag_morgens, 2) if ertrag_morgens > 0 else None,
        pv_ertrag_nachmittags_kwh=round(ertrag_nachmittags, 2) if ertrag_nachmittags > 0 else None,
        datenquelle=datenquelle_tag,
        stunden_kw=[round(v, 3) for v in day.get("stunden_kw", [0.0] * 24)],
        stunden_bewoelkung=day.get("stunden_bewoelkung"),
        stunden_niederschlag=day.get("stunden_niederschlag"),
        stunden_wetter_code=day.get("stunden_wetter_code"),
    ), ertrag


async def get_multi_string_prognose(
    latitude: float,
    longitude: float,
    strings: List[PVStringConfig],
    days: int = 7,
    system_losses: float = DEFAULT_SYSTEM_LOSSES,
    wetter_modell: str = "auto",
    skip_jitter: bool = False,
) -> Optional[dict]:
    """
    Berechnet Prognose für mehrere Strings mit unterschiedlicher Ausrichtung.

    Nützlich für Anlagen mit Ost/West-Ausrichtung oder mehreren Dachflächen.

    Args:
        latitude: Breitengrad
        longitude: Längengrad
        strings: Liste von PVStringConfig
        days: Anzahl Vorhersagetage
        system_losses: Systemverluste
        wetter_modell: Wettermodell-Key aus WETTER_MODELLE

    Returns:
        dict mit Gesamt- und String-Prognosen oder None
    """
    if not strings:
        return None

    # Alle Strings parallel abfragen (statt sequentiell mit je 1-30s Jitter)
    coros = [
        get_solar_prognose(
            latitude=latitude,
            longitude=longitude,
            kwp=string.kwp,
            neigung=string.neigung,
            ausrichtung=string.ausrichtung,
            days=days,
            system_losses=system_losses,
            wetter_modell=wetter_modell,
            skip_jitter=skip_jitter,
        )
        for string in strings
    ]
    results = await asyncio.gather(*coros)

    string_prognosen = []
    gesamt_kwh = 0.0
    gesamt_kwp = 0.0

    for string, prognose in zip(strings, results):
        if prognose:
            string_prognosen.append({
                "name": string.name,
                "kwp": string.kwp,
                "neigung": string.neigung,
                "ausrichtung": string.ausrichtung,
                "summe_kwh": prognose.summe_kwh,
                "durchschnitt_kwh_tag": prognose.durchschnitt_kwh_tag,
                "tageswerte": [
                    {
                        "datum": t.datum,
                        "pv_ertrag_kwh": t.pv_ertrag_kwh,
                        "gti_kwh_m2": t.gti_kwh_m2,
                        "sonnenstunden": t.sonnenstunden,
                        "temperatur_max_c": t.temperatur_max_c,
                        "temperatur_min_c": t.temperatur_min_c,
                        "bewoelkung_prozent": t.bewoelkung_prozent,
                        "niederschlag_mm": t.niederschlag_mm,
                        "schnee_cm": t.schnee_cm,
                        "wetter_symbol": t.wetter_symbol,
                        "pv_ertrag_morgens_kwh": t.pv_ertrag_morgens_kwh,
                        "pv_ertrag_nachmittags_kwh": t.pv_ertrag_nachmittags_kwh,
                        "datenquelle": t.datenquelle,
                    }
                    for t in prognose.tageswerte
                ],
            })
            gesamt_kwh += prognose.summe_kwh
            gesamt_kwp += string.kwp

    if not string_prognosen:
        return None

    # #306: Hat mindestens eine Orientierungsgruppe keinen Forecast geliefert
    # (transienter OM-Aussetzer pro paralleler /forecast-Call), enthält
    # `summe_kwh` nur die Absolut-Produktion der überlebenden Strings — ein
    # kollabierter Solo-String/BKW-Wert. Statt das still zu verschlucken,
    # markieren wir den Abruf als unvollständig; der Persist-Pfad friert einen
    # solchen Tag dann nicht als OpenMeteo-Tageswert ein
    # (Linie „Diagnose statt stillem Cap").
    vollstaendig = len(string_prognosen) == len(strings)
    if not vollstaendig:
        logger.warning(
            "Multi-String-Prognose unvollständig: nur %d von %d Orientierungs"
            "gruppen geliefert — summe_kwh ist ein Teil-Wert (#306)",
            len(string_prognosen), len(strings),
        )

    # Durchschnitts-Neigung und -Ausrichtung (gewichtet nach kWp)
    avg_neigung = sum(s.neigung * s.kwp for s in strings) / gesamt_kwp
    avg_ausrichtung = sum(s.ausrichtung * s.kwp for s in strings) / gesamt_kwp

    # Datenquelle aus erstem String ableiten (gleicher Standort)
    first_tage = string_prognosen[0]["tageswerte"]
    quellen = list(dict.fromkeys(t["datenquelle"] for t in first_tage))
    datenquelle_str = " + ".join(MODELL_ANZEIGE.get(q, q) for q in quellen)

    return {
        "kwp_gesamt": gesamt_kwp,
        "neigung_durchschnitt": round(avg_neigung),
        "ausrichtung_durchschnitt": round(avg_ausrichtung),
        "summe_kwh": round(gesamt_kwh, 1),
        "durchschnitt_kwh_tag": round(gesamt_kwh / days, 2),
        "string_prognosen": string_prognosen,
        "vollstaendig": vollstaendig,
        "datenquelle": datenquelle_str,
        "abgerufen_am": datetime.now().isoformat(),
    }
