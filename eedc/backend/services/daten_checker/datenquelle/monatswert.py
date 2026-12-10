"""Daten-Checker — «Gespeicherter Monatswert passt nicht mehr» (``monatswert_ueberholt``; Sensorwechsel U3 a, Rechenweg G2,
Bauplan Nr. 150, Schwere nach E6: Warnung).

**Warum es das gibt.** Ein Wechsel der Quelle mit «Bisherige Werte bleiben» (auch «Zähler getauscht») ändert, was eedc für
einen Monat aus der Quelle bildet; ein schon gespeicherter Monatswert (Monatsabschluss, «Aus HA laden», Import) bleibt, wie er ist —
und alles, was eedc für diesen Monat zeigt, rechnet mit ihm (``verwerfen_vor_quellbeginn.abschluss_monate``: ein Monat mit
Monatsdaten-Zeile ist abgeschlossen). Ohne Vergleich wäre eine Auskunft je gespeichertem Monat ein Dauer-Alarm (an der
Produktiv-Kopie 41 Monate am Schlüssel mit Wechsel, im Monat des Wechsels 242,9 gegen 242,871 — kein Unterschied).

**Regel.** Nur Monate, die ein verzeichneter Wechsel berührt — die Monate ab einem Wechsel «bleiben» (Grund «Fortsetzung», auch «Zähler getauscht»;
seit «Ein Sensor je Feld» die Zeile des Einzugs ab T1, auch beim Update, Anlass «Übernahme», L10) **bis zum Monat, in dem eedc die Zeile
eingetragen hat** (``eingetragen_ts``, Sensorwechsel U3-K, Nachmessung B5: einen später gespeicherten Monat hat der Anwender
schon mit dem Wechsel gesehen — ohne die Grenze kam jeden Monat ein neuer Befund; ``NULL`` an einer Bestandszeile: bis zum
letzten abgeschlossenen Monat) —, nur abgeschlossene Monate vor dem laufenden, und nur, wenn

* ein Wert gespeichert ist (Anlage: ``Monatsdaten.einspeisung_kwh``/``netzbezug_kwh`` nach der Regel N-739 «erfasst»;
  Gerät: ``InvestitionMonatsdaten.verbrauch_daten[feld]``),
* eedc heute einen **vollen** Wert aus der Quelle hat — der Kanal des Felds deckt den ganzen Monat
  (``kanal/feld_leser.kanal_feldwerte_je_fenster``, «echte Deckung»),
* beide um mindestens 1 kWh abweichen (``core/berechnungen/monatswert_vergleich.monatswert_weicht_ab``),
* und der Anwender den gespeicherten Wert nicht im Monatsabschluss bewusst behalten hat (``geprueft_gegen[feld]`` mit genau
  diesem Wert, PN 90128).

**Nachtrag N6 (P1, Abnahme Produktiv-Kopie F1):** eine Übernahme beim Einzug ohne Werte davor hinterlässt keine Zeile, aber eine
Spur (``zuordnung_wechsel/uebernahme.py``); sie berührt die Monate ab T1 bis zum Monat der Übernahme wie eine Zeile des Einzugs
(Anlass «Übernahme»). Gemessen vorher an der Produktiv-Kopie: Wallbox 05/2026 gespeichert 147,7 gegen die Quelle 153,20, 11/2025
115,0 gegen 164,86 — kein Befund.

**Nachholen (N-865, Entscheid Gernot 10.12.2026):** holt der nächtliche Abgleich (oder «Aus Home Assistant neu übernehmen»)
Zeilen, die Home Assistant inzwischen vor dem bisherigen Beginn eines Felds führt (``kanal/konsistenz.fruehere_zeilen_nachholen``),
bildet eedc die Monate ab dem neuen Beginn neu; ein gespeicherter Monatswert bleibt. Die Spur in der Marke
(``konsistenz.NACHGEHOLT``) berührt die Monate ab dem neuen Beginn bis zum Monat des Nachholens wie eine Zeile (Anlass
«Nachholen», ``_nachholungen``) — sonst nannte kein Befund den gespeicherten Monat (gemessen in der Probe 10.12.2026).

Handgriff «Monat öffnen» (Sprung ins Formular des Monats beim Feld). **Benannt:** der Anlagen-PV-Zähler (``basis:pv_gesamt``,
ADR-002/P7 — der gespeicherte Wert ist die Summe je Modul) und Felder ohne Kanal werden nicht geprüft.

Schwesterdatei: ``geloescht.py``. Der Anlass «Korrektur» (verworfene Zeit) ist seit Weg B, Sitzung B3a, entfernt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

from sqlalchemy import select

from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import CheckErgebnis, CheckKategorie, CheckSeverity

CODE = "monatswert_ueberholt"
#: Basis-Zähler mit gespeichertem Monatswert in einer eigenen Spalte (``Monatsdaten``).
_BASIS_SPALTE = {"einspeisung": "einspeisung_kwh", "netzbezug": "netzbezug_kwh"}

SATZ_MELDUNG = "{name}: gespeicherter Monatswert {monat} passt nicht mehr zur Quelle"
SATZ_DETAILS = ("Gespeichert sind {gespeichert} kWh. Seit {anlass} ergibt die Quelle für diesen Monat {quelle} kWh. Alles, was "
                "eedc für diesen Monat zeigt, rechnet mit dem gespeicherten Wert; er bleibt, bis du ihn änderst.")
ANLASS_TAUSCH = "dem Zählertausch am {datum}"
ANLASS_WECHSEL = "dem Wechsel der Quelle am {datum}"
#: «Ein Sensor je Feld», L10 (Abschnitt 4a): die Zeile des Einzugs (Art davor ``eingefroren``) — nach «Bisherige Werte bleiben»
#: wie nach dem Update übernimmt eedc an diesem Tag die Werte des zugeordneten Sensors ab dem Beginn seiner Statistik.
ANLASS_EINZUG = "der Übernahme der Werte des zugeordneten Sensors am {datum}"
#: N-865: eedc hat Zeilen nachgeholt, die Home Assistant inzwischen vor dem bisherigen Beginn des Felds führt.
ANLASS_NACHGEHOLT = "dem Nachholen früherer Werte aus Home Assistant am {datum}"


@dataclass(frozen=True)
class Anlass:
    """Was den Monat berührt: die Art und der Zeitpunkt der Erklärung."""
    art: str
    zeit: datetime


def _monat_davor(m: tuple[int, int]) -> tuple[int, int]:
    return (m[0] - 1, 12) if m[1] == 1 else (m[0], m[1] - 1)


def _naechster(m: tuple[int, int]) -> tuple[int, int]:
    return (m[0] + 1, 1) if m[1] == 12 else (m[0], m[1] + 1)


def _monate(von: tuple[int, int], bis: tuple[int, int]) -> list[tuple[int, int]]:
    out, m = [], von
    while m <= bis:
        out.append(m)
        m = _naechster(m)
    return out


def beruehrte_monate(wechsel, heute: date) -> dict[tuple[int, int], Anlass]:
    """Die abgeschlossenen Monate (vor dem laufenden), die die nicht aufgehobenen Zeilen eines Schlüssels berühren, je mit dem
    jüngsten Anlass: ab einem Wechsel «bleiben» jeder Monat bis zum Monat des Eintrags (U3-K, ``eingetragen_ts``; ohne ihn bis
    zum letzten abgeschlossenen). Ein Wechsel ohne Grund berührt nichts (dort rechnet eedc wie vorher)."""
    from backend.models.zuordnung_wechsel import GRUND_FORTSETZUNG
    from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN
    from backend.services.zuordnung_wechsel.zeitpunkt import gleiche_quelle

    letzter = _monat_davor((heute.year, heute.month))
    aus: dict[tuple[int, int], Anlass] = {}
    for w in wechsel or ():
        if w.aufgehoben_durch is not None or w.grund != GRUND_FORTSETZUNG:
            continue
        zeit = w.erklaert_ts or w.ab_ts
        eingetragen = getattr(w, "eingetragen_ts", None)
        bis = letzter if eingetragen is None else min(letzter, (eingetragen.year, eingetragen.month))
        art = getattr(w, "anlass", None) or ("einzug" if (w.vorher or {}).get("art") == ART_EINGEFROREN
                                             else "tausch" if gleiche_quelle(w.vorher, w.nachher) else GRUND_FORTSETZUNG)
        monate, anlass = _monate((w.ab_ts.year, w.ab_ts.month), bis), Anlass(art, zeit)
        for m in monate:
            if m not in aus or aus[m].zeit < anlass.zeit:
                aus[m] = anlass
    return aus


async def _gespeichert(db, anlage_id: int, key: str, monate: list[tuple[int, int]]) -> dict[tuple[int, int], tuple[float, dict]]:
    """Je Monat der gespeicherte Wert des Felds und der Eintrag «bewusst behalten» (``geprueft_gegen``) — nur Monate mit Wert."""
    from backend.models.investition import InvestitionMonatsdaten
    from backend.models.monatsdaten import Monatsdaten
    from backend.services.monats_fakten.roh import netzfeld_ist_erfasst

    teile = key.split(":")
    aus: dict[tuple[int, int], tuple[float, dict]] = {}
    if len(teile) == 2 and teile[0] == "basis" and teile[1] in _BASIS_SPALTE:
        spalte = _BASIS_SPALTE[teile[1]]
        for md in (await db.execute(select(Monatsdaten).where(Monatsdaten.anlage_id == anlage_id))).scalars():
            wert = getattr(md, spalte, None)
            if (md.jahr, md.monat) in monate and wert is not None and netzfeld_ist_erfasst(md, spalte):
                aus[(md.jahr, md.monat)] = (float(wert), (md.geprueft_gegen or {}).get(spalte) or {})
    elif len(teile) == 3 and teile[0] == "inv" and teile[1].isdigit():
        for imd in (await db.execute(select(InvestitionMonatsdaten).where(
                InvestitionMonatsdaten.investition_id == int(teile[1])))).scalars():
            wert = (imd.verbrauch_daten or {}).get(teile[2])
            if (imd.jahr, imd.monat) in monate and isinstance(wert, (int, float)):
                aus[(imd.jahr, imd.monat)] = (float(wert), (imd.geprueft_gegen or {}).get(teile[2]) or {})
    return aus


async def _quelle_je_monat(db, anlage_id: int, key: str, monate: list[tuple[int, int]]) -> dict[tuple[int, int], float]:
    """Was der Kanal des Felds heute für jeden Monat ergibt — nur Monate, die er ganz deckt."""
    from backend.services.kanal.feld_leser import kanal_feldwerte_je_fenster

    fenster = {date(j, m, 1): (datetime(j, m, 1), datetime(*_naechster((j, m)), 1)) for j, m in monate}
    werte = (await kanal_feldwerte_je_fenster(db, anlage_id, [key], fenster)).get(key, {})
    return {(d.year, d.month): w for d, w in werte.items()}


def _behalten(eintrag: dict, gespeichert: float) -> bool:
    """Hat der Anwender genau diesen gespeicherten Wert im Monatsabschluss bewusst behalten (``geprueft_gegen``)?"""
    from backend.core.berechnungen.monatswert_vergleich import monatswert_weicht_ab

    wert = eintrag.get("wert") if isinstance(eintrag, dict) else None
    return isinstance(wert, (int, float)) and not monatswert_weicht_ab(gespeichert, wert, 0.001)


async def ueberholte_monate(db, anlage_id: int, key: str, wechsel, heute: date) -> list[tuple[tuple[int, int], float, float, Anlass]]:
    """``[(Monat, gespeichert, Quelle, Anlass)]`` der Monate, deren gespeicherter Wert nicht mehr zur Quelle passt."""
    from backend.core.berechnungen.monatswert_vergleich import monatswert_weicht_ab

    beruehrt = beruehrte_monate(wechsel, heute)
    if not beruehrt:
        return []
    monate = sorted(beruehrt)
    gespeichert = await _gespeichert(db, anlage_id, key, monate)
    if not gespeichert:
        return []
    quelle = await _quelle_je_monat(db, anlage_id, key, sorted(gespeichert))
    return [(m, g, quelle[m], beruehrt[m]) for m, (g, eintrag) in sorted(gespeichert.items())
            if m in quelle and monatswert_weicht_ab(g, quelle[m]) and not _behalten(eintrag, g)]


class MonatswertUeberholtChecks:
    """Prüfung: gespeicherter Monatswert eines vom Wechsel berührten Monats weicht von der Quelle ab."""

    async def _check_monatswert_ueberholt(self, anlage: Anlage, heute: Optional[date] = None) -> list[CheckErgebnis]:
        from backend.models.investition import Investition
        from backend.services.daten_checker.datenquelle.geloescht import feld_name
        from backend.services.zuordnung_wechsel.zeitpunkt import lade_wechsel

        from backend.services.zuordnung_wechsel.uebernahme import uebernahmen

        je_key = dict(await lade_wechsel(self.db, anlage.id))
        for key, u in (await uebernahmen(self.db, anlage.id)).items():
            if not any(w.aufgehoben_durch is None for w in je_key.get(key, ())):
                je_key[key] = [*je_key.get(key, ()), u.als_wechsel()]     # N6 (P1): die Spur ohne Zeile
        for key, n in (await _nachholungen(self.db, anlage.id)).items():
            je_key[key] = [*je_key.get(key, ()), n]                      # N-865: die Spur des Nachholens
        if not je_key:
            return []
        heute = heute or date.today()
        funde = [(key, *f) for key in sorted(je_key)
                 for f in await ueberholte_monate(self.db, anlage.id, key, je_key[key], heute)]
        if not funde:
            return []
        invs = {str(i.id): i for i in (await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()}
        return [_befund(feld_name(invs, key), key, m, g, q, anlass) for key, m, g, q, anlass in funde]


async def _nachholungen(db, anlage_id: int) -> dict:
    """Je Feld die Spur des Nachholens (``konsistenz.NACHGEHOLT`` in der Marke) wie eine Zeile «bleiben» für
    ``beruehrte_monate``: ab dem neuen Beginn bis zum Monat des Nachholens, Anlass «nachgeholt» — nur dort, nicht gespeichert."""
    from types import SimpleNamespace

    from backend.models.kanal import Kanal, KanalNachfuellung
    from backend.models.zuordnung_wechsel import GRUND_FORTSETZUNG
    from backend.services.kanal.konsistenz import NACHGEHOLT

    out = {}
    for key, ergebnis in (await db.execute(select(Kanal.key, KanalNachfuellung.ergebnis).join(
            KanalNachfuellung, KanalNachfuellung.kanal_id == Kanal.id).where(Kanal.anlage_id == anlage_id))).all():
        n = (ergebnis or {}).get(NACHGEHOLT) if isinstance(ergebnis, dict) else None
        try:
            ab, eingetragen = datetime.fromtimestamp(int(n["ab"])), datetime.fromisoformat(str(n["eingetragen"]))
        except (KeyError, TypeError, ValueError):
            continue
        out[key] = SimpleNamespace(aufgehoben_durch=None, grund=GRUND_FORTSETZUNG, erklaert_ts=eingetragen, ab_ts=ab,
                                   eingetragen_ts=eingetragen, vorher={}, nachher={}, anlass="nachgeholt")
    return out


def _anlass_text(anlass: Anlass) -> str:
    vorlage = {"tausch": ANLASS_TAUSCH, "einzug": ANLASS_EINZUG, "nachgeholt": ANLASS_NACHGEHOLT}.get(anlass.art, ANLASS_WECHSEL)
    return vorlage.format(datum=anlass.zeit.strftime("%d.%m.%Y"))


def _befund(name: str, key: str, m: tuple[int, int], gespeichert: float, quelle: float, anlass: Anlass) -> CheckErgebnis:
    """Die eine Erzeuger-Stelle des Codes (W-1)."""
    from backend.core.berechnungen.monatswert_vergleich import abweichung_kwh
    from backend.core.zahlenformat import fmt_zahl
    from backend.services.daten_checker.ziele import ziel_monat

    jahr, monat = m
    teile = key.split(":")
    inv = teile[0] == "inv"
    return CheckErgebnis(
        kategorie=CheckKategorie.MONATSWERT_UEBERHOLT.value,
        schwere=CheckSeverity.WARNING,
        meldung=SATZ_MELDUNG.format(name=name, monat=f"{monat:02d}/{jahr}"),
        details=SATZ_DETAILS.format(gespeichert=fmt_zahl(gespeichert, 1), anlass=_anlass_text(anlass),
                                    quelle=fmt_zahl(quelle, 1)),
        investition_id=int(teile[1]) if inv else None,
        code="monatswert_ueberholt",
        # Am Gerät springt das Formular zum Gerät (``geraet`` allein); ein Feld eines Geräts ist statisch nicht prüfbar (W-2).
        ziel=ziel_monat(jahr, monat, geraet=int(teile[1])) if inv else ziel_monat(jahr, monat, feld=_BASIS_SPALTE[teile[1]]),
        werte={"schluessel": key, "jahr": jahr, "monat": monat, "gespeichert_kwh": round(gespeichert, 3),
               "quelle_kwh": round(quelle, 3), "abweichung_kwh": round(abweichung_kwh(gespeichert, quelle), 3),
               "anlass": anlass.art, "anlass_zeit": anlass.zeit.isoformat(timespec="minutes")},
    )


__all__ = ["CODE", "MonatswertUeberholtChecks", "beruehrte_monate", "ueberholte_monate"]
