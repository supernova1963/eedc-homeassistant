"""#448 — `GET /api/energie-profil/{anlage_id}/verfuegbare-tage`: alle Tage mit Tageswerten einer Anlage.

Die Tages-Navigation in Cockpit → Tag («ältester Tag mit Daten», «voriger/nächster Tag mit Daten», «~7 Tage»)
blättert über diese Liste, nicht nur über die 90-Tage-Liste der Tagesleiste; die Datumsauswahl beginnt am ersten
Eintrag. Über die echte Routen-Funktion und eine In-Memory-DB:

* aufsteigend, je Tag einmal, Lücken bleiben Lücken (nichts wird aufgefüllt);
* nur die eigene Anlage; ohne Tageswerte eine leere Liste;
* unbekannte Anlage ⇒ 404 wie die Nachbarn (`verfuegbare-monate`);
* nur lesend — die Tabelle hat danach dieselben Zeilen;
* die Antwort serialisiert die Tage als ISO-Datum (`YYYY-MM-DD`), so wie der Client sie vergleicht.
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from backend.api.routes.energie_profil.views import verfuegbare_tage
from backend.models import Anlage
from backend.models.tages_energie_profil import TagesZusammenfassung


async def _anlage(db, name: str) -> Anlage:
    a = Anlage(anlagenname=name, leistung_kwp=10.0, installationsdatum=date(2020, 1, 1), sensor_mapping={})
    db.add(a)
    await db.flush()
    return a


async def _tage(db, anlage: Anlage, tage: list[date]) -> None:
    for d in tage:
        db.add(TagesZusammenfassung(anlage_id=anlage.id, datum=d))
    await db.flush()


@pytest.mark.asyncio
async def test_alle_tage_aufsteigend_mit_luecke_nur_eigene_anlage(db):
    a = await _anlage(db, "A")
    b = await _anlage(db, "B")
    # Absichtlich unsortiert eingefügt, mit einer Lücke über einen Monat und einem Jahreswechsel.
    await _tage(db, a, [date(2026, 11, 23), date(2021, 3, 4), date(2025, 12, 31), date(2026, 1, 1), date(2026, 2, 15)])
    await _tage(db, b, [date(2019, 1, 1), date(2026, 11, 24)])

    antwort = await verfuegbare_tage(a.id, db)

    assert antwort.tage == [date(2021, 3, 4), date(2025, 12, 31), date(2026, 1, 1), date(2026, 2, 15), date(2026, 11, 23)]
    assert antwort.model_dump(mode="json") == {
        "tage": ["2021-03-04", "2025-12-31", "2026-01-01", "2026-02-15", "2026-11-23"],
    }


@pytest.mark.asyncio
async def test_ohne_tageswerte_leere_liste(db):
    a = await _anlage(db, "leer")
    antwort = await verfuegbare_tage(a.id, db)
    assert antwort.tage == []


@pytest.mark.asyncio
async def test_unbekannte_anlage_404(db):
    with pytest.raises(HTTPException) as e:
        await verfuegbare_tage(999, db)
    assert e.value.status_code == 404


@pytest.mark.asyncio
async def test_nur_lesend(db):
    a = await _anlage(db, "A")
    await _tage(db, a, [date(2024, 5, 1), date(2024, 5, 3)])
    vorher = await db.scalar(select(func.count()).select_from(TagesZusammenfassung))

    await verfuegbare_tage(a.id, db)

    assert await db.scalar(select(func.count()).select_from(TagesZusammenfassung)) == vorher
    assert not db.new and not db.dirty and not db.deleted
