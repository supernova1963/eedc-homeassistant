"""N-662 — Daten-Checker „PV – Zähler steht": die Ursache negativer Autarkie benennen, ohne richtige Datenlagen zu melden.

**Der Fall (Register N-662).** Ein Anlagenzähler stand still, die Einspeisung lief weiter ⇒ Cockpit → Tag rechnete
PV 0, Einspeisung 3,5, Netzbezug 3,6 ⇒ Autarkie −3500 %. Entschieden (Gernot, Master 10.10.2026): die Anzeige bleibt,
der Checker nennt die Ursache — in der engen Fassung: nur der Anlagenzähler, wenn er steht, während die Einspeisung
bzw. die Strings wachsen. Je Probe ein Einzelwert (Anzahl Befunde, Investition, Kategorie):

* stehender Anlagenzähler bei wachsender Einspeisung ⇒ 1 Meldung;
* stehender Anlagenzähler bei wachsenden Strings, ohne Einspeisung (Nulleinspeiser) ⇒ 1 Meldung;
* stehender String, während der andere erzeugt ⇒ keine (Option C zurückgenommen — Teilbeschattung, Teilschnee);
* Nulleinspeisung (Einspeisung 0, PV wächst) ⇒ keine — der Einspeisezähler hat keine Regel;
* Winter mit PV 0 und einem Speicher, der ins Netz entlädt ⇒ keine (Abzug der Entladung);
* Speicher ohne Entladungs-Kanal ⇒ keine (die Einspeisung ist dann nicht zu erklären — keine Aussage);
* Schnee auf beiden Strings, der Netzbezug läuft ⇒ keine;
* normaler Stand ⇒ keine.

Datenstand: Kanäle mit Stundenzeilen im Schema des Produkts (``kanal`` · ``kanal_quelle`` · ``kanal_statistik``), die
Uhr der Kanal-Leser gestellt (``bilanz_leser.uhr``) wie in der PV-Matrix.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable, Optional

import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.models import Anlage, Investition
from backend.models.kanal import Kanal, KanalQuelle, KanalStatistik
from backend.services.daten_checker.kategorien import CheckKategorie, CheckSeverity
from backend.tests import factories

JETZT = datetime(2026, 1, 20, 12, 0)
#: Die Reihen beginnen vor dem Prüffenster (31 Tage) und enden an der gestellten Uhr.
VON = datetime(2025, 12, 10, 0)
STAND_AB = datetime(2026, 1, 15, 0)          # ab hier steht der „kaputte" Zähler


def _tag(h: int) -> bool:
    return 10 <= h < 16


Rate = Callable[[datetime], float]


async def _kanal(db, anlage_id: int, key: str, rate: Rate, *, entitaet: str) -> None:
    k = Kanal(anlage_id=anlage_id, key=key, art="sum", einheit="kWh")
    db.add(k)
    await db.flush()
    db.add(KanalQuelle(kanal_id=k.id, gueltig_ab=0, familie="spiegel", statistic_id=entitaet, offset=0.0))
    stand, t, zeilen = 1000.0, VON, []
    while t < JETZT:
        stand += rate(t)
        zeilen.append(KanalStatistik(kanal_id=k.id, start_ts=int(t.timestamp()), sum=round(stand, 4),
                                     state=round(stand, 4), familie="spiegel"))
        t += timedelta(hours=1)
    db.add_all(zeilen)
    await db.flush()


def _pv(kwh_je_h: float, *, steht_ab: Optional[datetime] = None) -> Rate:
    return lambda t: 0.0 if (steht_ab is not None and t >= steht_ab) or not _tag(t.hour) else kwh_je_h


def _konstant(kwh_je_h: float) -> Rate:
    return lambda _t: kwh_je_h


def _null(_t) -> float:
    return 0.0


async def _befunde(db, monkeypatch, anlage_id: int):
    from backend.services.daten_checker import DatenChecker

    monkeypatch.setattr("backend.services.kanal.bilanz_leser.uhr", lambda: int(JETZT.timestamp()))
    await db.commit()
    anlage = (await db.execute(select(Anlage).options(selectinload(Anlage.investitionen))
                               .where(Anlage.id == anlage_id))).scalar_one()
    return await DatenChecker(db)._check_pv_zaehler_steht(anlage)


async def test_stehender_anlagenzaehler_bei_wachsender_einspeisung(db, monkeypatch):
    a = await factories.anlage(db)
    await _kanal(db, a.id, "basis:pv_gesamt", _pv(0.5, steht_ab=STAND_AB), entitaet="sensor.pv_gesamt")
    await _kanal(db, a.id, "basis:einspeisung", lambda t: 0.3 if _tag(t.hour) else 0.0, entitaet="sensor.einsp")

    befunde = await _befunde(db, monkeypatch, a.id)

    assert [(b.kategorie, b.schwere, b.investition_id) for b in befunde] == [
        (CheckKategorie.PV_ZAEHLER_STEHT.value, CheckSeverity.WARNING, None)]
    assert "15.01.2026" in befunde[0].meldung and "sensor.pv_gesamt" in befunde[0].meldung


async def test_stehender_anlagenzaehler_bei_wachsenden_strings_auch_ohne_einspeisung(db, monkeypatch):
    """Nulleinspeiser mit Anlagenzähler: keine Einspeisung, aber die Strings erzeugen — er misst sie mit."""
    a = await factories.anlage(db)
    sued = await factories.investition(db, a.id, "pv-module", bezeichnung="Süd", leistung_kwp=6.0)
    await _kanal(db, a.id, f"inv:{sued.id}:pv_erzeugung_kwh", _pv(0.4), entitaet="sensor.sued")
    await _kanal(db, a.id, "basis:pv_gesamt", _pv(0.38, steht_ab=STAND_AB), entitaet="sensor.pv_gesamt")
    await _kanal(db, a.id, "basis:einspeisung", _null, entitaet="sensor.einsp")

    befunde = await _befunde(db, monkeypatch, a.id)

    assert [(b.kategorie, b.investition_id) for b in befunde] == [(CheckKategorie.PV_ZAEHLER_STEHT.value, None)]


async def test_stehender_string_ist_keine_regel(db, monkeypatch):
    """Option C zurückgenommen (Master 10.10.2026): ein String steht, der andere erzeugt — Teilbeschattung oder
    Teilschnee sind richtige Datenlagen."""
    a = await factories.anlage(db)
    sued = await factories.investition(db, a.id, "pv-module", bezeichnung="Süd", leistung_kwp=6.0)
    west = await factories.investition(db, a.id, "pv-module", bezeichnung="West", leistung_kwp=4.0)
    await _kanal(db, a.id, f"inv:{sued.id}:pv_erzeugung_kwh", _pv(0.4), entitaet="sensor.sued")
    await _kanal(db, a.id, f"inv:{west.id}:pv_erzeugung_kwh", _pv(0.3, steht_ab=STAND_AB), entitaet="sensor.west")
    await _kanal(db, a.id, "basis:einspeisung", lambda t: 0.2 if _tag(t.hour) else 0.0, entitaet="sensor.einsp")

    assert await _befunde(db, monkeypatch, a.id) == []


async def test_nulleinspeisung_meldet_nichts(db, monkeypatch):
    a = await factories.anlage(db)
    await _kanal(db, a.id, "basis:pv_gesamt", _pv(0.2), entitaet="sensor.pv_gesamt")
    await _kanal(db, a.id, "basis:einspeisung", _null, entitaet="sensor.einsp")
    await _kanal(db, a.id, "basis:netzbezug", _konstant(0.4), entitaet="sensor.netz")

    assert await _befunde(db, monkeypatch, a.id) == []


@pytest.mark.parametrize("mit_entladungs_kanal", [True, False])
async def test_winter_speicher_entlaedt_ins_netz_meldet_nichts(db, monkeypatch, mit_entladungs_kanal):
    """PV 0 über das ganze Fenster, der Speicher speist nachts ins Netz (2,4 kWh je Tag, Entladung 3,6)."""
    a = await factories.anlage(db)
    sp = await factories.investition(db, a.id, "speicher", bezeichnung="Akku")
    await _kanal(db, a.id, "basis:pv_gesamt", _null, entitaet="sensor.pv_gesamt")
    await _kanal(db, a.id, "basis:einspeisung", lambda t: 0.4 if t.hour < 6 else 0.0, entitaet="sensor.einsp")
    if mit_entladungs_kanal:
        await _kanal(db, a.id, f"inv:{sp.id}:entladung_kwh", lambda t: 0.6 if t.hour < 6 else 0.0,
                     entitaet="sensor.akku_entladung")

    assert await _befunde(db, monkeypatch, a.id) == []


async def test_schnee_auf_allen_strings_meldet_nichts(db, monkeypatch):
    a = await factories.anlage(db)
    sued = await factories.investition(db, a.id, "pv-module", bezeichnung="Süd", leistung_kwp=6.0)
    west = await factories.investition(db, a.id, "pv-module", bezeichnung="West", leistung_kwp=4.0)
    for inv, rate in ((sued, 0.4), (west, 0.3)):
        await _kanal(db, a.id, f"inv:{inv.id}:pv_erzeugung_kwh", _pv(rate, steht_ab=STAND_AB),
                     entitaet=f"sensor.{inv.bezeichnung.lower()}")
    await _kanal(db, a.id, "basis:pv_gesamt", _pv(0.7, steht_ab=STAND_AB), entitaet="sensor.pv_gesamt")
    await _kanal(db, a.id, "basis:netzbezug", _konstant(0.5), entitaet="sensor.netz")
    await _kanal(db, a.id, "basis:einspeisung", _pv(0.1, steht_ab=STAND_AB), entitaet="sensor.einsp")

    assert await _befunde(db, monkeypatch, a.id) == []


async def test_normaler_stand_meldet_nichts(db, monkeypatch):
    a = await factories.anlage(db)
    sued = await factories.investition(db, a.id, "pv-module", bezeichnung="Süd", leistung_kwp=6.0)
    await _kanal(db, a.id, f"inv:{sued.id}:pv_erzeugung_kwh", _pv(0.4), entitaet="sensor.sued")
    await _kanal(db, a.id, "basis:pv_gesamt", _pv(0.38), entitaet="sensor.pv_gesamt")
    await _kanal(db, a.id, "basis:einspeisung", lambda t: 0.2 if _tag(t.hour) else 0.0, entitaet="sensor.einsp")

    assert await _befunde(db, monkeypatch, a.id) == []




# ─────────────────────────────────────────────────────────────────────────────
# «App: Prognose-Seiten» C4 — derselbe Datenstand für ``pv_zaehler_ohne_stundenwerte``: ein PV-Zähler, der an Tagen mit
# Sonne keine Stundenwerte liefert (Regel im Kopf von ``services/daten_checker/pv_zaehler_luecke.py``). Ein Test, eine
# Anlage je Lage; die Gegenprobe (vor dem Löschen) im selben Test.
# ─────────────────────────────────────────────────────────────────────────────

MUENCHEN = {"latitude": 48.14, "longitude": 11.58}


async def _loeschen(db, anlage_id: int, key: str, weg: Callable[[datetime], bool]) -> None:
    """Die Zeilen des Kanals ``key`` löschen, deren Beginn ``weg`` erfüllt — die nächste Zeile trägt die Menge (Bündel)."""
    k = (await db.execute(select(Kanal).where(Kanal.anlage_id == anlage_id, Kanal.key == key))).scalar_one()
    for z in (await db.execute(select(KanalStatistik).where(KanalStatistik.kanal_id == k.id))).scalars().all():
        if weg(datetime.fromtimestamp(z.start_ts)):
            await db.delete(z)
    await db.flush()


def _zuordnung(einsp: str, inv_id: Optional[int] = None, pv: Optional[str] = None) -> dict:
    """Die Zuordnung der Anlage (``sensor_mapping``) — aus ihr wählt die Bilanz ihre Zähler."""
    m: dict = {"basis": {"einspeisung": {"strategie": "sensor", "sensor_id": einsp}}, "investitionen": {}}
    if pv is not None:
        m["investitionen"][str(inv_id)] = {"felder": {"pv_erzeugung_kwh": {"strategie": "sensor", "sensor_id": pv}}}
    return m


async def _luecken_befunde(db, monkeypatch, anlage_id: int, *, ha: bool = True):
    from backend.services.daten_checker import DatenChecker
    from backend.services.ha_statistics_service import get_ha_statistics_service

    monkeypatch.setattr("backend.services.kanal.bilanz_leser.uhr", lambda: int(JETZT.timestamp()))
    monkeypatch.setattr("backend.services.daten_checker.pv_zaehler_luecke.uhr", lambda: JETZT)
    monkeypatch.setattr(type(get_ha_statistics_service()), "is_available", property(lambda _s: ha))
    await db.commit()
    anlage = (await db.execute(select(Anlage).options(selectinload(Anlage.investitionen))
                               .where(Anlage.id == anlage_id))).scalar_one()
    checker = DatenChecker(db)
    befunde = await checker._check_pv_zaehler_ohne_stundenwerte(anlage)
    return befunde, checker._nicht_ausfuehrbar


async def _zaehler_tage_befunde(db, anlage_id: int):
    """``zaehler_ohne_tageswerte`` mit der Uhr und der Erreichbarkeit, die ``_luecken_befunde`` gestellt hat."""
    from backend.services.daten_checker import DatenChecker

    await db.commit()
    anlage = (await db.execute(select(Anlage).options(selectinload(Anlage.investitionen))
                               .where(Anlage.id == anlage_id))).scalar_one()
    checker = DatenChecker(db)
    return await checker._check_zaehler_ohne_tageswerte(anlage), checker._nicht_ausfuehrbar


async def test_pv_zaehler_ohne_stundenwerte(db, monkeypatch):
    # Lage 1 — Modul-Zähler fällt aus: zurückliegend 5.–7.1. (Bündel am 8.1. 0 Uhr) und laufend seit 17.1. 0 Uhr.
    a = await factories.anlage(db, **MUENCHEN)
    sued = await factories.investition(db, a.id, "pv-module", bezeichnung="Süd", leistung_kwp=6.0)
    key = f"inv:{sued.id}:pv_erzeugung_kwh"
    a.sensor_mapping = _zuordnung("sensor.einsp", sued.id, "sensor.sued")
    await _kanal(db, a.id, key, _pv(0.4), entitaet="sensor.sued")
    await _kanal(db, a.id, "basis:einspeisung", lambda t: 0.2 if _tag(t.hour) else 0.0, entitaet="sensor.einsp")
    assert (await _luecken_befunde(db, monkeypatch, a.id)) == ([], [])          # Gegenprobe: lückenlos ⇒ nichts
    await _loeschen(db, a.id, key, lambda t: datetime(2026, 1, 5) <= t < datetime(2026, 1, 8) or t >= datetime(2026, 1, 17))

    befunde, nicht = await _luecken_befunde(db, monkeypatch, a.id)
    assert nicht == []
    assert [(b.code, b.schwere, b.investition_id) for b in befunde] == [
        ("pv_zaehler_ohne_stundenwerte", CheckSeverity.INFO, sued.id)]
    b = befunde[0]
    assert b.meldung == "PV-Zähler «Süd – PV-Erzeugung» liefert seit 17.01.2026, 0 Uhr keine Stundenwerte"
    # heute (20.1., 12 Uhr) zählt nicht — die Sonne steht noch; 17.–19.1. und 5.–7.1. sind Ausfall-Tage
    assert b.werte["tage"] == 6 and b.werte["laufend"] is True
    assert [(z["von"], z["bis"], z["tage"]) for z in b.werte["zeitraeume"]] == [
        ("2026-01-05T00:00", "2026-01-08T00:00", 3), ("2026-01-17T00:00", None, 3)]
    assert "(Sensor sensor.sued)" in b.details and "steht in der Stunde ab 08.01.2026, 0 Uhr" in b.details
    assert b.ziel is not None

    # Lage 1b (Harte Regel «Zähler und HA-Parität» Nr. 6, Etappe 1 Lauf 4) — dieselbe Anlage für den Befund
    # ``zaehler_ohne_tageswerte`` (Zähler ohne PV, ``services/daten_checker/zaehler_luecke.py``): solange Einspeisung und
    # Wallbox an jedem Tag Zeilen führen — die Wallbox nur Zeilen mit 0 —, kein Befund, obwohl der PV-Zähler fehlt (PV
    # nennt nur die Schwester). Dann fehlen der Einspeisung der 5.–7.1. ganz, am 10.1. nur die Stunden bis 12 Uhr, und ab
    # dem 17.1. alles (auch der laufende 20.1.); der Wallbox fehlt der 12.1. ⇒ ein Befund mit zwei Zeilen; Ziel ist die
    # Einspeisung (die meisten Tage). Der 10.1. (Tag mit Zeilen) und der 20.1. (laufend) stehen nicht darin.
    from backend.services.daten_checker import zaehler_luecke as zl

    wb = await factories.investition(db, a.id, "wallbox", bezeichnung="WB")
    a.sensor_mapping = {**a.sensor_mapping, "investitionen": {
        **a.sensor_mapping["investitionen"],
        str(wb.id): {"felder": {"ladung_kwh": {"strategie": "sensor", "sensor_id": "sensor.wb"}}}}}
    await _kanal(db, a.id, f"inv:{wb.id}:ladung_kwh", _null, entitaet="sensor.wb")
    monkeypatch.setattr(zl, "uhr", lambda: JETZT)

    async def neue(ha: bool = True):
        befunde, nicht = await _luecken_befunde(db, monkeypatch, a.id, ha=ha)
        checker_befunde = await _zaehler_tage_befunde(db, a.id)
        return befunde, checker_befunde
    pv_befunde, (zaehler_befunde, nicht) = await neue()
    assert [b.code for b in pv_befunde] == ["pv_zaehler_ohne_stundenwerte"] and (zaehler_befunde, nicht) == ([], [])
    await _loeschen(db, a.id, "basis:einspeisung", lambda t: datetime(2026, 1, 5) <= t < datetime(2026, 1, 8)
                    or datetime(2026, 1, 10) <= t < datetime(2026, 1, 10, 12) or t >= datetime(2026, 1, 17))
    await _loeschen(db, a.id, f"inv:{wb.id}:ladung_kwh", lambda t: t.date() == datetime(2026, 1, 12).date())
    pv_befunde, (zaehler_befunde, nicht) = await neue()
    assert [b.code for b in pv_befunde] == ["pv_zaehler_ohne_stundenwerte"] and nicht == []
    assert [(b.code, b.schwere, b.kategorie, b.investition_id) for b in zaehler_befunde] == [
        ("zaehler_ohne_tageswerte", CheckSeverity.INFO, CheckKategorie.ENERGIEPROFIL_ABDECKUNG.value, None)]
    b = zaehler_befunde[0]
    assert b.meldung == "2 Zähler haben an ganzen Tagen keine Werte geliefert"
    assert [(z["schluessel"], z["tage"], z["von"], z["bis"], z["laufend"]) for z in b.werte["zaehler"]] == [
        ("basis:einspeisung", 6, "2026-01-05", "2026-01-19", True),
        (f"inv:{wb.id}:ladung_kwh", 1, "2026-01-12", "2026-01-12", False)]
    assert "«Einspeisung» (Sensor sensor.einsp): von 05.01.2026 bis 19.01.2026, dauert an, 6 Tage ohne Wert" in b.details
    assert "(Sensor sensor.wb): von 12.01.2026 bis 12.01.2026, 1 Tag ohne Wert" in b.details
    from backend.services.daten_checker.ziele import ziel_datenquelle_schluessel

    assert b.ziel == ziel_datenquelle_schluessel("basis:einspeisung")
    # Die Deckung für die Sichten (Lauf 5): dieselben Tage, ohne Datenbank-Runde je Aufruf.
    await db.commit()
    anlage = (await db.execute(select(Anlage).where(Anlage.id == a.id))).scalar_one()
    deckung = await zl.lade_deckung(db, anlage)
    pv_key = f"inv:{sued.id}:pv_erzeugung_kwh"
    assert [deckung.deckt("basis:einspeisung", datetime(2026, 1, d).date()) for d in (4, 5, 7, 10, 17, 19, 20)] == [
        False, True, True, False, True, True, False]
    assert deckung.deckt(f"inv:{wb.id}:ladung_kwh", datetime(2026, 1, 12).date())
    assert not deckung.deckt(pv_key, datetime(2026, 1, 6).date()), "PV nennt nur die Schwester"
    # Nur ein Zähler ⇒ die Meldung nennt ihn.
    einer = zl._befund({"basis:einspeisung": "Einspeisung"}, zl.ZaehlerDeckung(deckung.zaehler[:1]))
    assert einer.meldung == ("Zähler «Einspeisung» hat an 6 Tagen keine Werte geliefert "
                             "(von 05.01.2026 bis 19.01.2026, dauert an)")
    # Symbol «siehe Daten-Checker» in Cockpit → Tag (Lauf 5): dieselbe Deckung entscheidet, ob am «—» ein Verweis steht.
    # Dazu ein Netzbezug-Zähler, der an jedem Tag Zeilen mit 0 führt. Am 5.–7.1. fehlen PV und Einspeisung und beide
    # Befunde nennen den Tag; der 8.1. (Bündel), der 10.1. (Zeilen ab 12 Uhr) und der 4.1. tragen Werte; der Netzbezug
    # zeigt 0 ohne Symbol. Die Lücke ab dem 17.1. dauert an: seit 19.12.2026 zeigt eedc diese Tage wie eine Lücke mit
    # Rückkehr — als Zeile ohne Zahl an PV und Einspeisung mit demselben Symbol, der Netzbezug mit seinen Zeilen 0 (vorher
    # lieferte die Route für sie keine Zeile). Steht die Uhr der Befunde so, dass der 5.–7.1. vor ihrem Fenster liegt,
    # bleibt das «—» ohne Symbol; ohne laufende Quelle (Lage 2) ebenso (Gegenproben im selben Test).
    from backend.api.routes.energie_profil.tage import get_tage_werte

    # Vor dem Netzbezug-Zähler führt am 17.–19.1. kein Zähler der Bilanz eine Zeile: die Zeile ohne Zahl trägt auch keinen
    # Wirkungsgrad des Speichers und keine Quelle dazu (vorher «keine-ladung»); Gegenprobe 4.1. mit Werten.
    leer = {z.datum.day: z for z in await get_tage_werte(a.id, datetime(2026, 1, 4).date(), JETZT.date(), db)}
    assert [leer[d].speicher_effizienz_quelle for d in (17, 18, 19)] == [None] * 3, leer[17]
    assert leer[4].speicher_effizienz_quelle is not None
    a.sensor_mapping = {**a.sensor_mapping, "basis": {
        **a.sensor_mapping["basis"], "netzbezug": {"strategie": "sensor", "sensor_id": "sensor.netz"}}}
    await _kanal(db, a.id, "basis:netzbezug", _null, entitaet="sensor.netz")
    await db.commit()

    async def tage():
        z_ = {z.datum.day: z for z in await get_tage_werte(a.id, datetime(2026, 1, 4).date(), JETZT.date(), db)}
        return z_, {d: {f: (v.code, v.schwere, v.zeile) for f, v in (z.verweise or {}).items()} for d, z in z_.items()}
    zeilen, verweise = await tage()
    pv_v = ("pv_zaehler_ohne_stundenwerte", "info", "Der PV-Zähler hat an diesem Tag keine Stundenwerte geliefert — "
            "siehe Daten-Checker.")
    zl_v = ("zaehler_ohne_tageswerte", "info", "Der Zähler hat an diesem Tag keine Werte geliefert — siehe Daten-Checker.")
    assert {d: v for d, v in verweise.items() if v} == {
        d: {"erzeugung": pv_v, "einspeisung": zl_v} for d in (5, 6, 7, 17, 18, 19)}, verweise
    assert sorted(zeilen) == list(range(4, 20)) and all(z.netzbezug == 0 for z in zeilen.values())
    assert all(zeilen[d].erzeugung is None and zeilen[d].einspeisung is None for d in (17, 18, 19))
    assert zeilen[10].einspeisung is not None and zeilen[8].erzeugung is not None
    spaeter = datetime(2026, 4, 7, 12, 0)    # der 7.1. ist der 91. Tag zurück: eben vor dem Fenster
    monkeypatch.setattr(zl, "uhr", lambda: spaeter)
    monkeypatch.setattr("backend.services.daten_checker.pv_zaehler_luecke.uhr", lambda: spaeter)
    zeilen, verweise = await tage()
    assert zeilen[7].erzeugung is None and zeilen[7].einspeisung is None and not any(verweise[d] for d in range(4, 17))
    # Der Beginn im Text (Etappe 1 Lauf 8): steht die Uhr am 20.4., ist der 21.1. der erste Tag des Fensters. Die Lücke
    # der Einspeisung begann am 17.1. — davor —, die von PV am 17.1. um 0 Uhr; Wallbox und Netzbezug liefern ab dem 20.1.
    # 12 Uhr nicht mehr, ihre Lücke beginnt am 21.1. (am ersten Tag des Fensters). Jeder Text nennt den wirklichen Beginn
    # und sagt, dass die Tageszahl nur die letzten 90 Tage zählt (Gegenprobe: vorher «seit 21.01.2026, 89 Tage» an der
    # Einspeisung); innerhalb des Fensters (Uhr am 20.1. oben) bleibt die Zahl ohne Zusatz.
    from backend.services.daten_checker import DatenChecker
    from backend.services.daten_checker import pv_zaehler_luecke as pzl

    danach = datetime(2026, 4, 20, 12, 0)
    monkeypatch.setattr(zl, "uhr", lambda: danach)
    monkeypatch.setattr(pzl, "uhr", lambda: danach)
    (b,), _nicht = await _zaehler_tage_befunde(db, a.id)
    assert [(z["schluessel"], z["tage"], z["von"]) for z in b.werte["zaehler"]] == [
        ("basis:einspeisung", 89, "2026-01-21"), ("basis:netzbezug", 89, "2026-01-21"),
        (f"inv:{wb.id}:ladung_kwh", 89, "2026-01-21")]
    assert "«Einspeisung» (Sensor sensor.einsp): seit 17.01.2026, 89 der letzten 90 Tage ohne Wert." in b.details
    assert "(Sensor sensor.netz): seit 21.01.2026, 89 der letzten 90 Tage ohne Wert." in b.details, b.details
    assert "seit 21.01.2026, 89 Tage" not in b.details and "6 Tage ohne Wert" not in b.details
    anlage = (await db.execute(select(Anlage).options(selectinload(Anlage.investitionen))
                               .where(Anlage.id == a.id))).scalar_one()
    deckung = await zl.lade_deckung(db, anlage)
    einer = zl._befund({"basis:einspeisung": "Einspeisung"}, zl.ZaehlerDeckung(deckung.zaehler[:1]))
    assert einer.meldung == ("Zähler «Einspeisung» hat an 89 der letzten 90 Tage keine Werte geliefert "
                             "(seit 17.01.2026)")
    (pv,) = await DatenChecker(db)._check_pv_zaehler_ohne_stundenwerte(anlage)
    assert pv.meldung == "PV-Zähler «Süd – PV-Erzeugung» liefert seit 17.01.2026, 0 Uhr keine Stundenwerte"
    assert pv.details.startswith("An 89 der letzten 90 Tage hatte eedc von diesem Zähler"), pv.details
    assert "Seit 17.01.2026, 0 Uhr fehlen die Stundenwerte (89 der letzten 90 Tage mit Sonne ohne Wert)." in pv.details
    # Ein vorbei gegangener Zeitraum ab dem Fensteranfang: die Meldung nennt seinen Beginn, nicht den ersten Tag im Fenster.
    vorbei = pzl.Zeitraum(int(datetime(2026, 1, 20, 12).timestamp()), int(datetime(2026, 1, 24).timestamp()),
                          [datetime(2026, 1, d).date() for d in (21, 22, 23)], ab_fensteranfang=True)
    assert pzl.texte("Süd", "", [vorbei])[0] == (
        "PV-Zähler «Süd» hat an 3 der letzten 90 Tage keine Stundenwerte geliefert (20.01.2026 … 23.01.2026)")
    monkeypatch.setattr(pzl, "uhr", lambda: JETZT)
    monkeypatch.setattr(zl, "uhr", lambda: JETZT)

    # Lage 2 — dieselben Zeilen, Home Assistant nicht erreichbar ⇒ kein Befund, die Prüfung ist «nicht ausführbar».
    befunde, nicht = await _luecken_befunde(db, monkeypatch, a.id, ha=False)
    assert befunde == [] and [n["grund"] for n in nicht] == ["Home Assistant nicht erreichbar"]
    zaehler_befunde, nicht = await _zaehler_tage_befunde(db, a.id)
    assert zaehler_befunde == [] and [n["grund"] for n in nicht] == ["Home Assistant nicht erreichbar"]
    zeilen, verweise = await tage()
    assert sorted(zeilen) == list(range(4, 20)) and not any(verweise.values()) and zeilen[6].erzeugung is None

    # Lage 3 — kein Ausfall: gemessene 0 kWh (Schnee ab 15.1.), Wechselrichter nachts ohne Zeilen, ein Zähler, der nur
    # einmal am Abend meldet. Und eine Anlage ohne PV-Zähler. Je ⇒ kein Befund, nichts «nicht ausführbar».
    for wie in ("null", "nacht", "abends", "ohne_pv"):
        a = await factories.anlage(db, **MUENCHEN)
        inv = await factories.investition(db, a.id, "pv-module", bezeichnung=wie, leistung_kwp=6.0)
        key = f"inv:{inv.id}:pv_erzeugung_kwh"
        a.sensor_mapping = _zuordnung(f"sensor.e_{wie}", *(() if wie == "ohne_pv" else (inv.id, f"sensor.{wie}")))
        if wie != "ohne_pv":
            await _kanal(db, a.id, key, _pv(0.4, steht_ab=STAND_AB if wie == "null" else None), entitaet=f"sensor.{wie}")
        await _kanal(db, a.id, "basis:einspeisung", lambda t: 0.2 if _tag(t.hour) else 0.0, entitaet=f"sensor.e_{wie}")
        if wie == "nacht":
            await _loeschen(db, a.id, key, lambda t: not 7 <= t.hour < 18)
        elif wie == "abends":
            await _loeschen(db, a.id, key, lambda t: t.hour != 22)
        assert (await _luecken_befunde(db, monkeypatch, a.id)) == ([], []), wie
