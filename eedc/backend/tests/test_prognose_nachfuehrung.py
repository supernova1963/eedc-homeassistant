"""Päckchen CC1 — Layer der Nachführung «Rest heute» (`core/berechnungen/prognose_nachfuehrung.py`).

Geprüft: der Faktor ``f = clip(1 + (r − 1)·√w, 0,4, 1,6)`` an den Beispielen des Auftrags, Monotonie in r, Klemme
beidseitig, die drei Schwellen (kein IST, SOLL bisher < 1 kWh, w < 10 %), ``soll_bisher_kwh`` mit der N-544-Regel
(inklusive) bitgleich zur früheren Inline-Summe der Abweichungs-Ampel (``anlage_steuerung._abweichungs_ampel``), der
gerundete Rest — und ein Tag aus der Mess-Referenz (31.10.2026, Nebeltag).

Verdrahtung im Kanon (``prognose_kanon._prognose_mit_heute`` → ``_nachfuehrung``, Nachlauf CC nach N-784): Tag mit Profil
und IST ⇒ Faktor, Rest = Modell × f; ohne IST ⇒ f 1,0 und Rest = Modell; der Fixture-Tag 31.10.2026
als Mischzeilen eines Kanal-Tags (Beginn-Raster) — nach N-784 auf dem Backward-Slot, die Grenze ist Slot 11 (11:00).

N-835 (Grenze statt Uhr, Entscheid Gernot 5.12.2026): «heute (nachgeführt)» = IST bis zur Messgrenze + f × Σ Slots
**nach** der Messgrenze — die Stunde(n) zwischen Messgrenze und Uhr tragen die nachgeführte Prognose; «Rest heute» bleibt an
der Uhr. Geprüft an der Lage «Grenze = Uhr» (31.10., keine Lücke), «halbe Stunde» (10:30), «eine Stunde» und «zwei Stunden»
Verzug der Langzeitstunde (12:00:05), ohne Messung (ganzer Tag), an ``_tagesprojektion`` («Verbleibend» in *Auswertungen → Prognose*) und an
der Live-Antwort mit fremder Quelle.

Schwestern: ``test_prognose_korrektur_nutzen.py`` (Wächter derselben Prognose), ``test_prognose_kanon.py`` (Rest heute,
``rest_aus_slots``), ``test_n544_fenster_achse_backward.py`` (IST-Grenze der Abweichungs-Ampel).
"""

from __future__ import annotations

import math
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from backend.core.berechnungen.prognose_nachfuehrung import (
    NACHFUEHR_KLEMME,
    NACHFUEHR_MIN_ANTEIL,
    NACHFUEHR_MIN_SOLL_KWH,
    heute_nachgefuehrt_kwh,
    messgrenze_slot,
    nachfuehr_faktor,
    nachfuehr_prozent,
    rest_nachgefuehrt_kwh,
    slots_nachgefuehrt,
    soll_bisher_kwh,
)


def _f(r: float, w: float, soll_tag: float = 40.0) -> float:
    """Faktor aus r und w über die echten Eingänge (SOLL bisher = w × SOLL Tag, IST = r × SOLL bisher)."""
    soll_bisher = w * soll_tag
    return nachfuehr_faktor(r * soll_bisher, soll_bisher, soll_tag)


@pytest.mark.parametrize("r, w, erwartet", [
    (0.5, 0.3, 0.726),     # 1 − 0,5 · √0,3
    (1.4, 0.5, 1.283),     # 1 + 0,4 · √0,5
    (0.2, 0.9, 0.4),       # 0,241 → untere Klemme
    (1.0, 0.7, 1.0),       # der Tag trifft ⇒ kein Faktor
])
def test_beispiele_des_auftrags(r, w, erwartet):
    assert _f(r, w) == pytest.approx(erwartet, abs=5e-4)


def test_unterhalb_der_schwellen_kein_faktor():
    assert nachfuehr_faktor(None, 5.0, 40.0) == 1.0, "ohne IST-Messung"
    assert nachfuehr_faktor(0.2, 0.8, 40.0) == 1.0, "SOLL bisher 0,8 kWh < 1 kWh"
    assert nachfuehr_faktor(0.5, 2.0, 40.0) == 1.0, "w = 0,05 < 10 %"
    assert nachfuehr_faktor(3.0, 5.0, 0.0) == 1.0, "SOLL Tag 0"
    assert nachfuehr_faktor(3.0, None, 40.0) == 1.0, "ohne Profil kein SOLL"
    assert NACHFUEHR_MIN_SOLL_KWH == 1.0 and NACHFUEHR_MIN_ANTEIL == 0.10 and NACHFUEHR_KLEMME == (0.4, 1.6)


def test_gemessene_null_ist_ein_wert_und_landet_an_der_klemme():
    assert nachfuehr_faktor(0.0, 30.0, 40.0) == 0.4


def test_klemme_oben():
    assert _f(5.0, 0.9) == 1.6


