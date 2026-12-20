"""
Prognosen → Güte — Prognose gegen das gemessene Ist (Stufen C3/C4 «App: Prognose-Seiten»).

GET /api/aussichten/prognosen/{anlage_id}/genauigkeit  (nur noch die Felder der Güte in kWh; die alten Felder — MAPE/MPE,
    Asymmetrie, Ausreißer, ``beste_quelle``, ``tage[]`` — sind mit der Stufe C4 (O-10) entfallen, kein Client liest sie)
GET /api/aussichten/prognosen/{anlage_id}/guete · …/guete/kalender · …/guete/lagen · …/staende  (K3-9, Stufe C3)

Ausgelagert aus ``prognosen.py`` (Teilung T3, Stufe C3 «App: Prognose-Seiten», 11.12.2026) — nur verschoben. Pfad
und Antwortmodell unverändert: ``prognosen.py`` hängt ``router`` dieses Moduls an seinen eigenen (main.py bindet
weiter nur ``prognosen.router`` unter ``/api/aussichten``) und importiert die Namen wieder (Re-Export). Eine feste
Uhr (``date``) für diese Route gehört an dieses Modul.
"""

from datetime import date, timedelta
from typing import Literal, Optional, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from backend.core.exceptions import not_found
from backend.api.deps import get_db
from backend.models.anlage import Anlage
from backend.models.tages_energie_profil import TagesZusammenfassung
from backend.services.prognose_genauigkeit_service import (
    ZEITPUNKT_STANDARD,
    Stand,
    Zeitpunkt,
)

router = APIRouter()
#: Der Datums-Typ selbst — Proben ersetzen ``date`` dieses Moduls durch eine feste Uhr; die Typprüfung des Parameters
#: ``tag`` (Route «staende») bleibt am echten Typ.
_DATUM = date


class GueteZeile(BaseModel):
    """Eine Zeile der Güte-Tabelle («App: Prognose-Seiten» C3, K3-3): eine Quelle oder eine Vergleichsgröße, in kWh gegen
    das gemessene Ist über die gemeinsamen Tage der Tabelle."""
    #: ``eedc`` · ``openmeteo`` («Wetterdienst ohne Korrektur») · ``solcast`` · ``sfml`` · ``noxcast`` · ``wie_gestern`` ·
    #: ``monatsmittel`` (langjähriges Monatsmittel aus der aktiven PVGIS-Prognose).
    quelle: str
    art: Literal["quelle", "vergleich"]
    #: Mittel von |Prognose − Ist| (kWh, eine Stelle).
    tagesfehler_kwh: Optional[float] = None
    #: Mittel von Prognose − Ist (kWh, eine Stelle; + = im Mittel zu hoch).
    schieflage_kwh: Optional[float] = None
    #: Σ|Prognose − Ist| ÷ Σ Ist (ganze Prozent); ``None`` bei Σ Ist = 0.
    fehler_je_ertrag_prozent: Optional[int] = None
    #: Tage, an denen die Prognose höchstens 25 % (mindestens 1 kWh) danebenlag, und ihr Anteil (ganze Prozent).
    treffer_tage: int = 0
    treffer_prozent: Optional[int] = None


class GueteTabelleAntwort(BaseModel):
    """K3-3: eine Güte-Tabelle eines Stands — «Prognosegüte» (Mindestfall: eedc, Wetterdienst ohne Korrektur, «wie
    gestern», Monatsmittel) oder «Quellen-Vergleich» (jede gezählte Quelle), jede über ihre eigenen gemeinsamen Tage."""
    stand: Stand
    #: Gemeinsame Tage DIESER Tabelle (jede ihrer Zeilen hat an jedem dieser Tage einen Wert, mit Tagesvergleich und Ist).
    tage: int = 0
    #: ``False`` unter 20 gemeinsamen Tagen — die Zahlen stehen trotzdem da.
    belastbar: bool = False
    #: Erster und letzter gemeinsamer Tag DIESER Tabelle (ISO-Datum; ``None`` ohne gemeinsamen Tag) — die Kopfzeile nennt
    #: die gezählten Tage, nicht das Abfrage-Fenster. Dazwischen können Tage fehlen; ``tage`` nennt ihre Zahl.
    erster_tag: Optional[str] = None
    letzter_tag: Optional[str] = None
    zeilen: List[GueteZeile] = []
    #: ``keine_aktive_prognose``, wenn die Zeile «Monatsmittel» fehlt, weil keine PVGIS-Prognose aktiv ist.
    monatsmittel_fehlt: Optional[str] = None


class QuelleNichtGezaehlt(BaseModel):
    """Regel F-21: eine Quelle des Home Assistant, die an dieser Anlage weder gezeigt noch gezählt wird, mit Grund."""
    quelle: str
    #: ``nicht_gewaehlt`` — Home Assistant führt die Quelle, an dieser Anlage ist sie nicht gewählt · ``keine_mitschrift``
    #: — an diese Anlage schreibt die Mitschrift nicht.
    grund: Literal["nicht_gewaehlt", "keine_mitschrift"]


class NutzenMonat(BaseModel):
    """K3-4: um wie viele kWh je Tag die gelernte Korrektur die Prognose im Monat näher ans Ist gebracht hat."""
    monat: str
    #: kWh je Tag, eine Stelle; + = die Korrektur half.
    nutzen_kwh_je_tag: Optional[float] = None
    tage: int = 0


