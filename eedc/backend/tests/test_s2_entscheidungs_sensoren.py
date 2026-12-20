"""S2/S3 anlagenweit — E1…E5, P2, P3, P5, P6 und ihre Degradation (ADR-002/P4).

**Die Probenklasse, um die es hier geht.** Ein Sensor, der bei fehlendem
Eingang eine 0 meldet, ist schlimmer als keiner: in Home Assistant landet die 0
in der Langzeitstatistik, eine Automation hält sie für eine Messung, und
niemand sieht, dass sie eine Annahme war. Deshalb prüft jeder Fall hier **beide
Richtungen** — der Sensor entsteht mit vollständigem Eingang, und er fehlt
**ganz**, sobald ein Eingang fehlt.

⛔ **Kein Netz, kein Broker, keine echte Uhr.** Die Prognose- und
Preis-Beschaffung wird gestellt (`monkeypatch` auf
`berechne_prognose_export`/`berechne_preis_export`), und die Zeit kommt als
Parameter herein (`calculate_anlage_sensors(..., jetzt=...)`) — sonst wäre jede
Probe eine Wette auf die Stunde ihres Laufs (N-167: vier von 24 Stunden rot ohne
Code-Änderung). `JETZT` unten ist dieselbe feste Zeit in jeder Zeitzone.

Schwesterdateien: `test_s3_geraete_fenster.py` (dieselben Stücke je Gerät),
`test_s2_zweiter_komponententyp.py` (Bauform und Rücknahme),
`test_fenster_rechner.py` (der Layer darunter).
"""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401 — Fixture (N-864: REST/MQTT an fester Uhr)


#: Die gestellte Uhr aller Proben dieser Datei — ein **Werktag**, mittags, mit
#: Überschuss im Tagesprofil und dem Preistal noch hinter uns.
JETZT = datetime(2026, 9, 21, 12, 30)
HEUTE = JETZT.date()


# ── Aufbau ──────────────────────────────────────────────────────────────────

async def _anlage(db, **kwargs):
    from backend.models import Anlage, Monatsdaten

    anlage = Anlage(
        anlagenname="S2-Probe", leistung_kwp=10.0,
        installationsdatum=date(2025, 1, 1),
        latitude=48.1, longitude=11.5,
        **kwargs,
    )
    db.add(anlage)
    await db.flush()
    db.add(Monatsdaten(anlage_id=anlage.id, jahr=2025, monat=6,
                       einspeisung_kwh=400.0, netzbezug_kwh=200.0))
    await db.commit()
    return anlage


async def _tagesprofil(db, anlage_id, tag: date, *, bis_stunde=12):
    """Ein Tag mit Überschuss ab 10 Uhr und Netzbezug davor.

    N-864 (R-T2): die Stunden tragen PV und Verbrauch wie eine gemessene Stunde — «Überschuss heute» zeigt die Zahl von
    *Cockpit → Tag*, und die rechnet aus PV und Verbrauch (Σ = 7,5 / 12,0 kWh wie die Tageszeile)."""
    for h in range(bis_stunde + 1):
        db.add(TagesEnergieProfil(
            anlage_id=anlage_id, datum=tag, stunde=h,
            pv_kw=3.0 if h >= 10 else 0.0,
            verbrauch_kw=0.5 if h >= 10 else 1.2,
            ueberschuss_kw=2.5 if h >= 10 else 0.0,
            defizit_kw=0.0 if h >= 10 else 1.2,
            netzbezug_kw=0.0 if h >= 10 else 1.2,
            soc_prozent=55.0 + h,
            soc_je_speicher={"1": 55.0 + h},
        ))
    db.add(TagesZusammenfassung(
        anlage_id=anlage_id, datum=tag,
        ueberschuss_kwh=7.5, defizit_kwh=12.0, peak_netzbezug_kw=4.8,
    ))
    await db.commit()


def _prognose(**ueberschreiben) -> dict:
    """Ein vollständiges Prognose-Dict, wie `berechne_prognose_export` es liefert."""
    pv = [0.0] * 8 + [1.0, 2.0, 4.0, 5.0, 5.0, 4.0, 3.0, 1.0] + [0.0] * 8
    verbrauch = [0.5] * 24
    basis = {
        "heute_kwh": sum(pv), "rest_today_kwh": 5.0,
        "heute_rollend_kwh": 20.0, "ist_bisher_kwh": 9.0,
        "heute_vormittag_kwh": None, "heute_nachmittag_kwh": None,
        "morgen_vormittag_kwh": None, "morgen_nachmittag_kwh": None,
        "solar_noon_heute": None, "solar_noon_morgen": None,
        "day_plus_1_kwh": None, "day_plus_2_kwh": None, "day_plus_3_kwh": None,
        "speicher_voll_um": "15:00", "speicher_voll_um_slot": 15,
        "speicher_verbrauch_profil": {"profil_typ": "gewichtet_8w", "profil_tage": 56},
        "speicher_kap_kwh": 10.0, "speicher_eta_prozent": 90.0,
        "speicher_soc_prozent": 40.0,
        "verbrauch_heute_kwh": sum(verbrauch),
        "verbrauch_profil_typ": "individuell_werktag",
        "verbrauch_profil_tage": 7, "verbrauch_profil_slots": 24,
        "verbrauch_stundenprofil_kwh": verbrauch,
        "verbrauch_wp_stundenprofil_kwh": [0.2] * 24,
        "verbrauch_temperatur_c": [10.0] * 12 + [28.0, 30.0, 31.0, 29.0] + [20.0] * 8,
        "stundenprofil_heute": pv,
        "stundenprofil_day_plus_1": None,
        "stundenprofil_day_plus_2": None,
        "stundenprofil_day_plus_3": None,
    }
    basis.update(ueberschreiben)
    return basis


def _preis(**ueberschreiben) -> dict:
    """Ein Preis-Dict mit einem klaren Tal um 03:00 und einem Gipfel um 19:00."""
    def _p(h):
        return 10.0 if h in (2, 3) else (45.0 if h in (18, 19) else 25.0)

    basis = {
        "preis_rang": 3, "guenstige_stunden_anzahl": 2,
        "guenstige_stunden_tag": 0, "guenstige_stunden_nacht": 2,
        "guenstig_schwelle_cent": 18.0, "preis_aktuell_cent": 25.0,
        "tages_durchschnitt_cent": 25.0, "optimierter_durchschnitt_cent": 22.0,
        "abstand_prozent": 13.6, "abstand_cent": 3.0,
        "rang_profil": [
            {"stunde": h, "rang": 1 if h in (2, 3) else 99, "preis_cent": _p(h),
             "unter_schwelle": h in (2, 3), "abstand_cent": _p(h) - 22.0}
            for h in range(24)
        ],
        "datum": "2026-09-21", "morgen_verfuegbar": False,
    }
    basis.update(ueberschreiben)
    return basis


