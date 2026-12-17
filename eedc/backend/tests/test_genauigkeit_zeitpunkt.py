"""N-782: das Genauigkeits-Tracking vergleicht je Quelle einen festen Zeitpunkt — und die eedc-Spalte ist die
Prognose, die eedc an dem Tag gezeigt hat.

Bis 9.11.2026 stand in der eedc-Spalte von *Auswertungen → Prognose* (Block ④) «OpenMeteo-Endwert × heutiger
Skalar-Lernfaktor», rückwirkend für alle Tage, und daneben Solcast mit dem per Satellit nachgeführten Abendwert.
Gemessen (Winterborn, 30 Tage): Tabelle eedc +13 % Bias, die gezeigte Prognose abends +4 %.

Geprüft wird:

1. Day-Ahead: eedc = Σ ``pv_prognose_stundenprofil`` — ein gesetzter Lernfaktor ändert daran nichts.
2. Abend: eedc = ``pv_prognose_eedc_final_kwh``; ohne das Feld ``None`` (nicht 0, nicht OM × irgendwas).
3. Solcast, OpenMeteo und SFML je Zeitpunkt aus ihren Feldern (``prognosen_zum_zeitpunkt``); die Tage der Güte-Route
   (``tage_liste``) tragen die Werte des gewählten Stands.
4. ``_speichere_prognose`` schreibt den eedc-Abendstand bei jedem Lauf neu und friert ihn mit
   ``pv_prognose_final_at`` ein; eine Solcast-Nullreihe wird nicht eingefroren, eine echte Reihe schon.
5. Der Prefetch friert das Solcast-Profil des Tages ein — über das Datum, nicht über ``hourly_kw``.
6. ``eedc_mae_prozent`` ohne Lernfaktor; ohne Day-Ahead-Profile ``(None, 0)``.
7. Das neue Feld steht in beiden Prognose-Feldlisten (Neu-Aggregation rettet es).
8. Päckchen CC: Zeitpunkt «Mittag» — first-write ab 12:00 je Spalte, Lesen und Kennzahlen; die Kaskaden-Reihe des
   Korrektur-Wächters first-write; die neuen Spalten in beiden Feldlisten.
9. Stufe C4 (O-10): die alten Felder der Route ``/genauigkeit`` (MAPE/MPE, Ausreißer, Empfehlung ``beste_quelle``,
   ``tage[]``) sind entfallen; SFML zählt in der Güte wie jede Quelle (Umkehr der Regel «SFML nicht» des Päckchens CC).

Schwestern: ``test_genauigkeit_pv_only.py``, ``test_genauigkeit_wetter_296.py`` (die Tage der Güte-Route), ``test_prognose_kanon.py`` (Einfrier-Regel des OM-Endwerts),
``test_n547_lern_soll_nicht_zirkulaer.py`` (Lern-SOLL, Prefetch), ``test_migrations_round_trip.py`` (Spalte),
``test_aggregate_day_prognose_rettung.py`` (Rettungsliste).
"""

from __future__ import annotations

import contextlib
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from backend.models.tages_energie_profil import TagesZusammenfassung
from backend.tests import factories

HEUTE = date(2026, 11, 9)
GESTERN = HEUTE - timedelta(days=1)


class _Tag(date):
    """Feste Uhr für die Route — sie verankert ihr Fenster an ``date.today()``."""

    @classmethod
    def today(cls):  # noqa: D102
        return HEUTE


def _profil(summe: float, stunde: int = 12) -> list[float]:
    """24 Slots, die ganze Menge in einer Stunde — Σ ist exakt ``summe``."""
    return [0.0] * stunde + [summe] + [0.0] * (23 - stunde)


@pytest.fixture
def uhr(monkeypatch):
    from backend.api.routes import prognose_guete
    monkeypatch.setattr(prognose_guete, "date", _Tag)


@pytest.fixture
def lernfaktor_13(monkeypatch):
    """Ein Lernfaktor 1,3 — wirkte er noch, läge eedc um 30 % höher."""
    from backend.api.routes import live_wetter

    async def _faktor(*_a, **_k):
        return 1.3

    monkeypatch.setattr(live_wetter, "_get_lernfaktor", _faktor)


@pytest.fixture
def sitzung_ist_testdb(db, monkeypatch):
    """``_speichere_prognose`` öffnet eine eigene Sitzung — hier die Test-Sitzung."""
    @contextlib.asynccontextmanager
    async def _session():
        yield db

    monkeypatch.setattr("backend.core.database.get_session", _session)


async def _route(db, anlage_id, zeitpunkt):
    from backend.api.routes.prognosen import get_prognosen_genauigkeit
    return await get_prognosen_genauigkeit(anlage_id=anlage_id, tage=30, zeitpunkt=zeitpunkt, db=db)


async def _tag(db, anlage_id, stand, datum=GESTERN):
    """Der Tag ``datum`` aus ``tage_liste`` der Route «guete» zum Stand (Stufe C4: die Tage neben der Güte)."""
    from backend.api.routes.prognose_guete import get_guete
    g = await get_guete(anlage_id=anlage_id, tage=30, stand=stand, db=db)
    return {t.datum: t for t in g.tage_liste}[datum.isoformat()]


async def _prognosen(db, anlage_id, zeitpunkt, datum=GESTERN):
    from backend.services.prognose_genauigkeit_service import prognosen_zum_zeitpunkt
    p = prognosen_zum_zeitpunkt(await _zeile(db, anlage_id, datum), zeitpunkt)
    return p.eedc_kwh, p.openmeteo_kwh, p.solcast_kwh, p.sfml_kwh


async def _voller_tag(db, anlage_id, datum=GESTERN, **felder):
    """Ein Tag mit allen vier Day-Ahead-Profilen und allen vier Abendständen — jede Zahl verschieden."""
    werte = dict(
        komponenten_kwh={"pv_1": 40.0},
        # Day-Ahead
        lern_soll_stundenprofil_kwh=_profil(44.0),
        pv_prognose_stundenprofil=_profil(42.0),
        solcast_prognose_stundenprofil=_profil(48.0),
        sfml_prognose_stundenprofil=_profil(41.0),
        # Abend
        pv_prognose_kwh=30.0,
        pv_prognose_final_kwh=36.0,
        pv_prognose_eedc_final_kwh=39.0,
        solcast_prognose_kwh=38.0,
        sfml_prognose_kwh=37.0,
    )
    werte.update(felder)
    db.add(TagesZusammenfassung(anlage_id=anlage_id, datum=datum, **werte))
    await db.flush()


# ── 1–3 · Route ─────────────────────────────────────────────────────────────


async def test_day_ahead_eedc_ist_die_summe_des_profils_und_haengt_an_keinem_lernfaktor(db, uhr, lernfaktor_13):
    a = await factories.anlage(db)
    await _voller_tag(db, a.id)
    assert await _prognosen(db, a.id, "day_ahead") == (42.0, 44.0, 48.0, 41.0), \
        "eedc Day-Ahead = Σ pv_prognose_stundenprofil, unberührt vom Lernfaktor 1,3"
    tag = await _tag(db, a.id, "vortag")
    assert (tag.werte["eedc"], tag.werte["openmeteo"], tag.ist_kwh) == (42.0, 44.0, 40.0)


async def test_abend_nimmt_die_eingefrorenen_tageswerte(db, uhr, lernfaktor_13):
    a = await factories.anlage(db)
    await _voller_tag(db, a.id)
    # OpenMeteo abends = pv_prognose_final_kwh (Vorrang vor dem rollenden Wert).
    assert await _prognosen(db, a.id, "abend") == (39.0, 36.0, 38.0, 37.0)
    tag = await _tag(db, a.id, "abend")
    assert (tag.werte["eedc"], tag.werte["openmeteo"]) == (39.0, 36.0)


async def test_abend_ohne_eedc_endwert_ist_nicht_erhoben(db, uhr, lernfaktor_13):
    """Tage vor N-782 tragen keinen eedc-Abendstand — ``None``, nicht 0 und nicht OpenMeteo × Faktor."""
    a = await factories.anlage(db)
    await _voller_tag(db, a.id, pv_prognose_eedc_final_kwh=None, pv_prognose_final_kwh=None)
    eedc, om, _sc, _sfml = await _prognosen(db, a.id, "abend")
    assert (eedc, om) == (None, 30.0), "ohne Endwert der rollende Wert — die Vorrangregel von §6"
    tag = await _tag(db, a.id, "abend")
    assert "eedc" not in tag.werte and tag.werte["openmeteo"] == 30.0


async def test_day_ahead_ohne_profile_ist_nicht_erhoben(db, uhr):
    """Ohne gespeichertes Profil steht in Day-Ahead nichts — kein Rückfall auf einen Tageswert. Eine Nullreihe
    (so hat die Live-Sicht bis N-782 ein fehlendes Solcast-Profil eingefroren) zählt ebenfalls als nicht erhoben."""
    a = await factories.anlage(db)
    await _voller_tag(
        db, a.id, pv_prognose_stundenprofil=None, lern_soll_stundenprofil_kwh=None,
        solcast_prognose_stundenprofil=[0.0] * 24, sfml_prognose_stundenprofil=[],
    )
    assert await _prognosen(db, a.id, "day_ahead") == (None, None, None, None)
    tag = await _tag(db, a.id, "vortag")
    assert (tag.ist_kwh, tag.werte, tag.grund) == (40.0, {}, "keine_prognose")


async def test_ohne_parameter_gilt_day_ahead_und_die_alten_felder_sind_entfallen(db, uhr):
    """Der Standard der Route ist Day-Ahead (Stand «Vortag») — auch bei einem Direktaufruf ohne Parameter. Stufe C4 (O-10):
    die Antwort trägt nur noch die Felder der Güte; die alten (MAPE/MPE, Ausreißer, ``beste_quelle``, ``tage[]``) liest kein
    Client mehr. Der Sensor ``eedc_mae_prozent`` rechnet im Service (Abschnitt 6)."""
    from backend.api.routes.prognosen import GenauigkeitsResponse, get_prognosen_genauigkeit

    a = await factories.anlage(db)
    await _voller_tag(db, a.id)
    r = await get_prognosen_genauigkeit(anlage_id=a.id, tage=30, db=db)
    assert r.guete.stand == "vortag" and r.guete.tage == 1 and [z.quelle for z in r.guete.zeilen] == ["eedc", "openmeteo"]
    assert set(GenauigkeitsResponse.model_fields) == {"guete", "quellen_vergleich", "quellen_nicht_gezaehlt",
                                                      "korrektur_nutzen_je_monat"}


# ── 4 · Schreiber ───────────────────────────────────────────────────────────


async def _zeile(db, anlage_id, datum):
    return (await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum == datum,
    ))).scalar_one()


