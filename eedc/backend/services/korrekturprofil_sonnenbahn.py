"""Sonnenbahn und Korrekturprofil — die Antwort der Route ``GET /api/korrekturprofil/{anlage_id}/sonnenbahn``.

«App: Prognose-Seiten», fünfte Stufe «Abnahme» (Go Gernot 12.12.2026; Konzept ``plans/konzept-sonnenbahn-2026-12-12.md``,
Entscheide E1–E5). Ein Diagramm in *Auswertungen → Prognose*: wo die Sonne über der Anlage steht (Himmelsrichtung
waagrecht, Höhe senkrecht), die Bahn von heute mit den vollen Stunden, die Vergleichsbahnen 21. Juni, 20. März und
21. Dezember (E3), das gespeicherte Horizontprofil (E4), die Felder des Korrekturprofils, über jeder Stunde von heute
Stufe und Faktor, mit denen der Prognose-Kanon diese Stunde gerechnet hat (E2), und die PV-Flächen als Marken (E5).

**Rechnet keine neue Größe.** Sonnenstand nur über ``solar_position`` — dieselbe Rechnung, mit der das Korrekturprofil
seine Felder bildet und nachschlägt (``solar_position_lokal`` für die Slots); Schwellen aus ``korrekturprofil_lookup``,
Grenzen aus dem Aggregator; Stufe und Faktor je Stunde aus dem Kanon-Feld ``KanonTag.korrektur_je_slot`` (kein zweiter
Nachschlag, die Wetterklasse ist die des Kanon-Abrufs). Was hier steht, ist Darstellung: Azimute werden für die Achse
gewickelt (Mitte Süd auf der Nord-, Mitte Nord auf der Südhalbkugel — eine Einheitenumrechnung), Höhen gerundet,
Einträge gezählt. Der Client skaliert nur.

Grenzen (Gernot 12.12.2026: eedc ist für Mitteleuropa): Südhalbkugel und hohe Breiten bekommen keinen eigenen Aufbau —
die Rechnung stürzt dort nicht ab, mehr nicht. Die Stunden der Bahn stehen in der Uhrzeit des Prozesses (wie Home
Assistant); die Faktor-Marken an der Slot-Mitte des Korrekturprofils (``infer_timezone``) — in der MEZ-Zone dieselbe Uhr.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Any, Optional
from zoneinfo import ZoneInfo

from backend.core import laufzeit
from backend.models.korrekturprofil import (
    PROFIL_TYP_SONNENSTAND,
    PROFIL_TYP_SONNENSTAND_WETTER,
    PROFIL_TYP_STUNDE,
)
from backend.services.korrekturprofil_aggregator import FAKTOR_CLAMP_MAX, FAKTOR_CLAMP_MIN
from backend.services.korrekturprofil_lookup import (
    MIN_DATENPUNKTE_SONNENSTAND,
    MIN_DATENPUNKTE_SONNENSTAND_WETTER,
    MIN_STUNDEN_STUNDE_SAISONBIN,
    MIN_TAGE_SKALAR,
)
from backend.services.wetter.solar_position import solar_position, solar_position_lokal
from backend.services.wetter.utils import WETTERKLASSEN

#: Vergleichsbahnen (E3): Sommer- und Wintersonnenwende, Tagundnachtgleiche (20. März; der 23. September läuft fast gleich).
VERGLEICHSBAHNEN: tuple[tuple[str, int, int], ...] = (("sommer", 6, 21), ("tagundnacht", 3, 20), ("winter", 12, 21))
#: Abstand der Bahnpunkte; dazu der genaue Punkt, an dem die Bahn den Horizont (0°) kreuzt.
SCHRITT_MINUTEN = 10
#: Achse: Bereich der Bahnen auf diese Gradzahl gerundet; Höhe auf 10°, mindestens bis 30°.
ACHSE_RASTER = 15
HOEHE_RASTER = 10
HOEHE_MINDESTENS = 30
#: Unter diesem Abstand (Grad) liegt die Dezember-Bahn «fast unter» der von heute (die Zeile sagt es).
WINTER_NAHE_GRAD = 1.5
#: Himmelsrichtungen alle 45° ab Nord (Achsen-Beschriftung; kurz am Telefon).
RICHTUNGEN: tuple[tuple[str, str], ...] = (
    ("Nord", "N"), ("Nordost", "NO"), ("Ost", "O"), ("Südost", "SO"),
    ("Süd", "S"), ("Südwest", "SW"), ("West", "W"), ("Nordwest", "NW"),
)


def jetzt_lokal() -> datetime:
    """Die Uhr des Prozesses mit Zeitzone (Naht für Proben mit fester Uhr)."""
    return datetime.now().astimezone()


def prozess_zeitzone() -> tzinfo:
    """Die Zeitzone des Prozesses (``TZ`` bzw. ``/etc/localtime``, wie Home Assistant sie dem Add-on setzt) — mit
    Sommerzeit; ohne IANA-Namen der feste Versatz von jetzt."""
    iana = laufzeit.zeitzone().get("iana")
    return ZoneInfo(iana) if iana else jetzt_lokal().tzinfo


# ── Achse ────────────────────────────────────────────────────────────────────────────────────────────────────────────


def achsen_mitte(lat: float) -> int:
    """Mitte der Richtungs-Achse: Süd (180°) auf der Nordhalbkugel, Nord (360°) auf der Südhalbkugel."""
    return 180 if lat >= 0 else 360


def wickle(az: float, mitte: int) -> float:
    """Azimut (0 = Nord, im Uhrzeigersinn) auf die Achse um ``mitte`` gelegt — bei Mitte Nord laufen 0…180° als
    360…540° weiter (Einheitenumrechnung, damit die Bahn nicht am Rand bricht)."""
    if mitte == 180 or az >= 180:
        return az
    return az + 360


def horizont_richtungen(anzahl: int) -> list[float]:
    """Richtung (Grad ab Nord, im Uhrzeigersinn) jedes Werts der gespeicherten Horizont-Liste.

    ⛔ **Folgt der Lesart von PVGIS** (Entscheid Gernot E4; gemessen am Verhalten, Bericht
    ``MESS-HORIZONTPROFIL-PVGIS-2026-12-12.md``): PVGIS liest ``userhorizon`` als ``anzahl`` Werte gleichmäßig im
    Abstand 360/anzahl, beginnend bei Nord. So legt eedc die Liste an die Achse — dieselbe Lage, mit der die
    PVGIS-Prognose rechnet. Berichtigt jemand die Sender (``api/routes/pvgis.py``, ``pvgis_kappung.py``) oder den
    Upload-Parser, zieht diese Funktion mit.
    """
    return [i * 360 / anzahl for i in range(anzahl)]


def richtung(az: float) -> str:
    """Name der nächsten der acht Himmelsrichtungen (Beschriftung)."""
    return RICHTUNGEN[round((az % 360) / 45) % 8][0]


def _ticks(von: float, bis: float) -> list[dict]:
    erster = math.ceil(von / 45) * 45
    return [{"az": g, "name": RICHTUNGEN[(g // 45) % 8][0], "kurz": RICHTUNGEN[(g // 45) % 8][1]}
            for g in range(int(erster), int(bis) + 1, 45)]


def achse(bahnen: list[dict], mitte: int, horizont_max: Optional[float]) -> dict:
    """Bereich der Achse: volle 360°, wenn eine Bahn die Gegenseite kreuzt (Bruch in der Linie), sonst der Bereich
    aller Bahnen auf 15° gerundet; Höhe bis zur höchsten Bahn auf 10° gerundet (mindestens 30°)."""
    lo, hi = mitte - 180, mitte + 180
    punkte = [p for b in bahnen for p in b["punkte"] if p[1] is not None]
    hoehen = [p[1] for p in punkte] + ([horizont_max] if horizont_max is not None else [])
    hoehe_bis = max(HOEHE_MINDESTENS, int(math.ceil(max(hoehen, default=0) / HOEHE_RASTER) * HOEHE_RASTER))
    if not punkte or any(b["gebrochen"] for b in bahnen):
        von, bis = lo, hi
    else:
        von = max(lo, math.floor(min(p[0] for p in punkte) / ACHSE_RASTER) * ACHSE_RASTER)
        bis = min(hi, math.ceil(max(p[0] for p in punkte) / ACHSE_RASTER) * ACHSE_RASTER)
    return {"mitte": mitte, "von": von, "bis": bis, "hoehe_bis": hoehe_bis, "ticks": _ticks(von, bis)}


# ── Bahnen ───────────────────────────────────────────────────────────────────────────────────────────────────────────


def _horizont_kreuzung(lat: float, lon: float, t_unten: datetime, t_oben: datetime):
    """Der Punkt, an dem die Bahn zwischen zwei Zeitpunkten den Horizont (0°) kreuzt — halbiert auf Sekunden."""
    for _ in range(12):
        mitte = t_unten + (t_oben - t_unten) / 2
        if solar_position(lat, lon, mitte).elevation < 0:
            t_unten = mitte
        else:
            t_oben = mitte
    return solar_position(lat, lon, t_oben)


def _abtastung(lat: float, lon: float, tag: date, tz: tzinfo) -> list[tuple[float, float]]:
    """(Azimut, Höhe) im Abstand ``SCHRITT_MINUTEN`` über den Tag in ``tz``, mit den Horizont-Punkten (Höhe 0)."""
    t = datetime.combine(tag, time(0), tzinfo=tz).astimezone(timezone.utc)
    ende = datetime.combine(tag + timedelta(days=1), time(0), tzinfo=tz).astimezone(timezone.utc)
    schritt = timedelta(minutes=SCHRITT_MINUTEN)
    out: list[tuple[float, float]] = []
    vorher = None
    while t <= ende:
        p = solar_position(lat, lon, t)
        if vorher is not None and (vorher[1].elevation < 0) != (p.elevation < 0):
            unten, oben = (vorher[0], t) if p.elevation >= 0 else (t, vorher[0])
            k = _horizont_kreuzung(lat, lon, unten, oben)
            out.append((k.azimut, 0.0))
        out.append((p.azimut, p.elevation))
        vorher = (t, p)
        t = t + schritt
    return out


def bahn(lat: float, lon: float, tag: date, tz: tzinfo, mitte: int) -> dict:
    """Die Bahn eines Tages über dem Horizont: ``punkte`` = [Azimut (gewickelt), Höhe], ``[Azimut, None]`` dort, wo die
    Linie bricht (Sonne geht unter und wieder auf, oder die Bahn läuft über den Rand der Achse)."""
    punkte: list[list[Optional[float]]] = []
    hoechst = None
    gebrochen = False
    for az, el in _abtastung(lat, lon, tag, tz):
        hoechst = el if hoechst is None else max(hoechst, el)
        if el < 0:
            if punkte and punkte[-1][1] is not None:
                punkte.append([punkte[-1][0], None])
            continue
        x = round(wickle(az, mitte), 1)
        if punkte and punkte[-1][1] is not None and abs(x - punkte[-1][0]) > 180:
            punkte.append([punkte[-1][0], None])
            gebrochen = True
        punkte.append([x, round(el, 1)])
    while punkte and punkte[-1][1] is None:
        punkte.pop()
    return {"datum": tag.isoformat(), "punkte": punkte, "hoechst_hoehe": round(hoechst, 1) if hoechst is not None else None,
            "gebrochen": gebrochen}


def stundenpunkte(lat: float, lon: float, tag: date, tz: tzinfo, mitte: int) -> list[dict]:
    """Die vollen Stunden (Uhr des Prozesses) über dem Horizont."""
    out = []
    for h in range(24):
        p = solar_position(lat, lon, datetime.combine(tag, time(h), tzinfo=tz))
        if p.elevation >= 0:
            out.append({"stunde": h, "az": round(wickle(p.azimut, mitte), 1), "hoehe": round(p.elevation, 1)})
    return out


def _bahnen(lat: float, lon: float, heute: date, tz: tzinfo, mitte: int) -> list[dict]:
    out = []
    for art, monat, tag in VERGLEICHSBAHNEN:
        out.append({"art": art, **bahn(lat, lon, date(heute.year, monat, tag), tz, mitte), "stunden": []})
    out.append({"art": "heute", **bahn(lat, lon, heute, tz, mitte), "stunden": stundenpunkte(lat, lon, heute, tz, mitte)})
    return out


# ── Horizont, Felder, Saison, PV ─────────────────────────────────────────────────────────────────────────────────────


def horizont(werte: Optional[list], mitte: int) -> Optional[dict]:
    """Das gespeicherte Horizontprofil an der Achse; der Ring wird an beiden Rändern geschlossen."""
    werte = list(werte or [])
    paare = [(a, float(w)) for a, w in zip(horizont_richtungen(len(werte)), werte) if w is not None]
    if not paare:
        return None
    hoehen = [h for _, h in paare]
    pkt = sorted([wickle(a, mitte), h] for a, h in paare)
    pkt = [[pkt[-1][0] - 360, pkt[-1][1]], *pkt, [pkt[0][0] + 360, pkt[0][1]]]
    return {"anzahl": len(hoehen), "min": min(hoehen), "max": max(hoehen),
            "schrittweite": round(360 / len(hoehen), 2), "punkte": [[round(a, 2), round(h, 2)] for a, h in pkt]}


@dataclass
class ProfilStand:
    """Die gespeicherten Profile, wie der Lookup sie liest (``quelle = openmeteo``, ohne Investition)."""

    faktoren: dict = field(default_factory=dict)
    datenpunkte: dict = field(default_factory=dict)
    aufloesung_az: int = 10
    aufloesung_el: int = 10
    tage: Optional[int] = None


def _feld(schluessel: str, faktor: Any, profil: ProfilStand, schwelle: int, mitte: int) -> Optional[dict]:
    teile = schluessel.split("_")
    try:
        az, el = int(teile[0]), int(teile[1])
    except (ValueError, IndexError):
        return None
    stunden = int(profil.datenpunkte.get(schluessel, 0) or 0)
    return {"az": wickle(az, mitte), "az_bis": wickle(az, mitte) + profil.aufloesung_az, "az_bin": az,
            "az_bin_bis": az + profil.aufloesung_az, "hoehe": el, "hoehe_bis": el + profil.aufloesung_el, "faktor": faktor, "stunden": stunden,
            "schwelle": schwelle, "wirkt": faktor is not None and stunden >= schwelle}


def felder(sonnenstand: ProfilStand, sonnenstand_wetter: ProfilStand, mitte: int) -> dict:
    """Die Felder je Sicht: «alle» = Stufe Sonnenstand, «klar»/«diffus»/«wechselhaft» = Stufe Sonnenstand × Wetter.
    ``wirkt`` = das Feld hat die Stunden, ab denen der Lookup es nimmt (``MIN_DATENPUNKTE_*``)."""
    out: dict[str, list] = {"alle": [], **{k: [] for k in WETTERKLASSEN}}
    for k, f in sonnenstand.faktoren.items():
        if (feld := _feld(k, f, sonnenstand, MIN_DATENPUNKTE_SONNENSTAND, mitte)) is not None:
            out["alle"].append(feld)
    for k, f in sonnenstand_wetter.faktoren.items():
        klasse = k.rsplit("_", 1)[-1]
        feld = _feld(k, f, sonnenstand_wetter, MIN_DATENPUNKTE_SONNENSTAND_WETTER, mitte)
        if feld is not None and klasse in out:
            out[klasse].append(feld)
    return out


def saison(stunde: ProfilStand) -> list[dict]:
    """Je Monat der Stufe Monat × Stunde: Stunden im Monat und ob die Stufe wirkt (Σ ≥ ``MIN_STUNDEN_STUNDE_SAISONBIN``)."""
    summen: Counter = Counter()
    for k, n in stunde.datenpunkte.items():
        summen[k.split("_", 1)[0]] += int(n or 0)
    return [{"monat": int(m), "stunden": n, "wirkt": n >= MIN_STUNDEN_STUNDE_SAISONBIN}
            for m, n in sorted(summen.items(), key=lambda kv: int(kv[0])) if m.isdigit()]


def pv_marken(flaechen: list[dict], mitte: int) -> list[dict]:
    """PV-Flächen je Richtung (E5); ``flaechen`` = je Abruf ``az_sued0`` (eedc-Konvention 0 = Süd), kWp, Neigung, Typ."""
    je_az: dict[float, list] = {}
    for f in flaechen:
        az = wickle((f["az_sued0"] + 180) % 360, mitte)
        je_az.setdefault(az, []).append({"kwp": round(f["kwp"], 2), "neigung": f["neigung"], "typ": f["typ"]})
    return [{"az": az, "richtung": richtung(az), "flaechen": fl} for az, fl in sorted(je_az.items())]


# ── Heute: Stufe und Faktor je Stunde (Kanon) ────────────────────────────────────────────────────────────────────────


def _an_grenze(faktor: float) -> Optional[str]:
    if faktor >= FAKTOR_CLAMP_MAX:
        return "oben"
    if faktor <= FAKTOR_CLAMP_MIN:
        return "unten"
    return None


def heute_stunden(slots: Optional[list], lat: float, lon: float, heute: date, mitte: int) -> list[dict]:
    """Je Slot über dem Horizont (Slot-Mitte, wie der Lookup sie nimmt) Stufe und Faktor aus ``KanonTag.korrektur_je_slot``."""
    out = []
    for s in slots or []:
        p = solar_position_lokal(lat, lon, heute, s.stunde)
        if p.elevation < 0:
            continue
        out.append({"stunde": s.stunde, "von": s.stunde - 1, "bis": s.stunde,
                    "az": round(wickle(p.azimut, mitte), 1), "hoehe": round(p.elevation, 1),
                    "faktor": s.faktor, "faktor_kaskade": s.faktor_kaskade, "stufe": s.stufe, "klasse": s.klasse,
                    "anzahl": s.datenpunkte, "an_grenze": _an_grenze(s.faktor_kaskade)})
    return out


# ── Antwort ──────────────────────────────────────────────────────────────────────────────────────────────────────────


@dataclass
class SonnenbahnEingabe:
    lat: float
    lon: float
    jetzt: datetime
    tz: tzinfo
    horizont_daten: Optional[list] = None
    profile: dict = field(default_factory=dict)
    pv_flaechen: list = field(default_factory=list)
    ausrichtung_fehlt: bool = False
    korrektur_je_slot: Optional[list] = None
    korrektur_ausgesetzt: bool = False
    prognose_heute: bool = True


def baue_sonnenbahn(e: SonnenbahnEingabe) -> dict:
    """Die Antwort ohne Datenbank (reine Rechnung; Proben ohne Welt)."""
    mitte = achsen_mitte(e.lat)
    heute = e.jetzt.date()
    bahnen = _bahnen(e.lat, e.lon, heute, e.tz, mitte)
    hz = horizont(e.horizont_daten, mitte)
    p = e.profile
    fd = felder(p.get(PROFIL_TYP_SONNENSTAND, ProfilStand()), p.get(PROFIL_TYP_SONNENSTAND_WETTER, ProfilStand()), mitte)
    stunden = heute_stunden(e.korrektur_je_slot, e.lat, e.lon, heute, mitte)
    jp = solar_position(e.lat, e.lon, e.jetzt)
    hoechst = {b["art"]: b["hoechst_hoehe"] for b in bahnen if b["punkte"]}
    return {
        "hat_koordinaten": True, "datum": heute.isoformat(),
        "achse": achse(bahnen, mitte, hz["max"] if hz else None),
        "bahnen": [{k: v for k, v in b.items() if k != "gebrochen"} for b in bahnen],
        "winter_nahe_heute": ("winter" in hoechst and "heute" in hoechst
                              and abs(hoechst["winter"] - hoechst["heute"]) < WINTER_NAHE_GRAD),
        "sonne_jetzt": {"zeit": e.jetzt.strftime("%H:%M"), "az": round(wickle(jp.azimut, mitte), 1),
                        "richtung": richtung(jp.azimut),
                        "hoehe": round(jp.elevation, 1), "ueber_horizont": jp.elevation >= 0},
        "horizont": hz,
        "felder": fd,
        "felder_zaehlung": {k: {"gesamt": len(v), "wirken": sum(1 for f in v if f["wirkt"])} for k, v in fd.items()},
        "felder_tage": p.get(PROFIL_TYP_SONNENSTAND, ProfilStand()).tage,
        "saison": saison(p.get(PROFIL_TYP_STUNDE, ProfilStand())),
        "heute_stunden": stunden,
        "stufen_zaehlung": [{"stufe": s, "stunden": n} for s, n in Counter(x["stufe"] for x in stunden).most_common()],
        "prognose_heute": e.prognose_heute,
        "korrektur_ausgesetzt": e.korrektur_ausgesetzt,
        "pv": pv_marken(e.pv_flaechen, mitte),
        "ausrichtung_fehlt": e.ausrichtung_fehlt,
        "grenzen": {"faktor_min": FAKTOR_CLAMP_MIN, "faktor_max": FAKTOR_CLAMP_MAX},
        "schwellen": {"sonnenstand_wetter": MIN_DATENPUNKTE_SONNENSTAND_WETTER, "sonnenstand": MIN_DATENPUNKTE_SONNENSTAND,
                      "stunde_monat": MIN_STUNDEN_STUNDE_SAISONBIN, "lernfaktor_tage": MIN_TAGE_SKALAR},
    }


# ── Laden ────────────────────────────────────────────────────────────────────────────────────────────────────────────


async def _lade_profile(db, anlage_id: int) -> dict[str, ProfilStand]:
    """Die gespeicherten Profile — dieselbe Auswahl wie ``korrekturprofil_lookup._lade_profile`` (``quelle = openmeteo``,
    ohne Investition)."""
    from sqlalchemy import and_, select

    from backend.models.korrekturprofil import Korrekturprofil

    res = await db.execute(select(Korrekturprofil).where(and_(
        Korrekturprofil.anlage_id == anlage_id,
        Korrekturprofil.investition_id.is_(None),
        Korrekturprofil.quelle == "openmeteo",
    )))
    out: dict[str, ProfilStand] = {}
    for p in res.scalars().all():
        bd = p.bin_definition or {}
        out[p.profil_typ] = ProfilStand(
            faktoren=p.faktoren or {}, datenpunkte=p.datenpunkte_pro_bin or {},
            aufloesung_az=int(bd.get("azimut_aufloesung", 10)), aufloesung_el=int(bd.get("elevation_aufloesung", 10)),
            tage=p.tage_eingegangen,
        )
    return out


async def _lade_pv(db, anlage, heute: date) -> tuple[list[dict], bool]:
    """Die PV-Flächen von heute (E5) — je Abruf, wie der Prognose-Kanon sie rechnet (Ost-West = zwei Hälften); ohne
    gepflegte Ausrichtung keine Marke, dafür ``ausrichtung_fehlt`` (eedc rechnet dann mit Süd)."""
    from backend.core.berechnungen.erzeuger_traeger import erzeuger_traeger
    from backend.services.prognose_kanon import pv_invs_im_horizont
    from backend.services.pv_orientation import erzeuger_abrufe, hat_ausrichtung

    invs = [i for i in await pv_invs_im_horizont(db, anlage, heute, heute) if i.ist_aktiv_an(heute)]
    flaechen: list[dict] = []
    fehlt = False
    for inv in erzeuger_traeger(invs):
        if not hat_ausrichtung(inv):
            fehlt = True
            continue
        for a in erzeuger_abrufe(inv):
            flaechen.append({"az_sued0": a.ausrichtung, "kwp": a.kwp, "neigung": a.neigung, "typ": inv.typ})
    return flaechen, fehlt


async def sonnenbahn_der_anlage(db, anlage) -> dict:
    """Die Antwort der Route. Stufe und Faktor je Stunde liest sie aus dem Prognose-Kanon von heute — derselbe Lauf, den
    jede Prognose-Sicht rechnet; er liest das Wetter aus dem Zwischenspeicher der Wetter-Abrufe (kein eigener Abruf
    dieser Route)."""
    if anlage.latitude is None or anlage.longitude is None:
        return {"hat_koordinaten": False}
    from backend.services.prognose_kanon import KANON_MIN_DAYS, kanon_tagesprognose

    jetzt = jetzt_lokal()
    heute = jetzt.date()
    kanon = await kanon_tagesprognose(db, anlage, days=KANON_MIN_DAYS, skip_jitter=True, heute=heute)
    tag = next((t for t in (kanon.tage if kanon is not None else []) if t.datum == heute.isoformat()), None)
    flaechen, fehlt = await _lade_pv(db, anlage, heute)
    return baue_sonnenbahn(SonnenbahnEingabe(
        lat=float(anlage.latitude), lon=float(anlage.longitude), jetzt=jetzt, tz=prozess_zeitzone(),
        horizont_daten=anlage.horizont_daten, profile=await _lade_profile(db, anlage.id),
        pv_flaechen=flaechen, ausrichtung_fehlt=fehlt,
        korrektur_je_slot=tag.korrektur_je_slot if tag is not None else None,
        korrektur_ausgesetzt=bool(kanon is not None and kanon.korrektur_ausgesetzt),
        prognose_heute=tag is not None and tag.korrektur_je_slot is not None,
    ))
