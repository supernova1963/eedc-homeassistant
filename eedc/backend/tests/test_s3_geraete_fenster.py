"""S3 je Gerät — P4 (Warmwasser) · P7 (Heizfenster) · P8 (Kühlfenster) · P9 (Sonstiges).

**Die Regel, die jede Probe hier prüft, ist die Aufnahmeregel** (Konzept §5):
ein Stück entsteht nur, wenn eedc alle drei Fragen mit einer vorhandenen
Größe beantworten kann — *wie viel* (Menge des Geräts), *wogegen*
(Stundenreihe), *was kommt heraus* (Fenster mit Betrag). Fehlt eine Antwort,
fehlt der Sensor — nicht sein Wert.

⚠ **Die Achse entscheidet, nicht die Bauart** (ADR-002/P13). Keine Probe hier
setzt `wp_art`; die Geräte unterscheiden sich allein darin, welche Achse
gemessen bzw. gepflegt ist.

⛔ **Keine echte Uhr.** Jeder Kontext bekommt eine gestellte Zeit (`HEUTE`/`_ctx`) —
sonst wäre jede Probe eine Wette auf die Stunde ihres Laufs (N-167).

Schwesterdateien: `test_s2_entscheidungs_sensoren.py` (dieselben Stücke
anlagenweit), `test_fenster_rechner.py` (der Layer darunter).
"""

from datetime import date, datetime, timedelta

import pytest

from backend.services.ha_export_fenster import baue_fenster_kontext


#: Die gestellte Uhr dieser Datei — ein Werktag im September.
HEUTE = date(2026, 9, 21)


# ── Aufbau ──────────────────────────────────────────────────────────────────

def _prognose(**ueberschreiben) -> dict:
    pv = [0.0] * 8 + [1.0, 2.0, 4.0, 5.0, 5.0, 4.0, 3.0, 1.0] + [0.0] * 8
    basis = {
        # Die Felder, die `prognose_und_preis_sensoren` liest — der Kontext-Aufbau
        # braucht nur die drei Reihen, der volle Lauf die ganze Antwort.
        "heute_kwh": sum(pv), "rest_today_kwh": 0.0, "heute_rollend_kwh": sum(pv),
        "ist_bisher_kwh": 0.0, "day_plus_1_kwh": None, "day_plus_2_kwh": None,
        "day_plus_3_kwh": None, "speicher_voll_um": None,
        "verbrauch_heute_kwh": 12.0, "verbrauch_profil_slots": 24,
        "stundenprofil_heute": pv,
        "verbrauch_stundenprofil_kwh": [0.5] * 24,
        "verbrauch_wp_stundenprofil_kwh": [0.0] * 5 + [1.5, 1.5, 1.0] + [0.2] * 16,
        "verbrauch_temperatur_c": [12.0] * 13 + [30.0, 33.0, 31.0] + [20.0] * 8,
        "verbrauch_profil_typ": "individuell_werktag",
        "verbrauch_profil_tage": 7,
    }
    basis.update(ueberschreiben)
    return basis


def _preis(**ueberschreiben) -> dict:
    def _p(h):
        return 10.0 if h in (2, 3, 4) else (45.0 if h in (18, 19) else 25.0)

    basis = {
        "rang_profil": [
            {"stunde": h, "rang": 1 if h in (2, 3, 4) else 99, "preis_cent": _p(h),
             "unter_schwelle": h in (2, 3, 4)}
            for h in range(24)
        ],
        "guenstig_schwelle_cent": 18.0,
        # Die Felder, die `prognose_und_preis_sensoren` liest — der Kontext-Aufbau
        # braucht nur `rang_profil`, der volle Lauf die ganze Antwort.
        "preis_rang": 99, "guenstige_stunden_anzahl": 3,
        "guenstige_stunden_tag": 0, "guenstige_stunden_nacht": 3,
        "preis_aktuell_cent": 25.0, "tages_durchschnitt_cent": 25.0,
        "optimierter_durchschnitt_cent": 22.0,
        "abstand_prozent": 13.6, "abstand_cent": 3.0,
        "datum": "2026-09-21", "morgen_verfuegbar": False,
    }
    basis.update(ueberschreiben)
    return basis


def _ctx(stunde: int = 0, **prognose_ueberschreiben):
    """Ein Fenster-Kontext mit **gestellter** Uhr (N-167)."""
    return baue_fenster_kontext(
        _prognose(**prognose_ueberschreiben), _preis(),
        jetzt=datetime.combine(HEUTE, datetime.min.time()).replace(hour=stunde),
    )


async def _anlage(db, sensor_mapping=None):
    from backend.models import Anlage, Monatsdaten

    anlage = Anlage(
        anlagenname="S3-Probe", leistung_kwp=10.0,
        installationsdatum=date(2024, 1, 1),
        latitude=48.1, longitude=11.5,
        sensor_mapping=sensor_mapping or {},
    )
    db.add(anlage)
    await db.flush()
    db.add(Monatsdaten(anlage_id=anlage.id, jahr=2025, monat=6,
                       einspeisung_kwh=400.0, netzbezug_kwh=200.0))
    await db.commit()
    return anlage


async def _geraet(db, anlage, typ: str, parameter: dict, zeilen: dict):
    """Ein Gerät samt Monatszeilen. ``zeilen``: {(jahr, monat): verbrauch_daten}."""
    from backend.models.investition import Investition, InvestitionMonatsdaten

    inv = Investition(
        anlage_id=anlage.id, typ=typ, bezeichnung=f"{typ} Probe",
        anschaffungsdatum=date(2024, 1, 1), anschaffungskosten_gesamt=5000.0,
        parameter=parameter,
    )
    db.add(inv)
    await db.flush()
    for (jahr, monat), daten in zeilen.items():
        db.add(InvestitionMonatsdaten(
            investition_id=inv.id, jahr=jahr, monat=monat, verbrauch_daten=daten,
        ))
    await db.commit()
    return inv


def _letzte_monate(heute: date, n: int = 3) -> list[tuple[int, int]]:
    out, jahr, monat = [], heute.year, heute.month
    for _ in range(n):
        monat -= 1
        if monat == 0:
            jahr, monat = jahr - 1, 12
        out.append((jahr, monat))
    return out


async def _rechne(db, inv, ctx, modus_map=None):
    from backend.api.routes.ha_export import calculate_investition_sensors

    return await calculate_investition_sensors(
        db, inv, None, None, modus_map, fenster_ctx=ctx,
    )


def _sv(werte, key):
    for sv in werte:
        if sv.definition.key == key:
            return sv
    return None


def _keys(werte):
    return {sv.definition.key for sv in werte}


# ── E2 je Gerät — Warmwasserbetrieb ─────────────────────────────────────────

async def test_wp_warmwasserbetrieb_folgt_dem_betriebsmodus(db):
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "waermepumpe", {}, {})

    werte = await _rechne(db, inv, _ctx(), modus_map={inv.id: "warmwasser"})
    assert _sv(werte, "wp_warmwasserbetrieb").value is True

    werte = await _rechne(db, inv, _ctx(), modus_map={inv.id: "heizen"})
    assert _sv(werte, "wp_warmwasserbetrieb").value is False


async def test_ohne_modus_zuordnung_gibt_es_den_sensor_nicht(db):
    """Dieselbe Leer-Regel wie bei `wp_betriebsmodus` (#398) — keine tote Entität."""
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "waermepumpe", {}, {})

    werte = await _rechne(db, inv, _ctx(), modus_map={})
    assert "wp_warmwasserbetrieb" not in _keys(werte)


# ── P4 — Warmwasser-Fenster ─────────────────────────────────────────────────

async def test_p4_gemessen_schlaegt_abgeleitet(db):
    """F-56: liegt ein Warmwasser-**Zähler** vor, trägt er die Menge.

    Handrechnung: 90 kWh gemessen in einem 30-Tage-Monat ⇒ 3 kWh/Tag.
    Der abgeleitete Modus-Split daneben (30 kWh) wird NICHT benutzt.
    """
    heute = date(2026, 9, 21)
    anlage = await _anlage(db)
    jahr, monat = _letzte_monate(heute, 1)[0]
    inv = await _geraet(
        db, anlage, "waermepumpe",
        {"getrennte_strommessung": True},
        {(jahr, monat): {
            "stromverbrauch_kwh": 300.0,
            "strom_heizen_kwh": 210.0,
            "strom_warmwasser_kwh": 90.0,
            "modus_strom_warmwasser_kwh": 30.0,
        }},
    )
    werte = await _rechne(db, inv, _ctx(stunde=0))
    sv = _sv(werte, "wp_warmwasser_fenster_ab")
    assert sv is not None
    assert sv.zusatz_attribute["herkunft"] == "gemessen"
    import calendar
    tage = calendar.monthrange(jahr, monat)[1]
    assert sv.zusatz_attribute["menge_kwh"] == pytest.approx(round(90.0 / tage, 1))


