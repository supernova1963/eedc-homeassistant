"""Teil 2u «Netzstrom über den Speicher» (Melder rapahl, simon42 T89667 #479; Regel Gernot 26.11.2026: «Netzstrom aus dem
Speicher ist für mich kein Beitrag zu Autarkie»).

Je Regel eine Probe, die mit der Regel fällt (Sprengsatz), lauffähig in Berlin, UTC und Auckland:

* Regel 1 — Gesamtverbrauch = PV + Netzbezug + Entladung (+ V2H) − Einspeisung − Ladung, einmal bei 0 gekappt, auf jeder Ebene
  (Layer, Live, Monat aus Tagen); ohne Netzladung und ohne Kappung bitgleich zur Formel davor.
* Regel 2 — mit Netzlade-Zähler ist der Netz-Anteil der Entladung kein Eigenverbrauch (Tag, Kette über Mitternacht, Monat);
  Eigenverbrauch + Netzbezug direkt + Netzstrom über den Speicher = Gesamtverbrauch; dieselbe Teilung wie die
  Speicher-Ersparnis.
* Regel 3 — ohne Zähler Autarkie bei 0 gekappt; Befund `speicher_netzladung_ohne_zaehler` aus den Stunden.
* Regel 4 — Live liefert Autarkie und Quote als Felder (der Client rechnet nicht).
* Regel 5 — die Geld-Seite (Finanz-Aggregat) rechnet auf demselben Eigenverbrauch.

Gestellter Tag (Rainers Zahlen): PV 2,2 · Einspeisung 0,1 · Netzbezug 14,0 · Ladung 8,5 · Netzladung 8,3 · Entladung 4,9.
"""
from __future__ import annotations

import random
from datetime import date
from types import SimpleNamespace

import pytest

from backend.core.berechnungen.finanz_aggregat import FinanzMonatsZeile, berechne_finanz_aggregat
from backend.core.berechnungen.kennzahlen import autarkie_prozent, eigenverbrauchsquote_prozent
from backend.core.berechnungen.speicher_wirtschaftlichkeit import (
    berechne_speicher_ersparnis, teile_entladung_nach_herkunft,
)
from backend.core.berechnungen.tagesbilanz import bilanz_aus_stundenrows, mit_netzladung, monatsbilanz_aus_tagen
from backend.core.berechnungen.verbrauch import berechne_verbrauchs_kennzahlen
from backend.services.energie_profil.netzstrom_im_speicher import NetzstromKette, NetzstromTag
from backend.services.live_power_service import LivePowerService

RAINER = dict(pv_erzeugung_kwh=2.2, einspeisung_kwh=0.1, netzbezug_kwh=14.0, speicher_ladung_kwh=8.5,
              speicher_entladung_kwh=4.9)


def _alt(pv, einsp, netz, lad, entl, v2h, abg):
    """Die Formel bis 26.11.2026, wörtlich (`verbrauch.py` am HEAD 8805a62d7)."""
    direkt = max(0.0, pv - einsp - lad) if pv > 0 else 0.0
    eigen = max(0.0, direkt + entl + v2h - abg)
    gesamt = eigen + netz
    return direkt, eigen, gesamt, autarkie_prozent(eigen, gesamt), eigenverbrauchsquote_prozent(eigen, pv)


# ── Regel 1 und 3: ohne Netzladung bitgleich, wo keine Kappung greift ─────────────────────────────────────────────────

@pytest.mark.parametrize("saat", range(4))
def test_ohne_netzladung_bitgleich_ausser_bei_kappung(saat):
    rng = random.Random(saat)
    for _ in range(3000):
        pv, einsp, netz = rng.uniform(0, 40), rng.uniform(0, 25), rng.uniform(0, 20)
        lad, entl = rng.choice([0.0, rng.uniform(0, 15)]), rng.choice([0.0, rng.uniform(0, 12)])
        v2h, abg = rng.choice([0.0, rng.uniform(0, 3)]), rng.choice([0.0, rng.uniform(0, 2)])
        for nl in (None, 0.0):
            kz = berechne_verbrauchs_kennzahlen(pv_erzeugung_kwh=pv, einspeisung_kwh=einsp, netzbezug_kwh=netz,
                                                speicher_ladung_kwh=lad, speicher_entladung_kwh=entl,
                                                v2h_entladung_kwh=v2h, abgabe_dritte_kwh=abg,
                                                speicher_netzladung_kwh=nl)
            direkt, eigen, gesamt, aut, evq = _alt(pv, einsp, netz, lad, entl, v2h, abg)
            assert (kz.direktverbrauch_kwh, kz.eigenverbrauch_kwh, kz.eigenverbrauchsquote_prozent) == (direkt, eigen, evq)
            if not kz.gekappt:
                assert (kz.gesamtverbrauch_kwh, kz.autarkie_prozent) == (gesamt, aut)
            else:
                # Regel 1: der Gesamtverbrauch des Hauses; Regel 3: Autarkie nicht unter 0.
                assert kz.gesamtverbrauch_kwh == pytest.approx(max(0.0, pv + netz + entl + v2h - einsp - lad - abg))
                assert kz.autarkie_prozent >= 0.0


def test_rainer_ohne_zaehler_wie_home_assistant():
    kz = berechne_verbrauchs_kennzahlen(**RAINER)
    assert kz.gekappt
    assert kz.gesamtverbrauch_kwh == pytest.approx(12.5)       # bis 26.11.2026: 4,9 + 14,0 = 18,9
    assert kz.autarkie_prozent == 0.0                          # HA: 0 %; eedc bis dahin −13 % (Tag) bzw. 25,9 % (Monat)
    assert kz.eigenverbrauch_kwh == pytest.approx(4.9)         # wie bisher — eedc schätzt die Herkunft nicht


