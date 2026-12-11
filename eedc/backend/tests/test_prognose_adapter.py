"""
Tests für den zentralen Prognosequellen-Adapter-Layer (services/prognose_adapter).

Spiegelt den Symmetrie-Anker aus ``test_slot_konvention_quellen.py`` auf die
Profil-*Assemblierung*: ein und dasselbe physische Intervall ``[05:00, 06:00)``
muss bei OpenMeteo/GTI, Solcast und IST in **denselben Slot 6** fallen — jetzt
über die Normalizer, die der Vergleich-Tab konsumiert (Stufe 2/3 des Konzepts).

Plus: OpenMeteo-Formel-Golden (Temperatur-Korrektur), Solcast-Null-Füllung +
p10/p90-Band, IST-None-Toleranz (#135) und das ``unvollstaendig``-Flag.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from backend.services.prognose_adapter import (
    ist_profil,
    noxcast_stundenprofil_aus_hourly,
    openmeteo_gti_profil,
    sfml_profil,
    sfml_profil_heute,
    sfml_stundenprofil_aus_hours,
    sfml_stundenprofile_aus_forecast,
    solcast_profil,
)
from backend.services.solcast_service import SolcastForecast

DATUM = date(2026, 6, 4)


@dataclass
class _IstRow:
    """Minimaler Stand-in für eine TagesEnergieProfil-Stundenzeile."""

    stunde: int
    pv_kw: float | None


def _solcast(hourly_kw, p10=None, p90=None, daily=42.0) -> SolcastForecast:
    return SolcastForecast(
        daily_kwh=daily,
        daily_p10_kwh=daily * 0.8,
        daily_p90_kwh=daily * 1.2,
        tomorrow_kwh=daily,
        tomorrow_p10_kwh=daily * 0.8,
        tomorrow_p90_kwh=daily * 1.2,
        hourly_kw=hourly_kw,
        hourly_p10_kw=p10 if p10 is not None else [v * 0.8 for v in hourly_kw],
        hourly_p90_kw=p90 if p90 is not None else [v * 1.2 for v in hourly_kw],
    )


# ─── OpenMeteo-GTI-Normalizer ───────────────────────────────────────────────


def test_openmeteo_gti_intervall_05_06_in_slot_6_kein_shift():
    gti = [0.0] * 24
    gti[6] = 500.0  # preceding-hour: Wert@6 = [05:00, 06:00)
    p = openmeteo_gti_profil(gti, [15.0] * 24, tag_idx=0, kwp=10.0, system_losses=0.14, datum=DATUM)
    assert p.slots_kw[6] > 0, "[05,06)-Energie nicht in Slot 6"
    assert all(v == 0 for i, v in enumerate(p.slots_kw) if i != 6), "Energie im falschen Slot (+1-Shift?, #297)"
    assert p.present_stunden == tuple(range(24))
    assert p.quelle == "openmeteo"


def test_openmeteo_temperatur_korrektur_golden():
    # gti=800, temp=30, kwp=10, losses=0.14:
    #   pv = 800*10*0.86/1000 = 6.88
    #   aufheizung = min(25, 800/40=20) = 20 → modul_temp = 50
    #   *(1 - (50-25)*0.004) = *(1-0.1) = *0.9 → 6.192 → round2 = 6.19
    gti = [0.0] * 24
    gti[8] = 800.0
    temps = [0.0] * 24
    temps[8] = 30.0
    p = openmeteo_gti_profil(gti, temps, tag_idx=0, kwp=10.0, system_losses=0.14)
    assert p.slots_kw[8] == 6.19


def test_openmeteo_tag_idx_waehlt_24er_fenster():
    gti = [0.0] * 72
    gti[24 + 6] = 500.0  # morgen, Slot 6
    p = openmeteo_gti_profil(gti, [15.0] * 72, tag_idx=1, kwp=10.0, system_losses=0.14)
    assert p.slots_kw[6] > 0
    assert all(v == 0 for i, v in enumerate(p.slots_kw) if i != 6)


def test_openmeteo_truncierte_gti_nur_vorhandene_slots():
    gti = [0.0] * 50  # übermorgen (idx 48,49) nur teilweise vorhanden
    p = openmeteo_gti_profil(gti, [15.0] * 50, tag_idx=2, kwp=10.0, system_losses=0.14)
    assert p.present_stunden == (0, 1)


# ─── Solcast-Normalizer ─────────────────────────────────────────────────────


def test_solcast_intervall_05_06_in_slot_6():
    hk = [0.0] * 24
    hk[6] = 3.0
    p = solcast_profil(_solcast(hk), datum=DATUM)
    assert p.slots_kw[6] == 3.0
    assert p.p10_kw[6] == 3.0 * 0.8
    assert p.p90_kw[6] == 3.0 * 1.2
    assert p.quelle == "solcast"
    assert p.tageswert_kwh == 42.0


def test_solcast_fehlende_slots_mit_null_gefuellt():
    p = solcast_profil(_solcast([1.0] * 10), datum=DATUM)  # nur 10 Stunden geliefert
    assert p.present_stunden == tuple(range(24))
    assert p.slots_kw[10] == 0
    assert p.slots_kw[23] == 0
    assert all(v is not None for v in p.slots_kw), "Solcast füllt mit 0, nicht None"


# ─── IST-Normalizer ─────────────────────────────────────────────────────────


def test_ist_intervall_05_06_in_slot_6():
    rows = [_IstRow(6, 2.5)]
    p = ist_profil(rows, datum=DATUM)
    assert p.slots_kw[6] == 2.5
    assert p.present_stunden == (6,)
    assert p.quelle == "ist"


def test_ist_none_toleranz_und_unvollstaendig_flag(monkeypatch=None):
    rows = [_IstRow(0, 1.0), _IstRow(1, 2.0), _IstRow(3, None), _IstRow(4, 4.0)]
    p = ist_profil(rows, datum=DATUM)
    assert p.slots_kw[3] is None, "Datenlücke muss None bleiben (#135)"
    assert p.present_stunden == (0, 1, 3, 4)
    assert p.tageswert_kwh == 7.0  # 1+2+4, None fließt nicht ein
    # ⭐ Zählerlücken wie HA (§2, 26.09.2026): eine fehlende Stunde allein macht
    # den Tag NICHT mehr unvollständig — ihre Energie steht in der nächsten
    # belegten Stunde, wie im HA-Dashboard. Bis dahin: True („Lücke in
    # abgelaufener Stunde 3 < jetzt 5"). Das Flag trägt jetzt nur noch das
    # Mitternachtsbündel und `verworfen.pv` — s. `test_zaehlerluecken_leser.py`.
    assert p.unvollstaendig is False


def test_ist_luecke_in_aktueller_stunde_nicht_geflaggt():
    # Stunde 5 = laufende Stunde → HA-Hourly-Row-Verzögerung, nicht als Loch werten.
    rows = [_IstRow(4, 4.0), _IstRow(5, None)]
    p = ist_profil(rows, datum=DATUM)
    assert p.unvollstaendig is False
    assert p.tageswert_kwh == 4.0


def test_ist_tageswert_roh_ungerundet():
    rows = [_IstRow(7, 1.234), _IstRow(8, 2.345)]
    p = ist_profil(rows, datum=DATUM)
    assert p.tageswert_kwh == 1.234 + 2.345  # roh, nicht gerundet


# ─── SFML-Normalizer (echtes Stundenprofil, #110 „A") ───────────────────────


def _evcc_bucket(tag: str, stunde: int, value_wh: float) -> dict:
    """Ein evcc-`forecast`-Eintrag: stündliches Bucket [HH:00, HH+1:00), Wh."""
    return {
        "start": f"{tag}T{stunde:02d}:00:00",
        "end": f"{tag}T{stunde + 1:02d}:00:00",
        "value": value_wh,
    }


def test_sfml_forecast_wh_zu_kwh_und_slot_alignment():
    # Bucket [05:00, 06:00) → Backward-Slot 6 (period_end 06:00), 5000 Wh = 5 kWh.
    fc = [_evcc_bucket("2026-06-04", 5, 5000)]
    profile = sfml_stundenprofile_aus_forecast(fc, DATUM)
    assert profile[0][6] == 5.0, "Wh→kWh oder Slot falsch ([05,06) gehört in Slot 6)"
    assert all(v == 0 for i, v in enumerate(profile[0]) if i != 6)


def test_sfml_forecast_mehrtages_trennung():
    fc = [
        _evcc_bucket("2026-06-04", 12, 8000),  # heute → Slot 13
        _evcc_bucket("2026-06-05", 12, 3000),  # morgen → Slot 13
        _evcc_bucket("2026-06-06", 11, 2000),  # übermorgen → Slot 12
    ]
    profile = sfml_stundenprofile_aus_forecast(fc, DATUM)
    assert profile[0][13] == 8.0
    assert profile[1][13] == 3.0
    assert profile[2][12] == 2.0
    # Tage sauber getrennt — kein Übersprechen
    assert profile[1][12] == 0 and profile[0][12] == 0


def test_sfml_forecast_ausserhalb_fensters_verworfen():
    fc = [_evcc_bucket("2026-06-10", 12, 9999)]  # > heute+3 → verworfen
    profile = sfml_stundenprofile_aus_forecast(fc, DATUM)
    assert all(v == 0 for tag in profile for v in tag)


def test_sfml_forecast_robust_gegen_muell():
    fc = [
        {"value": None, "end": "2026-06-04T06:00:00"},      # value None
        {"end": "2026-06-04T07:00:00"},                      # value fehlt
        "kein dict",                                          # Typmüll
        {"value": "x", "end": "2026-06-04T08:00:00"},       # value nicht numerisch
        {"value": 1000},                                      # weder start noch end
        _evcc_bucket("2026-06-04", 8, 4000),                # valide → Slot 9
    ]
    profile = sfml_stundenprofile_aus_forecast(fc, DATUM)
    assert profile[0][9] == 4.0
    assert sum(profile[0]) == 4.0


def test_sfml_forecast_start_fallback_ohne_end():
    # Kein `end` → `start` als Fallback (period_start 05:00 → Slot 6).
    fc = [{"start": "2026-06-04T05:00:00", "value": 5000}]
    profile = sfml_stundenprofile_aus_forecast(fc, DATUM)
    assert profile[0][6] == 5.0


def test_sfml_hours_fallback():
    # prognose_heute.hours {"HH:00": kWh} → Slot HH+1; 23:00 verworfen.
    slots = sfml_stundenprofil_aus_hours({"05:00": 2.0, "12:00": 8.0, "23:00": 0.5})
    assert slots[6] == 2.0
    assert slots[13] == 8.0
    assert sum(slots) == 10.0, "23:00 muss verworfen sein (Folgetag-Überlauf)"


def test_sfml_hours_fallback_robust():
    assert sfml_stundenprofil_aus_hours(None) == [0.0] * 24
    assert sfml_stundenprofil_aus_hours([]) == [0.0] * 24  # falscher Typ
    assert sum(sfml_stundenprofil_aus_hours({"x": "y", "06:00": None})) == 0.0


def test_sfml_profil_wrapper():
    slots = [0.0] * 24
    slots[6] = 5.0
    slots[13] = 8.0
    p = sfml_profil(slots, datum=DATUM)
    assert p.quelle == "sfml"
    assert p.slots_kw[6] == 5.0
    assert p.tageswert_kwh == 13.0
    assert p.present_stunden == tuple(range(24))


def test_sfml_intervall_05_06_in_slot_6_wie_andere_quellen():
    """SFMLs [05:00, 06:00) landet im selben Slot 6 wie OpenMeteo/Solcast/IST."""
    fc = [_evcc_bucket("2026-06-04", 5, 5000)]
    sfml = sfml_profil(sfml_stundenprofile_aus_forecast(fc, DATUM)[0], datum=DATUM)
    assert sfml.slots_kw[6] > 0
    assert all(v == 0 for i, v in enumerate(sfml.slots_kw) if i != 6)


# ─── Symmetrie über alle drei Quellen ───────────────────────────────────────


def test_symmetrie_alle_quellen_intervall_05_06_in_slot_6():
    """Dasselbe physische [05:00, 06:00) landet bei OpenMeteo, Solcast und IST in Slot 6."""
    # OpenMeteo
    gti = [0.0] * 24
    gti[6] = 500.0
    om = openmeteo_gti_profil(gti, [15.0] * 24, tag_idx=0, kwp=10.0, system_losses=0.14)
    # Solcast
    hk = [0.0] * 24
    hk[6] = 3.0
    sc = solcast_profil(_solcast(hk))
    # IST
    ist = ist_profil([_IstRow(6, 2.5)])

    assert om.slots_kw[6] > 0
    assert sc.slots_kw[6] > 0
    assert ist.slots_kw[6] == 2.5
    # und nirgends sonst Energie
    assert all(v == 0 for i, v in enumerate(om.slots_kw) if i != 6)
    assert all(v == 0 for i, v in enumerate(sc.slots_kw) if i != 6)
    assert all(v in (None, 0) for i, v in enumerate(ist.slots_kw) if i != 6)


# ─── Golden-Äquivalenz: alte Inline-Logik == neuer Adapter-Pfad ──────────────

_TEMP_COEFFICIENT = 0.004


def _alt_openmeteo_inline(gti_values, temps, kwp, losses):
    """Verbatim-Nachbau der vor der Migration in prognosen.py inlinen Schleife.

    Gibt pro Tag eine Liste ``(stunde, kw)`` zurück (Ausgabe-Reihenfolge wie die
    alten ``StundenProfilEintrag``-Listen).
    """
    tagesprofile = [[], [], []]
    for i in range(min(72, len(gti_values))):
        tag_idx = i // 24
        h = i % 24  # openmeteo_preceding_hour_slot = Identität
        gti = gti_values[i] or 0
        if gti > 0 and kwp > 0:
            pv_kw = gti * kwp * (1 - losses) / 1000
            temp = temps[i] if i < len(temps) and temps[i] is not None else None
            if temp is not None:
                aufheizung = min(25, gti / 40)
                modul_temp = temp + aufheizung
                if modul_temp > 25:
                    pv_kw *= (1 - (modul_temp - 25) * _TEMP_COEFFICIENT)
            pv_kw = max(0, pv_kw)
        else:
            pv_kw = 0
        if tag_idx < 3:
            tagesprofile[tag_idx].append((h, round(pv_kw, 2)))
    return tagesprofile


def _neu_openmeteo_via_adapter(gti_values, temps, kwp, losses):
    out = []
    for tag_idx in range(3):
        p = openmeteo_gti_profil(gti_values, temps, tag_idx, kwp=kwp, system_losses=losses)
        out.append([(h, p.slots_kw[h]) for h in p.present_stunden])
    return out


def test_golden_openmeteo_realistisches_3tage_profil():
    # Realistisches, leicht asymmetrisches 72h-Profil mit Temperatur über/unter 25°C.
    gti = [0.0] * 72
    temps = [0.0] * 72
    werte = [40, 130, 280, 440, 590, 690, 745, 760, 715, 600, 430, 250, 110, 25]
    for tag in range(3):
        for offset, (h, val) in enumerate(zip(range(6, 20), werte)):
            gti[tag * 24 + h] = float(val) * (1 + 0.1 * tag)
            temps[tag * 24 + h] = 18.0 + offset  # steigt über 25°C → Korrektur greift
    alt = _alt_openmeteo_inline(gti, temps, kwp=9.5, losses=0.14)
    neu = _neu_openmeteo_via_adapter(gti, temps, kwp=9.5, losses=0.14)
    assert neu == alt


def test_golden_ist_inline_aequivalenz():
    # Alte Inline-IST-Logik vs. ist_profil — inkl. None-Lücke + Summe.
    rows = [_IstRow(6, 1.111), _IstRow(7, None), _IstRow(8, 3.333), _IstRow(9, 2.0)]
    jetzt = 11

    # alt:
    alt_profil = []
    alt_sum = 0.0
    alt_unvoll = False
    for row in rows:
        if row.pv_kw is None:
            if row.stunde < jetzt:
                alt_unvoll = True
            alt_profil.append((row.stunde, None))
            continue
        alt_profil.append((row.stunde, round(row.pv_kw, 2)))
        alt_sum += row.pv_kw

    p = ist_profil(rows)
    neu_profil = [(h, p.slots_kw[h]) for h in p.present_stunden]
    assert neu_profil == alt_profil
    assert p.tageswert_kwh == alt_sum
    # Zählerlücken wie HA (§2): die Lücke in Stunde 7 setzte das alte Flag
    # (alt_unvoll is True); die neue Regel setzt es nur bei Mitternachtsbündel
    # oder verworfener PV. Profil und Summe bleiben bitgleich.
    assert alt_unvoll is True
    assert p.unvollstaendig is False


# ── C2 K2-3: NoxCast `hourly` und die eine SFML-Folge ───────────────────────


def _hourly(tag: date, versatz: str) -> dict:
    """Die Form aus ``noxcast-form-2026-12-09/form.json``: 24 Schlüssel am Stundenbeginn mit Zonenversatz, Wert = kWh der
    Stunde (int 0 oder float) — hier je Stunde ein eigener Wert, damit jede Verschiebung auffällt."""
    return {f"{tag.isoformat()}T{h:02d}:00:00{versatz}": (0 if h < 5 else round(0.1 * h, 1)) for h in range(24)}


def test_noxcast_hourly_backward_slots_zonenversatz_23_uhr_und_form():
    """Stundenbeginn ⇒ Backward-Slot = Stunde + 1: «08:00» liegt in Slot 9 (Gegenprobe: ohne die Umsetzung läge er in
    Slot 8, dort steht die Stunde 07:00). Sommer (+02:00) und Winter (+01:00) gleich; 23:00 fällt auf Slot 0 des Folgetags
    und wird verworfen; ein unlesbarer Schlüssel wird übersprungen; eine andere Schlüsselzahl als 24 ⇒ kein Profil."""
    for tag, versatz in ((DATUM, "+02:00"), (date(2026, 12, 9), "+01:00")):
        h = _hourly(tag, versatz)
        p = noxcast_stundenprofil_aus_hourly(h, tag)
        assert len(p) == 24
        assert p[9] == h[f"{tag.isoformat()}T08:00:00{versatz}"] == 0.8
        assert p[8] == 0.7 != 0.8, "Gegenprobe: ohne Umsetzung stünde 08:00 in Slot 8"
        assert p[0] == 0.0 and p[1] == 0 and abs(sum(p) - (sum(h.values()) - 2.3)) < 1e-9, "23:00 verworfen"
        assert p == [0.0] + [h[f"{tag.isoformat()}T{s:02d}:00:00{versatz}"] for s in range(23)]

    h = _hourly(DATUM, "+02:00")
    kaputt = dict(h)
    kaputt["kaputt"] = kaputt.pop(f"{DATUM.isoformat()}T12:00:00+02:00")
    kaputt[f"{DATUM.isoformat()}T13:00:00+02:00"] = "x"
    p = noxcast_stundenprofil_aus_hourly(kaputt, DATUM)
    assert (p[13], p[14], p[12]) == (0.0, 0.0, 1.1), "unlesbarer Schlüssel und Wert übersprungen, der Rest bleibt"

    assert noxcast_stundenprofil_aus_hourly({k: v for k, v in list(h.items())[:23]}, DATUM) is None
    assert noxcast_stundenprofil_aus_hourly({**h, "2026-06-05T00:00:00+02:00": 0}, DATUM) is None
    assert noxcast_stundenprofil_aus_hourly(h, date(2026, 6, 6)) is None, "kein Schlüssel am Tag ⇒ kein Profil"
    assert noxcast_stundenprofil_aus_hourly(None, DATUM) is None
    assert noxcast_stundenprofil_aus_hourly([], DATUM) is None


def test_noxcast_tagesprofile_je_tag_aus_seinem_sensor():
    """C3 K3-1: Tag ``i`` aus dem ``hourly`` der Rolle ``NOXCAST_TAGES_ROLLEN[i]`` («Prognose heute», «… morgen», «…
    übermorgen»), je mit seinem Datum; ein Tag ohne ``hourly`` bleibt ``None``; kein Tag ⇒ ``None``. Gegenprobe im
    selben Test: das ``hourly`` von «Prognose morgen» trägt keinen Schlüssel von heute — an Tag 0 gelegt, gäbe es kein
    Profil (der Tag gehört zur Rolle, nicht zur Position)."""
    from types import SimpleNamespace

    from backend.services.prognose_adapter import NOXCAST_TAGES_ROLLEN, noxcast_tagesprofile
    from backend.services.prognose_discovery import DiscoveredSensor, PrognoseDiscoveryResult

    morgen = date(2026, 6, 5)

    def sensor(rolle, hourly):
        return DiscoveredSensor(entity_id=f"sensor.{rolle}", rolle=rolle, attribute={"hourly": hourly, "schema_version": 1})

    disc = PrognoseDiscoveryResult(integration="noxcast", gefunden=True, sensoren={
        "heute_kwh": sensor("heute_kwh", _hourly(DATUM, "+02:00")),
        "morgen_kwh": sensor("morgen_kwh", _hourly(morgen, "+02:00")),
        "uebermorgen_kwh": DiscoveredSensor(entity_id="sensor.ue", rolle="uebermorgen_kwh"),
    })
    tage = noxcast_tagesprofile(disc, DATUM)
    assert NOXCAST_TAGES_ROLLEN == ("heute_kwh", "morgen_kwh", "uebermorgen_kwh")
    assert tage[0] == noxcast_stundenprofil_aus_hourly(_hourly(DATUM, "+02:00"), DATUM) and tage[0][9] == 0.8
    assert tage[1] == noxcast_stundenprofil_aus_hourly(_hourly(morgen, "+02:00"), morgen) and tage[1][9] == 0.8
    assert tage[2] is None
    assert noxcast_stundenprofil_aus_hourly(_hourly(morgen, "+02:00"), DATUM) is None     # Gegenprobe
    assert noxcast_tagesprofile(SimpleNamespace(sensoren={}), DATUM) is None
    ohne_heute = SimpleNamespace(sensoren={"morgen_kwh": disc.sensoren["morgen_kwh"]})
    assert noxcast_tagesprofile(ohne_heute, DATUM)[:2] == [None, tage[1]]


def test_sfml_profil_heute_forecast_vor_hours_tag_aus_dem_parameter():
    """Die eine Folge (Live-Sicht und Mitschrift): ``forecast`` Tag 0 vor ``hours``; leeres ``forecast`` ⇒ ``hours``; der Tag
    kommt aus dem Parameter (Gegenprobe: mit dem Folgetag als ``heute`` kommt Tag 1 der Reihe)."""
    morgen = date(2026, 6, 5)
    forecast = [
        {"start": "2026-06-04T07:00:00", "end": "2026-06-04T08:00:00", "value": 500},
        {"start": "2026-06-04T12:00:00", "end": "2026-06-04T13:00:00", "value": 2000},
        {"start": "2026-06-05T09:00:00", "end": "2026-06-05T10:00:00", "value": 900},
    ]
    hours = {"08:00": 0.4, "13:00": 1.2}
    tage = sfml_stundenprofile_aus_forecast(forecast, DATUM)

    profil, tp = sfml_profil_heute(forecast, hours, DATUM)
    assert profil == tage[0] and tp == tage and profil[8] == 0.5 and profil[13] == 2.0
    profil, tp = sfml_profil_heute([], hours, DATUM)
    assert profil == sfml_stundenprofil_aus_hours(hours) and tp is None and profil[9] == 0.4
    profil, tp = sfml_profil_heute(forecast, hours, morgen)
    assert profil == tage[1] and profil[10] == 0.9 and tp[0] == tage[1], "Gegenprobe: Folgetag als heute ⇒ Tag 1 der Reihe"
    profil, _ = sfml_profil_heute([{"end": "2026-06-07T10:00:00", "value": 9}], hours, DATUM)
    assert profil == sfml_stundenprofil_aus_hours(hours), "forecast ohne Wert am Tag ⇒ hours"
    assert sfml_profil_heute(None, None, DATUM) == (None, None)
    assert sfml_profil_heute(None, {"08:00": 0}, DATUM) == (None, None), "nur Nullen ⇒ kein Profil"

    # «App: Prognose-Seiten» C3 Sitzung 6 (Auftrag C4 O-10): die Vergleichs-Route nimmt die SFML-Spalte von heute aus
    # derselben Folge. ``forecast`` nur mit Werten für morgen ⇒ heute aus ``hours`` wie die Live-Sicht, morgen bleibt aus
    # ``forecast``. In jeder anderen Lage dieselben drei Reihen wie die alte Fassung (unten nachgebaut); Gegenprobe: die
    # alte Fassung ließ heute leer.
    from backend.api.routes.prognosen import _sfml_tagesprofile

    def _alt(fc, hrs, heute):
        if fc:
            return sfml_stundenprofile_aus_forecast(fc, heute)
        return [sfml_stundenprofil_aus_hours(hrs), [], []] if hrs else [[], [], []]

    nur_morgen = [forecast[2]]
    neu = _sfml_tagesprofile(nur_morgen, hours, DATUM)
    assert neu[0] == sfml_stundenprofil_aus_hours(hours) and neu[1][10] == 0.9 and neu[1:] == _alt(nur_morgen, hours, DATUM)[1:]
    assert not any(_alt(nur_morgen, hours, DATUM)[0]), "Gegenprobe: die alte Fassung ließ die Spalte von heute leer"
    for fc, hrs in ((forecast, hours), (None, hours), (None, {"08:00": 0}), (nur_morgen, None), (None, None), ([], None)):
        assert _sfml_tagesprofile(fc, hrs, DATUM) == _alt(fc, hrs, DATUM), (fc, hrs)