def _stelle_quellen(monkeypatch, prognose, preis):
    """Prognose- und Preis-Beschaffung stellen — kein Netz, keine Uhr."""
    from backend.api.routes.ha_export import anlage_sensorwerte

    async def _p(db, anlage, *, skip_jitter=False):
        return prognose

    async def _q(db, anlage):
        return preis

    monkeypatch.setattr(anlage_sensorwerte, "berechne_prognose_export", _p)
    monkeypatch.setattr(anlage_sensorwerte, "berechne_preis_export", _q)


def _keys(sensor_values) -> set[str]:
    return {sv.definition.key for sv in sensor_values}


def _sv(sensor_values, key):
    for sv in sensor_values:
        if sv.definition.key == key:
            return sv
    return None


async def _rechne(db, anlage, jetzt=None):
    from backend.api.routes.ha_export import calculate_anlage_sensors

    kontext: dict = {}
    werte = await calculate_anlage_sensors(
        db, anlage, skip_jitter=True, kontext_out=kontext, jetzt=jetzt or JETZT,
    )
    return werte, kontext


# ── 1 · Vollständige Eingänge ───────────────────────────────────────────────

async def test_alle_eingaenge_da_liefert_die_ganze_gruppe(db, monkeypatch):
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, kontext = await _rechne(db, anlage)
    keys = _keys(werte)

    for key in (
        "eedc_ueberschuss_heute_kwh", "eedc_ueberschuss_jetzt_kw",
        "eedc_ueberschuss_verfuegbar", "eedc_guenstige_stunde",
        "eedc_speicher_voll", "eedc_speicher_soc_prozent",
        "eedc_speicher_voll_um_ts", "eedc_netzbezug_spitze_heute_kw",
        "eedc_ueberschuss_prognose_heute_kwh", "eedc_bestes_fenster_ab",
    ):
        assert key in keys, f"{key} fehlt trotz vollständiger Eingänge"
    assert kontext["fenster"] is not None


async def test_e1_traegt_die_tageszahl_und_das_defizit(db, monkeypatch):
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_ueberschuss_heute_kwh")
    assert sv.value == 7.5
    assert sv.zusatz_attribute["defizit_heute_kwh"] == 12.0
    assert sv.zusatz_attribute["stand"] == "12:00"


async def test_e1_jetzt_ist_eine_zahl_mit_vorzeichen(db, monkeypatch):
    """Überschuss und Defizit sind EINE Größe mit Vorzeichen, nicht zwei Sensoren."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_ueberschuss_jetzt_kw")
    assert sv.value == 2.5, "letzte Zeile ist Stunde 12 mit 2,5 kW Überschuss"
    # ⛔ Hier stand bis 22.09.2026 `zusatz_attribute["stunde"] == "12:00"`.
    # Das Attribut gab nicht her, was es meinte: Slot 12 ist backward die
    # Stunde 11–12 Uhr (N-544). Es heisst jetzt `stunde_von` (Beginn) +
    # `stunde_bis` (Ende) — die EINE Entfernung dieses Pakets.
    assert "stunde" not in sv.zusatz_attribute
    assert sv.zusatz_attribute["stunde_von"] == "11:00"
    assert sv.zusatz_attribute["stunde_bis"] == "12:00"
    assert _sv(werte, "eedc_ueberschuss_verfuegbar").value is True
    # ⛔ Hier stand bis 22.09.2026 „10:00". Der Ueberschuss-Lauf beginnt mit
    # Slot 10 der Fixture, und der deckt backward die Stunde **09–10 Uhr**
    # (N-544): `seit` ist eine Beginn-Angabe, also 09:00.
    assert _sv(werte, "eedc_ueberschuss_verfuegbar").zusatz_attribute["seit"] == "09:00"


async def test_e1_jetzt_ueberspringt_eine_gebuendelte_stunde(db, monkeypatch):
    """Zählerlücken wie HA (Doku-Durchgang 4.0.51, Verdacht 1): nach einer Recorder-
    Lücke trägt die erste Stunde danach die Energie von n Stunden (`spannen`). Sie ist
    kein Stundenmittel — `eedc_ueberschuss_jetzt_kw` und `eedc_ueberschuss_verfuegbar`
    (steuerungsrelevant) nehmen sie NICHT als „letzte volle Stunde", sondern die
    Stunde davor; `seit` bleibt eine Beginn-Angabe des echten Laufs."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE, bis_stunde=11)
    # Slot 12 bündelt drei Stunden (9–12 Uhr Recorder-Lücke): 7,5 kW „Mittel" wären das Dreifache.
    db.add(TagesEnergieProfil(
        anlage_id=anlage.id, datum=HEUTE, stunde=12,
        ueberschuss_kw=7.5, defizit_kw=0.0, netzbezug_kw=0.0,
        spannen={"pv": 3, "netzbezug": 3, "einspeisung": 3},
    ))
    await db.commit()
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_ueberschuss_jetzt_kw")
    assert sv.value == 2.5, "die gebündelte Stunde 12 zählt nicht — Stunde 11 ist die letzte volle"
    assert sv.zusatz_attribute["stunde_bis"] == "11:00"
    assert _sv(werte, "eedc_ueberschuss_verfuegbar").value is True
    assert _sv(werte, "eedc_ueberschuss_verfuegbar").zusatz_attribute["seit"] == "09:00"


async def test_e1_jetzt_wird_negativ_wenn_defizit_herrscht(db, monkeypatch):
    anlage = await _anlage(db)
    heute = HEUTE
    db.add(TagesEnergieProfil(anlage_id=anlage.id, datum=heute, stunde=6,
                              ueberschuss_kw=0.0, defizit_kw=3.0, netzbezug_kw=3.0))
    db.add(TagesZusammenfassung(anlage_id=anlage.id, datum=heute,
                                ueberschuss_kwh=0.0, defizit_kwh=3.0,
                                peak_netzbezug_kw=3.2))
    await db.commit()
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    assert _sv(werte, "eedc_ueberschuss_jetzt_kw").value == -3.0
    assert _sv(werte, "eedc_ueberschuss_verfuegbar").value is False


async def test_e2_guenstige_stunde_liest_dieselbe_markierung_wie_der_preis_rang(db, monkeypatch):
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_guenstige_stunde")
    assert sv is not None
    assert sv.value is False, "12:30 liegt nicht im Preistal (02:00/03:00)"
    assert sv.zusatz_attribute["schwelle_cent"] == 18.0


async def test_e2_speicher_voll_erst_ab_der_schwelle(db, monkeypatch):
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(speicher_soc_prozent=40.0), _preis())
    werte, _ = await _rechne(db, anlage)
    assert _sv(werte, "eedc_speicher_voll").value is False

    _stelle_quellen(monkeypatch, _prognose(speicher_soc_prozent=99.4), _preis())
    werte, _ = await _rechne(db, anlage)
    assert _sv(werte, "eedc_speicher_voll").value is True
    assert _sv(werte, "eedc_speicher_soc_prozent").value == 99.4


