"""Daten-Checker — die vier Befunde zur Fahrzeugart am E-Auto (Vorhaben «E-Mobilität abschließen», Stufe 2b).

**Fachregeln E-15, E-16, E-19 (Entscheide Gernot 14./15.12.2026):** am E-Auto gibt es die Auswahl «Fahrzeugart»
(Elektroauto · Plug-in-Hybrid · Gastfahrzeug). Vier Lagen sagt der Daten-Checker mit Lösungsweg:

* ``eauto_hybrid_km_bestaetigen`` — ein bestehender Plug-in-Hybrid (Start-Umstellung, ``km_bestaetigt_ab = "offen"``):
  seine Kilometer stammen vom Gesamt-Kilometerstand und zählen nicht, bis der Anwender sie bestätigt (E-19 Satz 4).
* ``eauto_ladung_bei_anderem_auto`` — ein Plug-in-Hybrid ohne erfasste km ist Empfänger des Rests der Wallbox, bekommt
  aber nichts, weil ein anderes Auto Kilometer hat: hat er geladen, steht seine Ladung dort (E-19 Satz 1).
* ``eauto_gast_ohne_zahl`` — ein Gastfahrzeug ohne Zahl an «Heim: gesamt» ist wirkungslos (E-19 Satz 2, E-4c).
* ``eauto_gast_mit_kosten`` — ein Gastfahrzeug mit Kosten (über einen Import; Formular und Schreib-Route lassen es
  nicht zu): die Kosten zählen in der Kapitalrechnung mit, bis sie geleert sind (E-15).

Alle Mengen kommen aus den Monats-Fakten des Laufs bzw. aus den Parametern — dieselben Regeln wie die Rechnung
(``investition_parameter``: ``km_zaehlen_ab``, ``ist_gastfahrzeug``, ``GAST_KOSTENFELDER``).
"""

from __future__ import annotations

from datetime import date

from backend.core.investition_parameter import (
    GAST_KOSTENFELDER, KM_BESTAETIGT_OFFEN, ist_gastfahrzeug, ist_plug_in_hybrid, ist_privates_eauto, km_zaehlen_ab,
)
from backend.models.anlage import Anlage

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_datenquelle, ziel_komponente

#: Ab welcher Rest-Menge eines Monats der Hinweis «Ladung bei einem anderen Auto» zählt (Rundung, 0,1 kWh je Feld).
_REST_MIN_KWH = 0.5


class EmobFahrzeugartChecks:
    async def _check_emob_fahrzeugart(self, anlage: Anlage, heute: "date | None" = None) -> list[CheckErgebnis]:
        """Die vier Befunde zur Fahrzeugart — je Auto eine Zeile."""
        heute = heute or date.today()
        alle = list(anlage.investitionen)
        autos = [i for i in alle if i.typ == "e-auto"]
        if not autos:
            return []
        ergebnisse: list[CheckErgebnis] = []
        for inv in sorted(autos, key=lambda i: i.id):
            if (ist_privates_eauto(inv) and ist_plug_in_hybrid(inv) and inv.ist_aktiv_an(heute)
                    and km_zaehlen_ab(inv) == KM_BESTAETIGT_OFFEN):
                ergebnisse.append(_meldung_km_bestaetigen(inv))
            if ist_gastfahrzeug(inv):
                belegt = [name for feld, name in GAST_KOSTENFELDER if (getattr(inv, feld, None) or 0) > 0]
                if belegt:
                    ergebnisse.append(_meldung_gast_mit_kosten(inv, belegt))
        ergebnisse.extend(await self._check_ladung_bei_anderem_auto(anlage, heute))
        ergebnisse.extend(await self._check_gast_ohne_zahl(anlage, heute))
        return ergebnisse

    async def _check_ladung_bei_anderem_auto(self, anlage: Anlage, heute: date) -> list[CheckErgebnis]:
        """E-19 Satz 1: in einem abgeschlossenen Monat der letzten 12 bekommt ein Plug-in-Hybrid ohne erfasste km vom
        Rest der Wallbox nichts, weil ein anderes Empfänger-Auto Kilometer hat. Der laufende Monat zählt nicht."""
        from backend.services.eauto_wirtschaftlichkeit import ART_REST

        name = {i.id: i.bezeichnung for i in anlage.investitionen}
        grenze = (heute.year - 1, heute.month)
        monate: dict[int, list[tuple[int, int]]] = {}
        bei: dict[int, set[int]] = {}
        for f in await self._monats_fakten(anlage):
            if not (grenze <= (f.jahr, f.monat) < (heute.year, heute.month)):
                continue
            e = f.emob
            if not e.rest_zugeordnet or e.rest_pv_kwh + e.rest_netz_kwh < _REST_MIN_KWH:
                continue
            empfaenger_mit_km = {i for i, a in e.je_auto.items()
                                 if a.art == ART_REST and a.ladung_kwh > 0 and e.km_je_fahrzeug.get(i, 0) > 0}
            if not empfaenger_mit_km:
                continue
            for h in e.km_nicht_erfasst:
                a = e.je_auto.get(h)
                if a is not None and a.art == ART_REST and a.ladung_kwh == 0:
                    monate.setdefault(h, []).append((f.jahr, f.monat))
                    bei.setdefault(h, set()).update(empfaenger_mit_km)
        return [
            _meldung_ladung_bei_anderem_auto(i, name.get(i, str(i)), monate[i], [name.get(j, str(j)) for j in sorted(bei[i])])
            for i in sorted(monate)
        ]

    async def _check_gast_ohne_zahl(self, anlage: Anlage, heute: date) -> list[CheckErgebnis]:
        """E-19 Satz 2: ein Gastfahrzeug in Betrieb ohne Zuordnung an «Heim: gesamt» und ohne gespeicherte Zahl in den
        Monaten der letzten 12 — es bewegt keine Zahl."""
        from backend.services.emob_heim_felder_angebot import heim_pv_netz_zugeordnet
        from backend.services.snapshot.keys import extract_quellen_energy
        from backend.services.snapshot.reader import mqtt_zaehler_keys

        gaeste = [i for i in anlage.investitionen
                  if i.typ == "e-auto" and ist_gastfahrzeug(i) and i.ist_aktiv_an(heute)]
        if not gaeste:
            return []
        grenze = (heute.year - 1, heute.month)
        mit_zahl = {i for f in await self._monats_fakten(anlage) if (f.jahr, f.monat) >= grenze
                    for i in f.emob.gast_je_auto}
        quellen_energy = extract_quellen_energy(anlage)
        mqtt_keys = await mqtt_zaehler_keys(self.db, anlage.id)
        return [
            _meldung_gast_ohne_zahl(g)
            for g in sorted(gaeste, key=lambda i: i.id)
            if g.id not in mit_zahl and not heim_pv_netz_zugeordnet(anlage, g.id, "ladung_kwh", quellen_energy, mqtt_keys)
        ]


