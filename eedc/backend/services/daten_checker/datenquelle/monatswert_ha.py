"""Daten-Checker — «Monatsabschluss weicht vom Monatswert in Home Assistant ab» (``md_weicht_von_ha_ab``; N-881 Teil 3,
Entscheid Gernot 18.12.2026, Stufe Hinweis).

**Warum es das gibt.** Ein gespeicherter Monatsabschluss (von Hand, «Aus HA laden», Statistik-Import) geht vor: Cockpit → Monat
und → Jahr zeigen ihn, auch wenn Home Assistant für den Monat heute einen anderen Wert führt (Gernot 18.12.2026: «Ausnahme:
Benutzer hat im Monatsabschluss übersteuert, dann sollte Monat und Jahr den Benutzerwert anzeigen … Der Daten-Checker auf die
Abweichung zwischen HA Monatswert und erfaßten Monatsabschlusswert hinweisen.»). Den Vergleich gab es nur für Tage
(``drift_*``), nach einem Quellenwechsel (``monatswert_ueberholt``) und in der Vorschau des Statistik-Imports («Konflikt»).

**Regel.** Geprüft wird jeder abgeschlossene Monat (Monatsdaten-Zeile, vor dem laufenden) mit gespeichertem Wert an einem
Zählerfeld mit zugeordnetem Sensor — Einspeisung, Netzbezug, PV-Gesamtzähler und jedes Gerätefeld mit
``ist_zaehler_differenz_feld`` —, für den Home Assistant im Monat gemessen hat (mindestens ein Intervall). Gespeicherter Wert
und HA-Wert kommen aus dem Leser der Vorschau (``api/routes/ha_statistics.monatswerte_gegen_ha``: dieselben Monatswerte,
dieselbe Regel «erfasst» für Einspeisung und Netzbezug, der PV-Gesamtzähler gegen die lokale Summe mit N-611/N-658). Die
Schwelle steht im Layer (``core/berechnungen/monatswert_vergleich.monatswert_weicht_von_ha_ab``). Ohne HA-Wert: kein Befund.

**Gestalt wie ``drift_komponente``:** eine Zeile je Feld bzw. Gerät, mit der Zahl der Monate und dem Monat der größten
Abweichung (beide Zahlen); Sprung «Monat öffnen» in diesen Monat — keine Aktion, die den gespeicherten Wert ersetzt.

**Kein Monat in zwei Befunden:** nennt ``monatswert_ueberholt`` oder ``md_anlagenwert_ueber_geraeten`` den Monat, schweigt
dieser Befund dort (``genannte_monate``).
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from sqlalchemy import select

from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import CheckErgebnis, CheckKategorie, CheckSeverity

logger = logging.getLogger(__name__)

CODE = "md_weicht_von_ha_ab"
#: Die Codes, deren Monate dieser Befund auslässt (Auftrag N-881 Teil 3: kein Monat in zwei Befunden).
VORRANG_CODES = ("monatswert_ueberholt", "md_anlagenwert_ueber_geraeten")
#: Sprung an das Feld des Monatsformulars je Basis-Zähler.
_BASIS_SPALTE = {"einspeisung": "einspeisung_kwh", "netzbezug": "netzbezug_kwh", "pv_gesamt": "pv_erzeugung_kwh"}


def genannte_monate(ergebnisse: list[CheckErgebnis]) -> set[tuple[int, int]]:
    """Die Monate, die ein Befund der ``VORRANG_CODES`` nennt (aus seinem Sprung-Ziel ``erfassen=JJJJ-MM``)."""
    out: set[tuple[int, int]] = set()
    for e in ergebnisse:
        erfassen = (e.ziel.params.get("erfassen") if e.ziel is not None else None) if e.code in VORRANG_CODES else None
        if erfassen:
            jahr, _, monat = str(erfassen).partition("-")
            if jahr.isdigit() and monat.isdigit():
                out.add((int(jahr), int(monat)))
    return out


def _betrag(paar) -> float:
    """Betrag der Abweichung eines Paars (Formel im Layer, ``abweichung_kwh``)."""
    from backend.core.berechnungen.monatswert_vergleich import abweichung_kwh

    return abs(abweichung_kwh(paar.gespeichert, paar.ha))


def _einheit(invs: dict, key: str) -> str:
    from backend.core.field_definitions.karten import einheit_fuer

    teile = key.split(":")
    return einheit_fuer(teile[2], invs.get(teile[1])) if teile[0] == "inv" else "kWh"


class MonatswertHaChecks:
    """Prüfung: gespeicherter Monatsabschluss gegen den Monatswert, den Home Assistant heute führt."""

    async def _check_md_weicht_von_ha_ab(self, anlage: Anlage, ausgenommen: Optional[set] = None,
                                         heute: Optional[date] = None) -> list[CheckErgebnis]:
        from backend.api.routes.ha_statistics import monatswerte_gegen_ha
        from backend.core.berechnungen.monatswert_vergleich import monatswert_weicht_von_ha_ab
        from backend.core.field_definitions.karten import einheit_klasse
        from backend.models.investition import Investition

        try:
            paare = await monatswerte_gegen_ha(self.db, anlage)
        except Exception as e:  # noqa: BLE001 — ohne Antwort aus Home Assistant keine Aussage
            logger.debug("md_weicht_von_ha_ab: HA-Monatswerte nicht lesbar: %s", e)
            return []
        if not paare:
            return []
        heute = heute or date.today()
        ausgenommen = ausgenommen or set()
        invs = {str(i.id): i for i in (await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()}
        je_key: dict[str, list] = {}
        for p in paare:
            m = (p.jahr, p.monat)
            if m >= (heute.year, heute.month) or m in ausgenommen:
                continue
            if monatswert_weicht_von_ha_ab(p.gespeichert, p.ha,
                                           energie=einheit_klasse(_einheit(invs, p.schluessel)) == "energie"):
                je_key.setdefault(p.schluessel, []).append(p)
        reihe = sorted(je_key.items(), key=lambda kv: max(_betrag(p) for p in kv[1]), reverse=True)
        return [_befund(invs, key, monate) for key, monate in reihe]


def _befund(invs: dict, key: str, monate: list) -> CheckErgebnis:
    """Die eine Erzeuger-Stelle des Codes (W-1)."""
    from backend.core.berechnungen.monatswert_vergleich import abweichung_kwh
    from backend.core.zahlenformat import fmt_zahl
    from backend.services.daten_checker.datenquelle.geloescht import feld_name
    from backend.services.daten_checker.ziele import ziel_monat

    groesste = max(monate, key=lambda p: (_betrag(p), p.jahr, p.monat))
    teile = key.split(":")
    inv = teile[0] == "inv"
    name, einheit = feld_name(invs, key), _einheit(invs, key)
    mit = f" {einheit}" if einheit else ""
    monat_txt = f"{groesste.monat:02d}/{groesste.jahr}"
    return CheckErgebnis(
        kategorie=CheckKategorie.MONATSDATEN_PLAUSIBILITAET.value,
        schwere=CheckSeverity.INFO,
        meldung=(f"{name}: {len(monate)} Monat(e) weichen von Home Assistant ab (größte Abweichung {monat_txt}: "
                 f"gespeichert {fmt_zahl(groesste.gespeichert, 1)}, Home Assistant {fmt_zahl(groesste.ha, 1)}{mit})"),
        details=(f"Im Monatsabschluss steht für {name} in {len(monate)} Monat(en) ein anderer Wert, als Home Assistant heute "
                 f"für den Monat führt — am stärksten {monat_txt}: gespeichert {fmt_zahl(groesste.gespeichert, 1)}{mit}, "
                 f"Home Assistant {fmt_zahl(groesste.ha, 1)}{mit}. eedc zeigt den gespeicherten Wert. Stimmt er, ist nichts "
                 "zu tun. Sonst den Wert im Monat berichtigen oder mit dem Statistik-Import aus Home Assistant übernehmen: "
                 "in der Vorschau steht der Monat als «Konflikt», ausgewählt und importiert ersetzt er den gespeicherten Wert."),
        investition_id=int(teile[1]) if inv else None,
        code="md_weicht_von_ha_ab",
        # Am Gerät springt das Formular zum Gerät (``geraet`` allein, wie ``monatswert_ueberholt``; W-2).
        ziel=(ziel_monat(groesste.jahr, groesste.monat, geraet=int(teile[1])) if inv
              else ziel_monat(groesste.jahr, groesste.monat, feld=_BASIS_SPALTE[teile[1]])),
        werte={"schluessel": key, "monate": len(monate), "jahr": groesste.jahr, "monat": groesste.monat,
               "gespeichert": round(groesste.gespeichert, 3), "ha": round(groesste.ha, 3),
               "abweichung": round(abweichung_kwh(groesste.gespeichert, groesste.ha), 3), "einheit": einheit},
    )


__all__ = ["CODE", "MonatswertHaChecks", "VORRANG_CODES", "genannte_monate"]
