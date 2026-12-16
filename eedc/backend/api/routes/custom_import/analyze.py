"""
Custom-Import — Analyze-Slice.

POST /analyze   — Datei hochladen, Spalten + Auto-Mapping erkennen.
GET  /fields    — Verfügbare EEDC-Zielfelder.
"""

import re
from typing import Optional, Sequence

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import get_db
from backend.api.routes.import_export.helpers import (
    _normalize_for_matching,
    _sanitize_column_name,
)
from backend.core.field_definitions import get_alle_felder_fuer_investition, pv_netz_ohne_eingabe
from backend.models.investition import Investition

from ._shared import (
    EEDC_FIELDS,
    _cache_key,
    _parse_csv_rows,
    _parse_json_rows,
    _read_file_content,
    _upload_cache,
)

router = APIRouter()


# ─── Models ──────────────────────────────────────────────────────────────────

class ColumnInfo(BaseModel):
    name: str
    sample_values: list[str]


class InvestitionSpalteInfo(BaseModel):
    spalte: str           # CSV-Spaltenname, z.B. "BYD_HVS_12_8_Ladung_kWh"
    inv_id: int
    inv_bezeichnung: str  # z.B. "BYD HVS 12.8"
    inv_typ: str          # z.B. "speicher"
    suffix: str           # z.B. "Ladung_kWh"


class AnalyzeResponse(BaseModel):
    dateiname: str
    format: str  # "csv" oder "json"
    spalten: list[ColumnInfo]
    zeilen_gesamt: int
    eedc_felder: list[dict]
    auto_mapping: dict[str, str]  # spalte → eedc_feld
    investitions_spalten: list[InvestitionSpalteInfo] = []
    investitions_felder: list[dict] = []  # dynamische Zielfelder für Mapping-Dropdown


# ─── Analyze-spezifische Helpers ─────────────────────────────────────────────

# Suchwörter je Zielfeld für den Zuordnungs-VORSCHLAG (N-848). Der Anwender prüft und ändert ihn in der Tabelle.
_SUCHWOERTER: dict[str, tuple[str, ...]] = {
    "jahr": ("jahr", "year", "date_year"),
    "monat": ("monat", "month", "date_month"),
    "pv_erzeugung_kwh": ("pv_erzeugung", "pv_ertrag", "erzeugung", "yield", "production", "generation", "pv_kwh", "pv_erzeugung_kwh"),
    "einspeisung_kwh": ("einspeisung", "feed_in", "export", "grid_export", "einspeisung_kwh"),
    "netzbezug_kwh": ("netzbezug", "grid_import", "bezug", "consumption_grid", "netzbezug_kwh", "buy"),
    "eigenverbrauch_kwh": ("eigenverbrauch", "self_consumption", "direct_use", "eigenverbrauch_kwh"),
    "batterie_ladung_kwh": ("batterie_ladung", "battery_charge", "bat_charge", "ladung", "batterie_ladung_kwh", "charge"),
    "batterie_entladung_kwh": ("batterie_entladung", "battery_discharge", "bat_discharge", "entladung", "batterie_entladung_kwh", "discharge"),
    "wallbox_ladung_kwh": ("wallbox_ladung", "wallbox", "ev_charge", "wallbox_ladung_kwh"),
    "eauto_km_gefahren": ("km_gefahren", "km", "mileage", "distance", "eauto_km"),
}
# Ein Spaltenname mit Geld, Preis, Anteil oder einem Quotienten («ct/kWh», «kWh/100 km») bekommt keinen Vorschlag —
# weder eine Menge noch Jahr oder Monat («zaehlergebuehr_euro_jahr»).
_GELD_ANTEIL_TEILE = (
    "cent", "euro", "€", "%", "/", "preis", "price", "kosten", "cost", "erlös", "erloes", "revenue",
    "vergütung", "verguetung", "prozent", "percent", "anteil", "share", "quote",
)
_GELD_ANTEIL_WOERTER = frozenset({"ct", "eur"})


def _ist_geld_oder_anteil(normalized: str) -> bool:
    if any(teil in normalized for teil in _GELD_ANTEIL_TEILE):
        return True
    return not _GELD_ANTEIL_WOERTER.isdisjoint(re.split(r"[^a-z0-9]+", normalized))


