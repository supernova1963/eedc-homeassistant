"""
Daten-Checker — Tarifwechsel im Monat (`TarifwechselChecks`, N-887, GitHub #455).

Beginnt ein Tarif mit anderem Bezugspreis mitten im Monat, rechnet dieser Monat weiter mit dem Tarif vom Monatsersten
(Stichtagsregel, ADR-002/P8). Der Ausgleich ist der abgerechnete «Ø Strompreis» im Monatsabschluss; ohne ihn nennt diese
Prüfung den Monat. Was ein Tarifwechsel ist, entscheidet ``services/tarifwechsel.py`` — dieselbe Definition, die das Feld
im Monatsabschluss einblendet. Je Monat eine Zeile, denn der Handgriff führt in genau diesen Monat.

* **INFO** — der Monat ist noch offen: der laufende, oder der letzte vergangene ohne gespeicherte Monatszeile.
* **WARNING** — der Monat ist gespeichert und trägt keinen Ø. Ältere Monate ganz ohne Monatszeile bleiben still; sie
  haben keine Kosten, die falsch sein könnten.
"""

from datetime import date, timedelta
from typing import Optional

from backend.core.zahlenformat import fmt_zahl
from backend.models.anlage import Anlage
from backend.services.tarifwechsel import Tarifwechsel, monate_mit_tarifwechsel

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_monat


def _preis_text(tarif) -> str:
    return f"{fmt_zahl(tarif.netzbezug_arbeitspreis_cent_kwh, 2)} ct/kWh"


class TarifwechselChecks:
    """Mixin des `DatenChecker` — rein auf den geladenen Tarif- und Monatszeilen."""

    def _check_tarifwechsel_im_monat(
        self, anlage: Anlage, monatsdaten: Optional[list] = None, *, heute: Optional[date] = None,
    ) -> list[CheckErgebnis]:
        heute = heute or date.today()
        vormonat = heute.replace(day=1) - timedelta(days=1)
        zeilen = {(m.jahr, m.monat): m for m in monatsdaten or []}
        ergebnisse = []
        for wechsel in monate_mit_tarifwechsel(anlage.strompreise or [], heute):
            schluessel = (wechsel.jahr, wechsel.monat)
            zeile = zeilen.get(schluessel)
            if zeile is not None and zeile.netzbezug_durchschnittspreis_cent is not None:
                continue
            offen = schluessel == (heute.year, heute.month) or (
                zeile is None and schluessel == (vormonat.year, vormonat.month))
            if zeile is not None or offen:
                ergebnisse.append(_ergebnis(wechsel, offen))
        return ergebnisse


def _ergebnis(wechsel: Tarifwechsel, offen: bool) -> CheckErgebnis:
    alt, neu = wechsel.abschnitte[0], wechsel.abschnitte[1]
    regel = (f"Am {neu.von.strftime('%d.%m.%Y')} beginnt ein anderer Tarif ({_preis_text(alt.tarif)} → {_preis_text(neu.tarif)}). "
             f"Für einen Monat gilt der Tarif vom Monatsersten; der neue wirkt ab dem Folgemonat. ")
    tun = ("Jetzt ist nichts zu tun: beim Monatsabschluss den Ø-Preis aus der Abrechnung im Feld „Ø Strompreis“ eintragen."
           if offen else
           "Im Monatsabschluss dieses Monats fehlt der Ø-Preis aus der Abrechnung: ihn im Feld „Ø Strompreis“ eintragen, "
           "dann rechnen Kosten und Ersparnis des Monats mit beiden Tarifen.")
    return CheckErgebnis(
        kategorie=CheckKategorie.STROMPREISE, schwere=CheckSeverity.INFO if offen else CheckSeverity.WARNING,
        code="tarifwechsel_im_monat",
        meldung=f"Tarifwechsel im Monat {wechsel.monat:02d}/{wechsel.jahr}" + ("" if offen else " ohne „Ø Strompreis“"),
        details=regel + tun,
        ziel=ziel_monat(wechsel.jahr, wechsel.monat, feld="netzbezug_durchschnittspreis_cent"),
    )
