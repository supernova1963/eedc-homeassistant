"""B1 — der EINE Fenster-Rechner (`core/berechnungen/fenster.py`), an Handrechnungen geprüft.

Jede Probe rechnet ihr Ergebnis **vor** und vergleicht dann; eine Probe, die
nur „irgendetwas Plausibles" prüft, hält keine Formeländerung auf.

⚠ **Nirgends `== 24`.** Am Ende der Sommerzeit hat ein Tag 23 oder 25 Stunden
(F-6); die Proben benutzen 24 Slots als bequeme Länge, prüfen aber keine.
"""

import pytest

from backend.core.berechnungen.fenster import (
    arbitrage_vorschlag,
    bestes_fenster,
    kosten_profil,
    ueberschuss_bloecke,
    verteile_auf_guenstigste,
)


def _reihe(werte: dict, n: int = 24, default=0.0) -> list:
    """Eine n-Slot-Reihe aus den paar Stunden, die eine Probe wirklich setzt."""
    return [werte.get(h, default) for h in range(n)]


# ── kosten_profil ───────────────────────────────────────────────────────────

def test_kosten_profil_ohne_ueberschuss_ist_der_slot_preis():
    preis = _reihe({0: 30.0, 1: 20.0, 2: 10.0})
    out = kosten_profil(preis, _reihe({}), 1.0)
    assert out[0] == 30.0 and out[1] == 20.0 and out[2] == 10.0


def test_ueberschuss_senkt_die_kosten_auf_null():
    """3 kWh Überschuss und 1 kWh Bedarf ⇒ der Anteil ist gekappt, nicht > 1."""
    preis = _reihe({12: 25.0})
    out = kosten_profil(preis, _reihe({12: 3.0}), 1.0)
    assert out[12] == 0.0


def test_teilweiser_ueberschuss_ergibt_den_mischpreis():
    """1 kWh Überschuss bei 4 kWh Bedarf ⇒ 25 % gratis ⇒ 30 × 0,75 = 22,5."""
    preis = _reihe({9: 30.0})
    out = kosten_profil(preis, _reihe({9: 1.0}), _reihe({9: 4.0}))
    assert out[9] == pytest.approx(22.5)


def test_fehlender_preis_bleibt_none():
    preis = _reihe({0: 10.0})
    preis[5] = None
    out = kosten_profil(preis, _reihe({5: 99.0}), 1.0)
    assert out[5] is None, "ohne Preis gibt es keine Kosten — auch nicht 0 (ADR-002/P4)"


# ── bestes_fenster ──────────────────────────────────────────────────────────

def test_bestes_fenster_findet_den_billigsten_block():
    """Handrechnung: 2-h-Mittel bei 13 = (5+5)/2 = 5, überall sonst ≥ 10."""
    kosten = _reihe({h: 20.0 for h in range(24)})
    kosten[13] = 5.0
    kosten[14] = 5.0
    f = bestes_fenster(kosten, dauer_h=2, ab_h=0)
    assert (f.ab, f.bis) == (13, 15)
    assert f.kosten_cent_kwh == pytest.approx(5.0)
    assert f.delta_vs_jetzt == pytest.approx(5.0 - 20.0)


def test_ab_h_schneidet_die_vergangenheit_weg():
    kosten = _reihe({h: 20.0 for h in range(24)})
    kosten[2] = kosten[3] = 1.0
    kosten[18] = kosten[19] = 4.0
    f = bestes_fenster(kosten, dauer_h=2, ab_h=10)
    assert (f.ab, f.bis) == (18, 20), "das billigere Fenster liegt vor `ab_h`"


def test_frist_schneidet_das_fenster_ab():
    """Die Frist gilt für den **letzten Slot im** Fenster, nicht für seinen Beginn."""
    kosten = _reihe({h: 20.0 for h in range(24)})
    kosten[16] = kosten[17] = 1.0
    kosten[9] = kosten[10] = 9.0
    assert bestes_fenster(kosten, 2, 0, frist_h=17).ab == 16
    # Frist 16: der Block 16–17 ragt über die Frist hinaus und fällt weg
    assert bestes_fenster(kosten, 2, 0, frist_h=16).ab == 9


