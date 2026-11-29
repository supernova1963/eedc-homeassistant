"""Die Netz-Ladung einer Wallbox-Monatszeile folgt «Ladung» und «Ladung PV» (Nachtrag N8, 28.11.2026).

**Warum es diese Datei gibt.** Das Formular der Wallbox kennt «Ladung» (``ladung_kwh``) und «Ladung PV»
(``ladung_pv_kwh``), aber kein Feld «Ladung Netz» (``core/field_definitions/bedingungen.py``, Block Wallbox). Eine
gespeicherte ``ladung_netz_kwh`` (etwa aus einem Import) blieb beim Speichern stehen; *Cockpit → Monat* liest PV + Netz
(``core/field_definitions/reader.py::get_emob_pv_netz_kwh``), das Wallbox-Dashboard die Ladung — zwei Zahlen für einen
Monat (Produktiv-Kopie 11/2025: Ladung 164,9, Cockpit 40,0 + 75,0 = 115,0). Der Monatsabschluss hat Vorrang (Gernot
28.11.2026), die Netz-Ladung einer Wallbox-Zeile ist damit der Rest.

**Die Regel** (nach einem Schreibvorgang auf die ``verbrauch_daten`` einer Wallbox-Zeile, ``Investition.typ ==
"wallbox"``):

- Auslöser: geschrieben wurde ``ladung_kwh`` oder ``ladung_pv_kwh``, geliefert wurde **kein** ``ladung_netz_kwh``
  (ein Import mit eigener Netz-Spalte, ``data_import._wallbox_verbrauch``, behält seine Zahl). Ein erneutes Speichern
  ohne Änderung heilt eine Bestandszeile.
- nur, wenn die Zeile danach eine gespeicherte Netz-Zahl trägt (nicht ``None``) — sonst leitet der Leser schon ab;
- Ladung und PV gesetzt ⇒ ``ladung_netz_kwh = max(0, Ladung − PV)`` (``netzladung_als_rest_kwh``);
- PV leer ⇒ Netz leer (``None``; die Aufteilung ist nicht mehr gepflegt, der Leser behandelt ``None`` wie fehlend);
- Ladung leer ⇒ nichts.

Geschrieben wird über ``write_json_subkey_with_provenance`` mit Quelle, Schreiber (und Haken «überschreiben») des
auslösenden Schreibvorgangs. ``netzbezug_eigener_tarif_kwh`` und alle anderen Schlüssel bleiben unberührt, E-Auto-Zeilen
ebenfalls (dort ist «Heim: Netz» ein Formularfeld). Kein Leser ändert sich.

Aufrufer: ``api/routes/monatsabschluss/wizard.py`` (Monatsabschluss), ``api/routes/monatsdaten.py`` (Formular
«Monatsdaten»), ``api/routes/ha_statistics_import.py`` (Statistik-Import), ``services/import_writer.py`` (alle Importe).
Probe: ``tests/test_n8_wallbox_netz_rest.py``.
"""

from __future__ import annotations

from typing import Any, Final, Iterable, Mapping, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.pv_anteil_ladung import netzladung_als_rest_kwh
from backend.models.investition import Investition, InvestitionMonatsdaten
from backend.services.provenance import WriteResult, write_json_subkey_with_provenance

NETZ_FELD: Final[str] = "ladung_netz_kwh"
AUSLOESER_FELDER: Final[frozenset[str]] = frozenset({"ladung_kwh", "ladung_pv_kwh"})


def angewandte_felder(ergebnisse: Mapping[str, WriteResult]) -> list[str]:
    """Die Schlüssel, deren Schreibvorgang übernommen wurde (abgelehnte und übersprungene zählen nicht)."""
    return [feld for feld, res in ergebnisse.items() if res.applied]


def _neuer_netzwert(daten: Mapping[str, Any]) -> tuple[bool, Optional[float]]:
    """(zu schreiben?, Wert) aus der Zeile nach dem Schreiben — ohne Ladung oder ohne gespeicherte Netz-Zahl nichts."""
    ladung = daten.get("ladung_kwh")
    if ladung is None or daten.get(NETZ_FELD) is None:
        return (False, None)
    pv = daten.get("ladung_pv_kwh")
    neu = None if pv is None else netzladung_als_rest_kwh(float(ladung), float(pv))
    return (neu != daten.get(NETZ_FELD), neu)


async def ziehe_wallbox_netz_nach(
    db: AsyncSession,
    imd: InvestitionMonatsdaten,
    geliefert: Iterable[str],
    geschrieben: Optional[Iterable[str]] = None,
    *,
    source: str,
    writer: str,
    input_hash: Optional[str] = None,
    benutzer_override: bool = False,
    inv_typ: Optional[str] = None,
) -> Optional[WriteResult]:
    """Zieht ``ladung_netz_kwh`` einer Wallbox-Zeile als Rest nach (Regel im Modul-Docstring).

    ``geliefert``: die Schlüssel des Schreibvorgangs; ``geschrieben``: die davon übernommenen (Vorgabe: alle
    gelieferten — ein Formular-Schreibvorgang wird immer übernommen). ``inv_typ`` spart die Abfrage, wenn der
    Aufrufer den Typ kennt. Gibt das Ergebnis des Netz-Schreibvorgangs zurück, sonst ``None``.
    """
    geliefert = set(geliefert)
    geschrieben = geliefert if geschrieben is None else set(geschrieben)
    if NETZ_FELD in geliefert or not (geschrieben & AUSLOESER_FELDER):
        return None
    schreiben, neu = _neuer_netzwert(imd.verbrauch_daten or {})
    if not schreiben:
        return None
    if inv_typ is None:
        inv_typ = (await db.execute(
            select(Investition.typ).where(Investition.id == imd.investition_id)
        )).scalar_one_or_none()
    if inv_typ != "wallbox":
        return None
    return await write_json_subkey_with_provenance(
        db, imd, "verbrauch_daten", NETZ_FELD, neu,
        source=source, writer=writer, input_hash=input_hash, benutzer_override=benutzer_override,
    )
