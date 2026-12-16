"""Der Lauf nach jedem Update (Fachregel C-6) und sein Marker.

**Regel.** Wer automatisch teilt, sendet bei jedem Monatsabschluss und einmal beim
ersten Start nach jedem Update; der Marker trägt die Versionsnummer. Ein Stand mit
Zusatz (Lab-Kandidat ``-rcN``) sendet nicht und setzt keinen Marker. Anlagen ohne
automatisches Teilen sehen je Version den Hinweis, bis sie übertragen haben.

**Warum der Marker zwei Dinge trennen muss.** Er trägt einen Stand *und*
die Liste der Anlagen, die bereits gesendet haben. Der erste Entwurf hatte nur
den Stand — und weil `merke_gesendet` denselben Eintrag auch beim **manuellen**
Teilen fortschreibt, hätte ein einziger Knopfdruck den automatischen Lauf für
alle übrigen Anlagen abgeschaltet. `test_manuelles_teilen_schaltet_den_automatischen_lauf_nicht_ab`
hält genau das fest.
"""

from __future__ import annotations

import contextlib
import json

import httpx
import pytest
from fastapi import HTTPException

from backend.models import Anlage, Monatsdaten
from backend.services import community_nachsenden as nl
from backend.services import community_senden
from backend.services.community_client import community_client as _echter_client


async def _anlage(db, *, auto: bool, hash_: str | None = "abc") -> Anlage:
    a = Anlage(anlagenname=f"A-{auto}-{hash_}", leistung_kwp=10.0,
               community_hash=hash_, community_auto_share=auto)
    db.add(a)
    await db.commit()
    return a


@pytest.mark.asyncio
async def test_ohne_auto_share_steht_die_anlage_im_hinweis(db):
    """Wer nicht automatisch teilt, bekommt Hinweis und Knopf — keinen Versand."""
    a = await _anlage(db, auto=False)

    status = await nl.nachsende_status(db)

    assert [o["anlage_id"] for o in status["offen"]] == [a.id]


@pytest.mark.asyncio
async def test_ohne_geteilten_datensatz_kein_hinweis(db):
    """Wer noch nie geteilt hat, wird nicht angesprochen — Erstteilen ist eine
    bewusste Handlung und bleibt es."""
    await _anlage(db, auto=False, hash_=None)

    status = await nl.nachsende_status(db)

    assert status["offen"] == []


@pytest.mark.asyncio
async def test_manuelles_teilen_nimmt_die_anlage_aus_dem_hinweis(db):
    """Nach dem Knopfdruck verschwindet der Hinweis — sonst bliebe er ewig."""
    a = await _anlage(db, auto=False)

    await nl.merke_gesendet(db, a.id)
    status = await nl.nachsende_status(db)

    assert status["offen"] == []


@pytest.mark.asyncio
async def test_manuelles_teilen_schaltet_den_automatischen_lauf_nicht_ab(db):
    """Der Fehler, den der erste Entwurf hatte.

    `merke_gesendet` schreibt denselben Settings-Eintrag wie der Lauf. Prüfte
    `ist_erledigt` nur den Stand, hätte ein einziger manueller Knopfdruck
    den automatischen Lauf für **alle** übrigen Anlagen übersprungen.
    """
    a = await _anlage(db, auto=False)

    await nl.merke_gesendet(db, a.id)

    assert await nl.ist_erledigt(db) is False, (
        "Ein manuelles Teilen ist nicht der automatische Lauf — sonst gehen die "
        "Auto-Share-Anlagen leer aus."
    )


@pytest.mark.asyncio
async def test_lauf_ohne_auto_share_anlagen_ist_sofort_erledigt(db):
    """Kein Auto-Share im Bestand: nichts zu senden, Marker trotzdem gesetzt.

    Sonst liefe der Versuch bei jedem Start erneut an.
    """
    await _anlage(db, auto=False)

    ergebnis = await nl.fuehre_nachsende_lauf_aus(db)

    assert ergebnis == {"gesendet": 0, "fehlgeschlagen": 0, "uebersprungen": False}
    assert await nl.ist_erledigt(db) is True

    zweiter = await nl.fuehre_nachsende_lauf_aus(db)
    assert zweiter["uebersprungen"] is True


