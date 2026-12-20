"""«Heute» und «Heute steuern» — Lese-Routen der Prognose-Seiten («App: Prognose-Seiten», Stufe C3, Regelblatt K3-9).

GET /api/aussichten/heute/{anlage_id}          Kopf, Tagesverlauf, weitere Quellen, nächste Tage
GET /api/aussichten/heute/{anlage_id}/steuern  Speicher, Überschuss, Fenster je Gerät, «nichts zu verschieben»

**Die Routen rechnen nichts** (K3-9 Punkt 1; der Client rechnet ebenfalls nichts):

* «heute» liest den Kopf aus der Antwort der Live-Sicht (``live_wetter.get_live_wetter`` — dieselben Zahlen wie
  *Cockpit → Live*, samt ihrer Quellenwahl und ihres Rückfalls; Folge: derselbe erste Schreibvorgang der Tagesprognose wie
  ein Aufruf der Live-Sicht), die Messgrenze, den Nachführ-Faktor und die nächsten Tage aus dem Prognose-Kanon, das Ist je
  Slot über ``pv_ist_heute`` (dieselbe Stelle wie die Nachführung), den Stand «Morgen» und die Profile der weiteren Quellen
  aus der Mitschrift (``prognose_staende``). Die Erwartung je Slot nach der Messgrenze ist ``slots_nachgefuehrt`` (Layer).
  Regel F-21: eine Quelle, die an der Anlage nicht gezählt wird, bekommt keine Linie. Das Wetter-Symbol je nächstem Tag
  kommt aus demselben Kanon (``KanonTag.wetter_symbol``, gebildet von ``wetter_symbol_aus_tag``) — kein eigener Abruf;
  es ist das Wetter des Wetterdienstes, auch wenn die kWh-Zahl des Tages von einer anderen Quelle stammt.
* «steuern» ruft ``calculate_anlage_sensors`` und die Geräte-Rechner in der Reihenfolge und mit dem Vorlauf des
  REST-Exports (``ha_export.sensoren.geraete_sensoren_der_anlage``) und liest jeden Wert aus deren Ergebnis — als
  ``SensorExportItem`` (dieselbe Rundung wie REST und MQTT). Die Überschuss-Reihe wird hier nicht gebildet; «Überschuss vor
  dem Auto» kommt aus demselben Prognose-Lauf (``ha_export_prognose``, Layer ``heute_steuern``), «nichts zu verschieben» aus
  dem Layer (K3-11). Dazu ``tagesachse``: welche Stunde von heute ein Platz der Stundenreihen in den Attributen trägt
  (Backward-Slot, ``zeittarif.uhrzeit_des_slots`` — die eine Slot→Uhr-Funktion), damit die Tagesleiste der Sicht die
  Plätze nicht selbst auf Uhrzeiten legt (Vorschlag A «Tagesleiste», 12.12.2026; keine Rechen- oder Auswahlregel).

Zwei Verbrauchsmodelle tragen die Zahlen von «steuern» (N-392): Modell A (7-Tage-Profil der Live-Kachel) den Überschuss
und die Fenster, Modell B (8-Wochen-Profil) die Speicher-Simulation; die Antwort nennt je Wert das Modell (``None`` =
gemessen). Ohne Aufrufer bis Stufe C4.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_db
from backend.api.routes.ha_export.schemas import SensorExportItem
from backend.core.exceptions import not_found
from backend.models.anlage import Anlage

logger = logging.getLogger(__name__)

router = APIRouter()

#: Bezug der Spanne (K3-5 Punkt 11, Gernot 11.12.2026 «Weg 1»): die eedc-Spanne beschreibt die letzten 90 Tage, keine
#: Zusage für heute; eine fremde Quelle liefert ihre Spanne selbst.
SPANNE_BEZUG_EEDC = "der letzten 90 Tage"
SPANNE_BEZUG_QUELLE = "von der Quelle"


# ── «heute» ─────────────────────────────────────────────────────────────────────────────────────────────────────────


class HeuteKopf(BaseModel):
    """Der Kopf der Seite «Heute» — die Zahlen der Live-Sicht und der Stand «Morgen» der Quelle der Seite."""
    #: Die Quelle der Seite nach dem Rückfall (wie die Live-Sicht) und ihr Hinweis.
    quelle: Optional[str] = None
    quelle_hinweis: Optional[str] = None
    #: Die ursprüngliche Tagesprognose der Quelle (Live ``pv_prognose_kwh``).
    prognose_heute_kwh: Optional[float] = None
    #: «Erwartet heute» = Ist bis zur Messgrenze + Prognose danach (Live ``pv_prognose_heute_rollend_kwh``).
    erwartet_heute_kwh: Optional[float] = None
    #: Altes Feld «Bis jetzt» (Live ``pv_ist_bisher_kwh``) — leer, solange der PV-Zähler heute nichts geliefert hat
    #: (bis Etappe 1, Lauf 9: 0,0).
    bis_jetzt_kwh: Optional[float] = None
    #: Neues Feld «Bis jetzt»: das Ist bis zur Messgrenze, leer solange es keine Messgrenze gibt.
    bis_jetzt_gemessen_kwh: Optional[float] = None
    #: Höchster Slot mit Messwert (Backward-Index), ``None`` ohne Messung.
    messgrenze_slot: Optional[int] = None
    #: «Rest heute» ab der Uhr (Live ``pv_prognose_rest_kwh``).
    rest_heute_kwh: Optional[float] = None
    nachfuehr_faktor: Optional[float] = None
    morgen_kwh: Optional[float] = None
    morgen_quelle: Optional[str] = None
    #: Das Wetter-Symbol von morgen (= ``naechste_tage[0].wetter_symbol``); ``None`` ohne Symbol.
    morgen_wetter_symbol: Optional[str] = None
    #: Der Stand «Morgen» der Quelle der Seite (K2-2): Tageswert und Stunde des Stands.
    morgen_stand_kwh: Optional[float] = None
    morgen_stand_stunde: Optional[int] = None
    spanne_heute: Optional[dict] = None
    spanne_morgen: Optional[dict] = None
    #: «der letzten 90 Tage» (eedc) oder «von der Quelle»; keine Aussage über den heutigen Tag.
    spanne_bezug: Optional[str] = None
    lage_satz: Optional[dict] = None


class HeuteSlot(BaseModel):
    """Ein Slot des Tagesverlaufs (Backward: Slot ``h`` = Stunde ``h−1`` bis ``h``; ``zeit`` wie die Live-Sicht)."""
    slot: int
    zeit: str
    #: Gemessen (kWh); leer nach der Messgrenze, in einer gebündelten Stunde und am Tag der älteren Tagesart.
    ist_kwh: Optional[float] = None
    #: Die Prognose der Quelle der Seite (Live-Sicht: eedc ``pv_ertrag_kw``, sonst ``pv_ml_prognose_kw``).
    prognose_kwh: Optional[float] = None
    #: Die Erwartung nach der Messgrenze (Prognose × Nachführ-Faktor); davor leer.
    erwartung_kwh: Optional[float] = None
    #: Das Profil des Stands «Morgen» der Quelle der Seite.
    morgen_kwh: Optional[float] = None
    band_unten_kwh: Optional[float] = None
    band_oben_kwh: Optional[float] = None


class QuellenLinie(BaseModel):
    """Eine weitere, an dieser Anlage gezählte Quelle: ihr letzter Stand von heute mit Stundenprofil (Mitschrift)."""
    quelle: str
    stand_stunde: int
    kwh: float
    stundenprofil: List[Optional[float]] = []


class NaechsterTag(BaseModel):
    datum: str
    kwh: Optional[float] = None
    #: Wessen Zahl: die Quelle der Seite oder ``eedc``, wo sie nicht so weit reicht (``rueckfall``).
    quelle: Optional[str] = None
    rueckfall: bool = False
    #: Das Wetter-Symbol des Tages vom Wetterdienst (Kanon, ``wetter_symbol_aus_tag``); ``None``, wenn der Kanon den Tag
    #: nicht trägt oder kein Symbol kennt («unknown») — die Sicht zeigt dann keines, statt Wetter vorzutäuschen.
    wetter_symbol: Optional[str] = None


class QuelleOhneLinie(BaseModel):
    """Regel F-21: eine Quelle des Home Assistant, die an dieser Anlage nicht gezählt wird — keine Linie, mit Grund."""
    quelle: str
    grund: str


class HeuteAntwort(BaseModel):
    """K3-9 «heute»."""
    anlage_id: int
    verfuegbar: bool = False
    #: Ohne Live-Daten der Grund der Live-Sicht (``keine_koordinaten``, ``abruf_fehlgeschlagen``).
    grund: Optional[str] = None
    #: Die Uhr der Antwort (ISO, Minuten) — die Linie «Jetzt» im Tagesverlauf (Stufe C4, O-2).
    stand: Optional[str] = None
    kopf: Optional[HeuteKopf] = None
    #: Am Bestandstag mit lieferndem sonstigem Erzeuger (ältere Tagesart, O-2/K3-7): ``True`` — die Fläche «Ist» bleibt leer,
    #: es gibt keinen Lage-Satz; der Client leitet das nicht selbst ab.
    ohne_pv_stunden: bool = False
    tagesverlauf: List[HeuteSlot] = []
    quellen_linien: List[QuellenLinie] = []
    naechste_tage: List[NaechsterTag] = []
    quellen_nicht_gezaehlt: List[QuelleOhneLinie] = []
    grundmenge: dict = {}


async def _anlage(db: AsyncSession, anlage_id: int) -> Anlage:
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")
    return anlage


def _slot_werte(live: dict, feld: str) -> dict[int, Optional[float]]:
    """Ein Feld der Stundenreihe der Live-Sicht je Slot (``zeit`` «HH:00» trägt Backward-Slot HH)."""
    return {int(str(p["zeit"]).split(":")[0]): p.get(feld) for p in (live.get("verbrauchsprofil") or [])}


def _naechste_tage(live: dict, kanon: Any, quelle: Optional[str]) -> list[NaechsterTag]:
    """Morgen bis in drei Tagen: die Zahl der Quelle der Seite (Live ``prognose_quelle_tage``), wo sie nicht so weit reicht
    die eedc-Zahl des Kanons mit ``rueckfall``; bei eedc der Kanon."""
    quelle_tage = live.get("prognose_quelle_tage") or []
    kanon_tage = list(getattr(kanon, "tage", None) or [])
    symbol = {str(t.datum): t.wetter_symbol for t in kanon_tage
              if t is not None and getattr(t, "wetter_symbol", None) not in (None, "unknown")}
    out = []
    for i in (1, 2, 3):
        eedc = kanon_tage[i] if i < len(kanon_tage) else None
        fremd = quelle_tage[i] if (quelle != "eedc" and i < len(quelle_tage)) else None
        if fremd is not None and fremd.get("kwh") is not None:
            out.append(NaechsterTag(datum=fremd["datum"], kwh=fremd["kwh"], quelle=quelle,
                                    wetter_symbol=symbol.get(str(fremd["datum"]))))
        elif eedc is not None:
            out.append(NaechsterTag(datum=str(eedc.datum), kwh=eedc.eedc_kwh, quelle="eedc", rueckfall=quelle != "eedc",
                                    wetter_symbol=symbol.get(str(eedc.datum))))
    return out


async def _ist_slots(db: AsyncSession, anlage_id: int, heute: date) -> tuple[dict[int, Optional[float]], bool]:
    """Das Ist je Slot (``pv_ist_heute``, Zählerlücken wie HA: eine gebündelte Stunde bleibt leer) und ob heute ein Tag der
    älteren Tagesart mit lieferndem sonstigem Erzeuger ist (dann keine Ist-Slots)."""
    from backend.api.routes.prognosen import _ist_heute
    from backend.services.energie_profil.pv_ist_heute import pv_ist_heute

    ist = await pv_ist_heute(db, anlage_id, heute)
    if ist.summe_kwh is not None:
        return {}, True
    p = (await _ist_heute(db, anlage_id, heute, datetime.now(), ist.zeilen)).ist_p
    gebuendelt = set(p.buendel_stunden or ())
    return {h: (v if h not in gebuendelt else None) for h, v in enumerate(p.slots_kw or [])}, False


def _tagesverlauf(live: dict, kanon: Any, ist: dict, morgen: Optional[list], quelle: Optional[str]) -> list[HeuteSlot]:
    """24 Slots: Ist (bis zur Messgrenze), Prognose der Quelle der Seite, Erwartung danach, Morgen-Profil, Band (eedc)."""
    from backend.core.berechnungen.prognose_nachfuehrung import slots_nachgefuehrt

    feld = "pv_ertrag_kw" if quelle == "eedc" else "pv_ml_prognose_kw"
    prognose = _slot_werte(live, feld) if (quelle == "eedc" or live.get("prognose_quelle_hat_profil")) else {}
    zeiten = {h: f"{h:02d}:00" for h in range(24)}
    grenze = getattr(kanon, "ist_bisher_bis_slot", None)
    faktor = live.get("pv_prognose_nachfuehr_faktor")
    reihe = [prognose.get(h) for h in range(24)]
    ab = 0 if grenze is None else grenze + 1
    erwartung = slots_nachgefuehrt(reihe, faktor, ab) or reihe
    band = live.get("spanne_heute") or {}
    unten, oben = band.get("stunden_unten_kwh") or [], band.get("stunden_oben_kwh") or []
    return [HeuteSlot(
        slot=h, zeit=zeiten[h],
        ist_kwh=ist.get(h) if (grenze is not None and h <= grenze) else None,
        prognose_kwh=reihe[h], erwartung_kwh=erwartung[h] if h >= ab else None,
        morgen_kwh=morgen[h] if morgen and h < len(morgen) else None,
        band_unten_kwh=unten[h] if h < len(unten) else None, band_oben_kwh=oben[h] if h < len(oben) else None,
    ) for h in range(24)]


async def _quellen_linien(db: AsyncSession, anlage, heute: date, quelle: Optional[str]) -> tuple[list, list]:
    """Regel F-21: je gezählter weiterer Quelle ihr letzter Stand von heute mit Profil; die nicht gezählten mit Grund."""
    from backend.services.prognose_genauigkeit_service import GUETE_QUELLEN, nicht_gezaehlt_genannt, quellen_der_anlage
    from backend.services.prognose_staende import letztes_profil

    quellen = await quellen_der_anlage(db, anlage)
    linien = []
    for q in GUETE_QUELLEN:
        if q == quelle or quellen.get(q) is not None:
            continue
        s = await letztes_profil(db, anlage.id, q, heute)
        if s is not None:
            linien.append(QuellenLinie(quelle=q, stand_stunde=s.stunde, kwh=s.kwh, stundenprofil=list(s.stundenprofil)))
    return linien, [QuelleOhneLinie(quelle=q, grund=g) for q, g in nicht_gezaehlt_genannt(quellen)]


@router.get("/heute/{anlage_id}", response_model=HeuteAntwort)
async def get_heute(anlage_id: int, db: AsyncSession = Depends(get_db)):
    """K3-9 «heute»: Kopf, Tagesverlauf, weitere Quellen und nächste Tage — gelesen, nicht gerechnet (Modulkopf)."""
    from backend.api.routes.live_wetter import get_live_wetter
    from backend.services.prognose_kanon import kanon_tagesprognose
    from backend.services.prognose_staende import stand_morgen

    anlage = await _anlage(db, anlage_id)
    live = await get_live_wetter(anlage_id=anlage_id, demo=False, db=db)
    if not live.get("verfuegbar"):
        return HeuteAntwort(anlage_id=anlage_id, grund=live.get("grund"))
    heute = date.today()
    uhr = datetime.now()
    kanon = await kanon_tagesprognose(db, anlage, days=4, skip_jitter=True)
    quelle = live.get("prognose_quelle")
    stand = await stand_morgen(db, anlage_id, quelle, heute) if quelle else None
    ist, ohne_pv_stunden = await _ist_slots(db, anlage_id, heute)
    naechste = _naechste_tage(live, kanon, quelle)
    linien, ohne_linie = await _quellen_linien(db, anlage, heute, quelle)
    grenze = getattr(kanon, "ist_bisher_bis_slot", None)
    kopf = HeuteKopf(
        quelle=quelle, quelle_hinweis=live.get("prognose_quelle_hinweis"),
        prognose_heute_kwh=live.get("pv_prognose_kwh"), erwartet_heute_kwh=live.get("pv_prognose_heute_rollend_kwh"),
        bis_jetzt_kwh=live.get("pv_ist_bisher_kwh"),
        bis_jetzt_gemessen_kwh=getattr(kanon, "ist_bisher_kwh", None) if grenze is not None else None,
        messgrenze_slot=grenze, rest_heute_kwh=live.get("pv_prognose_rest_kwh"),
        nachfuehr_faktor=live.get("pv_prognose_nachfuehr_faktor"),
        morgen_kwh=naechste[0].kwh if naechste else None, morgen_quelle=naechste[0].quelle if naechste else None,
        morgen_wetter_symbol=naechste[0].wetter_symbol if naechste else None,
        morgen_stand_kwh=stand.kwh if stand is not None else None,
        morgen_stand_stunde=stand.stunde if stand is not None else None,
        spanne_heute=live.get("spanne_heute"), spanne_morgen=live.get("spanne_morgen"),
        spanne_bezug=SPANNE_BEZUG_EEDC if quelle == "eedc" else SPANNE_BEZUG_QUELLE,
        lage_satz=live.get("lage_satz"),
    )
    return HeuteAntwort(
        anlage_id=anlage_id, verfuegbar=True, stand=uhr.isoformat(timespec="minutes"), kopf=kopf,
        ohne_pv_stunden=ohne_pv_stunden,
        tagesverlauf=_tagesverlauf(live, kanon, ist, stand.stundenprofil if stand is not None else None, quelle),
        quellen_linien=linien, naechste_tage=naechste, quellen_nicht_gezaehlt=ohne_linie,
        grundmenge={"kopf.spanne_heute.tage": "die jüngsten Tage mit Vortagswert und gemessenem Ist, höchstens 90 "
                                              "(ab 60) — eedc; eine fremde Quelle nennt keine Tage",
                    "kopf.spanne_morgen.tage": "die jüngsten Tage mit letztem Stand des Vortags (eedc) und gemessenem "
                                               "Ist, höchstens 90 (ab 60)"},
    )


# ── «steuern» ───────────────────────────────────────────────────────────────────────────────────────────────────────

#: Die Werte je Gruppe mit dem Verbrauchsmodell (``None`` = gemessen), N-392.
SPEICHER_WERTE: tuple[tuple[str, Optional[str]], ...] = (
    ("eedc_speicher_soc_prozent", None), ("eedc_speicher_voll", None), ("eedc_speicher_voll_um", "B"),
    ("eedc_speicher_voll_um_ts", "B"), ("eedc_speicher_leer_um_ts", "B"), ("eedc_speicher_reicht_bis_mitternacht", "B"),
)
UEBERSCHUSS_WERTE: tuple[tuple[str, Optional[str]], ...] = (
    ("eedc_ueberschuss_heute_kwh", None), ("eedc_ueberschuss_jetzt_kw", None), ("eedc_ueberschuss_verfuegbar", None),
    ("eedc_ueberschuss_prognose_heute_kwh", "A"), ("eedc_bestes_fenster_ab", "A"),
)
ABWEICHUNG_WERTE: tuple[tuple[str, Optional[str]], ...] = (
    ("eedc_prognose_abweichung_heute_prozent", None), ("eedc_prognose_auffaellig", None),
)
#: Die Geräte-Fenster und das Attribut ihrer Ersparnis (K3-11 Punkt 2); das Kühlfenster trägt keine Ersparnis in Cent.
FENSTER_ERSPARNIS: dict[str, Optional[str]] = {
    "wp_warmwasser_fenster_ab": "ersparnis_cent_vs_jetzt", "sonstiges_fenster_ab": "ersparnis_cent_vs_jetzt",
    "wp_heizfenster_stunden": "ersparnis_cent_vs_profil", "wp_kuehlfenster_ab": None,
}
MODELLE = {"A": "7-Tage-Profil der Live-Kachel (Überschuss, Fenster)",
           "B": "8-Wochen-Profil der Speicher-Simulation (voll um, leer um, reicht bis Mitternacht)"}


class SteuerWert(BaseModel):
    """Ein Wert des Sensor-Laufs: der Export-Sensor (Schlüssel, Name, gerundeter Wert, Einheit, Attribute), sein
    Verbrauchsmodell und ob er an Home Assistant geht (MQTT-Export an und der Sensor nicht abgewählt)."""
    sensor: SensorExportItem
    modell: Optional[str] = None
    an_home_assistant: bool = False


class FensterWert(BaseModel):
    """Ein Geräte-Fenster mit Kosten und Ersparnis aus seinen Attributen."""
    wert: SteuerWert
    kosten_cent: Optional[float] = None
    ersparnis_cent: Optional[float] = None
    #: ``ersparnis_cent_vs_jetzt`` oder ``ersparnis_cent_vs_profil`` (Heizfenster); ``None`` beim Kühlfenster.
    ersparnis_attribut: Optional[str] = None


class GeraetFenster(BaseModel):
    investition_id: int
    bezeichnung: Optional[str] = None
    typ: Optional[str] = None
    fenster: List[FensterWert] = []


class AchsenStunde(BaseModel):
    """Ein Platz der Stundenreihen in den Attributen (``stundenprofil_kwh``, ``kosten_profil_cent_kwh``,
    ``heizstrom_stundenprofil_kwh`` …) und die Stunde von heute, die er trägt: Beginn ``ab`` und Ende ``bis`` (ISO, wie
    die Fenster-Attribute ``ab``/``bis``). Backward: Platz ``s`` deckt ``[s−1, s)``; Platz 0 (gestern 23 Uhr) gehört nicht
    zu heute und fehlt."""
    platz: int
    ab: str
    bis: str


def _tagesachse(tag: date) -> list[AchsenStunde]:
    """Die Plätze 1 … 24 der Achse von ``tag`` mit ihrer Stunde — über ``uhrzeit_des_slots`` wie ``FensterKontext.slot_iso``."""
    from backend.core.berechnungen.zeittarif import uhrzeit_des_slots
    from backend.services.ha_export_fenster import SLOTS_JE_TAG

    def iso(platz: int) -> str:
        return uhrzeit_des_slots(tag, platz).astimezone().isoformat()

    return [AchsenStunde(platz=s, ab=iso(s), bis=iso(s + 1)) for s in range(1, SLOTS_JE_TAG + 1)]


class SteuernAntwort(BaseModel):
    """K3-9 «steuern»."""
    anlage_id: int
    #: Die Uhr des Sensor-Laufs.
    stand: str
    #: Der MQTT-Export (Auto-Publish) ist an — sonst geht kein Wert an Home Assistant.
    export_aktiviert: bool = False
    speicher: List[SteuerWert] = []
    ueberschuss: List[SteuerWert] = []
    abweichung: List[SteuerWert] = []
    #: K3-6, Modell A, kein Sensor: der erwartete Überschuss, wenn das Auto heute nicht lädt.
    ueberschuss_vor_dem_auto_kwh: Optional[float] = None
    #: Woran «nichts zu verschieben» den erwarteten Überschuss misst: ``ueberschuss_vor_dem_auto_kwh`` oder der Sensor
    #: ``eedc_ueberschuss_prognose_heute_kwh``; ``None`` ohne beide.
    erwarteter_ueberschuss_aus: Optional[str] = None
    #: K3-11: ``None`` ohne erwarteten Überschuss (keine Grundlage).
    nichts_zu_verschieben: Optional[bool] = None
    nichts_zu_verschieben_schwelle_kwh: float
    fenster: List[GeraetFenster] = []
    modelle: dict = {}
    #: Die Stunde je Platz der Stundenreihen (Plätze 1 … 24 von heute) — für die Tagesleiste (12.12.2026).
    tagesachse: List[AchsenStunde] = []


def _werte(sensor_values, gruppe, an_ha) -> list[SteuerWert]:
    je_key = {sv.definition.key: sv for sv in sensor_values if sv.value is not None}
    return [SteuerWert(sensor=SensorExportItem.von_sensorwert(je_key[k]), modell=m, an_home_assistant=an_ha(k))
            for k, m in gruppe if k in je_key]


def _fenster_der_geraete(gerechnet, an_ha) -> tuple[list[GeraetFenster], list]:
    geraete, ersparnisse = [], []
    for inv, werte in gerechnet:
        fenster = []
        for sv in werte:
            key = sv.definition.key
            if key not in FENSTER_ERSPARNIS or sv.value is None:
                continue
            attr = FENSTER_ERSPARNIS[key]
            z = sv.zusatz_attribute or {}
            ersparnis = z.get(attr) if attr else None
            ersparnisse.append(ersparnis)
            fenster.append(FensterWert(
                wert=SteuerWert(sensor=SensorExportItem.von_sensorwert(sv), modell="A", an_home_assistant=an_ha(key)),
                kosten_cent=z.get("kosten_cent"), ersparnis_cent=ersparnis, ersparnis_attribut=attr,
            ))
        if fenster:
            geraete.append(GeraetFenster(investition_id=inv.id, bezeichnung=inv.bezeichnung, typ=inv.typ, fenster=fenster))
    return geraete, ersparnisse


async def steuern_antwort(db: AsyncSession, anlage, *, jetzt: Optional[datetime] = None) -> SteuernAntwort:
    """Ein Sensor-Lauf der Anlage (Anlage, dann die Geräte mit Verteilung) und die Werte daraus — ``jetzt`` ist die Uhr
    der Steuerungs-Sensoren wie in ``calculate_anlage_sensors`` (Proben stellen sie)."""
    from backend.api.routes.ha_export.anlage_sensoren import calculate_anlage_sensors
    from backend.api.routes.ha_export.sensoren import geraete_sensoren_der_anlage
    from backend.core.berechnungen.heute_steuern import NICHTS_ZU_VERSCHIEBEN_SCHWELLE_KWH, nichts_zu_verschieben
    from backend.services.mqtt_broker_settings import abgewaehlte_sensoren, export_aktiviert

    uhr = jetzt or datetime.now()
    kontext: dict = {}
    sensor_values = await calculate_anlage_sensors(db, anlage, skip_jitter=True, kontext_out=kontext, jetzt=uhr)
    # Ohne Monatszeile steigt der Anlagen-Rechner früh aus (kein Fenster-Kontext, kein Tarif im Kontext): die Geräte
    # tragen dann auch im REST-Export kein Fenster.
    gerechnet = await geraete_sensoren_der_anlage(db, anlage, kontext, kontext.get("strompreis"))
    export_an = await export_aktiviert(db)
    abgewaehlt = await abgewaehlte_sensoren(db)

    def an_ha(key: str) -> bool:
        return export_an and key not in abgewaehlt

    geraete, ersparnisse = _fenster_der_geraete(gerechnet, an_ha)
    vor_dem_auto = (kontext.get("prognose") or {}).get("ueberschuss_vor_dem_auto_kwh")
    prognose_sensor = next((sv for sv in sensor_values if sv.definition.key == "eedc_ueberschuss_prognose_heute_kwh"
                            and sv.value is not None), None)
    if vor_dem_auto is not None:
        erwartet, aus = vor_dem_auto, "ueberschuss_vor_dem_auto_kwh"
    elif prognose_sensor is not None:
        erwartet, aus = prognose_sensor.value, "eedc_ueberschuss_prognose_heute_kwh"
    else:
        erwartet, aus = None, None
    return SteuernAntwort(
        anlage_id=anlage.id, stand=uhr.isoformat(timespec="seconds"), export_aktiviert=export_an,
        speicher=_werte(sensor_values, SPEICHER_WERTE, an_ha), ueberschuss=_werte(sensor_values, UEBERSCHUSS_WERTE, an_ha),
        abweichung=_werte(sensor_values, ABWEICHUNG_WERTE, an_ha),
        ueberschuss_vor_dem_auto_kwh=vor_dem_auto, erwarteter_ueberschuss_aus=aus,
        nichts_zu_verschieben=nichts_zu_verschieben(ersparnisse, erwartet),
        nichts_zu_verschieben_schwelle_kwh=NICHTS_ZU_VERSCHIEBEN_SCHWELLE_KWH,
        fenster=geraete, modelle=MODELLE, tagesachse=_tagesachse(uhr.date()),
    )


@router.get("/heute/{anlage_id}/steuern", response_model=SteuernAntwort)
async def get_heute_steuern(anlage_id: int, db: AsyncSession = Depends(get_db)):
    """K3-9 «steuern»: die Steuer-Werte aus einem Sensor-Lauf — gelesen, nicht gerechnet (Modulkopf)."""
    return await steuern_antwort(db, await _anlage(db, anlage_id))