# ── Regel 2: mit Netzlade-Zähler ──────────────────────────────────────────────────────────────────────────────────────

def test_rainer_mit_zaehler():
    kz = berechne_verbrauchs_kennzahlen(**RAINER, speicher_netzladung_kwh=8.3)
    assert kz.eigenverbrauch_kwh == pytest.approx(1.9)
    assert kz.netzstrom_ueber_speicher_kwh == pytest.approx(4.9)
    assert kz.netzbezug_direkt_kwh == pytest.approx(5.7)
    assert kz.gesamtverbrauch_kwh == pytest.approx(12.5)
    assert kz.autarkie_prozent == pytest.approx(15.2, abs=0.05)
    # Prüfsumme des Rechenwegs.
    assert kz.eigenverbrauch_kwh + kz.netzbezug_direkt_kwh + kz.netzstrom_ueber_speicher_kwh == pytest.approx(12.5)


def test_teilung_ist_die_der_speicher_ersparnis():
    """Eine Formel, ein Ort: der Netz-Anteil der Kennzahlen ist der der Speicher-Ersparnis (ohne Bestand bitgleich)."""
    rng = random.Random(7)
    for _ in range(2000):
        e, nl, eta = rng.uniform(0.01, 20), rng.uniform(0.01, 20), rng.uniform(50, 100)
        t = teile_entladung_nach_herkunft(entladung_kwh=e, ladung_netz_kwh=nl, wirkungsgrad_prozent=eta)
        w = max(0.0, min(1.0, eta / 100.0))
        assert t.netz_anteil_kwh == min(e, nl * w)
        erg = berechne_speicher_ersparnis(entladung_kwh=e, bezug_preis_cent=30, einspeise_verg_cent=8,
                                          ladung_netz_kwh=nl, wirkungsgrad_prozent=eta)
        assert erg.netz_anteil_entladung_kwh == t.netz_anteil_kwh
        kz = berechne_verbrauchs_kennzahlen(pv_erzeugung_kwh=10, einspeisung_kwh=1, netzbezug_kwh=5,
                                            speicher_ladung_kwh=nl, speicher_entladung_kwh=e,
                                            speicher_netzladung_kwh=nl, speicher_wirkungsgrad_prozent=eta)
        assert kz.netzstrom_ueber_speicher_kwh == t.netz_anteil_kwh


def _z(stunde, pv=None, netz=None, einsp=None, batt=None):
    return SimpleNamespace(stunde=stunde, pv_kw=pv, verbrauch_kw=None, einspeisung_kw=einsp, netzbezug_kw=netz,
                           batterie_kw=batt, waermepumpe_kw=None)


def _tag(nacht_ladung: float, morgen_entladung: float):
    """Ein Tag: 0–9 Uhr Entladung, 10–15 Uhr PV 2,2 (0,1 eingespeist), 22–24 Uhr Netzladung."""
    zeilen = []
    for h in range(24):
        pv = 2.2 / 6 if 10 <= h < 16 else 0.0
        einsp = 0.1 / 6 if 10 <= h < 16 else 0.0
        batt = morgen_entladung / 10 if h < 10 else (-nacht_ladung / 2 if h >= 22 else 0.0)
        netz = 0.5 + (nacht_ladung / 2 if h >= 22 else 0.0) - (morgen_entladung / 10 if h < 10 else 0.0)
        zeilen.append(_z(h, pv, max(0.0, netz), einsp, batt))
    return bilanz_aus_stundenrows(zeilen, verworfen={})


def test_ueber_mitternacht_zaehlt_der_folgetag_den_netzstrom():
    """01.07. 22–24 Uhr 8,3 kWh aus dem Netz geladen (keine Entladung), 02.07. 0–10 Uhr 4,9 entladen (keine Ladung): der
    Folgetag zählt die 4,9 als Netzstrom über den Speicher, nicht als Eigenverbrauch (Regel 2, «auch am Folgetag»)."""
    kette = NetzstromKette({date(2026, 7, 1): 8.3, date(2026, 7, 2): 0.0}, wirkungsgrad_prozent=95.0, kapazitaet_kwh=12.0)
    t1 = kette.anwenden(date(2026, 7, 1), _tag(8.3, 0.0))
    assert t1.netzstrom_ueber_speicher_kwh == 0.0 and t1.netzstrom_rest_kwh == pytest.approx(8.3 * 0.95)
    t2 = kette.anwenden(date(2026, 7, 2), _tag(0.0, 4.9))
    assert t2.netzstrom_ueber_speicher_kwh == pytest.approx(4.9)
    ohne = _tag(0.0, 4.9)
    assert t2.eigenverbrauch_kwh == pytest.approx(ohne.eigenverbrauch_kwh - 4.9)
    # Neu gebildet mit denselben Eingängen ⇒ dieselbe Zahl (beim Lesen, kein gespeicherter Wert).
    k2 = NetzstromKette({date(2026, 7, 1): 8.3, date(2026, 7, 2): 0.0}, wirkungsgrad_prozent=95.0, kapazitaet_kwh=12.0)
    k2.vorlaufen([(date(2026, 7, 1), _tag(8.3, 0.0))])
    assert k2.anwenden(date(2026, 7, 2), _tag(0.0, 4.9)) == t2
    # Nachtrag N3 (R3, Entscheid Master 27.11.2026): ein Tag ohne Wert des Zählers zählt 0 Netzladung und lässt den
    # Bestand stehen (bis dahin: Lücke setzt auf 0 — die benannte Grenze entfällt).
    k3 = NetzstromKette({date(2026, 7, 1): 8.3}, wirkungsgrad_prozent=95.0, kapazitaet_kwh=12.0)
    k3.anwenden(date(2026, 7, 1), _tag(8.3, 0.0))
    t3 = k3.anwenden(date(2026, 7, 2), _tag(0.0, 4.9))
    assert t3.netzstrom_ueber_speicher_kwh == pytest.approx(4.9) and t3.speicher_netzladung_kwh == 0.0