async def test_e3_ist_ein_iso_zeitstempel_und_nennt_seine_quelle(db, monkeypatch):
    """⛔ Und `eedc_speicher_voll_um` bleibt dabei Text — der alte Vertrag hält.

    ⚠ Die Stunde wird **relativ zur laufenden** gesetzt. Die Simulation startet
    produktiv bei `now.hour` und kann nie eine frühere Stunde liefern; eine fest
    eingetragene 15:00 wäre in `Pacific/Auckland` (dort lief die Probe um 21
    Uhr) „gestern" und die Probe eine Wette auf die Stunde ihres Laufs
    (N-167) — genau so am 21.09.2026 im Drei-Zonen-Lauf aufgefallen.
    """
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    jetzt = JETZT
    ziel = jetzt.hour + 1
    _stelle_quellen(
        monkeypatch,
        _prognose(speicher_voll_um=f"{ziel:02d}:00", speicher_voll_um_slot=ziel),
        _preis(),
    )

    werte, _ = await _rechne(db, anlage)
    alt = _sv(werte, "eedc_speicher_voll_um")
    neu = _sv(werte, "eedc_speicher_voll_um_ts")
    assert alt.value == f"{ziel:02d}:00", "das Textformat des bestehenden Sensors ist unverändert"
    assert neu.value.startswith(f"{jetzt.date().isoformat()}T{ziel:02d}:00:00")
    assert neu.zusatz_attribute["quelle"] == "eedc_speicher_voll_um"
    assert neu.definition.device_class == "timestamp"


async def test_e3_eine_stunde_vor_jetzt_meint_morgen(db, monkeypatch):
    """Sollte die Simulation je eine frühere Stunde liefern, ist morgen gemeint."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    jetzt = JETZT
    _stelle_quellen(monkeypatch, _prognose(speicher_voll_um_slot=jetzt.hour - 1), _preis())

    werte, _ = await _rechne(db, anlage)
    neu = _sv(werte, "eedc_speicher_voll_um_ts")
    morgen = (HEUTE + timedelta(days=1)).isoformat()
    assert neu.value.startswith(f"{morgen}T{jetzt.hour - 1:02d}:00:00")


async def test_e5_nennt_den_peak_und_die_stunde_des_hoechsten_mittels_getrennt(db, monkeypatch):
    """Zwei verschiedene Größen — der Sensor trägt die eine, das Attribut die andere."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_netzbezug_spitze_heute_kw")
    assert sv.value == 4.8, "der W-Peak des Tages"
    assert sv.zusatz_attribute["max_mittel_kw"] == 1.2, "das höchste Stundenmittel"
    # ⛔ Hier stand bis 22.09.2026 „00:00". `stunde_max_mittel` ist eine
    # BEGINN-Angabe (N-544): das hoechste Stundenmittel liegt in Slot 0, und
    # der beginnt am Vortag um 23:00. „00:00" war sein ENDE.
    assert sv.zusatz_attribute["stunde_max_mittel"] == "23:00"


# ── 2 · P2 — Überschuss-Prognose ────────────────────────────────────────────

async def test_p2_summe_und_bloecke(db, monkeypatch):
    """Handrechnung: PV 1/2/4/5/5/4/3/1 ab 8 Uhr gegen 0,5 kWh Verbrauch.

    Überschuss je Stunde: 0,5 · 1,5 · 3,5 · 4,5 · 4,5 · 3,5 · 2,5 · 0,5 = 21,0 kWh
    in **einem** zusammenhängenden Block von 8 bis 16 Uhr.
    """
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_ueberschuss_prognose_heute_kwh")
    assert sv.value == pytest.approx(21.0)
    assert len(sv.zusatz_attribute["fenster"]) == 1
    block = sv.zusatz_attribute["fenster"][0]
    assert block["stunden"] == 8 and block["summe_kwh"] == pytest.approx(21.0)
    assert sv.zusatz_attribute["profil_typ"] == "individuell_werktag"
    assert len(sv.zusatz_attribute["stundenprofil_kwh"]) == 24
    assert len(sv.zusatz_attribute["defizit_stundenprofil_kwh"]) == 24


async def test_p1_haengt_als_attribut_an_der_verbrauchsprognose(db, monkeypatch):
    """Σ der Stundenreihe == Tagessumme des Sensors (auf 0,1 kWh)."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_verbrauchsprognose_heute_kwh")
    reihe = sv.zusatz_attribute["stundenprofil_kwh"]
    assert sum(reihe) == pytest.approx(sv.value, abs=0.1)
    assert "wp_stundenprofil_kwh" in sv.zusatz_attribute
    assert sum(sv.zusatz_attribute["wp_stundenprofil_kwh"]) < sum(reihe), (
        "der WP-Anteil ist eine Teilmenge, kein Summand daneben"
    )


# ── 3 · P5 — bestes Fenster ─────────────────────────────────────────────────

async def test_p5_traegt_vier_dauern_und_ein_kostenprofil(db, monkeypatch):
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_bestes_fenster_ab")
    # ⚠ **Wie viele Dauern es gibt, hängt an der Uhr — und das ist richtig so.**
    # Um 21 Uhr passt kein 4-Stunden-Fenster mehr in den Tag; eine Probe, die
    # alle vier fordert, ist spätabends rot, ohne dass am Code etwas fehlt
    # (in `Pacific/Auckland` am 21.09.2026 genau so aufgefallen). Geprüft wird
    # deshalb: es gibt so viele Dauern, wie Platz ist, und jede ist vollständig.
    erwartet = [d for d in (1, 2, 3, 4) if JETZT.hour + d <= 24]
    assert [d for d in (1, 2, 3, 4) if f"dauer_{d}h" in sv.zusatz_attribute] == erwartet
    for d in erwartet:
        eintrag = sv.zusatz_attribute[f"dauer_{d}h"]
        assert eintrag["stunden"] == d
        assert "ab" in eintrag and "bis" in eintrag and "kosten_cent_kwh" in eintrag
    # ⛔ Hier stand bis 22.09.2026 `== 24`. Die Achse ist seit N-544 backward
    # und ohne Morgen-Satz **25** Slots lang: Slot 24 ist heute 23–24 Uhr und
    # fiele auf einer 24er-Achse heraus, obwohl er noch im Rahmen liegt. Die
    # Profil-Attribute folgen der Achse — sonst waere ein Fenster in Slot 24
    # im Attribut nicht auffindbar.
    assert len(sv.zusatz_attribute["kosten_profil_cent_kwh"]) == 25
    assert sv.zusatz_attribute["preisquelle"] == "boersenpreis"
    erstes = f"dauer_2h" if "dauer_2h" in sv.zusatz_attribute else f"dauer_{erwartet[0]}h"
    assert sv.value == sv.zusatz_attribute[erstes]["ab"]


async def test_p5_faellt_in_die_ueberschuss_stunden_wenn_sie_guenstiger_sind(db, monkeypatch):
    """Um 09:00 kostet die Überschussstunde 0 ct — sie schlägt jeden Preis."""
    from backend.services.ha_export_fenster import baue_fenster_kontext
    from backend.core.berechnungen.fenster import bestes_fenster

    ctx = baue_fenster_kontext(_prognose(), _preis(), jetzt=datetime(2026, 9, 21, 9, 0))
    f = bestes_fenster(ctx.kosten, dauer_h=2, ab_h=9, frist_h=ctx.frist_slot)
    assert f.kosten_cent_kwh == 0.0
    assert 9 <= f.ab <= 14


# ── 4 · P3 — Arbitrage ──────────────────────────────────────────────────────

async def _speicher(db, anlage_id, **parameter):
    from backend.models import Investition

    inv = Investition(
        anlage_id=anlage_id, typ="speicher", bezeichnung="Akku",
        anschaffungsdatum=date(2025, 1, 1), anschaffungskosten_gesamt=8000.0,
        leistung_kwp=10.0, parameter=parameter,
    )
    db.add(inv)
    await db.commit()
    return inv


async def test_p3_entsteht_nur_mit_laedt_aus_netz(db, monkeypatch):
    """⭐ Das Gate ist `laedt_aus_netz`, nicht `arbitrage_faehig`."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    await _speicher(db, anlage.id, laedt_aus_netz=False, arbitrage_faehig=False)
    _stelle_quellen(monkeypatch, _prognose(speicher_soc_prozent=10.0), _preis())

    werte, _ = await _rechne(db, anlage)
    assert "eedc_arbitrage_vorschlag_kwh" not in _keys(werte)