async def test_eedc_abendstand_rollt_mit_und_friert_mit_dem_om_endwert_ein(db, sitzung_ist_testdb):
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    tag = HEUTE
    # Erster Lauf (legt die Zeile an), dann zwei Läufe vor Sonnenuntergang: der Wert rollt mit.
    await lw._speichere_prognose(a.id, tag, 20.0, pv_stundenprofil=_profil(18.0))
    assert (await _zeile(db, a.id, tag)).pv_prognose_eedc_final_kwh == 18.0
    await lw._speichere_prognose(a.id, tag, 21.0, pv_stundenprofil=_profil(19.5))
    zeile = await _zeile(db, a.id, tag)
    assert zeile.pv_prognose_eedc_final_kwh == 19.5 and zeile.pv_prognose_final_at is None
    # Der einfrierende Lauf schreibt noch.
    await lw._speichere_prognose(a.id, tag, 22.0, pv_stundenprofil=_profil(20.5), pv_final_sonne_unter=True)
    zeile = await _zeile(db, a.id, tag)
    assert zeile.pv_prognose_eedc_final_kwh == 20.5 and zeile.pv_prognose_final_at is not None
    # Danach fix — der Day-Ahead-Schnappschuss ebenso (first-write-wins).
    await lw._speichere_prognose(a.id, tag, 30.0, pv_stundenprofil=_profil(28.0), pv_final_sonne_unter=True)
    zeile = await _zeile(db, a.id, tag)
    assert zeile.pv_prognose_eedc_final_kwh == 20.5
    assert zeile.pv_prognose_final_kwh == 22.0
    assert sum(zeile.pv_prognose_stundenprofil) == 18.0

    # N-834: derselbe Lauf noch einmal (die Live-Sicht ruft alle 5 min mit dem zwischengespeicherten Wetter) schreibt
    # nichts — kein Vorhalten-Ereignis, keine Protokollzeile, Provenance-`at` unverändert. Bis 4.12.2026 änderte jeder
    # Aufruf `source_provenance` und verwarf damit alle laufenden Antworten der Anlage.
    from sqlalchemy import func

    from backend.core import vorhalten as vh
    from backend.models import DataProvenanceLog

    vh.anmelden()
    gesehen: list = []
    vh.melde_hoerer(lambda anlage, art: gesehen.append((anlage, art)))
    at = zeile.source_provenance["pv_prognose_kwh"]["at"]
    protokoll = (await db.execute(select(func.count()).select_from(DataProvenanceLog))).scalar()
    await lw._speichere_prognose(a.id, tag, 30.0, pv_stundenprofil=_profil(28.0), pv_final_sonne_unter=True)
    zeile = await _zeile(db, a.id, tag)
    assert gesehen == [], "unveränderte Werte: kein Ereignis"
    assert zeile.source_provenance["pv_prognose_kwh"]["at"] == at
    assert (await db.execute(select(func.count()).select_from(DataProvenanceLog))).scalar() == protokoll
    # Gegenprobe: ein neuer Solcast-Stand schreibt und meldet genau ein Ereignis.
    await lw._speichere_prognose(a.id, tag, 30.0, solcast_kwh=25.0)
    assert gesehen == [(a.id, "quelle")] and (await _zeile(db, a.id, tag)).solcast_prognose_kwh == 25.0


async def test_ohne_korrigierte_reihe_bleibt_der_eedc_abendstand_stehen(db, sitzung_ist_testdb):
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    tag = HEUTE
    await lw._speichere_prognose(a.id, tag, 20.0, pv_stundenprofil=_profil(18.0))
    await lw._speichere_prognose(a.id, tag, 21.0)   # Lauf ohne Reihe (z. B. unvollständiger Fan-out)
    assert (await _zeile(db, a.id, tag)).pv_prognose_eedc_final_kwh == 18.0


async def test_solcast_nullreihe_wird_nicht_eingefroren_echte_reihe_schon(db, sitzung_ist_testdb):
    """Der Solcast-Dienst liefert ohne Heute-Profil 24 × 0,0. Eingefroren hieße das «Solcast sagte 0 kWh voraus»
    — und first-write-wins hielte es den ganzen Tag. Die echte Reihe danach wird der Schnappschuss."""
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    tag = HEUTE
    await lw._speichere_prognose(a.id, tag, 20.0, solcast_kwh=25.0, solcast_stundenprofil=[0.0] * 24)
    assert (await _zeile(db, a.id, tag)).solcast_prognose_stundenprofil is None
    await lw._speichere_prognose(a.id, tag, 20.0, solcast_kwh=25.0, solcast_stundenprofil=_profil(25.0))
    assert sum((await _zeile(db, a.id, tag)).solcast_prognose_stundenprofil) == 25.0
    await lw._speichere_prognose(a.id, tag, 20.0, solcast_kwh=12.0, solcast_stundenprofil=_profil(12.0))
    zeile = await _zeile(db, a.id, tag)
    assert sum(zeile.solcast_prognose_stundenprofil) == 25.0, "first-write-wins bleibt"
    assert zeile.solcast_prognose_kwh == 12.0, "der Tageswert rollt weiter (Abendstand)"


async def test_solcast_nullreihe_beim_anlegen_der_zeile(db, sitzung_ist_testdb):
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    tag = HEUTE
    await lw._speichere_prognose(a.id, tag, 20.0, solcast_kwh=25.0, solcast_stundenprofil=[0.0] * 24)
    zeile = await _zeile(db, a.id, tag)
    assert zeile.solcast_prognose_stundenprofil is None and zeile.solcast_prognose_kwh == 25.0


# ── 5 · Prefetch ────────────────────────────────────────────────────────────


async def test_prefetch_friert_das_solcast_profil_des_tages_ein(db, sitzung_ist_testdb, monkeypatch):
    """Der Prefetch läuft alle 45 min, auch nachts — sein erster Lauf nach Mitternacht ist der Day-Ahead-Stand.
    ⚠ Das Profil kommt über das Datum: um 00:05 kann der Solcast-Cache (bis 2 h) noch das Objekt von 23:30 halten,
    dessen ``hourly_kw`` die Heute-Sicht von **gestern** ist."""
    import backend.services.prefetch_service as pf
    import backend.services.prognose_kanon as pk
    import backend.services.solcast_service as sc

    a = await factories.anlage(db, latitude=51.0, longitude=11.0)
    await factories.investition(
        db, a.id, "pv-module", leistung_kwp=10.0, ausrichtung="Süd", neigung_grad=30, aktiv=True, parameter={},
    )
    await db.commit()

    async def _nichts(*_a, **_k):
        return None

    for name in ("get_solar_prognose", "get_multi_string_prognose", "fetch_open_meteo_forecast",
                 "_prefetch_live_wetter"):
        monkeypatch.setattr(pf, name, _nichts)
    monkeypatch.setattr(pk, "kanon_tagesprognose", _nichts)

    gestern_sicht = _profil(9.0)
    async def _solcast(_anlage):
        return sc.SolcastForecast(
            daily_kwh=9.0, daily_p10_kwh=7.0, daily_p90_kwh=11.0,
            tomorrow_kwh=33.0, tomorrow_p10_kwh=30.0, tomorrow_p90_kwh=36.0,
            hourly_kw=gestern_sicht,
            stundenprofile={
                GESTERN.isoformat(): sc.TagesStundenprofil(datum=GESTERN, p50=gestern_sicht),
                HEUTE.isoformat(): sc.TagesStundenprofil(datum=HEUTE, p50=_profil(33.0, stunde=13)),
            },
        )

    monkeypatch.setattr(sc, "get_solcast_forecast", _solcast)
    await pf._prefetch_for_anlage(a, db, heute=HEUTE)
    zeile = await _zeile(db, a.id, HEUTE)
    assert zeile.solcast_prognose_stundenprofil == _profil(33.0, stunde=13)


async def test_prefetch_ohne_tagesprofil_friert_nichts_ein(db, sitzung_ist_testdb, monkeypatch):
    import backend.services.prefetch_service as pf
    import backend.services.prognose_kanon as pk
    import backend.services.solcast_service as sc

    a = await factories.anlage(db, latitude=51.0, longitude=11.0)
    await factories.investition(
        db, a.id, "pv-module", leistung_kwp=10.0, ausrichtung="Süd", neigung_grad=30, aktiv=True, parameter={},
    )
    await db.commit()

    async def _nichts(*_a, **_k):
        return None

    for name in ("get_solar_prognose", "get_multi_string_prognose", "fetch_open_meteo_forecast",
                 "_prefetch_live_wetter"):
        monkeypatch.setattr(pf, name, _nichts)
    monkeypatch.setattr(pk, "kanon_tagesprognose", _nichts)

    async def _solcast(_anlage):
        return sc.SolcastForecast(
            daily_kwh=0.0, daily_p10_kwh=0.0, daily_p90_kwh=0.0,
            tomorrow_kwh=0.0, tomorrow_p10_kwh=0.0, tomorrow_p90_kwh=0.0,
            hourly_kw=[0.0] * 24,
        )

    monkeypatch.setattr(sc, "get_solcast_forecast", _solcast)
    await pf._prefetch_for_anlage(a, db, heute=HEUTE)
    zeile = await _zeile(db, a.id, HEUTE)
    assert zeile.solcast_prognose_stundenprofil is None


# ── 6 · HA-Ampel ────────────────────────────────────────────────────────────


async def test_eedc_mae_ohne_lernfaktor_aus_dem_day_ahead_profil(db, lernfaktor_13):
    from backend.services.prognose_genauigkeit_service import eedc_mae_prozent

    a = await factories.anlage(db)
    for i in range(1, 6):
        await _voller_tag(db, a.id, datum=HEUTE - timedelta(days=i))
    await db.commit()
    assert await eedc_mae_prozent(db, a.id, heute=HEUTE, tage=30) == (5.0, 5)


async def test_eedc_mae_ohne_profile_keine_reihe_keine_schwelle(db, lernfaktor_13):
    from backend.services.prognose_genauigkeit_service import eedc_mae_prozent

    a = await factories.anlage(db)
    for i in range(1, 6):
        await _voller_tag(db, a.id, datum=HEUTE - timedelta(days=i), pv_prognose_stundenprofil=None)
    await db.commit()
    assert await eedc_mae_prozent(db, a.id, heute=HEUTE, tage=30) == (None, 0)


# ── 7 · Feldlisten ──────────────────────────────────────────────────────────


def test_eedc_abendstand_in_beiden_prognose_feldlisten():
    """Ohne Eintrag in ``_PROGNOSE_FELDER_RETTEN`` löschte «Tag neu aggregieren» den Wert still (Delete-and-Recreate)."""
    from backend.api.routes.live_wetter import _TZ_SCHREIBFELDER_PROGNOSE
    from backend.services.energie_profil.aggregator import _PROGNOSE_FELDER_RETTEN

    assert "pv_prognose_eedc_final_kwh" in _PROGNOSE_FELDER_RETTEN
    assert "pv_prognose_eedc_final_kwh" in _TZ_SCHREIBFELDER_PROGNOSE
    assert "pv_prognose_eedc_final_kwh" in TagesZusammenfassung.__table__.columns


# ── 8 · Päckchen CC: Zeitpunkt «Mittag» ─────────────────────────────────────

_MITTAG = {
    "pv_prognose_eedc_mittag_kwh": 41.0,
    "pv_prognose_om_mittag_kwh": 45.0,
    "solcast_mittag_kwh": 39.0,
    "sfml_mittag_kwh": 43.0,
}


def _um(stunde: int, minute: int = 0):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime(2026, 11, 9, stunde, minute, tzinfo=ZoneInfo("Europe/Berlin"))


