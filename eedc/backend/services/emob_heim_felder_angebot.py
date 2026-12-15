"""Heim-Felder am E-Auto anbieten oder nicht — die EINE Antwort für Monatsabschluss-Formular und CSV-Vorlage.

**Entscheid Gernot 5.12.2026** (A2 Punkt 1, Halt P1-H1): Die drei Felder «Heim: gesamt» (``ladung_kwh``), «Heim: PV»
(``ladung_pv_kwh``) und «Heim: Netz» (``ladung_netz_kwh``) am E-Auto stammen aus der Zeit, bevor die Wallbox die Quelle der
Heimladung wurde (BERECHNUNGEN «Wo die Wallbox die Quelle ist»). Ein Auto misst seine Heimladung nicht selbst. Angeboten
werden sie deshalb **nicht mehr**, wenn

1. dieses E-Auto in **keinem** gespeicherten Monat einen Wert in einem der drei Felder trägt (``is not None`` — eine 0 ist
   ein Wert, ``heimladung.traegt_heimlade_wert``) **und** keinem der drei Felder ein Zähler zugeordnet ist
   (``snapshot.keys.feld_hat_zaehler``: HA-Sensor oder angekommene MQTT-Stände, «keine» zählt nicht), **und**
2. an der Anlage eine **private** Wallbox in Betrieb Lade-Daten trägt (``HEIMLADE_FELDER["wallbox"]``, irgendein Monat)
   oder einem ihrer Lade-Felder ein Zähler zugeordnet ist.

Ausgenommen: ein **Dienstwagen** behält die Felder immer — der Daten-Checker fragt dort nach der Heimladung
(``emob_dienstwagen_heimladung_fehlt``), und die Rechnung trennt mit ihr dienstliche von privater Ladung an der privaten
Wallbox. Eine **dienstliche** Wallbox zählt nicht als Quelle (ihre Menge ist die dienstliche Ladung, Regel 3). Ein E-Auto
ohne (private) Wallbox behält die Felder.

**Was sich NICHT ändert:** keine gespeicherte und keine angezeigte Zahl; kein Leser, keine Regel (``heimladung.py``,
``reader.py``, Monats-Fakten, Layer, Daten-Checker). Der CSV-Import nimmt die Spalten weiter an, auch wenn die Vorlage sie
nicht anbietet (F-55: nie still etwas wegwerfen); der eigene Import, der CSV-Export und die Zuordnungs-Fläche bleiben.
Trägt das Auto später einen Wert (Import) oder bekommt es einen Zähler, erscheinen die Felder wieder.

**E-14 (Entscheid Gernot 13./14./15.12.2026) — schärfer für «Heim: PV» und «Heim: Netz» am privaten E-Auto:** diese beiden
Felder sind keine Eingabefelder mehr (``heimladung.pv_netz_ohne_eingabe``). Die CSV-Vorlage bietet sie einem privaten Auto nie
an; das Monatsabschluss-Formular zeigt sie nur, wenn der Monat im Feld einen gespeicherten Wert trägt (berichtigen und leeren
muss gehen) **oder** das Feld noch eine Zuordnung hat (``heim_pv_netz_zugeordnet`` — dieselbe Regel wie die Zuordnungs-Fläche
und der Daten-Checker ``eauto_heim_pv_netz_zuordnung``). Eine bestehende Zuordnung zählt weiter, auf allen Wegen wie bisher,
bis der Anwender sie auf «Keine» stellt (Gernot 14.12.2026: «Heim-Felder: über Daten-Checker»). Ein Dienstwagen behält beide
(E-6); «Heim: gesamt» folgt weiter der Regel oben. Gespeicherte Werte bleiben gültig, der CSV-Import nimmt die Spalten weiter an.

Aufrufer: ``api/routes/monatsabschluss/views.py::baue_kontext`` (Formular-Status — der Client übernimmt dessen Feldmenge,
``MonatsdatenForm.tsx::felderFuer``) und ``api/routes/import_export/csv_operations.py::get_csv_template_info`` (Vorlage).
"""

from __future__ import annotations

from datetime import date
from typing import Iterable, Mapping, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.field_definitions import (
    EAUTO_PV_NETZ_FELDER, HEIMLADE_FELDER, pv_netz_ohne_eingabe, traegt_heimlade_wert,
)
from backend.core.investition_parameter import ist_dienstlich, ist_privates_eauto
from backend.models.investition import InvestitionMonatsdaten

#: Die Felder, die am E-Auto ausgeblendet werden — dieselbe Menge wie Regel 1 (``HEIMLADE_FELDER``).
EAUTO_HEIM_FELDER: frozenset[str] = frozenset(HEIMLADE_FELDER["e-auto"])