# ── N-833: Kennung in allen drei Sendewegen (Knopf, Monatsabschluss, Nachsende-Lauf) ──
#
# Der Server wird wie in `test_community_user_agent.py` über einen Mock-Transport gestellt
# (kein Netz). `prepare_community_data` ist hier gestellt — was im Datensatz steht, prüft
# `test_community_payload_f47_f48.py`; hier geht es um Kennung, Übernahme und Demo-Sperre.

_DATEN = {"kwp": 10.0, "region": "BY", "monatswerte": [{"jahr": 2026, "monat": 10, "ertrag_kwh": 900.0}]}
_A, _B, _C = "a" * 64, "b" * 64, "c" * 64


class _Server:
    """Stellt den Community-Server: Antworten der Reihe nach, merkt jede Sendung."""

    def __init__(self, *antworten):
        self.antworten = list(antworten)
        self.gesendet: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.gesendet.append(json.loads(request.content))
        antwort = self.antworten.pop(0)
        if isinstance(antwort, Exception):
            raise antwort
        status, kennung = antwort
        return httpx.Response(status, json={"anlage_hash": kennung, "anzahl_monate": 1} if kennung else {"detail": "x"})

    @property
    def kennungen(self) -> list[str | None]:
        return [d.get("anlage_hash") for d in self.gesendet]


def _stelle_server(monkeypatch, server: _Server) -> None:
    monkeypatch.setattr(
        community_senden, "community_client",
        lambda timeout, **kw: _echter_client(timeout, transport=httpx.MockTransport(server), **kw),
    )


async def _demo(db, **kw) -> Anlage:
    a = await _anlage(db, **kw)
    db.add(Monatsdaten(anlage_id=a.id, jahr=2023, monat=6, einspeisung_kwh=1.0, netzbezug_kwh=1.0,
                       datenquelle="demo"))
    await db.commit()
    return a


@pytest.mark.asyncio
async def test_knopf_teilen_kennung_fehlversuch_uebernahme_und_demo(db, monkeypatch):
    """Erstes Senden vergibt genau eine Kennung, Fehlversuche behalten sie, die Antwort gilt.

    Gegenprobe Demo-Anlage: abgewiesen mit dem Satz, kein Kontakt zum Server.
    """
    from backend.api.routes import community as route

    monkeypatch.setattr(route, "prepare_community_data", lambda db, anlage_id: _async(_DATEN))
    server = _Server((503, None), httpx.ReadTimeout("zu langsam"), (200, _B), (200, _B))
    _stelle_server(monkeypatch, server)
    a = await _anlage(db, auto=False, hash_=None)

    with pytest.raises(HTTPException) as fehler:
        await route.share_to_community(a.id, db=db)
    assert fehler.value.status_code == 502
    vergeben = a.community_hash_ausstehend
    assert vergeben and community_senden.KENNUNG_MUSTER.fullmatch(vergeben)
    assert a.community_hash is None
    # Eine nur ausstehende Kennung ist kein Teilen: Hinweis, Vergleich und Löschen sehen nichts.
    assert (await nl.nachsende_status(db))["offen"] == []
    with pytest.raises(HTTPException) as gesperrt:
        await route.get_community_benchmark(a.id, zeitraum="letzte_12_monate", jahr=None, db=db)
    assert gesperrt.value.status_code == 403
    with pytest.raises(HTTPException) as loeschen:
        await route.delete_from_community(a.id, db=db)
    assert loeschen.value.status_code == 400

    with pytest.raises(HTTPException) as zeit:
        await route.share_to_community(a.id, db=db)
    assert zeit.value.status_code == 504
    assert a.community_hash_ausstehend == vergeben, "ein Fehlversuch vergibt keine zweite Kennung"

    antwort = await route.share_to_community(a.id, db=db)
    assert antwort.anlage_hash == _B
    assert (a.community_hash, a.community_hash_ausstehend) == (_B, None), "die Antwort gilt, auch wenn sie abweicht"
    await route.share_to_community(a.id, db=db)
    assert server.kennungen == [vergeben, vergeben, vergeben, _B]

    demo = await _demo(db, auto=False, hash_=None)
    with pytest.raises(HTTPException) as abgewiesen:
        await route.share_to_community(demo.id, db=db)
    assert (abgewiesen.value.status_code, abgewiesen.value.detail) == (400, community_senden.DEMO_GRUND)
    assert len(server.gesendet) == 4 and demo.community_hash_ausstehend is None
    # Die Vorschau nennt den Grund — nur bei der Demo-Anlage.
    vorschau_demo = await route.get_share_preview(demo.id, db=db)
    vorschau_echt = await route.get_share_preview(a.id, db=db)
    assert (vorschau_demo.nicht_teilbar_grund, vorschau_demo.bereits_geteilt) == (community_senden.DEMO_GRUND, False)
    assert (vorschau_echt.nicht_teilbar_grund, vorschau_echt.bereits_geteilt) == (None, True)

    # Nachtrag: «Geteilte Daten löschen» — beide Kennungen leer, automatisches Teilen aus.
    geloescht: list[str] = []

    def _loeschen(request: httpx.Request) -> httpx.Response:
        geloescht.append(request.url.path)
        return httpx.Response(200, json={"message": "gelöscht", "anzahl_geloeschte_monate": 1})

    monkeypatch.setattr(route, "community_client",
                        lambda timeout, **kw: _echter_client(timeout, transport=httpx.MockTransport(_loeschen), **kw))
    a.community_auto_share = True
    a.community_hash_ausstehend = _C  # sonst sendete das nächste Teilen eine gelöschte Kennung
    await db.commit()
    ergebnis = await route.delete_from_community(a.id, db=db)
    assert ergebnis.success and geloescht == [f"/api/submit/{_B}"]
    assert (a.community_hash, a.community_hash_ausstehend, a.community_auto_share) == (None, None, False)
    assert (await route.get_share_preview(a.id, db=db)).bereits_geteilt is False