class GenauigkeitsResponse(BaseModel):
    """Die Güte der Route ``/genauigkeit`` (K3-3, K3-2, K3-4, Regel F-21). Seit der Stufe C4 (O-10) nur diese Felder: die
    alten Felder (MAPE/MPE je Quelle, Asymmetrie, Ausreißer, ``beste_quelle``, ``tage[]``, Wächter-Prozente) liest kein
    Client mehr — die Seite liest die Route ``…/guete``. Der Sensor ``eedc_mae_prozent`` rechnet im Service
    (``prognose_genauigkeit_service.eedc_mae_prozent``), nicht über diese Route."""
    #: «App: Prognose-Seiten» C3 (K3-3, K3-2): die Güte in kWh je Stand — Tabelle «Prognosegüte» (Mindestfall).
    guete: Optional[GueteTabelleAntwort] = None
    #: Tabelle «Quellen-Vergleich» (jede gezählte Quelle) über ihre eigenen gemeinsamen Tage.
    quellen_vergleich: Optional[GueteTabelleAntwort] = None
    #: Regel F-21: Quellen des Home Assistant, die an dieser Anlage nicht gezeigt und nicht gezählt werden, mit Grund.
    quellen_nicht_gezaehlt: List[QuelleNichtGezaehlt] = []
    #: K3-4: Nutzen der gelernten Korrektur je Kalendermonat des Zeitraums.
    korrektur_nutzen_je_monat: List[NutzenMonat] = []


@router.get("/prognosen/{anlage_id}/genauigkeit", response_model=GenauigkeitsResponse)
async def get_prognosen_genauigkeit(
    anlage_id: int,
    tage: int = Query(default=30, ge=7, le=90, description="Anzahl Tage für Genauigkeit"),
    zeitpunkt: Zeitpunkt = Query(
        default=ZEITPUNKT_STANDARD,
        description="Stand der Güte-Tabelle, wenn ``stand`` fehlt: day_ahead → vortag, mittag, abend",
    ),
    stand: Optional[Stand] = Query(
        default=None,
        description="Stand der Güte-Tabelle (Feld guete): vortag, morgen, mittag oder abend; ohne Angabe der Stand "
                    "zum Zeitpunkt (day_ahead → vortag).",
    ),
    db: AsyncSession = Depends(get_db),
):
    """Die Güte der letzten N Tage (Tage ``heute − tage`` bis gestern) — Felder ``guete``, ``quellen_vergleich``,
    ``quellen_nicht_gezaehlt``, ``korrektur_nutzen_je_monat`` (``_guete_felder``)."""
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich

    # Direktaufrufe ohne Parameter (Tests) bekommen das Query-Objekt — alles außer "abend"/"mittag" ist Day-Ahead.
    zeitpunkt = zeitpunkt if zeitpunkt in ("abend", "mittag") else ZEITPUNKT_STANDARD
    stand = stand if isinstance(stand, str) else None
    anlage = await _anlage(db, anlage_id)
    von = date.today() - timedelta(days=tage)
    tage_daten = (await db.execute(
        select(TagesZusammenfassung).where(
            TagesZusammenfassung.anlage_id == anlage_id,
            TagesZusammenfassung.datum >= von,
            TagesZusammenfassung.datum < date.today(),
        ).order_by(TagesZusammenfassung.datum)
    )).scalars().all()
    # ⭐ Zählerlücken wie HA (§2): Tage um ein Mitternachtsbündel (D und D+1) und Tage mit verworfener PV zählen in keiner
    # Güte — ihr Tageswert ist um die Energie der Lücke verschoben (wie im HA-Dashboard).
    ohne_vergleich = await tage_ohne_tagesvergleich(
        db, anlage_id, "pv", von=von, bis=date.today() - timedelta(days=1),
    )
    return GenauigkeitsResponse(**await _guete_felder(db, anlage, tage_daten, ohne_vergleich, stand, zeitpunkt))


def _kennzahlen_felder(k) -> dict:
    """Die Felder einer Zeile aus den Layer-Kennzahlen; ohne gemeinsamen Tag keine Kennzahl."""
    if k is None:
        return {}
    return {f: getattr(k, f) for f in ("tagesfehler_kwh", "schieflage_kwh", "fehler_je_ertrag_prozent", "treffer_tage",
                                       "treffer_prozent")}


