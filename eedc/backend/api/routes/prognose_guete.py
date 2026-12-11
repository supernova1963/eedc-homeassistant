"""
Prognosen → Genauigkeit — Prognose vs. IST für die letzten N Tage.

GET /api/aussichten/prognosen/{anlage_id}/genauigkeit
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
from backend.services.energie_profil.kanal_stunden import pv_ist_je_tag
from backend.core.berechnungen.prognose_genauigkeit import (
    mae_prozent,
    mbe_prozent,
    relativer_tagesfehler_prozent,
)
from backend.models.anlage import Anlage
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.services.wetter.utils import wetter_symbol_aus_tag
from backend.services.prognose_genauigkeit_service import (
    ZEITPUNKT_STANDARD,
    Stand,
    Zeitpunkt,
    prognosen_zum_zeitpunkt,
)

router = APIRouter()
#: Der Datums-Typ selbst — Proben ersetzen ``date`` dieses Moduls durch eine feste Uhr; die Typprüfung des Parameters
#: ``tag`` (Route «staende») bleibt am echten Typ.
_DATUM = date


class GenauigkeitsEintrag(BaseModel):
    datum: str
    openmeteo_kwh: Optional[float] = None
    eedc_kwh: Optional[float] = None
    solcast_kwh: Optional[float] = None
    # Wurde längst mitgeschrieben (`TagesZusammenfassung.sfml_prognose_kwh`),
    # aber nie ausgeliefert — die SFML-Spalte der Historie zeigte deshalb einen
    # festen Gedankenstrich (Burkard #401). ⛔ Die Ausreißer-Markierung darunter
    # bezieht SFML bewusst NICHT ein: das würde bestehende Markierungen
    # rückwirkend verschieben, und das ist eine eigene Entscheidung, keine
    # Nebenwirkung dieser Anzeige.
    sfml_kwh: Optional[float] = None
    ist_kwh: Optional[float] = None
    # Repräsentatives Tages-Wettersymbol (aus Stundenprofil aggregiert, #296 #2)
    wetter_symbol: Optional[str] = None
    temperatur_max_c: Optional[float] = None
    # Tag mit großer Abweichung (max |Prognose−IST| über alle Quellen > Schwelle).
    # Wird NIE still weggerechnet (#296 #9) — nur markiert; Ausschluss aus MAE/MBE
    # nur auf ausdrücklichen Wunsch (ausreisser_ausblenden=True).
    ist_ausreisser: bool = False


class AsymmetrieEintrag(BaseModel):
    """Asymmetrie-Diagnostik: über vs. unter IST getrennt aggregiert.

    Zeigt ob die Streuung symmetrisch (Rauschen) oder einseitig (systematische
    Über-/Unterschätzung in bestimmten Wettersituationen) ist.
    """
    over_count: int = 0
    over_avg_prozent: Optional[float] = None
    under_count: int = 0
    under_avg_prozent: Optional[float] = None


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
    """K3-3: die Güte eines Stands — alle gezählten Quellen und die Vergleichsgrößen über dieselben Tage."""
    stand: Stand
    #: Gemeinsame Tage (jede Zeile hat an jedem dieser Tage einen Wert, mit Tagesvergleich und Ist).
    tage: int = 0
    #: ``False`` unter 20 gemeinsamen Tagen — die Zahlen stehen trotzdem da.
    belastbar: bool = False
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
    """Response für Genauigkeits-Tracking.

    Werte sind pro Tag durch den IST-Wert normiert ((Prognose−IST)/IST·100),
    also streng genommen MAPE/MPE (Rainer-PN 2026-06-23). Feldnamen behalten
    aus Kompatibilität das `_mae_/_mbe_`-Schema; die UI labelt MAPE/MPE.

    MAPE = mittlerer absoluter prozentualer Fehler (mit abs()) — Streuung
    MPE  = mittlerer prozentualer Fehler (ohne abs(), vorzeichenbehaftet) — systematischer Bias
    Asymmetrie = MPE aufgeteilt in „darüber" / „darunter" (Rainer-Mockup #151)
    Alle Werte in Prozent vom IST.
    """
    tage: List[GenauigkeitsEintrag] = []
    openmeteo_mae_prozent: Optional[float] = None
    openmeteo_mbe_prozent: Optional[float] = None
    openmeteo_asymmetrie: Optional[AsymmetrieEintrag] = None
    eedc_mae_prozent: Optional[float] = None
    eedc_mbe_prozent: Optional[float] = None
    eedc_asymmetrie: Optional[AsymmetrieEintrag] = None
    solcast_mae_prozent: Optional[float] = None
    solcast_mbe_prozent: Optional[float] = None
    solcast_asymmetrie: Optional[AsymmetrieEintrag] = None
    anzahl_tage: int = 0
    # Anzahl als Ausreißer markierter Tage (>Schwelle Abweichung), #296 #9
    anzahl_ausreisser: int = 0
    # Schwelle in % (für UI-Text)
    ausreisser_schwelle_prozent: float = 50.0
    #: N-782: welcher Prognosestand je Quelle in `tage` und den Kennzahlen steht —
    #: ``day_ahead`` (gespeicherte Stundenprofile), ``mittag`` (Stand ab 12:00, Päckchen CC) oder ``abend``
    #: (eingefrorene Abendstände).
    zeitpunkt: Zeitpunkt = ZEITPUNKT_STANDARD
    #: Päckchen CC (Quellen-Empfehlung): die Quelle mit der kleinsten MAE zu diesem Zeitpunkt unter denen mit mindestens
    #: 14 Tagen Werten (eedc, OpenMeteo, Solcast — SFML nicht, Tom-HA-Regel); ``None`` bei zu wenig Tagen.
    beste_quelle: Optional[Literal["eedc", "openmeteo", "solcast"]] = None
    beste_quelle_mae_prozent: Optional[float] = None
    #: Päckchen CC: die in der Anlage gewählte Prognosequelle (``eedc``/``solcast``/``sfml``, Einstellung) — für den Satz
    #: «kann als Quelle gewählt werden».
    prognose_quelle: Optional[str] = None
    #: Päckchen CC: Wächter «Korrektur nur, wenn sie hilft» — ``{ausgesetzt, mae_kaskade_prozent, mae_roh_prozent, tage}``.
    korrektur_status: Optional[dict] = None
    #: «App: Prognose-Seiten» C3 (K3-3, K3-2): die Güte in kWh je Stand — neben den alten Feldern, die bis C4 bleiben.
    guete: Optional[GueteTabelleAntwort] = None
    #: Regel F-21: Quellen des Home Assistant, die an dieser Anlage nicht gezeigt und nicht gezählt werden, mit Grund.
    quellen_nicht_gezaehlt: List[QuelleNichtGezaehlt] = []
    #: K3-4: Nutzen der gelernten Korrektur je Kalendermonat des Zeitraums.
    korrektur_nutzen_je_monat: List[NutzenMonat] = []


@router.get("/prognosen/{anlage_id}/genauigkeit", response_model=GenauigkeitsResponse)
async def get_prognosen_genauigkeit(
    anlage_id: int,
    tage: int = Query(default=30, ge=7, le=90, description="Anzahl Tage für Genauigkeit"),
    ausreisser_ausblenden: bool = Query(
        default=False,
        description="Ausreißer-Tage (große Abweichung) aus MAE/MBE ausschließen (#296 #9, Default aus)",
    ),
    zeitpunkt: Zeitpunkt = Query(
        default=ZEITPUNKT_STANDARD,
        description="Welcher Prognosestand je Quelle: day_ahead (gespeicherte Stundenprofile, Stand bis 00:45) "
                    "oder abend (eingefrorene Abendstände) — N-782",
    ),
    stand: Optional[Stand] = Query(
        default=None,
        description="Stand der Güte-Tabelle (Feld guete): vortag, morgen, mittag oder abend; ohne Angabe der Stand "
                    "zum Zeitpunkt (day_ahead → vortag). Die alten Felder folgen weiter nur dem Zeitpunkt.",
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Genauigkeits-Tracking: Prognose vs. IST für die letzten N Tage.

    Die Prognosewerte je Quelle und Zeitpunkt kommen aus
    ``prognose_genauigkeit_service.prognosen_zum_zeitpunkt`` (N-782): die eedc-Spalte ist die
    Prognose, die eedc an dem Tag gezeigt hat — nicht mehr OpenMeteo × heutiger Lernfaktor.
    Tage-Liste, MAE/MBE, Asymmetrie und Ausreißer-Markierung rechnen mit den Werten des gewählten
    Zeitpunkts.
    """
    # Direktaufrufe ohne Parameter (Tests) bekommen das Query-Objekt — alles außer "abend"/"mittag" ist Day-Ahead.
    zeitpunkt = zeitpunkt if zeitpunkt in ("abend", "mittag") else ZEITPUNKT_STANDARD
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")

    von = date.today() - timedelta(days=tage)
    result = await db.execute(
        select(TagesZusammenfassung).where(
            TagesZusammenfassung.anlage_id == anlage_id,
            TagesZusammenfassung.datum >= von,
            TagesZusammenfassung.datum < date.today(),
        ).order_by(TagesZusammenfassung.datum)
    )
    tage_daten = result.scalars().all()

    # ── Repräsentatives Tages-Wettersymbol je Tag (#296 #2) ──
    # TagesZusammenfassung trägt keinen WMO-Code; er liegt nur stündlich im
    # TagesEnergieProfil. Pro Tag: mittlere Bewölkung + Tagessumme Niederschlag +
    # Code der Mittagsstunde → SoT-Helper wetter_symbol_aus_tag (gleiche Symbole
    # wie der Forecast-Pfad, damit Rück- und Vorausschau konsistent aussehen).
    tep_result = await db.execute(
        select(TagesEnergieProfil).where(
            TagesEnergieProfil.anlage_id == anlage_id,
            TagesEnergieProfil.datum >= von,
            TagesEnergieProfil.datum < date.today(),
        )
    )
    _bew: dict = {}
    _nieder: dict = {}
    _codes: dict = {}
    for row in tep_result.scalars().all():
        if row.bewoelkung_prozent is not None:
            _bew.setdefault(row.datum, []).append(row.bewoelkung_prozent)
        if row.niederschlag_mm is not None:
            _nieder[row.datum] = _nieder.get(row.datum, 0.0) + row.niederschlag_mm
        if row.wetter_code is not None:
            _codes.setdefault(row.datum, []).append((row.stunde, row.wetter_code))
    wetter_pro_tag: dict = {}
    for d in set(_bew) | set(_nieder) | set(_codes):
        codes = _codes.get(d)
        # Code der Stunde, die am nächsten an der Mittagsstunde (13 Uhr) liegt.
        mittag_code = min(codes, key=lambda c: abs(c[0] - 13))[1] if codes else None
        bews = _bew.get(d)
        bew = sum(bews) / len(bews) if bews else None
        wetter_pro_tag[d] = wetter_symbol_aus_tag(mittag_code, bew, _nieder.get(d))

    eintraege = []
    om_signed = []  # vorzeichenbehaftete relative Fehler (Prognose - IST) / IST * 100
    eedc_signed = []
    sc_signed = []
    # Ausreißer-Schwelle: ein Tag, an dem irgendeine Quelle > 50 % daneben lag,
    # gilt als Ausreißer (Sensor-Aussetzer, Datenlücke …). Bewusst KEIN stiller
    # Cap (#296 #9) — die Tage bleiben sichtbar, MAE/MBE schließt sie nur auf
    # Wunsch aus.
    AUSREISSER_SCHWELLE = 50.0
    anzahl_ausreisser = 0

    # ⭐ Zählerlücken wie HA (§2): Tage um ein Mitternachtsbündel (D und D+1) und
    # Tage mit verworfener PV bleiben sichtbar, gehen aber nicht in MAE/MBE —
    # ihr Tageswert ist um die Energie der Lücke verschoben (wie im HA-Dashboard).
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
    ohne_vergleich = await tage_ohne_tagesvergleich(
        db, anlage_id, "pv", von=von, bis=date.today() - timedelta(days=1),
    )

    # PV-IST über den SoT-Helper `summe_pv_bkw_kwh` — Whitelist und v>0-Filter
    # gehören zentral nach `core/berechnungen/energie.py` (ADR-001, BKW-Drift-
    # Klasse 2026-05-19, Rainer-PN). Frontend-Pendant: `PV_KOMPONENTEN_PREFIXE`
    # in `frontend/src/lib/constants.ts`.
    # HA-Bauform S5 (§3 (A) 11–15): an einem Kanal-Tag aus `kanal_tage` — `pv_ist_je_tag`, die eine Stelle.
    ist_je_tag = await pv_ist_je_tag(db, anlage_id, tage_daten)
    for tz in tage_daten:
        ist_kwh = ist_je_tag.get(tz.datum)

        # N-782: die Werte des gewählten Zeitpunkts je Quelle — Day-Ahead aus den gespeicherten
        # first-write-Stundenprofilen, Abend aus den eingefrorenen Tageswerten (Prognose-Kanon §6:
        # OpenMeteo `pv_prognose_final_kwh`, Fallback rollend). Bis N-782 stand hier für eedc
        # `forecast_kwh × lernfaktor` mit dem HEUTIGEN Skalar, rückwirkend für alle Tage.
        prog = prognosen_zum_zeitpunkt(tz, zeitpunkt)
        forecast_kwh = prog.openmeteo_kwh
        eedc_kwh = prog.eedc_kwh
        solcast_kwh = prog.solcast_kwh

        # Vorzeichenbehaftete relative Tagesfehler je Quelle (nur bei brauchbarem IST)
        # ⭐ Seit 21.09.2026 aus dem Layer (`relativer_tagesfehler_prozent`): die
        # Abweichungs-Ampel des HA-Exports (S3/P6) braucht dieselbe Rechnung als
        # Schwelle, und zwei Fassungen hiessen zwei mittlere Fehler unter einem
        # Namen. Die Bedingung `IST > 0,5 kWh` steckt jetzt in der Funktion — sie
        # galt hier fuer alle drei Quellen gemeinsam und gilt dort ebenso.
        om_err = relativer_tagesfehler_prozent(forecast_kwh, ist_kwh)
        eedc_err = relativer_tagesfehler_prozent(eedc_kwh, ist_kwh)
        sc_err = relativer_tagesfehler_prozent(solcast_kwh, ist_kwh)

        abweichungen = [abs(e) for e in (om_err, eedc_err, sc_err) if e is not None]
        ist_ausreisser = bool(abweichungen) and max(abweichungen) > AUSREISSER_SCHWELLE
        if ist_ausreisser:
            anzahl_ausreisser += 1

        eintraege.append(GenauigkeitsEintrag(
            datum=tz.datum.isoformat(),
            openmeteo_kwh=round(forecast_kwh, 1) if forecast_kwh is not None else None,
            eedc_kwh=round(eedc_kwh, 1) if eedc_kwh is not None else None,
            solcast_kwh=round(solcast_kwh, 1) if solcast_kwh is not None else None,
            sfml_kwh=round(prog.sfml_kwh, 1) if prog.sfml_kwh is not None else None,
            ist_kwh=round(ist_kwh, 1) if ist_kwh is not None else None,
            wetter_symbol=wetter_pro_tag.get(tz.datum),
            temperatur_max_c=round(tz.temperatur_max_c) if tz.temperatur_max_c is not None else None,
            ist_ausreisser=ist_ausreisser,
        ))

        # Auf Wunsch Ausreißer-Tage aus der MAE/MBE-Aggregation ausschließen (#296 #9).
        if ausreisser_ausblenden and ist_ausreisser:
            continue
        if tz.datum in ohne_vergleich:
            continue
        if om_err is not None:
            om_signed.append(om_err)
        if eedc_err is not None:
            eedc_signed.append(eedc_err)
        if sc_err is not None:
            sc_signed.append(sc_err)

    _mae = mae_prozent    # Layer-SoT (21.09.2026) — die Namen bleiben, der Rechner ist einer
    _mbe = mbe_prozent

    def _asymmetrie(xs) -> AsymmetrieEintrag:
        """Splittet signed errors an 0 in „darüber" (Prognose > IST) und „darunter"."""
        over = [x for x in xs if x > 0]
        under = [x for x in xs if x < 0]
        return AsymmetrieEintrag(
            over_count=len(over),
            over_avg_prozent=round(sum(over) / len(over), 1) if over else None,
            under_count=len(under),
            under_avg_prozent=round(sum(under) / len(under), 1) if under else None,
        )

    return GenauigkeitsResponse(
        tage=eintraege,
        openmeteo_mae_prozent=_mae(om_signed),
        openmeteo_mbe_prozent=_mbe(om_signed),
        openmeteo_asymmetrie=_asymmetrie(om_signed),
        eedc_mae_prozent=_mae(eedc_signed),
        eedc_mbe_prozent=_mbe(eedc_signed),
        eedc_asymmetrie=_asymmetrie(eedc_signed),
        solcast_mae_prozent=_mae(sc_signed),
        solcast_mbe_prozent=_mbe(sc_signed),
        solcast_asymmetrie=_asymmetrie(sc_signed),
        anzahl_tage=len(eintraege),
        anzahl_ausreisser=anzahl_ausreisser,
        ausreisser_schwelle_prozent=AUSREISSER_SCHWELLE,
        zeitpunkt=zeitpunkt,
        **await _empfehlung_und_status(db, anlage, eedc_signed, om_signed, sc_signed),
        **await _guete_felder(db, anlage, tage_daten, ohne_vergleich, stand, zeitpunkt),
    )


def _kennzahlen_felder(k) -> dict:
    """Die Felder einer Zeile aus den Layer-Kennzahlen; ohne gemeinsamen Tag keine Kennzahl."""
    if k is None:
        return {}
    return {f: getattr(k, f) for f in ("tagesfehler_kwh", "schieflage_kwh", "fehler_je_ertrag_prozent", "treffer_tage",
                                       "treffer_prozent")}


async def _guete_felder(db: AsyncSession, anlage, tage_daten, ohne_vergleich, stand, zeitpunkt) -> dict:
    """«App: Prognose-Seiten» C3: die neuen Felder (K3-3, K3-2, K3-4, Regel F-21) aus denselben Tageszeilen und denselben
    Tagen ohne Tagesvergleich wie die alten Felder. F-21 entscheidet VOR der Tabelle. Das Ist ist das gemessene
    (``pv_ist_gemessen_je_tag``, Sitzung 4 Punkt 0): ein Tag ohne PV-Schlüssel zählt nicht — die alten Felder lesen
    weiter ``pv_ist_je_tag`` (dort ist er 0,0 und fällt an der Mindestmenge heraus)."""
    from backend.services.energie_profil.pv_ist_heute import pv_ist_gemessen_je_tag
    from backend.services.prognose_genauigkeit_service import (
        guete_tabelle,
        korrektur_nutzen_je_monat,
        quellen_der_anlage,
        stand_der_anfrage,
    )

    ist_je_tag = await pv_ist_gemessen_je_tag(db, anlage.id, tage_daten)
    quellen = await quellen_der_anlage(db, anlage)
    tabelle = await guete_tabelle(db, anlage.id, tage_daten, ist_je_tag, ohne_vergleich,
                                  stand_der_anfrage(stand, zeitpunkt), quellen)
    return {
        "guete": GueteTabelleAntwort(
            stand=tabelle.stand, tage=tabelle.tage, belastbar=tabelle.belastbar,
            zeilen=[GueteZeile(quelle=name, art=art, **_kennzahlen_felder(k))
                    for name, art, k in tabelle.zeilen],
            monatsmittel_fehlt=tabelle.monatsmittel_fehlt,
        ),
        "quellen_nicht_gezaehlt": [QuelleNichtGezaehlt(quelle=q, grund=g) for q, g in quellen.items() if g is not None],
        "korrektur_nutzen_je_monat": [NutzenMonat(monat=m, nutzen_kwh_je_tag=n, tage=t)
                                      for m, n, t in korrektur_nutzen_je_monat(tage_daten, ist_je_tag, ohne_vergleich)],
    }


async def _empfehlung_und_status(db: AsyncSession, anlage, eedc_signed, om_signed, sc_signed) -> dict:
    """Päckchen CC: Quellen-Empfehlung (Layer ``beste_quelle``), gewählte Quelle und Wächter-Stand für Block ④."""
    from backend.core.berechnungen.prognose_genauigkeit import beste_quelle
    from backend.services.prognose_korrektur_nutzen import korrektur_nutzen

    # eedc zuerst: bei gleicher MAE empfiehlt eedc keinen Wechsel.
    beste = beste_quelle({"eedc": eedc_signed, "openmeteo": om_signed, "solcast": sc_signed})
    nutzen = await korrektur_nutzen(db, anlage.id, date.today())
    return {
        "beste_quelle": beste[0] if beste else None,
        "beste_quelle_mae_prozent": beste[1] if beste else None,
        # die GEWÄHLTE Quelle (Einstellung), nicht die nach einem Rückfall wirksame — der Satz nennt die Einstellung.
        "prognose_quelle": getattr(anlage, "prognose_quelle", None) or "eedc",
        "korrektur_status": {
            "ausgesetzt": nutzen.ausgesetzt,
            "mae_kaskade_prozent": nutzen.mae_kaskade_prozent,
            "mae_roh_prozent": nutzen.mae_roh_prozent,
            "tage": nutzen.tage,
        },
    }


# ── K3-9 · Lese-Routen der Güte (Stufe C3, Sitzung 6) — ohne Aufrufer bis C4 ───────────────────────────────────────────
#
# Die Routen rechnen nichts: Tage, Ist, Regel F-21 und Tabelle kommen aus ``prognose_genauigkeit_service.guete_grundlage``
# (eine Lesart: ``pv_ist_gemessen_je_tag`` und ``tage_ohne_tagesvergleich``, nie ``tage[]`` der alten Felder), die Kennzahlen
# und die Kalender-Stufe aus dem Layer. Jede Tageszahl nennt ihre Grundmenge (Feld ``grundmenge``).

#: Die Grundmengen der Tageszahlen (Feldpfad → Satz).
GRUNDMENGE_GUETE = ("gemeinsame Tage des Stands im Fenster von … bis: jede Zeile der Tabelle hat an jedem dieser Tage einen "
                    "Wert, mit Tagesvergleich und gemessenem Ist")
GRUNDMENGE_TAGE_LISTE = ("jeder Kalendertag des Fensters von … bis; Grund leer genau an den gemeinsamen Tagen der Güte, "
                         "Ist leer nur ohne PV-Schlüssel")
GRUNDMENGE_WAECHTER = ("Tage des Korrektur-Wächters: die letzten 30 Tage mit Tagesvergleich und einem Ist über 0,5 kWh — "
                       "unabhängig vom Zeitraum und vom Stand der Seite")
GRUNDMENGE_NUTZEN = ("Tage des Monats im Fenster mit Tagesvergleich, gemessenem Ist und beiden Day-Ahead-Profilen (roh und "
                     "korrigiert) — unabhängig von der Regel F-21 und vom Stand")


class GueteTag(BaseModel):
    """O-5 (Stufe C4, Tages-Ist neben der Güte): ein Kalendertag des Fensters."""
    datum: str
    #: Das gezählte Ist (``pv_ist_gemessen_je_tag``): ``None`` ohne PV-Schlüssel — ein Tag mit gemessenen 0 kWh steht mit 0.
    ist_kwh: Optional[float] = None
    #: ``None`` an den gemeinsamen Tagen der Tabelle; sonst ``kein_ist`` · ``ohne_tagesvergleich`` · ``keine_prognose`` ·
    #: ``nicht_in_allen_zeilen`` (wie der Kalender, für die ganze Tabelle).
    grund: Optional[str] = None
    #: Die Prognose je Zeile der Tabelle (Name → kWh) — nur, wo die Zeile an dem Tag einen Wert hat.
    werte: dict = {}


class KorrekturStand(BaseModel):
    """O-5 (Stufe C4): der Stand des Wächters «Korrektur nur, wenn sie hilft» (``prognose_korrektur_nutzen``), ohne seine
    Prozent-Zahlen. Er zählt anders als der Nutzen je Monat: nur Tage mit mehr als 0,5 kWh Ist."""
    ausgesetzt: bool
    #: Tage des Wächters: die letzten ``fenster_tage`` Tage mit Tagesvergleich und einem Ist über 0,5 kWh.
    tage: int
    fenster_tage: int


class GueteRouteAntwort(BaseModel):
    """K3-9 ``…/guete``: die Güte-Tabelle eines Zeitraums und Stands, Mindestfall, die nicht gezählten Quellen, Nutzen."""
    anlage_id: int
    von: str
    bis: str
    zeitraum_tage: int
    guete: GueteTabelleAntwort
    #: Mindestfall: unter so vielen gemeinsamen Tagen ist die Tabelle «noch nicht belastbar» (``guete.belastbar``).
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


class KalenderTag(BaseModel):
    datum: str
    #: Prognose − Ist (kWh, eine Stelle; + = zu hoch) — nur an den gemeinsamen Tagen der Güte.
    abweichung_kwh: Optional[float] = None
    stufe: Optional[Literal["treffer", "zu_hoch", "zu_niedrig"]] = None
    #: ohne Abweichung: ``kein_ist`` (kein PV-Schlüssel) · ``ohne_tagesvergleich`` · ``keine_prognose`` ·
    #: ``nicht_in_allen_zeilen`` (eine andere Zeile der Tabelle hat an dem Tag keinen Wert).
    grund: Optional[str] = None


class KalenderAntwort(BaseModel):
    """O-7 ``…/guete/kalender``: je Kalendertag des Fensters Abweichung und Stufe der gewählten Quelle (Standard: die
    Quelle der Seite), die Stufen-Grenzen als Feld."""
    anlage_id: int
    von: str
    bis: str
    stand: Stand
    quelle: str
    #: Hat die Quelle eine Zeile in der Güte-Tabelle? Nur dann ist ``tage_mit_abweichung == tage``.
    zeile_vorhanden: bool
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


class LagenAntwort(BaseModel):
    """O-8 ``…/guete/lagen``: die Güte je Wetterlage (klar · diffus · wechselhaft · ohne_wetter) und je Monat, Nutzen der
    Korrektur je Monat."""
    anlage_id: int
    von: str
    bis: str
    stand: Stand
    tage: int
    lagen: List[GueteGruppe] = []
    monate: List[GueteGruppe] = []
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
    #: ``kein_ist`` (kein PV-Schlüssel, keine Tageszeile) · ``heute_laeuft`` (der Tag ist nicht vorbei).
    ist_grund: Optional[str] = None
    #: ``False`` an einem Tag ohne Tagesvergleich (Mitternachtsbündel, verworfene PV) — das Ist steht, zählt aber in keiner
    #: Güte.
    tagesvergleich: bool = True
    quellen_nicht_gezaehlt: List[QuelleNichtGezaehlt] = []


async def _anlage(db: AsyncSession, anlage_id: int):
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage")
    return anlage


def _nicht_gezaehlt(quellen: dict) -> list:
    return [QuelleNichtGezaehlt(quelle=q, grund=g) for q, g in quellen.items() if g is not None]


def _tabelle_antwort(tabelle) -> GueteTabelleAntwort:
    return GueteTabelleAntwort(
        stand=tabelle.stand, tage=tabelle.tage, belastbar=tabelle.belastbar,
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
        guete=_tabelle_antwort(g.tabelle), belastbar_ab_tagen=GUETE_BELASTBAR_AB_TAGEN,
        quellen_nicht_gezaehlt=_nicht_gezaehlt(g.quellen), korrektur_nutzen_je_monat=_nutzen(g),
        grundmenge={"guete.tage": GRUNDMENGE_GUETE, "korrektur_nutzen_je_monat[].tage": GRUNDMENGE_NUTZEN,
                    "tage_liste[]": GRUNDMENGE_TAGE_LISTE, "korrektur_status.tage": GRUNDMENGE_WAECHTER},
        **await _seite_der_guete(db, anlage, g),
    )


async def _seite_der_guete(db: AsyncSession, anlage, g) -> dict:
    """O-5 und O-6 (Stufe C4, Gesetzt 4): die Felder, die die Seite neben der Tabelle braucht — aus vorhandenen Lesestellen,
    ohne neuen Rechenweg (Quelle der Seite, erster Stand der Mitschrift, Tage des Fensters, Stand des Korrektur-Wächters)."""
    from backend.core.berechnungen.prognose_korrektur_nutzen import KORREKTUR_FENSTER_TAGE
    from backend.services.prognose_genauigkeit_service import NUR_MITSCHRIFT, tage_der_tabelle
    from backend.services.prognose_korrektur_nutzen import korrektur_nutzen
    from backend.services.prognose_staende import erster_stand_je_quelle

    seit = await erster_stand_je_quelle(db, anlage.id)
    waechter = await korrektur_nutzen(db, anlage.id, date.today())
    return {
        "quelle_der_anlage": _seiten_quelle(anlage, g.quellen),
        "mitschrift_seit": {q: seit[q].isoformat() for q in NUR_MITSCHRIFT if q in seit and g.quellen.get(q, "") is None},
        "tage_liste": [GueteTag(datum=d.isoformat(), ist_kwh=ist, grund=grund, werte=werte)
                       for d, ist, grund, werte in tage_der_tabelle(g)],
        "korrektur_status": KorrekturStand(ausgesetzt=waechter.ausgesetzt, tage=waechter.tage,
                                           fenster_tage=KORREKTUR_FENSTER_TAGE),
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
    """O-7: je Tag Abweichung in kWh und Stufe — an genau den gemeinsamen Tagen der Güte desselben Stands und Zeitraums."""
    from backend.core.berechnungen.prognose_genauigkeit import KALENDER_STUFEN, TREFFER_ANTEIL, TREFFER_UNTERGRENZE_KWH
    from backend.services.prognose_genauigkeit_service import kalender_der_quelle

    anlage = await _anlage(db, anlage_id)
    g = await _grundlage(db, anlage, tage, stand)
    q = quelle if isinstance(quelle, str) else _seiten_quelle(anlage, g.quellen)
    liste = [KalenderTag(datum=d.isoformat(), abweichung_kwh=a, stufe=s, grund=gr)
             for d, a, s, gr in kalender_der_quelle(g, q)]
    return KalenderAntwort(
        anlage_id=anlage_id, von=g.von.isoformat(), bis=g.bis.isoformat(), stand=g.tabelle.stand, quelle=q,
        zeile_vorhanden=(q, "quelle") in g.tabelle.reihen, quelle_nicht_gezaehlt=g.quellen.get(q),
        tage=g.tabelle.tage, tage_mit_abweichung=sum(1 for t in liste if t.abweichung_kwh is not None),
        stufen_grenzen={"stufen": list(KALENDER_STUFEN), "treffer_anteil": TREFFER_ANTEIL,
                        "treffer_untergrenze_kwh": TREFFER_UNTERGRENZE_KWH,
                        "regel": "treffer: |Prognose − Ist| ≤ max(Anteil × Ist; Untergrenze); sonst zu_hoch oder "
                                 "zu_niedrig nach dem Vorzeichen"},
        tage_liste=liste, quellen_nicht_gezaehlt=_nicht_gezaehlt(g.quellen),
        grundmenge={"tage": GRUNDMENGE_GUETE, "tage_mit_abweichung": GRUNDMENGE_GUETE},
    )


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
    """O-8: die Güte je Wetterlage (Einteilung der Stratifizierung: klar · diffus · wechselhaft) und je Monat über die
    gemeinsamen Tage der Güte desselben Stands und Zeitraums; Nutzen der Korrektur je Monat."""
    from backend.services.prognose_genauigkeit_service import wetterlage_je_tag
    from backend.services.wetter.utils import LAGE_OHNE_WETTER, WETTERKLASSEN

    anlage = await _anlage(db, anlage_id)
    g = await _grundlage(db, anlage, tage if isinstance(tage, int) else 90, stand)
    wetter = await wetterlage_je_tag(db, anlage_id, g.von, g.bis)
    lage = {d: wetter.get(d, LAGE_OHNE_WETTER) for d in g.tabelle.gemeinsame_tage}
    monat = {d: d.strftime("%Y-%m") for d in g.tabelle.gemeinsame_tage}
    return LagenAntwort(
        anlage_id=anlage_id, von=g.von.isoformat(), bis=g.bis.isoformat(), stand=g.tabelle.stand, tage=g.tabelle.tage,
        lagen=_gruppen(g.tabelle, lage, (*WETTERKLASSEN, LAGE_OHNE_WETTER)),
        monate=_gruppen(g.tabelle, monat, ()),
        korrektur_nutzen_je_monat=_nutzen(g), quellen_nicht_gezaehlt=_nicht_gezaehlt(g.quellen),
        lage_regel=("Wetterlage eines Tages = die Klasse der Stratifizierung (klar · diffus · wechselhaft), die die meisten "
                    "Stunden mit Strahlung tragen; Gleichstand ⇒ wechselhaft; ohne klassifizierte Stunde ohne_wetter"),
        grundmenge={"tage": GRUNDMENGE_GUETE, "lagen[].tage": "Teil der gemeinsamen Tage (Σ = tage)",
                    "monate[].tage": "Teil der gemeinsamen Tage (Σ = tage)",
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
    from backend.services.energie_profil.pv_ist_heute import pv_ist_gemessen_je_tag
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
    from backend.services.prognose_genauigkeit_service import GRUND_KEIN_IST, quellen_der_anlage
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
        ist_grund = GRUND_KEIN_IST if ist_kwh is None else None
    ohne = await tage_ohne_tagesvergleich(db, anlage_id, "pv", von=t, bis=t) if t < heute else set()
    return StaendeAntwort(
        anlage_id=anlage_id, tag=t.isoformat(),
        quellen=sorted({q for w in zeilen.values() for q in w}),
        zeilen=[StandZeile(stand_tag=st.isoformat(), stunde=h, werte=w) for (st, h), w in zeilen.items()],
        ist_kwh=ist_kwh, ist_grund=ist_grund, tagesvergleich=t not in ohne,
        quellen_nicht_gezaehlt=_nicht_gezaehlt(quellen),
    )