def _liste(monate: list[tuple[int, int]]) -> str:
    return ", ".join(f"{m:02d}/{j}" for j, m in sorted(monate)[-3:])


def _meldung_km_bestaetigen(inv) -> CheckErgebnis:
    return CheckErgebnis(
        kategorie=CheckKategorie.INVESTITIONEN.value, schwere=CheckSeverity.WARNING.value,
        code="eauto_hybrid_km_bestaetigen",
        ziel=ziel_komponente(inv.id, parameter="km_bestaetigt_ab", typ="e-auto"),
        meldung=f"Plug-in-Hybrid „{inv.bezeichnung}“: Kilometer zählen noch nicht",
        details=(
            f"„{inv.bezeichnung}“ ist ein Plug-in-Hybrid. Seine bisherigen Kilometer stammen vom Gesamt-Kilometerstand "
            "und zählen nicht: keine Ersparnis, kein Verbrauch je 100 km. Prüfe, ob die Kilometer-Zuordnung nur die "
            "elektrisch gefahrenen Kilometer zählt, und passe die Jahresfahrleistung an (elektrisch gefahrene Kilometer "
            "im Jahr). Mit „Kilometer bestätigen“ zählen die Kilometer ab dem laufenden Monat. Gespeicherte Werte bleiben."
        ),
        investition_id=inv.id,
    )


def _meldung_ladung_bei_anderem_auto(inv_id: int, name: str, monate: list, andere: list[str]) -> CheckErgebnis:
    wer = " und ".join(f"„{n}“" for n in andere)
    return CheckErgebnis(
        kategorie=CheckKategorie.EMOB_POOL_PFLEGE.value, schwere=CheckSeverity.WARNING.value,
        code="eauto_ladung_bei_anderem_auto",
        ziel=ziel_datenquelle(geraet=inv_id, feld="ladung_kwh"),
        meldung=f"Plug-in-Hybrid „{name}“: seine Ladung kann bei {wer} stehen",
        details=(
            f"In {len(monate)} Monaten ({_liste(monate)}) hat „{name}“ keine elektrisch gefahrenen Kilometer. Den Rest "
            f"der Wallbox verteilt eedc nach Kilometern — er ging ganz an {wer}. Hat „{name}“ dort geladen, steht seine "
            "Ladung beim anderen Auto. Abhilfe: die Zahl, die Wallbox oder evcc diesem Auto zuordnen, an „Heim: gesamt“ "
            "zuordnen oder je Monat eintragen."
        ),
        investition_id=inv_id,
    )


def _meldung_gast_ohne_zahl(inv) -> CheckErgebnis:
    return CheckErgebnis(
        kategorie=CheckKategorie.EMOB_POOL_PFLEGE.value, schwere=CheckSeverity.INFO.value,
        code="eauto_gast_ohne_zahl",
        ziel=ziel_datenquelle(geraet=inv.id, feld="ladung_kwh"),
        meldung=f"Gastfahrzeug „{inv.bezeichnung}“ hat keine Zahl an „Heim: gesamt“",
        details=(
            f"„{inv.bezeichnung}“ ist ein Gastfahrzeug, aber an „Heim: gesamt“ hängt keine Zahl. So bewegt es keine Zahl: "
            "seine Ladung steht im Rest der Wallbox bei den eigenen Autos oder als „Nicht zugeordnet“. Ordne die Zahl zu, "
            "die Wallbox oder evcc diesem Fahrzeug zuordnen, oder entferne das Fahrzeug, wenn es nicht mehr lädt."
        ),
        investition_id=inv.id,
    )


def _meldung_gast_mit_kosten(inv, belegt: list[str]) -> CheckErgebnis:
    felder = ", ".join(f"„{n}“" for n in belegt)
    return CheckErgebnis(
        kategorie=CheckKategorie.INVESTITIONEN.value, schwere=CheckSeverity.WARNING.value,
        code="eauto_gast_mit_kosten",
        ziel=ziel_komponente(inv.id, parameter="fahrzeugart", typ="e-auto"),
        meldung=f"Gastfahrzeug „{inv.bezeichnung}“ trägt Kosten",
        details=(
            f"„{inv.bezeichnung}“ ist ein Gastfahrzeug, trägt aber Kosten ({felder}). Ein Gastfahrzeug gehört nicht zum "
            "Haushalt und trägt keine Kosten; bis sie geleert sind, zählen sie in Amortisation und Kapitaleinsatz mit. "
            "Beim Speichern des Fahrzeugs leert eedc die Kosten eines Gastfahrzeugs."
        ),
        investition_id=inv.id,
    )