async def test_p3_entsteht_mit_laedt_aus_netz_auch_ohne_arbitrage_haken(db, monkeypatch):
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    await _speicher(db, anlage.id, laedt_aus_netz=True, arbitrage_faehig=False)
    # Kurz nach Mitternacht: das Preistal um 03:00 liegt noch vor uns, der
    # Gipfel um 19:00 auch. Ohne gestellte Uhr wäre die Probe eine Wette auf
    # die Stunde ihres Laufs (N-167).
    _stelle_quellen(monkeypatch, _prognose(speicher_soc_prozent=10.0), _preis())

    from backend.services.ha_export_fenster import baue_fenster_kontext
    from backend.core.berechnungen.fenster import arbitrage_vorschlag

    ctx = baue_fenster_kontext(
        _prognose(speicher_soc_prozent=10.0), _preis(), jetzt=datetime(2026, 9, 21, 1, 0)
    )
    defizit = [max(0.0, 0.5 - p) for p in _prognose()["stundenprofil_heute"]]
    ergebnis = arbitrage_vorschlag(
        ctx.kosten, defizit, frei_kwh=9.0, wirkungsgrad_prozent=90.0,
        guenstig=ctx.guenstig, ab_h=1,
    )
    assert ergebnis is not None, "Laden bei 10 ct, Entladen gegen 45 ct lohnt"
    # ⛔ Hier stand bis 22.09.2026 `(2, 3)`/`(2,)`. Das Preistal der Fixture
    # liegt bei den **forward** beschrifteten Boersenstunden 2 und 3; auf der
    # backward-Achse sind das die Slots **3 und 4** (N-544) — dieselben
    # physischen Stunden.
    assert ergebnis.lade_stunden in ((3, 4), (3,))

    # N-856: der Sensor nennt das Profil, mit dem sein Defizit gerechnet ist — Modell A des Fenster-Kontexts
    # (`verbrauch_profil_typ`/`_tage` der Prognose), nicht die Verbrauchsannahme der Speicher-Simulation (Modell B).
    from types import SimpleNamespace
    from backend.api.routes.ha_export.anlage_steuerung import _arbitrage_sensor

    speicher = await _speicher(db, anlage.id, laedt_aus_netz=True, arbitrage_faehig=True)
    prognose = _prognose(speicher_soc_prozent=10.0)
    werte = []
    await _arbitrage_sensor(
        anlage=anlage, db=db, sensor_values=werte, prognose=prognose, fenster_ctx=ctx, heute=HEUTE,
        speicher_eta={speicher.id: SimpleNamespace(wirkungsgrad=90.0, quelle="gepflegt", messung=None)},
        speicher=[speicher],
    )
    (sv,) = werte
    assert sv.definition.key == "eedc_arbitrage_vorschlag_kwh"
    assert ctx.profil_attribute == {"profil_typ": "individuell_werktag", "profil_tage": 7}
    assert {k: sv.zusatz_attribute.get(k) for k in ("profil_typ", "profil_tage")} == ctx.profil_attribute
    # Gegenprobe: die Annahme der Simulation (Modell B) steht in der Prognose und darf hier nicht erscheinen.
    assert prognose["speicher_verbrauch_profil"]["profil_typ"] != ctx.profil_attribute["profil_typ"]
    assert not {"profil_wochen", "profil_stufe", "profil_halbwertszeit_tage", "verbrauch_annahme_kwh"} & set(
        sv.zusatz_attribute)