async def _async(wert):
    return wert


@pytest.mark.asyncio
async def test_monatsabschluss_sendet_kennung_und_uebernimmt_jede_antwort(db, monkeypatch):
    """Bis 4.3.4 behielt dieser Weg die erste Kennung; jetzt gilt die Antwort wie beim Knopf."""
    from backend.api.routes.monatsabschluss import wizard
    from backend.services import community_service, monatsabschluss_aggregator

    @contextlib.asynccontextmanager
    async def _sitzung():
        yield db

    class _Mqtt:
        async def publish_final_month_data(self, *a, **kw):
            return None

    async def _nichts(*a, **kw):
        return None

    monkeypatch.setattr(wizard, "async_session_maker", _sitzung)
    monkeypatch.setattr(wizard, "get_ha_mqtt_sync_service", lambda: _Mqtt())
    monkeypatch.setattr(monatsabschluss_aggregator, "run_post_monatsabschluss_aggregation", _nichts)
    monkeypatch.setattr(community_service, "prepare_community_data", lambda db, anlage_id: _async(_DATEN))
    server = _Server((200, _C), (200, _B))
    _stelle_server(monkeypatch, server)

    geteilt = await _anlage(db, auto=True, hash_=_A)
    neu = await _anlage(db, auto=True, hash_=None)
    demo = await _demo(db, auto=True, hash_=None)
    for anlage in (geteilt, neu, demo):
        await wizard._post_save_hintergrund(
            anlage_id=anlage.id, jahr=2026, monat=10, monatsdaten_dict={},
            community_auto_share=True, community_hash=anlage.community_hash,
        )

    assert server.kennungen[0] == _A and geteilt.community_hash == _C
    vergeben = server.kennungen[1]
    assert community_senden.KENNUNG_MUSTER.fullmatch(vergeben) and vergeben != _A
    assert (neu.community_hash, neu.community_hash_ausstehend) == (_B, None)
    assert len(server.gesendet) == 2, "die Demo-Anlage wird nicht gesendet"
    assert demo.community_hash is None and demo.community_hash_ausstehend is None


@pytest.mark.asyncio
async def test_nachsende_lauf_sendet_kennung_uebernimmt_antwort_ohne_demo(db, monkeypatch):
    """Bis 4.3.4 sendete der Lauf ohne Kennung und speicherte keine Antwort."""
    from backend.services import community_service

    monkeypatch.setattr(community_service, "prepare_community_data", lambda db, anlage_id: _async(_DATEN))
    server = _Server((200, _C))
    _stelle_server(monkeypatch, server)
    a = await _anlage(db, auto=True, hash_=_A)
    demo = await _demo(db, auto=True, hash_=_B)
    demo_hinweis = await _demo(db, auto=False, hash_=_B)

    ergebnis = await nl.fuehre_nachsende_lauf_aus(db)

    assert ergebnis == {"gesendet": 1, "fehlgeschlagen": 0, "uebersprungen": False}
    assert server.kennungen == [_A] and a.community_hash == _C
    assert demo.community_hash == _B, "die Demo-Anlage bleibt unberührt"
    assert await nl.ist_erledigt(db) is True, "die übersprungene Demo hält den Marker nicht auf"
    assert demo_hinweis.id not in [o["anlage_id"] for o in (await nl.nachsende_status(db))["offen"]]