async def test_p4_abgeleitet_wenn_kein_zaehler_da_ist(db):
    """⛔ Und dann entsteht das Fenster trotzdem — die Hilfe behauptete Gegenteiliges."""
    heute = date(2026, 9, 21)
    anlage = await _anlage(db)
    jahr, monat = _letzte_monate(heute, 1)[0]
    inv = await _geraet(
        db, anlage, "waermepumpe", {},
        {(jahr, monat): {
            "stromverbrauch_kwh": 300.0,
            "modus_strom_warmwasser_kwh": 60.0,
            "modus_abdeckung_h": 700.0,
        }},
    )
    werte = await _rechne(db, inv, _ctx(stunde=0))
    sv = _sv(werte, "wp_warmwasser_fenster_ab")
    assert sv is not None
    assert sv.zusatz_attribute["herkunft"] == "abgeleitet"
    assert sv.zusatz_attribute["menge_kwh"] > 0


async def test_p4_liegt_im_ueberschuss_wenn_er_die_menge_deckt(db):
    """⭐ Der Überschuss schlägt das Preistal — und das ist richtig so.

    1 kWh Warmwasserstrom je Tag, verteilt auf zwei Stunden, sind 0,5 kWh je
    Stunde. Mittags stehen 3,5–4,5 kWh Überschuss zur Verfügung; die Menge ist
    dort **vollständig** gedeckt und kostet 0 ct. Das Preistal um 02:00 kostet
    10 ct. Eine Automation, die den Warmwasserspeicher mittags lädt, zahlt
    nichts — sie verdrängt Einspeisung, keinen Netzbezug.
    """
    heute = date(2026, 9, 21)
    anlage = await _anlage(db)
    jahr, monat = _letzte_monate(heute, 1)[0]
    import calendar
    tage = calendar.monthrange(jahr, monat)[1]
    inv = await _geraet(
        db, anlage, "waermepumpe", {"getrennte_strommessung": True},
        {(jahr, monat): {"stromverbrauch_kwh": 100.0, "strom_heizen_kwh": 70.0,
                         "strom_warmwasser_kwh": float(tage)}},   # genau 1 kWh/Tag
    )
    werte = await _rechne(db, inv, _ctx(stunde=0))
    sv = _sv(werte, "wp_warmwasser_fenster_ab")
    assert sv.zusatz_attribute["menge_kwh"] == pytest.approx(1.0)
    assert sv.zusatz_attribute["kosten_cent_kwh"] == pytest.approx(0.0)
        # ⛔ Hier stand bis 22.09.2026 `8 <= … <= 14`. Der PV-Wert an Index 8
        # deckt backward die Stunde **07–08 Uhr** (N-544) — das Fenster beginnt
        # also um 07:00, nicht um 08:00. Dieselbe physische Stunde, die richtige
        # Beschriftung.
    assert 7 <= int(sv.value[11:13]) <= 13, "das Fenster liegt in den Überschuss-Stunden"


async def test_p4_liegt_im_preistal_wenn_kein_ueberschuss_da_ist(db):
    """Ohne Überschussreihe gewinnt das Preistal — 02:00 mit 10 ct."""
    heute = date(2026, 9, 21)
    anlage = await _anlage(db)
    jahr, monat = _letzte_monate(heute, 1)[0]
    inv = await _geraet(
        db, anlage, "waermepumpe", {"getrennte_strommessung": True},
        {(jahr, monat): {"stromverbrauch_kwh": 100.0, "strom_heizen_kwh": 70.0,
                         "strom_warmwasser_kwh": 30.0}},
    )
    ctx = _ctx(stunde=0, verbrauch_stundenprofil_kwh=None)
    werte = await _rechne(db, inv, ctx)
    sv = _sv(werte, "wp_warmwasser_fenster_ab")
    assert sv.value.startswith("2026-09-21T02:00") or sv.value.startswith("2026-09-21T03:00")
    assert sv.zusatz_attribute["kosten_cent_kwh"] == pytest.approx(10.0)


async def test_p4_ohne_warmwasser_menge_kein_fenster(db):
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "waermepumpe", {}, {})
    werte = await _rechne(db, inv, _ctx())
    assert "wp_warmwasser_fenster_ab" not in _keys(werte)

    # N-845 (B5): getrennte Strommessung, «Strom Warmwasser» 0,0 und ein Zähler «Strom Lüftungsbetrieb» — mit dem
    # Kennzeichen zählen die Summanden als Zähler (Tor N-766): Warmwasser ist gemessen 0, kein Fenster. Ohne das
    # Kennzeichen läse das Fenster die 30 kWh Warmwasser aus dem Betriebsmodus (Gegenprobe = der Bruch vor B5).
    heute = date(2026, 9, 21)
    jahr, monat = _letzte_monate(heute, 1)[0]
    inv_b5 = await _geraet(db, anlage, "waermepumpe", {"getrennte_strommessung": True}, {(jahr, monat): {
        "stromverbrauch_kwh": 300.0, "strom_heizen_kwh": 290.0, "strom_warmwasser_kwh": 0.0,
        "betriebsart_strom_lueften_kwh": 1.0, "modus_strom_warmwasser_kwh": 30.0, "modus_abdeckung_h": 700.0,
    }})
    assert "wp_warmwasser_fenster_ab" not in _keys(await _rechne(db, inv_b5, _ctx(stunde=0)))


async def test_p4_ohne_fenster_kontext_kein_fenster(db):
    """Ohne Preis UND ohne Überschuss gibt es keinen Kontext — und keinen Sensor."""
    heute = date(2026, 9, 21)
    anlage = await _anlage(db)
    jahr, monat = _letzte_monate(heute, 1)[0]
    inv = await _geraet(
        db, anlage, "waermepumpe", {"getrennte_strommessung": True},
        {(jahr, monat): {"stromverbrauch_kwh": 100.0, "strom_warmwasser_kwh": 30.0}},
    )
    werte = await _rechne(db, inv, None)
    assert "wp_warmwasser_fenster_ab" not in _keys(werte)


# ── P7 — Heizfenster ────────────────────────────────────────────────────────

async def test_p7_nennt_die_guenstigen_heizstunden_und_die_ersparnis(db):
    """Heizprofil 1,5/1,5/1,0 kWh um 5–7 Uhr; das Preistal liegt um 2–4 Uhr.

    Ab Mitternacht liegen beide vor uns — aber verschoben wird nur **innerhalb**
    der Heizzeit (die Stunden mit WP-Anteil). Das Tal 2–4 gehört nicht dazu;
    die Ersparnis entsteht allein aus der Umverteilung innerhalb 5–23 Uhr.
    """
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "waermepumpe", {}, {})
    ctx = _ctx(stunde=0)

    werte = await _rechne(db, inv, ctx)
    sv = _sv(werte, "wp_heizfenster_stunden")
    assert sv is not None
    assert sv.value >= 1
    # ⛔ Hier stand bis 22.09.2026 `== 24` — s. die Begruendung bei P5 in
    # `test_s2_entscheidungs_sensoren.py`: die backward-Achse ist ohne
    # Morgen-Satz 25 Slots lang.
    assert len(sv.zusatz_attribute["heizstrom_stundenprofil_kwh"]) == 25
    assert all(":" in h for h in sv.zusatz_attribute["guenstige_heizstunden"])
    assert sv.zusatz_attribute["profil_typ"] == "individuell_werktag"


async def test_p7_ohne_wp_profil_gibt_es_kein_heizfenster(db):
    """N-332: ohne individuelles Profil keine WP-Reihe — und kein Sensor."""
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "waermepumpe", {}, {})
    ctx = _ctx(stunde=0, verbrauch_wp_stundenprofil_kwh=None)

    werte = await _rechne(db, inv, ctx)
    assert "wp_heizfenster_stunden" not in _keys(werte)