def test_luecke_in_der_mitte_verhindert_das_fenster_darueber():
    """Ein `None` mitten im billigen Bereich macht den Block unbenutzbar."""
    kosten = _reihe({h: 20.0 for h in range(24)})
    kosten[11] = 1.0
    kosten[12] = None
    kosten[13] = 1.0
    kosten[20] = kosten[21] = 8.0
    f = bestes_fenster(kosten, dauer_h=2, ab_h=0)
    assert (f.ab, f.bis) == (20, 22)


def test_kein_fenster_wenn_zu_wenig_slots_mit_preis_bleiben():
    kosten = [None] * 24
    kosten[23] = 5.0
    assert bestes_fenster(kosten, dauer_h=2, ab_h=0) is None


def test_gleichstand_geht_an_das_fruehere_fenster():
    kosten = _reihe({h: 20.0 for h in range(24)})
    kosten[4] = kosten[5] = kosten[15] = kosten[16] = 3.0
    assert bestes_fenster(kosten, 2, 0).ab == 4


def test_delta_fehlt_wenn_jetzt_keinen_preis_traegt():
    kosten = _reihe({h: 20.0 for h in range(24)})
    kosten[0] = None
    kosten[7] = kosten[8] = 2.0
    f = bestes_fenster(kosten, 2, ab_h=0)
    assert f.ab == 7 and f.delta_vs_jetzt is None


def test_eigenschaft_kein_n_fenster_ist_billiger():
    """Eigenschaftsprobe: das gemeldete Fenster ist **das** Minimum.

    Sie prüft die Aussage der Funktion, nicht ein Beispiel — genau das, was
    eine Handrechnung allein nicht leistet.
    """
    import random

    rng = random.Random(4711)
    for _ in range(200):
        n = rng.randint(6, 30)
        kosten = [None if rng.random() < 0.15 else round(rng.uniform(-5, 60), 2)
                  for _ in range(n)]
        dauer = rng.randint(1, 4)
        f = bestes_fenster(kosten, dauer, ab_h=0)
        alle = [
            sum(kosten[a:a + dauer]) / dauer
            for a in range(0, n - dauer + 1)
            if all(k is not None for k in kosten[a:a + dauer])
        ]
        if not alle:
            assert f is None
        else:
            assert f is not None
            assert f.kosten_cent_kwh == pytest.approx(min(alle), abs=1e-3)


# ── ueberschuss_bloecke ─────────────────────────────────────────────────────

def test_ein_zusammenhaengender_block():
    pv = _reihe({10: 3.0, 11: 5.0, 12: 4.0})
    verbrauch = _reihe({h: 1.0 for h in range(24)})
    bloecke = ueberschuss_bloecke(pv, verbrauch)
    assert len(bloecke) == 1
    b = bloecke[0]
    assert (b.ab, b.bis, b.stunden) == (10, 13, 3)
    assert b.min_kw == pytest.approx(2.0)          # 3−1
    assert b.summe_kwh == pytest.approx(2.0 + 4.0 + 3.0)


def test_zwei_bloecke_mit_einer_luecke():
    pv = _reihe({9: 2.0, 10: 2.0, 11: 0.5, 12: 3.0})
    verbrauch = _reihe({h: 1.0 for h in range(24)})
    bloecke = ueberschuss_bloecke(pv, verbrauch)
    assert [(b.ab, b.bis) for b in bloecke] == [(9, 11), (12, 13)]


def test_kein_ueberschuss_gibt_keine_bloecke():
    assert ueberschuss_bloecke(_reihe({}), _reihe({h: 1.0 for h in range(24)})) == []