def _bester_treffer(normalized: str) -> Optional[tuple[str, int]]:
    """(Zielfeld, Rang) des längsten Suchworts in der Spalte, über alle Zielfelder; die genaue Übereinstimmung geht
    vor. Kein Treffer, wenn zwei Zielfelder gleich lange Suchwörter tragen («E_Auto_Ladung_PV_kWh»), und keiner für
    eine Spalte mit Geld, Preis, Anteil oder Quotient im Namen."""
    if _ist_geld_oder_anteil(normalized):
        return None
    treffer = [
        (1000 if kw == normalized else len(kw), feld)
        for feld, suchwoerter in _SUCHWOERTER.items()
        for kw in suchwoerter
        if kw in normalized
    ]
    if not treffer:
        return None
    rang = max(r for r, _ in treffer)
    felder = {feld for r, feld in treffer if r == rang}
    return (felder.pop(), rang) if len(felder) == 1 else None


def _normalisiert(name: str) -> str:
    return name.lower().replace(" ", "_").replace("-", "_")


def _geraete_praefixe(headers: list[str]) -> tuple[str, ...]:
    """Die Geräte einer eedc-CSV-Vorlage bzw. eines eedc-CSV-Exports: jedes Gerät trägt «<Gerät>_Sonderkosten_Euro».
    Ihre Spalten («BYD_HVS_Ladung_kWh», «Balkonkraftwerk_Eigenverbrauch_kWh») bekommen keinen Vorschlag auf ein Feld
    der Anlage — mit gewählter Anlage erkennt eedc sie als Geräte-Spalten."""
    ende = "_Sonderkosten_Euro"
    return tuple(h[: -len(ende) + 1] for h in headers if h.endswith(ende) and len(h) > len(ende))


def _auto_detect_mapping(headers: list[str]) -> dict[str, str]:
    """Schlägt je Spalte ein Zielfeld vor (N-848): je Spalte gewinnt das längste passende Suchwort über alle
    Zielfelder («entladung» vor «ladung», «discharge» vor «charge»), je Zielfeld die Spalte mit dem besten Treffer
    (gleich gut: die erste). Eine Spalte, deren bestes Zielfeld eine bessere hat, bleibt ohne Vorschlag.
    Grenzen: Fehlen einer eedc-Vorlage die Spalten «<Gerät>_Sonderkosten_Euro» (vom Anwender gelöscht), bekommen ihre
    Geräte-Spalten wieder Teilwort-Vorschläge auf Felder der Anlage. Eine Geld-Spalte ohne erkennbares Wort im Namen
    (etwa «Netzbezug Betrag») kann weiter als Menge vorgeschlagen werden."""
    beste: dict[str, tuple[int, str]] = {}
    geraete = _geraete_praefixe(headers)
    for header in headers:
        treffer = _bester_treffer(_normalisiert(header))
        if treffer is None or header.startswith(geraete):
            continue
        if treffer[1] > beste.get(treffer[0], (0, ""))[0]:
            beste[treffer[0]] = (treffer[1], header)
    gewaehlt = {header: feld for feld, (_, header) in beste.items()}
    return {header: gewaehlt[header] for header in headers if header in gewaehlt}