async def test_p7_sommer_ohne_heizbedarf_gibt_es_kein_fenster(db):
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "waermepumpe", {}, {})
    ctx = _ctx(stunde=0, verbrauch_wp_stundenprofil_kwh=[0.0] * 24)

    werte = await _rechne(db, inv, ctx)
    assert "wp_heizfenster_stunden" not in _keys(werte)


# ── P8 — Kühlfenster ────────────────────────────────────────────────────────

def _mapping_mit_kuehlzaehler(inv_id: int) -> dict:
    return {"investitionen": {str(inv_id): {"felder": {
        "betriebsart_strom_kuehlen_kwh": {"strategie": "sensor",
                                          "sensor_id": "sensor.wp_kuehlen"},
    }}}}


async def test_p8_braucht_zaehler_und_menge(db):
    """⛔ Beide Kriterien: Kühl-Zähler **und** eine gemessene Kühlstrom-Menge."""
    heute = date(2026, 9, 21)
    jahr, monat = _letzte_monate(heute, 1)[0]
    zeile = {"stromverbrauch_kwh": 200.0, "betriebsart_strom_kuehlen_kwh": 60.0,
             "modus_abdeckung_h": 700.0}

    # (a) Zähler zugeordnet + Menge ⇒ Fenster
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "waermepumpe", {}, {(jahr, monat): zeile})
    anlage.sensor_mapping = _mapping_mit_kuehlzaehler(inv.id)
    await db.commit()
    await db.refresh(inv)
    werte = await _rechne(db, inv, _ctx(stunde=6))
    assert "wp_kuehlfenster_ab" in _keys(werte)

    # (b) dieselbe Menge, aber KEIN zugeordneter Zähler und kein gemessenes Feld
    anlage2 = await _anlage(db)
    inv2 = await _geraet(
        db, anlage2, "waermepumpe", {},
        {(jahr, monat): {"stromverbrauch_kwh": 200.0,
                         "modus_strom_kuehlen_kwh": 60.0,
                         "modus_abdeckung_h": 700.0}},
    )
    werte2 = await _rechne(db, inv2, _ctx(stunde=6))
    assert "wp_kuehlfenster_ab" not in _keys(werte2), (
        "eine abgeleitete Kühlmenge ist kein Zähler (Wärme/Klima R1)"
    )


async def test_p8_liegt_vor_der_hitzespitze(db):
    """Temperaturmaximum um 14 Uhr ⇒ das Fenster endet spätestens 14:00."""
    heute = date(2026, 9, 21)
    jahr, monat = _letzte_monate(heute, 1)[0]
    anlage = await _anlage(db)
    inv = await _geraet(
        db, anlage, "waermepumpe", {},
        {(jahr, monat): {"stromverbrauch_kwh": 200.0,
                         "betriebsart_strom_kuehlen_kwh": 60.0,
                         "modus_abdeckung_h": 700.0}},
    )
    anlage.sensor_mapping = _mapping_mit_kuehlzaehler(inv.id)
    await db.commit()
    await db.refresh(inv)

    werte = await _rechne(db, inv, _ctx(stunde=6))
    sv = _sv(werte, "wp_kuehlfenster_ab")
    assert sv.zusatz_attribute["temperatur_max_um"] == "14:00"
    stunde_ab = int(sv.value[11:13])
    assert 6 <= stunde_ab <= 12, "das 2-Stunden-Fenster endet spätestens um 14:00"
    assert sv.zusatz_attribute["ueberschuss_kwh_im_fenster"] >= 0


async def test_p8_nach_der_spitze_gibt_es_kein_vorkuehlen_mehr(db):
    heute = date(2026, 9, 21)
    jahr, monat = _letzte_monate(heute, 1)[0]
    anlage = await _anlage(db)
    inv = await _geraet(
        db, anlage, "waermepumpe", {},
        {(jahr, monat): {"stromverbrauch_kwh": 200.0,
                         "betriebsart_strom_kuehlen_kwh": 60.0,
                         "modus_abdeckung_h": 700.0}},
    )
    anlage.sensor_mapping = _mapping_mit_kuehlzaehler(inv.id)
    await db.commit()
    await db.refresh(inv)

    werte = await _rechne(db, inv, _ctx(stunde=20))
    assert "wp_kuehlfenster_ab" not in _keys(werte)


def _ctx_tarife(stunde: int, wp: dict | None, **prognose_ueberschreiben):
    """Fenster-Kontext mit Bezugspreis-Reihen: «allgemein» 30 ct je Slot, «waermepumpe» 30 ct außer ``wp``
    ({slot: cent}, Quelle «zeitfenster»); ``wp=None`` = kein eigener WP-Tarif (die Reihe ist die allgemeine, wie
    `tarife_zum_stichtag` sie dann einsetzt)."""
    from backend.core.berechnungen.preis_reihe import PreisReihe
    from backend.services.ha_export_bezugspreis import Bezugspreise

    allgemein = PreisReihe([30.0] * 49, [False] * 49, "vertrag")
    waermepumpe = allgemein if wp is None else PreisReihe(
        [wp.get(i, 30.0) for i in range(49)], [i in wp for i in range(49)], "zeitfenster")
    bp = Bezugspreise(allgemein=allgemein, waermepumpe=waermepumpe, verguetung_cent=None, verguetung_quelle=None,
                      verguetung_grund=None, einspeisung_variabel=False, aufschlag=None, ust_prozent=19.0,
                      wp_eigener_tarif=wp is not None)
    return baue_fenster_kontext(
        _prognose(**prognose_ueberschreiben), _preis(), bp,
        jetzt=datetime.combine(HEUTE, datetime.min.time()).replace(hour=stunde),
    )


async def test_n851_die_fenster_der_wp_rechnen_mit_dem_wp_tarif(db):
    """N-851: Warmwasser-, Heiz- und Kühlfenster einer Wärmepumpe nehmen die Preis- und Kostenreihe des
    Wärmepumpen-Tarifs — bis 4.3.7 die des Haushalts, obwohl der Kontext die WP-Reihe trug (gemessen über die Route
    an devbox-r28: Ersparnis Warmwasser 27 statt 26 ct, Heizen 30 statt 28 ct). Gegenprobe im selben Test: ohne
    eigenen WP-Tarif (die WP-Reihe ist die allgemeine) bleibt jede Zahl, wie sie ohne WP-Reihe war."""
    jahr, monat = _letzte_monate(HEUTE, 1)[0]
    anlage = await _anlage(db)
    inv = await _geraet(
        db, anlage, "waermepumpe", {"getrennte_strommessung": True},
        {(jahr, monat): {"stromverbrauch_kwh": 200.0, "strom_heizen_kwh": 110.0, "strom_warmwasser_kwh": 30.0,
                         "betriebsart_strom_kuehlen_kwh": 60.0, "modus_abdeckung_h": 700.0}},
    )
    anlage.sensor_mapping = _mapping_mit_kuehlzaehler(inv.id)
    await db.commit()
    await db.refresh(inv)

    def _fenster(werte):
        ww, heiz, kuehl = (_sv(werte, k) for k in ("wp_warmwasser_fenster_ab", "wp_heizfenster_stunden",
                                                    "wp_kuehlfenster_ab"))
        return (ww.value, ww.zusatz_attribute["kosten_cent_kwh"], ww.zusatz_attribute["preisquelle"],
                heiz.zusatz_attribute["guenstige_heizstunden"], heiz.zusatz_attribute["ersparnis_cent_vs_profil"],
                heiz.zusatz_attribute["preisquelle"],
                kuehl.zusatz_attribute["delta_cent_kwh_vs_jetzt"], kuehl.zusatz_attribute["preisquelle"])

    # Warmwasser ohne Überschuss (kein Verbrauchsprofil); WP-Niedertarif 22–24 Uhr (Slots 23, 24) und 06–07 Uhr (Slot 7).
    nt = {7: 12.0, 23: 15.0, 24: 15.0}
    ohne_ww = await _rechne(db, inv, _ctx_tarife(0, None, verbrauch_stundenprofil_kwh=None))
    mit_ww = await _rechne(db, inv, _ctx_tarife(0, nt, verbrauch_stundenprofil_kwh=None))
    ww_ohne, ww_mit = _sv(ohne_ww, "wp_warmwasser_fenster_ab"), _sv(mit_ww, "wp_warmwasser_fenster_ab")
    assert ww_ohne.zusatz_attribute["kosten_cent_kwh"] == pytest.approx(30.0)
    assert ww_mit.value.startswith("2026-09-21T22:00")
    assert ww_mit.zusatz_attribute["kosten_cent_kwh"] == pytest.approx(15.0)
    assert ww_mit.zusatz_attribute["preisquelle"] == "zeitfenster"

    # Heizen und Kühlen um 06:00 (Slot 7 ist die laufende Stunde — dort liegt ein Niedertarif-Slot).
    ohne = _fenster(await _rechne(db, inv, _ctx_tarife(6, None)))
    mit = _fenster(await _rechne(db, inv, _ctx_tarife(6, nt)))
    assert mit[5] == mit[7] == "zeitfenster" and ohne[5] == ohne[7] == "vertrag"
    assert mit[4] != ohne[4], "Ersparnis des Heizfensters auf dem WP-Tarif"
    assert mit[6] == pytest.approx(ohne[6] + 18.0), "Kühlfenster gegen den WP-Preis der laufenden Stunde (12 statt 30 ct)"

    # Gegenprobe: ohne eigenen WP-Tarif dieselben Zahlen wie mit allein der allgemeinen Reihe.
    from backend.core.berechnungen.preis_reihe import LEERE_REIHE, PreisReihe
    from backend.services.ha_export_bezugspreis import Bezugspreise

    nur_allgemein = Bezugspreise(
        allgemein=PreisReihe([30.0] * 49, [False] * 49, "vertrag"), waermepumpe=LEERE_REIHE, verguetung_cent=None,
        verguetung_quelle=None, verguetung_grund=None, einspeisung_variabel=False, aufschlag=None, ust_prozent=19.0)
    ctx_allein = baue_fenster_kontext(_prognose(), _preis(), nur_allgemein,
                                      jetzt=datetime.combine(HEUTE, datetime.min.time()).replace(hour=6))
    assert _fenster(await _rechne(db, inv, ctx_allein)) == ohne


