"""K2 — der gemessene Zweig verdrängt den abgeleiteten, je Gerät (10.09.2026) — **seit N-845 (7.12.2026) nur noch für
die Betriebsart, die ein Zähler misst**: der Zähler ersetzt seine Betriebsart, die Ableitung bleibt (Klasse
``TestN845ZaehlerErsetztSeineBetriebsart`` unten; Erwartungswerte mit dem Taschenrechner aus der Regel). Die älteren
Proben unten bleiben gültig: dort misst jedes Gerät alle Betriebsarten, die der Split trägt (Warmwasser 0).

⛔ **Warum es diese Datei gibt: ein Sprengsatz, der still geblieben ist.** Beim
Bau des Monats-Verlaufs (Konzept Wärme/Klima §8, Bauschnitt 4) wurde die
Zusammenführung beider Tages-Zweige aus ``get_tag_detail`` in den Layer gezogen
(``core/berechnungen/tages_stapel.py``). Zur Probe wurde die Verdrängung
abgeschaltet — **der ganze Testbaum blieb grün** (4635 Proben, gemessen).

Damit war belegt: Die Invariante **K2** (SOLL §6.1/F4 — *„Ein einziger
zugeordneter Zähler schaltet das Gerät ganz auf den gemessenen Weg und
**verdrängt** die abgeleitete Aufteilung"*) war an **keiner** Stelle
festgehalten, obwohl der Code sie seit #263 erfüllt und ``ModusStromZeile``
im Docstring wörtlich sagt, was ohne sie passiert: *„sonst stünde dieselbe
Menge zweimal in derselben Zeile."*

⚠ **Der grüne Lauf war der Befund, nicht der Beweis** — dieselbe Lehre wie am
10.09. bei der Jahres-Faltung (N-427).

**Warum die Probe auf der reinen Funktion sitzt und nicht auf der Route:** Die
Regel hat seit Bauschnitt 4 **zwei** Aufrufer — die Tages-Route und den
Bereichs-Leser des Monats-Verlaufs. Eine Probe an einer der beiden Sichten
ließe die andere ungeprüft.

Schwesterdateien: ``test_263_t3_gemessene_betriebsart_tag.py`` (derselbe Vorrang
am Tages-Einstieg), ``test_waerme_verlauf_bereichs_leser.py`` (der zweite
Aufrufer), ``test_tages_wirkungsgrad_und_finanz_rundung.py`` (dieselbe Sicht).
"""

from datetime import date

import pytest

from backend.core.berechnungen.modus_split import ModusSplit
from backend.core.berechnungen.tages_stapel import falte_tages_stapel
from backend.core.betriebsmodus import HEIZEN, KUEHLEN

DATUM = date(2026, 8, 15)


class _Investition:
    """Minimal-Attrappe — die Faltung fragt nur die Zeitfilterung."""

    def __init__(self, aktiv: bool = True):
        self._aktiv = aktiv

    def ist_aktiv_an(self, _datum) -> bool:
        return self._aktiv


@pytest.fixture
def geraet():
    return {"7": _Investition()}


def _gemessen(heizen: float, kuehlen: float) -> dict[str, dict[str, float]]:
    return {
        "7": {
            "betriebsart_strom_heizen_kwh": heizen,
            "betriebsart_strom_kuehlen_kwh": kuehlen,
        }
    }


def _abgeleitet(heizen: float, kuehlen: float, bezug: float) -> dict[str, ModusSplit]:
    return {
        "7": ModusSplit(
            kwh_je_modus={HEIZEN: heizen, KUEHLEN: kuehlen},
            abdeckung_h=24.0,
            bezug_kwh=bezug,
        )
    }


