"""Mitschrift der Prognose-Stände («App: Prognose-Seiten», Stufe C2, Regelblatt K2-1) — Tabelle ``prognose_staende``.

Eine Zeile je ``(anlage_id, quelle, stand_tag, stunde, zieltag)``: was die Quelle zur vollen Stunde ``stunde`` des Tages
``stand_tag`` als Ertrag des ganzen ``zieltag`` nennt (``zieltag`` = ``stand_tag`` oder der Tag danach). Kein Wert ⇒ keine
Zeile; eine gelieferte 0,0 ist ein Wert. Ein Stand wird nie geändert und nie nachgefüllt (der erste Schreibversuch gilt).

Nur an der Zeile ``eedc`` für ``zieltag = stand_tag`` (Felder desselben Kanon-Laufs, ``services/prognose_staende.py``):

* ``grenze_slot`` — bis zu welchem Backward-Slot das gemessene Ist reicht (``ist_bisher_bis_slot``);
  ``ist_bis_grenze_kwh`` (Ist bis zur Grenze) und ``soll_bis_grenze_kwh`` (Modell-Slots bis zur Grenze) sind mit ihr
  gemeinsam gesetzt oder gemeinsam leer — ohne Messung am Tag steht SQL-``NULL``, keine 0,0.
* ``modell_tag_kwh`` — Σ der Modell-Slots des Tages (dieselbe Reihe wie ``soll_bis_grenze_kwh``, zwei Stellen); ohne
  Grenze ist «Rest wie Prognose» dieser Wert, sonst ``modell_tag_kwh − soll_bis_grenze_kwh``.
* ``rest_modell_kwh`` — der Modell-Rest **ab der Minute des Schreibens** (``erstellt_am``), nicht ab ``grenze_slot``.
* ``faktor`` — der Nachführ-Faktor.

``modell_tag_kwh`` steht außerdem an der Zeile ``noxcast`` für ``zieltag = stand_tag`` (N-880): «Prognose heute» der Quelle,
der Tageswert, den NoxCast um 6 Uhr festschreibt und danach nicht nachführt (``kwh`` ist dort «Erwartung heute»); ohne Wert
SQL-``NULL``. Beide Bedeutungen sind «der nicht nachgeführte Tageswert» — an ``eedc`` die Σ der Modell-Slots, an ``noxcast``
der Wert der Quelle. Die übrigen Felder dieser Liste bleiben an ``noxcast`` leer.

``stundenprofil``: 24 Backward-Slots in kWh, nur an ``zieltag = stand_tag`` am ersten Stand des Tages je Quelle und an
jedem Stand der Stunden 6, 7, 8; sonst SQL-``NULL`` (``none_as_null=True`` — ohne das stünde der JSON-Text ``null``).

Primärschlüssel über die fünf Schlüsselspalten, keine eigene ``id`` (wie ``kanal_statistik``). Löschen: ``ON DELETE CASCADE``
an der Anlage; sonst nur der Aufräum-Lauf nach 400 Tagen.
"""

from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database import Base


class PrognoseStand(Base):
    __tablename__ = "prognose_staende"

    anlage_id: Mapped[int] = mapped_column(Integer, ForeignKey("anlagen.id", ondelete="CASCADE"), primary_key=True)
    quelle: Mapped[str] = mapped_column(String(12), primary_key=True)
    stand_tag: Mapped[date] = mapped_column(Date, primary_key=True)
    stunde: Mapped[int] = mapped_column(Integer, primary_key=True)
    zieltag: Mapped[date] = mapped_column(Date, primary_key=True)
    kwh: Mapped[float] = mapped_column(Float, nullable=False)
    ist_bis_grenze_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    grenze_slot: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    soll_bis_grenze_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    modell_tag_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rest_modell_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    faktor: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    stundenprofil: Mapped[Optional[Any]] = mapped_column(JSON(none_as_null=True), nullable=True)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime, nullable=False)