async def lade_eautos_ohne_heim_felder(
    db: AsyncSession, anlage, investitionen: Iterable, heute: Optional[date] = None,
) -> frozenset[int]:
    """Die IDs der E-Autos dieser Anlage, denen die drei Heim-Felder nicht mehr angeboten werden (Modul-Docstring).

    Leer — und ohne jede Abfrage —, wenn es kein privates E-Auto oder keine private Wallbox in Betrieb gibt.
    """
    from backend.services.snapshot.keys import extract_quellen_energy, feld_hat_zaehler
    from backend.services.snapshot.reader import mqtt_zaehler_keys

    investitionen = list(investitionen)
    stichtag = heute or date.today()
    # E-15/E-17: ein Gastfahrzeug behält «Heim: gesamt» — das Feld ist dort der einzige Wert (``ist_privates_eauto``).
    autos = [i for i in investitionen if ist_privates_eauto(i)]
    wallboxen = [i for i in investitionen
                 if i.typ == "wallbox" and not ist_dienstlich(i) and i.ist_aktiv_an(stichtag)]
    if not autos or not wallboxen:
        return frozenset()

    mapping = (anlage.sensor_mapping or {}).get("investitionen") or {}
    quellen_energy = extract_quellen_energy(anlage)
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)

    def hat_zaehler(inv) -> bool:
        felder = (mapping.get(str(inv.id)) or {}).get("felder") or {}
        return any(
            feld_hat_zaehler(felder.get(feld), f"inv:{inv.id}:{feld}", quellen_energy, mqtt_keys)
            for feld in HEIMLADE_FELDER[inv.typ]
        )

    typ_je_id = {i.id: i.typ for i in (*autos, *wallboxen)}
    mit_wert: set[int] = set()
    zeilen = await db.execute(
        select(InvestitionMonatsdaten.investition_id, InvestitionMonatsdaten.verbrauch_daten)
        .where(InvestitionMonatsdaten.investition_id.in_(list(typ_je_id)))
    )
    for inv_id, daten in zeilen.all():
        if inv_id not in mit_wert and traegt_heimlade_wert(typ_je_id[inv_id], daten):
            mit_wert.add(inv_id)

    if not any(wb.id in mit_wert or hat_zaehler(wb) for wb in wallboxen):
        return frozenset()
    return frozenset(a.id for a in autos if a.id not in mit_wert and not hat_zaehler(a))


#: Quellenwahl, die keine Zuordnung ist: kein Eintrag, «Keine» und der Inbound-Stempel der B8-Materialisierung
#: (``mqtt_inbound_standard`` ist immer ein Stempel, N-780) — ob dann doch ein Zähler da ist, sagt ``feld_hat_zaehler``.
_KEINE_WAHL = (None, "keine", "mqtt_inbound_standard")


def heim_pv_netz_zugeordnet(anlage, inv_id: int, feld: str, quellen_energy: dict, mqtt_keys: set) -> bool:
    """E-14: trägt «Heim: PV»/«Heim: Netz» (``feld``) des Autos ``inv_id`` noch eine Zuordnung, die eedc liest?

    Ja, wenn der Anwender eine Quelle gewählt hat (HA, Connector, Gateway, eingefroren) oder ``snapshot.keys.feld_hat_zaehler``
    einen Zähler kennt (HA-Sensor, angekommene MQTT-Stände). Die eine Regel für Zuordnungs-Fläche, Monatsabschluss-Formular
    und Daten-Checker — damit der Sprung des Befunds das Feld immer findet und «Keine» es überall löst.
    """
    from backend.services.snapshot.keys import feld_hat_zaehler

    mapping = anlage.sensor_mapping or {}
    quelle = ((mapping.get("quellen") or {}).get(f"inv_energy_{inv_id}_{feld}") or {}).get("quelle")
    if quelle not in _KEINE_WAHL:
        return True
    config = (((mapping.get("investitionen") or {}).get(str(inv_id)) or {}).get("felder") or {}).get(feld)
    return feld_hat_zaehler(config, f"inv:{inv_id}:{feld}", quellen_energy, mqtt_keys)


async def lade_heim_pv_netz_zuordnungen(db: AsyncSession, anlage, investitionen: Iterable) -> frozenset[tuple[int, str]]:
    """``{(inv_id, feld), …}`` — die Felder «Heim: PV»/«Heim: Netz» privater E-Autos mit Zuordnung
    (``heim_pv_netz_zugeordnet``). Leer und ohne Abfrage, wenn die Anlage kein privates E-Auto hat."""
    from backend.services.snapshot.keys import extract_quellen_energy
    from backend.services.snapshot.reader import mqtt_zaehler_keys

    investitionen = list(investitionen)
    autos = [i for i in investitionen
             if pv_netz_ohne_eingabe(i.typ, i.parameter, EAUTO_PV_NETZ_FELDER[0], investitionen)]
    if not autos:
        return frozenset()
    quellen_energy = extract_quellen_energy(anlage)
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)
    return frozenset(
        (a.id, f) for a in autos for f in EAUTO_PV_NETZ_FELDER
        if heim_pv_netz_zugeordnet(anlage, a.id, f, quellen_energy, mqtt_keys)
    )


def ohne_heim_felder(
    felder: list[dict], inv, eautos_ohne: frozenset[int], verbrauch_daten: Optional[Mapping] = None,
    zuordnungen: frozenset[tuple[int, str]] = frozenset(), anlage_investitionen: Optional[Iterable] = None,
) -> list[dict]:
    """Die Feldliste eines Geräts ohne die Heim-Felder, die ihm nicht angeboten werden — sonst unverändert.

    * die drei Heim-Felder, wenn es eines der E-Autos aus ``lade_eautos_ohne_heim_felder`` ist (E-5);
    * «Heim: PV»/«Heim: Netz» eines privaten E-Autos (E-14), außer ``verbrauch_daten`` — die Zeile DES Monats im
      Formular — trägt im Feld einen Wert (auch 0) oder das Feld steht in ``zuordnungen``
      (``lade_heim_pv_netz_zuordnungen``). Ohne Monat und ohne Zuordnungen (CSV-Vorlage) fallen beide immer weg.
    """
    if inv.typ != "e-auto":
        return felder
    weg: set[str] = set(EAUTO_HEIM_FELDER) if inv.id in eautos_ohne else set()
    daten = verbrauch_daten or {}
    weg |= {f for f in EAUTO_PV_NETZ_FELDER
            if pv_netz_ohne_eingabe(inv.typ, inv.parameter, f, anlage_investitionen) and daten.get(f) is None}
    weg -= {f for f in EAUTO_PV_NETZ_FELDER if (inv.id, f) in zuordnungen}   # die Zuordnung muss lösbar bleiben
    return [f for f in felder if f.get("feld") not in weg] if weg else felder