def test_monoton_in_r():
    werte = [_f(r / 10, 0.4) for r in range(0, 40)]
    assert all(a <= b for a, b in zip(werte, werte[1:]))


def test_daempfung_waechst_mit_dem_tagesanteil():
    """Derselbe Vormittag (r = 0,6) wirkt am Morgen schwächer als am Nachmittag."""
    assert _f(0.6, 0.15) > _f(0.6, 0.5) > _f(0.6, 0.85)


@pytest.mark.parametrize("profil", [
    [0.0] * 8 + [0.15, 1.29, 3.87, 5.73, 7.53, 8.0, 6.82, 6.33, 3.69, 1.04] + [0.0] * 6,   # 5.11.2026 Winterborn
    [None, 0.0, 0.1] + [0.333] * 18 + [None, 0.2, 0.0],                                    # Lücken
    [0.123456789 * (h % 7) for h in range(24)],                                             # krumme Zahlen
])
def test_soll_bisher_bitgleich_zur_frueheren_ampel_summe(profil):
    """Die Ampel summierte bis 9.11.2026 inline ``Σ float(v or 0) for v in profil[:bis_slot + 1]`` — dieselbe Zahl."""
    for bis_slot in range(-1, 24):
        alt = sum(float(v or 0.0) for v in profil[: max(0, bis_slot + 1)])
        assert soll_bisher_kwh(profil, bis_slot) == alt


def test_soll_bisher_ohne_grenze_oder_profil():
    assert soll_bisher_kwh([1.0] * 24, None) is None
    assert soll_bisher_kwh([], 10) is None
    assert soll_bisher_kwh(None, 10) is None


def test_rest_wird_skaliert_und_gerundet():
    assert rest_nachgefuehrt_kwh(18.44, 0.77) == 14.2
    assert rest_nachgefuehrt_kwh(None, 0.77) is None
    assert rest_nachgefuehrt_kwh(10.0, 1.0) == 10.0


def test_messreferenz_31_10_2026_um_11_uhr():
    """Nebeltag aus der Mess-Referenz (``refactoring-werkzeug/nachfuehrung-backtest-2026-11-09/``).

    Prognose: Attribut ``stundenprofil_kwh`` des Sensors «PV-Prognose heute» (HA-History 31.10.2026 11:00, Backward-Slot
    h = [h−1, h)): Slots 8…17 = 0,26 · 1,54 · 4,43 · 3,81 · 6,22 · 5,94 · 3,17 · 1,85 · 0,87 · 0,39, Σ 28,48.
    IST (``ist_stunden.json``, Beginn-Raster): bis 11:00 0,105 + 1,919 + 2,591 + 1,537 = 6,152 kWh, Tag 12,0 kWh.
    Beide Summen an derselben Uhrzeit (11:00): SOLL bisher = Slots ≤ 11 = 10,04 kWh, Rest-Modell = Slots 12…17 = 18,44.
    ⇒ r = 0,613, w = 0,353, **f = 0,770**, Rest nachgeführt **14,2 kWh** (Modell 18,44), Tagesendwert 20,4 statt 24,6 kWh
    (IST 12,0: +70 % statt +105 %).
    """
    slots = [0.0] * 8 + [0.26, 1.54, 4.43, 3.81, 6.22, 5.94, 3.17, 1.85, 0.87, 0.39] + [0.0] * 6
    ist_bisher = 0.105 + 1.919 + 2.591 + 1.537
    soll_bisher = soll_bisher_kwh(slots, 11)
    assert soll_bisher == pytest.approx(10.04)
    f = nachfuehr_faktor(ist_bisher, soll_bisher, sum(slots))
    assert f == pytest.approx(1 + (ist_bisher / 10.04 - 1) * math.sqrt(10.04 / 28.48))
    assert round(f, 3) == 0.770
    rest_modell = sum(slots[12:])
    assert rest_nachgefuehrt_kwh(rest_modell, f) == 14.2
    assert round(ist_bisher + 14.2, 1) == 20.4


def test_nachfuehr_prozent_erst_ab_fuenf_prozent():
    assert nachfuehr_prozent(None) is None
    assert nachfuehr_prozent(1.0) is None
    assert nachfuehr_prozent(1.049) is None and nachfuehr_prozent(0.951) is None
    assert nachfuehr_prozent(0.770) == -23
    assert nachfuehr_prozent(1.18) == 18


# ── Kanon (`prognose_kanon._prognose_mit_heute` → `_nachfuehrung`) ──────────

SLOTS_31_10 = [0.0] * 8 + [0.26, 1.54, 4.43, 3.81, 6.22, 5.94, 3.17, 1.85, 0.87, 0.39] + [0.0] * 6
#: IST 31.10.2026 (Beginn-Raster, Kanal-Tag): Stunden 7…10 = [7, 8) … [10, 11).
IST_31_10 = {7: 0.105, 8: 1.919, 9: 2.591, 10: 1.537}
TAG_31_10 = date(2026, 10, 31)