def test_block_am_ende_der_reihe_wird_geschlossen():
    pv = _reihe({22: 2.0, 23: 2.0})
    verbrauch = _reihe({h: 1.0 for h in range(24)})
    assert [(b.ab, b.bis) for b in ueberschuss_bloecke(pv, verbrauch)] == [(22, 24)]


# ── verteile_auf_guenstigste (P7) ───────────────────────────────────────────

def test_verteilung_schiebt_die_menge_in_die_billigen_stunden():
    """Handrechnung: 3 Stunden × 2 kWh; Preise 30/30/10 innerhalb der Heizzeit.

    Alt: 2×30 + 2×30 + 2×10 = 140 ct. Das Stundenmaximum ist 2 kWh, also
    passen in die billigste Stunde 2 kWh, dann in die nächstbillige usw. —
    die 6 kWh belegen 10, 30, 30 ⇒ 140. Erst eine echte Spreizung bewegt
    etwas; deshalb die zweite Probe darunter.
    """
    kosten = _reihe({6: 30.0, 7: 30.0, 8: 10.0})
    menge = _reihe({6: 2.0, 7: 2.0, 8: 2.0})
    v = verteile_auf_guenstigste(kosten, menge, [6, 7, 8])
    assert v.kosten_alt_cent == pytest.approx(140.0)
    assert v.kosten_neu_cent == pytest.approx(140.0)
    assert v.ersparnis_cent == pytest.approx(0.0)


def test_verteilung_spart_wenn_das_profil_spitzen_hat():
    """Profil 4/1/1 kWh bei Preisen 30/30/10 ⇒ alt 4×30+1×30+1×10 = 160.

    Neu: 6 kWh in die billigsten Stunden, je höchstens 4 (das
    Stundenmaximum): 4 × 10 + 2 × 30 = 100 ⇒ 60 ct Ersparnis.
    """
    kosten = _reihe({6: 30.0, 7: 30.0, 8: 10.0})
    menge = _reihe({6: 4.0, 7: 1.0, 8: 1.0})
    v = verteile_auf_guenstigste(kosten, menge, [6, 7, 8])
    assert v.kosten_alt_cent == pytest.approx(160.0)
    assert v.kosten_neu_cent == pytest.approx(100.0)
    assert v.ersparnis_cent == pytest.approx(60.0)
    assert v.stunden == (6, 8)


def test_verteilung_ohne_benutzbare_stunde_ist_none():
    kosten = [None] * 24
    assert verteile_auf_guenstigste(kosten, _reihe({}), [6, 7]) is None


def test_verteilung_ignoriert_stunden_ausserhalb_der_erlaubten_menge():
    """Eine billige Stunde außerhalb der Heizzeit zieht die Menge nicht an sich."""
    kosten = _reihe({6: 30.0, 7: 30.0, 3: 1.0})
    menge = _reihe({6: 2.0, 7: 2.0})
    v = verteile_auf_guenstigste(kosten, menge, [6, 7])
    assert 3 not in v.stunden


# ── arbitrage_vorschlag (P3) ────────────────────────────────────────────────

def test_arbitrage_laedt_billig_und_ersetzt_teures_defizit():
    """Handrechnung: laden bei 10 ct mit η = 90 % ⇒ 11,11 ct je nutzbare kWh;
    ersetzt 3 kWh Defizit bei 40 ct ⇒ 3 × (40 − 11,11) = 86,7 ct."""
    kosten = _reihe({h: 25.0 for h in range(24)})
    kosten[3] = 10.0
    kosten[18] = 40.0
    guenstig = _reihe({3: True}, default=False)
    defizit = _reihe({18: 3.0})
    a = arbitrage_vorschlag(kosten, defizit, frei_kwh=5.0,
                            wirkungsgrad_prozent=90.0, guenstig=guenstig)
    assert a.menge_kwh == pytest.approx(3.0)
    assert a.lade_stunden == (3,)
    assert a.ersparnis_cent == pytest.approx(3 * (40.0 - 10.0 / 0.9), abs=0.15)


