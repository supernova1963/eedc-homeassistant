"""Daten-Checker — **Gerät auf «Keine», die Anlage zählt weiter** (``keine_geraet_zaehlt_weiter``; «Ein Sensor je Feld», H33 = (a),
Bau-Auftrag Abschnitt 4a, 27.11.2026).

**Anlass (Messung 2j.4, Nachbau ``pv_4``):** steht ein Erzeuger unter *Datenquellen* auf «Keine» (Zeile «Keine» mit «bleiben»),
zählt er ab der Grenze 0 — die entschiedene Regel. Ist das Gerät nicht stillgelegt und speist die Anlage danach ein bzw. lädt
den Speicher, fehlt seine Menge in PV-Erzeugung, Eigenverbrauch und Autarkie (Nachbau 16.11. Autarkie −11,6 %). Der vorhandene
Tages-Befund «mehr Einspeisung als Erzeugung» traf nur 1 von 8 Tagen, und sein Knopf («Tage neu aufbauen») ändert an diesen Tagen
nichts (M1). Ebenso die Lage der Nachmessung (Zeile 733 des Auftrags): die **Ladung** eines Speichers auf «Keine», die Entladung
zählt weiter (Wirkungsgrad 0,819 → 1,104).

**Regel.** Je Feld mit gültiger Zeile «Keine» (``vorher`` eingefroren, ``nachher`` Art ``keine``), dessen Gerät an der Grenze
nicht stillgelegt ist (``Investition.stilllegungsdatum``), eine Warnung, wenn nach der Grenze

* ein **Erzeuger-Feld** (PV-Modul, Balkonkraftwerk, Sonstiges-Erzeuger, Anlagen-PV-Zähler): der Kanal der Einspeisung oder einer
  Speicher-Ladung der Anlage zunimmt;
* ein **Speicher-Feld** (Ladung bzw. Entladung): der Kanal der anderen Richtung desselben Speichers zunimmt.

Handgriff: Sprung «Sensor zuordnen» zum Feld in den Datenquellen; Lösungsweg auch «Gerät stilllegen». Der Tages-Befund
``einspeisung_groesser_erzeugung_tage`` nennt die Tage ab einer solchen Grenze nicht mehr (``tage_ab_grenze``) — dort nennt
diese Zeile die Ursache. Schwesterdateien: ``keine_bestand.py`` (Feld auf «Keine» ohne Zeile), ``behalten.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select, text

from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from backend.services.daten_checker.ziele import ziel_datenquelle_schluessel

#: Erzeuger-Felder: (Gerätetyp, Feld); ``None`` = Anlagen-Zähler (``basis:``).
_ERZEUGER = {("pv-module", "pv_erzeugung_kwh"), ("balkonkraftwerk", "pv_erzeugung_kwh"), ("sonstiges", "erzeugung_kwh"),
             (None, "pv_gesamt")}
_SPEICHER_GEGEN = {"ladung_kwh": "entladung_kwh", "entladung_kwh": "ladung_kwh"}
#: Zunahme eines Kanals nach der Grenze, ab der eedc «zählt weiter» sagt (kWh).
_SCHWELLE_KWH = 0.1

SATZ_MELDUNG = "{name}: steht seit {grenze} Uhr auf «Keine», {was}"
WAS_ERZEUGER = "die Anlage speist aber weiter ein"
WAS_SPEICHER = "die {gegen} zählt aber weiter"
SATZ_ERZEUGER = ("Das Feld hat seit {grenze} Uhr keine Quelle und zählt seitdem 0. Das Gerät ist nicht stillgelegt, und die "
                 "Anlage hat seither eingespeist oder den Speicher geladen. Erzeugt das Gerät weiter, fehlt seine Menge in "
                 "PV-Erzeugung, Eigenverbrauch und Autarkie — an Tagen ohne andere Erzeugung zeigt eedc dann mehr "
                 "Einspeisung als Erzeugung.")
SATZ_SPEICHER = ("Das Feld hat seit {grenze} Uhr keine Quelle und zählt seitdem 0, die {gegen} desselben Speichers zählt weiter. "
                 "Der Speicher ist nicht stillgelegt; Wirkungsgrad und Speicher-Bilanz stimmen so nicht.")


@dataclass(frozen=True)
class KeineLaeuft:
    sensor_key: str
    grenze: datetime
    speicher_gegen: str | None


def _uhr(t: datetime) -> str:
    return t.strftime("%d.%m.%Y %H:%M")


async def keine_felder(db, anlage_id: int) -> dict[str, datetime]:
    """Die Felder, deren jüngste gültige Zeile «Keine» ist, und ihre Grenze (``ab_ts``)."""
    from backend.services.snapshot.eingefroren import _ist_eingefroren, schluessel_mit_zeile
    from backend.services.zuordnung_wechsel.keine import ist_keine

    out = {}
    for key, liste in (await schluessel_mit_zeile(db, anlage_id)).items():
        gueltig = [w for w in liste if w.aufgehoben_durch is None]
        juengste = max(gueltig, key=lambda w: (w.ab_ts, w.id or 0)) if gueltig else None
        if juengste is not None and _ist_eingefroren(juengste.vorher) and ist_keine(juengste.nachher):
            out[key] = juengste.ab_ts        # nur, solange «Keine» die jüngste Zeile ist (danach gilt ein Sensor)
    return out


async def _zunahme(db, anlage_id: int, keys: list[str], ab: datetime) -> float:
    """Die größte Zunahme der Kanäle ``keys`` ab ``ab`` (``sum``; 0 ohne Zeile)."""
    if not keys:
        return 0.0
    marken = ", ".join(f":k{i}" for i in range(len(keys)))
    rows = (await db.execute(text(
        f"SELECT MAX(s.sum) - MIN(s.sum) FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id WHERE k.anlage_id = :a "
        f"AND k.key IN ({marken}) AND s.start_ts >= :t AND s.sum IS NOT NULL GROUP BY k.id"),
        {"a": anlage_id, "t": int(ab.timestamp()), **{f"k{i}": k for i, k in enumerate(keys)}})).scalars().all()
    return max((float(r) for r in rows if r is not None), default=0.0)


async def laufende_keine(db, anlage: Anlage) -> list[KeineLaeuft]:
    """Die Felder der Regel (Modul-Docstring) — eine Abfrage je Feld auf «Keine»."""
    from backend.models.investition import Investition

    felder = await keine_felder(db, anlage.id)
    if not felder:
        return []
    invs = {str(i.id): i for i in (await db.execute(select(Investition).where(Investition.anlage_id == anlage.id))).scalars()}
    speicher_ladung = [f"inv:{i.id}:ladung_kwh" for i in invs.values() if i.typ == "speicher"]
    out = []
    for key, grenze in sorted(felder.items()):
        teile = key.split(":")
        inv = invs.get(teile[1]) if len(teile) == 3 else None
        if inv is not None and inv.stilllegungsdatum is not None and inv.stilllegungsdatum <= grenze.date():
            continue
        erzeuger = (inv.typ if inv is not None else None, teile[-1]) in _ERZEUGER and (
            inv is None or inv.typ != "sonstiges" or (inv.parameter or {}).get("kategorie") == "erzeuger")
        if erzeuger:
            if await _zunahme(db, anlage.id, ["basis:einspeisung", *speicher_ladung], grenze) > _SCHWELLE_KWH:
                out.append(KeineLaeuft(key, grenze, None))
        elif inv is not None and inv.typ == "speicher" and teile[-1] in _SPEICHER_GEGEN:
            gegen = _SPEICHER_GEGEN[teile[-1]]
            if f"inv:{inv.id}:{gegen}" not in felder and \
                    await _zunahme(db, anlage.id, [f"inv:{inv.id}:{gegen}"], grenze) > _SCHWELLE_KWH:
                out.append(KeineLaeuft(key, grenze, gegen))
    return out


async def tage_ab_grenze(db, anlage: Anlage) -> date | None:
    """Der früheste Tag einer Grenze eines Erzeuger-Felds der Regel (``None`` ohne) — der Tages-Befund
    ``einspeisung_groesser_erzeugung_tage`` nennt die Tage ab dort nicht mehr (M1: sein Knopf ändert sie nicht)."""
    tage = [k.grenze.date() for k in await laufende_keine(db, anlage) if k.speicher_gegen is None]
    return min(tage) if tage else None


class KeineLaeuftChecks:
    """Prüfung: Feld auf «Keine», das Gerät ist nicht stillgelegt, und die Anlage zählt weiter."""

    async def _check_keine_geraet_zaehlt_weiter(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.core.field_definitions import feld_label_fuer_investition
        from backend.models.investition import Investition
        from backend.services.daten_checker.datenquelle.geloescht import feld_name

        funde = await laufende_keine(self.db, anlage)
        if not funde:
            return []
        invs = {str(i.id): i for i in (await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()}
        out = []
        for f in funde:
            teile = f.sensor_key.split(":")
            gegen = None if f.speicher_gegen is None else feld_label_fuer_investition(invs.get(teile[1]), f.speicher_gegen)
            was = WAS_ERZEUGER if gegen is None else WAS_SPEICHER.format(gegen=gegen)
            details = (SATZ_ERZEUGER if gegen is None else SATZ_SPEICHER).format(grenze=_uhr(f.grenze), gegen=gegen)
            out.append(CheckErgebnis(
                kategorie=CheckKategorie.FELD_KEINE_MIT_WERTEN.value, schwere=CheckSeverity.WARNING,
                meldung=SATZ_MELDUNG.format(name=feld_name(invs, f.sensor_key), grenze=_uhr(f.grenze), was=was),
                details=details,
                investition_id=int(teile[1]) if len(teile) == 3 and teile[1].isdigit() else None,
                code="keine_geraet_zaehlt_weiter", ziel=ziel_datenquelle_schluessel(f.sensor_key),
                werte={"schluessel": f.sensor_key, "grenze": f.grenze.isoformat(timespec="minutes"),
                       "gegenrichtung": f.speicher_gegen},
            ))
        return out


__all__ = ["KeineLaeuftChecks", "keine_felder", "laufende_keine", "tage_ab_grenze"]
