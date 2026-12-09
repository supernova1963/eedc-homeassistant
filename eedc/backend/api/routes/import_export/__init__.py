"""
Import/Export API Routes

Modulare Struktur für Import/Export-Operationen:
- csv_operations: CSV Import/Export/Template
- demo_data: Demo-Daten Erstellung/Löschung
- schemas: Pydantic-Modelle
- helpers: Gemeinsame Hilfsfunktionen
"""

from fastapi import APIRouter

from .csv_operations import router as csv_router
from .demo_data import router as demo_router
from .pdf_operations import router as pdf_router

# Re-export schemas for backwards compatibility
from .schemas import (
    ImportResult,
    DemoDataResult,
    CSVTemplateInfo,
)

# Kombinierter Router
router = APIRouter()

# CSV-Operationen (Template, Import, Export)
router.include_router(csv_router)

# Demo-Daten
router.include_router(demo_router)

# PDF-Export
router.include_router(pdf_router)

__all__ = [
    "router",
    "ImportResult",
    "DemoDataResult",
    "CSVTemplateInfo",
]
