"""Monatskarte — die Farben (Bauplan «Monatstext und Monatskarte» 6.12.2026, Abschnitt 5).

**Der einzige Ort mit Hex-Farben im Backend-Teil der Monatskarte.** ``karte.py`` liest nur die Schlüssel.

``ROLLEN_FARBEN``: die Farbpunkte der Kacheln = die Diagramm-Rollen aus ``frontend/src/lib/colors.ts`` (Regel 0a — eine
Datenrolle, eine Farbe), in hell und dunkel gleich (M2). Schlüssel = ``Kennzahl.rolle`` (``inhalt.py``); je Eintrag die Rolle
in ``colors.ts`` und ihr Hex. Der Spiegel-Prüfer (``frontend/scripts/check-spiegel-backend.mjs``, Spiegel 3) liest diesen
Block per Regex und vergleicht jeden Hex mit ``colors.ts`` — deshalb ein Literal je Eintrag, eine Zeile je Eintrag.

``THEMEN``: die neutralen Töne der Karte (keine Datenrollen, leben nur hier; Mockup Version 6).
"""

from __future__ import annotations

ROLLEN_FARBEN: dict[str, tuple[str, str]] = {
    "pv": ("COLORS.solar", "#f59e0b"),
    "direktverbrauch": ("CHART_COLORS.direktverbrauch", "#f97316"),
    "eigenverbrauch": ("COLORS.consumption", "#8b5cf6"),
    "autarkie": ("CHART_COLORS.autarkie", "#3b82f6"),
    "ertrag_je_kwp": ("CHART_COLORS.spezErtrag", "#eab308"),
    "einspeisung": ("COLORS.feedin", "#10b981"),
    "netzbezug": ("COLORS.grid", "#b91c1c"),
}

#: Hintergrund, Schrift, Nebenschrift, Kachel, Linie — je Thema.
THEMEN: dict[str, dict[str, str]] = {
    "hell": {"bg": "#f8fafc", "fg": "#0f172a", "muted": "#475569", "tile": "#ffffff", "linie": "#e2e8f0"},
    "dunkel": {"bg": "#0f172a", "fg": "#f8fafc", "muted": "#cbd5e1", "tile": "#1e293b", "linie": "#334155"},
}
