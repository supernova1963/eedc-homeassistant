"""
Akzeptanztest v3.45.9:
`DatenChecker._check_batterie_vorzeichen_historie()` erkennt Alt-Tage mit
vertauschtem Batterie-Vorzeichen per Daten-Signal — gespeichertes Tages-Netto
(summe_batterie_netto_kwh aus TagesZusammenfassung.komponenten_kwh) gegen einen
frischen HA-LTS-Read mit aktueller Konvention (ENTLADUNG positiv). Bietet
Bereichs- (reaggregate_range) + Einzeltag-Knöpfe (reaggregate_day).

Testet:
  1. Entgegengesetzte Vorzeichen → Summen-Eintrag (reaggregate_range) + Einzeltag-Einträge
  2. Gleiche Richtung trotz Magnitude-Drift → kein Konflikt (nur OK; isoliert Achse-2)
  3. Kein nennenswertes Batterie-Netto → Kategorie unsichtbar (leer)
  4. Standalone (kein HA-LTS) → leer
  5. Span > 31 Tage → Bereichs-Knopf auf jüngstes 31-Tage-Fenster begrenzt + Rest-Hinweis
"""

from __future__ import annotations

from backend.tests.werkzeug_befund import befund_op, befund_params
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

from backend.models.investition import Investition
from backend.services.daten_checker import DatenChecker, CheckKategorie

_KAT = CheckKategorie.BATTERIE_VORZEICHEN_HISTORIE.value


def _make_tz(datum: date, batterie_netto: float):
    """TagesZusammenfassung-duck mit gespeichertem Batterie-Netto."""
    return SimpleNamespace(
        id=1, anlage_id=1, datum=datum,
        komponenten_kwh={"batterie_5": batterie_netto, "netzbezug": 2.0},
    )


def _make_anlage():
    return SimpleNamespace(id=1, sensor_mapping={
        "investitionen": {"5": {"felder": {
            "ladung_kwh": {"strategie": "sensor", "sensor_id": "sensor.bat_l"},
        }}},
    })


def _make_inv(inv_id=5, typ="speicher", aktiv=True,
              anschaffungsdatum=None, stilllegungsdatum=None):
    """Echtes Model-Objekt (nicht persistiert) — der Check ruft `ist_aktiv_an`.

    ⚑ **Seit N-313** zieht `_check_batterie_vorzeichen_historie` die
    Aktiv-Grenze pro Tag, wie `_check_datenquelle_drift` seit N-64 und
    `_check_leere_tage_trotz_zaehler` seit N-57. Ein `SimpleNamespace` kennt
    die Methode nicht; ein Double mit **eigener** Aktiv-Logik wäre die zweite
    Definition, gegen die der Fund antritt. Wortgleiche Begründung steht in
    `test_etappe_6_drift_check.py`.
    """
    return Investition(
        id=inv_id, anlage_id=1, typ=typ, parameter={},
        aktiv=aktiv, anschaffungsdatum=anschaffungsdatum,
        stilllegungsdatum=stilllegungsdatum,
    )


def _bestand_komponenten(tz_list):
    """HA-Bauform S5 (E-S5-2): die Regel liest die Komponenten über ``kanal_stunden.komponenten_der_tage`` — diese Probe
    kennt keine Kanäle, also liefert die Lesestelle an jedem Tag die Tageszeile (Bestandstag)."""
    async def _komp(db, anlage_id, von, bis, komponenten_je_tag=None, *, gruppen=None):
        return {tz.datum: tz.komponenten_kwh for tz in tz_list}
    return _komp


def _build_checker(tz_list, invs_list, ha_tageskwh_func, ha_available=True):
    db = MagicMock()
    call_count = {"n": 0}

    async def _execute(stmt):
        result = MagicMock()
        call_count["n"] += 1
        scalars = MagicMock()
        # 1. execute: TagesZusammenfassung — 2.: Investition
        scalars.all = MagicMock(
            return_value=tz_list if call_count["n"] == 1 else invs_list
        )
        result.scalars = MagicMock(return_value=scalars)
        return result

    db.execute = _execute
    checker = DatenChecker(db)

    ha_svc = MagicMock()
    ha_svc.is_available = ha_available

    async def _ha_lts(anlage, invs, datum):
        return ha_tageskwh_func(datum)

    patches = [
        patch("backend.services.ha_statistics_service.get_ha_statistics_service",
              return_value=ha_svc),
        patch("backend.services.snapshot.lts_aggregator.get_komponenten_tageskwh_lts",
              side_effect=_ha_lts),
        patch("backend.services.energie_profil.kanal_stunden.komponenten_der_tage",
              new=_bestand_komponenten(tz_list)),
    ]
    return checker, patches


