"""«Ein Sensor je Feld», L9 — **der Einzug beim Update** (Auftrag `auftrag-bau-ein-sensor-je-feld-2026-11-24.md`, Abschnitt 2):
Proben mit Sprengsatz für die Datenlagen bestehender Anlagen (dritte Gegenprüfung U7) und Vorlage §8 Nr. 7.

**Welt** (Helfer aus ``test_ein_sensor_je_feld_proben.py`` (E), ``…_lagen.py`` (L), ``test_sensorwechsel_wegb_loeschen_proben.py``
(P)): HA-Attrappe (eine Zeile erst nach ihrer Stunde), stehende Uhr, echter Stundenlauf zu :05, Nachtlauf. Wallbox
``inv:2:ladung_kwh``: A = ``sensor.wb`` 1,32 kWh/h (Statistik ab 30.09. 19:00), B = ``sensor.wb_neu`` 1 100 Wh/h (Statistik ab
**T1 = 29.10. 10:00**). Betrieb ab 27.10.; am 01.11. 10:20 entsteht der **Altbestand 4.3.2** von Hand, so wie ihn der Stundenlauf
bis 4.3.2 hinterließ (``tausch_wie_432``: Zuordnung auf B, neue Spiegel-Quelle B ab der nächsten Stunde mit dem Versatz des
Schreibers, Nachfüll-Marke «vorgeschichte_andere_quelle», keine Zeile); Betrieb bis 03.11. 03:00; dann das **Update**
(``einzug_update.migriere`` = die Start-Migration, ohne Home Assistant) und drei Stundenläufe (der Einzug läuft im ersten).
Art ``kanal``: PV, Netzbezug, Einspeisung dazu ⇒ die Sicht liest den Kanal (Kalendertag); ``bestand``: die Tageszeile.

Soll aus der Welt (nach dem Einzug gilt ab T1 der zugeordnete Sensor, die Stunde T1 ohne Sprungmenge, davor eingefroren):
Kanal-Tag 27./28.10. 24 × 1,32 = **31,68**, 29.10. 10 × 1,32 + 14 × 1,1 = **28,6** (Tageszeile 11 × 1,32 + 13 × 1,1 =
**28,82**), ab 30.10. 24 × 1,1 = **26,4**. Altbestand vorher: 29.–31.10. 31,68 (A), 01.11. 10 × 1,32 + 14 × 1,1 = 28,6.
Sprengsatz je Lage: die Migration legt für die Lage keinen Lauf an (bzw. die Regel der Lage ist aus) ⇒ die Zahl des Altbestands.

Die Datei liest keine Wanduhr und läuft mit ``TZ=Europe/Berlin``, ``TZ=UTC`` und ``TZ=Pacific/Auckland``.

Schwesterdateien: test_ein_sensor_je_feld_proben.py, …_lagen.py, …_halte.py (Abschnitt 1); test_sensorwechsel_u2a2_proben.py,
test_sensorwechsel_labk_proben.py (offene Zeilen aus 4.3.2, H5).
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm.attributes import flag_modified

import backend.tests.test_ein_sensor_je_feld_lagen as L
import backend.tests.test_ein_sensor_je_feld_proben as E
import backend.tests.test_sensorwechsel_wegb_loeschen_proben as P
from backend.tests.test_sensorwechsel_wegb_loeschen_proben import stehende_uhr  # noqa: F401

WB, WB_NEU, KEY, HIST, T1 = E.WB, E.WB_NEU, E.KEY, E.HIST, E.T1
D27, D28, D29, D30, D31, N01 = L.D27, L.D28, L.D29, L.D30, L.D31, L.N01
N02 = date(2026, 11, 2)
TAGE = [D27, D28, D29, D30, D31, N01, N02]
NACH = E.ENDE + timedelta(hours=3)
GAS_A, GAS_B, GAS_KEY = "sensor.gas_a", "sensor.gas_b", "inv:9:zaehlerstand"
SERIEN = {WB: (HIST, lambda _e: 1.32), WB_NEU: (P.ep(T1), lambda _e: 1100.0)}


# ── Helfer ───────────────────────────────────────────────────────────────────────────────────────────────────────────

async def _kanal_id(w, key: str = KEY) -> int:
    kid = (await w.db.execute(text("select id from kanal where key=:k"), {"k": key})).scalar_one()
    await w.db.rollback()
    return kid


async def tausch_wie_432(w, eid: str, *, key: str = KEY, feld: tuple = ("2", "ladung_kwh"), art: str = "sum",
                         faktor: float = 0.001) -> int:
    """Der Altbestand bis 4.3.2: die Zuordnung zeigt auf ``eid``, der Stundenlauf legte ab der nächsten Stunde eine neue
    Spiegel-Quelle mit dem Versatz des Schreibers an (keine Zeile), das Nachfüllen hinterließ «vorgeschichte_andere_quelle».
    Returns ``gueltig_ab`` der neuen Quelle."""
    from backend.models.kanal import FAMILIE_SPIEGEL, KanalNachfuellung, KanalQuelle
    from backend.services.kanal.schreiber import versatz

    kid = await _kanal_id(w, key)
    spalte = "sum" if art == "sum" else "state"
    t, wert = (await w.db.execute(text(
        f"select s.start_ts, s.{spalte} + coalesce((select q.\"offset\" from kanal_quelle q where q.kanal_id=s.kanal_id and "
        f"q.gueltig_ab<=s.start_ts order by q.gueltig_ab desc limit 1), 0) from kanal_statistik s where s.kanal_id=:k and "
        f"s.{spalte} is not null order by s.start_ts desc limit 1"), {"k": kid})).one()
    await w.db.rollback()
    erste = w.svc.get_stundenzeile_bis(eid, float(t + 3600)) or {}
    off = await versatz(w.svc, art, float(wert), eid, int(t), faktor,
                        {"sum": None if erste.get("sum") is None else erste["sum"] * faktor,
                         "state": None if erste.get("state") is None else erste["state"] * faktor})
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"][feld[0]]["felder"][feld[1]] = {"strategie": "sensor", "sensor_id": eid}
    flag_modified(a, "sensor_mapping")
    w.db.add(KanalQuelle(kanal_id=kid, gueltig_ab=int(t) + 3600, familie=FAMILIE_SPIEGEL, statistic_id=eid, offset=off))
    await w.db.merge(KanalNachfuellung(kanal_id=kid, statistic_id=eid, abgeschlossen_ts=int(t) + 3600,
                                       ergebnis={"zeilen": 0, "grund": "vorgeschichte_andere_quelle"}))
    await w.db.commit()
    P.frisch(w)
    return int(t) + 3600


async def altbestand(db, monkeypatch, tmp_path, art: str = "kanal", *, serien: dict | None = None, vor=None, tausch=True,
                     nach=None):
    """Betrieb bis 01.11. 10:00, ``vor(w)``, der Tausch wie bis 4.3.2 auf B, Betrieb bis 03.11. 03:00, ``nach(w)``; gesichert."""
    w = await L.grundwelt(db, monkeypatch, tmp_path, art, serien or SERIEN)
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    w.ha_bis(P.ep(E.WECHSEL.replace(minute=0)) - P.STUNDE)
    if vor is not None:
        await vor(w)
    if tausch:
        await tausch_wie_432(w, WB_NEU)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    if nach is not None:
        await nach(w)
    P.UHR.stelle(E.JETZT)
    await L.sichere(w)
    return w


async def update(w, *, stunden: int = 3) -> dict:
    """Das Update: die Start-Migration (``_apply_once`` committet), danach ``stunden`` Stundenläufe."""
    from backend.services.zuordnung_wechsel.einzug_update import migriere

    async with w.sitzungen() as s:
        erg = await migriere(s)
        await s.commit()
    P.frisch(w)
    if stunden:
        await P.betrieb_bis(w, E.ENDE + timedelta(hours=1), E.ENDE + timedelta(hours=stunden))
    await P.laeufe()
    P.frisch(w)
    P.UHR.stelle(NACH + timedelta(minutes=20))
    return erg


async def stand(w, key: str = KEY) -> dict:
    """Quellen ``(familie, statistic_id, gueltig_ab, verworfen?)``, gültige Zeilen ``(ab_ts, Art davor, ansatz)``, Läufe
    ``(status, anlass)`` und die Sicht je Tag."""
    q = await L.abfrage(w, "select q.familie, q.statistic_id, q.gueltig_ab, q.verworfen_ts is not null from kanal_quelle q join "
                           "kanal k on k.id=q.kanal_id where k.key=:k order by q.gueltig_ab", k=key)
    z = await L.abfrage(w, "select ab_ts, json_extract(vorher,'$.art'), ansatz from zuordnung_wechsel where sensor_key=:k and "
                           "aufgehoben_durch is null order by ab_ts", k=key)
    return {"quellen": [(f, s, datetime.fromtimestamp(g), v) for f, s, g, v in q],
            "zeilen": [(str(a)[:16], art, an) for a, art, an in z],
            "laeufe": sorted((x["status"], x["fuellen"].get("anlass")) for x in await L.laeufe_einzug(w)),
            "tage": await L.tage(w, TAGE) if key == KEY else None}


async def sprengsatz(w, monkeypatch, gruende=None, ziel: dict | None = None) -> dict:
    """Das Update mit dem Sprengsatz: die Migration erkennt die Lage nicht (``_gruende`` ⇒ ``gruende`` oder keiner) bzw. ein
    Teil ``ziel`` (``{(modul, name): wert}``) ist ersetzt; danach der gesicherte Stand zurück."""
    from backend.services.zuordnung_wechsel import einzug_update

    with monkeypatch.context() as m:
        if gruende is not None or not ziel:
            m.setattr(einzug_update, "_gruende", gruende or (lambda *_a: []))
        for (modul, name), wert in (ziel or {}).items():
            m.setattr(modul, name, wert)
        await update(w)
        out = await stand(w)
    await L.zurueck(w, E.JETZT)
    return out


SOLL_KANAL = {D27: 31.68, D28: 31.68, D29: 28.6, D30: 26.4, D31: 26.4, N01: 26.4, N02: 26.4}
VORHER_KANAL = {D27: 31.68, D28: 31.68, D29: 31.68, D30: 31.68, D31: 31.68, N01: 28.6, N02: 26.4}


# ── 1. Tausch ohne Zeile (Produktiv-Kopie: Wallbox) ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("art", ["kanal", "bestand"])
async def test_1_tausch_ohne_zeile(db, monkeypatch, stehende_uhr, tmp_path, art):  # noqa: F811
    """Kanal A → B ohne Zeile. Vorher die Zahlen des Altbestands; während der Lauf offen ist (Migration angelegt, HA nicht
    erreichbar) dieselben — nie «—»; nach dem Einzug: Quellen ``eingefroren:sensor.wb`` → B ab T1, eine Zeile «eingefroren» ab
    T1 + 1 h, Soll je Tag; ein Lauf (Anlass ``update``), Protokoll mit Sicherung; ein zweites Update ändert nichts.
    Sprengsatz: keine Erkennung ⇒ 30.10. 31,68 (Altbestand)."""
    from backend.services.zuordnung_wechsel import korrektur_lauf

    w = await altbestand(db, monkeypatch, tmp_path, art)
    vorher = await stand(w)
    # Altbestand an Tagen aus der Tageszeile: bis 4.3.2 bildete der Tagesweg ohne Zeile den Tag aus dem heutigen Sensor (B) ⇒
    # der 01.11. (nach dem Tausch gebildet) 24 × 1,1 = 26,4; die Tage davor wurden vor dem Tausch gebildet (A).
    soll_vor = dict(VORHER_KANAL) if art == "kanal" else {**VORHER_KANAL, N01: 26.4}
    soll = dict(SOLL_KANAL) if art == "kanal" else {**SOLL_KANAL, D29: 28.82}
    assert vorher["tage"] == soll_vor and vorher["laeufe"] == [] and vorher["zeilen"] == []
    x = await sprengsatz(w, monkeypatch)
    assert x["tage"][D30] == 31.68 and x["laeufe"] == []
    # Migration, dann ein Versuch ohne Home Assistant: der Lauf bleibt offen, die Sicht zeigt den Stand davor
    erg = await update(w, stunden=0)
    assert erg == {"laeufe": 1, "offen_geschlossen": 0}
    lauf = (await L.abfrage(w, "select substr(key, 16) from settings where key like 'korrektur_lauf:%'"))[0][0]
    with monkeypatch.context() as m:
        m.setattr(type(w.svc), "is_available", property(lambda _s: False))
        await korrektur_lauf.tage_neu_bilden(w.sitzungen, lauf)
    P.frisch(w)
    offen = await stand(w)
    assert offen["laeufe"] == [("laeuft", "update")] and offen["tage"] == soll_vor
    await P.betrieb_bis(w, E.ENDE + timedelta(hours=1), NACH)
    await P.laeufe()
    P.frisch(w)
    nach = await stand(w)
    assert nach["laeufe"] == [("fertig", "update")]
    assert [(f, s) for f, s, _g, _v in nach["quellen"]] == [("eingefroren", "eingefroren:" + WB), ("spiegel", WB_NEU)]
    assert nach["quellen"][1][2] == T1 and nach["zeilen"] == [("2026-10-29 11:00", "eingefroren", "schnitt")]
    assert nach["tage"] == soll
    werte = await L.kanal_werte(w)                       # keine Lücke: jede Stunde ab dem ersten Wert bis zum letzten Lauf
    assert sorted(werte) == list(range(min(werte), max(werte) + 1, 3600))
    assert P.r3(werte[P.ep(T1)] - werte[P.ep(T1) - 3600]) == 1.1      # Stunde T1 ohne Sprungmenge
    prot = await L.abfrage(w, "select aktion, details from activity_log where kategorie='sensorwechsel' order by id")
    # Abschnitt 4a (H47): Anwender-Sprache (bis dahin «Einzug beim Update angelegt» / «… fertig» mit Kennung).
    assert [a for a, _d in prot] == ["Update: Werte der zugeordneten Sensoren werden übernommen",
                                     "Update: Werte des zugeordneten Sensors übernommen"]
    assert "inv:" not in prot[0][1] + prot[1][1], prot
    assert "sicherung-sensoruebernahme" in prot[1][1] and (tmp_path / "sicherung-sensoruebernahme").is_dir()
    from backend.services.zuordnung_wechsel.einzug_update import felder
    async with w.sitzungen() as s:
        assert await felder(s) == []                 # ein zweites Update fände nichts
    assert (await update(w, stunden=0))["laeufe"] == 0 and (await stand(w))["tage"] == soll


# ── 2. Mitschrift vor dem Spiegel (Lab inv:50, inv:58) ──────────────────────────────────────────────────────────────

async def _nur_mitschrift(w) -> None:
    from backend.services.kanal.nachfuellen import nachfuellen_eigene_summe

    kid = await _kanal_id(w)
    for t in ("kanal_statistik", "kanal_quelle", "kanal_nachfuellung"):
        await w.db.execute(text(f"delete from {t} where kanal_id=:i"), {"i": kid})
    await w.db.commit()
    P.frisch(w)
    await nachfuellen_eigene_summe(w.sitzungen, w.a.id, jetzt=P._FDT.now(), nur_vorhandene=True)
    P.frisch(w)


async def test_2_mitschrift_vor_dem_spiegel(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Der Kanal trägt die Mitschrift ``sensor_snapshots:`` und ab dem Tausch B (ohne Zeile). Soll: die Mitschrift vor T1 bleibt
    eingefroren (``eingefroren:sensor_snapshots:…``), ab T1 B, Tage wie Lage 1. Sprengsatz: die Erkennung zählt nur
    Spiegel-Quellen ⇒ kein Lauf ⇒ 30.10. 31,68."""
    from backend.services.zuordnung_wechsel import einzug_update

    w = await altbestand(db, monkeypatch, tmp_path, vor=_nur_mitschrift)
    vorher = await stand(w)
    assert [f for f, *_r in vorher["quellen"]] == ["mitschrift", "spiegel"] and vorher["tage"][D30] == 31.68
    echt = einzug_update._gruende
    x = await sprengsatz(w, monkeypatch, lambda e, qs, zs: echt(e, [q for q in qs if q.familie == "spiegel"], zs))
    assert x["laeufe"] == [] and x["tage"][D30] == 31.68
    await update(w)
    nach = await stand(w)
    assert [(f, s) for f, s, _g, _v in nach["quellen"]] == [("eingefroren", "eingefroren:sensor_snapshots:" + KEY),
                                                           ("spiegel", WB_NEU)]
    assert nach["zeilen"] == [("2026-10-29 11:00", "eingefroren", "schnitt")] and nach["tage"] == SOLL_KANAL