async def _guete_felder(db: AsyncSession, anlage, tage_daten, ohne_vergleich, stand, zeitpunkt) -> dict:
    """«App: Prognose-Seiten» C3: die Felder der Güte (K3-3, K3-2, K3-4, Regel F-21) aus den Tageszeilen des Fensters und
    den Tagen ohne Tagesvergleich. F-21 entscheidet VOR der Tabelle. Das Ist ist das gemessene
    (``pv_ist_gemessen_je_tag``, Sitzung 4 Punkt 0): ein Tag ohne PV-Schlüssel zählt nicht."""
    from backend.services.energie_profil.pv_ist_heute import pv_ist_gemessen_je_tag
    from backend.services.prognose_genauigkeit_service import (
        guete_tabellen,
        korrektur_nutzen_je_monat,
        quellen_der_anlage,
        stand_der_anfrage,
    )

    ist_je_tag = await pv_ist_gemessen_je_tag(db, anlage.id, tage_daten)
    quellen = await quellen_der_anlage(db, anlage)
    tabellen = await guete_tabellen(db, anlage.id, tage_daten, ist_je_tag, ohne_vergleich,
                                    stand_der_anfrage(stand, zeitpunkt), quellen)
    return {
        "guete": _tabelle_antwort(tabellen.mindestfall),
        "quellen_vergleich": _tabelle_antwort(tabellen.quellen_vergleich),
        "quellen_nicht_gezaehlt": _nicht_gezaehlt(quellen),
        "korrektur_nutzen_je_monat": [NutzenMonat(monat=m, nutzen_kwh_je_tag=n, tage=t)
                                      for m, n, t in korrektur_nutzen_je_monat(tage_daten, ist_je_tag, ohne_vergleich)],
    }


# ── K3-9 · Lese-Routen der Güte (Stufe C3, Sitzung 6) — ohne Aufrufer bis C4 ───────────────────────────────────────────
#
# Die Routen rechnen nichts: Tage, Ist, Regel F-21 und Tabelle kommen aus ``prognose_genauigkeit_service.guete_grundlage``
# (eine Lesart: ``pv_ist_gemessen_je_tag`` und ``tage_ohne_tagesvergleich``, nie ``tage[]`` der alten Felder), die Kennzahlen
# und die Kalender-Stufe aus dem Layer. Jede Tageszahl nennt ihre Grundmenge (Feld ``grundmenge``).

#: Die Grundmengen der Tageszahlen (Feldpfad → Satz).
GRUNDMENGE_GUETE = ("gemeinsame Tage der Tabelle «Prognosegüte» (Mindestfall: eedc, Wetterdienst ohne Korrektur, «wie "
                    "gestern», Monatsmittel — soweit vorhanden) des Stands im Fenster von … bis: jede dieser Zeilen hat an "
                    "jedem dieser Tage einen Wert, mit Tagesvergleich und gemessenem Ist; ``erster_tag``/``letzter_tag`` "
                    "der Tabelle sind der erste und der letzte dieser Tage")
GRUNDMENGE_QUELLEN_VERGLEICH = ("gemeinsame Tage der Tabelle «Quellen-Vergleich» (jede gezählte Quelle) des Stands im Fenster "
                                "von … bis: jede Quelle der Tabelle hat an jedem dieser Tage einen Wert, mit Tagesvergleich "
                                "und gemessenem Ist; ``erster_tag``/``letzter_tag`` der Tabelle sind der erste und der "
                                "letzte dieser Tage")
GRUNDMENGE_TAGE_LISTE = ("jeder Kalendertag des Fensters von … bis; Grund leer genau an den gemeinsamen Tagen der Tabelle "
                         "«Prognosegüte», Ist leer nur ohne PV-Schlüssel")
GRUNDMENGE_KALENDER = ("gemeinsame Tage der Tabelle «Prognosegüte», an denen auch die Quelle der Kacheln einen Wert hat — für "
                       "eedc und den Wetterdienst ohne Korrektur genau die Tage der Tabelle")
GRUNDMENGE_WAECHTER = ("Tage des Korrektur-Wächters: die letzten 30 Tage mit Tagesvergleich und einem Ist über 0,5 kWh — "
                       "unabhängig vom Zeitraum und vom Stand der Seite")
GRUNDMENGE_LERNTAGE = ("Tage des Lernfaktors (Stufe «gesamt»): die letzten 30 Tage mit Tagesvergleich und mit Prognose und Ist "
                       "über 0,5 kWh — unabhängig vom Zeitraum und vom Stand der Seite")
GRUNDMENGE_NUTZEN = ("Tage des Monats im Fenster mit Tagesvergleich, gemessenem Ist und beiden Day-Ahead-Profilen (roh und "
                     "korrigiert) — unabhängig von der Regel F-21 und vom Stand")


class GueteTag(BaseModel):
    """O-5 (Stufe C4, Tages-Ist neben der Güte): ein Kalendertag des Fensters."""
    datum: str
    #: Das gezählte Ist (``pv_ist_gemessen_je_tag``): ``None`` ohne PV-Schlüssel — ein Tag mit gemessenen 0 kWh steht mit 0.
    ist_kwh: Optional[float] = None
    #: ``None`` an den gemeinsamen Tagen der Tabelle; sonst ``kein_ist`` · ``ohne_tagesvergleich`` · ``keine_prognose`` ·
    #: ``nicht_in_allen_zeilen`` (wie der Kalender, für die ganze Tabelle) · ``pv_randluecke`` (HP-3: der PV-Zähler deckt
    #: den Tag nicht ganz — wie der Kalender; ``ist_kwh`` bleibt ``None``).
    grund: Optional[str] = None
    #: Die Prognose je Zeile der Tabelle (Name → kWh) — nur, wo die Zeile an dem Tag einen Wert hat; an einem Tag, den die
    #: Tabelle nicht zählt, die Prognose jeder gezählten Quelle (O-10), ohne die Vergleichsgrößen.
    werte: dict = {}
    #: O-10 (Stufe C4, 7-Tage-Vergleich): das Tages-Wettersymbol (#296 #2) und die Tageshöchsttemperatur (°C, wie die
    #: Tageszeile sie führt; der Client formatiert sie wie die kommenden Tage).
    wetter_symbol: Optional[str] = None
    temperatur_max_c: Optional[float] = None


