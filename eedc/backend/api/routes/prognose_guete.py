"""
Prognosen → Genauigkeit — Prognose vs. IST für die letzten N Tage.

GET /api/aussichten/prognosen/{anlage_id}/genauigkeit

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
