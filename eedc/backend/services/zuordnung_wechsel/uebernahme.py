"""«Ein Sensor je Feld», Nachtrag N6 (Punkt P1; Abnahme an der Produktiv-Kopie 27.11.2026, Funde F1/F2) — **die Spur einer
Übernahme**, auch ohne Werte davor.

Der Einzug (``einzug.nachlauf``) übernimmt die Werte des zugeordneten Sensors ab T1. Hat eedc für das Feld Werte vor T1, legt er
die Zeile «Quelle gewechselt» an (Art davor ``eingefroren``) — sie trägt die behaltenen Werte, und der Daten-Checker liest sie
(«Quelle gewechselt», ``monatswert_ueberholt``). **Ohne Werte davor** entsteht keine Zeile (Entscheid H4: der Sensor gilt für alle
Zeit; eine Zeile wäre dort eine Behauptung «behaltene Werte», die jeder Leser der Zeile so verstünde). Gemessen an der
Produktiv-Kopie: Wallbox-Ladung ab 31.10.2024 übernommen, 304 Tage neu gebildet — der Daten-Checker schwieg, obwohl Protokoll und
«Was ist neu» ihn ankündigen, und nannte keinen gespeicherten Monatswert, der danach abweicht.

**Die Spur** ist deshalb keine Zeile, sondern ein Eintrag ``uebernahme`` in der Marke des Kanals (``KanalNachfuellung.ergebnis``),
geschrieben in derselben Transaktion wie der Einzug, mit oder ohne Werte davor: T1, der Sensor, wann eedc übernommen hat, wie viele
Tage neu gebildet wurden und ob es Werte davor gab. Kein Leser einer Zeile «Quelle gewechselt» sieht sie. Der Daten-Checker liest
sie nur für Felder **ohne** gültige Zeile (``behalten.py``, ``monatswert.py``). Ein Einzug, der vor diesem Nachtrag lief (Lab mit
einem älteren Stand), hat keinen Eintrag — solange sein Lauf-Zustand steht (``korrektur_lauf.AUFBEWAHREN``), liest
``uebernahmen`` die Spur aus ihm. **Nachtrag N7:** die erste Zuordnung eines Sensors an ein Feld ohne eigene Werte
(``erste_zuordnung.py``) hinterlässt dieselbe Spur — in der Marke, wenn der Kanal sie beim Lauf schon trägt, und im Zustand ihres
Laufs (``umgelegte_tage``, ``fuellen["erste"]``), solange er aufbewahrt ist.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

#: Schlüssel der Spur in ``KanalNachfuellung.ergebnis``.
SCHLUESSEL = "uebernahme"


def spur(t1: int, eid: str, jetzt: datetime, tage: int, werte_davor: bool) -> dict:
    """Der Eintrag ``uebernahme`` der Marke (``einzug._schreibe``)."""
    return {SCHLUESSEL: {"t1": int(t1), "sensor": eid, "eingetragen": jetzt.isoformat(timespec="minutes"), "tage": int(tage),
                         "werte_davor": bool(werte_davor)}}


@dataclass(frozen=True)
class Uebernahme:
    """Eine Übernahme ohne Werte davor: das Feld, T1, der Sensor, wann eedc übernommen hat, die Zahl der neu gebildeten Tage."""

    sensor_key: str
    t1: datetime
    eid: str
    eingetragen: datetime
    tage: int

    def als_wechsel(self):
        """Für ``monatswert.beruehrte_monate`` wie eine Zeile des Einzugs (Anlass «Übernahme», ab T1 bis zum Monat der
        Übernahme) — nur dort, nicht gespeichert."""
        from types import SimpleNamespace

        from backend.models.zuordnung_wechsel import GRUND_FORTSETZUNG
        from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN, ART_HA

        return SimpleNamespace(aufgehoben_durch=None, grund=GRUND_FORTSETZUNG, erklaert_ts=self.eingetragen,
                               ab_ts=self.t1 + timedelta(hours=1), eingetragen_ts=self.eingetragen,
                               vorher={"art": ART_EINGEFROREN}, nachher={"art": ART_HA, "entity_id": self.eid})


def _aus(key: str, u: dict) -> Optional[Uebernahme]:
    try:
        return Uebernahme(key, datetime.fromtimestamp(int(u["t1"])), str(u["sensor"]),
                          datetime.fromisoformat(str(u["eingetragen"])), int(u.get("tage") or 0))
    except (KeyError, TypeError, ValueError):
        return None


async def uebernahmen(db: AsyncSession, anlage_id: int) -> dict[str, Uebernahme]:
    """Je Feld der Anlage die Übernahme **ohne Werte davor** (Kanal-Schlüssel → ``Uebernahme``): aus der Spur der Marke, sonst
    aus einem fertigen Einzugs-Lauf ohne Zeile (Lauf-Zustand, solange er aufbewahrt ist)."""
    from backend.models.kanal import Kanal, KanalNachfuellung
    from backend.models.settings import Settings
    from backend.services.zuordnung_wechsel.korrektur_lauf import FERTIG, PRAEFIX

    out: dict[str, Uebernahme] = {}
    for key, ergebnis in (await db.execute(select(Kanal.key, KanalNachfuellung.ergebnis).join(
            KanalNachfuellung, KanalNachfuellung.kanal_id == Kanal.id).where(Kanal.anlage_id == anlage_id))).all():
        u = (ergebnis or {}).get(SCHLUESSEL) if isinstance(ergebnis, dict) else None
        if isinstance(u, dict) and not u.get("werte_davor"):
            x = _aus(key, u)
            if x is not None:
                out[key] = x
    from backend.services.zuordnung_wechsel.erste_zuordnung import spuren_aus_lauf

    for row in (await db.execute(select(Settings).where(Settings.key.like(PRAEFIX + "%")))).scalars().all():
        z = row.value if isinstance(row.value, dict) else {}
        f = z.get("fuellen") if isinstance(z.get("fuellen"), dict) else {}
        if z.get("anlage_id") == anlage_id and z.get("status") == FERTIG and f.get("art") == "umgelegte_tage":
            # Nachtrag N7: die erste Zuordnung (``erste_zuordnung.py``) — ihre Spur steht im Lauf, auch wenn der Kanal des
            # Felds beim Lauf noch keine Marke hatte.
            for s in spuren_aus_lauf(z):
                x = None if s["key"] in out else _aus(s["key"], s)
                if x is not None:
                    out[x.sensor_key] = x
            continue
        if (z.get("anlage_id") != anlage_id or z.get("status") != FERTIG or f.get("art") != "einzug"
                or f.get("einzug") != "fertig" or f.get("zeile") is not None or f.get("t1") is None
                or z.get("sensor_key") in out):
            continue
        x = _aus(z["sensor_key"], {"t1": f["t1"], "sensor": f.get("sensor") or "", "eingetragen": z.get("ende") or z.get("beginn"),
                                   "tage": len(z.get("tage") or [])})
        if x is not None:
            out[x.sensor_key] = x
    return out


__all__ = ["SCHLUESSEL", "Uebernahme", "spur", "uebernahmen"]
