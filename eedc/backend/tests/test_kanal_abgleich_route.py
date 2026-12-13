"""Knopf „HA-Spiegel jetzt abgleichen" (MartyBr, simon42 #429) — die Route ruft den Lauf des Nachtjobs.

Nach einer Korrektur in Home Assistant (Einstellungen → Werkzeuge → Statistik → „Summe anpassen") zeigten die
Tages-Kennzahlen bis zum nächsten Konsistenzlauf (02:45) den alten Spiegel. Die Route
``POST /api/energie-profil/{anlage_id}/kanal-abgleich`` ruft dieselbe Funktion wie der Nachtjob
(``kanal/konsistenz.konsistenz_anlage``, über ``konsistenz_alle`` je Anlage), mit ``get_session`` als Sitzungsquelle.

Geprüft: (1) echter Lauf gegen eine verschobene HA-Summe ⇒ Antwort nennt Kanal und erste abweichende Stunde, das
Aktivitätsprotokoll trägt den Lauf in der Sitzung der Route (N-532); ein zweiter Lauf findet nichts mehr.
(2) ohne Spiegel kein HA-Aufruf, ``hat_spiegel: false``. (3) HA nicht erreichbar ⇒ 503. (4) unbekannte Anlage ⇒ 404.

Fixtures wie ``test_kanal_konsistenz.py`` (aus ``test_kanal_nachfuellen.py``).
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from backend.api.routes.energie_profil.repair import kanal_abgleich
from backend.models import Anlage
from backend.models.activity_log import ActivityLog
from backend.models.kanal import ART_SUM, FAMILIE_SPIEGEL, Kanal, KanalQuelle
from backend.services.kanal.konsistenz import KonsistenzErgebnis
from backend.services.kanal.nachfuellen import nachfuellen_spiegel
from backend.tests.test_kanal_konsistenz import _EINSP_MID, _verschiebe
from backend.tests.test_kanal_nachfuellen import (  # noqa: F401 — Fixtures
    JETZT,
    ZEIT,
    _ts,
    datei,
    ha,
)


@pytest.fixture
def _lauf_auf(monkeypatch):
    """Route auf die Test-Datei-DB und den Test-HA-Dienst lenken (dieselben Nähte wie der Nachtjob)."""
    def setze(sitzungen, svc):
        monkeypatch.setattr("backend.core.database.get_session", sitzungen)
        monkeypatch.setattr(
            "backend.services.ha_statistics_service.get_ha_statistics_service", lambda: svc,
        )
    return setze


async def test_abgleich_uebernimmt_eine_ha_korrektur_und_protokolliert(ha, datei, _lauf_auf):
    svc, _reihen = ha
    sitzungen, _pfad, aid, _gid = datei
    await nachfuellen_spiegel(sitzungen, aid, jetzt=JETZT, ha_svc=svc)
    t = _ts(ZEIT + timedelta(days=27, hours=13))
    _verschiebe(svc, _EINSP_MID, t, -480.0)        # HAs „Summe anpassen"
    _lauf_auf(sitzungen, svc)

    async with sitzungen() as db:
        antwort = await kanal_abgleich(aid, db=db)

    assert antwort["hat_spiegel"] is True
    assert antwort["fehler"] == 0
    assert [(k["key"], k["ab_ts"]) for k in antwort["korrigiert"]] == [("basis:einspeisung", t)]
    assert antwort["abschnitte"] >= 1 and antwort["kanaele"] >= 1
    assert "Einspeisung ab" in antwort["meldung"] and "basis:" not in antwort["meldung"]  # Name der Oberfläche (13.12.2026)
    assert "neu gespiegelt" in antwort["meldung"]

    async with sitzungen() as s:
        eintraege = (await s.execute(
            select(ActivityLog).where(ActivityLog.anlage_id == aid, ActivityLog.kategorie == "ha_statistics")
        )).scalars().all()
    assert [e.aktion for e in eintraege] == ["Gespeicherte Stundenwerte von Hand abgeglichen: an Home Assistant angeglichen"]
    assert eintraege[0].erfolg is True

    # Ein zweiter Druck findet nichts mehr — der Lauf ist idempotent wie der Nachtjob.
    async with sitzungen() as db:
        zweit = await kanal_abgleich(aid, db=db)
    assert zweit["korrigiert"] == []
    assert "stimmen mit der HA-Statistik überein" in zweit["meldung"]


async def test_ohne_spiegel_kein_ha_aufruf(db, monkeypatch):
    anlage = Anlage(anlagenname="Standalone", leistung_kwp=5.0)
    db.add(anlage)
    await db.flush()

    async def _nie(*_a, **_k):
        raise AssertionError("ohne Spiegel darf der Lauf nicht starten")

    monkeypatch.setattr("backend.services.kanal.konsistenz.konsistenz_anlage", _nie)
    antwort = await kanal_abgleich(anlage.id, db=db)
    assert antwort["hat_spiegel"] is False
    assert antwort["korrigiert"] == []
    assert "speichert eedc keine Stundenwerte aus Home Assistant" in antwort["meldung"]


async def test_ha_nicht_erreichbar_ist_503(db, monkeypatch):
    anlage = Anlage(anlagenname="Haus", leistung_kwp=5.0)
    db.add(anlage)
    await db.flush()
    kanal = Kanal(anlage_id=anlage.id, key="basis:netzbezug", art=ART_SUM, einheit="kWh")
    db.add(kanal)
    await db.flush()
    db.add(KanalQuelle(kanal_id=kanal.id, gueltig_ab=0, familie=FAMILIE_SPIEGEL, statistic_id="sensor.netz"))
    await db.flush()

    gerufen: list[int] = []

    async def _lauf(_sitzungen, anlage_id, **_k):
        gerufen.append(anlage_id)
        erg = KonsistenzErgebnis(anlage_id)
        erg.zaehle("ha_nicht_erreichbar")
        return erg

    monkeypatch.setattr("backend.services.kanal.konsistenz.konsistenz_anlage", _lauf)
    with pytest.raises(HTTPException) as e:
        await kanal_abgleich(anlage.id, db=db)
    assert e.value.status_code == 503
    assert "nicht erreichbar" in e.value.detail
    assert gerufen == [anlage.id]


async def test_unbekannte_anlage_ist_404(db):
    with pytest.raises(HTTPException) as e:
        await kanal_abgleich(987654, db=db)
    assert e.value.status_code == 404


def test_k13_uebersprungene_abschnitte_zaehlen_nicht_als_gleich():
    """Prüfrunde K13 (6.12.2026): 12 Abschnitte, 8 gleich, 4 nicht verglichen — bis dahin «Alle 12 geprüften … stimmen überein»
    in der Werkbank und «alle Abschnitte stimmen» in der Zeile des Nachtlaufs."""
    from backend.api.routes.energie_profil.repair import _abgleich_meldung
    from backend.services.kanal.konsistenz import _protokoll_aktion, _protokoll_details

    nicht = ("4 Abschnitt(e) nicht verglichen: Home Assistant kennt den Sensor nicht (3); der Sensor führt in Home Assistant "
             "keine Energie-Summe (1).")
    erg = KonsistenzErgebnis(1, kanaele=8, abschnitte=12, gleich=8,
                             uebersprungen={"ha_kennt_sensor_nicht": 3, "ohne_summe": 1})
    assert _abgleich_meldung(erg) == (
        "8 von 12 Abschnitt(en) in 8 Kanal/Kanälen stimmen mit der HA-Statistik überein — nichts zu übernehmen. " + nicht)
    # Dieselbe Zählung in der Zeile des Nachtlaufs (02:45).
    assert _protokoll_aktion(erg) == "Kanalstatistik: Konsistenzlauf — 8 von 12 Abschnitten stimmen mit HA überein"
    assert _protokoll_details(erg) == ("12 Abschnitte in 8 Kanälen geprüft · gleich 8 · korrigiert 0 · gekürzt 0 · Fehler 0 "
                                       + nicht)
    # Gegenprobe: alle gleich — die Sätze wie bisher; eine Kürzung zählt nicht als «nicht verglichen».
    erg = KonsistenzErgebnis(1, kanaele=2, abschnitte=3, gleich=3, uebersprungen={"ha_historie_gekuerzt": 1})
    assert _abgleich_meldung(erg) == ("Alle 3 geprüften Abschnitt(e) in 2 Kanal/Kanälen stimmen mit der HA-Statistik "
                                      "überein — nichts zu übernehmen.")
    assert _protokoll_aktion(erg) == "Kanalstatistik: Konsistenzlauf — alle Abschnitte stimmen mit HA überein"
    assert _protokoll_details(erg) == "3 Abschnitte in 2 Kanälen geprüft · gleich 3 · korrigiert 0 · gekürzt 0 · Fehler 0"


def test_n865_nachholen_steht_in_den_meldungen_und_zaehlt_kanaele():
    """N-865 (Entscheid Gernot 10.12.2026): der Knopf «Aus Home Assistant neu übernehmen» nennt das Nachholen früherer Zeilen
    und zählt Kanäle (Felder), nicht Einträge — gemessen in der Probe: «4 Kanäle ab 26.09. 20:00 korrigiert» für zwei Felder
    (je ein Eintrag Neu-Spiegeln und Nachholen). Dieselbe Lage in «HA-Spiegel jetzt abgleichen» und in der Zeile des
    Nachtlaufs. Gegenprobe im selben Test: ohne Nachholen die Sätze wie bisher; zwei Abschnitte EINES Kanals zählen einmal."""
    from datetime import date, datetime

    from backend.api.routes.energie_profil.repair import _abgleich_meldung, _abgleich_tag_meldung
    from backend.services.kanal.konsistenz import _protokoll_aktion, _protokoll_details

    def ts(*a) -> int:
        return int(datetime(*a).timestamp())

    korr = [{"key": k, "ab_ts": ts(2026, 10, 26, 19), "zeilen": 55} for k in ("basis:einspeisung", "basis:netzbezug")]
    nach = [{"key": k, "ab_ts": ts(2026, 9, 26, 20), "alter_beginn_ts": ts(2026, 10, 26, 19), "zeilen": 720, "tage": 1}
            for k in ("basis:einspeisung", "basis:netzbezug")]
    tag = date(2026, 10, 26)
    abgleich = {"hat_spiegel": True, "korrigiert": korr, "gekuerzt": [], "fehler": 0, "nachgeholt": nach}
    assert _abgleich_tag_meldung(abgleich, tag) == (
        "Statistik aus Home Assistant neu übernommen, 2 Kanäle ab 26.10. 19:00 korrigiert und für 2 Kanäle frühere Werte "
        "ab 26.09.2026 20:00 nachgeholt; Tag 26.10.2026 neu aufgebaut.")
    assert _abgleich_tag_meldung({**abgleich, "korrigiert": []}, tag) == (
        "Statistik aus Home Assistant neu übernommen, für 2 Kanäle frühere Werte ab 26.09.2026 20:00 nachgeholt; "
        "Tag 26.10.2026 neu aufgebaut.")
    # Gegenprobe: ohne Nachholen wie bisher; zwei Abschnitte eines Kanals zählen einmal.
    zwei = [{"key": "basis:einspeisung", "ab_ts": ts(2026, 10, 26, 19), "zeilen": 3},
            {"key": "basis:einspeisung", "ab_ts": ts(2026, 10, 28, 7), "zeilen": 2}]
    assert _abgleich_tag_meldung({**abgleich, "korrigiert": zwei, "nachgeholt": []}, tag) == (
        "Statistik aus Home Assistant neu übernommen, 1 Kanal ab 26.10. 19:00 korrigiert; Tag 26.10.2026 neu aufgebaut.")

    erg = KonsistenzErgebnis(1, kanaele=3, abschnitte=3, gleich=3, nachgeholt=nach)
    # 13.12.2026: der Kanal steht mit dem Namen der Oberfläche da, nicht mit dem internen Schlüssel.
    assert _abgleich_meldung(erg) == (
        "3 von 3 Abschnitt(en) in 3 Kanal/Kanälen stimmen mit der HA-Statistik überein. Frühere Werte aus Home Assistant "
        "nachgeholt: Einspeisung ab 26.09.2026 20:00 (720 Stundenzeile(n)); Netzbezug ab 26.09.2026 20:00 "
        "(720 Stundenzeile(n)).")
    # Ein Gerätekanal mit dem Gerätenamen und dem Label am Typ (Wallbox: «Ladung gesamt»); Gegenprobe: kein interner
    # Schlüssel im Satz.
    from types import SimpleNamespace
    wb = SimpleNamespace(bezeichnung="go-e", typ="wallbox", parameter={})
    korr_inv = [{"key": "inv:2:ladung_kwh", "ab_ts": ts(2026, 10, 26, 19), "zeilen": 3}]
    satz = _abgleich_meldung(KonsistenzErgebnis(1, kanaele=1, abschnitte=1, gleich=0, korrigiert=korr_inv), {"2": wb})
    assert "go-e – Ladung gesamt ab 26.10.2026 19:00 (3 Stundenzeile(n))" in satz
    assert "inv:" not in satz and "basis:" not in _abgleich_meldung(erg)
    assert _protokoll_aktion(erg) == "Gespeicherte Stundenwerte an Home Assistant angeglichen"
    assert _protokoll_details(erg) == "für 2 Kanal/Kanäle frühere Werte aus Home Assistant nachgeholt"
    erg.korrigiert = korr
    assert _protokoll_details(erg) == ("2 Abschnitt(e) ab der ersten Abweichung neu gespiegelt, für 2 Kanal/Kanäle frühere "
                                       "Werte aus Home Assistant nachgeholt")