def test_arbitrage_kappt_an_der_freien_kapazitaet():
    kosten = _reihe({h: 25.0 for h in range(24)})
    kosten[3] = 5.0
    kosten[18] = 50.0
    a = arbitrage_vorschlag(kosten, _reihe({18: 9.0}), frei_kwh=2.0,
                            wirkungsgrad_prozent=95.0,
                            guenstig=_reihe({3: True}, default=False))
    assert a.menge_kwh == pytest.approx(2.0)


def test_arbitrage_ohne_gewinn_ist_none():
    """Spanne kleiner als der Wirkungsgradverlust ⇒ kein Vorschlag, keine 0."""
    kosten = _reihe({h: 25.0 for h in range(24)})
    kosten[3] = 24.0
    kosten[18] = 25.0
    a = arbitrage_vorschlag(kosten, _reihe({18: 5.0}), frei_kwh=5.0,
                            wirkungsgrad_prozent=80.0,
                            guenstig=_reihe({3: True}, default=False))
    assert a is None


def test_arbitrage_ohne_platz_ist_none():
    kosten = _reihe({3: 1.0, 18: 50.0})
    assert arbitrage_vorschlag(kosten, _reihe({18: 5.0}), 0.0, 90.0,
                               _reihe({3: True}, default=False)) is None


def test_arbitrage_laedt_nicht_nach_dem_bedarf():
    """Die günstige Stunde liegt NACH dem Defizit ⇒ sie hilft ihm nicht."""
    kosten = _reihe({h: 25.0 for h in range(24)})
    kosten[20] = 1.0
    kosten[8] = 50.0
    a = arbitrage_vorschlag(kosten, _reihe({8: 4.0}), 5.0, 90.0,
                            _reihe({20: True}, default=False))
    assert a is None


def _paarung_gegenprobe(kosten, defizit, frei_kwh, eta_prozent, guenstig, ab_h, *, lesart):
    """Gegenprobe zu N-860: zwei Paarungen, die NICHT die Regel sind — nur Menge und Ersparnis (gerundet wie das Produkt).

    ``"alt"``: die Schleife bis 10.12.2026 (ein gemeinsamer Zeiger über die Ladestunden; lag die billigste nach dem Bedarf,
    fiel der Bedarf aus). ``"A"``: je Bedarf die billigste günstige Stunde davor, aber nach Bedarfs-PREIS gefüllt statt nach
    Spanne (die zurückgenommene Lesart)."""
    eta = eta_prozent / 100.0
    lade = sorted((h for h in range(ab_h, len(kosten)) if kosten[h] is not None and guenstig[h]),
                  key=lambda h: (kosten[h], h))
    entlade = sorted((h for h in range(min(lade) + 1, len(kosten)) if kosten[h] is not None and defizit[h] > 0),
                     key=lambda h: (-kosten[h], h))
    geladen = ersparnis = 0.0
    i = 0
    for h in entlade:
        if frei_kwh - geladen <= 1e-9:
            break
        if lesart == "alt":
            if i >= len(lade):
                break
            if lade[i] >= h:
                i += 1
                continue
            lade_h = lade[i]
        else:
            lade_h = next((k for k in lade if k < h), None)
            if lade_h is None:
                continue
        spanne = kosten[h] - kosten[lade_h] / eta
        if spanne <= 0:
            if lesart == "alt":
                break
            continue
        menge = min(defizit[h], frei_kwh - geladen)
        geladen += menge
        ersparnis += menge * spanne
    return round(geladen, 2), round(ersparnis, 1)