async def test_p3_bleibt_gleich_mit_dem_ueberschuss_von_morgen(db):
    """Seit dem 10.12.2026 rechnet der Fenster-Kontext bei 48 Slots auch den Überschuss von morgen — der
    Arbitrage-Vorschlag bleibt dabei gleich (Menge, Stunden, Ersparnis, alle Attribute): er paart je Defizitstunde nur
    günstige Stunden davor, und für morgen führt der Kontext kein Defizit (``verbrauch_kwh`` ab Slot 25 leer).

    Lage: 01:00, Preistal heute 02–04 Uhr (10 ct), morgen günstig 10–12 Uhr (3 ct), 9 kWh frei, heute 5,5 kWh Defizit —
    der Vorschlag lädt 5,5 kWh ab 02:00 Uhr (96 ct), es bleibt Platz für morgen. Gegenprobe am Kontext im selben Test:
    trägt er die Verbrauchsreihe von morgen, entsteht ein Defizit morgen, und der Vorschlag bewegt sich (9 kWh, zweite
    Ladestunde morgen 10:00 Uhr, 189 ct)."""
    from dataclasses import replace
    from types import SimpleNamespace
    from backend.api.routes.ha_export.anlage_steuerung import _arbitrage_sensor
    from backend.services.ha_export_fenster import baue_fenster_kontext

    anlage = await _anlage(db)
    speicher = await _speicher(db, anlage.id, laedt_aus_netz=True, arbitrage_faehig=True)
    pv = _prognose()["stundenprofil_heute"]
    morgen = {"stundenprofil_day_plus_1": pv, "verbrauch_morgen_stundenprofil_kwh": [0.5] * 24,
              "verbrauch_morgen_stunden_label": list(range(24)), "verbrauch_morgen_datum": "2026-09-22"}
    preis = _preis(rang_profil_morgen=[
        {"stunde": h, "rang": 1 if h in (10, 11) else 99, "preis_cent": 3.0 if h in (10, 11) else 25.0,
         "unter_schwelle": h in (10, 11)} for h in range(24)])
    jetzt = datetime(2026, 9, 21, 1, 0)

    async def _vorschlag(prognose, ctx):
        werte = []
        await _arbitrage_sensor(
            anlage=anlage, db=db, sensor_values=werte, prognose=prognose, fenster_ctx=ctx, heute=HEUTE,
            speicher_eta={speicher.id: SimpleNamespace(wirkungsgrad=90.0, quelle="gepflegt", messung=None)},
            speicher=[speicher],
        )
        (sv,) = werte
        return sv.value, sv.zusatz_attribute

    p_ohne, p_mit = _prognose(speicher_soc_prozent=10.0), _prognose(speicher_soc_prozent=10.0, **morgen)
    ctx_ohne, ctx_mit = baue_fenster_kontext(p_ohne, preis, jetzt=jetzt), baue_fenster_kontext(p_mit, preis, jetzt=jetzt)
    assert len(ctx_mit.kosten) == 48 and sum(ctx_mit.ueberschuss_kwh[25:]) > 0, "der Überschuss von morgen ist da"
    assert ctx_mit.kosten[36] < ctx_ohne.kosten[36], "er senkt die Kosten der günstigen Stunde von morgen"
    assert ctx_mit.verbrauch_kwh[25:] == [0.0] * 23 == ctx_ohne.verbrauch_kwh[25:]
    ohne = await _vorschlag(p_ohne, ctx_ohne)
    assert await _vorschlag(p_mit, ctx_mit) == ohne
    assert (ohne[0], ohne[1]["stunden"], ohne[1]["ersparnis_cent"]) == (5.5, ["02:00"], 96)

    # Gegenprobe: der Kontext trägt den Verbrauch von morgen (der naheliegende Baufehler) ⇒ der Vorschlag bewegt sich.
    mit_verbrauch = replace(ctx_mit, verbrauch_kwh=ctx_mit.verbrauch_kwh[:25] + [0.5] * 23)
    x = await _vorschlag(p_mit, mit_verbrauch)
    assert (x[0], x[1]["stunden"], x[1]["ersparnis_cent"]) == (9.0, ["02:00", "10:00"], 189)


# ── 5 · P6 — Abweichungs-Ampel ──────────────────────────────────────────────

async def test_p6_ohne_genauigkeits_tracking_gibt_es_keine_ampel(db, monkeypatch):
    """Ohne Lernfaktor gibt es keine Schwelle — und dann keinen binary_sensor."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    assert "eedc_prognose_auffaellig" not in _keys(werte), (
        "kein Genauigkeits-Tracking ⇒ keine Ampel (ADR-002/P4)"
    )


async def test_p6_zahl_entsteht_sobald_der_tag_prognose_hatte(db, monkeypatch):
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    sv = _sv(werte, "eedc_prognose_abweichung_heute_prozent")
    # Handrechnung: PV-Reihe bis 12:30 ⇒ Stunden 0–11 ⇒ 1+2+4+5 = 12,0 kWh Soll,
    # IST 9,0 kWh ⇒ (9 − 12) ÷ 12 × 100 = −25,0 %.
    soll = sum(_prognose()["stundenprofil_heute"][:JETZT.hour])
    assert soll == pytest.approx(12.0)
    assert sv is not None
    assert sv.value == pytest.approx(-25.0)
    assert sv.zusatz_attribute["ist_kwh"] == 9.0
    assert sv.zusatz_attribute["prognose_kwh"] == pytest.approx(12.0)
    # ⛔ Hier stand bis 22.09.2026 „12:00" — die UHR-Stunde. `bis_stunde` ist
    # eine End-Angabe ueber die letzte einbezogene Stunde: summiert werden die
    # Slots 0…11, und Slot 11 endet um **11:00** (N-544).
    assert sv.zusatz_attribute["bis_stunde"] == "11:00"


async def test_p6_ampel_mit_schwelle(db, monkeypatch):
    """Mit Lernfaktor und Historie entsteht die Ampel — und sie rechnet 2 × MAE."""
    anlage = await _anlage(db)
    heute = HEUTE
    await _tagesprofil(db, anlage.id, heute)
    # Zehn Tage, an denen die Prognose je 10 % zu hoch lag ⇒ MAE = 10 %.
    for i in range(1, 11):
        db.add(TagesZusammenfassung(
            anlage_id=anlage.id, datum=heute - timedelta(days=i),
            pv_prognose_final_kwh=11.0, komponenten_kwh={"pv_1": 10.0},
            # N-782: die eedc-Reihe der Ampel ist das Day-Ahead-Profil (Σ 11 kWh).
            pv_prognose_stundenprofil=[0.0] * 12 + [11.0] + [0.0] * 11,
        ))
    await db.commit()

    from backend.api.routes import live_wetter

    async def _lern(anlage_id, db_, quelle="openmeteo"):
        return 1.0

    monkeypatch.setattr(live_wetter, "_get_lernfaktor", _lern)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    from backend.services.prognose_genauigkeit_service import eedc_mae_prozent

    mae, tage = await eedc_mae_prozent(db, anlage.id, heute=heute)
    assert tage == 10
    assert mae == pytest.approx(10.0), "(11 − 10) ÷ 10 × 100 = 10 % an zehn Tagen"

    werte, _ = await _rechne(db, anlage)
    ampel = _sv(werte, "eedc_prognose_auffaellig")
    assert ampel is not None
    assert ampel.zusatz_attribute["schwelle_prozent"] == pytest.approx(20.0)
    assert ampel.zusatz_attribute["mae_30_tage_prozent"] == pytest.approx(10.0)
    # Abweichung −25 % liegt über 2 × MAE (20 %), und vier Sonnenstunden sind
    # vergangen ⇒ die Ampel steht auf AN.
    assert ampel.value is True

    # Harte Regel Nr. 6 (Etappe 1, Lauf 9): hat der PV-Zähler heute nichts geliefert, liefert der Kanon kein Ist (vorher
    # 0,0 ⇒ −100 % und Ampel an) — Abweichung und Ampel bleiben weg; die MQTT-Synchronisation leert sie («unbekannt»).
    _stelle_quellen(monkeypatch, _prognose(ist_bisher_kwh=None), _preis())
    werte, _ = await _rechne(db, anlage)
    assert {"eedc_prognose_abweichung_heute_prozent", "eedc_prognose_auffaellig"}.isdisjoint(_keys(werte))
    # Gegenprobe Nr. 2 c: eine gelieferte 0 ist ein Wert — −100 %, und die Ampel rechnet mit ihr.
    _stelle_quellen(monkeypatch, _prognose(ist_bisher_kwh=0.0), _preis())
    werte, _ = await _rechne(db, anlage)
    assert _sv(werte, "eedc_prognose_abweichung_heute_prozent").value == pytest.approx(-100.0)
    assert _sv(werte, "eedc_prognose_auffaellig").value is True


# ── 6 · Degradation (ADR-002/P4) — die Pflichtmatrix ────────────────────────

async def test_ohne_tagesprofil_fehlen_e1_e2_e5_der_rest_bleibt(db, monkeypatch):
    """Standalone ohne Live-Quelle: die Zustandsgrößen fehlen, die Pläne nicht."""
    anlage = await _anlage(db)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    keys = _keys(werte)

    for fehlt in ("eedc_ueberschuss_heute_kwh", "eedc_ueberschuss_jetzt_kw",
                  "eedc_ueberschuss_verfuegbar", "eedc_netzbezug_spitze_heute_kw"):
        assert fehlt not in keys, f"{fehlt} darf ohne Tagesprofil nicht entstehen"
    # Was nur Prognose + Preis braucht, bleibt.
    assert "eedc_ueberschuss_prognose_heute_kwh" in keys
    assert "eedc_bestes_fenster_ab" in keys


async def test_ohne_individuelles_profil_fehlen_p1_und_p2(db, monkeypatch):
    """N-332: kein individuelles Verbrauchsprofil ⇒ kein Modell-A-Sensor."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    ohne = _prognose(
        verbrauch_heute_kwh=None, verbrauch_stundenprofil_kwh=None,
        verbrauch_wp_stundenprofil_kwh=None, verbrauch_profil_typ=None,
    )
    _stelle_quellen(monkeypatch, ohne, _preis())

    werte, kontext = await _rechne(db, anlage)
    keys = _keys(werte)
    assert "eedc_verbrauchsprognose_heute_kwh" not in keys
    assert "eedc_ueberschuss_prognose_heute_kwh" not in keys
    # Der Preis allein trägt P5 weiter — und der Überschuss ist dort 0.
    assert "eedc_bestes_fenster_ab" in keys
    assert not kontext["fenster"].hat_ueberschuss