def test_bestand_hoechstens_kapazitaet():
    t = teile_entladung_nach_herkunft(entladung_kwh=0.0, ladung_netz_kwh=20.0, netz_im_speicher_kwh=5.0, kapazitaet_kwh=10.0)
    assert t.netz_rest_kwh == 10.0


def test_tag_und_monat_aus_tagen():
    tage = [mit_netzladung(_tag(8.3, 4.9), 8.3) for _ in range(30)]
    t = tage[0]
    assert t.netzstrom_ueber_speicher_kwh == pytest.approx(4.9)
    # Prüfsumme: Eigenverbrauch + Netzbezug direkt + Netzstrom über den Speicher = Gesamtverbrauch (Herkunft ändert ihn nicht).
    assert t.gesamtverbrauch_kwh == _tag(8.3, 4.9).gesamtverbrauch_kwh
    assert t.eigenverbrauch_kwh + (t.netzbezug_kwh - 8.3) + 4.9 == pytest.approx(t.gesamtverbrauch_kwh)
    m = monatsbilanz_aus_tagen(tage)
    assert m.speicher_netzladung_kwh == pytest.approx(249.0)
    assert m.netzstrom_ueber_speicher_kwh == pytest.approx(147.0)
    assert m.autarkie_prozent == pytest.approx(autarkie_prozent(m.eigenverbrauch_kwh, m.gesamtverbrauch_kwh))
    ohne = monatsbilanz_aus_tagen([_tag(8.3, 4.9) for _ in range(30)])
    assert ohne.autarkie_prozent == 0.0 and ohne.speicher_netzladung_kwh is None


# ── Regel 4: Live ─────────────────────────────────────────────────────────────────────────────────────────────────────

_LIVE = {"pv": 2.8, "einspeisung": 0.1, "netzbezug": 14.1, "batterie_1_ladung": 8.7, "batterie_1_entladung": 5.2}


def test_live_gesamtverbrauch_ohne_doppelte_netzladung():
    k = LivePowerService._tages_kennzahlen(_LIVE)
    assert k["gesamtverbrauch"] == 13.3        # bis 26.11.2026: 19,3 (Rainer, Live «Auf einen Blick»)
    assert k["autarkie_prozent"] == 0.0        # bis dahin 27 % (im Client gerechnet)
    assert k["eigenverbrauch_quote_prozent"] == 100.0
    mit = LivePowerService._tages_kennzahlen(_LIVE, netzstrom=NetzstromTag(8.3, 0.0, 95.0, 12.0))
    assert (mit["eigenverbrauch"], mit["gesamtverbrauch"], mit["netzstrom_ueber_speicher"]) == (2.3, 13.3, 5.2)
    assert mit["autarkie_prozent"] == pytest.approx(17.3)


def test_live_ohne_kappung_bitgleich():
    rng = random.Random(3)
    for _ in range(2000):
        k = {"pv": round(rng.uniform(1, 30), 1), "einspeisung": round(rng.uniform(0, 5), 1),
             "netzbezug": round(rng.uniform(0, 10), 1), "batterie_2_ladung": round(rng.uniform(0, 5), 1),
             "batterie_2_entladung": round(rng.uniform(0, 5), 1)}
        direkt = max(0, k["pv"] - k["einspeisung"] - k["batterie_2_ladung"])
        if k["pv"] - k["einspeisung"] - k["batterie_2_ladung"] < 0:
            continue
        ev = round(max(0.0, direkt + k["batterie_2_entladung"]), 1)
        assert LivePowerService._calc_tages_ev_hv(k) == (ev, round(ev + k["netzbezug"], 1))


# ── Regel 5: die Geld-Seite auf demselben Eigenverbrauch ──────────────────────────────────────────────────────────────

def test_ersparnis_auf_demselben_eigenverbrauch():
    zeile = FinanzMonatsZeile(einspeisung_kwh=0.1, netzbezug_kwh=14.0, pv_erzeugung_kwh=2.2, speicher_ladung_kwh=8.5,
                              speicher_entladung_kwh=4.9, netzbezug_preis_cent=30.0, einspeiseverguetung_cent=8.0,
                              speicher_netzladung_kwh=8.3)
    agg = berechne_finanz_aggregat([zeile])
    assert agg.eigenverbrauch_kwh == pytest.approx(1.9)
    assert agg.ev_ersparnis_euro == pytest.approx(1.9 * 0.30)


# ── Regel 3: der Befund aus den Stunden ───────────────────────────────────────────────────────────────────────────────

def test_untergrenze_der_netzladung_aus_den_stunden():
    assert _tag(8.3, 4.9).netzladung_mindestens_kwh == pytest.approx(8.3)
    # Ladung, die die PV der Stunde deckt, ist keine Netzladung.
    pv_tag = bilanz_aus_stundenrows([_z(12, pv=5.0, netz=0.0, einsp=1.0, batt=-3.0)], verworfen={})
    assert pv_tag.netzladung_mindestens_kwh is None
    # Eine Tagessummen-Zeile ohne Netzbezug (Kanal-Tag, `_ha_bilanz_zeilen`) ist keine Stunde.
    summe = bilanz_aus_stundenrows([_z(0, pv=2.2, netz=14.0, einsp=0.1, batt=4.9), _z(0, batt=-8.5)], verworfen={})
    assert summe.netzladung_mindestens_kwh is None


