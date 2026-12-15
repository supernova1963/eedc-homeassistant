"""Daten-Checker — «Heim: PV»/«Heim: Netz» am privaten E-Auto trägt noch eine Zuordnung (``eauto_heim_pv_netz_zuordnung``).

**E-14 (Entscheid Gernot 13./14./15.12.2026, Fachregeln «E-Mobilität»):** «Heim: PV» und «Heim: Netz» am privaten E-Auto sind
keine Eingabefelder mehr — kein Sensor, kein MQTT-Topic, nicht im Monatsabschluss, nicht in der CSV-Vorlage. Ein E-Auto weiß
nicht, ob PV- oder Netzstrom geladen wurde (E-1); den PV-Teil der Heimladung führt die Wallbox («Ladung PV»). Eine bestehende
Zuordnung wird **nicht automatisch entfernt** und zählt weiter, auf allen Wegen wie bisher (Gernot 14.12.2026: «Heim-Felder:
über Daten-Checker»; Halt-Entscheid des Masters 15.12.2026, Option A). Dieser Befund nennt sie mit dem Weg: in der
Datenquellen-Zuordnung «Keine» wählen und den PV-Wert der Ladeseite an der Wallbox («Ladung PV») zuordnen — ohne Wallbox
die Ladeseite als Wallbox anlegen.

**Was als Zuordnung zählt:** ``emob_heim_felder_angebot.heim_pv_netz_zugeordnet`` — dieselbe Regel wie Zuordnungs-Fläche und
Monatsabschluss-Formular, damit der Sprung das Feld immer findet. Nur Autos in Betrieb (die Fläche zeigt nur diese); ein
Dienstwagen behält die Felder (E-6) und wird hier nicht gemeldet (E-8).
"""

from __future__ import annotations

from datetime import date

from backend.core.field_definitions import EAUTO_PV_NETZ_FELDER, pv_netz_ohne_eingabe
from backend.core.investition_parameter import ist_dienstlich
from backend.models.anlage import Anlage

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_datenquelle

#: Beschriftung der beiden Felder in der Meldung (dieselbe wie die Registry).
_LABEL = {"ladung_pv_kwh": "«Heim: PV»", "ladung_netz_kwh": "«Heim: Netz»"}


class EmobHeimZuordnungChecks:
    async def _check_eauto_heim_pv_netz_zuordnung(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.services.emob_heim_felder_angebot import lade_heim_pv_netz_zuordnungen

        heute = date.today()
        alle = list(anlage.investitionen)
        autos = [i for i in alle
                 if pv_netz_ohne_eingabe(i.typ, i.parameter, EAUTO_PV_NETZ_FELDER[0], alle) and i.ist_aktiv_an(heute)]
        if not autos:
            return []
        zuordnungen = await lade_heim_pv_netz_zuordnungen(self.db, anlage, alle)
        hat_wallbox = any(i.typ == "wallbox" and not ist_dienstlich(i) and i.ist_aktiv_an(heute) for i in alle)
        return [
            _meldung(inv, [f for f in EAUTO_PV_NETZ_FELDER if (inv.id, f) in zuordnungen], hat_wallbox)
            for inv in sorted(autos, key=lambda i: i.id)
            if any((inv.id, f) in zuordnungen for f in EAUTO_PV_NETZ_FELDER)
        ]


def _meldung(inv, felder: list[str], hat_wallbox: bool) -> CheckErgebnis:
    namen = " und ".join(_LABEL[f] for f in felder)
    weg = (
        "Ordne danach den PV-Wert der Ladeseite (Wallbox oder evcc) an der Wallbox «Ladung PV» zu."
        if hat_wallbox else
        "Die Anlage hat keine private Wallbox: lege die Ladeseite zuerst als Komponente «Wallbox» an und ordne dort "
        "«Ladung gesamt» und «Ladung PV» zu (Schritte im Lösungsweg)."
    )
    return CheckErgebnis(
        kategorie=CheckKategorie.EMOB_POOL_PFLEGE.value, schwere=CheckSeverity.WARNING.value,
        code="eauto_heim_pv_netz_zuordnung",
        ziel=ziel_datenquelle(geraet=inv.id, feld="ladung_pv_kwh" if "ladung_pv_kwh" in felder else "ladung_netz_kwh"),
        meldung=f"E-Auto „{inv.bezeichnung}“: Zuordnung an {namen} lösen",
        details=(
            f"Am E-Auto „{inv.bezeichnung}“ hängt noch eine Zuordnung an {namen}. Woher der Strom kam, weiß nur die "
            "Ladeseite — den PV-Teil der Heimladung führt die Wallbox. Neue Zuordnungen an diesen Feldern bietet eedc "
            "nicht mehr an; diese zählt weiter, bis du sie in der Datenquellen-Zuordnung auf «Keine» stellst. "
            f"{weg} Gespeicherte Monatswerte bleiben."
        ),
        investition_id=inv.id,
    )