class KorrekturStand(BaseModel):
    """O-5 (Stufe C4): der Stand des Wächters «Korrektur nur, wenn sie hilft» (``prognose_korrektur_nutzen``), ohne seine
    Prozent-Zahlen. Er zählt anders als der Nutzen je Monat: nur Tage mit mehr als 0,5 kWh Ist."""
    ausgesetzt: bool
    #: Tage des Wächters: die letzten ``fenster_tage`` Tage mit Tagesvergleich und einem Ist über 0,5 kWh.
    tage: int
    fenster_tage: int


class LerntageStand(BaseModel):
    """O-10 (Stufe C4): wie viele Tage die Stufe «gesamt» des Lernfaktors heute nutzen kann — die Zahl des Hinweises
    «eedc-Prognose nicht verfügbar … (n von 7 Tagen)» (``lernfaktor.lerntage_gesamt``)."""
    tage: int
    mindest_tage: int
    fenster_tage: int


class GueteRouteAntwort(BaseModel):
    """K3-9 ``…/guete``: die zwei Güte-Tabellen eines Zeitraums und Stands («Prognosegüte» im Mindestfall und
    «Quellen-Vergleich», jede mit eigenen gemeinsamen Tagen), die nicht gezählten Quellen, Nutzen."""
    anlage_id: int
    von: str
    bis: str
    zeitraum_tage: int
    #: Tabelle «Prognosegüte» (O-5, Mindestfall): eedc, Wetterdienst ohne Korrektur, «wie gestern», Monatsmittel.
    guete: GueteTabelleAntwort
    #: Tabelle «Quellen-Vergleich» (O-6): jede gezählte Quelle, über ihre eigenen gemeinsamen Tage.
    quellen_vergleich: GueteTabelleAntwort
    #: Unter so vielen gemeinsamen Tagen ist eine Tabelle «noch nicht belastbar» (``belastbar`` je Tabelle).
    belastbar_ab_tagen: int
    quellen_nicht_gezaehlt: List[QuelleNichtGezaehlt] = []
    korrektur_nutzen_je_monat: List[NutzenMonat] = []
    grundmenge: dict = {}
    #: O-6 (Stufe C4): die Quelle dieser Anlage — die gewünschte, wenn sie gezählt wird, sonst ``eedc`` (wie der Kalender).
    quelle_der_anlage: str = "eedc"
    #: O-6: für SFML und NoxCast (nur gezählt) der erste Tag der Mitschrift an dieser Anlage (ISO-Datum).
    mitschrift_seit: dict = {}
    #: O-5: jeder Kalendertag des Fensters mit gezähltem Ist, Grund und Prognose je Zeile.
    tage_liste: List[GueteTag] = []
    #: O-5: Stand des Korrektur-Wächters.
    korrektur_status: Optional[KorrekturStand] = None
    #: O-10: Tage, die der Lernfaktor (Stufe «gesamt») heute nutzen kann.
    lernfaktor_lerntage: Optional[LerntageStand] = None


class KalenderTag(BaseModel):
    datum: str
    #: Prognose − Ist (kWh, eine Stelle; + = zu hoch) — nur an den gemeinsamen Tagen der Güte.
    abweichung_kwh: Optional[float] = None
    stufe: Optional[Literal["treffer", "zu_hoch", "zu_niedrig"]] = None
    #: ohne Abweichung: ``kein_ist`` (kein PV-Schlüssel) · ``ohne_tagesvergleich`` · ``keine_prognose`` ·
    #: ``nicht_in_allen_zeilen`` (eine andere Zeile der Tabelle hat an dem Tag keinen Wert) · ``pv_randluecke`` (HP-3: der
    #: PV-Zähler deckt den Tag nicht ganz, wie die Tage neben der Güte).
    grund: Optional[str] = None


class KalenderAntwort(BaseModel):
    """O-7 ``…/guete/kalender``: je Kalendertag des Fensters Abweichung und Stufe der gewählten Quelle (Standard: die
    Quelle der Seite), die Stufen-Grenzen als Feld."""
    anlage_id: int
    von: str
    bis: str
    stand: Stand
    quelle: str
    #: Hat die Quelle eine Zeile (Prognosegüte oder Quellen-Vergleich)? Ohne Zeile ist kein Tag gefärbt.
    zeile_vorhanden: bool
    #: Ist die Quelle eine Zeile der Tabelle «Prognosegüte» (eedc, Wetterdienst ohne Korrektur)? Dann sind die gefärbten
    #: Tage genau deren gemeinsame Tage (``tage_mit_abweichung == tage``); bei einer fremden Quelle die davon, an denen
    #: auch sie einen Wert hat.
    quelle_in_prognoseguete: bool = False
    #: F-21: gesetzt, wenn die gewählte Quelle an dieser Anlage nicht gezählt wird.
    quelle_nicht_gezaehlt: Optional[str] = None
    tage: int
    tage_mit_abweichung: int
    stufen_grenzen: dict
    tage_liste: List[KalenderTag] = []
    quellen_nicht_gezaehlt: List[QuelleNichtGezaehlt] = []
    grundmenge: dict = {}