# ── P9 — Sonstiges/Verbraucher ──────────────────────────────────────────────

async def test_p9_liefert_erst_den_geraetesensor_dann_das_fenster(db):
    """⭐ P9 ist auch Stufe 1 — bis hierher gab es für ein solches Gerät gar keinen kWh-Wert."""
    heute = HEUTE
    anlage = await _anlage(db)
    zeilen = {(heute.year, heute.month): {
        "verbrauch_sonstig_kwh": 120.0, "bezug_pv_kwh": 90.0, "bezug_netz_kwh": 30.0,
    }}
    for jahr, monat in _letzte_monate(heute, 3):
        zeilen[(jahr, monat)] = {
            "verbrauch_sonstig_kwh": 150.0, "bezug_pv_kwh": 100.0, "bezug_netz_kwh": 50.0,
        }
    inv = await _geraet(db, anlage, "sonstiges", {"kategorie": "verbraucher"}, zeilen)

    ctx = _ctx(stunde=0)
    werte = await _rechne(db, inv, ctx)

    monat_sv = _sv(werte, "sonstiges_verbrauch_monat_kwh")
    assert monat_sv is not None and monat_sv.value == pytest.approx(120.0)
    assert monat_sv.zusatz_attribute["pv_anteil_prozent"] == pytest.approx(75.0)
    assert monat_sv.zusatz_attribute["bezug_netz_kwh"] == pytest.approx(30.0)

    fenster_sv = _sv(werte, "sonstiges_fenster_ab")
    assert fenster_sv is not None
    assert fenster_sv.zusatz_attribute["menge_kwh"] > 0


async def test_p9_pv_anteil_wie_das_cockpit_pv_durch_pv_plus_netz(db):
    """Päckchen DD (10.11.2026, Entscheid Gernot): das Attribut ``pv_anteil_prozent`` hat die Definition der
    Cockpit-Kachel — PV-Bezug ÷ (PV-Bezug + Netz-Bezug), Layer ``bezug_pv_anteil_prozent``. Ein Verbrauch, den PV und
    Netz nicht ganz aufteilen (120 gegen 60 + 30), ergab bis dahin 60/120 = 50 %; jetzt 60/90 = 66,7 %."""
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "sonstiges", {"kategorie": "verbraucher"}, {(HEUTE.year, HEUTE.month): {
        "verbrauch_sonstig_kwh": 120.0, "bezug_pv_kwh": 60.0, "bezug_netz_kwh": 30.0,
    }})
    monat_sv = _sv(await _rechne(db, inv, _ctx(stunde=0)), "sonstiges_verbrauch_monat_kwh")
    assert monat_sv.value == pytest.approx(120.0)
    assert monat_sv.zusatz_attribute["pv_anteil_prozent"] == pytest.approx(66.7)


async def test_p9_erzeuger_bekommt_keinen_verbraucher_sensor(db):
    """Die Kategorie entscheidet — ein BHKW ist kein verschiebbarer Verbraucher."""
    heute = HEUTE
    anlage = await _anlage(db)
    inv = await _geraet(
        db, anlage, "sonstiges", {"kategorie": "erzeuger"},
        {(HEUTE.year, HEUTE.month): {"erzeugung_kwh": 300.0}},
    )
    werte = await _rechne(db, inv, _ctx(stunde=0))
    assert "sonstiges_verbrauch_monat_kwh" not in _keys(werte)
    assert "sonstiges_fenster_ab" not in _keys(werte)


async def test_p9_ohne_zaehlerwerte_kein_sensor(db):
    anlage = await _anlage(db)
    inv = await _geraet(db, anlage, "sonstiges", {"kategorie": "verbraucher"}, {})
    werte = await _rechne(db, inv, _ctx(stunde=0))
    assert "sonstiges_verbrauch_monat_kwh" not in _keys(werte)


# ── Eine Rechnung je Publish-Lauf ───────────────────────────────────────────