async def test_ohne_preis_rechnet_p5_nur_in_den_ueberschuss_stunden(db, monkeypatch):
    """Nur Überschuss, kein Preis: das Fenster liegt **im** Überschuss-Block."""
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), None)

    werte, kontext = await _rechne(db, anlage)
    ctx = kontext["fenster"]
    assert ctx is not None and ctx.preisquelle == "keine"
    assert "eedc_guenstige_stunde" not in _keys(werte), "ohne Preis keine Günstig-Ampel"
    sv = _sv(werte, "eedc_bestes_fenster_ab")
    if sv is not None:
        assert sv.zusatz_attribute["preisquelle"] == "keine"


async def test_ohne_preis_und_ohne_ueberschuss_gibt_es_keinen_kontext(db, monkeypatch):
    anlage = await _anlage(db)
    ohne = _prognose(
        verbrauch_stundenprofil_kwh=None, stundenprofil_heute=[0.0] * 24,
    )
    _stelle_quellen(monkeypatch, ohne, None)

    werte, kontext = await _rechne(db, anlage)
    assert kontext["fenster"] is None
    assert "eedc_bestes_fenster_ab" not in _keys(werte)


async def test_ohne_speicher_fehlen_e3_e4_und_die_voll_ampel(db, monkeypatch):
    anlage = await _anlage(db)
    heute = HEUTE
    # Tagesprofil OHNE SoC — eine Anlage ohne Speicher.
    db.add(TagesEnergieProfil(anlage_id=anlage.id, datum=heute, stunde=11,
                              ueberschuss_kw=1.0, defizit_kw=0.0, netzbezug_kw=0.0))
    db.add(TagesZusammenfassung(anlage_id=anlage.id, datum=heute,
                                ueberschuss_kwh=3.0, defizit_kwh=1.0,
                                peak_netzbezug_kw=2.0))
    await db.commit()
    ohne = _prognose(speicher_soc_prozent=None, speicher_voll_um=None,
                     speicher_voll_um_slot=None, speicher_kap_kwh=None)
    _stelle_quellen(monkeypatch, ohne, _preis())

    werte, _ = await _rechne(db, anlage)
    keys = _keys(werte)
    for fehlt in ("eedc_speicher_soc_prozent", "eedc_speicher_voll",
                  "eedc_speicher_voll_um_ts", "eedc_arbitrage_vorschlag_kwh"):
        assert fehlt not in keys, f"{fehlt} darf ohne Speicher nicht entstehen"


async def test_kein_sensor_traegt_eine_erfundene_null(db, monkeypatch):
    """Quer über die Gruppe: ein entstandener Sensor hat einen echten Wert.

    ⚠ `False` ist ein Wert (ein `binary_sensor`, der AUS ist, sagt etwas) —
    `None` ist keiner und darf gar nicht erst in der Liste stehen.
    """
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, HEUTE)
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    werte, _ = await _rechne(db, anlage)
    for sv in werte:
        assert sv.value is not None, f"{sv.definition.key} steht mit None in der Liste"


# ── N-870 · Zähler mit Zyklus tragen `total_increasing` (12.12.2026) ─────────

def test_n870_zaehler_mit_zyklus_tragen_nie_total_ohne_ruecksetz_angabe():
    """Ein Sensor, der periodisch bei 0 beginnt, trägt nie ``total`` ohne Rücksetz-Angabe (eedc gibt kein ``last_reset``
    mit): Home Assistant zählte den Rückfall auf 0 sonst als Abnahme (Lab, HA 2026.12.1: «Überschuss heute» 3 → 0 =
    Summe −3, Tagesänderung 0 statt 3 kWh). Geprüft an der Definition und am Discovery-Payload, den HA liest; die
    REST-YAML schreibt ``sensor.state_class`` unverändert (``ha_export/sensoren.py``).

    Die Menge der Zähler mit Zyklus ist geschlossen (Erhebung N-870 über alle 23 Zähler des Katalogs); ein neuer
    Schlüssel, der seine Periode im Namen trägt (``heute``, ``tag``, ``woche``, ``monat``, ``jahr``), muss das Merkmal
    ``zyklus`` tragen — sonst fiele er durch diese Prüfung."""
    from backend.services.ha_sensors_export import get_all_sensor_definitions
    from backend.services.mqtt_client import MQTTClient, MQTTConfig

    defs = get_all_sensor_definitions()
    mit_zyklus = {d.key: d for d in defs if d.zyklus is not None}
    assert {k: d.zyklus for k, d in mit_zyklus.items()} == {
        "eedc_ueberschuss_heute_kwh": "tag", "sonstiges_verbrauch_monat_kwh": "monat"}
    periode_im_namen = {"heute", "tag", "woche", "monat", "jahr"}
    ohne_merkmal = [d.key for d in defs if d.state_class in ("total", "total_increasing")
                    and periode_im_namen & set(d.key.split("_")) and d.zyklus is None]
    assert not ohne_merkmal, f"Zähler mit Periode im Namen ohne Merkmal zyklus: {ohne_merkmal}"

    client = MQTTClient(MQTTConfig(host="localhost"))
    for key, d in mit_zyklus.items():
        assert d.state_class == "total_increasing", key
        payload = client._build_discovery_payload(d, 1, "Testanlage")
        assert payload["state_class"] == "total_increasing", key
        assert "last_reset_value_template" not in payload, key