class GueteGruppe(BaseModel):
    """Die Güte einer Wetterlage oder eines Monats über die gemeinsamen Tage dieser Gruppe."""
    gruppe: str
    tage: int
    zeilen: List[GueteZeile] = []


class GruppenTabelle(BaseModel):
    """O-8: eine Tabelle aufgeteilt nach Wetterlage und nach Monat — die Tage aller Gruppen ergeben ``tage``."""
    tage: int
    lagen: List[GueteGruppe] = []
    monate: List[GueteGruppe] = []


class LagenAntwort(BaseModel):
    """O-8 ``…/guete/lagen``: die Güte je Wetterlage (klar · diffus · wechselhaft · ohne_wetter) und je Monat, Nutzen der
    Korrektur je Monat — zweimal, wie die zwei Tabellen: ``tage``/``lagen``/``monate`` die Zeilen der Tabelle
    «Prognosegüte» über deren gemeinsame Tage, ``quellen_vergleich`` die Quellen über die Tage des Quellen-Vergleichs."""
    anlage_id: int
    von: str
    bis: str
    stand: Stand
    tage: int
    lagen: List[GueteGruppe] = []
    monate: List[GueteGruppe] = []
    quellen_vergleich: Optional[GruppenTabelle] = None
    korrektur_nutzen_je_monat: List[NutzenMonat] = []
    quellen_nicht_gezaehlt: List[QuelleNichtGezaehlt] = []
    #: Die Regel der Einteilung (Satz) — die Klasse der meisten Stunden mit Strahlung, Gleichstand «wechselhaft».
    lage_regel: str = ""
    grundmenge: dict = {}


class StandZeile(BaseModel):
    """Eine Stunde der Mitschrift: je gezählter Quelle der Tagesertrag, den sie in dieser Stunde für den Tag nannte."""
    stand_tag: str
    stunde: int
    werte: dict = {}


class StaendeAntwort(BaseModel):
    """O-8 ``…/staende``: die stündlichen Stände eines Tages (vom Vortag und vom Tag selbst), das Ist als Ziel."""
    anlage_id: int
    tag: str
    quellen: List[str] = []
    zeilen: List[StandZeile] = []
    #: Das gemessene Ist des Tages (``pv_ist_gemessen_je_tag``); ``None`` mit ``ist_grund``.
    ist_kwh: Optional[float] = None
    #: ``kein_ist`` (kein PV-Schlüssel, keine Tageszeile) · ``pv_randluecke`` (HP-3: der PV-Zähler deckt den Tag nicht
    #: ganz) · ``heute_laeuft`` (der Tag ist nicht vorbei).
    ist_grund: Optional[str] = None
    #: ``False`` an einem Tag ohne Tagesvergleich (Mitternachtsbündel, verworfene PV) — das Ist steht, zählt aber in keiner
    #: Güte.
    tagesvergleich: bool = True
    #: C5 (Diagramm «Stände eines Tages»): der Treffer-Bereich um das Ist — eine Prognose zwischen den zwei Grenzen
    #: (eingeschlossen) zählte als Treffer (``prognose_genauigkeit.treffer_bereich_kwh``, dieselbe Regel wie die Kennzahl
    #: «Treffer»). ``None`` ohne Ist und an einem Tag ohne Tagesvergleich (dort zählt kein Stand in einer Güte). Die untere
    #: Grenze kann unter 0 liegen (Ist unter 1 kWh).
    treffer_unten_kwh: Optional[float] = None
    treffer_oben_kwh: Optional[float] = None
    quellen_nicht_gezaehlt: List[QuelleNichtGezaehlt] = []


async def _anlage(db: AsyncSession, anlage_id: int):
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")
    return anlage


def _nicht_gezaehlt(quellen: dict) -> list:
    """F-21: die nicht gezählten Quellen mit Grund — ohne die, die es an der Installation nicht gibt (Stufe C4)."""
    from backend.services.prognose_genauigkeit_service import nicht_gezaehlt_genannt
    return [QuelleNichtGezaehlt(quelle=q, grund=g) for q, g in nicht_gezaehlt_genannt(quellen)]


def _tabelle_antwort(tabelle) -> GueteTabelleAntwort:
    return GueteTabelleAntwort(
        stand=tabelle.stand, tage=tabelle.tage, belastbar=tabelle.belastbar,
        erster_tag=tabelle.gemeinsame_tage[0].isoformat() if tabelle.gemeinsame_tage else None,
        letzter_tag=tabelle.gemeinsame_tage[-1].isoformat() if tabelle.gemeinsame_tage else None,
        zeilen=[GueteZeile(quelle=name, art=art, **_kennzahlen_felder(k)) for name, art, k in tabelle.zeilen],
        monatsmittel_fehlt=tabelle.monatsmittel_fehlt,
    )


def _nutzen(g) -> list:
    from backend.services.prognose_genauigkeit_service import korrektur_nutzen_je_monat
    return [NutzenMonat(monat=m, nutzen_kwh_je_tag=n, tage=t)
            for m, n, t in korrektur_nutzen_je_monat(g.tageszeilen, g.ist_je_tag, g.ohne_vergleich)]