async def test_mittag_first_write_ab_zwoelf(db, sitzung_ist_testdb):
    """11:59 schreibt nicht, 12:10 schreibt, 13:00 überschreibt nicht — je Spalte, solange sie leer ist."""
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    tag = HEUTE
    await lw._speichere_prognose(a.id, tag, 20.0, mittag_werte=_MITTAG, jetzt=_um(11, 59))
    zeile = await _zeile(db, a.id, tag)
    assert all(getattr(zeile, f) is None for f in _MITTAG), "vor 12:00 kein Mittagsstand"
    await lw._speichere_prognose(
        a.id, tag, 20.0, jetzt=_um(12, 10),
        mittag_werte={**_MITTAG, "sfml_mittag_kwh": None},   # SFML hat im ersten Lauf nichts (Prefetch liest es nicht)
    )
    zeile = await _zeile(db, a.id, tag)
    assert zeile.pv_prognose_eedc_mittag_kwh == 41.0 and zeile.pv_prognose_om_mittag_kwh == 45.0
    assert zeile.solcast_mittag_kwh == 39.0 and zeile.sfml_mittag_kwh is None
    await lw._speichere_prognose(
        a.id, tag, 20.0, jetzt=_um(13, 0),
        mittag_werte={k: v + 10 for k, v in _MITTAG.items()},
    )
    zeile = await _zeile(db, a.id, tag)
    assert zeile.pv_prognose_eedc_mittag_kwh == 41.0, "13:00 überschreibt nicht"
    assert zeile.sfml_mittag_kwh == 53.0, "eine leere Spalte füllt der nächste Lauf (je Spalte first-write)"


async def test_mittag_beim_anlegen_der_zeile(db, sitzung_ist_testdb):
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    await lw._speichere_prognose(a.id, HEUTE, 20.0, mittag_werte=_MITTAG, jetzt=_um(12, 30))
    zeile = await _zeile(db, a.id, HEUTE)
    assert zeile.pv_prognose_eedc_mittag_kwh == 41.0 and zeile.sfml_mittag_kwh == 43.0


async def test_mittag_spaeter_erster_lauf_schreibt_nicht(db, sitzung_ist_testdb):
    """N-800: der erste Lauf erst ab 14:00 (Ausfall über Mittag) ist kein Mittag-Stand — alle Spalten bleiben leer;
    13:59 liegt noch im Fenster."""
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    await lw._speichere_prognose(a.id, HEUTE, 20.0, mittag_werte=_MITTAG, jetzt=_um(17, 41))
    await lw._speichere_prognose(a.id, HEUTE, 20.0, mittag_werte=_MITTAG, jetzt=_um(14, 0))
    zeile = await _zeile(db, a.id, HEUTE)
    assert all(getattr(zeile, f) is None for f in _MITTAG), "ab 14:00 kein Mittagsstand"
    await lw._speichere_prognose(a.id, HEUTE, 20.0, mittag_werte=_MITTAG, jetzt=_um(13, 59))
    zeile = await _zeile(db, a.id, HEUTE)
    assert zeile.pv_prognose_eedc_mittag_kwh == 41.0 and zeile.sfml_mittag_kwh == 43.0


async def test_mittag_eedc_null_wird_nicht_geschrieben(db, sitzung_ist_testdb):
    """N-800: «IST bisher 0 + Rest 0» ist kein Prognosestand — die eedc-Spalte bleibt leer, die übrigen schreiben;
    ein späterer Lauf im Fenster mit echtem Stand füllt sie."""
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    await lw._speichere_prognose(
        a.id, HEUTE, 20.0, jetzt=_um(12, 5), mittag_werte={**_MITTAG, "pv_prognose_eedc_mittag_kwh": 0.0},
    )
    zeile = await _zeile(db, a.id, HEUTE)
    assert zeile.pv_prognose_eedc_mittag_kwh is None
    assert zeile.pv_prognose_om_mittag_kwh == 45.0 and zeile.solcast_mittag_kwh == 39.0
    await lw._speichere_prognose(a.id, HEUTE, 20.0, mittag_werte=_MITTAG, jetzt=_um(12, 50))
    assert (await _zeile(db, a.id, HEUTE)).pv_prognose_eedc_mittag_kwh == 41.0


async def test_mittag_gespeicherte_eedc_null_ist_nicht_erhoben(db, uhr):
    """N-800: Bestandszeilen mit eedc-Mittag 0,0 (12.11.2026) lesen sich als «nicht erhoben» — die übrigen Quellen
    des Tages bleiben sichtbar, die Güte zählt den Tag für eedc nicht."""
    a = await factories.anlage(db)
    await _voller_tag(db, a.id, **{**_MITTAG, "pv_prognose_eedc_mittag_kwh": 0.0})
    assert await _prognosen(db, a.id, "mittag") == (None, 45.0, 39.0, 43.0)
    tag = await _tag(db, a.id, "mittag")
    assert "eedc" not in tag.werte and tag.werte["openmeteo"] == 45.0


async def test_mittag_nimmt_die_mittagsstaende(db, uhr):
    a = await factories.anlage(db)
    await _voller_tag(db, a.id, **_MITTAG)
    assert await _prognosen(db, a.id, "mittag") == (41.0, 45.0, 39.0, 43.0)
    tag = await _tag(db, a.id, "mittag")
    assert (tag.werte["eedc"], tag.werte["openmeteo"]) == (41.0, 45.0)


async def test_tag_ohne_mittag_ist_nicht_erhoben(db, uhr):
    a = await factories.anlage(db)
    await _voller_tag(db, a.id)
    assert await _prognosen(db, a.id, "mittag") == (None, None, None, None)
    tag = await _tag(db, a.id, "mittag")
    assert (tag.werte, tag.grund, tag.ist_kwh) == ({}, "keine_prognose", 40.0)


async def test_kaskade_first_write_wie_die_profile(db, sitzung_ist_testdb):
    import backend.api.routes.live_wetter as lw

    a = await factories.anlage(db)
    await lw._speichere_prognose(a.id, HEUTE, 20.0, kaskade_stundenprofil=_profil(22.0))
    await lw._speichere_prognose(a.id, HEUTE, 20.0, kaskade_stundenprofil=_profil(30.0))
    assert sum((await _zeile(db, a.id, HEUTE)).pv_prognose_kaskade_stundenprofil) == 22.0


def test_mittag_und_kaskade_in_beiden_prognose_feldlisten():
    from backend.api.routes.live_wetter import _TZ_SCHREIBFELDER_PROGNOSE
    from backend.services.energie_profil.aggregator import _PROGNOSE_FELDER_RETTEN

    for feld in (*_MITTAG, "pv_prognose_kaskade_stundenprofil"):
        assert feld in _PROGNOSE_FELDER_RETTEN and feld in _TZ_SCHREIBFELDER_PROGNOSE
        assert feld in TagesZusammenfassung.__table__.columns


# ── 9 · Stufe C4 (O-10): keine Empfehlung, SFML zählt wie jede Quelle ───────────────────────────────────────────────


async def test_sfml_zaehlt_wie_jede_quelle_ohne_empfehlung(db, uhr):
    """Umkehr der Regel des Päckchens CC («SFML zählt nicht», Tom-HA): an der einzigen Anlage mit Mitschrift steht SFML im
    Quellen-Vergleich mit denselben Kennzahlen über dieselben Tage wie eedc, Open-Meteo und Solcast — 15 Tage, SFML liegt
    am nächsten am Ist (41 gegen 40). Die Prognosegüte (Mindestfall) zählt eigene Tage: 14, der erste der 15 Tage hat kein
    «wie gestern». Eine Empfehlung oder Rangfolge trägt die Antwort nicht mehr. Gegenprobe im selben Test: ohne die Stände
    der Mitschrift hat SFML keine Zeile (die alte Spalte ``sfml_prognose_stundenprofil`` zählt für SFML nicht)."""
    a = await _anlage_mit_mitschrift(db)
    for i in range(1, 16):
        d = HEUTE - timedelta(days=i)
        await _voller_tag(db, a.id, datum=d)
        db.add(_stand(a.id, "sfml", d - timedelta(days=1), 23, d, 41.0))
    await db.flush()
    r = await _route(db, a.id, "day_ahead")
    z = _quellen(r)
    assert (r.quellen_vergleich.tage, r.quellen_vergleich.belastbar, r.guete.tage) == (15, False, 14)
    assert {q: z[q].tagesfehler_kwh for q in ("eedc", "openmeteo", "solcast", "sfml")} == {
        "eedc": 2.0, "openmeteo": 4.0, "solcast": 8.0, "sfml": 1.0}
    assert [q for q in z] == ["eedc", "openmeteo", "solcast", "sfml"], "Reihenfolge der Quellen, kein Rang"
    assert [q for q in _zeilen(r)] == ["eedc", "openmeteo", "wie_gestern"], "Prognosegüte: nur der Mindestfall"
    assert not {"beste_quelle", "beste_quelle_mae_prozent"} & set(r.model_dump())
    from backend.models.prognose_stand import PrognoseStand
    await db.execute(PrognoseStand.__table__.delete().where(PrognoseStand.anlage_id == a.id))
    assert "sfml" not in _quellen(await _route(db, a.id, "day_ahead")), "Gegenprobe: ohne Stände keine SFML-Zeile"


async def test_n835_migration_leert_nur_den_eedc_mittagsstand(db):
    """N-835: die gespeicherten eedc-Mittagsstände (alte Regel «IST + Rest ab der Uhr») werden einmalig «nicht erhoben»;
    Open-Meteo, Solcast, SFML am Mittag, der eedc-Abendstand und die Profile bleiben. Ein zweiter Lauf ändert nichts."""
    from backend.services.migrations.migrate_n835_eedc_mittag import NAME, migriere

    a = await factories.anlage(db)
    await _voller_tag(db, a.id, **_MITTAG)
    await _voller_tag(db, a.id, datum=GESTERN - timedelta(days=1))          # Tag ohne Mittagsstand
    await db.commit()
    assert NAME == "n835_eedc_mittag_zuruecksetzen"

    assert await migriere(db) == 1
    await db.commit()
    z = (await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == a.id, TagesZusammenfassung.datum == GESTERN,
    ).execution_options(populate_existing=True))).scalar_one()      # der SQL-Weg der Migration läuft am Objekt vorbei
    assert z.pv_prognose_eedc_mittag_kwh is None
    assert (z.pv_prognose_om_mittag_kwh, z.solcast_mittag_kwh, z.sfml_mittag_kwh) == (45.0, 39.0, 43.0)
    assert z.pv_prognose_eedc_final_kwh == 39.0 and sum(z.pv_prognose_stundenprofil) == pytest.approx(42.0)
    assert await migriere(db) == 0, "zweiter Lauf: nichts mehr zu leeren"


# ── 10 · «App: Prognose-Seiten» C3: Güte in kWh (K3-3, K3-2), Nutzen der Korrektur (K3-4), Regel F-21 ───────────────