def _ohne_sonstige_erzeuger(monkeypatch):
    """Ohne Datenbank (``db=None``): die Anlage führt keinen sonstigen Erzeuger (N-852, ``pv_ist_heute``)."""
    from backend.services.energie_profil import pv_ist_heute as pih

    async def keine(*_a, **_k):
        return frozenset()

    monkeypatch.setattr(pih, "_ziele_sonstiger_erzeuger", keine)


async def _kanon_heute(monkeypatch, zeilen, slots, jetzt: datetime):
    """``_prognose_mit_heute`` mit gestellten IST-Zeilen, gestelltem Profil und fester Uhr."""
    import backend.services.prognose_kanon as pk
    from backend.services.energie_profil import kanal_stunden as ks

    async def fake_stunden(db, anlage_id, von, bis, *, felder=None):
        return zeilen

    class _Uhr(datetime):
        @classmethod
        def now(cls, tz=None):
            return jetzt.replace(tzinfo=tz)

    monkeypatch.setattr(ks, "stunden_der_tage", fake_stunden)
    _ohne_sonstige_erzeuger(monkeypatch)
    monkeypatch.setattr(pk, "datetime", _Uhr)
    tag = SimpleNamespace(profil=SimpleNamespace(stunden_kwh=list(slots)))
    return await pk._prognose_mit_heute(None, SimpleNamespace(id=1), jetzt.date(), [tag], 1.0)


async def test_kanon_messreferenz_31_10_als_kanal_tag(monkeypatch):
    """31.10.2026 11:00, Mischzeilen 0…10 (Beginn) ⇒ Grenze Slot 11, SOLL bisher 10,04, f 0,770, Rest 18,4 → 14,2,
    rollend 6,2 + 14,2 = 20,4 (statt 24,6 ohne Nachführung)."""
    zeilen = [SimpleNamespace(datum=TAG_31_10, stunde=h, pv_kw=IST_31_10.get(h, 0.0), raster="beginn", spannen=None)
              for h in range(11)]
    k = await _kanon_heute(monkeypatch, zeilen, SLOTS_31_10, datetime(2026, 10, 31, 11, 0))
    assert k.ist_bisher_bis_slot == 11
    assert k.soll_bisher_kwh == pytest.approx(10.04)
    assert k.nachfuehr_faktor == 0.770
    assert k.rest_modell_kwh == 18.4
    assert k.rest_heute_kwh == 14.2
    assert k.ist_bisher_kwh == 6.2 and k.heute_rollend_kwh == 20.4


async def test_kanon_profil_und_ist_bis_slot_10(monkeypatch):
    """Bestandstag, IST bis Slot 10 (je 1,0 kWh in Slot 6…10 = 5,0 kWh gegen SOLL 2,5): r 2, w = 2,5/20 ⇒ f > 1.

    N-835: um 10:30 reicht die Messung bis 10:00 (Slot 10); die laufende Stunde [10, 11) = Slot 11 ist ganz ungemessen.
    «heute (nachgeführt)» = 5,0 + f × Σ Slots 11…23 (15,0) = 25,7 — bis 4.12. stand dort 5,0 + Rest ab der Uhr = 24,6
    (die halbe Stunde 10:00–10:30 fehlte)."""
    slots = [0.0] * 6 + [0.5] * 5 + [1.5] * 10 + [0.0] * 3   # Σ 2,5 + 15 = 17,5
    zeilen = [SimpleNamespace(datum=date(2026, 6, 1), stunde=h, pv_kw=1.0 if 6 <= h <= 10 else 0.0, spannen=None)
              for h in range(11)]
    k = await _kanon_heute(monkeypatch, zeilen, slots, datetime(2026, 6, 1, 10, 30))
    f = nachfuehr_faktor(5.0, 2.5, 17.5)
    assert k.ist_bisher_bis_slot == 10 and k.soll_bisher_kwh == 2.5
    assert k.nachfuehr_faktor == round(f, 3) and f == pytest.approx(1 + 1.0 * math.sqrt(2.5 / 17.5))
    assert k.rest_modell_kwh == round(0.5 * 1.5 + 1.5 * 9, 1)
    assert k.rest_heute_kwh == round(k.rest_modell_kwh * f, 1)
    assert k.heute_rollend_kwh == round(5.0 + f * sum(slots[11:]), 1) == 25.7
    assert k.heute_rollend_kwh != round(5.0 + k.rest_heute_kwh, 1), "Gegenprobe: die Uhr-Regel ergäbe 24,6"