def test_arbitrage_n860_je_bedarf_die_billigste_stunde_davor_gefuellt_nach_spanne():
    """N-860, Regel C (Gernot 10.12.2026). Register-Lage: 48 Slots zu 30 ct; günstig heute Slots 15–16 zu 10 ct; Defizit je
    2 kWh in den Slots 19/20/21 zu 40/38/36 ct; frei 10 kWh, η 90 %, ab Slot 15; günstig morgen Slots 36–37 zu 12 bzw. 8 ct.
    Handrechnung: die Slots von morgen liegen NACH den Abend-Slots und helfen ihnen nicht; jeder lädt bei 10 ct ⇒ 11,11 ct je
    kWh; 2 × (28,89 + 26,89 + 24,89) = 161,33 ct, 6,0 kWh — gleich, ob morgen 12 oder 8 ct kostet.

    Kapazitäts-Lage (frei 2 kWh, η 100 %): günstig Slot 2 zu 30 ct, Slots 5/6 zu 10 ct; Bedarf Slot 4 (1 kWh, 40 ct) und
    Slot 10 (2 kWh, 30 ct). Spannen: Slot 4 mit Slot 2 = 10 ct, Slot 10 mit Slot 5 = 20 ct ⇒ Slot 10 zuerst, 2 kWh × 20 =
    40 ct. Gegenproben im selben Test: die alte Schleife fällt in der Register-Lage auf 2,0 kWh / 49,8 ct, die Lesart A
    (nach Bedarfs-Preis gefüllt) in der Kapazitäts-Lage auf 30 ct."""
    def register(morgen_cent):
        k = [30.0] * 48
        k[15] = k[16] = 10.0
        k[19], k[20], k[21] = 40.0, 38.0, 36.0
        k[36] = k[37] = morgen_cent
        d = [0.0] * 48
        d[19] = d[20] = d[21] = 2.0
        return k, d, 10.0, 90.0, [h in (15, 16, 36, 37) for h in range(48)], 15

    for morgen_cent in (12.0, 8.0):
        a = arbitrage_vorschlag(*register(morgen_cent))
        assert (a.menge_kwh, a.ersparnis_cent, a.lade_stunden) == (6.0, 161.3, (15,)), morgen_cent

    k = [30.0] * 12
    k[4], k[5], k[6] = 40.0, 10.0, 10.0
    kapazitaet = (k, _reihe({4: 1.0, 10: 2.0}, n=12), 2.0, 100.0, _reihe({2: True, 5: True, 6: True}, n=12, default=False), 0)
    a = arbitrage_vorschlag(*kapazitaet)
    assert (a.menge_kwh, a.ersparnis_cent, a.lade_stunden) == (2.0, 40.0, (5,))

    # Gegenproben: alte Schleife und Lesart A — beide fielen an diesen Proben durch.
    assert _paarung_gegenprobe(*register(12.0), lesart="alt") == (6.0, 161.3)
    assert _paarung_gegenprobe(*register(8.0), lesart="alt") == (2.0, 49.8)
    assert _paarung_gegenprobe(*register(8.0), lesart="A") == (6.0, 161.3)
    assert _paarung_gegenprobe(*kapazitaet, lesart="A") == (2.0, 30.0)