# ── Gestellter Tag über die Routen (Achsen-Matrix-Gerüst, HA-Weg) ─────────────────────────────────────────────────────

def _formen():
    """R1: Rainers Tag mit Netzlade-Zähler (jede Nacht 22–24 Uhr 8,3 kWh aus dem Netz, 0–10 Uhr 4,9 entladen); R0: ohne."""
    from backend.tests import achsen_matrix as am
    from backend.tests import pv_achse_matrix as mx

    last = 12.5 / 24

    def netz(t):
        h = t.hour
        if h < 10:
            return last - 0.49
        if h in mx.PROD_STUNDEN:
            return last - (2.2 / 6 - 0.1 / 6) + (0.2 if h == 11 else 0.0)
        return last + (4.15 if h >= 22 else 0.0)

    mx.MATRIX_FORMEN.setdefault("FR-2u", mx.Form("FR-2u", "PV 2,2 kWh je Tag", (mx._sued(), mx._west()), 2.2 / 6,
                                                  einsp_rate=0.1 / 6, anlage_kwp=10.0))
    akku = {"ladung_kwh": am.summe(am.stunden(4.15, 22, 24), am.stunden(0.2, 11, 12)),
            "entladung_kwh": am.stunden(0.49, 0, 10)}
    einsp = lambda t: 0.1 / 6 if t.hour in mx.PROD_STUNDEN else 0.0  # noqa: E731
    param = {"kapazitaet_kwh": 12.0, "wirkungsgrad_prozent": 95}
    r1 = am.Form("R1-2u", "mit Netzlade-Zähler", ("netz", "speicher"), ("P2",), pv="FR-2u", netz=netz, einsp=einsp,
                 geraete=(am.Geraet("Akku", "speicher", {**akku, "ladung_netz_kwh": am.stunden(4.15, 22, 24)},
                                    parameter=param),))
    r0 = am.Form("R0-2u", "ohne Netzlade-Zähler", ("netz", "speicher"), ("P2",), pv="FR-2u", netz=netz, einsp=einsp,
                 geraete=(am.Geraet("Akku", "speicher", dict(akku), parameter=param),))
    return r1, r0


async def _gestellt(form):
    import shutil
    import tempfile
    from unittest.mock import patch

    from sqlalchemy import select

    from backend.models.anlage import Anlage
    from backend.services.daten_checker import DatenChecker
    from backend.services.energie_profil.tage_werte import baue_tage_werte
    from backend.tests import achsen_matrix as am
    from backend.tests import pv_achse_matrix as mx

    verz = tempfile.mkdtemp(prefix="eedc-2u-")
    try:
        engine, db = await mx._neue_db(f"{verz}/ha.db")
        try:
            aid, _ids = await am.seed_anlage(db, form)
            svc = am.seed_ha(form)
            with am.umgebung(form, svc):
                await mx.fuelle_spiegel(engine, aid, svc)
                await mx.aggregiere_tage(db, form.pvform, aid, am.TAGE_JUNI + am.TAGE_JULI)
                anlage = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
                zeilen = {z.datum: z for z in await baue_tage_werte(db, anlage, date(2026, 7, 2), date(2026, 7, 3))}
                from sqlalchemy.orm import selectinload
                anlage = (await db.execute(select(Anlage).options(selectinload(Anlage.investitionen))
                                           .where(Anlage.id == aid))).scalar_one()
                with patch("backend.services.daten_checker.datenquelle.speicher._heute", lambda: date(2026, 7, 4)):
                    befund = await DatenChecker(db)._check_speicher_netzladung_ohne_zaehler(anlage)
            return zeilen, befund
        finally:
            await db.close()
            await engine.dispose()
    finally:
        shutil.rmtree(verz, ignore_errors=True)


async def test_gestellter_tag_ueber_die_route_und_der_befund():
    r1, r0 = _formen()
    zeilen, befund = await _gestellt(r1)
    z = zeilen[date(2026, 7, 2)]
    assert (z.gesamtverbrauch, z.eigenverbrauch, z.netzstrom_ueber_speicher, z.netzbezug_direkt) == (12.5, 1.9, 4.9, 5.7)
    assert z.autarkie == pytest.approx(15.2)
    assert befund == []                                       # mit Zähler kein Befund
    zeilen, befund = await _gestellt(r0)
    z = zeilen[date(2026, 7, 2)]
    assert (z.gesamtverbrauch, z.eigenverbrauch, z.autarkie, z.netzstrom_ueber_speicher) == (12.5, 4.9, 0.0, None)
    assert z.bilanz_gekappt is True
    assert [b.code for b in befund] == ["speicher_netzladung_ohne_zaehler"]
    assert (befund[0].ziel.bereich, befund[0].ziel.params) == (
        "datenquellen", {"geraet": befund[0].investition_id, "feld": "ladung_netz_kwh"})


# ── Nachtrag N2, Punkt 4: zwei Speicher, nur einer mit Netzlade-Zähler — die Teilung gilt je Speicher ───────────────────

