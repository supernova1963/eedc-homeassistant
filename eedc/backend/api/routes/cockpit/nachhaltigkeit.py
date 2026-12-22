"""
Cockpit Nachhaltigkeit — CO2-Bilanz Zeitreihe.

Die Zeitreihe faltet seit 2026-07-31 **nichts mehr selbst** (Befund **F-1** der
Drift-Inventur, ADR-002/**P10**). Vorher baute dieser Endpoint die komplette
Monatsaggregation nach — ohne einen einzigen Zeilen-SoT — und rechnete

    direktverbrauch = max(0, pv − einspeisung − speicher_ladung)
    eigenverbrauch  = direktverbrauch + speicher_entladung

selbst. Gegenüber dem Kanon fehlten dabei **V2H** (#304), die **Erzeugung hinter
dem Zähler** (BHKW/Mini-KWK, v3.45.4), die **Mehrfahrzeug-Attribution** des
E-Mob-Pools (#262), der **Dienstwagen-Filter** und die **PV-Auflösung** (P7) —
eine Anlage, die ihre Erzeugung nur als Anlagen-Aggregat pflegt, bekam hier gar
keine Zeitreihe, weil ohne Pro-Modul-Zeile kein Monat entstand.

Alles davon steckt jetzt in ``lade_monats_fakten``; CO₂ selbst kommt aus dem
kanonischen ``berechne_co2_bilanz`` (ADR-001, DI-2) statt aus drei lokalen
Formeln — damit nennt diese Sicht dieselben Zahlen wie Cockpit/Übersicht und
HA-Export.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from backend.api.deps import get_db
from backend.models.investition import Investition
from backend.core.berechnungen import CO2_FAKTOREN, co2_aequivalente, eigenverbrauch_ohne_verluste_kwh
from backend.core.calculations import berechne_co2_bilanz
from backend.services.eauto_wirtschaftlichkeit import km_gewichtete_eauto_params
from typing import Optional

from backend.core.berechnungen.waermepumpe_kennzahl import ersparnis_vorbehalt
from backend.services.monats_fakten import MonatsFakt, emob_ladung_der_co2_bilanz, lade_monats_fakten
from backend.api.routes.cockpit._shared import MONATSNAMEN

router = APIRouter()


class Co2AequivalenteMonat(BaseModel):
    """Äquivalente einer CO₂-Menge (Layer ``co2_aequivalente``), ungerundet — der Client summiert sie linear."""
    baeume: float
    auto_km: float
    fluege: float
    fluege_km: float


class Co2FaktorenAntwort(BaseModel):
    """Die Faktoren der Äquivalente (``CO2_FAKTOREN``) — für die Methodik-Texte des Clients."""
    kg_co2_je_baum_jahr: float
    kg_co2_je_auto_km: float
    kg_co2_je_flug_km: float
    km_je_kurzstreckenflug: float
    kg_co2_je_flug: float


class NachhaltigkeitMonat(BaseModel):
    """CO2-Bilanz für einen Monat."""
    jahr: int
    monat: int
    monat_name: str
    co2_pv_kg: float
    co2_wp_kg: float
    co2_emob_kg: float
    co2_gesamt_kg: float
    co2_kumuliert_kg: float
    #: N-736: ``None`` = der Monat hat eine Zählerzeile, aber Einspeisung oder Netzbezug sind nicht erfasst
    #: (``meta.netz_erfasst``) — die Autarkie ist dann nicht ermittelbar und zählt nicht in den Durchschnitt.
    autarkie_prozent: Optional[float]
    #: Päckchen Y: Äquivalente von ``co2_gesamt_kg`` (dem gerundeten Monatswert, den der Client auch summiert).
    co2_aequivalente: Co2AequivalenteMonat


class NachhaltigkeitResponse(BaseModel):
    """Nachhaltigkeits-Übersicht mit Zeitreihe."""
    anlage_id: int
    co2_gesamt_kg: float
    co2_pv_kg: float
    co2_wp_kg: float
    co2_emob_kg: float
    # Päckchen Y (9.11.2026): aus dem Layer ``co2_aequivalente`` — Bäume seit dann ÷ 12,5 kg statt ÷ 20 (der Satz
    # der Auswertung); ganzzahlig abgeschnitten wie bisher, Flüge auf eine Stelle.
    aequivalent_baeume: int
    aequivalent_auto_km: int
    aequivalent_fluege: float
    aequivalent_fluege_km: int
    co2_faktoren: Co2FaktorenAntwort
    monatswerte: list[NachhaltigkeitMonat]
    #: Harte Regel «Zähler und HA-Parität» Nr. 6: Mittel über die Monate mit Autarkie; ohne einen solchen ``None``
    #: («—»), nicht 0 %.
    autarkie_durchschnitt_prozent: Optional[float]
    # B6/Y-4 (05.09.2026, SOLL §6 Präzisierung): die WP-CO₂ aus geschätzter Wärme
    # oder mit einem zweiten Erzeuger am Wärmezähler trägt ihren Vorbehalt —
    # dieselben Worte wie unter der Ersparnis in Hub und Cockpit. Bis dahin war
    # die CO₂-Zahl die einzige, die ohne Kennzeichnung aus der Schätzung heraustrat.
    co2_wp_vorbehalt: Optional[str] = None


def _hat_substanz(fakt: MonatsFakt) -> bool:
    """Trägt der Monat überhaupt etwas zur CO₂-Bilanz oder zur Autarkie bei?

    Die Monats-Fakten liefern **jeden** Monat mit einer Spur — auch einen, für
    den es nur eine Zählerzeile gibt (Netzbezug vor der Anschaffung, ein Monat
    ohne jede Komponente). Ungefiltert wären das Null-Zeilen im Verlauf, und sie
    würden den Ø-Autarkiegrad nach unten ziehen. Geprüft wird deshalb genau das,
    woraus dieser Endpoint seine Werte bildet — nicht die Existenz einer Zeile.
    """
    return (
        fakt.erzeugung.hinter_zaehler_kwh > 0
        or fakt.speicher.entladung_kwh > 0
        or fakt.wp.waerme_kwh > 0
        or fakt.emob.km > 0
    )


@router.get("/nachhaltigkeit/{anlage_id}", response_model=NachhaltigkeitResponse)
async def get_nachhaltigkeit(
    anlage_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Nachhaltigkeits-Übersicht mit CO2-Zeitreihe."""
    # KEIN `aktiv`-Filter auf der Abfrage (Issue #123): die CO2-Zeitreihe ist
    # historisch, eine Stilllegung darf vergangene Einsparungen nicht rückwirkend
    # entfernen. Die Sichtbarkeit je Monat entscheidet `ist_aktiv_im_monat` — und
    # das tut die Schicht, an genau einer Stelle.
    fakten = await lade_monats_fakten(db, anlage_id)

    # Der Vergleichs-Verbrenner wird je Fahrzeug mit DESSEN gepflegtem
    # `vergleich_verbrauch_l_100km` gerechnet (km-gewichtet, G20-2). Bis
    # 2026-07-31 standen hier hartkodierte 7 l/100 km — der gepflegte Wert wurde
    # ignoriert, und der kanonische Default sind 7,5 l.
    inv_result = await db.execute(
        select(Investition).where(Investition.anlage_id == anlage_id)
    )
    eauto_parameter = {
        i.id: i.parameter for i in inv_result.scalars().all() if i.typ == "e-auto"
    }

    monatswerte = []
    co2_kumuliert = 0.0
    co2_pv_total = 0.0
    co2_wp_total = 0.0
    co2_emob_total = 0.0
    autarkie_summe = 0.0
    autarkie_count = 0

    for fakt in fakten:
        if not _hat_substanz(fakt):
            continue

        vergleich_l_100km, _ = km_gewichtete_eauto_params(
            eauto_params_und_km=[
                (eauto_parameter.get(inv_id), km)
                for inv_id, km in fakt.emob.km_je_fahrzeug.items()
            ]
        )

        # DI-2: die EINE Konstruktions-Stelle der CO₂-Kennzahl. Der
        # Eigenverbrauch kommt aus den Monats-Fakten und trägt damit V2H, den
        # Erzeuger hinter dem Zähler und die P7-Auflösung; die Netzladung ist der
        # attribuierte Pool-Anteil (#262), nicht `ladung − pv`.
        bilanz = berechne_co2_bilanz(
            # N-588 (P15): ohne Wandlungsverluste, wenn der Messpunkt-Vertrag hält (dieselbe Menge wie die Ersparnis).
            # ⭐ N-659 (Option A, Gernot 11.10.2026): der PV-Anteil nur in Monaten mit Zählerzeile und aktivem
            # Erzeuger — dieselbe Monatsmenge wie Übersicht (`md_pv`) und HA-Export (`bilanz_fakten`). Ohne
            # Zählerzeile ist die Einspeisung 0, und die ganze PV des Monats zählte als Eigenverbrauch.
            eigenverbrauch_kwh=eigenverbrauch_ohne_verluste_kwh(
                fakt.kennzahlen.eigenverbrauch_kwh, fakt.erzeugung.wandlungsverluste_kwh,
                fakt.erzeugung.verluste_grund,
            # N-736: und nur mit erfassten Netzfeldern (`meta.netz_erfasst`) — eine 0 ohne Herkunft ist keine Einspeisung.
            ) if fakt.meta.hat_zaehlerzeile and fakt.meta.netz_erfasst and fakt.meta.erzeuger_aktiv else 0.0,
            # N-885 (N-88/F2b, N-256): nur die Geräte, die eine Heizung ersetzen — deren Wärme, Strom und Kühlstrom
            # (#263 K-2, E-B: Kühlen ersetzt keine Heizung); dieselben drei Mengen wie `co2_bilanz_aus_fakt`.
            wp_waerme_kwh=fakt.wp.waerme_mit_ersatz_kwh,
            wp_strom_kwh=fakt.wp.strom_mit_ersatz_kwh,
            wp_strom_kuehlen_kwh=fakt.wp.strom_kuehlen_mit_ersatz_kwh,
            emob_km=fakt.emob.km,
            # CO₂ wie Geld (Gernot 15.12.2026): ohne die Ladung der Hybride ohne erfasste km (E-19 Satz 3).
            emob_netz_ladung_kwh=emob_ladung_der_co2_bilanz(fakt.emob)[1],
            # N-672: die PV-Ladung trägt den Strommix wie die Netzladung (eine kWh ist einmal CO₂).
            emob_pv_ladung_kwh=emob_ladung_der_co2_bilanz(fakt.emob)[0],
            benzin_verbrauch_liter=fakt.emob.km / 100 * vergleich_l_100km,
        )

        # Die Komponenten werden hier geklemmt ausgewiesen — anders als im
        # Cockpit, das sie roh zeigt. Grund: dieser Endpoint stellt sie als
        # Stapel gegen `co2_gesamt_kg`, und `co2_gesamt_kg` ist selbst die Summe
        # der geklemmten Anteile (`Co2Bilanz`). Ein roher Negativwert stünde
        # neben einer Summe, die ihn nicht enthält.
        co2_pv = bilanz.co2_pv_kg
        co2_wp = max(0.0, bilanz.co2_wp_kg)
        co2_emob = max(0.0, bilanz.co2_emob_kg)
        co2_monat = bilanz.co2_gesamt_kg
        co2_kumuliert += co2_monat

        # ⭐ N-736 (12.10.2026): ohne erfasste Netzfelder keine Autarkie — aus einer 0 ohne Herkunft folgten 100 %.
        autarkie = (
            None if fakt.meta.hat_zaehlerzeile and not fakt.meta.netz_erfasst
            else fakt.kennzahlen.autarkie_prozent
        )
        if autarkie is not None:
            autarkie_summe += autarkie
            autarkie_count += 1

        co2_monat_angezeigt = round(co2_monat, 1)
        aeq_monat = co2_aequivalente(co2_monat_angezeigt)
        monatswerte.append(NachhaltigkeitMonat(
            jahr=fakt.jahr,
            monat=fakt.monat,
            monat_name=MONATSNAMEN[fakt.monat],
            co2_pv_kg=round(co2_pv, 1),
            co2_wp_kg=round(co2_wp, 1),
            co2_emob_kg=round(co2_emob, 1),
            co2_gesamt_kg=co2_monat_angezeigt,
            co2_kumuliert_kg=round(co2_kumuliert, 1),
            autarkie_prozent=round(autarkie, 1) if autarkie is not None else None,
            co2_aequivalente=Co2AequivalenteMonat(
                baeume=aeq_monat.baeume, auto_km=aeq_monat.auto_km,
                fluege=aeq_monat.fluege, fluege_km=aeq_monat.fluege_km,
            ),
        ))

        co2_pv_total += co2_pv
        co2_wp_total += co2_wp
        co2_emob_total += co2_emob

    co2_gesamt = co2_pv_total + co2_wp_total + co2_emob_total
    co2_wp_vorbehalt = ersparnis_vorbehalt(
        waerme_abgeleitet=any(f.wp.waerme_abgeleitet_kwh > 0 for f in fakten),
        abgrenzung=next(
            (f.wp.abgrenzung_stoerung for f in fakten if f.wp.abgrenzung_stoerung), None,
        ),
    ) if co2_wp_total > 0 else None
    autarkie_avg = autarkie_summe / autarkie_count if autarkie_count > 0 else None
    aeq = co2_aequivalente(co2_gesamt)

    return NachhaltigkeitResponse(
        anlage_id=anlage_id,
        co2_gesamt_kg=round(co2_gesamt, 1),
        co2_pv_kg=round(co2_pv_total, 1),
        co2_wp_kg=round(co2_wp_total, 1),
        co2_emob_kg=round(co2_emob_total, 1),
        aequivalent_baeume=int(aeq.baeume),
        aequivalent_auto_km=int(aeq.auto_km),
        aequivalent_fluege=round(aeq.fluege, 1),
        aequivalent_fluege_km=int(aeq.fluege_km),
        co2_faktoren=Co2FaktorenAntwort(**vars(CO2_FAKTOREN)),
        monatswerte=monatswerte,
        autarkie_durchschnitt_prozent=round(autarkie_avg, 1) if autarkie_avg is not None else None,
        co2_wp_vorbehalt=co2_wp_vorbehalt,
    )
