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

Aufrufer: ``api/routes/monatsabschluss/views.py::baue_kontext`` (Formular-Status — der Client übernimmt dessen Feldmenge,
``MonatsdatenForm.tsx::felderFuer``) und ``api/routes/import_export/csv_operations.py::get_csv_template_info`` (Vorlage).
"""

from __future__ import annotations

from datetime import date
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.field_definitions import HEIMLADE_FELDER, traegt_heimlade_wert
from backend.core.investition_parameter import ist_dienstlich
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
    autos = [i for i in investitionen if i.typ == "e-auto" and not ist_dienstlich(i)]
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


def ohne_heim_felder(felder: list[dict], inv, eautos_ohne: frozenset[int]) -> list[dict]:
    """Die Feldliste eines Geräts ohne die drei Heim-Felder, wenn es eines der E-Autos aus
    ``lade_eautos_ohne_heim_felder`` ist — sonst unverändert."""
    if inv.typ != "e-auto" or inv.id not in eautos_ohne:
        return felder
    return [f for f in felder if f.get("feld") not in EAUTO_HEIM_FELDER]