def _r3():
    """R3 (Bericht 2u): Akku A wie R1 (Netzlade-Zähler, jede Nacht 8,3 kWh, 0–10 Uhr 4,9 entladen), Akku B ohne Zähler
    (12–13 Uhr 0,5 geladen, 20–21 Uhr 0,4 entladen)."""
    from backend.tests import achsen_matrix as am

    r1, _r0 = _formen()
    b = am.Geraet("Akku B", "speicher", {"ladung_kwh": am.stunden(0.5, 12, 13), "entladung_kwh": am.stunden(0.4, 20, 21)},
                  parameter={"kapazitaet_kwh": 5.0})
    return am.Form("R3-2u", "zwei Speicher, nur A mit Zähler", ("netz", "speicher"), ("P2",), pv="FR-2u",
                   netz=lambda t: r1.netz(t) + (0.5 if t.hour == 12 else 0.0) - (0.4 if t.hour == 20 else 0.0),
                   einsp=r1.einsp, geraete=(r1.geraete[0], b))


def test_n2_teilung_je_speicher_im_layer():
    """Netzstrom kann nur aus dem Speicher kommen, der aus dem Netz geladen wurde: A (8,3 Netzladung, 4,9 Entladung) trägt
    4,9 Netzstrom, B (ohne Zähler, 0,4 Entladung) nur PV-Strom ⇒ Eigenverbrauch 1,4 + 0,4 = 1,8. Gemeinsam geteilt (Stand
    2u) wären es 1,4. Mit einem Teil, dessen Entladung die ganze ist, bitgleich zur Teilung ohne Teile."""
    from backend.core.berechnungen.speicher_wirtschaftlichkeit import SpeicherTeil

    basis = dict(pv_erzeugung_kwh=2.2, einspeisung_kwh=0.1, netzbezug_kwh=14.1, speicher_ladung_kwh=9.0,
                 speicher_entladung_kwh=5.3, speicher_netzladung_kwh=8.3)
    je = berechne_verbrauchs_kennzahlen(**basis, speicher_teile=(SpeicherTeil("1", 4.9, 8.3),))
    gemeinsam = berechne_verbrauchs_kennzahlen(**basis)
    assert (round(je.eigenverbrauch_kwh, 3), round(je.netzstrom_ueber_speicher_kwh, 3)) == (1.8, 4.9)
    assert (round(gemeinsam.eigenverbrauch_kwh, 3), round(gemeinsam.netzstrom_ueber_speicher_kwh, 3)) == (1.4, 5.3)
    assert round(je.gesamtverbrauch_kwh, 3) == round(gemeinsam.gesamtverbrauch_kwh, 3) == 12.5
    einer = berechne_verbrauchs_kennzahlen(**RAINER, speicher_netzladung_kwh=8.3,
                                           speicher_teile=(SpeicherTeil("1", 4.9, 8.3),))
    assert einer == dataclasses_replace_rest(berechne_verbrauchs_kennzahlen(**RAINER, speicher_netzladung_kwh=8.3), einer)


def dataclasses_replace_rest(alt, neu):
    import dataclasses

    return dataclasses.replace(alt, netzstrom_rest_je_speicher=neu.netzstrom_rest_je_speicher)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "gemeinsam"])
async def test_n2_zwei_speicher_ueber_die_route(monkeypatch, sprengsatz):
    """Gestellter Tag R3 über ``baue_tage_werte`` (*Cockpit → Tag*, ``/tage-werte``): 02.07. Eigenverbrauch 1,8 (R3 aus 2u:
    1,4), Netzstrom über den Speicher 4,9, Gesamtverbrauch 12,5. Sprengsatz «gemeinsam» (keine Werte je Speicher, Stand 2u)
    ⇒ 1,4 und 5,3."""
    from backend.services.monats_fakten import netzladung_tage as NT

    if sprengsatz != "gebaut":
        async def _keine(*_a, **_k):
            return {}
        monkeypatch.setattr(NT, "speicher_je_geraet_je_tag", _keine)
    zeilen, _befund = await _gestellt(_r3())
    z = zeilen[date(2026, 7, 2)]
    print("N2 R3", sprengsatz, z.gesamtverbrauch, z.eigenverbrauch, z.netzstrom_ueber_speicher, z.autarkie)
    soll = (12.5, 1.8, 4.9) if sprengsatz == "gebaut" else (12.5, 1.4, 5.3)
    assert (z.gesamtverbrauch, z.eigenverbrauch, z.netzstrom_ueber_speicher) == soll


@pytest.mark.parametrize("sprengsatz", ["gebaut", "gemeinsam"])
def test_n2_live_zwei_speicher(sprengsatz):
    """Live «Auf einen Blick» mit R3: Akku 1 (Netzladung 8,3, Entladung 4,9), Akku 2 ohne Zähler (Ladung 0,5, Entladung 0,4)
    ⇒ Eigenverbrauch 1,8, Netzstrom über den Speicher 4,9. Sprengsatz «gemeinsam» (ohne Werte je Speicher, Stand 2u) ⇒ 1,4."""
    kwh = {"pv": 2.2, "einspeisung": 0.1, "netzbezug": 14.1, "batterie_1_ladung": 8.5, "batterie_1_entladung": 4.9,
           "batterie_2_ladung": 0.5, "batterie_2_entladung": 0.4}
    je = {"netzladung_je_speicher": {"1": 8.3}, "basis_je_speicher": {"1": (12.0, 95.0), "2": (5.0, 95.0)}}
    tag = NetzstromTag(8.3, 0.0, 95.0, 17.0, **(je if sprengsatz == "gebaut" else {}))
    k = LivePowerService._tages_kennzahlen(kwh, netzstrom=tag)
    assert (k["eigenverbrauch"], k["netzstrom_ueber_speicher"], k["gesamtverbrauch"]) == (
        (1.8, 4.9, 12.5) if sprengsatz == "gebaut" else (1.4, 5.3, 12.5)), k


# ── Abschnitt 4a, Punkt 1 (H65 = A): am laufenden Tag teilt *Cockpit → Tag* je Speicher wie Live ───────────────────────