def test_guete_kennzahlen_raender_und_nutzen_ohne_datenbank(monkeypatch):
    """K3-3/K3-4 Punkt 7 — Layer ohne Datenbank: die vier Kennzahlen, ``ΣI = 0``, ein Tag, die Treffer-Untergrenze 1 kWh
    (Gegenprobe: ohne sie fällt der trübe Tag heraus), Monatsmittel je Tag, Nutzen (Gegenprobe: roh und korrigiert
    vertauscht ⇒ das Vorzeichen kippt)."""
    from backend.core.berechnungen import prognose_genauigkeit as pg

    paare = [(12.0, 10.0), (8.0, 10.0), (13.5, 10.0), (1.8, 1.0)]
    k = pg.guete_kennzahlen(paare)
    # Σ|P−I| = 2 + 2 + 3,5 + 0,8 = 8,3 → 8,3 ÷ 4 = 2,075; Σ(P−I) = 4,3 → 1,075; ΣI = 31 → 8,3 ÷ 31 = 26,8 %.
    assert (k.tage, k.tagesfehler_kwh, k.schieflage_kwh, k.fehler_je_ertrag_prozent) == (4, 2.1, 1.1, 27)
    # Treffer: 2 ≤ 2,5 · 2 ≤ 2,5 · 3,5 > 2,5 · 0,8 ≤ max(0,25; 1,0) — der trübe Tag trifft nur über die Untergrenze.
    assert (k.treffer_tage, k.treffer_prozent) == (3, 75)
    monkeypatch.setattr(pg, "TREFFER_UNTERGRENZE_KWH", 0.0)
    assert pg.guete_kennzahlen(paare).treffer_tage == 2, "Gegenprobe: ohne Untergrenze zählt der trübe Tag nicht"
    monkeypatch.undo()

    ein_tag = pg.guete_kennzahlen([(0.5, 0.0)])
    assert ein_tag.fehler_je_ertrag_prozent is None, "ΣI = 0: kein Fehler ÷ Ertrag"
    assert (ein_tag.tage, ein_tag.tagesfehler_kwh, ein_tag.schieflage_kwh, ein_tag.treffer_prozent) == (1, 0.5, 0.5, 100)
    assert pg.guete_kennzahlen([]) is None, "kein Tag ist keine Güte von 0"

    assert pg.monatsmittel_je_tag_kwh(310.0, 2026, 12) == 10.0
    assert pg.monatsmittel_je_tag_kwh(290.0, 2028, 2) == 10.0, "Schaltjahr: 29 Tage"

    # K3-9 / O-7: die Kalender-Stufe folgt der Treffer-Regel; Gegenprobe ohne Untergrenze: der trübe Tag wird «zu_hoch».
    assert [pg.kalender_tag(p, i) for p, i in paare] == [(2.0, "treffer"), (-2.0, "treffer"), (3.5, "zu_hoch"),
                                                       (0.8, "treffer")]
    assert pg.kalender_tag(6.0, 10.0) == (-4.0, "zu_niedrig") and pg.kalender_tag(10.04, 10.0) == (0.0, "treffer")
    monkeypatch.setattr(pg, "TREFFER_UNTERGRENZE_KWH", 0.0)
    assert pg.kalender_tag(1.8, 1.0) == (0.8, "zu_hoch"), "Gegenprobe: ohne Untergrenze kein Treffer"
    monkeypatch.undo()
    # C5 (12.12.2026): der Treffer-Bereich der Stände ist dieselbe Regel — Ränder gehören dazu; unter 4 kWh trägt die
    # Untergrenze (Ist 1 ⇒ 0 … 2). Gegenprobe ohne Untergrenze: der Bereich schrumpft auf ± 25 %.
    assert pg.treffer_bereich_kwh(10.0) == (7.5, 12.5) and pg.treffer_bereich_kwh(1.0) == (0.0, 2.0)
    assert pg.treffer_bereich_kwh(0.0) == (-1.0, 1.0), "Ist 0: die untere Grenze darf unter 0 liegen (Zahl, keine Achse)"
    for p, i in paare:
        unten, oben = pg.treffer_bereich_kwh(i)
        assert pg.ist_treffer(p, i) == (unten <= p <= oben), (p, i)
    monkeypatch.setattr(pg, "TREFFER_UNTERGRENZE_KWH", 0.0)
    assert pg.treffer_bereich_kwh(1.0) == (0.75, 1.25), "Gegenprobe: ohne Untergrenze nur ± 25 %"
    monkeypatch.undo()
    # O-8: die Wetterlage eines Tages = die Klasse der meisten Stunden mit Strahlung; Gleichstand ⇒ wechselhaft.
    from backend.services.wetter.utils import klassifiziere_tag
    klar, diffus, nacht = (300.0, 10.0, 0.0, 1), (200.0, 90.0, 0.0, 3), (0.0, 90.0, 0.0, 3)
    assert klassifiziere_tag([klar, klar, diffus, nacht, nacht, nacht]) == "klar", "Nachtstunden zählen nicht"
    assert klassifiziere_tag([klar, diffus]) == "wechselhaft" and klassifiziere_tag([nacht]) is None
    assert klassifiziere_tag([(300.0, None, 1.0, None)]) == "wechselhaft", "Niederschlag"

    assert pg.korrektur_nutzen_tag_kwh(14.0, 11.0, 10.0) == 3.0
    assert pg.korrektur_nutzen_tag_kwh(11.0, 14.0, 10.0) == -3.0, "Gegenprobe: vertauscht kippt das Vorzeichen"
    assert pg.korrektur_nutzen_tag_kwh(None, 11.0, 10.0) is None and pg.korrektur_nutzen_tag_kwh(14.0, 11.0, None) is None
    assert pg.mittel_je_tag_kwh([3.0, -1.0]) == 1.0 and pg.mittel_je_tag_kwh([]) is None


async def _anlage_mit_mitschrift(db, **felder):
    """Eine Anlage, an die die Mitschrift schreibt (Koordinaten, aktive PV mit String) — ``schreibt_mitschrift``."""
    a = await factories.anlage(db, latitude=51.0, longitude=11.0, **felder)
    await factories.investition(
        db, a.id, "pv-module", leistung_kwp=10.0, ausrichtung="Süd", neigung_grad=30, aktiv=True, parameter={},
    )
    return a


def _stand(anlage_id, quelle, stand_tag, stunde, zieltag, kwh, modell_tag_kwh=None):
    from datetime import datetime
    from backend.models.prognose_stand import PrognoseStand
    return PrognoseStand(anlage_id=anlage_id, quelle=quelle, stand_tag=stand_tag, stunde=stunde, zieltag=zieltag, kwh=kwh,
                         modell_tag_kwh=modell_tag_kwh, erstellt_am=datetime(2026, 1, 1))


def _zeilen(r) -> dict:
    """Die Zeilen der Tabelle «Prognosegüte» (Mindestfall)."""
    return {z.quelle: z for z in r.guete.zeilen}


def _quellen(r) -> dict:
    """Die Zeilen der Tabelle «Quellen-Vergleich» (jede gezählte Quelle, eigene gemeinsame Tage)."""
    return {z.quelle: z for z in r.quellen_vergleich.zeilen}


async def _route_stand(db, anlage_id, stand):
    from backend.api.routes.prognosen import get_prognosen_genauigkeit
    return await get_prognosen_genauigkeit(anlage_id=anlage_id, tage=30, zeitpunkt="day_ahead", stand=stand, db=db)