async def _grundlage(db: AsyncSession, anlage, tage: int, stand: Optional[str]):
    from backend.services.prognose_genauigkeit_service import guete_grundlage, stand_der_anfrage
    # Direktaufrufe (Tests) bekommen das Query-Objekt — dann der Standard.
    tage = tage if isinstance(tage, int) else 30
    return await guete_grundlage(db, anlage, heute=date.today(), tage=tage,
                                 stand=stand_der_anfrage(stand if isinstance(stand, str) else None, ZEITPUNKT_STANDARD))


@router.get("/prognosen/{anlage_id}/guete", response_model=GueteRouteAntwort)
async def get_guete(
    anlage_id: int,
    tage: int = Query(default=30, ge=7, le=90, description="Zeitraum in Tagen (die Seite bietet 14, 30, 90)"),
    stand: Optional[Stand] = Query(default=None, description="vortag (Standard), morgen, mittag oder abend"),
    db: AsyncSession = Depends(get_db),
):
    """K3-9: die Güte-Tabelle (K3-3, K3-2) eines Zeitraums und Stands mit Mindestfall, Regel F-21 und Nutzen (K3-4)."""
    from backend.core.berechnungen.prognose_genauigkeit import GUETE_BELASTBAR_AB_TAGEN

    anlage = await _anlage(db, anlage_id)
    g = await _grundlage(db, anlage, tage, stand)
    return GueteRouteAntwort(
        anlage_id=anlage_id, von=g.von.isoformat(), bis=g.bis.isoformat(), zeitraum_tage=(g.bis - g.von).days + 1,
        guete=_tabelle_antwort(g.mindestfall), quellen_vergleich=_tabelle_antwort(g.quellen_vergleich),
        belastbar_ab_tagen=GUETE_BELASTBAR_AB_TAGEN,
        quellen_nicht_gezaehlt=_nicht_gezaehlt(g.quellen), korrektur_nutzen_je_monat=_nutzen(g),
        grundmenge={"guete.tage": GRUNDMENGE_GUETE, "quellen_vergleich.tage": GRUNDMENGE_QUELLEN_VERGLEICH,
                    "korrektur_nutzen_je_monat[].tage": GRUNDMENGE_NUTZEN,
                    "tage_liste[]": GRUNDMENGE_TAGE_LISTE, "korrektur_status.tage": GRUNDMENGE_WAECHTER,
                    "lernfaktor_lerntage.tage": GRUNDMENGE_LERNTAGE},
        **await _seite_der_guete(db, anlage, g),
    )


async def _seite_der_guete(db: AsyncSession, anlage, g) -> dict:
    """O-5, O-6 und O-10 (Stufe C4, Gesetzt 4): die Felder, die die Seite neben der Tabelle braucht — aus vorhandenen
    Lesestellen, ohne neuen Rechenweg (Quelle der Seite, erster Stand der Mitschrift, Tage des Fensters mit Wettersymbol,
    Stand des Korrektur-Wächters, Tage des Lernfaktors)."""
    from backend.core.berechnungen.prognose_korrektur_nutzen import KORREKTUR_FENSTER_TAGE
    from backend.services.lernfaktor import LERNFAKTOR_FENSTER_TAGE, LERNFAKTOR_MINDEST_TAGE, lerntage_gesamt
    from backend.services.prognose_genauigkeit_service import NUR_MITSCHRIFT, tage_der_tabelle, wetter_symbol_je_tag
    from backend.services.prognose_korrektur_nutzen import korrektur_nutzen
    from backend.services.prognose_staende import erster_stand_je_quelle

    from backend.services.energie_profil.pv_ist_heute import pv_randluecke_tage

    seit = await erster_stand_je_quelle(db, anlage.id)
    # HP-3: die Tage mit Lücke am Rand des PV-Zählers tragen in der Liste einen eigenen Grund (``tage_der_tabelle``).
    randluecke = await pv_randluecke_tage(db, anlage.id, g.von, g.bis, mit_wert=True)
    waechter = await korrektur_nutzen(db, anlage.id, date.today())
    wetter = await wetter_symbol_je_tag(db, anlage.id, g.von, g.bis)
    # Höchsttemperatur wie die Tageszeile sie führt (eine Nachkommastelle); gerundet für die Anzeige wird nur im Client.
    tmax = {tz.datum: tz.temperatur_max_c for tz in g.tageszeilen if tz.temperatur_max_c is not None}
    return {
        "quelle_der_anlage": _seiten_quelle(anlage, g.quellen),
        "mitschrift_seit": {q: seit[q].isoformat() for q in NUR_MITSCHRIFT if q in seit and g.quellen.get(q, "") is None},
        "tage_liste": [GueteTag(datum=d.isoformat(), ist_kwh=ist, grund=grund, werte=werte, wetter_symbol=wetter.get(d),
                                temperatur_max_c=tmax.get(d))
                       for d, ist, grund, werte in tage_der_tabelle(g, randluecke=randluecke)],
        "korrektur_status": KorrekturStand(ausgesetzt=waechter.ausgesetzt, tage=waechter.tage,
                                           fenster_tage=KORREKTUR_FENSTER_TAGE),
        "lernfaktor_lerntage": LerntageStand(tage=await lerntage_gesamt(anlage.id, db, date.today()),
                                             mindest_tage=LERNFAKTOR_MINDEST_TAGE,
                                             fenster_tage=LERNFAKTOR_FENSTER_TAGE),
    }


