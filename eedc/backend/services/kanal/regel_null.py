"""«Ein Sensor je Feld», K1 «Keine» (Abschnitt 2i) — **die Regel-Null in der Kanal-Lese-Schicht**.

Ein Feld, das mit «Bisherige Werte bleiben» auf «Keine» gestellt wurde, zählt ab seiner Grenze als 0
(``snapshot/feld_bis_grenze.null_spannen``: Spanne ``[Grenze, nächster Wechsel)``). Im Kanal steht dafür **nichts**: der
Stundenlauf schreibt für das Feld ab der Grenze keine Zeile mehr. Diese Datei gibt den Lesern der Kanal-Schicht
(``kanal/lesen.py``: ``reihe_stapel``, ``zeitraeume_stapel``, ``stunden_stapel``) den Kanal so, wie ein **stehender
Zähler** ihn zeigte: ab der Grenze je Stunde eine gedachte Zeile mit dem letzten gespeicherten Stand vor der Grenze
(Zuwachs 0), bis zum Soll-Ende des Lesers (``lesen.soll_ende``) bzw. bis zur ersten Zeile eines späteren Wechsels. Echte
Zeilen in der Spanne gelten nicht (es gibt sie nur in nachgestellten Lagen). Damit gilt das Feld an jedem Kanal-Tag nach der
Grenze als «gedeckt mit 0» — die Gruppe fällt nicht auf die Tageszeile zurück — und jede Summe und Ableitung (PV-Summe,
Eigenverbrauch, Autarkie, Kosten, abgeleitete Kanäle) rechnet mit dieser 0 wie mit einem gemessenen Zuwachs.

**Zeitraum über die Grenze (Etappe 1 «HA-Parität», Lauf 6, Entscheid Master H-c):** bis zur Grenze ist das Feld ein
zugeordneter Zähler. Ein abgeschlossener Zeitraum, der vor der Grenze beginnt und in die Spanne reicht, hat den Wert bis zur
Grenze, wenn der Kanal dort eine echte Zeile führt; führt er keine, ist er gedeckt ohne Wert («—»), nie 0 allein aus den
gedachten Zeilen (Harte Regel «Zähler und HA-Parität» Nr. 2 b und Nr. 4). Dafür tragen gedachte Stände die Marke
``regel_null`` (``lesen._Stand``), die Regel steht in ``lesen._vor_der_grenze_ohne_zeile``.

Ohne gültige Zeile «Keine» mit «bleiben» (jede Anlage ohne einen solchen Wechsel, der Bestand) ändert sich nichts — kein
Leser sieht eine gedachte Zeile.

Gedachte Zeilen tragen die Familie ``FAMILIE_REGEL_NULL`` (kein Leser wählt nach ihr außer der Wärme-Verteilung, die nur
``summanden`` erkennt).
"""

from __future__ import annotations

from typing import Optional

_STUNDE = 3600

#: Familie der gedachten Zeilen eines stehenden Zählers (nie gespeichert).
FAMILIE_REGEL_NULL = "regel_null"


async def spannen_je_kanal(db, kanaele) -> dict[int, list[tuple[int, Optional[int]]]]:
    """Je Kanal-ID die Spannen der Regel-Null (``feld_bis_grenze.null_spannen`` über die Zeilen der Anlage; ``lade_wechsel``
    liest sie einmal je Sitzung). Kanäle ohne Spanne fehlen."""
    from backend.services.snapshot.feld_bis_grenze import null_spannen
    from backend.services.zuordnung_wechsel.zeitpunkt import lade_wechsel

    out: dict[int, list] = {}
    je_anlage: dict[int, dict] = {}
    for k in kanaele:
        a = getattr(k, "anlage_id", None)
        if a is None:
            continue
        if a not in je_anlage:
            je_anlage[a] = await lade_wechsel(db, a)
        sp = null_spannen(je_anlage[a].get(k.key))
        if sp:
            out[k.id] = sp
    return out