@pytest.mark.asyncio
async def test_lauf_je_version_ohne_release_nummer_kein_lauf_hinweis_je_version(db, monkeypatch):
    """C-6: ein Lauf je Version; alter Marker = anderer Stand; Zusatz ⇒ kein Lauf, kein Marker; Fehlschlag ⇒ kein Marker.

    Gegenprobe im selben Test: die Anlage ohne automatisches Teilen wird nie gesendet, sieht den Hinweis bis zum
    Knopf und nach der nächsten Version wieder.
    """
    from backend.core import config
    from backend.models.settings import Settings
    from backend.services import community_service

    monkeypatch.setattr(community_service, "prepare_community_data", lambda db, anlage_id: _async(_DATEN))
    server = _Server((200, _A), (503, None), (200, _A))
    _stelle_server(monkeypatch, server)
    auto = await _anlage(db, auto=True, hash_=_A)
    ohne = await _anlage(db, auto=False, hash_=_B)

    async def _stand():
        return (await nl._marker(db) or {}).get("stand")

    async def _offen():
        return [o["anlage_id"] for o in (await nl.nachsende_status(db))["offen"]]

    # Alter Marker aus der Zeit des handgepflegten Schema-Stands, «erledigt» und mit der Anlage ohne Teilen.
    db.add(Settings(key=nl.NACHSENDE_SETTINGS_KEY,
                    value={"stand": "2026-12-ladung-je-100km", "anlagen": [ohne.id], "lauf_erledigt": True}))
    await db.commit()

    monkeypatch.setattr(config, "APP_VERSION", "4.4.1")
    assert await _offen() == [ohne.id], "der alte Marker zählt nicht als Übertragung in dieser Version"
    assert await nl.fuehre_nachsende_lauf_aus(db) == {"gesendet": 1, "fehlgeschlagen": 0, "uebersprungen": False}
    assert (await _stand(), await nl.ist_erledigt(db)) == ("4.4.1", True)
    # Gleiche Version: kein zweiter Lauf.
    assert (await nl.fuehre_nachsende_lauf_aus(db))["uebersprungen"] is True
    assert len(server.gesendet) == 1
    # Knopf «Jetzt übertragen» nimmt die Anlage ohne Teilen aus dem Hinweis.
    await nl.merke_gesendet(db, ohne.id)
    assert await _offen() == []

    # Version mit Zusatz (Lab-Kandidat, Entwicklungsstand): kein Lauf, kein Marker.
    for version in ("4.4.2-rc1", "4.4.2.dev0", "4.4.2+lab", "4.4", ""):
        assert not nl.ist_release_stand(version)
        monkeypatch.setattr(config, "APP_VERSION", version)
        assert await nl.fuehre_nachsende_lauf_aus(db) == {"gesendet": 0, "fehlgeschlagen": 0, "uebersprungen": True}
        assert await _stand() == "4.4.1"
    assert len(server.gesendet) == 1

    # Nächste Version, Server antwortet 503: kein Marker, der Hinweis steht wieder.
    monkeypatch.setattr(config, "APP_VERSION", "4.4.2")
    assert await nl.fuehre_nachsende_lauf_aus(db) == {"gesendet": 0, "fehlgeschlagen": 1, "uebersprungen": False}
    assert (await _stand(), await nl.ist_erledigt(db)) == ("4.4.1", False)
    assert await _offen() == [ohne.id]
    # Nächster Start derselben Version: Lauf, Marker; der Hinweis bleibt bis zum Knopf.
    assert (await nl.fuehre_nachsende_lauf_aus(db))["gesendet"] == 1
    assert (await _stand(), await nl.ist_erledigt(db)) == ("4.4.2", True)
    assert await _offen() == [ohne.id]

    # Gesendet wurde nur die Anlage mit automatischem Teilen.
    assert server.kennungen == [_A, _A, _A] and auto.community_hash == _A