async def test_kanon_ohne_ist_bleibt_das_modell(monkeypatch):
    slots = [0.0] * 6 + [0.5] * 5 + [1.5] * 10 + [0.0] * 3
    k = await _kanon_heute(monkeypatch, [], slots, datetime(2026, 6, 1, 10, 30))
    assert k.ist_bisher_bis_slot is None and k.soll_bisher_kwh is None
    assert k.nachfuehr_faktor == 1.0
    assert k.rest_heute_kwh == k.rest_modell_kwh
    # N-835: ohne Messgrenze ist kein Slot gemessen — «heute (nachgeführt)» ist die ganze Tagesprognose, nicht der Rest.
    assert k.heute_rollend_kwh == sum(slots) == 17.5
    # Harte Regel Nr. 2 b (Etappe 1, Lauf 9): ohne Wert des PV-Zählers hat «Ist bis jetzt» keinen Wert — weder ohne
    # Zeilen noch an einem Kanal-Tag, dessen Mischzeilen nur andere Zähler tragen (bis Lauf 9: 0,0, Export −100 %).
    assert k.ist_bisher_kwh is None
    ohne_pv = [SimpleNamespace(datum=date(2026, 6, 1), stunde=h, pv_kw=None, raster="beginn", spannen=None)
               for h in range(10)]
    k = await _kanon_heute(monkeypatch, ohne_pv, slots, datetime(2026, 6, 1, 10, 30))
    assert (k.ist_bisher_kwh, k.ist_bisher_bis_slot, k.heute_rollend_kwh) == (None, None, 17.5)
    # Gegenprobe Nr. 2 c: dieselben Stunden mit gelieferter 0 — der Wert ist 0, mit Grenze.
    mit_0 = [SimpleNamespace(datum=date(2026, 6, 1), stunde=h, pv_kw=0.0, raster="beginn", spannen=None)
             for h in range(10)]
    k = await _kanon_heute(monkeypatch, mit_0, slots, datetime(2026, 6, 1, 10, 30))
    assert (k.ist_bisher_kwh, k.ist_bisher_bis_slot) == (0.0, 10)


async def test_kanon_ohne_profil_kein_faktor(monkeypatch):
    import backend.services.prognose_kanon as pk
    from backend.services.energie_profil import kanal_stunden as ks

    async def fake_stunden(*_a, **_k):
        return []

    monkeypatch.setattr(ks, "stunden_der_tage", fake_stunden)
    _ohne_sonstige_erzeuger(monkeypatch)
    k = await pk._prognose_mit_heute(None, SimpleNamespace(id=1), date(2026, 6, 1), [SimpleNamespace(profil=None)], 1.0)
    assert k.nachfuehr_faktor is None and k.rest_modell_kwh is None and k.rest_heute_kwh is None



# ── HA-Attribute an «Rest heute» und «heute (nachgeführt)» ──────────────────


def test_ha_attribute_nachfuehrung():
    from backend.api.routes.ha_export.anlage_sensorwerte import _prognose_sensorwert
    from backend.services.ha_sensors_export import PROGNOSE_SENSOREN

    je_key = {s.key: s for s in PROGNOSE_SENSOREN}
    prognose = {"rest_today_kwh": 14.2, "heute_rollend_kwh": 20.4, "nachfuehr_faktor": 0.77, "rest_modell_kwh": 18.4}
    wert, attr = _prognose_sensorwert(je_key["eedc_prognose_rest_today_kwh"], prognose)
    assert wert == 14.2 and attr == {"nachfuehr_faktor": 0.77, "rest_modell_kwh": 18.4}
    wert, attr = _prognose_sensorwert(je_key["eedc_prognose_heute_rollend_kwh"], prognose)
    assert wert == 20.4 and attr == {"nachfuehr_faktor": 0.77}
    # Ohne Profil (Kanon ohne Faktor) keine Attribute.
    _, attr = _prognose_sensorwert(je_key["eedc_prognose_rest_today_kwh"], {"rest_today_kwh": 0.0, "nachfuehr_faktor": None})
    assert attr == {}
    assert "Nachführ-Faktor" in je_key["eedc_prognose_rest_today_kwh"].formel
    assert "Nachführ-Faktor" in je_key["eedc_prognose_heute_rollend_kwh"].formel


# ── Live-Antwort: die Felder gelten dem eedc-Rest ───────────────────────────


@pytest.mark.parametrize("ist_eedc, erwartet", [(True, 0.77), (False, None)], ids=["eedc", "solcast"])
def test_live_nachfuehr_felder_nur_beim_eedc_rest(ist_eedc, erwartet):
    from backend.api.routes.live_wetter_antwort import _PrognoseZahlen, _QuellenStand, _rest_der_quelle

    zahlen = _PrognoseZahlen(None, 24.6, 14.2, 20.4, 6.2, nachfuehr_faktor=0.77, rest_modell=18.4, soll_bisher=10.04)
    stand = _QuellenStand(quelle_tagesprofile=[[0.0] * 12 + [2.0] * 6 + [0.0] * 6])
    pq = SimpleNamespace(ist_eedc=ist_eedc)
    _rest_der_quelle(pq, stand, zahlen, datetime(2026, 10, 31, 11, 0))
    assert zahlen.nachfuehr_faktor == erwartet
    assert (zahlen.rest_modell, zahlen.soll_bisher) == ((18.4, 10.04) if ist_eedc else (None, None))
    assert zahlen.rest == (14.2 if ist_eedc else 12.0), "eine fremde Quelle bildet ihren eigenen Rest"


# ── «Speicher voll um» folgt dem nachgeführten Rest (H-N2, Entscheid Master) ──