async def test_die_mengenneutrale_grundrechnung_entsteht_einmal_je_anlage(db, monkeypatch):
    """⭐ Der Kontext wird **einmal** gebildet und an jedes Gerät gereicht.

    ⚠ **Und die Zahl daneben ist die ehrliche Grenze dieser Zusage.** Der
    Bauplan verlangte „``kosten_profil`` genau einmal je Publish-Lauf". Das
    trägt für die **mengenneutrale** Grundrechnung (1 kWh je Slot) — sie ist
    für alle gleich. Es trägt **nicht** für ein Gerät mit bekannter Menge: in
    einer Stunde mit 3 kWh Überschuss ist eine 1-kWh-Warmwasserladung gratis,
    eine 9-kWh-Autoladung zu zwei Dritteln nicht. Ein gemeinsames Profil für
    beide wäre nicht sparsam, sondern falsch (`fenster_fuer_menge`).

    **Seit 10.12.2026 teilen sich die Geräte-Fenster den Überschuss** — ein Fenster, das nach einem anderen rechnet,
    braucht die Kostenreihe des **Rests**, nicht die des Kontexts. Gerechnet wird wie in den Aufrufern (eine
    `FensterVerteilung` je Anlage, aufgelöst nach allen Geräten). **Gemessen wird deshalb: 1 Grundrechnung + genau eine
    je Geräte-Fenster mit Menge + genau eine Kostenreihe des Rests je Fenster, das nach einem Abzug rechnet** — nicht
    eine je gelesenem Sensor, nicht eine je Dauer, und das Heizfenster nur einmal je Anlage, nicht je Wärmepumpe.
    (Bis 10.12.2026: «1 Grundrechnung + genau eine je Geräte-Fenster» — ohne Teilen rechnete jedes Fenster auf dem
    Kontext.)
    """
    from backend.core.berechnungen import fenster as layer
    from backend.services import ha_export_fenster

    heute = HEUTE
    monate = _letzte_monate(heute, 1)
    anlage = await _anlage(db)
    for _ in range(2):
        await _geraet(
            db, anlage, "waermepumpe", {"getrennte_strommessung": True},
            {monate[0]: {"stromverbrauch_kwh": 100.0, "strom_heizen_kwh": 70.0,
                         "strom_warmwasser_kwh": 30.0}},
        )

    profil_aufrufe: list[str] = []
    echt_profil = layer.kosten_profil
    echt_kontext = ha_export_fenster.baue_fenster_kontext

    def _zaehlend(*a, **k):
        profil_aufrufe.append("x")
        return echt_profil(*a, **k)

    kontext_aufrufe: list[str] = []

    def _kontext_zaehlend(*a, **k):
        kontext_aufrufe.append("x")
        return echt_kontext(*a, **k)

    monkeypatch.setattr(layer, "kosten_profil", _zaehlend)
    monkeypatch.setattr(ha_export_fenster, "kosten_profil", _zaehlend, raising=False)

    from backend.api.routes.ha_export import anlage_sensoren, anlage_sensorwerte

    monkeypatch.setattr(anlage_sensoren, "baue_fenster_kontext", _kontext_zaehlend)

    async def _p(db_, anlage_, *, skip_jitter=False):
        return _prognose()

    async def _q(db_, anlage_):
        return _preis()

    monkeypatch.setattr(anlage_sensorwerte, "berechne_prognose_export", _p)
    monkeypatch.setattr(anlage_sensorwerte, "berechne_preis_export", _q)

    from backend.api.routes.ha_export import calculate_anlage_sensors, calculate_investition_sensors
    from backend.models.investition import Investition
    from sqlalchemy import select

    kontext: dict = {}
    # Gestellte Uhr wie überall in dieser Datei: mit der echten Uhr fiel der Mengen-Monat (August) am 1.12.2026
    # aus dem Drei-Monats-Fenster der Geräte, und die Probe zählte nur noch die Grundrechnung.
    await calculate_anlage_sensors(
        db, anlage, skip_jitter=True, kontext_out=kontext,
        jetzt=datetime.combine(HEUTE, datetime.min.time()),
    )
    geraete = list((await db.execute(
        select(Investition).where(Investition.anlage_id == anlage.id).order_by(Investition.id)
    )).scalars().all())
    verteilung = ha_export_fenster.FensterVerteilung(kontext.get("fenster"))
    for inv in geraete:
        await calculate_investition_sensors(
            db, inv, None, None, None, fenster_ctx=kontext.get("fenster"), verteilung=verteilung,
        )
    verteilung.aufloesen()

    assert len(kontext_aufrufe) == 1, (
        f"der Fenster-Kontext wurde {len(kontext_aufrufe)}× gebaut — er gehört "
        f"einmal je Anlage gebaut und dann gereicht"
    )
    # Je Wärmepumpe ein Warmwasser-Fenster mit Menge (2); auf dem Rest rechnen das Heizfenster (nach dem ersten
    # Warmwasser) und das zweite Warmwasser (nach dem Heizfenster) — 2. Das Heizfenster der zweiten Wärmepumpe ist
    # dasselbe und rechnet nicht noch einmal.
    fenster_mit_menge, nach_einem_abzug = len(geraete), 2
    assert len(profil_aufrufe) == 1 + fenster_mit_menge + nach_einem_abzug, (
        f"{len(profil_aufrufe)} Kostenprofile bei {len(geraete)} Geräten — erwartet ist die eine mengenneutrale "
        f"Grundrechnung, genau eine je Geräte-Fenster mit Menge und genau eine Kostenreihe des Rests je Fenster, "
        f"das nach einem Abzug rechnet"
    )


# ── Die Geräte-Fenster teilen den Überschuss (10.12.2026) ───────────────────
#
# Regel: was ein Geräte-Fenster vom erwarteten Überschuss verplant, steht dem nächsten nicht mehr zur Verfügung;
# gerechnet wird in fester Reihenfolge — Wärmepumpen nach `id` (Warmwasser, Heizen, Kühlen), dann sonstige Verbraucher
# nach `id`. Lage aus `_prognose`: Überschuss 0,5 · 1,5 · 3,5 · 4,5 · 4,5 · 3,5 · 2,5 · 0,5 kWh in Slot 8 … 15,
# Preis 25 ct (außer den Tälern), Slot `s` beginnt `(s−1):00`.

async def _gemeinsam(db, geraete, ctx, modus_map=None):
    """Wie die Aufrufer: eine Verteilung je Anlage, alle Geräte rechnen, dann auflösen. {inv.id: Sensorwerte}."""
    from backend.api.routes.ha_export import calculate_investition_sensors
    from backend.services.ha_export_fenster import FensterVerteilung

    v = FensterVerteilung(ctx)
    werte = {}
    for inv in geraete:
        werte[inv.id] = await calculate_investition_sensors(db, inv, None, None, modus_map, fenster_ctx=ctx,
                                                            verteilung=v)
    v.aufloesen()
    return werte


def _monate_je_tag(je_tag: float, feld: str, extra: dict | None = None) -> dict:
    """Die drei abgeschlossenen Monate vor `HEUTE` mit genau ``je_tag`` kWh je Tag in ``feld``."""
    import calendar

    return {(j, m): {feld: je_tag * calendar.monthrange(j, m)[1], **(extra or {})} for j, m in _letzte_monate(HEUTE, 3)}


async def _wp_und_verbraucher(db):
    """Verbraucher (zuerst angelegt, kleinere id) 7 kWh/Tag ⇒ 3,5 kWh je Slot; Wärmepumpe mit Warmwasser-Zähler
    3 kWh/Tag ⇒ 1,5 kWh je Slot. Ohne Heizprofil (``verbrauch_wp_stundenprofil_kwh=None``), damit nur zwei Fenster
    teilen."""
    anlage = await _anlage(db)
    v = await _geraet(db, anlage, "sonstiges", {"kategorie": "verbraucher"},
                      _monate_je_tag(7.0, "verbrauch_sonstig_kwh", {"bezug_pv_kwh": 0.0, "bezug_netz_kwh": 0.0}))
    wp = await _geraet(db, anlage, "waermepumpe", {"getrennte_strommessung": True},
                       _monate_je_tag(3.0, "strom_warmwasser_kwh", {"stromverbrauch_kwh": 300.0}))
    return anlage, v, wp


def _ab(werte, key):
    sv = _sv(werte, key)
    return None if sv is None else sv.value[11:16]


async def test_die_fenster_teilen_den_ueberschuss_in_fester_reihenfolge(db):
    """Handrechnung um 06:00 (ab Slot 7): das Warmwasser (1,5 kWh je Slot, die Wärmepumpe rechnet zuerst) liegt
    kostenlos in Slot 9/10 = 08:00 und nimmt dort 1,5 + 1,5 ⇒ Rest 0 und 2,0. Der Verbraucher (3,5 je Slot) findet
    10:00 (Slot 11/12, 4,5 + 4,5) — allein läge er um 09:00 (Slot 10/11, 3,5 + 4,5).

    Im selben Test, auf derselben Welt: die Zeilenfolge der Abfrage ändert nichts (Verbraucher zuerst oder Wärmepumpe
    zuerst) · ein Fenster allein ist bitgleich zur Rechnung auf dem vollen Überschuss · der Kontext bleibt unverändert ·
    keine Platzhalter bleiben in der Antwort · ein zweiter Lauf um 09:30 (ab Slot 10): das Warmwasser plant «ab jetzt»
    neu (Slot 10/11 ⇒ Rest 2,0 und 3,0), der nachrangige Verbraucher rückt auf 11:00 (Slot 12/13), allein bliebe er
    um 09:00."""
    from backend.services.ha_export_fenster import fenster_fuer_menge
    from backend.services.ha_sensors_export import SensorValue

    _anl, v, wp = await _wp_und_verbraucher(db)
    ctx = _ctx(stunde=6, verbrauch_wp_stundenprofil_kwh=None)
    ueberschuss_vorher = list(ctx.ueberschuss_kwh)

    zuerst_v = await _gemeinsam(db, [v, wp], ctx)
    zuerst_wp = await _gemeinsam(db, [wp, v], ctx)
    assert _ab(zuerst_v[wp.id], "wp_warmwasser_fenster_ab") == "08:00"
    assert _ab(zuerst_v[v.id], "sonstiges_fenster_ab") == "10:00"
    for inv in (v, wp):
        assert [(s.definition.key, s.value, s.zusatz_attribute) for s in zuerst_v[inv.id]] == \
            [(s.definition.key, s.value, s.zusatz_attribute) for s in zuerst_wp[inv.id]], inv.typ
        assert all(isinstance(s, SensorValue) for s in zuerst_v[inv.id]), "kein Platzhalter bleibt stehen"
    assert ctx.ueberschuss_kwh == ueberschuss_vorher, "der Kontext bleibt unverändert"

    # Gegenprobe und R7: allein (eigene Verteilung) — bitgleich zur Rechnung auf dem vollen Überschuss.
    allein = await _rechne(db, v, ctx)
    f = fenster_fuer_menge(ctx, 7.0, dauer_h=2)
    assert _ab(allein, "sonstiges_fenster_ab") == "09:00" == ctx.slot_iso(f.ab)[11:16]
    assert _sv(allein, "sonstiges_fenster_ab").zusatz_attribute["kosten_cent_kwh"] == round(f.kosten_cent_kwh, 2)

    # Zwei Läufe desselben Tages: um 09:30 plant das vorrangige Warmwasser neu, der Verbraucher wird später.
    ctx_930 = _ctx(stunde=9, verbrauch_wp_stundenprofil_kwh=None)
    spaeter = await _gemeinsam(db, [v, wp], ctx_930)
    assert _ab(spaeter[wp.id], "wp_warmwasser_fenster_ab") == "09:00"
    assert _ab(spaeter[v.id], "sonstiges_fenster_ab") == "11:00"
    assert _ab(await _rechne(db, v, ctx_930), "sonstiges_fenster_ab") == "09:00"