def test_arbitrage_gleiche_spanne_frueherer_bedarf_zuerst_und_unrentables_paar_beendet_nichts():
    """Reihenfolge bei gleicher Spanne (Docstring): die frühere Defizitstunde zuerst — Slot 8 (40 ct) lädt bei Slot 3
    (10 ct), Slot 12 (35 ct) bei Slot 10 (5 ct), η 100 %: beide Spannen 30 ct; frei 1 kWh ⇒ Slot 8 bekommt den Platz,
    geladen wird bei Slot 3 (umgekehrt stünde dort Slot 10). Ein Paar mit Spanne ≤ 0 wird nicht
    gebildet und hält die übrigen nicht auf: günstig Slot 5 zu 39 ct und Slot 10 zu 5 ct, η 90 %; Bedarf Slot 8 zu 40 ct (nur
    Slot 5 davor: 40 − 43,33 < 0) und Slot 12 zu 30 ct (Slot 10 davor: 30 − 5,56 = 24,44 ct). Gegenprobe: die alte Schleife
    brach am ersten unrentablen Paar ab — kein Vorschlag."""
    k = [20.0] * 24
    k[3], k[8], k[10], k[12] = 10.0, 40.0, 5.0, 35.0
    a = arbitrage_vorschlag(k, _reihe({8: 1.0, 12: 1.0}), 1.0, 100.0, _reihe({3: True, 10: True}, default=False))
    assert (a.menge_kwh, a.ersparnis_cent, a.lade_stunden) == (1.0, 30.0, (3,))

    k = [30.0] * 24
    k[5], k[10], k[8], k[12] = 39.0, 5.0, 40.0, 30.0
    eingang = (k, _reihe({8: 1.0, 12: 1.0}), 5.0, 90.0, _reihe({5: True, 10: True}, default=False), 0)
    a = arbitrage_vorschlag(*eingang)
    assert (a.menge_kwh, a.ersparnis_cent, a.lade_stunden) == (1.0, 24.4, (10,))
    assert _paarung_gegenprobe(*eingang, lesart="alt") == (0.0, 0.0)


# ── Die Geräte-Fenster teilen den Überschuss (10.12.2026) ───────────────────

def test_verteilung_nennt_die_zugeteilte_menge_und_das_heizfenster_nimmt_nur_die_mehrmenge():
    """Handrechnung: Profil 1,5/1,5/1,0 kWh um Slot 5–7 und 0,2 kWh in Slot 10/11; Slot 10/11 kosten 0 (Überschuss).

    Σ 4,4 kWh, höchstens 1,5 je Stunde ⇒ 1,5 in Slot 10, 1,5 in Slot 11, der Rest 1,4 in Slot 5 (25 ct).
    Das Heizfenster nimmt vom Überschuss nur, was über dem Profil der Stunde liegt — das Profil steckt schon im
    Verbrauch, aus dem der Überschuss entstand: Slot 10 min(3,0; 1,5 − 0,2) = 1,3 ⇒ Rest 1,7; Slot 11 min(1,0; 1,3)
    = 1,0 ⇒ Rest 0; Slot 5 hat keinen Überschuss. Gegenprobe im selben Test: die volle Menge abzuziehen gäbe in
    Slot 10 einen Rest von 1,5 — die Zusicherung 1,7 wäre rot."""
    from backend.core.berechnungen.fenster import ueberschuss_nach_verteilung

    kosten = _reihe({5: 25.0, 6: 25.0, 7: 25.0, 10: 0.0, 11: 0.0}, default=None)
    profil = _reihe({5: 1.5, 6: 1.5, 7: 1.0, 10: 0.2, 11: 0.2})
    v = verteile_auf_guenstigste(kosten, profil, [5, 6, 7, 10, 11])
    assert v.stunden == (5, 10, 11)
    assert v.mengen == pytest.approx((1.4, 1.5, 1.5))
    assert sum(v.mengen) == pytest.approx(4.4)

    ueberschuss = _reihe({10: 3.0, 11: 1.0})
    rest = ueberschuss_nach_verteilung(ueberschuss, profil, v)
    assert rest[10] == pytest.approx(1.7) and rest[11] == 0.0 and rest[5] == 0.0
    assert ueberschuss == _reihe({10: 3.0, 11: 1.0}), "die übergebene Reihe bleibt unverändert"
    # Gegenprobe: ohne das Profil (= die volle zugeteilte Menge abgezogen) bliebe in Slot 10 nur 1,5.
    voll = ueberschuss_nach_verteilung(ueberschuss, [0.0] * 24, v)
    assert voll[10] == pytest.approx(1.5) and voll[10] != pytest.approx(rest[10])