async def test_guete_in_kwh_je_stand_mit_vergleichsgroessen_und_nutzen(db, uhr, monkeypatch):
    """K3-3, K3-2, K3-4 an der Route: drei Tage im Oktober, Ist 10 · 20 · 30 kWh, dazu das Ist des Tags vor dem Fenster
    (9.10., 12 kWh) für «wie gestern» des ersten Tags. Stand «Vortag» aus den Tageszeilen, SFML aus der Mitschrift (K3-2,
    keine Ausnahme mehr), «Morgen»/«Mittag»/«Abend» aus der Mitschrift; Monatsmittel aus der aktiven PVGIS-Prognose
    (Oktober 310 kWh ⇒ 10 kWh je Tag); Nutzen je Monat."""
    from datetime import datetime
    from backend.models.pvgis_prognose import PVGISMonatsprognose, PVGISPrognose

    a = await _anlage_mit_mitschrift(db)
    t1, t2, t3 = date(2026, 10, 10), date(2026, 10, 11), date(2026, 10, 12)     # Fenster ab 10.10. (HEUTE − 30)
    db.add(TagesZusammenfassung(anlage_id=a.id, datum=t1 - timedelta(days=1), komponenten_kwh={"pv_1": 12.0}))
    for d, ist, eedc, om, sc in ((t1, 10.0, 12.0, 15.0, 10.0), (t2, 20.0, 18.0, 25.0, 20.0), (t3, 30.0, 33.0, 20.0, 30.0)):
        db.add(TagesZusammenfassung(
            anlage_id=a.id, datum=d, komponenten_kwh={"pv_1": ist}, pv_prognose_stundenprofil=_profil(eedc),
            lern_soll_stundenprofil_kwh=_profil(om), solcast_prognose_stundenprofil=_profil(sc),
            sfml_prognose_stundenprofil=_profil(ist + 5.0),                   # alte Spalte — die neue Güte liest sie nicht
        ))
        db.add(_stand(a.id, "sfml", d - timedelta(days=1), 23, d, ist + 1.0))   # «Vortag»
        db.add(_stand(a.id, "sfml", d - timedelta(days=1), 22, d, ist + 9.0))   # früherer Stand des Vortags
        db.add(_stand(a.id, "sfml", d, 7, d, ist - 1.0))                      # «Morgen» (letzter 6–8)
        db.add(_stand(a.id, "sfml", d, 6, d, ist + 9.0))
        db.add(_stand(a.id, "sfml", d, 12, d, ist + 2.0))                     # «Mittag» (erster 12/13)
        db.add(_stand(a.id, "sfml", d, 13, d, ist + 9.0))
        db.add(_stand(a.id, "sfml", d, 23, d, ist + 0.5))                     # «Abend» (letzter des Tages)
        db.add(_stand(a.id, "eedc", d, 8, d, ist + 3.0))                      # eedc «Morgen»
        # NoxCast (N-880): ``kwh`` = «Erwartung heute» (abends der gezählte Ertrag), ``modell_tag_kwh`` = «Prognose heute».
        # Der 10.10. ist ein Tag von vor dem Bau: seine Stände tragen «Prognose heute» nicht.
        fest = (lambda x: None) if d == t1 else (lambda x: x)
        db.add(_stand(a.id, "noxcast", d, 12, d, ist + 2.5, fest(ist + 3.0)))  # «Mittag» liest weiter ``kwh``
        db.add(_stand(a.id, "noxcast", d, 16, d, ist + 6.0, fest(ist + 4.0)))
        db.add(_stand(a.id, "noxcast", d, 22, d, ist + 0.1, fest(ist + 3.0)))  # letzter Stand MIT «Prognose heute»
        db.add(_stand(a.id, "noxcast", d, 23, d, ist + 0.1))                   # «Prognose heute» nicht verfügbar
    p = PVGISPrognose(anlage_id=a.id, abgerufen_am=datetime(2026, 1, 1), latitude=51.0, longitude=11.0, neigung_grad=30.0,
                      ausrichtung_grad=0.0, jahresertrag_kwh=3000.0, spezifischer_ertrag_kwh_kwp=300.0,
                      gesamt_leistung_kwp=10.0, ist_aktiv=True)
    db.add(p)
    await db.flush()
    db.add(PVGISMonatsprognose(prognose_id=p.id, monat=10, ertrag_kwh=310.0, einstrahlung_kwh_m2=50.0))
    await db.flush()

    r = await _route_stand(db, a.id, "vortag")
    z = _zeilen(r)
    assert r.guete.stand == "vortag" and r.guete.tage == 3 and r.guete.belastbar is False
    # Kopfzeile: die gezählten Tage je Tabelle, nicht das Abfrage-Fenster (10.10.–8.11.).
    assert (r.guete.erster_tag, r.guete.letzter_tag) == ("2026-10-10", "2026-10-12")
    assert (r.quellen_vergleich.erster_tag, r.quellen_vergleich.letzter_tag) == ("2026-10-10", "2026-10-12")
    # Zwei Tabellen (K3-3 «Vergleichsmenge einer Tabelle»): Prognosegüte = Mindestfall, Quellen-Vergleich = jede Quelle.
    assert [(q, z[q].art) for q in z] == [("eedc", "quelle"), ("openmeteo", "quelle"), ("wie_gestern", "vergleich"),
                                         ("monatsmittel", "vergleich")]
    qz = _quellen(r)
    assert list(qz) == ["eedc", "openmeteo", "solcast", "sfml"] and r.quellen_vergleich.tage == 3
    assert (qz["eedc"], qz["openmeteo"]) == (z["eedc"], z["openmeteo"]), "dieselben drei Tage ⇒ dieselben Zahlen"
    # eedc: +2 −2 +3 ⇒ 7 ÷ 3 = 2,3 · Schieflage 1,0 · 7 ÷ 60 = 12 % · Treffer 3 von 3.
    assert (z["eedc"].tagesfehler_kwh, z["eedc"].schieflage_kwh, z["eedc"].fehler_je_ertrag_prozent,
            z["eedc"].treffer_tage, z["eedc"].treffer_prozent) == (2.3, 1.0, 12, 3, 100)
    # Open-Meteo: +5 +5 −10 ⇒ 6,7 · 0,0 · 33 % · Treffer nur am 11.10. (5 ≤ 5).
    assert (z["openmeteo"].tagesfehler_kwh, z["openmeteo"].schieflage_kwh, z["openmeteo"].treffer_tage) == (6.7, 0.0, 1)
    assert qz["solcast"].tagesfehler_kwh == 0.0
    assert qz["sfml"].tagesfehler_kwh == 1.0, "SFML «Vortag» = letzter Stand des Vortags aus der Mitschrift, nicht die Spalte"
    # wie gestern: 12 (Ist 9.10., vor dem Fenster) · 10 · 20 gegen 10 · 20 · 30 ⇒ 2 + 10 + 10 = 22 ÷ 3 = 7,3; −6,0.
    assert (z["wie_gestern"].tagesfehler_kwh, z["wie_gestern"].schieflage_kwh) == (7.3, -6.0)
    # Monatsmittel 10 je Tag ⇒ 0 + 10 + 20 = 10,0 · −10,0 · 50 %.
    assert (z["monatsmittel"].tagesfehler_kwh, z["monatsmittel"].fehler_je_ertrag_prozent) == (10.0, 50)
    assert r.guete.monatsmittel_fehlt is None and r.quellen_nicht_gezaehlt == []
    # Nutzen: |15−10|−|12−10| = 3 · |25−20|−|18−20| = 3 · |20−30|−|33−30| = 7 ⇒ 13 ÷ 3 = 4,3 je Tag.
    assert [(n.monat, n.nutzen_kwh_je_tag, n.tage) for n in r.korrektur_nutzen_je_monat] == [("2026-10", 4.3, 3)]

    r_morgen = await _route_stand(db, a.id, "morgen")
    morgen, morgen_q = _zeilen(r_morgen), _quellen(r_morgen)
    assert (set(morgen), set(morgen_q)) == ({"eedc", "wie_gestern", "monatsmittel"}, {"eedc", "sfml"}), \
        "«Morgen» nur aus der Mitschrift"
    assert (morgen["eedc"].tagesfehler_kwh, morgen_q["sfml"].schieflage_kwh) == (3.0, -1.0)
    r_mittag = _quellen(await _route_stand(db, a.id, "mittag"))
    assert r_mittag["sfml"].schieflage_kwh == 2.0, "erster Stand 12/13"
    assert r_mittag["noxcast"].schieflage_kwh == 2.5, "NoxCast «Mittag» = «Erwartung heute» (``kwh``), nicht «Prognose heute»"
    r_abend = await _route_stand(db, a.id, "abend")
    assert _quellen(r_abend)["sfml"].schieflage_kwh == 0.5 and "eedc" not in _zeilen(r_abend) | _quellen(r_abend), \
        "eedc «Abend» ohne Endwert: keine Zeile"
    # N-880: NoxCast «Abend» = «Prognose heute» des letzten Stands, der sie trägt (22 Uhr: Ist + 3,0) — nicht «Erwartung
    # heute» des letzten Stands (Ist + 0,1, der gezählte Ertrag), und der 23-Uhr-Stand ohne Wert verdrängt ihn nicht.
    # Gegenprobe im selben Aufruf: der 10.10. (Stände ohne «Prognose heute») hat keinen Wert und fehlt im Quellen-Vergleich,
    # der damit über 11. und 12.10. zählt; die Prognosegüte hat am Abend keine Quelle mit Wert (Tabelle ohne Tag ⇒ ``None``).
    nox_abend = _quellen(r_abend)["noxcast"]
    assert (nox_abend.tagesfehler_kwh, nox_abend.schieflage_kwh) == (3.0, 3.0)
    assert (r_abend.quellen_vergleich.tage, r_abend.quellen_vergleich.erster_tag, r_abend.quellen_vergleich.letzter_tag) \
        == (2, "2026-10-11", "2026-10-12")
    assert (r_abend.guete.tage, r_abend.guete.erster_tag, r_abend.guete.letzter_tag) == (0, None, None)
    from backend.services import prognose_staende as _ps
    alt = await _ps.stand_abend(db, a.id, "noxcast", t2)
    assert (alt.stunde, alt.kwh, alt.modell_tag_kwh) == (23, 20.1, None), \
        "Gegenprobe: die Lesestelle der übrigen Quellen nähme 23 Uhr, «Erwartung heute» 20,1 kWh"
    assert await _ps.stand_abend_fest(db, a.id, "noxcast", t1) is None, "kein Nachfüllen für Tage vor dem Bau"
    ohne_param = await get_prognosen_genauigkeit_direkt(db, a.id, "mittag")
    assert ohne_param.guete.stand == "mittag", "ohne Parameter folgt der Stand dem Zeitpunkt"

    # K3-9 «staende» (O-8): je Stunde und gezählter Quelle der Stand «ganzer Tag» für den 10.10., vom Vortag und vom Tag;
    # das Ist als Ziel. Heute läuft der Tag noch.
    from backend.api.routes.prognose_guete import get_guete, get_staende
    st = await get_staende(anlage_id=a.id, tag=t1, db=db)
    assert [(z.stand_tag, z.stunde, z.werte) for z in st.zeilen] == [
        ("2026-10-09", 22, {"sfml": 19.0}), ("2026-10-09", 23, {"sfml": 11.0}), ("2026-10-10", 6, {"sfml": 19.0}),
        ("2026-10-10", 7, {"sfml": 9.0}), ("2026-10-10", 8, {"eedc": 13.0}),
        ("2026-10-10", 12, {"sfml": 12.0, "noxcast": 12.5}), ("2026-10-10", 13, {"sfml": 19.0}),
        ("2026-10-10", 16, {"noxcast": 16.0}), ("2026-10-10", 22, {"noxcast": 10.1}),
        ("2026-10-10", 23, {"sfml": 10.5, "noxcast": 10.1})], "NoxCast je Stunde mit «Erwartung heute» (``kwh``), wie bisher"
    assert (st.quellen, st.ist_kwh, st.ist_grund, st.tagesvergleich, st.quellen_nicht_gezaehlt) == (
        ["eedc", "noxcast", "sfml"], 10.0, None, True, [])
    # C5 (12.12.2026): der Treffer-Bereich um den Ertrag aus derselben Regel wie «Treffer» — Ist 10 ⇒ 7,5 … 12,5 kWh.
    assert (st.treffer_unten_kwh, st.treffer_oben_kwh) == (7.5, 12.5)
    jetzt = await get_staende(anlage_id=a.id, tag=None, db=db)
    assert (jetzt.tag, jetzt.ist_kwh, jetzt.ist_grund, jetzt.zeilen) == (HEUTE.isoformat(), None, "heute_laeuft", [])
    assert (jetzt.treffer_unten_kwh, jetzt.treffer_oben_kwh) == (None, None), "ohne Ertrag kein Bereich"
    # Gegenprobe: derselbe Tag ohne Tagesvergleich — der Ertrag steht, ein Bereich nicht (die Güte zählt den Tag nicht).
    import backend.services.energie_profil.vergleichstage as vt

    async def _ohne_t1(*_a, **_k):
        return {t1}
    with monkeypatch.context() as mp:  # eigener Rahmen: die Fixture «uhr» patcht über dasselbe monkeypatch
        mp.setattr(vt, "tage_ohne_tagesvergleich", _ohne_t1)
        st_ohne = await get_staende(anlage_id=a.id, tag=t1, db=db)
    assert (st_ohne.ist_kwh, st_ohne.tagesvergleich, st_ohne.treffer_unten_kwh, st_ohne.treffer_oben_kwh) == (
        10.0, False, None, None)
    # «guete» ist dieselbe Tabelle wie das Feld der alten Route; jede Tageszahl nennt ihre Grundmenge.
    g = await get_guete(anlage_id=a.id, tage=30, stand="vortag", db=db)
    assert (g.guete, g.quellen_vergleich, g.korrektur_nutzen_je_monat) == (r.guete, r.quellen_vergleich,
                                                                         r.korrektur_nutzen_je_monat)
    assert (g.von, g.bis, g.zeitraum_tage, g.belastbar_ab_tagen) == ("2026-10-10", "2026-11-08", 30, 20)
    assert set(g.grundmenge) == {"guete.tage", "quellen_vergleich.tage", "korrektur_nutzen_je_monat[].tage", "tage_liste[]",
                                 "korrektur_status.tage", "lernfaktor_lerntage.tage"}
    # O-5/O-6 (Stufe C4): Quelle der Seite und «seit» der Mitschrift nur für SFML/NoxCast (eedc trägt auch Stände).
    assert (g.quelle_der_anlage, g.mitschrift_seit) == ("eedc", {"sfml": "2026-10-09", "noxcast": "2026-10-10"})

    # Gegenprobe «wie gestern»: ohne das Ist vor dem Fenster fehlt der Wert am 10.10. ⇒ zwei gemeinsame Tage der
    # Prognosegüte; der Quellen-Vergleich (ohne «wie gestern») behält seine drei.
    await db.execute(TagesZusammenfassung.__table__.delete().where(
        TagesZusammenfassung.anlage_id == a.id, TagesZusammenfassung.datum == t1 - timedelta(days=1)))
    ohne_vortag = await _route_stand(db, a.id, "vortag")
    assert (ohne_vortag.guete.tage, ohne_vortag.quellen_vergleich.tage) == (2, 3)
    assert (ohne_vortag.guete.erster_tag, ohne_vortag.quellen_vergleich.erster_tag) == ("2026-10-11", "2026-10-10"), \
        "jede Tabelle nennt ihre eigenen Grenzen"
    # Gegenprobe Nutzen: roh und korrigiert vertauscht ⇒ das Vorzeichen kippt.
    for d, eedc, om in ((t1, 12.0, 15.0), (t2, 18.0, 25.0), (t3, 33.0, 20.0)):
        zeile = await _zeile(db, a.id, d)
        zeile.pv_prognose_stundenprofil, zeile.lern_soll_stundenprofil_kwh = _profil(om), _profil(eedc)
    await db.flush()
    assert [n.nutzen_kwh_je_tag for n in (await _route_stand(db, a.id, "vortag")).korrektur_nutzen_je_monat] == [-4.3]


async def get_prognosen_genauigkeit_direkt(db, anlage_id, zeitpunkt):
    """Direktaufruf ohne ``stand`` (die Route bekommt das Query-Objekt, wie die vorhandenen Tests)."""
    from backend.api.routes.prognosen import get_prognosen_genauigkeit
    return await get_prognosen_genauigkeit(anlage_id=anlage_id, tage=30, zeitpunkt=zeitpunkt, db=db)