def test_slots_nachgefuehrt_faktor_eins_bitgleich():
    slots = [0.0] * 8 + [0.26, 1.54, 4.43, 3.81, 6.22, 5.94, 3.17, 1.85, 0.87, 0.39] + [0.0] * 6
    assert slots_nachgefuehrt(slots, 1.0, 11) == slots
    assert slots_nachgefuehrt(slots, None, 11) == slots
    assert slots_nachgefuehrt(slots, 0.77, None) == slots
    assert slots_nachgefuehrt(None, 0.77, 11) is None


def test_slots_nachgefuehrt_skaliert_nur_ab_dem_startslot():
    slots = [1.0] * 24
    neu = slots_nachgefuehrt(slots, 0.77, 12)
    assert neu[:12] == [1.0] * 12
    assert neu[12:] == [0.77] * 12


def test_slots_nachgefuehrt_none_slot_bleibt_none():
    slots = [None, 2.0, None, 4.0]
    assert slots_nachgefuehrt(slots, 0.5, 1) == [None, 1.0, None, 2.0]


async def test_speicher_simulation_bekommt_die_nachgefuehrten_slots(monkeypatch):
    """Export: «Speicher voll um» simuliert ab `sim_start` mit Slots × Faktor; `stundenprofil_heute` bleibt das Modell."""
    import backend.core.berechnungen.speicher_simulation as sim_mod
    import backend.services.ha_export_prognose as hep
    import backend.services.prognose_kanon as pk
    import backend.services.verbrauch_prognose_service as vps

    slots = [0.0] * 6 + [2.0] * 12 + [0.0] * 6
    tag = SimpleNamespace(profil=SimpleNamespace(stunden_kwh=list(slots), stundenprofil_export_kwh=list(slots)),
                          eedc_kwh=24.0, abregelung_om_kwh=None)
    kanon = SimpleNamespace(tage=[tag], rest_heute_kwh=10.0, heute_rollend_kwh=20.0, ist_bisher_kwh=10.0,
                            ist_bisher_bis_slot=11, nachfuehr_faktor=0.77, rest_modell_kwh=13.0)
    gesehen: dict = {}

    async def fake_kanon(*_a, **_k):
        return kanon

    async def fake_speicher(*_a, **_k):
        return 10.0, 90.0, 50.0, date(2026, 10, 31), 11

    async def fake_vp(*_a, **_k):
        return None

    def fake_sim(**kw):
        gesehen.update(kw)
        return SimpleNamespace(speicher_voll_um=None, soc_pro_stunde={}, end_soc_prozent=50.0, speicher_leer_um=None)

    monkeypatch.setattr(pk, "kanon_tagesprognose", fake_kanon)
    monkeypatch.setattr(hep, "_aktueller_speicher", fake_speicher)
    monkeypatch.setattr(hep, "_sim_start", lambda *_a: (12, 0.5))
    monkeypatch.setattr(vps, "get_verbrauch_prognose", fake_vp)
    monkeypatch.setattr(sim_mod, "simuliere_speicher_tag", fake_sim)
    try:
        await hep.berechne_prognose_export(None, SimpleNamespace(id=1, longitude=None, latitude=None))
    except Exception:  # noqa: BLE001 — nach der Simulation darf der Rest des Exports an den Platzhaltern scheitern
        pass
    assert gesehen, "die Simulation lief nicht"
    assert gesehen["pv_stunden"][:12] == slots[:12]
    assert gesehen["pv_stunden"][12:18] == [pytest.approx(1.54)] * 6
    assert tag.profil.stunden_kwh == slots, "das Modellprofil bleibt unverändert"


# ── N-835: «heute (nachgeführt)» beginnt an der Messgrenze, nicht an der Uhr ──


def test_heute_nachgefuehrt_layer():
    slots = [0.0] * 6 + [1.0] * 12 + [0.0] * 6               # Σ 12,0; Slots 6…17
    assert heute_nachgefuehrt_kwh(4.0, slots, 9) == round(4.0 + 8.0, 1), "Slots 10…17 nach der Grenze 9"
    assert heute_nachgefuehrt_kwh(4.0, slots, 9, 0.5) == 8.0
    assert heute_nachgefuehrt_kwh(None, slots, None) == 12.0, "ohne Messung: ganzer Tag"
    assert heute_nachgefuehrt_kwh(4.0, slots, 23) == 4.0, "Grenze am Tagesende: nur IST"
    assert heute_nachgefuehrt_kwh(1.0, [None, 2.0, None, 3.0], 0) == 6.0, "None-Slot zählt 0"
    assert heute_nachgefuehrt_kwh(4.0, None, 9) is None and heute_nachgefuehrt_kwh(4.0, [], 9) is None
    assert messgrenze_slot([None, 0.0, 1.0, None]) == 2
    assert messgrenze_slot([None, 0.0, None], (5,)) == 5, "gebündelter Slot trägt Energie"
    assert messgrenze_slot([None] * 24) is None