def _seiten_quelle(anlage, quellen: dict) -> str:
    """Die Quelle der Seite: die gewünschte (Resolver, vor dem Rückfall — wie F-21), wenn sie gezählt wird; sonst eedc."""
    from backend.services.prognose_router import resolve_prognose_quelle
    gewuenscht = resolve_prognose_quelle(anlage).gewuenscht
    return gewuenscht if gewuenscht in quellen and quellen[gewuenscht] is None else "eedc"


@router.get("/prognosen/{anlage_id}/guete/kalender", response_model=KalenderAntwort)
async def get_guete_kalender(
    anlage_id: int,
    tage: int = Query(default=30, ge=7, le=90, description="Zeitraum in Tagen"),
    stand: Optional[Stand] = Query(default=None, description="vortag (Standard), morgen, mittag oder abend"),
    quelle: Optional[Literal["eedc", "openmeteo", "solcast", "sfml", "noxcast"]] = Query(
        default=None, description="Quelle der Kacheln; ohne Angabe die Quelle der Seite"),
    db: AsyncSession = Depends(get_db),
):
    """O-7: je Tag Abweichung in kWh und Stufe — an den gemeinsamen Tagen der Tabelle «Prognosegüte» desselben Stands und
    Zeitraums, an denen auch die Quelle der Kacheln einen Wert hat."""
    from backend.core.berechnungen.prognose_genauigkeit import KALENDER_STUFEN, TREFFER_ANTEIL, TREFFER_UNTERGRENZE_KWH
    from backend.services.energie_profil.pv_ist_heute import pv_randluecke_tage
    from backend.services.prognose_genauigkeit_service import kalender_der_quelle

    anlage = await _anlage(db, anlage_id)
    g = await _grundlage(db, anlage, tage, stand)
    q = quelle if isinstance(quelle, str) else _seiten_quelle(anlage, g.quellen)
    # HP-3: dieselbe Menge wie die Tage neben der Güte (``_seite_der_guete``) — eine Abfrage je Fenster.
    randluecke = await pv_randluecke_tage(db, anlage.id, g.von, g.bis, mit_wert=True)
    liste = [KalenderTag(datum=d.isoformat(), abweichung_kwh=a, stufe=s, grund=gr)
             for d, a, s, gr in kalender_der_quelle(g, q, randluecke=randluecke)]
    return KalenderAntwort(
        anlage_id=anlage_id, von=g.von.isoformat(), bis=g.bis.isoformat(), stand=g.mindestfall.stand, quelle=q,
        zeile_vorhanden=(q, "quelle") in g.tabellen.reihen, quelle_in_prognoseguete=(q, "quelle") in g.mindestfall.reihen,
        quelle_nicht_gezaehlt=g.quellen.get(q),
        tage=g.mindestfall.tage, tage_mit_abweichung=sum(1 for t in liste if t.abweichung_kwh is not None),
        stufen_grenzen={"stufen": list(KALENDER_STUFEN), "treffer_anteil": TREFFER_ANTEIL,
                        "treffer_untergrenze_kwh": TREFFER_UNTERGRENZE_KWH,
                        "regel": "treffer: |Prognose − Ist| ≤ max(Anteil × Ist; Untergrenze); sonst zu_hoch oder "
                                 "zu_niedrig nach dem Vorzeichen"},
        tage_liste=liste, quellen_nicht_gezaehlt=_nicht_gezaehlt(g.quellen),
        grundmenge={"tage": GRUNDMENGE_GUETE, "tage_mit_abweichung": GRUNDMENGE_KALENDER},
    )


def _gruppen_tabelle(tabelle, wetter: dict) -> GruppenTabelle:
    """Eine Tabelle nach Wetterlage und nach Monat über ihre gemeinsamen Tage."""
    from backend.services.wetter.utils import LAGE_OHNE_WETTER, WETTERKLASSEN
    lage = {d: wetter.get(d, LAGE_OHNE_WETTER) for d in tabelle.gemeinsame_tage}
    monat = {d: d.strftime("%Y-%m") for d in tabelle.gemeinsame_tage}
    return GruppenTabelle(tage=tabelle.tage, lagen=_gruppen(tabelle, lage, (*WETTERKLASSEN, LAGE_OHNE_WETTER)),
                          monate=_gruppen(tabelle, monat, ()))


def _gruppen(tabelle, gruppe_je_tag: dict, reihenfolge) -> list:
    from backend.services.prognose_genauigkeit_service import guete_nach_gruppen
    return [GueteGruppe(gruppe=gr, tage=n, zeilen=[GueteZeile(quelle=name, art=art, **_kennzahlen_felder(k))
                                                   for name, art, k in zeilen])
            for gr, n, zeilen in guete_nach_gruppen(tabelle, gruppe_je_tag, reihenfolge)]