async def test_f21_quellen_des_home_assistant_nur_an_der_gewaehlten_oder_einzigen_anlage(db, uhr, monkeypatch):
    """Regel F-21 (Stufen-Blatt C3, Gesetzt 1) — vier Lagen, je mit Gegenprobe:
    (2) eigene Anlage plus Demo-Anlage ⇒ Solcast aus Home Assistant zählt an der eigenen ·
    (3) eine nicht gezählte Quelle mit weniger Tagen ändert «Tage» und Tagesfehler der Zeile eedc nicht ·
    (4) Anlage B ohne Wahl neben Anlage A ⇒ keine Solcast-Zeile, Grund ``nicht_gewaehlt`` (Verdacht N-869) ·
    (1) SFML an A gewählt, Home Assistant nicht erreichbar ⇒ die Zeile bleibt (``gewuenscht``, nicht ``quelle``) ·
    (5) Stufe C4 (Nebenfund 3 der Sitzung 4): eine Quelle ohne jede Spur an der Installation (NoxCast: kein Stand, nicht
    gewählt) wird nicht genannt und zählt nicht; Gegenprobe: ein Stand irgendwo ⇒ genannt ·
    (6) Stufe C4, «Vergleichsmenge je Tabelle» (K3-3 Punkt 2): eine fremde Quelle mit weniger Tagen (Solcast, 3 von 5)
    kürzt nur den Quellen-Vergleich — Prognosegüte, Tage-Liste, Fehlerkalender und erste Gruppierung zählen über die Tage
    des Mindestfalls; der Kalender einer fremden Quelle färbt die Tage des Mindestfalls, an denen sie einen Wert hat.
    Gegenprobe im selben Test: zählte die Prognosegüte die fremden Quellen mit, fiele sie auf deren Tage."""
    from backend.services import community_senden, ha_state_service, prognose_genauigkeit_service, prognose_router
    from backend.services.prognose_genauigkeit_service import guete_tabellen, quellen_der_anlage

    class _OhneHA:
        is_available = False
    monkeypatch.setattr(ha_state_service, "get_ha_state_service", lambda: _OhneHA())

    a = await _anlage_mit_mitschrift(db, anlagenname="A")
    demo = await _anlage_mit_mitschrift(db, anlagenname="Demo")
    await factories.monatsdaten(db, demo.id, 2025, 1, datenquelle="demo")
    tage = [GESTERN - timedelta(days=i) for i in range(4, -1, -1)]                  # 4.11. … 8.11.
    # eedc: Fehler +1 · +1 · +1 · +5 · +5 (Ist 20); Solcast nur an den ersten drei Tagen (wie eine Integration, die
    # später dazukam); SFML-Stände «Vortag» an allen Tagen.
    for i, d in enumerate(tage):
        felder = dict(anlage_id=a.id, datum=d, komponenten_kwh={"pv_1": 20.0},
                      pv_prognose_stundenprofil=_profil(21.0 if i < 3 else 25.0))
        if i < 3:
            felder["solcast_prognose_stundenprofil"] = _profil(30.0)
        db.add(TagesZusammenfassung(**felder))
        db.add(_stand(a.id, "sfml", d - timedelta(days=1), 23, d, 22.0))
    await db.flush()

    # (2) A + Demo: A ist die einzige echte Anlage mit Mitschrift ⇒ Solcast zählt; gemeinsame Tage = Tage mit Solcast
    #     und «wie gestern» (5.11., 6.11.).
    r = await _route(db, a.id, "day_ahead")
    assert "solcast" in _quellen(r) and r.quellen_nicht_gezaehlt == []
    # (6) Vergleichsmenge je Tabelle: Prognosegüte (eedc, «wie gestern») über 5.–8.11., Quellen-Vergleich (eedc, Solcast,
    #     SFML) über die Tage, an denen jede Quelle einen Wert hat (4.–6.11.).
    assert (r.guete.tage, [q for q in _zeilen(r)], _zeilen(r)["eedc"].tagesfehler_kwh) == (4, ["eedc", "wie_gestern"], 3.0)
    assert (r.quellen_vergleich.tage, list(_quellen(r)), _quellen(r)["eedc"].tagesfehler_kwh) == (
        3, ["eedc", "solcast", "sfml"], 1.0)
    await _vergleichsmenge_je_tabelle(db, a.id)
    mindestfall = prognose_genauigkeit_service.MINDESTFALL_ZEILEN
    monkeypatch.setattr(prognose_genauigkeit_service, "MINDESTFALL_ZEILEN",
                        (*mindestfall, ("solcast", "quelle"), ("sfml", "quelle")))
    from backend.api.routes.prognose_guete import get_guete_kalender
    gegen6 = await get_guete_kalender(anlage_id=a.id, tage=30, stand="vortag", quelle=None, db=db)
    assert ((await _route(db, a.id, "day_ahead")).guete.tage, gegen6.tage_mit_abweichung) == (2, 2), \
        "Gegenprobe: mit den fremden Quellen in der Prognosegüte fiele sie (und der Kalender) auf 5. und 6.11."
    monkeypatch.setattr(prognose_genauigkeit_service, "MINDESTFALL_ZEILEN", mindestfall)
    echt_demo = community_senden.ist_demo_anlage
    monkeypatch.setattr(community_senden, "ist_demo_anlage", lambda *_a, **_k: _falsch())
    gegen = await _route(db, a.id, "day_ahead")
    assert "solcast" not in _quellen(gegen), "Gegenprobe: zählte die Demo-Anlage mit, wäre Solcast verborgen"
    assert {(q.quelle, q.grund) for q in gegen.quellen_nicht_gezaehlt} >= {("solcast", "nicht_gewaehlt")}
    monkeypatch.setattr(community_senden, "ist_demo_anlage", echt_demo)

    # (3) Anlage B dazu ⇒ an A zählt keine Quelle des Home Assistant mehr; eedc über alle Tage mit «wie gestern».
    b = await _anlage_mit_mitschrift(db, anlagenname="B")
    for d in tage:     # B mit anderem Ist; Solcast aus Home Assistant liegt auch an B (der Prefetch speichert ihn dort)
        db.add(TagesZusammenfassung(anlage_id=b.id, datum=d, komponenten_kwh={"pv_1": 5.0}, solcast_prognose_kwh=30.0,
                                    pv_prognose_stundenprofil=_profil(6.0), solcast_prognose_stundenprofil=_profil(30.0)))
    await db.flush()
    r = await _route(db, a.id, "day_ahead")
    z = _zeilen(r)
    assert set(z) == {"eedc", "wie_gestern"} and r.guete.tage == 4
    assert z["eedc"].tagesfehler_kwh == 3.0, "eedc über 5.–8.11.: (1 + 1 + 5 + 5) ÷ 4"
    # (5) NoxCast hat an der Installation keine Spur (kein Stand, nirgends gewählt) ⇒ nicht genannt; Solcast (Tageszeilen)
    #     und SFML (Stände) gibt es.
    assert {(q.quelle, q.grund) for q in r.quellen_nicht_gezaehlt} == {
        ("solcast", "nicht_gewaehlt"), ("sfml", "nicht_gewaehlt")}
    assert (await quellen_der_anlage(db, a))["noxcast"] == "nicht_vorhanden", "zählt nicht, auch ohne Nennung"
    nox = _stand(b.id, "noxcast", date(2026, 10, 1), 20, date(2026, 10, 2), 3.0)
    db.add(nox)
    await db.flush()
    assert ("noxcast", "nicht_gewaehlt") in {(q.quelle, q.grund) for q in (await _route(db, a.id, "day_ahead"))
                                             .quellen_nicht_gezaehlt}, "Gegenprobe: ein Stand an B ⇒ NoxCast genannt"
    await db.delete(nox)
    await db.flush()
    # Gegenprobe: erst die Schnittmenge über alle Quellen, dann die nicht gezählten weggefiltert ⇒ Tage schrumpfen.
    tz = (await db.execute(select(TagesZusammenfassung).where(TagesZusammenfassung.anlage_id == a.id))).scalars().all()
    from backend.services.energie_profil.kanal_stunden import pv_ist_je_tag
    ist = await pv_ist_je_tag(db, a.id, tz)
    alle = (await guete_tabellen(db, a.id, tz, ist, set(), "vortag", {q: None for q in ("eedc", "solcast", "sfml")})
            ).quellen_vergleich
    eedc_spaet = [k for name, _art, k in alle.zeilen if name == "eedc"][0]
    assert alle.tage == 3 and eedc_spaet.tagesfehler_kwh == 1.0, "Gegenprobe: Filter nach der Schnittmenge"

    # (4) An B: keine Solcast-Zeile, Grund «nicht gewählt» (die alten Felder, die Solcast dort zählten, sind entfallen).
    rb = await _route(db, b.id, "day_ahead")
    assert "solcast" not in _quellen(rb)
    assert ("solcast", "nicht_gewaehlt") in {(q.quelle, q.grund) for q in rb.quellen_nicht_gezaehlt}
    b.prognose_quelle = "solcast"
    await db.flush()
    rb = await _route(db, b.id, "day_ahead")
    assert _quellen(rb)["solcast"].tagesfehler_kwh == 25.0, "Gegenprobe: an B gewählt ⇒ die Zeile steht (b)"
    b.prognose_quelle = None

    # (4) auch für die Lese-Routen «staende» und «heute» (K3-9): an B kein SFML-Stand, keine SFML-Linie — mit Grund;
    #     Gegenprobe: an B gewählt ⇒ Stand und Linie stehen.
    from backend.api.routes.aussicht_heute import _quellen_linien
    from backend.api.routes.prognose_guete import get_staende
    db.add(_stand(b.id, "sfml", GESTERN, 9, GESTERN, 7.0))
    linie = _stand(b.id, "sfml", HEUTE, 7, HEUTE, 8.0)
    linie.stundenprofil = _profil(8.0)
    db.add(linie)
    db.add(_stand(b.id, "eedc", GESTERN, 9, GESTERN, 6.5))
    await db.flush()
    sb = await get_staende(anlage_id=b.id, tag=GESTERN, db=db)
    assert [z.werte for z in sb.zeilen] == [{"eedc": 6.5}] and sb.ist_kwh == 5.0
    assert ("sfml", "nicht_gewaehlt") in {(q.quelle, q.grund) for q in sb.quellen_nicht_gezaehlt}
    linien, ohne = await _quellen_linien(db, b, HEUTE, "eedc")
    assert linien == [] and ("sfml", "nicht_gewaehlt") in {(q.quelle, q.grund) for q in ohne}
    b.prognose_quelle = "sfml"
    await db.flush()
    assert [z.werte for z in (await get_staende(anlage_id=b.id, tag=GESTERN, db=db)).zeilen] == [
        {"eedc": 6.5, "sfml": 7.0}], "Gegenprobe: an B gewählt ⇒ der SFML-Stand steht"
    linien, _ = await _quellen_linien(db, b, HEUTE, "eedc")
    assert [(li.quelle, li.stand_stunde, li.kwh) for li in linien] == [("sfml", 7, 8.0)]
    from backend.api.routes.prognose_guete import get_guete
    gb = await get_guete(anlage_id=b.id, tage=30, stand="vortag", db=db)
    assert (gb.quelle_der_anlage, gb.mitschrift_seit) == ("sfml", {"sfml": GESTERN.isoformat()})
    b.prognose_quelle = None
    await db.flush()
    gb = await get_guete(anlage_id=b.id, tage=30, stand="vortag", db=db)
    assert (gb.quelle_der_anlage, gb.mitschrift_seit) == ("eedc", {}), "Gegenprobe: nicht gezählt ⇒ kein «seit»"
    b.prognose_quelle = None
    await db.flush()

    # (1) SFML an A gewählt, Home Assistant nicht erreichbar (Rückfall auf eedc) ⇒ die SFML-Zeile bleibt.
    a.prognose_quelle = "sfml"
    await db.flush()
    assert prognose_router.resolve_prognose_quelle(a).quelle == "eedc", "Rückfall greift"
    z = _quellen(await _route(db, a.id, "day_ahead"))
    assert z["sfml"].tagesfehler_kwh == 2.0 and "solcast" not in z
    echt = prognose_router.resolve_prognose_quelle

    def _liest_quelle(anlage):
        res = echt(anlage)
        res.gewuenscht = res.quelle
        return res
    monkeypatch.setattr(prognose_router, "resolve_prognose_quelle", _liest_quelle)
    assert "sfml" not in _quellen(await _route(db, a.id, "day_ahead")), "Gegenprobe: mit `quelle` wäre die Zeile weg"
    monkeypatch.setattr(prognose_router, "resolve_prognose_quelle", echt)

    # Eine Anlage ohne Koordinaten: an sie schreibt die Mitschrift nicht. NoxCast gibt es an der Installation nicht.
    c = await factories.anlage(db, anlagenname="C")
    qc = await quellen_der_anlage(db, c)
    assert (qc["sfml"], qc["noxcast"], qc["eedc"]) == ("keine_mitschrift", "nicht_vorhanden", None)
    from backend.services.prognose_genauigkeit_service import nicht_gezaehlt_genannt
    assert [q for q, _g in nicht_gezaehlt_genannt(qc)] == ["solcast", "sfml"]