#: 25.11.2026-ähnlicher Mittag: 1,0 kWh je Stunde 8…11 gemessen (Backward-Slots 9…12), Prognose 2,0 kWh je Slot 9…16.
SLOTS_MITTAG = [0.0] * 9 + [2.0] * 8 + [0.0] * 7


@pytest.mark.parametrize("letzter_slot, ist, lage", [(12, 4.0, "Grenze = Uhr"), (11, 3.0, "eine Stunde"),
                                                     (10, 2.0, "zwei Stunden")])
async def test_kanon_luecke_zwischen_grenze_und_uhr(monkeypatch, letzter_slot, ist, lage):
    """12:00:05 — HA hat die Langzeitstunde [11, 12) (Slot 12) geschrieben oder (noch) nicht: die ungemessenen Slots bis zur
    Uhr tragen die nachgeführte Prognose, «Rest heute» (ab der Uhr) bleibt gleich. Gegenprobe: IST + Rest fehlt die Lücke."""
    zeilen = [SimpleNamespace(datum=date(2026, 11, 25), stunde=h, pv_kw=1.0 if 9 <= h else 0.0, spannen=None)
              for h in range(letzter_slot + 1)]
    k = await _kanon_heute(monkeypatch, zeilen, SLOTS_MITTAG, datetime(2026, 11, 25, 12, 0, 5))
    assert k.ist_bisher_bis_slot == letzter_slot and k.ist_bisher_kwh == ist
    f = nachfuehr_faktor(ist, soll_bisher_kwh(SLOTS_MITTAG, letzter_slot), sum(SLOTS_MITTAG))
    assert k.heute_rollend_kwh == round(ist + f * sum(SLOTS_MITTAG[letzter_slot + 1:]), 1), lage
    luecke = sum(SLOTS_MITTAG[letzter_slot + 1:13]) * f       # Slots zwischen Grenze und Uhr (12:00 ⇒ bis Slot 12)
    assert k.heute_rollend_kwh - (ist + k.rest_heute_kwh) == pytest.approx(luecke, abs=0.11), lage   # je Größe gerundet


def test_tagesprojektion_des_vergleichs_ab_der_grenze():
    """*Auswertungen → Prognose* «Verbleibend»: IST bis zur Grenze + Slots nach der Grenze (ohne Nachführ-Faktor)."""
    from backend.api.routes.prognosen import _tagesprojektion

    assert _tagesprojektion(3.0, SLOTS_MITTAG, 11) == 3.0 + 2.0 * 5      # Slots 12…16
    assert _tagesprojektion(0.0, SLOTS_MITTAG, None) == 16.0, "ohne Messung: ganzer Tag"
    assert _tagesprojektion(3.0, None, 11) is None


def test_live_fremde_quelle_ab_der_grenze():
    """Live mit Solcast: «heute (nachgeführt)» = IST + Slots der Quelle nach der Grenze; der Rest der Quelle bleibt an der Uhr."""
    from backend.api.routes.live_wetter_antwort import _PrognoseZahlen, _QuellenStand, _rest_der_quelle

    zahlen = _PrognoseZahlen(None, 24.6, 14.2, 20.4, 3.0, ist_bis_slot=11)
    stand = _QuellenStand(quelle_tagesprofile=[list(SLOTS_MITTAG)])
    _rest_der_quelle(SimpleNamespace(ist_eedc=False), stand, zahlen, datetime(2026, 11, 25, 12, 30))
    assert zahlen.rest == 0.5 * 2.0 + 2.0 * 3, "Rest der Quelle ab 12:30 (Slot 13 halb, 14…16)"
    assert zahlen.rollend == 3.0 + 2.0 * 5, "Slots 12…16 nach der Grenze 11"


# ── «App: Prognose-Seiten» C3, Sitzung 4: Spanne (K3-5) und Lage-Satz (K3-7) im Layer ──────────────────────────────────