def test_ein_fenster_mit_dauer_nimmt_je_slot_menge_durch_dauer_und_die_schwelle_greift_nur_beim_abzug():
    """3 kWh in 2 Stunden ⇒ 1,5 je Slot: Slot 9 (0,5) wird 0, Slot 10 (3,5) wird 2,0; Slots außerhalb bleiben —
    auch ein winziger Rest von 0,00004 kWh, den kein Fenster berührt (die Schwelle gilt nur, wo eben abgezogen wurde).

    Schwelle (Gernot 10.12.2026): aus 3,5 − 1,3 − 0,7 − 1,5 bleibt in Gleitkomma 2,2e-16 — ohne Schwelle zählte die
    Stunde ohne Preis noch als Überschuss. Gegenprobe im selben Test: die reine Subtraktion lässt den Rest stehen."""
    from backend.core.berechnungen.fenster import Fenster, REST_SCHWELLE_KWH, ueberschuss_nach_fenster

    ueberschuss = _reihe({9: 0.5, 10: 3.5, 12: 3.5, 20: 0.00004})
    rest = ueberschuss_nach_fenster(ueberschuss, Fenster(ab=9, bis=11, kosten_cent_kwh=0.0), 3.0, 2)
    assert rest[9] == 0.0 and rest[10] == pytest.approx(2.0)
    assert rest[12] == 3.5 and rest[20] == 0.00004
    assert ueberschuss[10] == 3.5, "die übergebene Reihe bleibt unverändert"

    for menge in (1.3, 0.7, 1.5):
        rest = ueberschuss_nach_fenster(rest, Fenster(ab=12, bis=13, kosten_cent_kwh=0.0), menge, 1)
    assert rest[12] == 0.0
    assert 0 < 3.5 - 1.3 - 0.7 - 1.5 < REST_SCHWELLE_KWH, "ohne Schwelle bliebe ein Gleitkomma-Rest stehen"


def test_erhaltung_an_einer_festen_reihe():
    """Lage der Golden-Master-Fälle «ganz» (Überschuss 0,5 · 1,5 · 3,5 · 4,5 · 4,5 · 3,5 · 2,5 · 0,5 in Slot 8 … 15):
    Warmwasser 3 kWh/2 h ab Slot 9, Heizfenster mit fünf Stunden zu je 1,5 kWh über einem Profil von 0,2 kWh, zwei
    Verbraucher je 5 kWh/2 h. Je Slot ist die Summe der Entnahmen nie größer als der Überschuss, und jede Entnahme ist
    ``min(Rest vorher; Bedarf)``."""
    from backend.core.berechnungen.fenster import Fenster, Verteilung, ueberschuss_nach_fenster, ueberschuss_nach_verteilung

    ueberschuss = _reihe({8: 0.5, 9: 1.5, 10: 3.5, 11: 4.5, 12: 4.5, 13: 3.5, 14: 2.5, 15: 0.5})
    profil = _reihe({h: 0.2 for h in range(5, 24)})
    entnahme = [0.0] * 24
    rest = list(ueberschuss)

    def _fenster(ab, menge):
        nonlocal rest
        neu = ueberschuss_nach_fenster(rest, Fenster(ab=ab, bis=ab + 2, kosten_cent_kwh=0.0), menge, 2)
        for h in (ab, ab + 1):
            entnahme[h] += min(rest[h], menge / 2)
        rest = neu

    _fenster(9, 3.0)
    heiz = Verteilung(stunden=(10, 11, 12, 13, 14), kosten_alt_cent=0.0, kosten_neu_cent=0.0, ersparnis_cent=0.0,
                      mengen=(1.5,) * 5)
    neu = ueberschuss_nach_verteilung(rest, profil, heiz)
    for h in heiz.stunden:
        entnahme[h] += min(rest[h], 1.5 - 0.2)
    rest = neu
    _fenster(11, 5.0)
    _fenster(12, 5.0)
    assert all(entnahme[h] <= ueberschuss[h] + 1e-9 for h in range(24))
    assert sum(entnahme) == pytest.approx(sum(ueberschuss) - sum(rest))
    assert min(rest) >= 0.0