async def _falsch():
    return False


async def _vergleichsmenge_je_tabelle(db, anlage_id):
    """(6) der F-21-Probe: Tage-Liste, Fehlerkalender (Quelle der Seite und eine fremde) und die zwei Gruppierungen der
    Route «guete/lagen» — je Tabelle ihre eigenen Tage (4.–8.11.: Solcast 4.–6.11., «wie gestern» ab 5.11.)."""
    from backend.api.routes.prognose_guete import get_guete, get_guete_kalender, get_guete_lagen
    g = await get_guete(anlage_id=anlage_id, tage=30, stand="vortag", db=db)
    assert [t.datum for t in g.tage_liste if t.grund is None] == ["2026-11-05", "2026-11-06", "2026-11-07", "2026-11-08"]
    assert {t.datum: t.werte.get("solcast") for t in g.tage_liste if t.datum >= "2026-11-04"} == {
        "2026-11-04": 30.0, "2026-11-05": 30.0, "2026-11-06": 30.0, "2026-11-07": None, "2026-11-08": None}, \
        "die Tage tragen weiter die Werte der fremden Quellen (7-Tage-Vergleich)"
    k = await get_guete_kalender(anlage_id=anlage_id, tage=30, stand="vortag", quelle=None, db=db)
    assert (k.quelle, k.quelle_in_prognoseguete, k.tage, k.tage_mit_abweichung) == ("eedc", True, 4, 4)
    ks = await get_guete_kalender(anlage_id=anlage_id, tage=30, stand="vortag", quelle="solcast", db=db)
    gruende = {t.datum: t.grund or t.stufe for t in ks.tage_liste if t.datum >= "2026-11-04"}
    assert (ks.quelle_in_prognoseguete, ks.tage, ks.tage_mit_abweichung) == (False, 4, 2)
    assert gruende == {"2026-11-04": "nicht_in_allen_zeilen", "2026-11-05": "zu_hoch", "2026-11-06": "zu_hoch",
                       "2026-11-07": "keine_prognose", "2026-11-08": "keine_prognose"}
    lagen = await get_guete_lagen(anlage_id=anlage_id, tage=30, stand="vortag", db=db)
    q = lagen.quellen_vergleich
    assert (lagen.tage, sum(m.tage for m in lagen.monate), q.tage, sum(m.tage for m in q.monate)) == (4, 4, 3, 3)
    assert [z.quelle for z in q.monate[0].zeilen] == ["eedc", "solcast", "sfml"]
    assert {"quellen_vergleich.tage", "quellen_vergleich.monate[].tage"} <= set(lagen.grundmenge)


async def test_tag_ohne_pv_schluessel_ist_in_der_guete_kein_ist(db, uhr, monkeypatch):
    """«App: Prognose-Seiten» C3, Sitzung 4, Punkt 0 — ein fehlender Wert der Quelle ist keine 0: ein Tag, dessen
    Komponenten keinen PV-Schlüssel tragen (13.10.: nur Wärmepumpe), zählt in den Feldern ``guete`` und
    ``korrektur_nutzen_je_monat`` nicht; ein Tag mit PV-Schlüssel und Wert 0 (11.10.) bleibt ein Ist von 0. ``pv_ist_je_tag``
    (Lernfaktor, Daten-Checker, Reparatur) bleibt bitgleich (der Tag ist dort 0,0). Stufe C4 (O-10): die Tage der Route
    tragen am Tag ohne PV-Schlüssel kein Ist (der 7-Tage-Vergleich zeigt «—», nicht «IST 0,0»), aber die Prognosen; dazu
    Wettersymbol und die Tage des Lernfaktors."""
    from backend.services.energie_profil import kanal_stunden as ks
    from backend.services.energie_profil import pv_ist_heute

    a = await _anlage_mit_mitschrift(db)
    t0, t1, t2, t3, t4 = (date(2026, 10, d) for d in (9, 10, 11, 12, 13))
    db.add(TagesZusammenfassung(anlage_id=a.id, datum=t0, komponenten_kwh={"pv_1": 12.0}))
    for d, komp, eedc, om in ((t1, {"pv_1": 10.0}, 12.0, 15.0), (t2, {"pv_1": 0.0}, 3.0, 4.0),
                              (t3, {"pv_1": 20.0}, 18.0, 25.0), (t4, {"waermepumpe_9": 5.0}, 15.0, 16.0)):
        db.add(TagesZusammenfassung(anlage_id=a.id, datum=d, komponenten_kwh=komp, pv_prognose_stundenprofil=_profil(eedc),
                                    lern_soll_stundenprofil_kwh=_profil(om), pv_prognose_kwh=om, temperatur_max_c=7.6))
    await db.flush()
    zeilen = list((await db.execute(select(TagesZusammenfassung).where(
        TagesZusammenfassung.anlage_id == a.id).order_by(TagesZusammenfassung.datum))).scalars())

    alt = await ks.pv_ist_je_tag(db, a.id, zeilen)
    neu = await pv_ist_heute.pv_ist_gemessen_je_tag(db, a.id, zeilen)
    assert (alt[t2], alt[t4]) == (0.0, 0.0), "bestehende Leser: unverändert 0,0"
    assert (neu[t2], neu[t4]) == (0.0, None) and neu[t1] == alt[t1] == 10.0, "(b) bleibt 0, (c) ist kein Ist"

    r = await _route_stand(db, a.id, "vortag")
    eedc = _zeilen(r)["eedc"]
    # eedc: |12−10| + |3−0| + |18−20| = 7 ÷ 3 = 2,3 — der 13.10. zählt nicht.
    assert (r.guete.tage, eedc.tagesfehler_kwh) == (3, 2.3)
    # Nutzen: 3 + 1 + 3 = 7 ÷ 3 = 2,3.
    assert [(n.nutzen_kwh_je_tag, n.tage) for n in r.korrektur_nutzen_je_monat] == [(2.3, 3)]

    # K3-9 «guete/kalender» und «guete/lagen» — eine Lesart: dieselben Tage wie ``guete.tage`` (Auftrag Sitzung 6, Punkt 0).
    # Wetter am 10.10. klar, am 11.10. diffus (je zwei Stunden mit Strahlung, Nacht zählt nicht), am 12.10. keins.
    from backend.api.routes.prognose_guete import get_guete_kalender, get_guete_lagen
    from backend.models.tages_energie_profil import TagesEnergieProfil
    for d, bew in ((t1, 10.0), (t2, 90.0)):
        for h, strahlung in ((3, 0.0), (11, 300.0), (12, 300.0)):
            db.add(TagesEnergieProfil(anlage_id=a.id, datum=d, stunde=h, globalstrahlung_wm2=strahlung,
                                      bewoelkung_prozent=bew if strahlung else 50.0, niederschlag_mm=0.0, wetter_code=1))
    await db.flush()
    k = await get_guete_kalender(anlage_id=a.id, tage=30, stand="vortag", quelle=None, db=db)
    tage_k = {t.datum: t for t in k.tage_liste}
    assert (k.quelle, k.zeile_vorhanden, len(tage_k), k.tage, k.tage_mit_abweichung) == ("eedc", True, 30, 3, 3)
    assert [(tage_k[d.isoformat()].abweichung_kwh, tage_k[d.isoformat()].stufe) for d in (t1, t2, t3)] == [
        (2.0, "treffer"), (3.0, "zu_hoch"), (-2.0, "treffer")], "11.10.: Ist 0 mit PV-Schlüssel bleibt ein Tag (F-23)"
    assert tage_k[t4.isoformat()].grund == "kein_ist" and tage_k["2026-11-08"].grund == "kein_ist"
    assert k.stufen_grenzen["treffer_anteil"] == 0.25 and k.stufen_grenzen["treffer_untergrenze_kwh"] == 1.0
    lagen = await get_guete_lagen(anlage_id=a.id, tage=30, stand="vortag", db=db)
    assert [(g.gruppe, g.tage) for g in lagen.lagen] == [("klar", 1), ("diffus", 1), ("ohne_wetter", 1)]
    assert sum(g.tage for g in lagen.lagen) == sum(g.tage for g in lagen.monate) == lagen.tage == r.guete.tage == 3
    assert {z.quelle: z.tagesfehler_kwh for z in lagen.lagen[1].zeilen}["eedc"] == 3.0, "diffus = der 11.10."

    # O-5 (Stufe C4) «Tages-Ist neben der Güte»: jeder Tag des Fensters steht; der 11.10. mit gemessenen 0 kWh zählt wie jeder
    # Tag, der 13.10. ohne PV-Schlüssel steht ohne Ist mit Grund; Tage ohne Grund = ``guete.tage``.
    from backend.api.routes.prognose_guete import get_guete
    gl = await get_guete(anlage_id=a.id, tage=30, stand="vortag", db=db)
    tl = {t.datum: t for t in gl.tage_liste}
    assert len(tl) == gl.zeitraum_tage == 30 and sum(1 for t in gl.tage_liste if t.grund is None) == gl.guete.tage == 3
    assert [(tl[d.isoformat()].ist_kwh, tl[d.isoformat()].grund) for d in (t1, t2, t3, t4)] == [
        (10.0, None), (0.0, None), (20.0, None), (None, "kein_ist")]
    # O-10: am 13.10. (kein PV-Messwert) stehen die Prognosen ohne Ist — die Vergleichsgrößen nicht; am 11.10. (0 kWh
    # gemessen) die Prognosen wie an jedem gezählten Tag.
    assert tl[t2.isoformat()].werte["eedc"] == 3.0 and tl[t4.isoformat()].werte == {"eedc": 15.0, "openmeteo": 16.0}
    # Wettersymbol aus den Stunden (10./11.10.), ohne Stunden keins; Höchsttemperatur wie die Tageszeile sie führt —
    # ungerundet (C5: vorher rundete die Route mit ``round`` zur geraden Zahl, der Client die kommenden Tage von der Null
    # weg; jetzt formatiert der Client beide).
    assert [tl[d.isoformat()].wetter_symbol is not None for d in (t1, t2, t3)] == [True, True, False]
    assert (tl[t1.isoformat()].temperatur_max_c, tl["2026-11-08"].temperatur_max_c) == (7.6, None)
    # Lernfaktor, Stufe «gesamt» (10.10.–8.11.): Prognose und Ist über 0,5 kWh am 10. und 12.10.; der 11.10. (Ist 0) und
    # der 13.10. (kein PV-Schlüssel ⇒ 0,0) zählen nicht. Gegenprobe: Prognose des 12.10. unter 0,5 kWh ⇒ ein Tag weniger.
    assert (gl.lernfaktor_lerntage.tage, gl.lernfaktor_lerntage.mindest_tage, gl.lernfaktor_lerntage.fenster_tage) == (2, 7, 30)
    (await _zeile(db, a.id, t3)).pv_prognose_kwh = 0.4
    await db.flush()
    assert (await get_guete(anlage_id=a.id, tage=30, stand="vortag", db=db)).lernfaktor_lerntage.tage == 1
    (await _zeile(db, a.id, t3)).pv_prognose_kwh = 25.0
    await db.flush()
    assert (tl["2026-11-08"].ist_kwh, tl["2026-11-08"].grund) == (None, "kein_ist"), "Tag ohne Tageszeile"
    assert gl.korrektur_status is not None and gl.korrektur_status.fenster_tage == 30

    # Gegenprobe im selben Test: ohne die Unterscheidung zählt der 13.10. als Ist 0 — ein Tag mehr, der Tagesfehler steigt.
    monkeypatch.setattr(pv_ist_heute, "pv_ist_gemessen_je_tag", ks.pv_ist_je_tag)
    gl_gegen = await get_guete(anlage_id=a.id, tage=30, stand="vortag", db=db)
    assert [(t.ist_kwh, t.grund) for t in gl_gegen.tage_liste if t.datum == t4.isoformat()] == [(0.0, None)], \
        "Gegenprobe: aus ``pv_ist_je_tag`` stünde der Tag ohne PV-Schlüssel mit 0,0 und zählte"
    g = await _route_stand(db, a.id, "vortag")
    assert (g.guete.tage, _zeilen(g)["eedc"].tagesfehler_kwh) == (4, 5.5)
    assert [(n.nutzen_kwh_je_tag, n.tage) for n in g.korrektur_nutzen_je_monat] == [(2.0, 4)]
    k_gegen = await get_guete_kalender(anlage_id=a.id, tage=30, stand="vortag", quelle=None, db=db)
    assert k_gegen.tage_mit_abweichung == g.guete.tage == 4, "Kalender und Güte folgen derselben Lesestelle"