@pytest.mark.parametrize("sprengsatz", ["gebaut", "ohne_live_quelle"])
async def test_h65_laufender_tag_zwei_speicher_wie_live(monkeypatch, sprengsatz):
    """R3, der 02.07. als laufender Tag: der Bereichs-Leser hat heute keinen rechten Rand (keine Werte je Speicher). Die
    Entladung je Speicher kommt aus den Tages-kWh von Live (``LivePowerService.heute_kwh``), die Netzladung je Speicher aus
    der Tages-Umschaltstelle — *Cockpit → Tag* (``baue_tage_werte``) und Live zeigen Eigenverbrauch 1,8 und Netzstrom über
    den Speicher 4,9. Sprengsatz «ohne Live-Quelle» (Tages-kWh leer, Stand N2) ⇒ der Tag teilt gemeinsam: 1,4 / 5,3, Live 1,8."""
    import shutil
    import tempfile
    from datetime import date as _date

    from sqlalchemy import select

    from backend.models.anlage import Anlage
    from backend.models.investition import Investition
    from backend.services import live_power_service as LP
    from backend.services.energie_profil import netzstrom_im_speicher as NS
    from backend.services.energie_profil.tage_werte import baue_tage_werte
    from backend.services.monats_fakten import netzladung_tage as NT
    from backend.tests import achsen_matrix as am
    from backend.tests import pv_achse_matrix as mx

    heute = date(2026, 7, 2)

    class _Heute(_date):
        @classmethod
        def today(cls):
            return heute

    echt = NT.speicher_je_geraet_je_tag

    async def _ohne_rand(*a, **k):                       # der laufende Tag hat im Bereichs-Leser keinen rechten Rand
        return {d: w for d, w in (await echt(*a, **k)).items() if d != heute}

    live: dict = {}

    async def _heute_kwh(self, anlage, db):
        return dict(live) if sprengsatz == "gebaut" else {}

    monkeypatch.setattr(NS, "date", _Heute)
    monkeypatch.setattr(NT, "speicher_je_geraet_je_tag", _ohne_rand)
    monkeypatch.setattr(LP.LivePowerService, "heute_kwh", _heute_kwh)
    NS._GEMERKT.clear()
    form = _r3()
    verz = tempfile.mkdtemp(prefix="eedc-h65-")
    try:
        engine, db = await mx._neue_db(f"{verz}/ha.db")
        try:
            aid, _ids = await am.seed_anlage(db, form)
            svc = am.seed_ha(form)
            with am.umgebung(form, svc):
                await mx.fuelle_spiegel(engine, aid, svc)
                await mx.aggregiere_tage(db, form.pvform, aid, am.TAGE_JUNI + am.TAGE_JULI)
                anlage = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
                a, b = sorted(i.id for i in (await db.execute(select(Investition).where(
                    Investition.anlage_id == aid, Investition.typ == "speicher"))).scalars())
                live.update({"pv": 2.2, "einspeisung": 0.1, "netzbezug": 14.1, f"batterie_{a}_ladung": 8.5,
                             f"batterie_{a}_entladung": 4.9, f"batterie_{b}_ladung": 0.5, f"batterie_{b}_entladung": 0.4})
                z = {r.datum: r for r in await baue_tage_werte(db, anlage, heute, heute)}[heute]
                tag_live = await NS.netzstrom_fuer_tag(db, anlage, heute)
                k = LP.LivePowerService._tages_kennzahlen(live, netzstrom=tag_live)
        finally:
            await db.close()
            await engine.dispose()
    finally:
        shutil.rmtree(verz, ignore_errors=True)
        NS._GEMERKT.clear()
    print("H65", sprengsatz, z.eigenverbrauch, z.netzstrom_ueber_speicher, k["eigenverbrauch"], k["netzstrom_ueber_speicher"])
    assert (k["eigenverbrauch"], k["netzstrom_ueber_speicher"]) == (1.8, 4.9), k
    soll = (1.8, 4.9) if sprengsatz == "gebaut" else (1.4, 5.3)
    assert (z.eigenverbrauch, z.netzstrom_ueber_speicher) == soll


# ── Nachtrag N3 (Funde der sechsten Nachmessung R1–R3) ────────────────────────────────────────────────────────────────────

def _monat(m, ev, gv, netz, pv, netzstrom=None):
    return {"monat": m, "eigenverbrauch_kwh": ev, "gesamtverbrauch_kwh": gv, "netzbezug_kwh": netz,
            "pv_erzeugung_kwh": pv, "netzstrom_ueber_speicher_kwh": netzstrom}