def test_spanne_ab_60_tagen_perzentile_und_kappung_je_stunde(monkeypatch):
    """K3-5 Punkt 7: 59 Tage ⇒ keine Spanne, 60 ⇒ Spanne; Perzentile an einer festen Reihe (linear zwischen den Rängen);
    die jüngsten 90 Tage; Ist 0 zählt, ``V`` 0 nicht; unten nie unter 0; Band je Stunde mit Kappung (Gesetzt 2).
    Gegenprobe im selben Test: mit 59 Tagen gerechnet gibt es eine Spanne."""
    from backend.core.berechnungen import prognose_spanne as ps

    assert ps.perzentil([3.0, 1.0, 2.0, 5.0, 4.0], 10.0) == pytest.approx(1.4)
    assert ps.perzentil([3.0, 1.0, 2.0, 5.0, 4.0], 90.0) == pytest.approx(4.6)
    assert ps.perzentil([7.0], 90.0) == 7.0
    # r = 0,5 + i/59 (i = 0 … 59) ⇒ P10 an Rang 5,9 = 0,6 · P90 an Rang 53,1 = 1,4.
    paare = [(10.0 * (0.5 + i / 59), 10.0) for i in range(60)]
    f = ps.spanne_faktoren(paare)
    assert (round(f.unten, 6), round(f.oben, 6), f.tage) == (0.6, 1.4, 60)
    assert ps.spanne_faktoren(paare[1:]) is None, "59 Tage ⇒ keine Spanne"
    assert ps.spanne_faktoren(paare[1:] + [(5.0, 0.0), (None, 10.0)]) is None, "V = 0 und fehlendes Ist zählen nicht"
    assert ps.spanne_faktoren([(0.0, 10.0)] + paare[1:]).tage == 60, "ein gemessenes Ist 0 zählt"
    juengste = ps.spanne_faktoren([(30.0, 10.0)] * 40 + paare + [(10.0, 10.0)] * 30)
    assert juengste.tage == 90 and juengste.oben < 3.0, "nur die jüngsten 90 Tage — die 40 ältesten (r = 3) fallen heraus"
    assert ps.spanne_kwh(20.0, f) == (12.0, 28.0)
    assert ps.spanne_kwh(20.0, ps.SpanneFaktoren(-0.1, 1.2, 60)) == (0.0, 24.0), "unten nicht unter 0"
    assert ps.spanne_kwh(None, f) is None and ps.spanne_kwh(20.0, None) is None
    unten, oben = ps.band_je_stunde([None, 0.0, 4.0, 6.0], f, [None, None, None, 7.0])
    assert (unten, oben) == ([None, 0.0, 2.4, 3.6], [None, 0.0, 5.6, 7.0]), "Slot 3 an der Grenze 7,0 gekappt"
    assert ps.band_je_stunde([6.0], f, [3.0]) == ([3.0], [3.0]), "beide Ränder an der Grenze — unten nie über oben"
    assert ps.band_je_stunde([6.0], f)[1] == [8.4], "ohne Kappung: Slot × o"

    # Gegenprobe: mit 59 Tagen gerechnet zeigt eedc eine Spanne — die Schwelle trägt das «None» oben.
    monkeypatch.setattr(ps, "SPANNE_MIN_TAGE", 59)
    assert ps.spanne_faktoren(paare[1:]) is not None


def test_spanne_der_fremden_quelle():
    """K3-5 Punkt 2: Solcast ``p10``/``p90`` (heute aus dem Abruf, morgen aus ``tage_voraus``), NoxCast ``p10``/``p90`` der
    zwei Sensoren, SFML keine; ``p90`` 0 (fehlendes Attribut) und unten über oben ⇒ keine Spanne."""
    from backend.api.routes.live_wetter_antwort import _QuellenStand, _spanne_fremd
    from backend.services.prognose_spanne_lage import spanne_der_quelle

    morgen = date(2026, 12, 12)
    solcast = SimpleNamespace(ist_solcast=True, ist_noxcast=False)
    stand = _QuellenStand(solcast_p10=8.04, solcast_p90=15.96,
                          solcast_tage_voraus=[{"datum": "2026-12-12", "p10": 3.0, "p90": 9.0}])
    heute, m = _spanne_fremd(solcast, stand, morgen)
    assert (heute["quelle"], heute["unten_kwh"], heute["oben_kwh"], heute["tage"]) == ("solcast", 8.0, 16.0, None)
    assert (m["unten_kwh"], m["oben_kwh"]) == (3.0, 9.0)
    assert _spanne_fremd(solcast, _QuellenStand(solcast_p10=0.0, solcast_p90=0.0), morgen) == (None, None)
    nox = SimpleNamespace(ist_solcast=False, ist_noxcast=True)
    h, m = _spanne_fremd(nox, _QuellenStand(noxcast_p10_heute=2.0, noxcast_p90_heute=6.0, noxcast_p10_morgen=7.0,
                                            noxcast_p90_morgen=5.0), morgen)
    assert (h["quelle"], h["unten_kwh"], h["oben_kwh"]) == ("noxcast", 2.0, 6.0) and m is None, "unten über oben: keine"
    assert _spanne_fremd(SimpleNamespace(ist_solcast=False, ist_noxcast=False), _QuellenStand(), morgen) == (None, None)
    assert spanne_der_quelle("solcast", None, 5.0) is None