def _build_investition_felder(investitionen: list) -> list[dict]:
    """
    Erzeugt dynamische Zielfelder für das Mapping-Dropdown aus den Investitionen einer Anlage.
    Format: {"id": "inv:42:pv_erzeugung_kwh", "label": "PV-Modul: Bauer 385 – Erzeugung (kWh)", ...}

    Felddefinitionen kommen aus field_definitions.INVESTITION_FELDER — kein hardcodierter Typ-Check.
    """
    # Typ → Gruppen-ID + Anzeige-Präfix
    TYP_META = {
        "pv-module":      ("inv_pv",        "PV-Modul"),
        "wechselrichter": ("inv_pv",        "Wechselrichter"),
        "speicher":       ("inv_speicher",   "Speicher"),
        "e-auto":         ("inv_eauto",      "E-Auto"),
        "wallbox":        ("inv_wallbox",    "Wallbox"),
        "waermepumpe":    ("inv_wp",         "WP"),
        "balkonkraftwerk":("inv_bkw",        "BKW"),
        "sonstiges":      ("inv_sonstiges",  "Sonstiges"),
    }

    felder = []
    for inv in investitionen:
        group, prefix = TYP_META.get(inv.typ, ("inv_sonstiges", inv.typ))
        bez = inv.bezeichnung
        inv_id = inv.id

        for feld in get_alle_felder_fuer_investition(inv.typ, inv.parameter):
            feld_name = feld["feld"]
            if pv_netz_ohne_eingabe(inv.typ, inv.parameter, feld_name, investitionen):
                # E-14: «Heim: PV/Netz» am privaten E-Auto ist kein Ziel mehr; eine gespeicherte alte Vorlage wendet
                # `apply` weiter an (wie der CSV-Import alter Spalten, E-5).
                continue
            if inv.typ == "e-auto" and feld.get("nicht_an_dieser_bauart"):
                # E-15 (Stufe 2b): ein Gastfahrzeug hat keine km, keinen Fahrverbrauch und keine externe Ladung —
                # dieselben Felder fehlen im Formular und im Monatsabschluss.
                continue
            einheit = feld["einheit"]
            label_teil = feld["label"]
            einheit_str = f" ({einheit})" if einheit else ""
            felder.append({
                "id": f"inv:{inv_id}:{feld_name}",
                "label": f"{prefix}: {bez} – {label_teil}{einheit_str}",
                "required": False,
                "group": group,
                # Der Erklaertext des Feldes aus dem SoT. Bis 01.09.2026 baute
                # diese Option NUR aus `label` + Einheit — der `hinweis`, der
                # bei jedem Energiefeld sagt, ob eine elektrische oder eine
                # thermische Groesse erwartet wird, erreichte die
                # Zuordnungs-Flaeche nie. Genau dort ordnete ein Melder
                # (dietmar1968, T89667 #283) eine Umgebungswaerme-Spalte auf ein
                # Waermemengen-Feld zu; der Wert stand danach ueberall.
                # `None`, wo der SoT keinen Hinweis fuehrt — der Client zeigt
                # dann nichts, statt eine leere Zeile zu reservieren.
                "hinweis": feld.get("hinweis"),
            })

    return felder


async def _detect_investition_spalten(
    headers: list[str],
    anlage_id: int,
    db: AsyncSession,
) -> list[InvestitionSpalteInfo]:
    """Erkennt welche CSV-Spalten zu Investitionen der Anlage gehören.

    known_suffixes werden aus field_definitions abgeleitet — kein hardcodierter Suffix-Block.
    """
    result = await db.execute(
        select(Investition).where(Investition.anlage_id == anlage_id)
    )
    investitionen = result.scalars().all()
    return _erkenne_investitions_spalten(headers, investitionen)


def _erkenne_investitions_spalten(
    headers: list[str],
    investitionen: Sequence[Investition],
) -> list[InvestitionSpalteInfo]:
    """Die Erkennung selbst, ohne Datenbank — Vorschau und Import rufen sie mit den schon geladenen Investitionen
    (N-706: eine Erkennung für beide, keine zusätzliche Abfrage im Schreibweg)."""
    if not investitionen:
        return []

    # Lookup-Tabelle + known_suffixes aus Registry
    inv_field_entries = []
    for inv in investitionen:
        sanitized = _sanitize_column_name(inv.bezeichnung)
        normalized = _normalize_for_matching(inv.bezeichnung)
        for feld in get_alle_felder_fuer_investition(inv.typ, inv.parameter):
            csv_suffix = feld.get("csv_suffix")
            if csv_suffix:
                inv_field_entries.append((inv, sanitized, normalized, csv_suffix))
            alt = feld.get("csv_suffix_alt")
            if alt:
                inv_field_entries.append((inv, sanitized, normalized, alt))

    # Sonderkosten für alle Typen ergänzen
    SONDERKOSTEN_SUFFIXE = ("Sonderkosten_Euro", "Sonderkosten_Notiz")
    for inv in investitionen:
        sanitized = _sanitize_column_name(inv.bezeichnung)
        normalized = _normalize_for_matching(inv.bezeichnung)
        for sk in SONDERKOSTEN_SUFFIXE:
            inv_field_entries.append((inv, sanitized, normalized, sk))

    known_suffixes = sorted(
        {entry[3] for entry in inv_field_entries},
        key=len, reverse=True
    )

    detected: list[InvestitionSpalteInfo] = []
    for col in headers:
        matched = False
        for inv, sanitized, normalized, csv_suffix in inv_field_entries:
            # Strategie 1: exaktes Präfix-Match
            if col == f"{sanitized}_{csv_suffix}" or col == sanitized:
                detected.append(InvestitionSpalteInfo(
                    spalte=col,
                    inv_id=inv.id,
                    inv_bezeichnung=inv.bezeichnung,
                    inv_typ=inv.typ,
                    suffix=csv_suffix,
                ))
                matched = True
                break

        if matched:
            continue

        # Strategie 2: Suffix-basiertes Matching
        for suffix in known_suffixes:
            if col.endswith("_" + suffix):
                prefix = col[: -len(suffix) - 1]
                prefix_norm = _normalize_for_matching(prefix)
                for inv, sanitized, normalized, csv_suffix in inv_field_entries:
                    if csv_suffix == suffix and (
                        prefix_norm == normalized or prefix == sanitized
                    ):
                        detected.append(InvestitionSpalteInfo(
                            spalte=col,
                            inv_id=inv.id,
                            inv_bezeichnung=inv.bezeichnung,
                            inv_typ=inv.typ,
                            suffix=suffix,
                        ))
                        matched = True
                        break
            if matched:
                break

    return detected