class TestK2VerdraengungJeGeraet:
    def test_ein_geraet_mit_beiden_zweigen_zaehlt_nur_einmal(self, geraet):
        """**Der Fall, den kein Test kannte.**

        Dasselbe Gerät liefert Betriebsart-Zähler **und** eine Modus-Spur — was
        eintritt, sobald jemand zu seinen Riemann-Zählern auch einen
        Betriebsmodus-Sensor zuordnet. Ohne K2 stünden 8 + 8 = 16 kWh Heizen
        unter einer Bezugsmenge von 10 kWh: eine Teilmenge, die größer ist als
        ihr Ganzes.
        """
        stapel = falte_tages_stapel(
            _gemessen(heizen=8.0, kuehlen=1.0),
            {"7": 10.0},
            _abgeleitet(heizen=8.0, kuehlen=1.0, bezug=10.0),
            geraet,
            DATUM,
        )

        assert stapel.heizen_kwh == 8.0
        assert stapel.kuehlen_kwh == 1.0
        assert stapel.bezug_kwh == 10.0, "die Bezugsmenge zählt einmal, nicht doppelt"
        assert stapel.hat_gemessen is True

    def test_die_teilmenge_bleibt_kleiner_als_ihr_ganzes(self, geraet):
        """Die Invariante ausgesprochen — sie ist der Grund für K2."""
        stapel = falte_tages_stapel(
            _gemessen(heizen=8.0, kuehlen=1.0),
            {"7": 10.0},
            _abgeleitet(heizen=8.0, kuehlen=1.0, bezug=10.0),
            geraet,
            DATUM,
        )
        summe = (
            stapel.heizen_kwh + stapel.kuehlen_kwh + stapel.warmwasser_kwh
            + stapel.lueften_kwh + stapel.entfeuchten_kwh
            + stapel.nicht_aufgeteilt_kwh
        )
        assert summe == pytest.approx(stapel.bezug_kwh)

    def test_verdraengt_wird_JE_GERAET_nicht_je_anlage(self):
        """⭐ **Die Trennlinie, an der die Regel hängt.**

        Eine Klimaanlage mit Betriebsart-Zählern und eine Wärmepumpe ohne
        dürfen nebeneinander stehen — das zweite Gerät behält seinen
        abgeleiteten Split. Eine Verdrängung „je Anlage" hätte es stumm
        gemacht.
        """
        stapel = falte_tages_stapel(
            _gemessen(heizen=8.0, kuehlen=1.0),
            {"7": 10.0},
            {
                "7": _abgeleitet(8.0, 1.0, 10.0)["7"],
                "9": ModusSplit(
                    kwh_je_modus={HEIZEN: 4.0}, abdeckung_h=24.0, bezug_kwh=5.0
                ),
            },
            {"7": _Investition(), "9": _Investition()},
            DATUM,
        )

        assert stapel.heizen_kwh == 12.0, "8 gemessen (Gerät 7) + 4 abgeleitet (Gerät 9)"
        assert stapel.bezug_kwh == 15.0
        assert stapel.hat_gemessen is True

    def test_ohne_gemessenen_zweig_traegt_der_abgeleitete_allein(self, geraet):
        stapel = falte_tages_stapel(
            {}, {}, _abgeleitet(heizen=6.0, kuehlen=0.0, bezug=8.0), geraet, DATUM,
        )
        assert stapel.heizen_kwh == 6.0
        assert stapel.nicht_aufgeteilt_kwh == 2.0
        assert stapel.hat_gemessen is False
        assert stapel.hat_split is True


