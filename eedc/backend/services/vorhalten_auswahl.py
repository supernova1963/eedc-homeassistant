"""
Was die Sichten beim ersten Öffnen fragen — die Schlüssel, die der Füll-Lauf dafür bereithält (N-834 Nachtrag, 4.12.2026).

**Anlass (Lab rc60 und Nachbau D1, 4.12.2026).** Nach einem Neustart rechnete der erste Besuch je Anlage einige Abrufe frisch,
obwohl der Start-Lauf fertig war: *Cockpit → Tag* (der neueste Tag mit Daten — die Start-Liste hielt «gestern» bereit),
*Auswertungen → ROI* mit den Preis-Parametern des aktuellen Tarifs, an der Demo-Anlage *Cockpit → Monat* (ein Monat mit
offenem Abschluss) und der Überblick der Komponenten (`tag-detail` von heute). Diese Sichten **wählen** den Schlüssel aus ihren
ersten Antworten; eine feste Liste kennt ihn nicht.

**Eine Quelle.** Der Füll-Lauf liest dieselben Antworten, aus denen die Sichten wählen (die vorgehaltenen Listen aus der Ablage,
`verfuegbare-monate` und `strompreise/aktuell` über dieselben Routen), und leitet daraus mit denselben Regeln die Schlüssel ab:

* **Tag** (`v4/CockpitTagV4.tsx`, Leiste): der neueste Tag in `tage-werte` über das gemeinsame Fenster [gestern − 90, heute]
  ohne dessen ersten Tag; ohne Tag «gestern». Liegt er vor gestern, fragt die Sicht ihr eigenes 90-Tage-Fenster.
* **Monat** (`v4/CockpitMonatV4.tsx::waehleDefaultMonat`): einer von zwei Kandidaten — der neueste Monat mit Monatsdaten
  (sonst der neueste aus `verfuegbare-monate`) oder der neueste Monat der vollen Liste bis heute. Welcher, entscheidet die
  Sicht an den offenen Abschlüssen; der Füll-Lauf hält beide bereit, statt die Abschluss-Regel ein zweites Mal zu bauen.
* **Jahr** (`v4/CockpitJahrV4.tsx`): das neueste Jahr der vollen Liste.
* **ROI** (`v4/AuswertungenRoiV4.tsx` → `api/investitionen.ts::getROIDashboard`): Arbeitspreis und Einspeisevergütung des
  aktuellen Tarifs als `strompreis_cent`/`einspeiseverguetung_cent`, so geschrieben wie JavaScript eine Zahl schreibt, nur
  wenn sie nicht 0 sind.

Die Fälle stehen als Vertrag in `frontend/src/test/sichtAuswahlFaelle.json`: das Frontend prüft, dass seine Sichten dort genau
die erwarteten Schlüssel wählen, das Backend, dass der Füll-Lauf sie bereithält (`tests/test_vorhalten.py`). Ändert eine Sicht
ihre Wahl, wird der Frontend-Test rot; ändert jemand die Fälle, der Backend-Test, bis diese Datei folgt.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any, Awaitable, Callable, Optional

#: Tage des gemeinsamen Fensters von Leiste und Tag (`CockpitTagV4.tsx::FENSTER_TAGE`).
FENSTER_TAGE = 90


def js_zahl(x: float) -> str:
    """Eine Zahl so geschrieben, wie JavaScript sie in eine Adresse schreibt (`(30).toString()` = «30», `29.49` = «29.49»)."""
    f = float(x)
    return str(int(f)) if f.is_integer() else repr(f)


def fenster_url(a: int, heute: date) -> str:
    """Das gemeinsame Fenster der Tag-Leiste — Quelle der Tag-Wahl."""
    gestern = heute - timedelta(days=1)
    return f"/api/energie-profil/{a}/tage-werte?von={(gestern - timedelta(days=FENSTER_TAGE)).isoformat()}&bis={heute.isoformat()}"


def liste_streng_url(a: int) -> str:
    return f"/api/monatsdaten/aggregiert/{a}"


def liste_voll_url(a: int) -> str:
    return f"/api/monatsdaten/aggregiert/{a}?inkl_ohne_zaehlerzeile=true&inkl_nur_tageswerte=true"


def _monate(liste: Any) -> list[tuple[int, int]]:
    if not isinstance(liste, list):
        return []
    out = []
    for m in liste:
        if isinstance(m, dict) and isinstance(m.get("jahr"), int) and isinstance(m.get("monat"), int):
            out.append((m["jahr"], m["monat"]))
    return out


def neuester_tag(fenster: Any, heute: date) -> Optional[date]:
    """Der neueste Tag der Leiste (``None``: die Antwort fehlt); ohne Tag im Fenster «gestern» wie die Sicht."""
    if not isinstance(fenster, list):
        return None
    gestern = heute - timedelta(days=1)
    von = (gestern - timedelta(days=FENSTER_TAGE)).isoformat()
    tage = [r["datum"] for r in fenster if isinstance(r, dict) and isinstance(r.get("datum"), str) and r["datum"] != von]
    return date.fromisoformat(max(tage)[:10]) if tage else gestern


def monats_kandidaten(streng: Any, verfuegbar: Any, voll: Any, heute: date) -> list[tuple[int, int]]:
    """Die beiden Monate, zwischen denen `waehleDefaultMonat` wählt (ohne Doppel, neuester zuerst)."""
    kand = []
    s = sorted(_monate(streng), reverse=True) or sorted(_monate(verfuegbar), reverse=True)
    if s:
        kand.append(s[0])
    bis_heute = sorted((m for m in _monate(voll) if m <= (heute.year, heute.month)), reverse=True)
    if bis_heute and bis_heute[0] not in kand:
        kand.append(bis_heute[0])
    return kand


def neuestes_jahr(voll: Any) -> Optional[int]:
    jahre = [j for j, _ in _monate(voll)]
    return max(jahre) if jahre else None


def roi_url(a: int, strompreis: Any) -> Optional[str]:
    """Der ROI-Abruf mit den Preisen des aktuellen Tarifs, wie ihn die Sicht stellt (``None`` ohne Tarif)."""
    if not isinstance(strompreis, dict):
        return None
    teile = []
    for feld, name in (("netzbezug_arbeitspreis_cent_kwh", "strompreis_cent"),
                       ("einspeiseverguetung_cent_kwh", "einspeiseverguetung_cent")):
        wert = strompreis.get(feld)
        if isinstance(wert, (int, float)) and wert:
            teile.append(f"{name}={js_zahl(wert)}")
    return f"/api/investitionen/roi/{a}?{'&'.join(teile)}" if teile else None


def abgeleitete_urls(a: int, heute: date, *, tag_urls: Callable[[int, date], list[str]],
                     monat_urls: Callable[[int, int, int], list[str]], jahr_urls: Callable[[int, int], list[str]],
                     fenster: Any = None, streng: Any = None, verfuegbar: Any = None, voll: Any = None,
                     strompreis: Any = None) -> list[str]:
    """Die Schlüssel, die die Sichten aus diesen Antworten wählen (Reihenfolge: Tag, ROI, Monat, Jahr). Fehlt eine
    Antwort (``None``), entfällt, was an ihr hängt."""
    out: list[str] = []
    tag = neuester_tag(fenster, heute)
    if tag is not None:
        out += tag_urls(a, tag)
        if tag < heute - timedelta(days=1):         # die Sicht fragt dann ihr eigenes Fenster (`tagesFenster`)
            out.append(f"/api/energie-profil/{a}/tage-werte?von={(tag - timedelta(days=FENSTER_TAGE)).isoformat()}"
                       f"&bis={tag.isoformat()}")
    roi = roi_url(a, strompreis)
    if roi:
        out.append(roi)
    for j, m in monats_kandidaten(streng, verfuegbar, voll, heute):
        out += monat_urls(a, j, m)
    jahr = neuestes_jahr(voll)
    if jahr is not None:
        out += jahr_urls(a, jahr)
    return out


async def eingaben(a: int, heute: date, lies: Callable[[str], Awaitable[Optional[bytes]]]) -> dict:
    """Die Antworten, aus denen die Sichten wählen — ``lies(url)`` liefert den Körper (vorgehalten aus der Ablage, sonst über
    die Route) oder ``None``."""
    def _json(b: Optional[bytes]) -> Any:
        try:
            return json.loads(b) if b else None
        except ValueError:
            return None

    streng = _json(await lies(liste_streng_url(a)))
    verfuegbar = None if _monate(streng) else _json(await lies(f"/api/energie-profil/{a}/verfuegbare-monate"))
    return {"fenster": _json(await lies(fenster_url(a, heute))), "streng": streng, "verfuegbar": verfuegbar,
            "voll": _json(await lies(liste_voll_url(a))), "strompreis": _json(await lies(f"/api/strompreise/aktuell/{a}"))}
