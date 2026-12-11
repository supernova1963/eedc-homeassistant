"""Spanne (K3-5) und Lage-Satz (K3-7) — der Sammler («App: Prognose-Seiten», Stufe C3, Sitzung 4).

Die Formeln stehen im Layer (``core/berechnungen/prognose_spanne.py``, ``prognose_nachfuehrung.lage_satz``); hier wird nur
gesammelt, welche Tage, welcher Stand und welches Ist gelten. Leser: die Live-Sicht (``api/routes/live_wetter_antwort.py``,
Felder ``spanne_heute``, ``spanne_morgen``, ``lage_satz``), ab Stufe C3 Sitzung 6 die Lese-Routen.

**Spanne — die Seite zeigt die Spanne der Quelle, die sie führt** (K3-5 Punkt 2):

* ``eedc`` **heute**: ``r = I ÷ V`` je Tag vor heute mit Tagesvergleich (``tage_ohne_tagesvergleich``, Achse «pv»), gemessenem
  Ist (``pv_ist_gemessen_je_tag`` — ein Tag ohne PV-Schlüssel ist kein Ist, Sitzung 4 Punkt 0) und Vortagswert
  ``V = Σ pv_prognose_stundenprofil > 0`` (first-write des ersten Prefetch-Laufs nach Mitternacht, A-20 —
  ``profil_tageswert_kwh``); die jüngsten 90 solchen Tage, ab 60. Spanne ``[V_T × u; V_T × o]`` mit dem Modell-Tageswert
  von heute (``KanonTag.eedc_kwh`` = Σ des korrigierten Profils, nicht der nachgeführte Wert); Band je Stunde aus den Slots
  des korrigierten Profils, gekappt an der Grenze, wo das Profil gekappt ist (Gesetzt 2: Slots mit Abregelung > 0, Grenze
  = der gekappte Roh-Slot ``om_stundenprofil_kwh``).
* ``eedc`` **morgen**: ``r = Ist ÷ letzter Stand des Vortags`` (``prognose_staende.stand_vortag``, Quelle ``eedc``), ab 60
  solchen Tagen (Gegenprüfung GP-4, F-16) — vorher keine eigene Spanne für morgen. ``V`` morgen = ``KanonTag.eedc_kwh`` von
  morgen (der Stand, den eedc jetzt für morgen nennt). Kein Band je Stunde für morgen.
* ``solcast``: ``p10``/``p90`` des Abrufs (heute ``daily_p10_kwh``/``daily_p90_kwh``, morgen der Eintrag von ``tage_voraus``)
  — nur wenn ``p90 > 0`` (der Abruf setzt ein fehlendes Attribut auf 0). ``noxcast``: ``p10``/``p90`` der Sensoren «Erwartung
  heute» und «Prognose morgen» (K3-1). ``sfml`` liefert keine ⇒ keine Spanne. Eine fremde Spanne mit unten über oben zeigt
  eedc nicht.

**Lage-Satz** (K3-7): Soll = Σ der Slots des Stands «Morgen» (``prognose_staende.stand_morgen``) der Seiten-Quelle bis
einschließlich Messgrenze; Ist = ``ist_bisher_kwh`` (A-02). Kein Satz ohne Morgen-Stand mit Profil, ohne Messgrenze, und an
einem Tag der älteren Tagesart mit lieferndem sonstigem Erzeuger — die Lesestelle des PV-Ist meldet ihn über
``pv_ist_heute.PvIstHeute.summe_kwh`` (gesetzt nur an einem solchen Tag: ``PvStunden.ohne_pv_stunden``); dort wächst die
Messgrenze mit dem Erzeuger, während das PV-Ist steht (A-02 Schritt 4, GP-7). Der Grund steht im Feld ``grund``.

**Tagesspeicher der Faktoren** (Sitzung 5, Punkt A — Muster ``lernfaktor._lernfaktor_cache``): ``u``/``o`` für heute und
für morgen entstehen nur aus Tagen vor ``heute`` und ändern sich höchstens einmal am Tag. Je Anlage und Art (``heute`` ·
``morgen``) hält ``_faktoren_cache`` das Ergebnis samt Tag; ein Eintrag eines anderen Tags gilt nicht. Verworfen wird er
wie der Lernfaktor: am Tageswechsel und mit dem Prozess (eine Vollbackup-Wiederherstellung startet eedc neu). Eine
Reparatur oder Neuberechnung eines vergangenen Tags wirkt — wie beim Lernfaktor — ab dem nächsten Tag. ``cache_leeren``
für Tests (ein Worker öffnet viele Datenbanken mit derselben Anlagen-ID) und Messläufe.

Schwestern: ``services/prognose_genauigkeit_service.py`` (Güte K3-3, ``profil_tageswert_kwh``), ``services/prognose_staende.py``
(Mitschrift), ``services/energie_profil/pv_ist_heute.py`` (Ist).
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from sqlalchemy import select

from backend.core.berechnungen.prognose_spanne import (
    SPANNE_MAX_TAGE,
    SpanneFaktoren,
    band_je_stunde,
    spanne_faktoren,
    spanne_kwh,
)
from backend.models.tages_energie_profil import TagesZusammenfassung

#: So viele Kandidaten-Tage (neueste zuerst) liest der Sammler je Schritt, bis 90 Tage zählen.
_SCHRITT_TAGE = 120

#: Gründe ohne Lage-Satz (Feld ``grund``).
GRUND_KEIN_MORGEN_STAND = "kein_morgen_stand"
GRUND_OHNE_PV_STUNDEN = "ohne_pv_stunden"
GRUND_KEINE_MESSGRENZE = "keine_messgrenze"
GRUND_SOLL_ZU_KLEIN = "soll_zu_klein"

#: (anlage_id, Art ``heute``/``morgen``) → (Tag ISO, Faktoren oder ``None``) — Tagesspeicher (Modulkopf).
_faktoren_cache: dict[tuple[int, str], tuple[str, Optional[SpanneFaktoren]]] = {}


def cache_leeren() -> None:
    """Modulzustand zurücksetzen (Tests, Messläufe; ein Worker öffnet viele Datenbanken)."""
    _faktoren_cache.clear()


async def _vom_tag(anlage_id: int, art: str, heute: date, bilde) -> Optional[SpanneFaktoren]:
    """Die Faktoren der Art für ``heute`` aus dem Tagesspeicher, sonst einmal gebildet (``bilde()``) und gemerkt."""
    tag = heute.isoformat()
    alt = _faktoren_cache.get((anlage_id, art))
    if alt is not None and alt[0] == tag:
        return alt[1]
    f = await bilde()
    _faktoren_cache[(anlage_id, art)] = (tag, f)
    return f


async def eedc_faktoren_heute(db, anlage_id: int, heute: date) -> Optional[SpanneFaktoren]:
    """``u``/``o`` der eedc-Spanne für ``heute`` aus den Vortagswerten der Tage vor ``heute`` (Modulkopf) — ``None`` unter
    60 Tagen. Einmal je Anlage und Tag gebildet (Tagesspeicher)."""
    return await _vom_tag(anlage_id, "heute", heute, lambda: _bilde_faktoren_heute(db, anlage_id, heute))


async def _bilde_faktoren_heute(db, anlage_id: int, heute: date) -> Optional[SpanneFaktoren]:
    from backend.services.energie_profil.pv_ist_heute import pv_ist_gemessen_je_tag
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
    from backend.services.prognose_genauigkeit_service import profil_tageswert_kwh

    zeilen = (await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum < heute,
        TagesZusammenfassung.pv_prognose_stundenprofil.isnot(None),
    ).order_by(TagesZusammenfassung.datum.desc()))).scalars().all()
    kandidaten = [(z, v) for z in zeilen if (v := profil_tageswert_kwh(z.pv_prognose_stundenprofil)) is not None]
    if not kandidaten:
        return None
    ohne = await tage_ohne_tagesvergleich(db, anlage_id, "pv", von=kandidaten[-1][0].datum, bis=heute)
    kandidaten = [(z, v) for z, v in kandidaten if z.datum not in ohne]
    paare: list[tuple[float, float]] = []          # neueste zuerst
    for i in range(0, len(kandidaten), _SCHRITT_TAGE):
        stueck = kandidaten[i:i + _SCHRITT_TAGE]
        ist = await pv_ist_gemessen_je_tag(db, anlage_id, [z for z, _ in stueck])
        paare += [(ist[z.datum], v) for z, v in stueck if ist.get(z.datum) is not None]
        if len(paare) >= SPANNE_MAX_TAGE:
            break
    return spanne_faktoren(list(reversed(paare)))


async def eedc_faktoren_morgen(db, anlage_id: int, heute: date) -> Optional[SpanneFaktoren]:
    """``u``/``o`` der eedc-Spanne für morgen: ``Ist ÷ letzter Stand des Vortags`` (Mitschrift, Quelle ``eedc``) über die
    Tage vor ``heute`` — ``None`` unter 60 Tagen (Modulkopf). Einmal je Anlage und Tag gebildet (Tagesspeicher)."""
    return await _vom_tag(anlage_id, "morgen", heute, lambda: _bilde_faktoren_morgen(db, anlage_id, heute))


async def _bilde_faktoren_morgen(db, anlage_id: int, heute: date) -> Optional[SpanneFaktoren]:
    from backend.models.prognose_stand import PrognoseStand
    from backend.services.energie_profil.pv_ist_heute import pv_ist_gemessen_je_tag
    from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
    from backend.services.prognose_staende import stand_vortag

    erster = (await db.execute(select(PrognoseStand.zieltag).where(
        PrognoseStand.anlage_id == anlage_id, PrognoseStand.quelle == "eedc", PrognoseStand.zieltag < heute,
    ).order_by(PrognoseStand.zieltag).limit(1))).scalar_one_or_none()
    if erster is None:
        return None
    zeilen = (await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum >= erster,
        TagesZusammenfassung.datum < heute,
    ).order_by(TagesZusammenfassung.datum.desc()))).scalars().all()
    if not zeilen:
        return None
    ohne = await tage_ohne_tagesvergleich(db, anlage_id, "pv", von=erster, bis=heute)
    ist = await pv_ist_gemessen_je_tag(db, anlage_id, zeilen)
    paare: list[tuple[float, float]] = []
    for z in zeilen:
        if z.datum in ohne or ist.get(z.datum) is None:
            continue
        stand = await stand_vortag(db, anlage_id, "eedc", z.datum)
        if stand is not None:
            paare.append((ist[z.datum], stand.kwh))
            if len(paare) >= SPANNE_MAX_TAGE:
                break
    return spanne_faktoren(list(reversed(paare)))


def _grenzen_der_kappung(kanon_tag: Any) -> Optional[list[Optional[float]]]:
    """Gesetzt 2: je Slot die Grenze, an der das Profil gekappt ist — der gekappte Roh-Slot, wo die Abregelung über 0
    liegt; sonst ``None``. Ohne Kappung an der Anlage ``None``."""
    abregelung = getattr(kanon_tag, "abregelung_om_stundenprofil_kwh", None)
    roh = getattr(kanon_tag, "om_stundenprofil_kwh", None)
    if not abregelung or not roh:
        return None
    return [(roh[h] if h < len(roh) and a is not None and a > 0 else None) for h, a in enumerate(abregelung)]


async def eedc_spanne_heute(db, anlage_id: int, heute: date, kanon_heute: Any) -> Optional[dict]:
    """Die eedc-Spanne für heute mit Band je Stunde — ``None`` ohne Modell-Tageswert oder unter 60 Tagen."""
    v_t = getattr(kanon_heute, "eedc_kwh", None)
    if v_t is None:
        return None
    f = await eedc_faktoren_heute(db, anlage_id, heute)
    spanne = spanne_kwh(v_t, f)
    if spanne is None:
        return None
    out = {"quelle": "eedc", "unten_kwh": spanne[0], "oben_kwh": spanne[1], "tage": f.tage,
           "stunden_unten_kwh": None, "stunden_oben_kwh": None}
    profil = getattr(kanon_heute, "profil", None)
    if profil is not None:
        out["stunden_unten_kwh"], out["stunden_oben_kwh"] = band_je_stunde(
            profil.stundenprofil_export_kwh, f, _grenzen_der_kappung(kanon_heute))
    return out


async def eedc_spanne_morgen(db, anlage_id: int, heute: date, kanon_morgen: Any) -> Optional[dict]:
    """Die eedc-Spanne für morgen — ``None`` ohne Tageswert für morgen oder unter 60 Tagen Mitschrift."""
    v = getattr(kanon_morgen, "eedc_kwh", None)
    if v is None:
        return None
    f = await eedc_faktoren_morgen(db, anlage_id, heute)
    spanne = spanne_kwh(v, f)
    if spanne is None:
        return None
    return {"quelle": "eedc", "unten_kwh": spanne[0], "oben_kwh": spanne[1], "tage": f.tage,
            "stunden_unten_kwh": None, "stunden_oben_kwh": None}


def spanne_der_quelle(quelle: str, p10: Optional[float], p90: Optional[float]) -> Optional[dict]:
    """Die Spanne einer fremden Quelle, wie sie sie liefert (``p10``/``p90``, kWh) — ``None`` ohne ``p90 > 0`` oder mit
    unten über oben."""
    if p10 is None or p90 is None or p90 <= 0 or p10 > p90:
        return None
    return {"quelle": quelle, "unten_kwh": round(float(p10), 1), "oben_kwh": round(float(p90), 1), "tage": None,
            "stunden_unten_kwh": None, "stunden_oben_kwh": None}


async def lage_heute(db, anlage_id: int, quelle: str, heute: date, ist_kwh: Optional[float],
                     bis_slot: Optional[int]) -> dict:
    """Der Lage-Satz von heute (Modulkopf) mit Soll, Ist, Messgrenze und Morgen-Stand — ``satz`` ``None`` mit ``grund``."""
    from backend.core.berechnungen.prognose_nachfuehrung import lage_satz, soll_bisher_kwh
    from backend.services.energie_profil.pv_ist_heute import pv_ist_heute
    from backend.services.prognose_staende import stand_morgen

    stand = await stand_morgen(db, anlage_id, quelle, heute)
    out = {"quelle": quelle, "satz": None, "grund": None, "ist_kwh": ist_kwh, "soll_kwh": None, "bis_slot": bis_slot,
           "morgen_stand_kwh": stand.kwh if stand is not None else None,
           "morgen_stand_stunde": stand.stunde if stand is not None else None}
    if stand is None or not stand.stundenprofil:
        out["grund"] = GRUND_KEIN_MORGEN_STAND
    elif (await pv_ist_heute(db, anlage_id, heute)).summe_kwh is not None:
        out["grund"] = GRUND_OHNE_PV_STUNDEN
    elif bis_slot is None or ist_kwh is None:
        out["grund"] = GRUND_KEINE_MESSGRENZE
    else:
        soll = soll_bisher_kwh(stand.stundenprofil, bis_slot)
        out["soll_kwh"] = round(soll, 1) if soll is not None else None
        out["satz"] = lage_satz(ist_kwh, soll, stand.kwh)
        out["grund"] = None if out["satz"] is not None else GRUND_SOLL_ZU_KLEIN
    return out