async def test_ein_heizfenster_je_anlage(db, monkeypatch):
    """Zwei Wärmepumpen ohne Warmwasser- oder Kühlmenge, die gemeinsame Heizreihe aus `_prognose`: das Heizfenster
    entsteht EINMAL je Anlage (bei der ersten Wärmepumpe) und steht an beiden Geräten gleich; es ist bitgleich zur
    Rechnung auf dem vollen Überschuss (ein Fenster). Gegenprobe im selben Test: jedes Gerät allein rechnet es je
    einmal."""
    from backend.api.routes.ha_export import geraete_fenster
    from backend.core.berechnungen.fenster import verteile_auf_guenstigste

    anlage = await _anlage(db)
    wp1 = await _geraet(db, anlage, "waermepumpe", {}, {})
    wp2 = await _geraet(db, anlage, "waermepumpe", {}, {})
    ctx = _ctx(stunde=0)
    gerufen: list = []

    def _spion(*a):
        gerufen.append(a)
        return verteile_auf_guenstigste(*a)
    monkeypatch.setattr(geraete_fenster, "verteile_auf_guenstigste", _spion)

    werte = await _gemeinsam(db, [wp1, wp2], ctx)
    h1, h2 = _sv(werte[wp1.id], "wp_heizfenster_stunden"), _sv(werte[wp2.id], "wp_heizfenster_stunden")
    assert len(gerufen) == 1
    assert (h1.value, h1.zusatz_attribute, h1.berechnung) == (h2.value, h2.zusatz_attribute, h2.berechnung)
    heizstunden = [i for i, x in enumerate(ctx.wp_stundenprofil_kwh) if x > 0 and i >= ctx.jetzt_slot]
    alt = verteile_auf_guenstigste(ctx.kosten_fuer("waermepumpe"), ctx.wp_stundenprofil_kwh, heizstunden)
    assert h1.zusatz_attribute["guenstige_heizstunden"] == [f"{(h - 1) % 24:02d}:00" for h in alt.stunden]
    assert h1.zusatz_attribute["ersparnis_cent_vs_profil"] == round(alt.ersparnis_cent)

    gerufen.clear()
    await _rechne(db, wp1, ctx)
    await _rechne(db, wp2, ctx)
    assert len(gerufen) == 2


async def test_ein_nicht_aktives_geraet_bekommt_kein_fenster_und_nimmt_nichts(db):
    """Die Wärmepumpe aus `_wp_und_verbraucher`, einmal am Vortag stillgelegt, einmal ausgeschaltet (`aktiv` aus): kein
    Fenster-Sensor; ihr Warmwasserbetrieb und ihre Investitions-Angaben bleiben. Der Verbraucher liegt wie allein um
    09:00. Gegenprobe im selben Test: wieder aktiv nimmt das Warmwasser 08:00 und der Verbraucher rückt auf 10:00."""
    _anl, v, wp = await _wp_und_verbraucher(db)
    ctx = _ctx(stunde=6, verbrauch_wp_stundenprofil_kwh=None)
    fenster_keys = {"wp_warmwasser_fenster_ab", "wp_heizfenster_stunden", "wp_kuehlfenster_ab"}

    for feld, wert in (("stilllegungsdatum", HEUTE - timedelta(days=1)), ("aktiv", False)):
        setattr(wp, feld, wert)
        await db.commit()
        werte = await _gemeinsam(db, [v, wp], ctx, modus_map={wp.id: "warmwasser"})
        assert not (_keys(werte[wp.id]) & fenster_keys), feld
        assert {"wp_warmwasserbetrieb", "investition_gesamt_euro"} <= _keys(werte[wp.id]), feld
        assert _ab(werte[v.id], "sonstiges_fenster_ab") == "09:00", feld
        setattr(wp, feld, None if feld == "stilllegungsdatum" else True)
        await db.commit()

    werte = await _gemeinsam(db, [v, wp], ctx, modus_map={wp.id: "warmwasser"})
    assert _ab(werte[wp.id], "wp_warmwasser_fenster_ab") == "08:00"
    assert _ab(werte[v.id], "sonstiges_fenster_ab") == "10:00"