async def test_spanne_und_lage_aus_den_tagen_der_anlage(db, monkeypatch):
    """«App: Prognose-Seiten» C3, Sitzung 4 — der Sammler (``services/prognose_spanne_lage.py``) an einer Anlage.

    K3-5 heute: 60 Tage vor heute mit Vortagswert ``V`` 10 kWh und Ist ``10 × (0,5 + i/59)`` ⇒ ``u`` 0,6, ``o`` 1,4; dazu ein
    älterer Tag ohne PV-Schlüssel (Punkt 0: kein Ist) und ein Tag mit ``V`` 0 — beide zählen nicht. Spanne bei ``V_T`` 20 =
    [12,0; 28,0], Band je Stunde mit Kappung (Gesetzt 2). K3-5 morgen aus ``Ist ÷ letzter Stand des Vortags`` (Mitschrift
    ``eedc``). K3-7 aus dem Stand «Morgen». Gegenproben im selben Test: ein Tag weniger ⇒ keine Spanne; der Tag ohne
    PV-Schlüssel als 0 gezählt ⇒ 61 Tage und ``u`` am Rang 6 (unten 11,7); 59 Stände des Vortags ⇒ keine Spanne für morgen."""
    from types import SimpleNamespace

    from backend.services import prognose_spanne_lage as sl
    from backend.services.energie_profil import kanal_stunden as ks
    from backend.services.energie_profil import pv_ist_heute

    a = await _anlage_mit_mitschrift(db)
    tage = [HEUTE - timedelta(days=60 - i) for i in range(60)]          # ältester zuerst, letzter = gestern
    for i, d in enumerate(tage):
        db.add(TagesZusammenfassung(anlage_id=a.id, datum=d, komponenten_kwh={"pv_1": 10.0 * (0.5 + i / 59)},
                                    pv_prognose_stundenprofil=_profil(10.0)))
        db.add(_stand(a.id, "eedc", d - timedelta(days=1), 23, d, 10.0))               # «Vortag» für morgen
    db.add(TagesZusammenfassung(anlage_id=a.id, datum=HEUTE - timedelta(days=61), komponenten_kwh={"waermepumpe_9": 4.0},
                                pv_prognose_stundenprofil=_profil(10.0)))            # (c): kein Ist
    db.add(TagesZusammenfassung(anlage_id=a.id, datum=HEUTE - timedelta(days=62), komponenten_kwh={"pv_1": 3.0},
                                pv_prognose_stundenprofil=_profil(0.0)))             # V = 0: zählt nicht
    await db.flush()

    profil = SimpleNamespace(stundenprofil_export_kwh=[0.0] * 10 + [4.0, 6.0] + [0.0] * 12)
    kanon = SimpleNamespace(eedc_kwh=20.0, profil=profil, om_stundenprofil_kwh=[0.0] * 11 + [7.0] + [0.0] * 12,
                            abregelung_om_stundenprofil_kwh=[0.0] * 11 + [1.5] + [0.0] * 12)
    sp = await sl.eedc_spanne_heute(db, a.id, HEUTE, kanon)
    assert (sp["quelle"], sp["unten_kwh"], sp["oben_kwh"], sp["tage"]) == ("eedc", 12.0, 28.0, 60)
    assert sp["stunden_unten_kwh"][10:12] == [2.4, 3.6] and sp["stunden_oben_kwh"][10:12] == [5.6, 7.0], "Slot 11 an 7,0"
    assert await sl.eedc_spanne_heute(db, a.id, HEUTE, SimpleNamespace(eedc_kwh=None)) is None
    sp_m = await sl.eedc_spanne_morgen(db, a.id, HEUTE, SimpleNamespace(eedc_kwh=30.0))
    assert (sp_m["unten_kwh"], sp_m["oben_kwh"], sp_m["tage"], sp_m["stunden_oben_kwh"]) == (18.0, 42.0, 60, None)

    # K3-7: Stand «Morgen» 7 Uhr, Tageswert 20, Slots 8 … 15 je 2,5 kWh; Messgrenze Slot 11 ⇒ Soll 10,0 (inklusive).
    db.add(_stand(a.id, "eedc", HEUTE, 6, HEUTE, 30.0))
    morgen = _stand(a.id, "eedc", HEUTE, 7, HEUTE, 20.0)
    morgen.stundenprofil = [0.0] * 8 + [2.5] * 8 + [0.0] * 8
    db.add(morgen)
    await db.flush()
    lage = await sl.lage_heute(db, a.id, "eedc", HEUTE, 12.0, 11)
    assert (lage["satz"], lage["grund"], lage["soll_kwh"], lage["morgen_stand_kwh"], lage["morgen_stand_stunde"]) == (
        "heller", None, 10.0, 20.0, 7)
    assert (await sl.lage_heute(db, a.id, "eedc", HEUTE, 8.0, 11))["satz"] == "trueber"
    assert (await sl.lage_heute(db, a.id, "eedc", HEUTE, 9.0, 11))["satz"] == "wie_vorhergesagt"
    assert (await sl.lage_heute(db, a.id, "eedc", HEUTE, 1.0, 8))["grund"] == "soll_zu_klein", "2,5 < 20 % von 20"
    assert (await sl.lage_heute(db, a.id, "eedc", HEUTE, None, None))["grund"] == "keine_messgrenze"
    assert (await sl.lage_heute(db, a.id, "solcast", HEUTE, 12.0, 11))["grund"] == "kein_morgen_stand"

    async def _sonstiger_erzeuger(*_a, **_k):        # die Lesestelle meldet einen Tag der älteren Tagesart mit Erzeuger
        return SimpleNamespace(summe_kwh=7.0)

    with monkeypatch.context() as m:
        m.setattr(pv_ist_heute, "pv_ist_heute", _sonstiger_erzeuger)
        ohne = await sl.lage_heute(db, a.id, "eedc", HEUTE, 12.0, 11)
    assert (ohne["satz"], ohne["grund"]) == (None, "ohne_pv_stunden")

    # Gegenproben: der Tag ohne PV-Schlüssel als Ist 0 ⇒ er zählt (r = 0, 61 Tage, P10 an Rang 6 ⇒ 0,585 × 20 = 11,7);
    # ein Tag weniger ⇒ keine Spanne. Jede Gegenprobe beginnt mit leerem Tagesspeicher (Sitzung 5, Punkt A).
    sl.cache_leeren()
    with monkeypatch.context() as m:
        m.setattr(pv_ist_heute, "pv_ist_gemessen_je_tag", ks.pv_ist_je_tag)
        g = await sl.eedc_spanne_heute(db, a.id, HEUTE, kanon)
    assert (g["unten_kwh"], g["oben_kwh"], g["tage"]) == (11.7, 28.0, 61)
    sl.cache_leeren()
    assert (await sl.eedc_spanne_heute(db, a.id, HEUTE, kanon))["unten_kwh"] == 12.0, "Speicher wieder mit 60 Tagen"
    assert (await sl.eedc_spanne_morgen(db, a.id, HEUTE, SimpleNamespace(eedc_kwh=30.0)))["tage"] == 60
    await db.execute(TagesZusammenfassung.__table__.delete().where(
        TagesZusammenfassung.anlage_id == a.id, TagesZusammenfassung.datum == tage[0]))
    from backend.models.prognose_stand import PrognoseStand
    await db.execute(PrognoseStand.__table__.delete().where(
        PrognoseStand.anlage_id == a.id, PrognoseStand.zieltag == tage[0]))

    # Punkt A (Sitzung 5) — Tagesspeicher wie der Lernfaktor: nach der Änderung an einem vergangenen Tag liefert der nächste
    # Aufruf am selben Tag ohne Verwerfen die alten Faktoren und liest keinen Tag; nach dem Verwerfen (Neustart,
    # ``cache_leeren``) die neuen; ein Eintrag von gestern gilt heute nicht.
    gelesen = []
    echt = pv_ist_heute.pv_ist_gemessen_je_tag

    async def _zaehlt(*args, **kw):
        gelesen.append(1)
        return await echt(*args, **kw)

    monkeypatch.setattr(pv_ist_heute, "pv_ist_gemessen_je_tag", _zaehlt)
    alt_h = await sl.eedc_spanne_heute(db, a.id, HEUTE, kanon)
    alt_m = await sl.eedc_spanne_morgen(db, a.id, HEUTE, SimpleNamespace(eedc_kwh=30.0))
    assert (alt_h["tage"], alt_h["unten_kwh"], alt_m["tage"], gelesen) == (60, 12.0, 60, []), "ohne Verwerfen: die alten"
    sl._faktoren_cache[(a.id, "heute")] = ((HEUTE - timedelta(days=1)).isoformat(), sl._faktoren_cache[(a.id, "heute")][1])
    assert await sl.eedc_spanne_heute(db, a.id, HEUTE, kanon) is None and gelesen, "Eintrag von gestern gilt heute nicht"
    sl.cache_leeren()
    assert await sl.eedc_spanne_heute(db, a.id, HEUTE, kanon) is None, "59 Tage"
    assert await sl.eedc_spanne_morgen(db, a.id, HEUTE, SimpleNamespace(eedc_kwh=30.0)) is None, "59 Stände des Vortags"