def _erkannte_geraete_spalten(
    headers: list[str],
    investitionen: Sequence[Investition],
) -> dict[str, tuple[int, Optional[dict]]]:
    """Die erkannten Geräte-Spalten für den Zeilen-Kern (`_shared.plane_zuordnung`): Spalte → (Investitions-ID,
    Registry-Feld). Das Feld ist das, das v09 für diesen Suffix schreibt (nur Felder mit `csv_suffix`, wie v09);
    `None` für die Sonderkosten-Spalten, die kein Registry-Feld sind."""
    je_id = {inv.id: inv for inv in investitionen}
    erkannte: dict[str, tuple[int, Optional[dict]]] = {}
    for info in _erkenne_investitions_spalten(headers, investitionen):
        inv = je_id[info.inv_id]
        feld = next(
            (
                f for f in get_alle_felder_fuer_investition(inv.typ, inv.parameter)
                if f.get("csv_suffix") and info.suffix in (f.get("csv_suffix"), f.get("csv_suffix_alt"))
            ),
            None,
        )
        erkannte[info.spalte] = (info.inv_id, feld)
    return erkannte


# ─── Endpoints ────────────────────────────────────────────────────────────────


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_file(
    file: UploadFile = File(...),
    anlage_id: Optional[int] = Query(None, description="Anlage-ID für Investitions-Erkennung"),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Datei hochladen und Spalten erkennen. Gibt Spalten mit Beispielwerten zurück."""
    content_bytes = await file.read()
    content = _read_file_content(content_bytes)

    if not content.strip():
        raise HTTPException(400, "Die Datei ist leer.")

    filename = file.filename or "upload"
    is_json = filename.lower().endswith(".json") or content.strip().startswith(("{", "["))

    if is_json:
        headers, rows = _parse_json_rows(content)
        file_format = "json"
    else:
        headers, rows = _parse_csv_rows(content)
        file_format = "csv"

    if not rows:
        raise HTTPException(400, "Keine Datenzeilen in der Datei gefunden.")

    # Sample-Werte sammeln (max 3 pro Spalte)
    spalten: list[ColumnInfo] = []
    for h in headers:
        samples = []
        for row in rows[:5]:
            val = row.get(h, "")
            if val and len(samples) < 3:
                samples.append(val[:50])
        spalten.append(ColumnInfo(name=h, sample_values=samples))

    # Auto-Mapping versuchen
    auto_mapping = _auto_detect_mapping(headers)

    # Investitions-Spalten erkennen + Zielfelder für Dropdown generieren (wenn anlage_id bekannt)
    investitions_spalten: list[InvestitionSpalteInfo] = []
    investitions_felder: list[dict] = []
    if anlage_id:
        inv_result = await db.execute(
            select(Investition).where(Investition.anlage_id == anlage_id)
        )
        investitionen_list = list(inv_result.scalars().all())
        investitions_spalten = await _detect_investition_spalten(headers, anlage_id, db)
        investitions_felder = _build_investition_felder(investitionen_list)

    # In Cache speichern für Preview
    key = _cache_key(filename, content)
    _upload_cache[key] = (headers, rows, filename)

    # Cache aufräumen (max 20 Einträge)
    if len(_upload_cache) > 20:
        oldest = list(_upload_cache.keys())[0]
        del _upload_cache[oldest]

    return AnalyzeResponse(
        dateiname=filename,
        format=file_format,
        spalten=spalten,
        zeilen_gesamt=len(rows),
        eedc_felder=EEDC_FIELDS,
        auto_mapping=auto_mapping,
        investitions_spalten=investitions_spalten,
        investitions_felder=investitions_felder,
    )


@router.get("/fields")
async def get_fields():
    """Verfügbare EEDC-Zielfelder für das Mapping."""
    return EEDC_FIELDS