class TestGrenzenDieMitgewandertSind:
    """Was die Route vorher tat und weiter tun muss."""

    def test_ein_geraet_ohne_tages_bezug_wird_ganz_ausgelassen(self, geraet):
        """Ohne Bezug gibt es nichts, wovon die Teilmenge eine Teilmenge wäre."""
        stapel = falte_tages_stapel(
            _gemessen(heizen=8.0, kuehlen=1.0), {}, {}, geraet, DATUM,
        )
        assert stapel.ist_leer

    def test_teilmenge_groesser_als_bezug_wird_ausgelassen_statt_gekappt(self, geraet):
        """⚠ Eine stille Kappung machte aus einem Widerspruch eine plausible
        Zahl — deshalb fällt das Gerät **ganz** heraus."""
        stapel = falte_tages_stapel(
            _gemessen(heizen=20.0, kuehlen=0.0), {"7": 10.0}, {}, geraet, DATUM,
        )
        assert stapel.ist_leer

    def test_ein_am_tag_inaktives_geraet_zaehlt_nicht(self):
        stapel = falte_tages_stapel(
            _gemessen(heizen=8.0, kuehlen=1.0),
            {"7": 10.0},
            _abgeleitet(8.0, 1.0, 10.0),
            {"7": _Investition(aktiv=False)},
            DATUM,
        )
        assert stapel.ist_leer

    def test_abdeckung_wird_ueber_geraete_gedeckelt_nicht_summiert(self):
        """W-17 (dietmar1968, T89667 #210): zwei Geräte mit je 18 Stunden
        ergeben nicht 36 Stunden Erkenntnis — ein Tag hat 24."""
        stapel = falte_tages_stapel(
            {}, {},
            {
                "7": ModusSplit(kwh_je_modus={HEIZEN: 4.0}, abdeckung_h=18.0, bezug_kwh=5.0),
                "9": ModusSplit(kwh_je_modus={HEIZEN: 4.0}, abdeckung_h=18.0, bezug_kwh=5.0),
            },
            {"7": _Investition(), "9": _Investition()},
            DATUM,
        )
        assert stapel.abdeckung_h <= 24.0


# ── N-845: «Der Zähler ersetzt seine Betriebsart, die Ableitung bleibt» (Gegenentwurf Punkt 1–3, F3/F4/F9) ──────────

