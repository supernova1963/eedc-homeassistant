"""«Ein Sensor je Feld», Abschnitt 3 — der Dialog (L7): Proben je Regel, über die Routen, in der Welt der U2-Proben
(``test_sensorwechsel_u2b_proben``: Lab-Zeilen, HA-Attrappe, Stundenlauf «:05»).

1. **Vorschau = Lauf** — die Prüf-Antwort nennt T1 (erste Statistik-Stunde, die Home Assistant für den neuen Sensor führt), den
   Zeitraum der Werte davor und die gespeicherten Monate ab T1; die Schreib-Route legt danach die Zeile «Quelle gewechselt» an
   T1 + 1 h an und bildet nur Tage ab dem Tag von T1 neu.
2. **«Der neue Sensor zählt ab» entfällt** — weder Parameter noch Feld; eine Angabe im Body ändert nichts.
3. **Entscheid H3** — führt Home Assistant für den Sensor noch keine Statistik-Stunde, lehnen Prüf-Route (mit Grund) und
   Schreib-Route «bleiben» ab und sagen es; «löschen» und die Erst-Zuordnung ohne eigene Werte gehen; ist Home Assistant nicht
   erreichbar, wird «bleiben» angenommen und der Einzug wartet.
4. **Ohne Werte vor T1 keine Frage**, nur Bestätigung (``frage: false``); «bleiben» ist dann der Einzug für alle Zeit (H4).
5. **«Keine»** — der Satz zu «bleiben» nennt, bis wann die gespeicherten Werte reichen; der Vorschlag «Zählerstand» im
   Monatsabschluss spricht nach «Keine» nicht vom «neuen Zähler».

Die Sprengsätze laufen in einer Baumkopie (Bericht Teil 3), nicht hier. Die Datei läuft auch in ``TZ=UTC`` und
``TZ=Pacific/Auckland``.

Schwesterdateien: test_sensorwechsel_u2b_proben.py (Welt), test_ein_sensor_je_feld_keine.py («Keine»).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import select

from backend.models.anlage import Anlage
from backend.models.monatsdaten import Monatsdaten
from backend.models.zuordnung_wechsel import ZuordnungWechsel
from backend.tests.test_sensorwechsel_u2b_proben import (
    FID, KEY, NEU, STUNDE, T1, U1030, Lab, _abgelehnt, _body, _bis_zur_umstellung, _ep, _frisch, _ha_bis, _laeufe, _pruefen,
    _Uhr, _welt, _zeilen,
)


async def _setzen(w, monkeypatch, U: datetime, **k) -> dict:
    """Nur das Feld ``ladung_kwh`` über die Schreib-Route (die Uhr der Abfrage auf ``U``); danach die Läufe."""
    from backend.api.routes.datenquellen import set_feld_quelle

    uhr = _Uhr(monkeypatch, U)
    try:
        r = await set_feld_quelle(w.a.id, FID, _body(**k), w.db)
    finally:
        uhr.aus()
    await _laeufe()
    _frisch(w)
    return r


async def _monate(w, *jm: tuple[int, int]) -> None:
    for j, m in jm:
        w.db.add(Monatsdaten(anlage_id=w.a.id, jahr=j, monat=m))
    await w.db.commit()


async def _laeufe_des_felds(db) -> list[dict]:
    from backend.models.settings import Settings
    from backend.services.zuordnung_wechsel.korrektur_lauf import PRAEFIX

    out = []
    for row in (await db.execute(select(Settings).where(Settings.key.like(PRAEFIX + "%")))).scalars().all():
        if isinstance(row.value, dict) and row.value.get("sensor_key") == KEY:
            out.append(row.value)
    return out


def _uhr(t: datetime) -> str:
    return t.strftime("%d.%m.%Y %H:%M")


# ── 1. Vorschau = Lauf ──────────────────────────────────────────────────────────────────────────────────────────────────


async def test_vorschau_ist_der_lauf(db, monkeypatch):
    """Werte vor T1 (eedc läuft seit T1 − 30 h), Umstellung 10:30: die Prüf-Antwort fragt (``lage = werte_davor``), nennt T1 =
    07:00, die Werte davor bis T1 und von Oktober/November nur den November (ab T1). Die Schreib-Route legt den Einzug an; die
    Zeile «Quelle gewechselt» steht an T1 + 1 h (``ab_ts − 1 h`` = ``seit``), der Lauf bildet nur Tage ab dem Tag von T1 neu."""
    from backend.services.zuordnung_wechsel import bleiben as bl

    w = await _welt(db, monkeypatch, Lab(T1))
    await _monate(w, (2026, 10), (2026, 11))
    await _bis_zur_umstellung(w, U1030)
    p = await _pruefen(w, monkeypatch, U1030)
    b = p["bleiben"]
    assert (p["grund_erforderlich"], p["frage"], p["ziel"]) == (True, True, "ha")
    assert (b["lage"], b["moeglich"], b["frage"], b["seit"]) == ("werte_davor", True, True, T1.isoformat())
    assert (b["werte_von"], b["werte_bis"]) == (p["erster_wert"], T1.isoformat())
    assert datetime.fromisoformat(b["werte_von"]) < T1 and b["monate"] == ["2026-11"]
    assert b["kopf"] == [bl.SATZ_SEIT.format(neu=NEU, seit=_uhr(T1)),
                         bl.SATZ_WERTE_DAVOR.format(von=_uhr(datetime.fromisoformat(b["werte_von"])), bis=_uhr(T1))]
    assert b["saetze"][:3] == [bl.SATZ_BEHALTEN.format(seit=_uhr(T1)), bl.SATZ_AB_T1.format(seit=_uhr(T1), neu=NEU),
                               bl.SATZ_TAGE.format(tag=T1.strftime("%d.%m.%Y"))]
    assert any("11/2026" in s for s in b["saetze"]) and not any("10/2026" in s for s in b["saetze"])

    r = await _setzen(w, monkeypatch, U1030, grund="fortsetzung")
    assert [x["art"] for x in r["korrektur"]] == ["einzug"]
    gueltig = [z for z in await _zeilen(db) if z.aufgehoben_durch is None]
    assert [(z.ab_ts - timedelta(hours=1), z.vorher["art"]) for z in gueltig] == [(datetime.fromisoformat(b["seit"]),
                                                                                   "eingefroren")]
    (lauf,) = await _laeufe_des_felds(db)
    tage = lauf["tage"]
    assert tage and min(tage) >= T1.date().isoformat() and max(tage) <= U1030.date().isoformat(), tage
    assert {t[:7] for t in tage} <= set(b["monate"]) | {"2026-11"}


# ── 2. «Der neue Sensor zählt ab» entfällt ──────────────────────────────────────────────────────────────────────────────


async def test_zaehlt_ab_entfaellt(db, monkeypatch):
    """Kein Feld «zählt ab» in der Prüf-Antwort, kein Parameter an Route, Preset und Dienst; ein ``zaehlt_ab`` im Body ändert
    die Antwort nicht (Pydantic lässt ihn fallen) und wird nicht mehr mit 422 abgelehnt."""
    import inspect

    from backend.api.routes.datenquellen import QuelleSetRequest
    from backend.api.routes.mqtt_presets import GrundRequest
    from backend.services.zuordnung_wechsel import abfrage

    assert "zaehlt_ab" not in QuelleSetRequest.model_fields and "zaehlt_ab" not in GrundRequest.model_fields
    assert all("zaehlt_ab" not in inspect.signature(f).parameters for f in (abfrage.pruefe, abfrage.vollziehe))
    w = await _welt(db, monkeypatch, Lab(T1))
    await _bis_zur_umstellung(w, U1030)
    ohne = await _pruefen(w, monkeypatch, U1030)
    mit = await _pruefen(w, monkeypatch, U1030, grund="loeschen", zaehlt_ab=T1)
    assert not [k for k in ohne["bleiben"] if k.startswith("zaehlt_ab")] and ohne == mit


# ── 3. Entscheid H3: «bleiben» nur mit Statistik in Home Assistant ─────────────────────────────────────────────────────


async def test_ohne_statistik_bleiben_abgelehnt(db, monkeypatch):
    """Umstellung 06:40, Home Assistant führt den neuen noch nicht: die Prüf-Antwort sagt es (``lage = ohne_statistik``, nicht
    möglich), Prüf-Route mit Grund «bleiben» und Schreib-Route antworten 422 mit demselben Satz — keine Zeile, kein Lauf, die
    Zuordnung bleibt. «löschen» geht."""
    from backend.services.zuordnung_wechsel import bleiben as bl

    w = await _welt(db, monkeypatch, Lab(T1))
    U = T1 - timedelta(minutes=20)
    await _bis_zur_umstellung(w, U)
    _ha_bis(w, _ep(T1) - 2 * STUNDE)
    satz = bl.SATZ_OHNE_STATISTIK.format(neu=NEU)
    p = await _pruefen(w, monkeypatch, U)
    assert (p["grund_erforderlich"], p["frage"]) == (True, True)
    assert (p["bleiben"]["lage"], p["bleiben"]["moeglich"], p["bleiben"]["kopf"]) == ("ohne_statistik", False, [satz])
    e = await _abgelehnt(_pruefen(w, monkeypatch, U, grund="fortsetzung"))
    assert (e.status_code, e.detail) == (422, satz)
    e = await _abgelehnt(_setzen(w, monkeypatch, U, grund="fortsetzung"))
    assert (e.status_code, e.detail) == (422, satz)
    await db.rollback()
    _frisch(w)
    assert await _zeilen(db) == [] and await _laeufe_des_felds(db) == []
    a = (await db.execute(select(Anlage).where(Anlage.id == w.a.id))).scalar_one()
    assert a.sensor_mapping["investitionen"]["2"]["felder"]["ladung_kwh"]["sensor_id"] != NEU
    r = await _setzen(w, monkeypatch, U, grund="loeschen")
    assert [x["art"] for x in r["korrektur"]] == ["loeschen"]


async def test_ohne_statistik_erst_zuordnung_und_nicht_erreichbar(db, monkeypatch):
    """Ein Feld ohne eigene Werte (``ladung_pv_kwh`` vor dem ersten Lauf) fragt nicht und geht auch ohne Statistik. Ist Home
    Assistant nicht erreichbar, nimmt die Schreib-Route «bleiben» an: der Einzug wartet (``lage = ha_nicht_erreichbar``)."""
    from backend.api.routes.datenquellen import QuelleSetRequest, pruefe_feld_quelle, set_feld_quelle
    from backend.services.zuordnung_wechsel import korrektur_lauf

    w = await _welt(db, monkeypatch, Lab(T1))
    aid, pv = w.a.id, "inv_energy_2_ladung_pv_kwh"
    erst = await pruefe_feld_quelle(aid, pv, QuelleSetRequest(quelle="ha_app", entity_id=NEU), w.db)
    assert (erst["grund_erforderlich"], erst["bleiben"]) == (False, None)
    r = await set_feld_quelle(aid, pv, QuelleSetRequest(quelle="ha_app", entity_id=NEU), w.db)
    assert r["gespeichert"] is True and r["korrektur"] == []
    _frisch(w)
    U = T1 - timedelta(minutes=20)
    await _bis_zur_umstellung(w, U)
    monkeypatch.setattr(type(w.svc), "is_available", property(lambda _s: False))
    p = await _pruefen(w, monkeypatch, U)
    assert (p["bleiben"]["lage"], p["bleiben"]["moeglich"], p["frage"]) == ("ha_nicht_erreichbar", True, True)
    r = await _setzen(w, monkeypatch, U, grund="fortsetzung")
    (lauf,) = [x["lauf"] for x in r["korrektur"] if x["sensor_key"] == KEY]
    z = await korrektur_lauf.stand(db, lauf)
    assert (z["art"], z["status"]) == ("einzug", korrektur_lauf.LAEUFT)


# ── 4. Ohne Werte vor T1 keine Frage ────────────────────────────────────────────────────────────────────────────────────


async def test_ohne_werte_vor_t1_nur_bestaetigung(db, monkeypatch):
    """Der neue Sensor führt Statistik seit 09.11. 00:00, eedc hat Werte erst ab dann: keine Frage (``frage = false``), nur
    Bestätigung; «bleiben» ist der Einzug für alle Zeit — keine gültige Zeile, der Kanal trägt den neuen ab T1."""
    from backend.services.zuordnung_wechsel import bleiben as bl

    lab = Lab(T1, vorgeschichte=True, schnitt=T1)
    w = await _welt(db, monkeypatch, lab)
    await _bis_zur_umstellung(w, U1030, vorlauf=30)
    erste = datetime.fromtimestamp(min(lab.neu))
    p = await _pruefen(w, monkeypatch, U1030)
    b = p["bleiben"]
    assert (p["grund_erforderlich"], p["frage"]) == (True, False)
    assert (b["lage"], b["frage"], b["seit"], b["werte_von"], b["werte_bis"]) == (
        "ohne_werte_davor", False, erste.isoformat(), None, None)
    assert b["kopf"] == [bl.SATZ_SEIT.format(neu=NEU, seit=_uhr(erste)), bl.SATZ_KEINE_WERTE_DAVOR.format(neu=NEU)]
    r = await _setzen(w, monkeypatch, U1030, grund="fortsetzung")
    assert [x["art"] for x in r["korrektur"]] == ["einzug"]
    assert [z for z in await _zeilen(db) if z.aufgehoben_durch is None] == []
    (lauf,) = await _laeufe_des_felds(db)
    assert lauf["status"] == "fertig" and min(lauf["tage"] or [erste.date().isoformat()]) >= erste.date().isoformat()


# ── 5. «Keine» ──────────────────────────────────────────────────────────────────────────────────────────────────────────


async def test_keine_satz_nennt_werte_bis(db, monkeypatch):
    """Wechsel auf «Keine»: ``ziel = keine``, der Satz zu «bleiben» nennt das Ende der gespeicherten Werte (``werte_bis``) und
    Gernots Regel (danach zählt das Feld 0, gelöscht wird nichts); «löschen» sagt «keine Werte mehr»."""
    from backend.api.routes.datenquellen import QuelleSetRequest, pruefe_feld_quelle
    from backend.services.feld_loeschen import SATZ_DANACH_KEINE
    from backend.services.zuordnung_wechsel.keine import SATZ_BLEIBEN_KEINE

    w = await _welt(db, monkeypatch, Lab(T1))
    await _bis_zur_umstellung(w, U1030)
    uhr = _Uhr(monkeypatch, U1030)
    try:
        p = await pruefe_feld_quelle(w.a.id, FID, QuelleSetRequest(quelle="keine"), w.db)
    finally:
        uhr.aus()
    bis = datetime.fromisoformat(p["werte_bis"])
    assert (p["ziel"], p["frage"], p["bleiben"]) == ("keine", True, None)
    assert p["bleiben_satz"] == SATZ_BLEIBEN_KEINE.format(bis=_uhr(bis)) and _uhr(bis) in p["bleiben_satz"]
    assert "neue" not in p["bleiben_satz"] and SATZ_DANACH_KEINE in p["loeschen"]["saetze"]


async def test_monatsabschluss_satz_nach_keine(db):
    """Der Vorschlag «Zählerstand» im Monat eines Wechsels: auf einen anderen Sensor «… der Stand des neuen Zählers», auf
    «Keine» der letzte gespeicherte Stand vor dem Wechsel (kein «neuer Zähler»)."""
    from backend.api.routes.monatsabschluss import views as v

    a = Anlage(anlagenname="Monat", leistung_kwp=5.0)
    db.add(a)
    await db.flush()
    q = {"art": "ha", "entity_id": "sensor.gas"}
    db.add_all([
        ZuordnungWechsel(anlage_id=a.id, sensor_key="inv:7:zaehlerstand", erklaert_ts=datetime(2026, 11, 3, 9),
                         ab_ts=datetime(2026, 11, 3, 10), vorher=q, nachher={"art": "keine"}, grund="fortsetzung",
                         herkunft="wechsel"),
        ZuordnungWechsel(anlage_id=a.id, sensor_key="inv:8:zaehlerstand", erklaert_ts=datetime(2026, 11, 4, 9),
                         ab_ts=datetime(2026, 11, 4, 10), vorher=q, nachher={"art": "ha", "entity_id": "sensor.gas_neu"},
                         grund="fortsetzung", herkunft="wechsel"),
    ])
    await db.commit()
    ctx = SimpleNamespace(wechsel_im_monat=await v.lade_wechsel_im_monat(db, a.id, 2026, 11),
                          keine_im_monat=await v.lade_keine_im_monat(db, a.id, 2026, 11))
    assert ctx.keine_im_monat == {"inv:7:zaehlerstand"}
    assert v._beschreibung_zaehlerstand(ctx, 7) == (
        "Mitgeschriebener Stand am Monatsende. " + v.SATZ_WECHSEL_AUF_KEINE.format(datum="03.11.2026"))
    assert "neuen Zählers" not in v._beschreibung_zaehlerstand(ctx, 7)
    assert v._beschreibung_zaehlerstand(ctx, 8) == (
        "Mitgeschriebener Stand am Monatsende. " + v.SATZ_WECHSEL_IM_MONAT.format(datum="04.11.2026"))