def test_lage_satz_raender_und_schwellen(monkeypatch):
    """K3-7 Punkt 7: Soll 0,99 / 1,0; ``v`` genau an der Schwelle (1,2 ⇒ heller, 0,8 ⇒ trüber); Mindestmenge 19,9 % / 20 %
    des Tageswerts. Gegenproben im selben Test: ohne die 1-kWh-Grenze, ohne die Mindestmenge."""
    from backend.core.berechnungen import prognose_nachfuehrung as pn

    assert pn.lage_satz(0.99, 0.99, 2.0) is None, "Soll unter 1 kWh"
    assert pn.lage_satz(1.0, 1.0, 2.0) == pn.LAGE_WIE_VORHERGESAGT
    assert pn.lage_satz(6.0, 5.0, 10.0) == pn.LAGE_HELLER, "v = 1,2 genau ⇒ heller"
    assert pn.lage_satz(5.95, 5.0, 10.0) == pn.LAGE_WIE_VORHERGESAGT
    assert pn.lage_satz(4.0, 5.0, 10.0) == pn.LAGE_TRUEBER, "v = 0,8 genau ⇒ trüber"
    assert pn.lage_satz(4.05, 5.0, 10.0) == pn.LAGE_WIE_VORHERGESAGT
    assert pn.lage_satz(0.0, 5.0, 10.0) == pn.LAGE_TRUEBER, "gemessene 0 ist ein Wert"
    assert pn.lage_satz(1.99, 1.99, 10.0) is None, "19,9 % des Tageswerts"
    assert pn.lage_satz(2.0, 2.0, 10.0) == pn.LAGE_WIE_VORHERGESAGT, "20 % des Tageswerts"
    assert pn.lage_satz(None, 5.0, 10.0) is None and pn.lage_satz(5.0, None, 10.0) is None
    assert pn.lage_satz(5.0, 5.0, None) is None

    monkeypatch.setattr(pn, "LAGE_MIN_SOLL_KWH", 0.0)
    assert pn.lage_satz(0.99, 0.99, 2.0) == pn.LAGE_WIE_VORHERGESAGT, "Gegenprobe ohne die 1-kWh-Grenze"
    monkeypatch.setattr(pn, "LAGE_MIN_ANTEIL", 0.0)
    assert pn.lage_satz(1.99, 1.99, 10.0) == pn.LAGE_WIE_VORHERGESAGT, "Gegenprobe ohne die Mindestmenge"


# ── «App: Prognose-Seiten» C3, Sitzung 5: Überschuss vor dem Auto (K3-6) und «nichts zu verschieben» (K3-11) im Layer ──


def test_ueberschuss_vor_dem_auto_klemme_und_gemeinsame_laenge():
    """K3-6: je Stunde ``max(0; PV − max(0; Verbrauch − Wallbox-Anteil))``, eine Stelle, über die gemeinsame Länge.
    Gegenprobe: Anteil 0 ⇒ der Überschuss selbst; ein Anteil über dem Verbrauch zählt nur bis zum Verbrauch (Klemme)."""
    from backend.core.berechnungen.heute_steuern import ueberschuss_vor_dem_auto_kwh, verbrauch_ohne_auto_kwh

    pv, verbrauch = [0.0, 3.0, 4.0, 2.0], [1.0, 2.0, 5.0, 1.0]
    assert verbrauch_ohne_auto_kwh(verbrauch, [0.0, 0.5, 3.5, 2.0]) == [1.0, 1.5, 1.5, 0.0]       # 1,0 − 2,0 ⇒ 0
    assert ueberschuss_vor_dem_auto_kwh(pv, verbrauch, [0.0, 0.5, 3.5, 2.0]) == 6.0              # 0 + 1,5 + 2,5 + 2,0
    ueberschuss = round(sum(max(0.0, p - v) for p, v in zip(pv, verbrauch)), 1)
    assert ueberschuss_vor_dem_auto_kwh(pv, verbrauch, [0.0] * 4) == ueberschuss == 2.0, "Gegenprobe: Anteil 0"
    assert ueberschuss_vor_dem_auto_kwh(pv, verbrauch, [0.0, 0.5]) == 1.5, "gemeinsame Länge, nichts aufgefüllt"
    assert ueberschuss_vor_dem_auto_kwh([0.333] * 3, [0.0] * 3, [0.0] * 3) == 1.0                  # eine Stelle


@pytest.mark.parametrize(("ersparnisse", "ueberschuss", "erwartet"), [
    ([], 2.9, True),                        # kein Fenster, unter der Schwelle
    ([], 3.0, False),                       # an der Schwelle: nicht «nichts zu verschieben»
    ([0.0, None, -4.0], 2.9, True),         # Fenster ohne Ersparnis über 0 zählen nicht
    ([0.0, 0.1], 2.9, False),               # Gegenprobe: nur die Überschuss-Bedingung erfüllt
    ([0.0], 7.5, False),                    # Gegenprobe: nur die Fenster-Bedingung erfüllt
    ([12.0], 0.0, False),
    ([], None, None),                       # ohne erwarteten Überschuss (kein Verbrauchsprofil) keine Aussage
    ([12.0], None, None),
])
def test_nichts_zu_verschieben_beide_bedingungen(ersparnisse, ueberschuss, erwartet):
    """K3-11: ``(kein Fenster mit Ersparnis > 0) UND (erwarteter Überschuss < 3,0 kWh)``; die Schwelle ist benannt."""
    from backend.core.berechnungen.heute_steuern import NICHTS_ZU_VERSCHIEBEN_SCHWELLE_KWH, nichts_zu_verschieben

    assert NICHTS_ZU_VERSCHIEBEN_SCHWELLE_KWH == 3.0
    assert nichts_zu_verschieben(ersparnisse, ueberschuss) is erwartet