class TestN845ZaehlerErsetztSeineBetriebsart:
    """Pure Layer-Proben, keine Testwelt. Zahlen von Hand: Strom S, abgeleitet H/WW/K (Strom × Anteil), Zähler Z."""

    def test_v4_kuehl_zaehler_neben_dem_modus(self):
        """Die Lage des Melders (Luft-Wasser, ein Stromzähler, Modus, «Strom Kühlbetrieb»): Kühlen = Zähler 4, Heizen
        und Warmwasser = dieselben Zahlen wie ohne Zähler (700/200), Rest = 1000 − 4 − 900 = 96. Bis N-845: 0/0/4."""
        from backend.core.berechnungen.betriebsart_gemessen import modus_strom_zeile

        z = modus_strom_zeile({"stromverbrauch_kwh": 1000.0, "modus_abdeckung_h": 700.0,
                               "modus_strom_heizen_kwh": 700.0, "modus_strom_warmwasser_kwh": 200.0,
                               "modus_strom_kuehlen_kwh": 5.0, "betriebsart_strom_kuehlen_kwh": 4.0})
        assert (z.heizen_kwh, z.warmwasser_kwh, z.kuehlen_kwh) == (700.0, 200.0, 4.0)
        assert z.gemessen is True and z.gemessene_modi == frozenset({KUEHLEN})
        assert z.abdeckung_h == 700.0
        assert z.gemessene_summe_kwh == 4.0, "W7: die Menge liest nur den Zähler, nie die Ableitung daneben"
        assert z.funktionsfremd_kwh == 4.0 and z.funktionsfremd_gemessen_kwh == 4.0

    def test_winter_mit_kuehl_zaehler_null_ist_die_ableitung_von_heute(self):
        """W1 der Gegenprüfung: Strom 1,3, Modus 95 % Heizen / 5 % Kühlen, Kühl-Zähler 0,0 ⇒ Heizen 1,3 × 0,95 = 1,235
        (wie ohne Zähler), Kühlen 0,0 (Zähler). Keine Umnormierung (die ergäbe 1,300)."""
        from backend.core.berechnungen.betriebsart_gemessen import modus_strom_zeile

        ohne = modus_strom_zeile({"stromverbrauch_kwh": 1.3, "modus_strom_heizen_kwh": 1.3 * 0.95,
                                  "modus_strom_kuehlen_kwh": 1.3 * 0.05})
        mit = modus_strom_zeile({"stromverbrauch_kwh": 1.3, "modus_strom_heizen_kwh": 1.3 * 0.95,
                                 "modus_strom_kuehlen_kwh": 1.3 * 0.05, "betriebsart_strom_kuehlen_kwh": 0.0})
        assert mit.heizen_kwh == pytest.approx(1.235) == ohne.heizen_kwh
        assert mit.kuehlen_kwh == 0.0 and ohne.kuehlen_kwh == pytest.approx(0.065)

    def test_deckel_kuerzt_die_ableitung_anteilig_und_nie_den_zaehler(self):
        """F3: S = 1000, H 800 / WW 150 abgeleitet, Kühl-Zähler 100 ⇒ frei 900 < 950 ⇒ H = 800 · 900/950 = 757,89…,
        WW = 150 · 900/950 = 142,10…; Zähler 100 bleibt; Σ = 1000. Gegenprobe: Zähler 50 ⇒ frei 950 ⇒ nichts gekürzt."""
        from backend.core.berechnungen.betriebsart_gemessen import modus_strom_zeile

        basis = {"stromverbrauch_kwh": 1000.0, "modus_strom_heizen_kwh": 800.0, "modus_strom_warmwasser_kwh": 150.0}
        z = modus_strom_zeile({**basis, "betriebsart_strom_kuehlen_kwh": 100.0})
        assert z.heizen_kwh == pytest.approx(800.0 * 900.0 / 950.0)
        assert z.warmwasser_kwh == pytest.approx(150.0 * 900.0 / 950.0)
        assert z.kuehlen_kwh == 100.0
        assert z.heizen_kwh + z.warmwasser_kwh + z.kuehlen_kwh == pytest.approx(1000.0)
        g = modus_strom_zeile({**basis, "betriebsart_strom_kuehlen_kwh": 50.0})
        assert (g.heizen_kwh, g.warmwasser_kwh, g.kuehlen_kwh) == (800.0, 150.0, 50.0)

    def test_zaehler_allein_ueber_dem_strom_ist_das_bisherige_verhalten(self):
        """F3/Punkt 1 e: S = 10, H 8 abgeleitet. Zähler 10,6 > 10 + 0,5 ⇒ wie bisher nur der Zähler (H 0). Grenze:
        Zähler 10,4 ≤ 10,5 ⇒ Deckel, frei max(0, 10 − 10,4) = 0 ⇒ H 0; Zähler 9 ⇒ frei 1 ⇒ H 8 · 1/8 = 1."""
        from backend.core.berechnungen.betriebsart_gemessen import modus_strom_zeile

        basis = {"stromverbrauch_kwh": 10.0, "modus_strom_heizen_kwh": 8.0}
        assert modus_strom_zeile({**basis, "betriebsart_strom_kuehlen_kwh": 10.6}).heizen_kwh == 0.0
        assert modus_strom_zeile({**basis, "betriebsart_strom_kuehlen_kwh": 10.4}).heizen_kwh == 0.0
        assert modus_strom_zeile({**basis, "betriebsart_strom_kuehlen_kwh": 9.0}).heizen_kwh == pytest.approx(1.0)
        # der Strom des Aufrufers geht vor der Menge der Zeile (Tag: Tagesstrom des Geräts)
        assert modus_strom_zeile({**basis, "betriebsart_strom_kuehlen_kwh": 9.0},
                                 strom_kwh=20.0).heizen_kwh == 8.0

    def test_summanden_tor_n766_bleibt(self):
        """F4: getrennte Strommessung + Modus OHNE Betriebsart-Zähler (W6) — die Summanden sind keine Zähler, die
        Ableitung bleibt ganz (Kühlen 100). MIT Kühl-Zähler zählen sie (V6): H 750 / WW 200 / K Zähler 60."""
        from backend.core.berechnungen.betriebsart_gemessen import modus_strom_zeile

        w6 = {"strom_heizen_kwh": 750.0, "strom_warmwasser_kwh": 200.0, "modus_abdeckung_h": 600.0,
              "modus_strom_heizen_kwh": 700.0, "modus_strom_warmwasser_kwh": 150.0, "modus_strom_kuehlen_kwh": 100.0}
        z = modus_strom_zeile(w6, summanden_zaehlen=True)
        assert z.gemessen is False and (z.heizen_kwh, z.warmwasser_kwh, z.kuehlen_kwh) == (700.0, 150.0, 100.0)
        v6 = modus_strom_zeile({**w6, "betriebsart_strom_kuehlen_kwh": 60.0}, summanden_zaehlen=True)
        assert v6.gemessene_modi == frozenset({HEIZEN, KUEHLEN, "warmwasser"})
        assert (v6.heizen_kwh, v6.warmwasser_kwh, v6.kuehlen_kwh) == (750.0, 200.0, 60.0)

    def test_nenner_abzug_f9(self):
        """F9: Stufe «fein» zieht nur den GEMESSENEN funktionsfremden Teil ab, sonst die ganze Menge. V5-Lage (Heizen-
        Zähler 300, Kühlen abgeleitet 120, S 1000): fein ⇒ 0, gesamt ⇒ 120. V6 (Kühl-Zähler 60): fein ⇒ 60 wie bisher."""
        from backend.core.berechnungen.betriebsart_gemessen import funktionsfremd_abzug_kwh, modus_strom_zeile

        v5 = modus_strom_zeile({"stromverbrauch_kwh": 1000.0, "modus_strom_heizen_kwh": 500.0,
                                "modus_strom_kuehlen_kwh": 120.0, "betriebsart_strom_heizen_kwh": 300.0})
        assert (v5.heizen_kwh, v5.kuehlen_kwh) == (300.0, 120.0)
        assert funktionsfremd_abzug_kwh(v5, hat_split=True) == 0.0
        assert funktionsfremd_abzug_kwh(v5, hat_split=False) == 120.0
        v6 = modus_strom_zeile({"strom_heizen_kwh": 750.0, "strom_warmwasser_kwh": 200.0,
                                "modus_strom_kuehlen_kwh": 100.0, "betriebsart_strom_kuehlen_kwh": 60.0},
                               summanden_zaehlen=True)
        assert funktionsfremd_abzug_kwh(v6, hat_split=True) == 60.0

    def test_menge_der_zeile_liest_nur_zaehler(self):
        """W7: getrennte Strommessung, Achsen 750/200, Kühl-Zähler 60, abgeleitetes Heizen daneben — feine Summe und
        Menge = 750 + 200 + 60 = 1010, nie + die Ableitung."""
        from backend.core.field_definitions import wp_strom_aufteilung

        a = wp_strom_aufteilung({"strom_heizen_kwh": 750.0, "strom_warmwasser_kwh": 200.0,
                                 "modus_strom_heizen_kwh": 700.0, "modus_strom_kuehlen_kwh": 100.0,
                                 "betriebsart_strom_kuehlen_kwh": 60.0}, {"getrennte_strommessung": True})
        assert a.menge_kwh == 1010.0 and a.feine_summe_kwh == 1010.0 and a.stufe == "fein"
        # Nachmessung B3 v — eine abgeleitete Betriebsart OHNE Zähler daneben darf die Menge nie vergrößern:
        # Kennzeichen, Summanden 750/200, Lüften-Zähler 10, Kühlen nur abgeleitet 100 ⇒ 750 + 200 + 10 = 960 (nicht 1060);
        # ohne Kennzeichen, nur Kühl-Zähler 60 und abgeleitetes Heizen 700 ⇒ Menge = Σ Zähler = 60 (nicht 760).
        b = wp_strom_aufteilung({"strom_heizen_kwh": 750.0, "strom_warmwasser_kwh": 200.0,
                                 "betriebsart_strom_lueften_kwh": 10.0, "modus_strom_kuehlen_kwh": 100.0},
                                {"getrennte_strommessung": True})
        assert b.menge_kwh == 960.0 and b.feine_summe_kwh == 960.0
        c = wp_strom_aufteilung({"betriebsart_strom_kuehlen_kwh": 60.0, "modus_strom_heizen_kwh": 700.0}, {})
        assert c.menge_kwh == 60.0 and c.stufe == "betriebsart"

    def test_tag_ein_beitrag_aus_zaehler_und_split(self, geraet):
        """Punkt 3: Tag mit Kühl-Zähler 0,15 und Split H 26,72 / WW 3,39 / K 0,03 (Strom 31,40) ⇒ H 26,72, WW 3,39,
        K 0,15 (Zähler), Rest 31,40 − 30,26 = 1,14; ein Beitrag, Abdeckung 24 h (bis N-845: 0/0/0,15/31,25)."""
        from backend.core.betriebsmodus import WARMWASSER

        split = {"7": ModusSplit(kwh_je_modus={HEIZEN: 26.72, WARMWASSER: 3.39, KUEHLEN: 0.03},
                                 abdeckung_h=24.0, bezug_kwh=31.40)}
        stapel = falte_tages_stapel({"7": {"betriebsart_strom_kuehlen_kwh": 0.15}}, {"7": 31.40}, split, geraet,
                                    DATUM)
        assert (stapel.heizen_kwh, stapel.warmwasser_kwh, stapel.kuehlen_kwh) == (26.72, 3.39, 0.15)
        assert stapel.nicht_aufgeteilt_kwh == pytest.approx(31.40 - 26.72 - 3.39 - 0.15)
        assert stapel.bezug_kwh == 31.40 and stapel.hat_gemessen is True and stapel.abdeckung_h == 24.0

    def test_stunden_verteilen_den_gemischten_tag(self, geraet):
        """Punkt 2: die Stunde verteilt den Tag — gemessene Betriebsart nach der Form ihres Zählers, abgeleitete nach der
        Modus-Form; Σ Stunden = Tag je Segment."""
        from backend.core.berechnungen.modus_split import ModusStunde
        from backend.core.berechnungen.tages_stapel import (
            STUNDEN, StundenFormen, beitraege_des_tages, verteile_tages_stapel_auf_stunden,
        )

        split = {"7": ModusSplit(kwh_je_modus={HEIZEN: 6.0}, abdeckung_h=2.0, bezug_kwh=10.0)}
        b = beitraege_des_tages({"7": {"betriebsart_strom_kuehlen_kwh": 2.0}}, {"7": 10.0}, split, geraet, DATUM)
        formen = StundenFormen(
            felder_je_inv={"7": {"betriebsart_strom_kuehlen_kwh": [None] * 12 + [1.0] + [None] * 11}},
            gesamt_je_inv={"7": [1.0] * STUNDEN},
            modus_stunden_je_inv={"7": [ModusStunde(kwh=1.0, modus=HEIZEN, stunde=3),
                                        ModusStunde(kwh=3.0, modus=HEIZEN, stunde=4)]},
        )
        v = verteile_tages_stapel_auf_stunden(b, formen)
        assert [round(s.heizen_kwh, 6) for s in v.stunden][3:5] == [1.5, 4.5]
        assert v.stunden[12].kuehlen_kwh == 2.0
        assert sum(s.heizen_kwh for s in v.stunden) == pytest.approx(6.0)
        assert sum(s.nicht_aufgeteilt_kwh for s in v.stunden) == pytest.approx(2.0)
        assert v.ohne_stundenform_kwh == 0.0
