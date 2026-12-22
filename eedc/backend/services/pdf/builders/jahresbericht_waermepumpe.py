"""
Jahresbericht — Abschnitt Wärmepumpe: die Tageszähler (Kompressor-Starts, Betriebsstunden) und der Kontext
„waermepumpe" des Templates.

Ausgelagert aus `jahresbericht.py` (Etappe 1, Lauf 13; Dateilänge). Reine Datenschicht wie der Builder.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.waermepumpe_kennzahl import laufzeit_je_start

if TYPE_CHECKING:
    from backend.services.pdf.builders.jahresbericht import _FaktenSummen, _GeraeteKennzahlen


@dataclass
class _WpZaehler:
    """Abschnitt 9 (WP-Counter) — Summe über die Geräte und die Zeilen je Gerät (WK-13, Lauf 13)."""

    starts_summe: Optional[int] = None
    betriebsstunden_summe: Optional[float] = None
    laufzeit_pro_start_h: Optional[float] = None
    geraete: list[dict] = field(default_factory=list)


async def _wp_zaehler(
    db: AsyncSession, anlage_id: int, jahr: Optional[int], investitionen, hat_waermepumpe: bool,
) -> _WpZaehler:
    """Abschnitt 9 (WP-Counter) — Starts, Betriebsstunden, Ø Laufzeit je Start; je Größe None ohne Zähler.

    WK-13 (Lauf 13): Starts und Betriebsstunden gehören dem Gerät. Ein Gerät mit Wert: wie bisher eine Zeile je Größe,
    die Laufzeit je Start ist die des Geräts. Mehrere Geräte mit Wert: ``geraete`` trägt je Gerät Name, Starts, Stunden
    und die Laufzeit je Start des Geräts; die Summe bleibt als Zusammenfassung, eine gemeinsame Laufzeit je Start gibt
    es nicht (sie beschriebe keinen Verdichter). Die Formel liegt im Layer (``laufzeit_je_start``) wie im Hub.
    """
    # ── WP-Counter (#238): Kompressor-Starts + Betriebsstunden über den
    # Berichtszeitraum aus TagesZusammenfassung.komponenten_starts summiert.
    # Quelle/Logik analog zum Monatsbericht (aktueller_monat.py); respektiert
    # Anschaffungs-/Stilllegungsdatum je WP über ist_aktiv_im_monat.
    if not hat_waermepumpe:
        return _WpZaehler()
    z = _WpZaehler()
    z.starts_summe, z.betriebsstunden_summe, je_geraet = await _wp_zaehler_summen(db, anlage_id, jahr, investitionen)
    if len(je_geraet) > 1:
        z.geraete = [
            {"name": name, "starts": st, "betriebsstunden": h, "laufzeit_pro_start_h": laufzeit_je_start(st, h)[0]}
            for name, st, h in je_geraet
        ]
    elif je_geraet:
        _, st, h = je_geraet[0]
        z.laufzeit_pro_start_h = laufzeit_je_start(st, h)[0]
    return z


async def _wp_zaehler_summen(db: AsyncSession, anlage_id: int, jahr: Optional[int], investitionen):
    """Die Tageszähler der im jeweiligen Monat aktiven Wärmepumpen — (Starts, Stunden, je Gerät), je None ohne Zähler.

    ``je Gerät`` ist die Liste ``(Name, Starts, Stunden)`` der Geräte mit mindestens einem Wert, in der Reihenfolge der
    Investitionen; eine Größe ohne Wert des Geräts ist None (Harte Regel Nr. 2 — kein Schlüssel ⇒ kein Wert, 0 ⇒ 0).
    """
    from backend.models.tages_energie_profil import TagesZusammenfassung
    from sqlalchemy import extract as _extract
    wp_invs = [i for i in investitionen if i.typ == "waermepumpe"]
    tz_stmt = (
        select(TagesZusammenfassung.datum, TagesZusammenfassung.komponenten_starts)
        .where(TagesZusammenfassung.anlage_id == anlage_id)
        .where(TagesZusammenfassung.komponenten_starts.is_not(None))
    )
    if jahr is not None:
        tz_stmt = tz_stmt.where(_extract("year", TagesZusammenfassung.datum) == jahr)
    tz_res = await db.execute(tz_stmt)
    starts: dict[str, int] = {}
    stunden: dict[str, float] = {}
    for datum_, komp in tz_res.all():
        aktive_ids = {
            str(i.id) for i in wp_invs
            if i.ist_aktiv_im_monat(datum_.year, datum_.month)
        }
        if not aktive_ids:
            continue
        for inv_id_str, c in ((komp or {}).get("wp_starts_anzahl") or {}).items():
            if inv_id_str in aktive_ids and isinstance(c, (int, float)) and c >= 0:
                starts[inv_id_str] = starts.get(inv_id_str, 0) + int(c)
        for inv_id_str, h in ((komp or {}).get("wp_betriebsstunden") or {}).items():
            if inv_id_str in aktive_ids and isinstance(h, (int, float)) and h >= 0:
                stunden[inv_id_str] = stunden.get(inv_id_str, 0.0) + float(h)
    je_geraet = [
        (i.bezeichnung, starts.get(str(i.id)),
         round(stunden[str(i.id)], 1) if str(i.id) in stunden else None)
        for i in wp_invs if str(i.id) in starts or str(i.id) in stunden
    ]
    wp_starts_summe = sum(starts.values()) if starts else None
    wp_betriebsstunden_summe = round(sum(stunden.values()), 1) if stunden else None
    return wp_starts_summe, wp_betriebsstunden_summe, je_geraet


def _wp_strom_erfasst(fakten) -> bool:
    """Hat ein Monat des Berichts Strom einer Wärmepumpe — gemessen, auch 0 (``WpFakten.strom_gemessen``), oder > 0?

    Harte Regel «Zähler und HA-Parität» Nr. 2: ohne einen solchen Monat fehlt der Stromverbrauch («–», Nr. 2 b) und mit
    ihm jede Zahl, die ihn als Eingang hat (Nr. 6) — die CO₂-Einsparung der Wärmepumpe; eine gemessene 0 bleibt 0
    (Nr. 2 c). Bis 22.12.2026 druckte der Bericht den Vorgabewert ``WpFakten.strom_kwh = 0.0`` als «0 kWh» neben
    «kein Stromverbrauch erfasst» und «0 kg» CO₂. Dieselbe Trennung wie ``waerme_kwh`` unten (E4d) und die Community.
    """
    return any(f.wp.strom_gemessen or f.wp.strom_kwh > 0 for f in fakten)


def _kontext_waermepumpe(
    hat_waermepumpe, fakten, s: _FaktenSummen, g: _GeraeteKennzahlen, wp_z: _WpZaehler,
) -> dict:
    """Kontext „waermepumpe" — Mengen, Arbeitszahlen mit Grund, Zähler."""
    wp_waerme, _wpk = s.wp_waerme, g.wpk
    return {
        "vorhanden": hat_waermepumpe,
        # F-43: **Anzeige** trennt „nicht gemessen" von „gemessene 0", die
        # Rechnung oben nicht (dort ist 0 der richtige Summand). `WpFakten`
        # trägt `float = 0.0` als Default; ohne diese Trennung rendert
        # `fmt_kwh(0.0)` ein „0 kWh", während der COP daneben korrekt „–"
        # sagt — dieselbe Tabelle, zwei Wahrheiten. Eine Klimaanlage ohne
        # Wärmemengenzähler bekam so drei erfundene Nullen.
        # Konvention übernommen, nicht erfunden: `aktueller_monat.py`
        # trägt einen Monatswert ebenfalls nur `if wert > 0` ein — deshalb
        # sagen Cockpit → Monat und (darüber aggregiert) → Jahr längst „—".
        # Das PDF war der einzige Konsument, der es nicht tat.
        # HA-Bauform E4d (Bauplan §8a, Rest N-585): eine GEMESSENE 0 ist ein Wert — „0 kWh" statt „—", wenn ein
        # Monat des Berichts die Wärme gemessen hat (`WpFakten.waerme_gemessen`; „kein Betrieb", kein fehlender Zähler).
        "waerme_kwh": (
            wp_waerme if wp_waerme > 0 or any(f.wp.waerme_gemessen for f in fakten) else None
        ),
        # N-673: dieselbe Trennung für die Aufteilung — gemessen (auch 0) ⇒ Wert, ungemessen ⇒ „—".
        "heizung_kwh": s.wp_heizung,
        "warmwasser_kwh": s.wp_warmwasser,
        "strom_kwh": s.wp_strom if _wp_strom_erfasst(fakten) else None,
        "cop": g.wp_cop,
        "cop_grund": _wpk.arbeitszahl.grund,
        "cop_hinweis": _wpk.arbeitszahl.hinweis,
        # Kennzahlen je Funktion nur, wo getrennt gemessen wurde (R2) — sonst
        # trägt der Grund, warum nicht.
        "hat_split": _wpk.hat_split,
        "jaz_heizen": _wpk.je_funktion.heizen.wert,
        "jaz_heizen_grund": _wpk.je_funktion.heizen.grund,
        "jaz_warmwasser": _wpk.je_funktion.warmwasser.wert,
        "jaz_warmwasser_grund": _wpk.je_funktion.warmwasser.grund,
        # Kühlen wie Heizen/Warmwasser: Zeile mit Wert oder mit Grund (S3) —
        # dieselbe Regel wie Monatsbericht und Cockpit → Jahr.
        "jaz_kuehlen": _wpk.kuehlen.wert,
        "jaz_kuehlen_grund": _wpk.kuehlen.grund,
        "waerme_herkunft": _wpk.herkunft if _wpk.abgeleitet else None,
        "ersparnis_vorbehalt": _wpk.vorbehalt,
        "starts_summe": wp_z.starts_summe,
        "betriebsstunden_summe": wp_z.betriebsstunden_summe,
        "laufzeit_pro_start_h": wp_z.laufzeit_pro_start_h,
        # WK-13: mehrere Geräte mit Wert ⇒ je Gerät eine Zeile; die Summen oben bleiben als Zusammenfassung. Der
        # Schlüssel steht nur dann — der Kontext einer Anlage mit einem Gerät bleibt, wie er war.
        **({"zaehler_je_geraet": wp_z.geraete} if wp_z.geraete else {}),
    }
