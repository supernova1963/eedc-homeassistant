"""Monatstext — ``MonatsInhalt`` als Text (Bauplan 6.12.2026, Abschnitt 2.2).

Blöcke K (Kopf) · Z (Kennzahlen samt Community) · G (Geräte) · E (Monatsergebnis) · H (Hinweis); zwischen zwei nicht
leeren Blöcken genau eine Leerzeile, ein leerer Block entfällt samt Leerzeile, kein Zeilenumbruch am Ende. Kein Link, keine
Hashtags, keine Emojis (Entscheid 17.11.2026).
"""

from __future__ import annotations

from backend.services.monat_teilen.inhalt import MonatsInhalt

#: Die letzte Zeile bei Schalter «Hinweis auf eedc».
HINWEIS_TEXT = "Erstellt mit eedc – Energie Effizienz Data Center"


def kopf_zeile_2(inhalt: MonatsInhalt) -> str:
    """«12,3 kWp · Nordrhein-Westfalen» · nur «12,3 kWp» · nur «Nordrhein-Westfalen» · leer."""
    teile = [f"{inhalt.kwp} kWp" if inhalt.kwp is not None else None, inhalt.region]
    return " · ".join(t for t in teile if t)


def als_text(inhalt: MonatsInhalt) -> str:
    kopf = [f"Monatsbilanz PV-Anlage – {inhalt.monat_titel}"]
    zeile_2 = kopf_zeile_2(inhalt)
    if zeile_2:
        kopf.append(zeile_2)
    zahlen = [f"{k.titel}: {k.wert} {k.einheit}" for k in inhalt.kennzahlen]
    if inhalt.community is not None:
        zahlen.append(inhalt.community)
    geraete = [f"{g.titel}: {' · '.join(g.teile)}" for g in inhalt.geraete]
    euro = [f"Monatsergebnis: {inhalt.euro}"] if inhalt.euro is not None else []
    hinweis = [HINWEIS_TEXT] if inhalt.hinweis else []
    return "\n\n".join("\n".join(block) for block in (kopf, zahlen, geraete, euro, hinweis) if block)