# ── N-864 · Tageswechsel (R-T1/R-T2, Gernot 11.12.2026) ─────────────────────

async def test_n864_tageswechsel_null_ab_mitternacht_letzte_stunde_des_vortags_rest_gleich_mqtt(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Der Tageswechsel ist kein Grund für «unbekannt» (R-T1). Eine Welt am festen Tag ``HEUTE`` (der Vortag hat bis 23 Uhr
    gemessen, heute noch nichts); die Uhr steht (``stehende_uhr``), damit REST und MQTT, die keine Uhr übergeben bekommen,
    dieselbe Lage sehen wie die Rechnung; im selben Test:

    * 00:00:05 — «Überschuss heute» 0 mit ``stand`` «00:00»; «jetzt»/«verfügbar» = die letzte gemessene Stunde des Vortags
      (Zeile 23 = 22–23 Uhr); «Netzbezugs-Spitze heute» 0, weil der Vortag eine Spitze trägt (Regeländerung Gernot
      11.12.2026: R-T1 für die ganze Gruppe; gespeichert wird die 0 nicht). Gegenprobe: eine Anlage ohne Messung (und ohne
      Spitze am Vortag) bekommt keinen Sensor der Gruppe, keine 0.
    * REST (``get_anlage_sensors``) = MQTT (``publish_anlage_sensors``), Wert und Attribut für Attribut.
    * Nach der ersten Stunde (Zeile 1 = 00–01 Uhr): die Zahl von *Cockpit → Tag* (``tage-werte``) mit ``stand`` «01:00»,
      «jetzt» ist die Stunde von heute; mit dem ersten Wert der Tageszeile zeigt die Spitze ihn.
    * «Prognose-Abweichung» vor der ersten Sonnenstunde (Entscheid Gernot 11.12.2026): die Prozentzahl bleibt unbekannt
      (Soll 0), «auffällig» steht auf AUS mit dem Grund «noch keine 3 vollen Sonnenstunden (0)» — um 00:00:05 und nach der
      ersten Stunde, REST = MQTT. Gegenproben: ohne Genauigkeits-Tracking (die Anlage ohne Messung) und ohne Prognose für
      heute (Stundenprofil nur Nullen) gibt es «auffällig» nicht.
    """
    from datetime import time as _time

    from backend.api.routes.energie_profil.tage import get_tage_werte
    from backend.api.routes.ha_export.sensoren import get_anlage_sensors
    from backend.services import ha_mqtt_sync

    from backend.services.prognose_genauigkeit_service import eedc_mae_prozent

    gruppe = ("eedc_ueberschuss_heute_kwh", "eedc_ueberschuss_jetzt_kw", "eedc_ueberschuss_verfuegbar",
              "eedc_netzbezug_spitze_heute_kw")
    p6 = ("eedc_prognose_abweichung_heute_prozent", "eedc_prognose_auffaellig")
    heute = HEUTE
    stehende_uhr.stelle(datetime.combine(heute, _time(0, 0, 5)))
    anlage = await _anlage(db)
    await _tagesprofil(db, anlage.id, heute - timedelta(days=1), bis_stunde=23)
    # Genauigkeits-Tracking wie in test_p6_ampel_mit_schwelle (Prognose je 10 % zu hoch ⇒ MAE 10 %, Schwelle 20 %).
    for i in range(2, 12):
        db.add(TagesZusammenfassung(anlage_id=anlage.id, datum=heute - timedelta(days=i), pv_prognose_final_kwh=11.0,
                                    komponenten_kwh={"pv_1": 10.0}, pv_prognose_stundenprofil=[0.0] * 12 + [11.0] + [0.0] * 11))
    await db.commit()
    leer = await _anlage(db)
    _stelle_quellen(monkeypatch, _prognose(), _preis())
    mae, mae_tage = await eedc_mae_prozent(db, anlage.id, heute=heute)
    assert (mae, mae_tage) == (pytest.approx(10.0), 10)
    ampel_vor_sonne = {"schwelle_prozent": 20.0, "mae_30_tage_prozent": mae, "mae_tage": 10, "sonnenstunden_bisher": 0,
                       "grund": "noch keine 3 vollen Sonnenstunden (0) — die Abweichung ist noch nicht aussagekräftig"}

    werte, _ = await _rechne(db, anlage, datetime.combine(heute, _time(0, 0, 5)))
    e1 = _sv(werte, "eedc_ueberschuss_heute_kwh")
    assert (e1.value, e1.zusatz_attribute) == (0.0, {"defizit_heute_kwh": 0.0, "stand": "00:00"})
    jetzt = _sv(werte, "eedc_ueberschuss_jetzt_kw")
    assert jetzt.value == 2.5
    assert (jetzt.zusatz_attribute["stunde_von"], jetzt.zusatz_attribute["stunde_bis"]) == ("22:00", "23:00")
    verfuegbar = _sv(werte, "eedc_ueberschuss_verfuegbar")
    assert (verfuegbar.value, verfuegbar.zusatz_attribute["seit"]) == (True, "09:00")
    assert _sv(werte, "eedc_netzbezug_spitze_heute_kw").value == 0.0, "R-T1: die Spitze ab Mitternacht 0"
    assert _sv(werte, p6[0]) is None, "vor der ersten Sonnenstunde keine Prozentzahl (Soll 0; 0 % wäre erfunden)"
    ampel = _sv(werte, p6[1])
    assert ampel is not None, "«auffällig» vor der ersten Sonnenstunde: AUS mit Grund, nicht weg (Gernot 11.12.2026)"
    assert (ampel.value, ampel.zusatz_attribute) == (False, ampel_vor_sonne)
    ohne, _ = await _rechne(db, leer, datetime.combine(heute, _time(0, 0, 5)))
    assert not _keys(ohne) & set(gruppe), "Gegenprobe: ohne Messung keine 0 und kein «jetzt»"
    assert not _keys(ohne) & set(p6), "Gegenprobe: ohne Genauigkeits-Tracking kein «auffällig»"
    _stelle_quellen(monkeypatch, _prognose(stundenprofil_heute=[0.0] * 24), _preis())
    ohne_prognose, _ = await _rechne(db, anlage, datetime.combine(heute, _time(0, 0, 5)))
    assert not _keys(ohne_prognose) & set(p6), "Gegenprobe: ohne Prognose für heute (Stundenprofil nur 0) kein «auffällig»"
    _stelle_quellen(monkeypatch, _prognose(), _preis())

    # REST = MQTT (beide lesen die gestellte Uhr — heute ist noch keine Stunde gemessen).
    rest = {s.key: (s.value, s.attribute) for s in (await get_anlage_sensors(anlage.id, db)).sensors if s.key in gruppe + p6}
    mqtt: dict = {}

    class _Klient:
        is_available = True

        async def publish_all_sensors(self, svs, anlage_id, anlage_name, investition_id=None, investition_name=None):
            if investition_id is None:
                mqtt.update({sv.definition.key: (sv.value, dict(sv.zusatz_attribute))
                             for sv in svs if sv.definition.key in gruppe + p6})
            return {"total": len(svs), "success": len(svs), "failed": 0, "errors": []}

        async def publish_sensor_value(self, *a, **k):
            return True

    async def _broker(_db):
        return None

    async def _abwahl(_db):
        return set()
    monkeypatch.setattr(ha_mqtt_sync, "resolve_broker_config", _broker)
    monkeypatch.setattr(ha_mqtt_sync, "abgewaehlte_sensoren", _abwahl)
    monkeypatch.setattr(ha_mqtt_sync, "MQTTClient", lambda *a, **k: _Klient())
    await ha_mqtt_sync.publish_anlage_sensors(db, anlage, skip_jitter=True)
    assert set(rest) == set(gruppe) | {p6[1]}
    assert rest == mqtt, (rest, mqtt)

    # «App: Prognose-Seiten» C3 (K3-9): die Route «Heute steuern» zeigt, was der Sensor-Lauf trägt — auch um 00:00:05
    # (Überschuss heute 0, «letzte Stunde» die des Vortags, «auffällig» AUS mit Grund). Gegenprobe: eine eigene Rechnung
    # aus den Stunden von heute hätte keine «letzte Stunde» (heute ist noch keine Stunde gemessen).
    from backend.api.routes.aussicht_heute import get_heute_steuern
    steuern = await get_heute_steuern(anlage_id=anlage.id, db=db)
    _steuern_gleich_lauf(steuern, werte)
    route = {w.sensor.key: w for w in steuern.ueberschuss + steuern.abweichung}
    assert (route["eedc_ueberschuss_heute_kwh"].sensor.value, route["eedc_ueberschuss_jetzt_kw"].sensor.value) == (0, 2.5)
    assert route["eedc_prognose_auffaellig"].sensor.value is False and p6[0] not in route
    assert route["eedc_ueberschuss_prognose_heute_kwh"].modell == "A" and route["eedc_ueberschuss_jetzt_kw"].modell is None
    # Tagesleiste (12.12.2026): `tagesachse` legt Platz s der Stundenreihen auf die Stunde [s−1, s) von heute; der erste
    # Platz mit Überschuss in `stundenprofil_kwh` ist der Beginn des ersten Blocks in `fenster`. Gegenprobe: «Platz s =
    # s Uhr» läge eine Stunde später.
    achse = {a.platz: a for a in steuern.tagesachse}
    assert sorted(achse) == list(range(1, 25))
    assert achse[1].ab.startswith(f"{heute.isoformat()}T00:00")
    assert achse[24].bis.startswith(f"{(heute + timedelta(days=1)).isoformat()}T00:00")
    p2 = route["eedc_ueberschuss_prognose_heute_kwh"].sensor.attribute
    erster = next(i for i, v in enumerate(p2["stundenprofil_kwh"]) if v > 0)
    assert p2["fenster"][0]["ab"] == achse[erster].ab
    assert not achse[erster].ab.startswith(f"{heute.isoformat()}T{erster:02d}:00"), "Gegenprobe: Platz = Stunde"
    eigene_stunden = [z for z in (await db.execute(select(TagesEnergieProfil).where(
        TagesEnergieProfil.anlage_id == anlage.id, TagesEnergieProfil.datum == heute))).scalars()]
    assert eigene_stunden == [], "Gegenprobe: aus den Stunden von heute gäbe es um 00:00:05 keine «letzte Stunde»"
    # K3-11: 21 kWh Überschuss erwartet (kein Wallbox-Anteil ⇒ der Sensor), kein Gerät ⇒ es gibt etwas zu verschieben.
    assert (steuern.erwarteter_ueberschuss_aus, steuern.nichts_zu_verschieben) == (
        "eedc_ueberschuss_prognose_heute_kwh", False)

    # Nach der ersten Stunde: Zeile 1 (00–01 Uhr), kein Überschuss, 0,8 kWh Defizit.
    db.add(TagesEnergieProfil(anlage_id=anlage.id, datum=heute, stunde=1, pv_kw=0.0, verbrauch_kw=0.8,
                              ueberschuss_kw=0.0, defizit_kw=0.8, netzbezug_kw=0.8))
    db.add(TagesZusammenfassung(anlage_id=anlage.id, datum=heute, peak_netzbezug_kw=1.3))
    await db.commit()
    stehende_uhr.stelle(datetime.combine(heute, _time(1, 5, 30)))
    werte, _ = await _rechne(db, anlage, datetime.combine(heute, _time(1, 5, 30)))
    tw = {z.datum: z for z in await get_tage_werte(anlage.id, heute, heute, db)}[heute]
    e1 = _sv(werte, "eedc_ueberschuss_heute_kwh")
    assert (e1.value, e1.zusatz_attribute) == (tw.ueberschuss_kwh, {"defizit_heute_kwh": tw.defizit_kwh, "stand": "01:00"})
    assert (tw.ueberschuss_kwh, tw.defizit_kwh) == (0.0, 0.8)
    jetzt = _sv(werte, "eedc_ueberschuss_jetzt_kw")
    assert (jetzt.value, jetzt.zusatz_attribute["stunde_von"], jetzt.zusatz_attribute["stunde_bis"]) == (-0.8, "00:00", "01:00")
    assert _sv(werte, "eedc_ueberschuss_verfuegbar").value is False
    assert _sv(werte, "eedc_netzbezug_spitze_heute_kw").value == 1.3, "mit dem ersten Wert der Wert, keine 0 mehr"
    assert _sv(werte, p6[0]) is None, "die erste Stunde ist keine Sonnenstunde: weiter keine Prozentzahl"
    ampel = _sv(werte, p6[1])
    assert (ampel.value, ampel.zusatz_attribute) == (False, ampel_vor_sonne)
    _steuern_gleich_lauf(await get_heute_steuern(anlage_id=anlage.id, db=db), werte)


def _steuern_gleich_lauf(steuern, werte) -> None:
    """K3-9: jeder Wert der Route «steuern» ist der Export-Sensor desselben Laufs (Schlüssel, gerundeter Wert, Attribute);
    jeder Sensor der drei Gruppen, den der Lauf trägt, steht in der Route."""
    from backend.api.routes.aussicht_heute import ABWEICHUNG_WERTE, SPEICHER_WERTE, UEBERSCHUSS_WERTE
    from backend.api.routes.ha_export.schemas import SensorExportItem

    lauf = {sv.definition.key: SensorExportItem.von_sensorwert(sv) for sv in werte if sv.value is not None}
    gruppen = {k for k, _m in SPEICHER_WERTE + UEBERSCHUSS_WERTE + ABWEICHUNG_WERTE}
    route = {w.sensor.key: w.sensor for w in steuern.speicher + steuern.ueberschuss + steuern.abweichung}
    assert route == {k: v for k, v in lauf.items() if k in gruppen}