@pytest.mark.parametrize("sprengsatz", ["gebaut", "summe_ev"])
def test_n3_r1_kopf_aus_der_regel_der_monate(monkeypatch, sprengsatz):
    """R1: der Jahr-Kopf nimmt Autarkie und Quote aus derselben Regel wie seine Monate — Lage N0 der Nachmessung 6 (ohne
    Netzlade-Zähler, Kappung): Juni 147 / 375 / 420, Juli 14,7 / 37,5 / 42 ⇒ Monate 0 %, Kopf 0 % (bis dahin Σ EV ÷ Σ GV
    = 43,0 %), EV-Quote höchstens 100 % (bis dahin 229 %). Ein Monat ohne Kappung bleibt bitgleich Σ EV ÷ Σ GV.
    Sprengsatz «summe_ev»: der Zähler ist wieder Σ Eigenverbrauch."""
    from backend.core.berechnungen import ergebnis as E
    from backend.core.berechnungen import verbrauch as V

    if sprengsatz != "gebaut":
        monkeypatch.setattr(E, "autarkie_zaehler_kwh", lambda ev, gv, netz, **_k: ev)
    n0 = [_monat(6, 147.0, 375.0, 420.0, 64.2), _monat(7, 14.7, 37.5, 42.0, 6.42)]
    k = E.falte_zeitraum(n0, 2026)
    if sprengsatz == "gebaut":
        assert k["autarkie_prozent"] == 0.0 and k["autarkie_zaehler_kwh"] == 0.0
    else:
        assert k["autarkie_prozent"] == pytest.approx(161.7 / 412.5 * 100)
    assert k["eigenverbrauch_quote_prozent"] == 100.0
    # Ohne Kappung bitgleich (Rundungsfuge der Monatsantwort): Zähler = Σ Eigenverbrauch.
    normal = [_monat(6, 300.0, 500.01, 200.0, 600.0), _monat(7, 280.0, 479.99, 200.0, 590.0)]
    k2 = E.falte_zeitraum(normal, 2026)
    assert k2["autarkie_zaehler_kwh"] == 580.0 and k2["autarkie_prozent"] == E.quote(580.0, 980.0)
    # Mit Netzlade-Zähler: Eigenverbrauch ÷ Gesamtverbrauch (Regel 2), auch wenn Gesamt − Netzbezug größer ist.
    assert V.autarkie_zaehler_kwh(1.9, 12.5, 14.0, herkunft_bekannt=True) == 1.9
    # Vergleichsjahre (Monatsreihe, 1 Stelle) nach derselben Regel.
    reihe = [{"jahr": 2025, **_monat(6, 147.0, 375.0, 420.0, 64.2), "speicher_netzladung_kwh": None}]
    vj = E.jahr_vergleich_aus(reihe, 2025)
    assert vj["autarkie"] == (0.0 if sprengsatz == "gebaut" else pytest.approx(39.2))


@pytest.mark.parametrize("sprengsatz", ["gebaut", "alt"])
def test_n3_r1_tag_mit_abgabe_ohne_zaehler_gekappt(monkeypatch, sprengsatz):
    """R1 (Verdacht der Nachmessung, `tage_werte._abgabe_und_quoten`): ein Tag mit Abgabe an Dritte, an dem die Kappung greift
    (Netzladung ohne Zähler), nimmt die Autarkie wie der Layer — (Gesamt − Abgabe − Netzbezug) ÷ (Gesamt − Abgabe), nicht
    unter 0; bis dahin Eigenverbrauch ÷ (Eigenverbrauch + Netzbezug) > 0. Sprengsatz «alt»: die Weiche der Kappung fehlt."""
    from types import SimpleNamespace as NS

    from backend.services.energie_profil import tage_werte as TW

    if sprengsatz != "gebaut":
        monkeypatch.setattr(TW, "_kappung_des_tages", lambda b: False)
    b = _tag(8.3, 4.9)
    assert b.autarkie_prozent == 0.0
    _abg, ev, aut, _q = TW._abgabe_und_quoten(b, NS(abgabe_kwh=1.2))
    assert aut == (0.0 if sprengsatz == "gebaut" else pytest.approx(ev / (ev + b.netzbezug_kwh) * 100))


def _n2_tage():
    """Lage N2 der Nachmessung 6 (Funktions-Ebene): Netzladung 10., 15., 20., 30.06. (8,3), Entladung 11., 17., 29.06., 01.07.
    (4,9), Kapazität 12, η 95 %; 16.06. ohne Wert des Zählers."""
    lad = {date(2026, 6, d): 8.3 for d in (10, 15, 20, 30)}
    entl = {date(2026, 6, d) for d in (11, 17, 29)} | {date(2026, 7, 1)}
    tage = [date(2026, 6, 1) + __import__("datetime").timedelta(days=i) for i in range(33)]
    nl = {t: lad.get(t, 0.0) for t in tage if t != date(2026, 6, 16)}
    return tage, nl, {t: _tag(lad.get(t, 0.0), 4.9 if t in entl else 0.0) for t in tage}


@pytest.mark.parametrize("sprengsatz", ["gebaut", "sieben_tage"])
def test_n3_r3_bestand_haengt_nicht_am_fenster(monkeypatch, sprengsatz):
    """R3: derselbe Tag bekommt in jedem Fenster dieselbe Zahl — 29.06. in der Liste ab 01.06. und mit Rückblick ab 10.06.
    (dem Tag, bis zu dem der Loader zurückliest): Netzstrom über den Speicher 4,9 (Netzladung vom 20.06., seither nicht
    entladen). 17.06. nach der Lücke vom 16.06.: 4,9 (die Lücke lässt den Bestand stehen). Sprengsatz «sieben_tage»: die
    Kette beginnt wieder 7 Tage vor dem Tag ⇒ 29.06. ohne Netzstrom."""
    from backend.services.energie_profil import netzstrom_im_speicher as NS

    if sprengsatz != "gebaut":
        echt = NS._beginn
        monkeypatch.setattr(NS, "_beginn", lambda tag, kap, e, fr, erste: max(echt(tag, kap, e, fr, erste),
                                                                              tag - __import__("datetime").timedelta(days=7)))
    tage, nl, bilanzen = _n2_tage()
    liste = NetzstromKette(dict(nl), wirkungsgrad_prozent=95.0, kapazitaet_kwh=12.0, frueheste=tage[0])
    alle = {t: liste.anwenden(t, bilanzen[t]) for t in tage}
    einzeln = NetzstromKette(dict(nl), wirkungsgrad_prozent=95.0, kapazitaet_kwh=12.0, frueheste=date(2026, 6, 10),
                             erster_netzladetag=date(2026, 6, 10))
    einzeln.vorlaufen([(t, bilanzen[t]) for t in tage if date(2026, 6, 10) <= t < date(2026, 6, 29)])
    t29 = einzeln.anwenden(date(2026, 6, 29), bilanzen[date(2026, 6, 29)])
    assert t29 == alle[date(2026, 6, 29)]
    soll = pytest.approx(4.9) if sprengsatz == "gebaut" else 0.0
    assert alle[date(2026, 6, 29)].netzstrom_ueber_speicher_kwh == soll
    assert alle[date(2026, 6, 17)].netzstrom_ueber_speicher_kwh == pytest.approx(4.9)