# ── 3. Zeilen aus Zwischenständen (Lab: altbestand/nachtrag) ────────────────────────────────────────────────────────

async def _zwischenstaende(w) -> None:
    from backend.models.zuordnung_wechsel import ZuordnungWechsel as Z

    qa, qb = {"art": "ha", "entity_id": WB}, {"art": "ha", "entity_id": WB_NEU}
    w.db.add(Z(anlage_id=w.a.id, sensor_key=KEY, erklaert_ts=datetime(2026, 10, 28, 11, 30), ab_ts=datetime(2026, 10, 28, 12),
               vorher={"art": "mqtt", "mqtt_key": "inv/2/ladung_kwh"}, nachher=qa, grund="fortsetzung", herkunft="altbestand"))
    w.db.add(Z(anlage_id=w.a.id, sensor_key=KEY, erklaert_ts=datetime(2026, 11, 1, 10, 20), ab_ts=datetime(2026, 11, 1, 11),
               vorher=qa, nachher=qb, grund="fortsetzung", herkunft="nachtrag"))
    await w.db.commit()


async def test_3_zeilen_aus_zwischenstaenden(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Zwei Zeilen aus Zwischenständen (``altbestand`` 28.10. 12:00 MQTT → A, ``nachtrag`` 01.11. 11:00 A → B). Soll: die frühere
    eingefroren (Rand und Naht bleiben), die spätere durch den Einzug aufgehoben ⇒ gültig 28.10. 12:00 und 29.10. 11:00, beide
    «eingefroren»; Tage wie Lage 1. Sprengsatz: kein Lauf ⇒ beide Zeilen gültig, Art davor ``mqtt``/``ha``."""
    w = await altbestand(db, monkeypatch, tmp_path, nach=_zwischenstaende)
    x = await sprengsatz(w, monkeypatch)
    assert [(a, art) for a, art, _an in x["zeilen"]] == [("2026-10-28 12:00", "mqtt"), ("2026-11-01 11:00", "ha")]
    await update(w)
    nach = await stand(w)
    assert [(a, art) for a, art, _an in nach["zeilen"]] == [("2026-10-28 12:00", "eingefroren"),
                                                           ("2026-10-29 11:00", "eingefroren")]
    assert nach["tage"] == SOLL_KANAL


# ── 4. A → B → A in einer Stunde (Lab inv:50) ───────────────────────────────────────────────────────────────────────

async def _hin_und_zurueck(w) -> None:
    from backend.models.zuordnung_wechsel import ZuordnungWechsel as Z

    qa, qb = {"art": "ha", "entity_id": WB}, {"art": "ha", "entity_id": WB_NEU}
    for erkl, v, n in ((datetime(2026, 11, 1, 10, 5), qa, qb), (datetime(2026, 11, 1, 10, 15), qb, qa)):
        w.db.add(Z(anlage_id=w.a.id, sensor_key=KEY, erklaert_ts=erkl, ab_ts=datetime(2026, 11, 1, 11), vorher=v, nachher=n,
                   grund="fortsetzung", herkunft="wechsel"))
    await w.db.commit()


async def test_4_a_b_a_in_einer_stunde(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """A → B → A innerhalb von 01.11. 10:00–11:00, der Kanal trägt nur A, zwei gültige Zeilen. Soll (§6 Nr. 9, H4): T1 von A =
    seine erste Zeile ⇒ keine Werte davor ⇒ beide Zeilen aufgehoben, keine Einzugs-Zeile, Kanal und Tage unverändert 31,68.
    Sprengsatz: kein Lauf ⇒ zwei gültige Zeilen."""
    w = await altbestand(db, monkeypatch, tmp_path, tausch=False, vor=_hin_und_zurueck)
    vorher = await stand(w)
    assert len(vorher["zeilen"]) == 2
    assert len((await sprengsatz(w, monkeypatch))["zeilen"]) == 2
    await update(w)
    nach = await stand(w)
    assert nach["zeilen"] == [] and nach["laeufe"] == [("fertig", "update")]
    assert [(f, s) for f, s, _g, _v in nach["quellen"]] == [("spiegel", WB)]
    assert nach["tage"] == {d: 31.68 for d in TAGE}


# ── 5. Marken ``verworfen_ts`` (Lab inv:57/59/64): innerhalb der Statistik ohne Wirkung, davor bleiben ─────────────────

async def _verworfen_vor_0211(w) -> None:
    """Die Werkbank bis 4.3.2 «Werte eines Felds vor einem Zeitpunkt verwerfen» an 02.11. 12:00 (innerhalb der Statistik von B;
    seit E1 abgelehnt, deshalb über ihren Baustein ``feld_loeschen.loesche_vor(teilen=True)``): Quelle B bei t geteilt, alle
    Quellen vor t markiert, Kanalzeilen, Stände und der Feld-Schlüssel der Tage vor t gelöscht, Tage neu gebildet."""
    from backend.services import feld_loeschen
    from backend.services.zuordnung_wechsel import korrektur_lauf

    P.frisch(w)
    # Die Welt bildet den Stand nach, den die Werkbank bis 4.3.2 hinterließ: sie bildete nur Tage mit einem Schlüssel des Felds
    # neu, keine Kanal-Tage (die bildet ``feld_loeschen.tage_neu`` erst seit Nachtrag N9 neu, ``_kanal_tage_ohne_geteilte``) —
    # ohne diese Nachbildung läse der heutige Neuaufbau den 30.10. wieder aus Home Assistant, ein Stand, den es nie gab
    # (Entscheid Master H-N10-5: die Welt wird berichtigt, nicht die Erwartung).
    async def _wie_432(*_a, **_k):
        return set()
    with pytest.MonkeyPatch.context() as m:
        m.setattr(feld_loeschen, "_kanal_tage_ohne_geteilte", _wie_432)
        g = await feld_loeschen.loesche_vor(w.db, await P.anlage(w), KEY, datetime(2026, 11, 2, 12), auch_abschluss=True,
                                           zum_platzhalter=False, jetzt=E.JETZT, teilen=True)
    lauf = await feld_loeschen.lauf_anlegen(w.db, w.a.id, g, mit_ha=False, jetzt=E.JETZT)
    await w.db.commit()
    P.frisch(w)
    await korrektur_lauf.tage_neu_bilden(w.sitzungen, lauf)
    P.frisch(w)


@pytest.mark.parametrize("teil", ["marken", "tag_von_t1"])
async def test_5_marken_verworfen(db, monkeypatch, stehende_uhr, tmp_path, teil):  # noqa: F811
    """Marke an A (vor T1) und an B (innerhalb der Statistik von B), alle Werte vor 02.11. 12:00 verworfen ⇒ das Feld hat keine
    Werte vor T1 (H4). Soll (E1, Entscheid H13 (a)): der Sensor gilt für alle Zeit — die verworfenen Quellen vor T1 entfallen,
    eine Quelle B ab T1; die Tage vor T1 zeigen vor und nach dem Einzug dasselbe (27./28.10. «—»), der Daten-Checker nennt für
    sie keinen neuen Befund (kein ``tage_ohne_kanal_deckung``); ab T1 zieht B ein (30.10.–02.11. 26,4), die Marke an B innerhalb
    der Statistik ist ohne Wirkung. Sprengsatz: kein Lauf ⇒ 30.10. «—». ``tag_von_t1``: der 29.10. wie Home Assistant — B ab dem
    Beginn seiner Statistik, 14 × 1,1 = 15,4 (Anfangsstand 0); Sprengsatz: die verworfenen Quellen bleiben (vor H13) ⇒ 14,3."""
    from backend.services.zuordnung_wechsel import einzug

    w = await altbestand(db, monkeypatch, tmp_path, nach=_verworfen_vor_0211)
    vorher = await stand(w)
    befunde_vorher = await P.befunde(w)
    assert vorher["tage"][D30] is None and [v for *_r, v in vorher["quellen"]] == [True, True, False]
    if teil == "marken":
        assert (await sprengsatz(w, monkeypatch))["tage"][D30] is None
    else:
        echt = einzug._schreibe

        async def quellen_bleiben(db_, anlage_id, key, kanal, eid, t1, neue, versatz, davor, jetzt, *rest):
            from sqlalchemy import update as upd

            from backend.models.kanal import KanalQuelle
            vor = (await db_.execute(text("select gueltig_ab, familie, statistic_id, \"offset\", verworfen_ts from kanal_quelle "
                                          "where kanal_id=:k and gueltig_ab<:t and verworfen_ts is not null"),
                                     {"k": kanal.id, "t": t1})).all()
            erg = await echt(db_, anlage_id, key, kanal, eid, t1, neue, versatz, davor, jetzt, *rest)   # N6: + Zahl der Tage
            for g, f, sid, o, v in vor:
                db_.add(KanalQuelle(kanal_id=kanal.id, gueltig_ab=g, familie=f, statistic_id=sid, offset=o, verworfen_ts=v))
            await db_.flush()
            del upd
            return erg
        x = await sprengsatz(w, monkeypatch, None, {(einzug, "_schreibe"): quellen_bleiben})
        assert x["tage"][D29] == 14.3
    await update(w)
    nach = await stand(w)
    if teil == "tag_von_t1":
        ha = round(sum(1.1 for _h in range(10, 24)), 6)
        assert nach["tage"][D29] == ha == 15.4
        return
    assert [(f, s, v) for f, s, _g, v in nach["quellen"]] == [("spiegel", WB_NEU, False)]
    assert nach["quellen"][0][2] == T1 and nach["zeilen"] == []
    assert {d: nach["tage"][d] for d in (D27, D28)} == {d: vorher["tage"][d] for d in (D27, D28)} == {D27: None, D28: None}
    assert {d: nach["tage"][d] for d in (D30, D31, N01, N02)} == {D30: 26.4, D31: 26.4, N01: 26.4, N02: 26.4}
    befunde_nach = await P.befunde(w)
    neu = {(c, x) for c, xs in befunde_nach.items() for x in xs} - {(c, x) for c, xs in befunde_vorher.items() for x in xs}
    assert "tage_ohne_kanal_deckung" not in befunde_nach or "tage_ohne_kanal_deckung" in befunde_vorher
    assert not [(c, x) for c, x in neu if any(t in x for t in ("27.10.", "28.10.", "2026-10-27", "2026-10-28"))], neu


# ── 6. Derselbe Sensor in mehreren Abschnitten (Lab inv:42) ─────────────────────────────────────────────────────────

async def test_6_derselbe_sensor_in_mehreren_abschnitten(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """A bis 31.10. 10:00, B (ohne Zeile) bis 01.11. 10:00, wieder A (ohne Zeile). Soll (§6 Nr. 9): A gilt ab seiner ersten Zeile
    durchgehend ⇒ eine Quelle A, alle Tage 31,68. Sprengsatz: kein Lauf ⇒ 31.10. 10 × 1,32 + 14 × 1,1 = 28,6."""

    w = await L.grundwelt(db, monkeypatch, tmp_path, "kanal", SERIEN)
    await P.betrieb_bis(w, P.START, datetime(2026, 10, 31, 10))
    P.UHR.stelle(datetime(2026, 10, 31, 10, 20))
    w.ha_bis(P.ep(datetime(2026, 10, 31, 9)))
    await tausch_wie_432(w, WB_NEU)
    await P.betrieb_bis(w, datetime(2026, 10, 31, 11), E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    w.ha_bis(P.ep(E.WECHSEL.replace(minute=0)) - P.STUNDE)
    await tausch_wie_432(w, WB, faktor=1.0)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    P.UHR.stelle(E.JETZT)
    await L.sichere(w)
    vorher = await stand(w)
    assert [s for _f, s, _g, _v in vorher["quellen"]] == [WB, WB_NEU, WB] and vorher["tage"][D31] == 28.6
    assert (await sprengsatz(w, monkeypatch))["tage"][D31] == 28.6
    await update(w)
    nach = await stand(w)
    assert [(f, s) for f, s, _g, _v in nach["quellen"]] == [("spiegel", WB)] and nach["zeilen"] == []
    assert nach["tage"] == {d: 31.68 for d in TAGE}


# ── 7. Wiederverwendeter Sensor (Lab inv:42 / inv:52) ───────────────────────────────────────────────────────────────

async def test_7_wiederverwendeter_sensor(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Die Wallbox wird auf den Sensor der Kontroll-PV (``sensor.pv_kontrolle``, 2,0 kWh/h, Statistik ab 30.09. 19:00, zugleich
    dem Feld ``inv:3`` zugeordnet) getauscht. Soll (§6 Nr. 3: beim Update zieht seine Vorgeschichte ein; die Warnung ist L6,
    Abschnitt 4): T1 = seine erste Zeile = die erste der Wallbox ⇒ keine Werte davor, die Wallbox zeigt an jedem Tag 48,0 —
    dieselbe Statistik in zwei Feldern; das andere Feld bleibt 48,0. Sprengsatz: kein Lauf ⇒ 30.10. 31,68."""
    pvc = P.PVC

    async def zweites_feld(w):
        a = await P.anlage(w)
        a.sensor_mapping["investitionen"]["3"] = {"felder": {"pv_erzeugung_kwh": {"strategie": "sensor", "sensor_id": pvc}}}
        flag_modified(a, "sensor_mapping")
        await w.db.commit()

    w = await L.grundwelt(db, monkeypatch, tmp_path, "kanal", {**SERIEN, pvc: (HIST, lambda _e: 2.0)})
    await zweites_feld(w)
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    w.ha_bis(P.ep(E.WECHSEL.replace(minute=0)) - P.STUNDE)
    await tausch_wie_432(w, pvc, faktor=1.0)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    P.UHR.stelle(E.JETZT)
    await L.sichere(w)
    pv3 = (await E.sicht(w, D30)).get("pv_3")
    assert (await stand(w))["tage"][D30] == 31.68 and pv3 == 48.0
    assert (await sprengsatz(w, monkeypatch))["tage"][D30] == 31.68
    await update(w)
    nach = await stand(w)
    assert [(f, s) for f, s, _g, _v in nach["quellen"]] == [("spiegel", pvc)] and nach["zeilen"] == []
    assert nach["tage"] == {d: 48.0 for d in TAGE} and (await E.sicht(w, D30)).get("pv_3") == 48.0


# ── 8. Stand-Feld (Lab inv:53/54, ``zaehlerstand``) ─────────────────────────────────────────────────────────────────

async def _stand_kanal(w) -> dict[int, float]:
    qs = sorted((g, o or 0.0) for _f, _s, g, o in await L.abfrage(
        w, "select q.familie, q.statistic_id, q.gueltig_ab, q.\"offset\" from kanal_quelle q join kanal k on k.id=q.kanal_id "
           "where k.key=:k", k=GAS_KEY))
    rows = await L.abfrage(w, "select s.start_ts, s.state from kanal_statistik s join kanal k on k.id=s.kanal_id where k.key=:k "
                              "and s.state is not null order by s.start_ts", k=GAS_KEY)
    return {t: round(s + next((o for g, o in reversed(qs) if g <= t), 0.0), 6) for t, s in rows}


async def test_8_stand_feld(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Gaszähler ``inv:9:zaehlerstand`` (Kanal-Art ``stand``): A 0,5/h ab 30.09. 19:00, B 0,4/h ab T1, Tausch ohne Zeile am
    01.11. Soll (L2): die Stunde T1 ohne Sprungmenge — Kanal-Zuwachs T1 = 0 (der erste Stand von B ist der Nullpunkt), danach
    0,4 je Stunde; vor T1 0,5 je Stunde unverändert. Sprengsatz: kein Lauf ⇒ Zuwachs T1 = 0,5 (A)."""
    from backend.models.investition import Investition

    w = await L.grundwelt(db, monkeypatch, tmp_path, "kanal", {**SERIEN, GAS_A: (HIST, lambda _e: 0.5),
                                                               GAS_B: (P.ep(T1), lambda _e: 0.4)})
    db.add(Investition(id=9, anlage_id=w.a.id, typ="sonstiges", bezeichnung="Gas", parameter={},
                       anschaffungsdatum=date(2024, 1, 1)))
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["9"] = {"felder": {"zaehlerstand": {"strategie": "sensor", "sensor_id": GAS_A}}}
    flag_modified(a, "sensor_mapping")
    await db.commit()
    await P.betrieb_bis(w, P.START, E.WECHSEL.replace(minute=0))
    P.UHR.stelle(E.WECHSEL)
    w.ha_bis(P.ep(E.WECHSEL.replace(minute=0)) - P.STUNDE)
    await tausch_wie_432(w, GAS_B, key=GAS_KEY, feld=("9", "zaehlerstand"), art="stand", faktor=1.0)
    await P.betrieb_bis(w, E.WECHSEL.replace(minute=0) + timedelta(hours=1), E.ENDE)
    P.UHR.stelle(E.JETZT)
    await L.sichere(w)
    t1 = P.ep(T1)

    def zuwachs(k):
        return [P.r3(k[t] - k[t - 3600]) for t in (t1 - 3600, t1, t1 + 3600)]
    assert zuwachs(await _stand_kanal(w)) == [0.5, 0.5, 0.5]
    from backend.services.zuordnung_wechsel import einzug_update
    with monkeypatch.context() as m:
        m.setattr(einzug_update, "_gruende", lambda *_a: [])
        await update(w)
        assert zuwachs(await _stand_kanal(w)) == [0.5, 0.5, 0.5]
    await L.zurueck(w, E.JETZT)
    await update(w)
    nach = await stand(w, GAS_KEY)
    assert [(f, s) for f, s, _g, _v in nach["quellen"]] == [("eingefroren", "eingefroren:" + GAS_A), ("spiegel", GAS_B)]
    assert nach["zeilen"] == [("2026-10-29 11:00", "eingefroren", "schnitt")]
    assert zuwachs(await _stand_kanal(w)) == [0.5, 0.0, 0.4]


# ── 9. Offene Zeile aus 4.3.2 (H5 = (b)) ────────────────────────────────────────────────────────────────────────────

async def test_9_offene_zeile_vor_t1(db, monkeypatch, stehende_uhr, tmp_path):  # noqa: F811
    """Altbestand 4.3.2: «bleiben» auf B am 28.10. 12:20 (bevor HA B führt), die Zeile blieb ``offen`` (ab 13:00), der Stundenlauf
    ließ den Schlüssel aus. Soll (H5 (b)): das Update führt sie über den Einzug — die offene Zeile zum zugeordneten Sensor ist
    derselbe Übergang und wird aufgehoben, eine gültige Zeile ab T1 + 1 h, ab T1 B; vor T1 A bis zur letzten Stunde, die eedc
    schrieb (28.10. 12:00) — keine weitere Lücke. Sprengsatz: die offene Zeile wird wie eine frühere eingefroren ⇒ zwei gültige
    Zeilen (eine davon ohne Rand)."""
    from backend.models.zuordnung_wechsel import ANSATZ_OFFEN, ZuordnungWechsel as Z
    from backend.services.zuordnung_wechsel import einzug

    klick = datetime(2026, 10, 28, 12, 20)
    w = await L.grundwelt(db, monkeypatch, tmp_path, "kanal", SERIEN)
    await P.betrieb_bis(w, P.START, klick.replace(minute=0))
    P.UHR.stelle(klick)
    w.ha_bis(P.ep(klick.replace(minute=0)) - P.STUNDE)
    from backend.models.kanal import KanalNachfuellung

    kid = await _kanal_id(w)
    a = await P.anlage(w)
    a.sensor_mapping["investitionen"]["2"]["felder"]["ladung_kwh"] = {"strategie": "sensor", "sensor_id": WB_NEU}
    flag_modified(a, "sensor_mapping")
    await w.db.merge(KanalNachfuellung(kanal_id=kid, statistic_id=WB_NEU, abgeschlossen_ts=P.ep(klick),
                                       ergebnis={"zeilen": 0, "grund": "vorgeschichte_andere_quelle"}))     # wie bis 4.3.2
    w.db.add(Z(anlage_id=w.a.id, sensor_key=KEY, erklaert_ts=klick, ab_ts=datetime(2026, 10, 28, 13),
               vorher={"art": "ha", "entity_id": WB}, nachher={"art": "ha", "entity_id": WB_NEU}, grund="fortsetzung",
               herkunft="wechsel", ansatz=ANSATZ_OFFEN))
    await w.db.commit()
    echt = einzug.offene_schluessel

    async def wie_432(db_, anlage_id):            # bis 4.3.2: der Stundenlauf spiegelte einen Schlüssel mit offener Zeile nicht
        return (await echt(db_, anlage_id)) | {KEY}
    with monkeypatch.context() as m:
        m.setattr(einzug, "offene_schluessel", wie_432)
        await P.betrieb_bis(w, klick.replace(minute=0) + timedelta(hours=1), E.ENDE)
    P.UHR.stelle(E.JETZT)
    await L.sichere(w)
    assert (await stand(w))["zeilen"] == [("2026-10-28 13:00", "ha", "offen")]
    x = await sprengsatz(w, monkeypatch, None, {(einzug, "_offen_zu"): lambda *_a: False})
    assert [(z, art) for z, art, _an in x["zeilen"]] == [("2026-10-28 13:00", "eingefroren"), ("2026-10-29 11:00", "eingefroren")]
    await update(w)
    nach = await stand(w)
    assert nach["zeilen"] == [("2026-10-29 11:00", "eingefroren", "schnitt")] and nach["laeufe"] == [("fertig", "update")]
    assert [(f, s) for f, s, _g, _v in nach["quellen"]] == [("eingefroren", "eingefroren:" + WB), ("spiegel", WB_NEU)]
    werte = await L.kanal_werte(w)
    luecke = [datetime.fromtimestamp(t) for t in range(min(werte), max(werte), 3600) if t not in werte]
    assert luecke == [datetime(2026, 10, 28, 12) + timedelta(hours=h) for h in range(22)]   # 28.10. 12:00 … 29.10. 09:00
    # 28.10.: A bis zur letzten Stunde, die eedc schrieb (12 × 1,32); 29.10.: B ab T1 (14 × 1,1, die Stunde T1 mit Zuwachs); die
    # Lücke dazwischen stammt aus 4.3.2 (zugeordnet war B, das HA erst ab T1 führt; A liest kein Lauf, M3) — der Einzug macht
    # sie nicht größer.
    assert nach["tage"] == {D27: 31.68, D28: 15.84, D29: 15.4, D30: 26.4, D31: 26.4, N01: 26.4, N02: 26.4}


# ── §8 Nr. 7: Ablauf — HA beim Start weg, Abbruch nach dem Kanal-Schritt, zweiter Start, Stundenlauf dazwischen ─────────

@pytest.mark.parametrize("abbruch", ["nach_tage_vermerk", "vor_tage_vermerk", "sprengsatz_ohne_vermerk",
                                     "sprengsatz_ohne_fortsetzen"])
async def test_p7_ablauf_unterbrochen(db, monkeypatch, stehende_uhr, tmp_path, abbruch):  # noqa: F811
    """Tausch ohne Zeile (Art ``bestand``: die Tage aus der Tageszeile zeigen, ob sie neu gebildet wurden). Start 1: Migration,
    HA weg ⇒ Lauf offen. Stundenlauf. Der Einzug läuft, der Prozess endet nach dem Kanal-Schritt: ``nach_tage_vermerk`` — im
    ersten Tag (die Tage stehen im Lauf); ``vor_tage_vermerk`` — direkt nach dem Commit des Einzugs, bevor der Lauf die Tage
    vermerkt. Zweiter Start (Migration ein zweites Mal, Fortsetzen nach dem Start), Stundenlauf. Soll: ein Lauf, eine Zeile, die
    Sicht gleich dem ungestörten Lauf (Lage 1, ``bestand``). Sprengsatz ``sprengsatz_ohne_vermerk``: der Einzug vermerkt die Tage
    nicht in seiner Transaktion (``einzug._tage_vermerken`` aus), Abbruch wie ``vor_tage_vermerk`` ⇒ der zweite Lauf findet keine
    geänderte Stunde, 29.–31.10. bleiben 31,68. Sprengsatz ``sprengsatz_ohne_fortsetzen`` (zu ``nach_tage_vermerk``, Nachmessung
    Nr. 6): nach dem Abbruch im ersten Tag setzt der Lauf die Tage nicht fort ⇒ 29.–31.10. bleiben 31,68."""
    from backend.services.zuordnung_wechsel import einzug, korrektur_lauf

    w = await altbestand(db, monkeypatch, tmp_path, "bestand")
    await update(w, stunden=0)
    lauf = (await L.abfrage(w, "select substr(key, 16) from settings where key like 'korrektur_lauf:%'"))[0][0]
    with monkeypatch.context() as m:
        m.setattr(type(w.svc), "is_available", property(lambda _s: False))
        await korrektur_lauf.tage_neu_bilden(w.sitzungen, lauf)
    echt = einzug.nachlauf

    async def stirbt(*_a, **_k):
        raise asyncio.CancelledError

    async def stirbt_nach_commit(*a, **k):
        await echt(*a, **k)
        raise asyncio.CancelledError
    with monkeypatch.context() as m:
        if abbruch in ("nach_tage_vermerk", "sprengsatz_ohne_fortsetzen"):
            m.setattr(korrektur_lauf, "_ein_tag", stirbt)
        else:
            m.setattr(einzug, "nachlauf", stirbt_nach_commit)
            if abbruch == "sprengsatz_ohne_vermerk":
                async def ohne(*_a, **_k):
                    return None
                m.setattr(einzug, "_tage_vermerken", ohne)
        with pytest.raises(asyncio.CancelledError):
            await korrektur_lauf.tage_neu_bilden(w.sitzungen, lauf)
    P.frisch(w)
    if abbruch == "sprengsatz_ohne_fortsetzen":           # Sprengsatz zu [nach_tage_vermerk]: der Lauf setzt die Tage nicht fort
        async def nichts(*_a, **_k):
            return 0
        monkeypatch.setattr(korrektur_lauf, "_ein_tag", nichts)
    await P.betrieb_bis(w, E.ENDE + timedelta(hours=1), E.ENDE + timedelta(hours=1))      # Stundenlauf dazwischen
    await update(w, stunden=0)                                                            # zweiter Start: die Migration …
    await korrektur_lauf.fortsetzen_nach_dem_start(warte_s=0, sitzungen=w.sitzungen)      # … und das Fortsetzen
    await P.betrieb_bis(w, E.ENDE + timedelta(hours=2), NACH)
    await P.laeufe()
    P.frisch(w)
    nach = await stand(w)
    assert nach["laeufe"] == [("fertig", "update")]
    assert nach["zeilen"] == [("2026-10-29 11:00", "eingefroren", "schnitt")]
    if abbruch.startswith("sprengsatz"):
        assert [nach["tage"][d] for d in (D29, D30, D31)] == [31.68, 31.68, 31.68]
        return
    assert nach["tage"] == {**SOLL_KANAL, D29: 28.82}