def hilfspunkte(spannen: dict) -> set[int]:
    """Die Zeitpunkte, an denen ``raender`` den Stand vor der Grenze und die erste Zeile nach der Spanne braucht."""
    return {t for sp in spannen.values() for g, e in sp for t in ((g - _STUNDE,) if e is None else (g - _STUNDE, e - _STUNDE))}


def _letzte_gedachte(g: int, e: Optional[int], se: int) -> int:
    """Beginn der letzten gedachten Zeile einer Spanne: vor dem Soll-Ende und vor der ersten Zeile nach der Spanne."""
    ende = se - _STUNDE
    return ende if e is None else min(ende, e - 2 * _STUNDE)


def raender(vor: dict, nach: dict, kanaele, spannen: dict, punkte, se: int, stand) -> None:
    """Die Randstände (``lesen._randstaende``: ``vor`` = letzte Zeile vor ``t``, ``nach`` = erste Zeile ab ``t``) eines Kanals
    mit Spanne so, wie ein stehender Zähler sie zeigte (Modul-Docstring). ``stand`` = ``lesen._Stand``. Ändert die Wörterbücher
    an Ort und Stelle; ohne Stand vor der Grenze (das Feld hatte nie einen Wert) bleibt alles."""
    for k in kanaele:
        for g, e in spannen.get(k.id, ()):
            ga = g - _STUNDE                       # Beginn der ersten gedachten Zeile (ihr Stand ist der um die Grenze)
            w = vor.get((k.id, ga))
            if w is None:
                continue
            letzte = _letzte_gedachte(g, e, se)
            danach = nach.get((k.id, e - _STUNDE)) if e is not None else None

            def gedacht(s: int, ohne_zeile: bool = True):
                return stand(s, w.roh, w.offset, regel_null=ohne_zeile) if ga <= s <= letzte else None
            for t in punkte:
                if e is not None and t > e - _STUNDE:
                    continue
                if t <= ga:
                    n = nach.get((k.id, t))
                    if n is None or n.start_ts >= ga:
                        # Führt der Kanal die Zeile der Stunde vor der Grenze, vertritt der gedachte Stand eine echte Zeile.
                        nach[(k.id, t)] = gedacht(ga, ohne_zeile=n is None or n.start_ts >= g) or danach
                    continue
                sv = min(((t - 1) // _STUNDE) * _STUNDE, letzte)
                vor[(k.id, t)] = gedacht(sv) or w
                nach[(k.id, t)] = gedacht(-(-t // _STUNDE) * _STUNDE) or danach


def stunden_zeilen(z: list, vor_g, g: int, e: Optional[int], von: int, bis: int, se: int) -> tuple[list, Optional[int]]:
    """Die geladenen Zeilen ``(ts, roh, familie, offset)`` eines Kanals (``lesen.stunden_stapel``: ab der letzten Zeile vor
    ``von``) mit der Spanne ``[g, e)``: echte Zeilen der Spanne fallen weg, gedachte kommen dazu (Stand ``vor_g`` = letzte
    Zeile vor der Grenze, ``lesen._Stand``), von ihnen nur die in ``[von, bis)`` und die letzte davor. Returns ``(zeilen,
    erste gedachte ab bis)`` — die zweite Angabe für ``nach_ts``."""
    if vor_g is None:
        return z, None
    ga = g - _STUNDE
    letzte = _letzte_gedachte(g, e, se)
    echt = [x for x in z if not (ga <= x[0] and (e is None or x[0] < e - _STUNDE))]
    gedachte = range(ga, letzte + 1, _STUNDE)
    vorher = [s for s in gedachte if s < von]
    im = [s for s in gedachte if von <= s < bis]
    neu = [(s, vor_g.roh, FAMILIE_REGEL_NULL, vor_g.offset) for s in vorher[-1:] + im]
    alle = sorted(echt + neu, key=lambda x: x[0])
    davor = [x for x in alle if x[0] < von]
    nach_bis = next((s for s in gedachte if s >= bis), None)
    return davor[-1:] + [x for x in alle if x[0] >= von], nach_bis