async def _run_check(tz_list, invs_list, ha_func, ha_available=True):
    checker, patches = _build_checker(tz_list, invs_list, ha_func, ha_available)
    for p in patches:
        p.start()
    try:
        return await checker._check_batterie_vorzeichen_historie(_make_anlage())
    finally:
        for p in patches:
            p.stop()


async def test_vorzeichen_konflikt_erkannt():
    """Gespeichert −4 (alt), frisch +4 (kanonisch) → Konflikt."""
    test_datum = date.today() - timedelta(days=1)
    tz_list = [_make_tz(test_datum, -4.0)]   # alte Richtung gespeichert
    ha_func = lambda d: {"batterie_5": 4.0}  # frisch, ENTLADUNG positiv
    result = await _run_check(tz_list, [_make_inv()], ha_func)

    range_eintraege = [r for r in result if befund_op(r) == "reaggregate_range"]
    assert len(range_eintraege) == 1, f"Erwartet 1 Bereichs-Eintrag, bekommen {result}"
    re_ = range_eintraege[0]
    assert re_.schwere == "warning"
    assert befund_params(re_) == {"tage": [test_datum.isoformat()]}, f"params: {befund_params(re_)}"   # 4b (C2): Tagesliste
    assert re_.knopf == "Tage neu aufbauen"

    day_eintraege = [r for r in result if befund_op(r) == "reaggregate_day"]
    assert len(day_eintraege) == 1, f"Erwartet 1 Einzeltag-Eintrag, bekommen {len(day_eintraege)}"
    assert befund_params(day_eintraege[0]) == {
        "datum": test_datum.isoformat(),
    }


async def test_gleiche_richtung_magnitude_drift_kein_konflikt():
    """Stored +3, frisch +8 (gleiche Richtung, große Magnitude-Drift) →
    KEIN Vorzeichen-Konflikt. Isoliert Achse-2-Magnitude vom Vorzeichen-Thema."""
    tz_list = [_make_tz(date.today() - timedelta(days=1), 3.0)]
    ha_func = lambda d: {"batterie_5": 8.0}
    result = await _run_check(tz_list, [_make_inv()], ha_func)

    assert len(result) == 1, f"Erwartet nur OK-Eintrag, bekommen {result}"
    assert result[0].schwere == "ok"
    assert not any(befund_op(r) for r in result)


async def test_kein_batterie_netto_leer():
    """Tages-Netto unter Schwelle (kein/winziger Speicher) → Kategorie leer."""
    tz_list = [_make_tz(date.today() - timedelta(days=i), 0.2) for i in range(1, 6)]
    ha_func = lambda d: {"batterie_5": -0.2}
    result = await _run_check(tz_list, [_make_inv()], ha_func)
    assert result == [], f"Erwartet leer (keine nennenswerte Batterie), bekommen {result}"


async def test_standalone_leer():
    """Kein HA-LTS → keine Referenz → leer, kein Crash."""
    tz_list = [_make_tz(date.today() - timedelta(days=1), -4.0)]
    ha_func = lambda d: {"batterie_5": 4.0}
    result = await _run_check(tz_list, [_make_inv()], ha_func, ha_available=False)
    assert result == [], f"Erwartet leer im Standalone, bekommen {result}"


async def test_span_groesser_31_fenster_begrenzt():
    """40 Konflikt-Tage → Bereichs-Knopf nur jüngstes 31-Tage-Fenster, Rest-Hinweis."""
    today = date.today()
    tz_list = [_make_tz(today - timedelta(days=i), -4.0) for i in range(1, 41)]
    ha_func = lambda d: {"batterie_5": 4.0}
    result = await _run_check(tz_list, [_make_inv()], ha_func)

    range_eintraege = [r for r in result if befund_op(r) == "reaggregate_range"]
    assert len(range_eintraege) == 1
    params = befund_params(range_eintraege[0])
    neuester = today - timedelta(days=1)
    erwartet_von = neuester - timedelta(days=30)  # 31-Tage-Fenster (max 31 Tage) — seit 4b (C2) als Tagesliste
    assert params["tage"] == [(erwartet_von + timedelta(days=i)).isoformat() for i in range(31)], params
    # Rest-Hinweis im Summen-Detail
    assert "Die übrigen 9 Tag(e) nennt diese Zeile nach dem Lauf" in range_eintraege[0].details
    # Einzeltag-Einträge auf 15 begrenzt + Rest-Hinweis-Eintrag
    day_eintraege = [r for r in result if befund_op(r) == "reaggregate_day"]
    assert len(day_eintraege) == 15, f"Erwartet 15 Einzeltage, bekommen {len(day_eintraege)}"
    # E5 V2: keine Restzeile mehr — die übrigen Tage stehen als `werte.weitere` an jedem Glied.
    assert not [r for r in result if befund_op(r) is None and "weitere" in r.meldung]
    weitere = {r.werte.get("weitere") for r in day_eintraege}
    assert len(weitere) == 1 and weitere.pop() > 0