async def test_rest_und_mqtt_verteilen_gleich_und_die_abwahl_wirkt_nicht(db, monkeypatch):
    """Beide Aufrufer — REST `get_all_sensors` und MQTT `publish_anlage_sensors` — geben an einer Anlage mit
    Wärmepumpe (Warmwasser, Heizen, Kühlen), Klimagerät (Kühlen) und Verbraucher dieselben Fenster, Wert und Attribut
    für Attribut; die Uhr ist auf 06:00 gestellt. Im selben Test: die Verteilung hat gegriffen (der Verbraucher liegt
    später als allein), und die Abwahl des Warmwasser-Fensters im MQTT-Export ändert die übrigen Fenster nicht."""
    from backend.api.routes.ha_export import anlage_sensoren, anlage_sensorwerte
    from backend.api.routes.ha_export.sensoren import get_all_sensors
    from backend.services import ha_export_fenster, ha_mqtt_sync

    anlage = await _anlage(db)
    kuehl = _monate_je_tag(2.0, "betriebsart_strom_kuehlen_kwh", {"stromverbrauch_kwh": 200.0, "modus_abdeckung_h": 700.0})
    wp = await _geraet(db, anlage, "waermepumpe", {"getrennte_strommessung": True},
                       {m: {**z, "strom_warmwasser_kwh": 93.0} for m, z in kuehl.items()})
    klima = await _geraet(db, anlage, "waermepumpe", {}, kuehl)
    v = await _geraet(db, anlage, "sonstiges", {"kategorie": "verbraucher"},
                      _monate_je_tag(7.0, "verbrauch_sonstig_kwh", {"bezug_pv_kwh": 0.0, "bezug_netz_kwh": 0.0}))
    mapping = _mapping_mit_kuehlzaehler(wp.id)
    mapping["investitionen"].update(_mapping_mit_kuehlzaehler(klima.id)["investitionen"])
    anlage.sensor_mapping = mapping
    await db.commit()

    async def _p(db_, anlage_, *, skip_jitter=False):
        return _prognose()

    async def _q(db_, anlage_):
        return _preis()
    monkeypatch.setattr(anlage_sensorwerte, "berechne_prognose_export", _p)
    monkeypatch.setattr(anlage_sensorwerte, "berechne_preis_export", _q)
    echt = ha_export_fenster.baue_fenster_kontext
    sechs = datetime.combine(HEUTE, datetime.min.time()).replace(hour=6)
    monkeypatch.setattr(anlage_sensoren, "baue_fenster_kontext",
                        lambda p, q, b=None, *, jetzt: echt(p, q, b, jetzt=sechs))

    fenster = ("wp_warmwasser_fenster_ab", "wp_heizfenster_stunden", "wp_kuehlfenster_ab", "sonstiges_fenster_ab")
    rest = {(i.investition_id, s.key): (s.value, s.attribute)
            for i in (await get_all_sensors(db=db)).investitionen for s in i.sensors if s.key in fenster}

    class _Klient:
        is_available = True

        def __init__(self):
            self.werte: dict = {}

        async def publish_all_sensors(self, svs, anlage_id, anlage_name, investition_id=None, investition_name=None):
            for sv in svs:
                if sv.definition.key in fenster:
                    self.werte[(investition_id, sv.definition.key)] = (sv.value, dict(sv.zusatz_attribute))
            return {"total": len(svs), "success": len(svs), "failed": 0, "errors": []}

        async def publish_sensor_value(self, *a, **k):
            return True

    async def _broker(_db):
        return None
    monkeypatch.setattr(ha_mqtt_sync, "resolve_broker_config", _broker)

    async def _mqtt(abgewaehlt):
        async def _abwahl(_db):
            return set(abgewaehlt)
        klient = _Klient()
        monkeypatch.setattr(ha_mqtt_sync, "MQTTClient", lambda *a, **k: klient)
        monkeypatch.setattr(ha_mqtt_sync, "abgewaehlte_sensoren", _abwahl)
        await ha_mqtt_sync.publish_anlage_sensors(db, anlage, skip_jitter=True)
        return klient.werte

    mqtt = await _mqtt(())
    assert len(rest) == 6 and rest == mqtt, (sorted(rest), sorted(mqtt))
    allein = await _rechne(db, v, _ctx(stunde=6))
    assert rest[(v.id, "sonstiges_fenster_ab")][0] > _sv(allein, "sonstiges_fenster_ab").value

    abgewaehlt = await _mqtt(("wp_warmwasser_fenster_ab",))
    assert abgewaehlt == {k: w for k, w in mqtt.items() if k[1] != "wp_warmwasser_fenster_ab"}

    # «App: Prognose-Seiten» C3 (K3-9): die Route «Heute steuern» zeigt dieselben sechs Fenster (Wert und Attribut), Kosten
    # und Ersparnis aus den Attributen, und je Fenster, ob es an Home Assistant geht (Export an, Warmwasser abgewählt).
    # Gegenprobe: das Fenster des Verbrauchers allein gerechnet (eigene Rechnung ohne Verteilung) läge woanders.
    from backend.api.routes.aussicht_heute import get_heute_steuern
    from backend.core.berechnungen.heute_steuern import nichts_zu_verschieben
    from backend.services import mqtt_broker_settings as mbs

    async def _an(_db):
        return True

    async def _ab(_db):
        return {"wp_warmwasser_fenster_ab"}
    monkeypatch.setattr(mbs, "export_aktiviert", _an)
    monkeypatch.setattr(mbs, "abgewaehlte_sensoren", _ab)
    steuern = await get_heute_steuern(anlage_id=anlage.id, db=db)
    route = {(g.investition_id, f.wert.sensor.key): f for g in steuern.fenster for f in g.fenster}
    assert {k: (f.wert.sensor.value, f.wert.sensor.attribute) for k, f in route.items()} == rest
    assert {k[1]: f.wert.an_home_assistant for k, f in route.items()} == {
        k: k != "wp_warmwasser_fenster_ab" for k in fenster}
    for (_i, key), f in route.items():
        attr = {"wp_heizfenster_stunden": "ersparnis_cent_vs_profil", "wp_kuehlfenster_ab": None}.get(
            key, "ersparnis_cent_vs_jetzt")
        assert (f.ersparnis_attribut, f.ersparnis_cent, f.kosten_cent) == (
            attr, f.wert.sensor.attribute.get(attr) if attr else None, f.wert.sensor.attribute.get("kosten_cent"))
        assert f.wert.modell == "A"
    assert route[(v.id, "sonstiges_fenster_ab")].wert.sensor.value != _sv(allein, "sonstiges_fenster_ab").value
    erwartet = next(w for w in steuern.ueberschuss if w.sensor.key == "eedc_ueberschuss_prognose_heute_kwh")
    assert steuern.nichts_zu_verschieben == nichts_zu_verschieben(
        [f.ersparnis_cent for f in route.values()], erwartet.sensor.value) and steuern.export_aktiviert is True


async def test_ein_fenster_wandert_nach_morgen_nimmt_vom_ueberschuss_von_morgen_rest_gleich_mqtt(db, monkeypatch):
    """Der Überschuss für morgen (10.12.2026): um 14:00 mit Börse und beiden Reihen für morgen (dieselbe PV-Glocke,
    0,5 kWh Verbrauch je Stunde, Datum = morgen) liegt der Überschuss von morgen in Slot 32 … 39 (0,5 · 1,5 · 3,5 · 4,5 ·
    4,5 · 3,5 · 2,5 · 0,5 kWh). Zwei Verbraucher mit je 7 kWh/Tag (3,5 kWh je Slot): der erste wandert nach morgen
    09:00 (Slot 34/35, kostenlos) und nimmt dort 3,5 + 3,5 ⇒ Rest 0 und 1,0; der zweite rechnet mit dem Rest und liegt
    morgen 11:00 (Slot 36/37, 4,5 + 3,5, kostenlos) — allein läge er wie der erste um 09:00. Je Slot nimmt die
    Verteilung nie mehr, als da ist.

    Im selben Test, auf derselben Welt: beide Aufrufer — REST `get_all_sensors` und MQTT `publish_anlage_sensors` — geben
    für die nach morgen gewanderten Fenster dieselben Zahlen, Wert und Attribut für Attribut. Gegenprobe: ist
    ``verbrauch_morgen_datum`` nicht der Tag nach heute, bleibt der Überschuss von morgen 0, und der erste Verbraucher
    bleibt heute (14:00, Slot 15/16 mit dem halben Überschuss von Slot 15)."""
    from backend.api.routes.ha_export import anlage_sensoren, anlage_sensorwerte, calculate_investition_sensors
    from backend.api.routes.ha_export.sensoren import get_all_sensors
    from backend.services import ha_export_fenster, ha_mqtt_sync
    from backend.services.ha_export_fenster import FensterVerteilung

    morgen = HEUTE + timedelta(days=1)
    reihen_morgen = {"stundenprofil_day_plus_1": _prognose()["stundenprofil_heute"],
                     "verbrauch_morgen_stundenprofil_kwh": [0.5] * 24,
                     "verbrauch_morgen_stunden_label": list(range(24)), "verbrauch_morgen_datum": morgen.isoformat()}
    preis = _preis(rang_profil_morgen=[{"stunde": h, "rang": 99, "preis_cent": 25.0, "unter_schwelle": False}
                                       for h in range(24)], morgen_verfuegbar=True)
    vierzehn = datetime.combine(HEUTE, datetime.min.time()).replace(hour=14)

    def _kontext(**prognose):
        return baue_fenster_kontext(_prognose(**prognose), preis, jetzt=vierzehn)

    anlage = await _anlage(db)
    je_tag = {"bezug_pv_kwh": 0.0, "bezug_netz_kwh": 0.0}
    v1 = await _geraet(db, anlage, "sonstiges", {"kategorie": "verbraucher"},
                       _monate_je_tag(7.0, "verbrauch_sonstig_kwh", je_tag))
    v2 = await _geraet(db, anlage, "sonstiges", {"kategorie": "verbraucher"},
                       _monate_je_tag(7.0, "verbrauch_sonstig_kwh", je_tag))

    ctx = _kontext(**reihen_morgen)
    assert ctx.ueberschuss_kwh[32:40] == pytest.approx([0.5, 1.5, 3.5, 4.5, 4.5, 3.5, 2.5, 0.5])
    verteilung = FensterVerteilung(ctx)
    werte = {}
    for inv in (v1, v2):
        werte[inv.id] = await calculate_investition_sensors(db, inv, None, None, None, fenster_ctx=ctx,
                                                            verteilung=verteilung)
    verteilung.aufloesen()
    f1, f2 = _sv(werte[v1.id], "sonstiges_fenster_ab"), _sv(werte[v2.id], "sonstiges_fenster_ab")
    assert f1.value[:16] == f"{morgen.isoformat()}T09:00" and f1.zusatz_attribute["kosten_cent_kwh"] == 0.0
    assert f2.value[:16] == f"{morgen.isoformat()}T11:00" and f2.zusatz_attribute["kosten_cent_kwh"] == 0.0
    assert verteilung.rest[34:38] == pytest.approx([0.0, 1.0, 1.0, 0.0])
    assert all(0.0 <= r <= u + 1e-9 for r, u in zip(verteilung.rest, ctx.ueberschuss_kwh)), "nie mehr, als da ist"
    allein = _sv(await _rechne(db, v2, ctx), "sonstiges_fenster_ab")
    assert allein.value == f1.value and f2.value != allein.value

    # Gegenprobe: falsches Datum der Morgen-Reihe ⇒ kein Überschuss morgen ⇒ das Fenster bleibt heute.
    ctx_falsch = _kontext(**{**reihen_morgen, "verbrauch_morgen_datum": HEUTE.isoformat()})
    assert ctx_falsch.ueberschuss_kwh[25:] == [0.0] * 23
    heute_14 = _sv(await _rechne(db, v1, ctx_falsch), "sonstiges_fenster_ab")
    assert heute_14.value[:16] == f"{HEUTE.isoformat()}T14:00"

    # REST = MQTT für die nach morgen gewanderten Fenster.
    async def _p(db_, anlage_, *, skip_jitter=False):
        return _prognose(**reihen_morgen)

    async def _q(db_, anlage_):
        return preis
    monkeypatch.setattr(anlage_sensorwerte, "berechne_prognose_export", _p)
    monkeypatch.setattr(anlage_sensorwerte, "berechne_preis_export", _q)
    echt = ha_export_fenster.baue_fenster_kontext
    monkeypatch.setattr(anlage_sensoren, "baue_fenster_kontext",
                        lambda p, q, b=None, *, jetzt: echt(p, q, b, jetzt=vierzehn))
    rest = {(i.investition_id, s.key): (s.value, s.attribute)
            for i in (await get_all_sensors(db=db)).investitionen for s in i.sensors if s.key == "sonstiges_fenster_ab"}

    class _Klient:
        is_available = True

        def __init__(self):
            self.werte: dict = {}

        async def publish_all_sensors(self, svs, anlage_id, anlage_name, investition_id=None, investition_name=None):
            for sv in svs:
                if sv.definition.key == "sonstiges_fenster_ab":
                    self.werte[(investition_id, sv.definition.key)] = (sv.value, dict(sv.zusatz_attribute))
            return {"total": len(svs), "success": len(svs), "failed": 0, "errors": []}

        async def publish_sensor_value(self, *a, **k):
            return True

    async def _broker(_db):
        return None

    async def _keine_abwahl(_db):
        return set()
    klient = _Klient()
    monkeypatch.setattr(ha_mqtt_sync, "resolve_broker_config", _broker)
    monkeypatch.setattr(ha_mqtt_sync, "MQTTClient", lambda *a, **k: klient)
    monkeypatch.setattr(ha_mqtt_sync, "abgewaehlte_sensoren", _keine_abwahl)
    await ha_mqtt_sync.publish_anlage_sensors(db, anlage, skip_jitter=True)
    assert rest == klient.werte, (rest, klient.werte)
    assert rest[(v1.id, "sonstiges_fenster_ab")] == (f1.value, f1.zusatz_attribute)
    assert rest[(v2.id, "sonstiges_fenster_ab")] == (f2.value, f2.zusatz_attribute)


