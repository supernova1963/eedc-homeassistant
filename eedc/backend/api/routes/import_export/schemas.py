"""
Import/Export Pydantic Schemas

Alle Datenmodelle für Import/Export-Operationen.
"""

from pydantic import BaseModel


class ImportResult(BaseModel):
    """Ergebnis eines CSV-Imports."""
    erfolg: bool
    importiert: int
    uebersprungen: int
    fehler: list[str]
    warnungen: list[str] = []
    # Kein `geschuetzt_count` hier (N-538): der CSV-Weg schreibt `manual:*`,
    # und eine manuelle Quelle wird nie abgewiesen — der Zaehler war tot.


class DemoDataResult(BaseModel):
    """Ergebnis der Demo-Daten Erstellung."""
    erfolg: bool
    anlage_id: int
    anlage_name: str
    monatsdaten_count: int
    investitionen_count: int
    strompreise_count: int
    message: str


class CSVTemplateInfo(BaseModel):
    """Info über das CSV-Template."""
    spalten: list[str]
    beschreibung: dict[str, str]