@pytest.mark.parametrize("sprengsatz", ["gebaut", "monatssummen"])
def test_n3_r2_monat_ohne_abschluss_ist_summe_der_tage(monkeypatch, sprengsatz):
    """R2 (Entscheid Master): der Monat ohne Abschluss nimmt den Netzstrom über den Speicher als Σ der Tages-Teilungen —
    Lage N9 der Nachmessung 6 im Kleinen: Netzladung 8,3 am letzten Tag, keine Entladung danach; die Entladung des Monats
    (PV-Zyklus) ist PV ⇒ Monat Netzstrom 0, Eigenverbrauch = Σ Tage. Sprengsatz «monatssummen»: der Monat teilt seine
    Summen neu (Netzstrom zuerst) ⇒ 0,9 × Tage."""
    from backend.core.berechnungen import tagesbilanz as T

    if sprengsatz != "gebaut":
        echt = T.berechne_verbrauchs_kennzahlen
        monkeypatch.setattr(T, "berechne_verbrauchs_kennzahlen",
                            lambda **k: echt(**{**k, "netzstrom_ueber_speicher_kwh": None}))
    kette = NetzstromKette({date(2026, 6, d): (8.3 if d == 25 else 0.0) for d in range(1, 26)}, wirkungsgrad_prozent=95.0,
                           kapazitaet_kwh=12.0, frueheste=date(2026, 6, 1))
    tage = [kette.anwenden(date(2026, 6, d), _tag(8.3 if d == 25 else 0.0, 0.0 if d == 25 else 0.9)) for d in range(1, 26)]
    m = T.monatsbilanz_aus_tagen(tage)
    summe_ns = sum(t.netzstrom_ueber_speicher_kwh or 0.0 for t in tage)
    assert summe_ns == 0.0
    if sprengsatz == "gebaut":
        assert m.netzstrom_ueber_speicher_kwh == 0.0
        assert m.eigenverbrauch_kwh == pytest.approx(sum(t.eigenverbrauch_kwh for t in tage))
    else:
        assert m.netzstrom_ueber_speicher_kwh == pytest.approx(min(24 * 0.9, 8.3 * 0.95))


@pytest.mark.parametrize("sprengsatz", ["gebaut", "fruehester_beginn"])
def test_n4_kette_je_beginn_fortgesetzt_wie_ab_eigenem_beginn(sprengsatz):
    """Nachtrag N4 (Laufzeit): ``NetzstromKette.bestand_vor`` rechnet je ``(Speicher, Beginn)`` eine Kette und setzt sie für den
    nächsten Tag fort — bitgleich zur Kette ab dem eigenen Beginn jedes Tags (Regel N3 R3), über 600 Zufallslagen mit und ohne
    Kapazität, η 70/95/100 %, aufsteigend angewandt wie in jeder Sicht. Sprengsatz «frühester Beginn» (eine Kette ab dem
    frühesten Beginn der gezeigten Tage, für jeden späteren Tag weiter): ohne Kapazität dieselben Zahlen (alle Tage haben
    denselben Beginn), mit Kapazität nicht — ein früherer Beginn trägt dort einen älteren Bestand weiter."""
    from datetime import timedelta

    from backend.core.berechnungen.speicher_wirtschaftlichkeit import netzstrom_bestand
    from backend.services.energie_profil.netzstrom_im_speicher import _beginn

    rnd = random.Random(4)
    ungleich = {True: 0, False: 0}
    for _lage in range(600):
        d0, n = date(2026, 1, 1), 40
        kap, eta = rnd.choice([None, 3.0, 5.0, 10.0]), rnd.choice([100.0, 95.0, 70.0])
        tage = [d0 + timedelta(days=i) for i in range(n)]
        nl = {t: rnd.choice([0.0, 0.0, 0.0, round(rnd.uniform(0, 8), 2)]) for t in tage}
        entl = {t: round(rnd.uniform(0, 6), 2) for t in tage}
        erste = min((t for t in tage if nl[t] > 0), default=None)
        kette = NetzstromKette(netzladung_je_tag=dict(nl), wirkungsgrad_prozent=eta, kapazitaet_kwh=kap,
                               erster_netzladetag=erste, frueheste=d0)
        eigen = lambda t: _beginn(t, kap, entl.get, d0, erste)  # noqa: E731
        frueh = min(eigen(t) for t in tage)
        for t in tage:
            b = eigen(t) if sprengsatz == "gebaut" else frueh
            soll = netzstrom_bestand(((nl[x], entl[x]) for x in (b + timedelta(days=i) for i in range((t - b).days))),
                                     wirkungsgrad_prozent=eta, kapazitaet_kwh=kap)
            ist = kette.bestand_vor(t)
            ungleich[kap is None] += ist != soll
            kette._entladung[t] = entl[t]          # wie ``anwenden``: die Entladung des Tags kennt die Kette danach
    if sprengsatz == "gebaut":
        assert ungleich == {True: 0, False: 0}, ungleich
    else:
        assert ungleich[True] == 0 and ungleich[False] > 0, ungleich