def _kontext_ohne_preis(ueberschuss: list[float]):
    """Ein Kontext ohne Preis (nur Überschuss): Verbrauch 0, PV = der gewünschte Überschuss je Slot."""
    return baue_fenster_kontext(
        _prognose(stundenprofil_heute=ueberschuss, verbrauch_stundenprofil_kwh=[0.0] * 24), None,
        jetzt=datetime.combine(HEUTE, datetime.min.time()),
    )


def test_die_schwelle_des_rests_macht_keine_kostenlose_stunde_aus_gleitkomma(monkeypatch):
    """Reihe aus der Regel (Gernot 10.12.2026 zur Schwelle: «OK»): Slot 12 trägt 3,5 kWh, drei Ein-Stunden-Fenster
    nehmen 1,3 · 0,7 · 1,5. Danach ist dort nichts mehr — ohne Preis kostet die Stunde «kein Wert», und ein viertes
    Fenster findet sie nicht. Gegenprobe im selben Test: ohne Schwelle bleiben 2,2e-16 kWh, die Stunde gälte als
    kostenlos, und ein viertes Fenster läge dort."""
    from backend.core.berechnungen import fenster as layer
    from backend.core.berechnungen.fenster import Fenster
    from backend.services.ha_export_fenster import FensterVerteilung, fenster_fuer_menge

    def _nach_drei_fenstern():
        v = FensterVerteilung(_kontext_ohne_preis([0.0] * 12 + [3.5] + [0.0] * 11))
        for menge in (1.3, 0.7, 1.5):
            v.nach_fenster(Fenster(ab=12, bis=13, kosten_cent_kwh=0.0), menge, 1)
        return v

    v = _nach_drei_fenstern()
    assert v.rest[12] == 0.0
    assert v.kontext().kosten_fuer("allgemein")[12] is None
    assert fenster_fuer_menge(v.kontext(), 0.5, dauer_h=1) is None

    monkeypatch.setattr(layer, "REST_SCHWELLE_KWH", 0.0)
    ohne = _nach_drei_fenstern()
    assert 0 < ohne.rest[12] < 1e-15
    assert ohne.kontext().kosten_fuer("allgemein")[12] == 0.0
    assert fenster_fuer_menge(ohne.kontext(), 0.5, dauer_h=1).ab == 12


def test_erhaltung_an_eingaengen_mit_drei_nachkommastellen(monkeypatch):
    """500 Zufallslagen (feste Saat): Überschuss je Slot mit drei Nachkommastellen, drei bis sechs Fenster mit Dauer
    (Menge mit drei Nachkommastellen, 1–3 Stunden) und ein Heizfenster mit Mehrmenge, alle über `FensterVerteilung`.
    Jede Entnahme ist ``min(Rest vorher; Bedarf)``; je Slot gilt Σ Entnahmen ≤ Überschuss + 1e-9 kWh. Gegenprobe im
    selben Test: wird der Rest nach jedem Abzug auf vier Stellen gerundet, nimmt der nächste Abzug mehr, als da ist —
    die Zusicherung wird rot."""
    import random

    from backend.core.berechnungen import fenster as layer
    from backend.core.berechnungen.fenster import Fenster, Verteilung
    from backend.services.ha_export_fenster import FensterVerteilung

    def _groesste_ueberschreitung(saat: int) -> float:
        zufall = random.Random(saat)
        ueberschuss = [round(zufall.uniform(0, 3), 3) if 6 <= h <= 18 else 0.0 for h in range(24)]
        v = FensterVerteilung(_kontext_ohne_preis(ueberschuss))
        ueberschuss = list(v.rest)
        entnahme = [0.0] * len(ueberschuss)
        for _ in range(zufall.randint(3, 6)):
            dauer, ab = zufall.randint(1, 3), zufall.randint(5, 18)
            menge = round(zufall.uniform(0.1, 6), 3)
            vorher = list(v.rest)
            v.nach_fenster(Fenster(ab=ab, bis=ab + dauer, kosten_cent_kwh=0.0), menge, dauer)
            for h in range(ab, min(ab + dauer, len(vorher))):
                entnahme[h] += min(vorher[h], menge / dauer)
        stunden = tuple(sorted(zufall.sample(range(6, 19), 4)))
        profil = [round(zufall.uniform(0, 1), 3) for _ in range(len(ueberschuss))]
        heiz = Verteilung(stunden=stunden, kosten_alt_cent=0.0, kosten_neu_cent=0.0, ersparnis_cent=0.0,
                          mengen=tuple(round(zufall.uniform(0, 2.5), 3) for _ in stunden))
        vorher = list(v.rest)
        v.heizfenster(lambda: heiz, profil)
        for h, m in zip(heiz.stunden, heiz.mengen):
            entnahme[h] += min(vorher[h], max(0.0, m - profil[h]))
        assert min(v.rest) >= 0.0
        return max(e - u for e, u in zip(entnahme, ueberschuss))

    assert max(_groesste_ueberschreitung(s) for s in range(500)) <= 1e-9

    def _gerundet(rest_kwh, h, abzug):
        if abzug > 0:
            rest_kwh[h] = round(rest_kwh[h] - abzug, 4)
    monkeypatch.setattr(layer, "_abziehen", _gerundet)
    assert max(_groesste_ueberschreitung(s) for s in range(500)) > 1e-9