@router.get("/prognosen/{anlage_id}/guete/lagen", response_model=LagenAntwort)
async def get_guete_lagen(
    anlage_id: int,
    tage: int = Query(default=90, ge=7, le=90, description="Zeitraum in Tagen"),
    stand: Optional[Stand] = Query(default=None, description="vortag (Standard), morgen, mittag oder abend"),
    db: AsyncSession = Depends(get_db),
):
    """O-8: die Güte je Wetterlage (Einteilung der Stratifizierung: klar · diffus · wechselhaft) und je Monat — die Zeilen
    der Tabelle «Prognosegüte» über deren gemeinsame Tage, die Quellen über die Tage des Quellen-Vergleichs (desselben
    Stands und Zeitraums); Nutzen der Korrektur je Monat."""
    from backend.services.prognose_genauigkeit_service import wetterlage_je_tag

    anlage = await _anlage(db, anlage_id)
    g = await _grundlage(db, anlage, tage if isinstance(tage, int) else 90, stand)
    wetter = await wetterlage_je_tag(db, anlage_id, g.von, g.bis)
    mf = _gruppen_tabelle(g.mindestfall, wetter)
    return LagenAntwort(
        anlage_id=anlage_id, von=g.von.isoformat(), bis=g.bis.isoformat(), stand=g.mindestfall.stand, tage=mf.tage,
        lagen=mf.lagen, monate=mf.monate, quellen_vergleich=_gruppen_tabelle(g.quellen_vergleich, wetter),
        korrektur_nutzen_je_monat=_nutzen(g), quellen_nicht_gezaehlt=_nicht_gezaehlt(g.quellen),
        lage_regel=("Wetterlage eines Tages = die Klasse der Stratifizierung (klar · diffus · wechselhaft), die die meisten "
                    "Stunden mit Strahlung tragen; Gleichstand ⇒ wechselhaft; ohne klassifizierte Stunde ohne_wetter"),
        grundmenge={"tage": GRUNDMENGE_GUETE, "lagen[].tage": "Teil der gemeinsamen Tage (Σ = tage)",
                    "monate[].tage": "Teil der gemeinsamen Tage (Σ = tage)",
                    "quellen_vergleich.tage": GRUNDMENGE_QUELLEN_VERGLEICH,
                    "quellen_vergleich.lagen[].tage": "Teil der gemeinsamen Tage des Quellen-Vergleichs (Σ = quellen_vergleich.tage)",
                    "quellen_vergleich.monate[].tage": "Teil der gemeinsamen Tage des Quellen-Vergleichs (Σ = quellen_vergleich.tage)",
                    "korrektur_nutzen_je_monat[].tage": GRUNDMENGE_NUTZEN},
    )


@router.get("/prognosen/{anlage_id}/staende", response_model=StaendeAntwort)
async def get_staende(
    anlage_id: int,
    tag: Optional[date] = Query(default=None, description="Der Tag (zieltag); ohne Angabe heute"),
    db: AsyncSession = Depends(get_db),
):
    """O-8: je Stunde und gezählter Quelle der Stand «ganzer Tag» für ``tag`` (Vortag und Tag selbst), das Ist als Ziel.
    Regel F-21: eine nicht gezählte Quelle hat keinen Stand in der Tabelle, sie steht mit Grund daneben."""
    from backend.core.berechnungen.prognose_genauigkeit import treffer_bereich_kwh
    from backend.services.energie_profil.pv_ist_heute import pv_ist_gemessen_je_tag, pv_randluecke_tage
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
    from backend.services.prognose_genauigkeit_service import GRUND_KEIN_IST, GRUND_RANDLUECKE, quellen_der_anlage
    from backend.services.prognose_staende import staende_des_tags

    anlage = await _anlage(db, anlage_id)
    heute = date.today()
    t = tag if isinstance(tag, _DATUM) else heute
    quellen = await quellen_der_anlage(db, anlage)
    zeilen: dict[tuple, dict] = {}
    for s in await staende_des_tags(db, anlage_id, t):
        if quellen.get(s.quelle, "unbekannt") is None:
            zeilen.setdefault((s.stand_tag, s.stunde), {})[s.quelle] = s.kwh
    ist_kwh, ist_grund = None, None
    if t >= heute:
        ist_grund = "heute_laeuft"
    else:
        tz = (await db.execute(select(TagesZusammenfassung).where(
            TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum == t))).scalar_one_or_none()
        ist_kwh = (await pv_ist_gemessen_je_tag(db, anlage_id, [tz])).get(t) if tz is not None else None
        if ist_kwh is None:   # HP-3: ein Tag, den der PV-Zähler nicht ganz deckt, nennt den Grund wie Güte und Kalender
            rand = await pv_randluecke_tage(db, anlage_id, t, t, mit_wert=True)
            ist_grund = GRUND_RANDLUECKE if t in rand else GRUND_KEIN_IST
    ohne = await tage_ohne_tagesvergleich(db, anlage_id, "pv", von=t, bis=t) if t < heute else set()
    tagesvergleich = t not in ohne
    unten, oben = treffer_bereich_kwh(ist_kwh) if ist_kwh is not None and tagesvergleich else (None, None)
    return StaendeAntwort(
        anlage_id=anlage_id, tag=t.isoformat(),
        quellen=sorted({q for w in zeilen.values() for q in w}),
        zeilen=[StandZeile(stand_tag=st.isoformat(), stunde=h, werte=w) for (st, h), w in zeilen.items()],
        ist_kwh=ist_kwh, ist_grund=ist_grund, tagesvergleich=tagesvergleich,
        treffer_unten_kwh=unten, treffer_oben_kwh=oben,
        quellen_nicht_gezaehlt=_nicht_gezaehlt(quellen),
    )
