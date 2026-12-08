"""Daten-Checker — **Betriebsart ohne gespeicherte Leistung** (``klima_modus_ohne_leistung``; N-846, E7 der Entscheide der
Fachverantwortung Wärme/Klima vom 8.12.2026).

**Anlass (Melder, 5.12.2026):** eine Luft-Wasser-Wärmepumpe mit Betriebsmodus, «Leistung gesamt» entfernt, nur «Leistung
Kühlen» zugeordnet, danach «Tag neu aggregieren». Die Stundenwerte trugen nur noch die Kühl-Leistung (0,012 kWh in einer
Warmwasser-Stunde), und die Aufteilung schlug den ganzen Tagesstrom dem Warmwasser zu (31,40 statt 3,39 kWh). Seit N-846
teilt die Leistung nur auf, was sie trägt (``core/berechnungen/modus_split.py``, Modul-Kopf Punkt 3/4): der Strom solcher
Stunden steht unter „nicht aufgeteilt“. Dieser Hinweis nennt es, damit der Anwender die Lücke an der Quelle schließen kann.

**Regel.** Je Wärmepumpe ein INFO, wenn es Tage mit Stunden einer Betriebsart mit Teilmenge (Heizen, Warmwasser, Kühlen)
gibt, deren Leistung nicht gespeichert ist — weder «Leistung gesamt» noch das Leistungsfeld dieser Betriebsart
(``modus_split_monat.lade_tage_ohne_leistung``, dieselbe Regel E1 wie die Faltung). Prüfzeitraum: die letzten
``PRUEF_TAGE`` Tage bis heute mit Betriebsmodus-Spur (Korrektur-Runde 5, Entscheid Master/Fachverantwortung 8.12.2026: der
Befund zeigt eine Zuordnungs-Lücke, die bis heute wirkt; ältere Tage stehen in den Sichten weiter unter „nicht aufgeteilt“ und
lassen sich über die Werkbank neu aggregieren, soweit Home Assistant den Sensor führt — und der Kanal-Filter kostet je Kanal-Tag
~14 ms), **außer** Tagen, deren Aufteilung der abgeleitete Kanal «Strom je Betriebsart» trägt (Korrektur-Runde 3, NM-1: dort
schreibt eedc den Strom je Betriebsart selbst mit, die Leistung teilt nichts auf). Er nennt Gerät, Betriebsarten und die Zahl der Tage (mit erstem und letztem); über die Ursache der Lücke
vermutet er nichts. Handgriff: Sprung «Sensor zuordnen» zum Feld «Leistung gesamt» in den Datenquellen; der Lösungsweg nennt
danach «Tag neu aggregieren» — wirksam, soweit Home Assistant den Sensor für diese Tage führt.
"""

from __future__ import annotations

from datetime import date, timedelta

from backend.core.betriebsmodus import HEIZEN, KUEHLEN, WARMWASSER
from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from backend.services.daten_checker.ziele import ziel_datenquelle

#: Reihenfolge und Namen wie im Balken der Strom-Aufteilung.
_NAME = {HEIZEN: "Heizen", WARMWASSER: "Warmwasser", KUEHLEN: "Kühlen"}

#: Prüfzeitraum des Befunds: die letzten so vielen Tage bis heute (heute eingeschlossen).
PRUEF_TAGE = 30

SATZ_MELDUNG = "{name}: an {n} {tage} Stunden mit {arten} ohne gespeicherte Leistung — ihr Strom steht unter „nicht aufgeteilt“"
SATZ_DETAILS = ("Für diese Stunden kennt eedc die Betriebsart, aber weder «Leistung gesamt» noch die Leistung dieser "
                "Betriebsart. eedc teilt den Strom eines Tages nur nach der Leistung auf, die es für die Stunden kennt, und "
                "rechnet die übrigen Stunden nicht hoch; der Strom des Geräts und seine Kosten bleiben richtig. "
                "Betroffen: {von} bis {bis}. Geprüft werden die letzten " + str(PRUEF_TAGE) + " Tage.")


def _arten(modi) -> str:
    namen = [n for m, n in _NAME.items() if m in modi]
    return namen[0] if len(namen) == 1 else f"{', '.join(namen[:-1])} und {namen[-1]}"


async def _ohne_kanal_tage(db, anlage_id: int, funde: dict) -> dict:
    """Nur die Tage, deren Aufteilung die Sichten aus den Stundenzeilen nehmen: an einem WP-Kanal-Tag, an dem das Gerät
    Zeilen im abgeleiteten Kanal «Strom je Betriebsart» hat, trägt der Kanal die Aufteilung (dieselbe Auswahl wie
    *Cockpit → Tag* und der Wärme-Verlauf, ``kanal_stunden.wp_modus_der_kanal_tage`` / ``splits_mit_kanal``, V-1)."""
    from backend.services.energie_profil.kanal_stunden import wp_modus_der_kanal_tage

    alle = [d for je in funde.values() for tage in je.values() for d in tage]
    if not alle:
        return {}
    kanal = await wp_modus_der_kanal_tage(db, anlage_id, min(alle), max(alle), {})
    out: dict = {}
    for inv_id, je in funde.items():
        for modus, tage in je.items():
            rest = {d for d in tage if d not in kanal or inv_id not in kanal[d].splits}
            if rest:
                out.setdefault(inv_id, {})[modus] = rest
    return out


class LeistungTraegtChecks:
    """Prüfung: Stunden mit Betriebsart, deren Leistung nicht gespeichert ist (N-846, E7)."""

    async def _check_modus_ohne_leistung(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.services.energie_profil.modus_split_monat import lade_tage_ohne_leistung

        wps = {str(i.id): i for i in anlage.investitionen if i.typ == "waermepumpe"}
        if not wps:
            return []
        heute = date.today()
        ab = heute - timedelta(days=PRUEF_TAGE - 1)
        funde = await _ohne_kanal_tage(self.db, anlage.id, await lade_tage_ohne_leistung(
            self.db, anlage.id, ab=ab, vor=heute + timedelta(days=1)))
        out: list[CheckErgebnis] = []
        for inv_id, je_modus in sorted(funde.items(), key=lambda e: int(e[0])):
            inv = wps.get(inv_id)
            if inv is None:
                continue
            tage = sorted(set().union(*je_modus.values()))
            modi = [m for m in _NAME if m in je_modus]
            out.append(CheckErgebnis(
                kategorie=CheckKategorie.KLIMA_MODUS_SENSOR.value, schwere=CheckSeverity.INFO.value,
                code="klima_modus_ohne_leistung",
                meldung=SATZ_MELDUNG.format(name=inv.bezeichnung, n=len(tage), tage="Tag" if len(tage) == 1 else "Tagen",
                                            arten=_arten(modi)),
                details=SATZ_DETAILS.format(von=f"{tage[0]:%d.%m.%Y}", bis=f"{tage[-1]:%d.%m.%Y}"),
                ziel=ziel_datenquelle(geraet=inv.id, feld="leistung_w"),
                investition_id=inv.id,
                werte={"tage": len(tage), "betriebsarten": modi, "erster_tag": tage[0].isoformat(),
                       "letzter_tag": tage[-1].isoformat(),
                       "tage_je_betriebsart": {m: len(je_modus[m]) for m in modi}},
            ))
        return out
