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
        """F3/Punkt 1 e: S = 10, H 8 abgeleitet. Zähler 10,6 oder 10,4 über dem Strom ⇒ frei max(0, 10 − Zähler) = 0 ⇒ nur
        der Zähler (H 0; seit Schnitt 2 ohne eigenen Toleranz-Zweig, der Deckel genügt); Zähler 9 ⇒ frei 1 ⇒ H 8 · 1/8 = 1."""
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
        # N-845 Schnitt 2: Herkunft je Betriebsart; Gegenprobe — `hat_gemessen` ist True, das Etikett nicht «gemessen».
        assert stapel.herkunft == {"heizen": "abgeleitet", "warmwasser": "abgeleitet", "kuehlen": "gemessen"}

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


class TestN845Schnitt2HerkunftJeBetriebsart:
    """N-845 Schnitt 2 (F6): Herkunft je Betriebsart — «gemessen» für jede Betriebsart mit Zählerwert (auch 0,0),
    «abgeleitet» für jede aus dem Betriebsmodus mit Menge; Faltung gleich bleibt gleich, verschieden wird «beides».
    Erwartungen aus der Regel; je Zusicherung die Gegenprobe im selben Test."""

    def test_herkunft_einer_zeile(self):
        from backend.core.berechnungen.betriebsart_gemessen import herkunft_je_betriebsart, modus_strom_zeile

        v4 = {"stromverbrauch_kwh": 1000.0, "modus_strom_heizen_kwh": 700.0, "modus_strom_warmwasser_kwh": 200.0,
              "modus_strom_kuehlen_kwh": 5.0, "modus_abdeckung_h": 700.0, "betriebsart_strom_kuehlen_kwh": 4.0}
        assert herkunft_je_betriebsart(modus_strom_zeile(v4)) == {
            "heizen": "abgeleitet", "warmwasser": "abgeleitet", "kuehlen": "gemessen"}
        # Melder im Winter: Kühl-Zähler 0,0 ist eine Messung — Kühlen bleibt «gemessen».
        assert herkunft_je_betriebsart(modus_strom_zeile({**v4, "betriebsart_strom_kuehlen_kwh": 0.0}))["kuehlen"] \
            == "gemessen"
        # Gegenprobe ohne Zähler: alles abgeleitet; Warmwasser ohne Menge fehlt (keine Aussage über eine 0).
        ohne = {k: w for k, w in v4.items() if k != "betriebsart_strom_kuehlen_kwh"}
        assert herkunft_je_betriebsart(modus_strom_zeile({**ohne, "modus_strom_warmwasser_kwh": 0.0})) == {
            "heizen": "abgeleitet", "kuehlen": "abgeleitet"}

    def test_faltung_gleich_bleibt_gleich_verschieden_wird_beides(self):
        from backend.core.berechnungen.waerme_verteilung import falte_herkunft, herkunft_ist_gemischt

        maerz = {"heizen": "abgeleitet", "kuehlen": "gemessen"}
        juli = {"heizen": "gemessen", "kuehlen": "gemessen", "lueften": "gemessen"}
        jahr = falte_herkunft(maerz, None, juli)
        assert jahr == {"heizen": "beides", "kuehlen": "gemessen", "lueften": "gemessen"}
        assert herkunft_ist_gemischt(jahr)
        # Gegenprobe: zwei gleiche Monate bleiben, wie sie sind — und sind nicht gemischt.
        assert falte_herkunft(juli, juli) == juli and not herkunft_ist_gemischt(juli)
        # Eine einzige Betriebsart «beides» ist gemischt (das Etikett darf dann nicht «gemessen» sagen).
        assert herkunft_ist_gemischt({"heizen": "beides"})

    def test_zeitraumfaltung_und_ha_klartext(self):
        """Die Jahresfaltung der Monatsantworten (`falte_zeitraum`, *Cockpit → Jahr*) faltet über ALLE Monate; der
        HA-Klartext nennt eine Betriebsart ohne Zähler und ohne Modus-Stunden nicht (kein Attribut)."""
        from backend.core.berechnungen.ergebnis import falte_zeitraum
        from backend.core.berechnungen.waerme_verteilung import herkunft_klartext

        monate = [dict(monat=1, wp_modus_herkunft={"heizen": "abgeleitet"}),
                  dict(monat=2, wp_modus_herkunft={"heizen": "gemessen", "kuehlen": "gemessen"}),
                  dict(monat=3, wp_modus_herkunft=None)]
        assert falte_zeitraum(monate, 2026)["wp_modus_herkunft"] == {"heizen": "beides", "kuehlen": "gemessen"}
        assert falte_zeitraum([dict(monat=1)], 2026)["wp_modus_herkunft"] is None
        assert herkunft_klartext({}, "warmwasser", modus_erfasst=False) is None
        assert herkunft_klartext({}, "warmwasser", modus_erfasst=True) == "aus dem Betriebsmodus abgeleitet"
        assert herkunft_klartext({"heizen": "beides"}, "heizen", modus_erfasst=False) == "teils gemessen, teils abgeleitet"

    def test_kostentabelle_marke_je_betriebsart(self):
        """Teilmengen-Familie: die Marke je Segment folgt der Betriebsart (bis Schnitt 2 je Gerät: alles «gemessen»)."""
        from backend.core.berechnungen.waerme_verteilung import GeraetStromEingabe, verteile_geraet_strom

        e = GeraetStromEingabe(
            menge_kwh=1000.0, modus_heizen_kwh=700.0, modus_warmwasser_kwh=200.0, modus_kuehlen_kwh=4.0,
            modus_gemessen=True, modus_bezug_kwh=1000.0,
            modus_herkunft={"heizen": "abgeleitet", "warmwasser": "abgeleitet", "kuehlen": "gemessen"},
        )
        v = verteile_geraet_strom(e)
        assert v.herkunft_je_funktion == {"heizen": "abgeleitet", "warmwasser": "abgeleitet",
                                          "kuehlen": "gemessen", "ohne_modus": "rest"}
        assert v.je_funktion["ohne_modus"] == pytest.approx(96.0)
        # Gegenprobe: ohne Angabe je Betriebsart (ältere Übergabeform) wie bisher alles nach `modus_gemessen`.
        alt = verteile_geraet_strom(GeraetStromEingabe(**{**e.__dict__, "modus_herkunft": {}}))
        assert alt.herkunft_je_funktion["heizen"] == "gemessen"

    def test_summanden_familie_abgeleitetes_kuehlen_steht_nicht_daneben(self):
        """Getrennte Strommessung + Lüften-Zähler + Modus mit Kühlen (Lage B5): das abgeleitete Kühlen verteilt die Menge
        der Summanden (W-16b) und bleibt im Rest «System/Standby»; der gemessene Lüften-Zähler steht daneben."""
        from backend.core.berechnungen.waerme_verteilung import GeraetStromEingabe, verteile_geraet_strom

        e = GeraetStromEingabe(
            menge_kwh=100.0, hat_getrennte_strommessung=True, strom_heizen_kwh=60.0, strom_warmwasser_kwh=30.0,
            nicht_aufgeteilt_kwh=9.0, modus_heizen_kwh=60.0, modus_warmwasser_kwh=30.0, modus_kuehlen_kwh=9.0,
            modus_lueften_kwh=1.0, modus_gemessen=True, modus_bezug_kwh=100.0,
            modus_herkunft={"heizen": "gemessen", "warmwasser": "gemessen", "kuehlen": "abgeleitet",
                            "lueften": "gemessen"},
        )
        v = verteile_geraet_strom(e)
        assert v.je_funktion == {"heizen": 60.0, "warmwasser": 30.0, "lueften": 1.0, "system": 9.0}
        assert v.aufgeteilt_kwh == pytest.approx(100.0)
        # Gegenprobe: ist Kühlen gemessen, steht es als eigenes Segment daneben (W-16/K4 wie bisher).
        gem = verteile_geraet_strom(GeraetStromEingabe(**{**e.__dict__, "modus_herkunft": {
            **e.modus_herkunft, "kuehlen": "gemessen"}, "nicht_aufgeteilt_kwh": 0.0}))
        assert gem.je_funktion["kuehlen"] == 9.0 and gem.herkunft_je_funktion["kuehlen"] == "gemessen"

    def test_kostentabelle_faltet_die_marke_ueber_perioden(self):
        """Über mehrere Monate: Kühlen im November aus dem Modus, im Dezember aus dem Zähler ⇒ «beides» (bis Schnitt 2
        galt die Marke des ersten Monats für den ganzen Zeitraum); Heizen bleibt «abgeleitet»."""
        from types import SimpleNamespace

        from backend.core.berechnungen.waerme_verteilung import GeraetStromEingabe, verteile_geraet_strom
        from backend.services.waerme_verteilung import _Sammler

        inv = SimpleNamespace(id=4, bezeichnung="WP")
        nov = verteile_geraet_strom(GeraetStromEingabe(
            menge_kwh=100.0, modus_heizen_kwh=80.0, modus_kuehlen_kwh=2.0, modus_bezug_kwh=100.0,
            modus_herkunft={"heizen": "abgeleitet", "kuehlen": "abgeleitet"}))
        dez = verteile_geraet_strom(GeraetStromEingabe(
            menge_kwh=100.0, modus_heizen_kwh=80.0, modus_kuehlen_kwh=0.2, modus_gemessen=True, modus_bezug_kwh=100.0,
            modus_herkunft={"heizen": "abgeleitet", "kuehlen": "gemessen"}))
        sammler = _Sammler()
        sammler.nimm(inv, nov, preis_cent=30.0)
        sammler.nimm(inv, dez, preis_cent=30.0)
        marken = {z.funktion: z.herkunft for z in sammler.segmente()}
        assert marken["kuehlen"] == "beides"
        assert marken["heizen"] == "abgeleitet" and marken["ohne_modus"] == "rest"   # Gegenprobe: gleich bleibt gleich
        # Nachmessung S2-B1: die Tagessäulen eines Monats (`in_summe=False`) tragen nicht zur Zahl der Zeile bei und
        # damit auch nicht zu ihrer Herkunft — die Monatszeile aus dem Zähler bleibt «gemessen».
        monat = _Sammler()
        monat.nimm(inv, dez, preis_cent=30.0)
        monat.nimm(inv, nov, preis_cent=None, in_summe=False)
        assert {z.funktion: z.herkunft for z in monat.segmente()}["kuehlen"] == "gemessen"

    def test_kostentabelle_tag_marke_je_betriebsart_und_summe(self):
        """Der Tag der Kostentabelle (`eingabe_aus_tageswerten`): (1) Lage L01 — getrennte Strommessung, Summanden 60/30,
        «Strom Lüftungsbetrieb» 1, Kühlen 4 aus dem Betriebsmodus, Strom 95: Σ Tabelle = Strom (60 + 30 + 1 + System 4),
        keine Zeile «Kühlen» daneben (sonst 99, die Doppelzählung aus Schnitt 1); (2) Lage des Melders — Kühl-Zähler,
        Heizen und Warmwasser aus dem Modus: Heizen «abgeleitet», Kühlen «gemessen» (Marke je Betriebsart, nicht je Gerät)."""
        from types import SimpleNamespace

        from backend.core.berechnungen.tages_stapel import GeraeteBeitrag
        from backend.core.berechnungen.waerme_verteilung import verteile_geraet_strom
        from backend.services.waerme_verteilung import eingabe_aus_tageswerten

        getrennt = SimpleNamespace(parameter={"getrennte_strommessung": True})
        l01 = GeraeteBeitrag(inv_id="1", gemessen=True, bezug_kwh=95.0, heizen_kwh=60.0, warmwasser_kwh=30.0,
                             kuehlen_kwh=4.0, lueften_kwh=1.0, abdeckung_h=24.0,
                             gemessene_modi=frozenset({"heizen", "warmwasser", "lueften"}))
        v = verteile_geraet_strom(eingabe_aus_tageswerten(
            getrennt, menge_kwh=95.0, strom_heizen_kwh=60.0, strom_warmwasser_kwh=30.0, beitrag=l01))
        assert v.je_funktion == {"heizen": 60.0, "warmwasser": 30.0, "lueften": 1.0, "system": 4.0}
        assert sum(v.je_funktion.values()) == pytest.approx(95.0)

        melder = GeraeteBeitrag(inv_id="2", gemessen=True, bezug_kwh=31.4, heizen_kwh=26.72, warmwasser_kwh=3.39,
                                kuehlen_kwh=0.01, nicht_aufgeteilt_kwh=1.28, abdeckung_h=24.0,
                                gemessene_modi=frozenset({"kuehlen"}))
        v2 = verteile_geraet_strom(eingabe_aus_tageswerten(
            SimpleNamespace(parameter={}), menge_kwh=31.4, strom_heizen_kwh=None, strom_warmwasser_kwh=None,
            beitrag=melder))
        assert v2.herkunft_je_funktion == {"heizen": "abgeleitet", "warmwasser": "abgeleitet", "kuehlen": "gemessen",
                                           "ohne_modus": "rest"}

    def test_pdf_hinweis(self):
        from types import SimpleNamespace

        from backend.services.pdf.builders.monatsbericht import _modus_herkunft_hinweis

        gemischt = SimpleNamespace(wp_modus_gemessen=True, wp_modus_herkunft={
            "heizen": "abgeleitet", "warmwasser": "abgeleitet", "kuehlen": "gemessen"})
        assert _modus_herkunft_hinweis(gemischt) == " Gemessen: Kühlen. Aus dem Betriebsmodus: Heizen, Warmwasser."
        # Gegenproben: rein gemessen wie bisher « Gemessen.», rein abgeleitet ohne Zusatz.
        assert _modus_herkunft_hinweis(SimpleNamespace(wp_modus_gemessen=True, wp_modus_herkunft={
            "heizen": "gemessen", "kuehlen": "gemessen"})) == " Gemessen."
        assert _modus_herkunft_hinweis(SimpleNamespace(wp_modus_gemessen=False, wp_modus_herkunft={
            "heizen": "abgeleitet"})) == ""


def _stunden_nach_e4(stunden, tages_kwh, geraet):
    """Faltung (``falte_modus_split_tag``) und Stundenverteilung desselben Tages, Zweig 2 (ohne Zähler je Betriebsart)."""
    from backend.core.berechnungen.modus_split import falte_modus_split_tag
    from backend.core.berechnungen.tages_stapel import StundenFormen, beitraege_des_tages, verteile_tages_stapel_auf_stunden

    split = falte_modus_split_tag(stunden, tages_kwh=tages_kwh)
    b = beitraege_des_tages({}, {"7": tages_kwh}, {"7": split}, geraet, DATUM)
    return verteile_tages_stapel_auf_stunden(b, StundenFormen(modus_stunden_je_inv={"7": list(stunden)}))


class TestN846StundenNachE4:
    """N-846 Korrektur-Runde 3 (NM-3, E4): am nicht voll getragenen Tag bekommt jede Stunde höchstens ihre gemessene Menge
    (Faktor ≤ 1 wie die Faltung); was keine Stunde trägt, steht unter «ohne Stundenzuordnung». Am voll getragenen Tag wie
    bisher. Reine Rechnung; die Gegenprobe (derselbe Tag voll getragen) im selben Test."""

    def test_nur_leistung_heizen_rest_ohne_stunde(self, geraet):
        """Lage (a) der Nachmessung: nur «Leistung Heizen» — 6 h Heizen je 1,0 (getragen), 6 h Warmwasser (eine mit 0,012
        aus einer fremden Funktion, nicht getragen), Zähler 14,0 ⇒ Heizen 1,0 je Stunde, 8,0 ohne Stundenzuordnung, keine
        Stunde trägt sie (bis NM-3: 8,0 in der einen Warmwasser-Stunde)."""
        from backend.core.berechnungen.modus_split import ModusStunde
        from backend.core.betriebsmodus import WARMWASSER

        heizen = [ModusStunde(kwh=1.0, modus=HEIZEN, stunde=h, getragen=True) for h in range(6)]
        ww = [ModusStunde(kwh=0.012 if h == 6 else 0.0, modus=WARMWASSER, stunde=h, getragen=False) for h in range(6, 12)]
        v = _stunden_nach_e4(heizen + ww, 14.0, geraet)
        assert [round(s.heizen_kwh, 9) for s in v.stunden[:6]] == [1.0] * 6
        assert max(s.nicht_aufgeteilt_kwh for s in v.stunden) == 0.0 and v.ohne_stundenform_kwh == pytest.approx(8.0)
        assert sum(s.warmwasser_kwh for s in v.stunden) == 0.0
        # Gegenprobe: dieselben Mengen getragen (voll) ⇒ hochgezogen wie bisher, nichts ohne Stunde.
        voll = _stunden_nach_e4([ModusStunde(kwh=s.kwh, modus=s.modus, stunde=s.stunde, getragen=True)
                                 for s in heizen + ww], 14.0, geraet)
        assert voll.stunden[6].warmwasser_kwh == pytest.approx(14.0 * 0.012 / 6.012) and voll.ohne_stundenform_kwh == 0.0
        assert voll.stunden[0].heizen_kwh == pytest.approx(14.0 / 6.012)

    def test_aus_stunden_zeigen_nur_ihre_menge(self, geraet):
        """Lage (b): 8 h Aus mit 0,02 (über «Leistung gesamt» getragen), 8 h Heizen 1,0, 8 h Heizen ohne Wert, Zähler 16,0
        ⇒ Heizen 1,0 je Stunde, Aus-Stunden je 0,02, Rest 7,84 ohne Stundenzuordnung (bis NM-3: je 1,0 auf den Aus-Stunden).
        Gegenprobe: die Stunden ohne Wert mit 0,0 gemessen (voll getragen) ⇒ der Rest liegt ganz auf den Aus-Stunden."""
        from backend.core.berechnungen.modus_split import ModusStunde
        from backend.core.betriebsmodus import AUS

        aus = [ModusStunde(kwh=0.02, modus=AUS, stunde=h) for h in range(8)]
        heizen = [ModusStunde(kwh=1.0, modus=HEIZEN, stunde=h) for h in range(8, 16)]
        leer = [ModusStunde(kwh=None, modus=HEIZEN, stunde=h) for h in range(16, 24)]
        v = _stunden_nach_e4(aus + heizen + leer, 16.0, geraet)
        assert [round(s.nicht_aufgeteilt_kwh, 9) for s in v.stunden[:8]] == [0.02] * 8
        assert [round(s.heizen_kwh, 9) for s in v.stunden[8:16]] == [1.0] * 8
        assert v.ohne_stundenform_kwh == pytest.approx(7.84)
        voll = _stunden_nach_e4(aus + heizen + [ModusStunde(kwh=0.0, modus=HEIZEN, stunde=h) for h in range(16, 24)],
                                16.0, geraet)
        f = 16.0 / 8.16
        assert voll.stunden[0].nicht_aufgeteilt_kwh == pytest.approx(0.02 * f) and voll.ohne_stundenform_kwh == 0.0
        assert voll.stunden[8].heizen_kwh == pytest.approx(f)

    def test_formen_nur_aus_getragenen_stunden(self, geraet):
        """NM-7 (Form-Funktionen): eine Heizen-Stunde, die die Leistung nicht trägt (fremde Funktion, 1,0), bekommt weder in
        Zweig 2 einen Anteil von Heizen noch in Zweig 1 (Kühl-Zähler 0,0, Gesamt-Form aus dem Leistungspfad) einen Anteil
        vom Rest — Heizen 2,0 liegt auf den zwei getragenen Stunden, der Rest 8,0 ohne Stunde. Gegenprobe im selben Test:
        dieselbe Stunde getragen ⇒ voll getragener Tag, Heizen über alle drei Stunden."""
        from backend.core.berechnungen.modus_split import ModusStunde, falte_modus_split_tag
        from backend.core.berechnungen.tages_stapel import (
            StundenFormen, beitraege_des_tages, verteile_tages_stapel_auf_stunden,
        )

        stunden = [ModusStunde(kwh=1.0, modus=HEIZEN, stunde=h) for h in (0, 1)] + [
            ModusStunde(kwh=1.0, modus=HEIZEN, stunde=5, getragen=False)]
        v = _stunden_nach_e4(stunden, 10.0, geraet)
        assert [round(s.heizen_kwh, 9) for s in v.stunden[:6]] == [1.0, 1.0, 0.0, 0.0, 0.0, 0.0]
        split = falte_modus_split_tag(stunden, tages_kwh=10.0)
        b = beitraege_des_tages({"7": {"betriebsart_strom_kuehlen_kwh": 0.0}}, {"7": 10.0}, {"7": split}, geraet, DATUM)
        z1 = verteile_tages_stapel_auf_stunden(b, StundenFormen(modus_stunden_je_inv={"7": stunden}))
        assert z1.stunden[5].heizen_kwh == 0.0 and z1.stunden[5].nicht_aufgeteilt_kwh == 0.0
        assert z1.ohne_stundenform_kwh == pytest.approx(8.0)
        voll = _stunden_nach_e4([ModusStunde(kwh=1.0, modus=HEIZEN, stunde=h) for h in (0, 1, 5)], 10.0, geraet)
        assert voll.stunden[5].heizen_kwh == pytest.approx(10.0 / 3)

    def test_zweig1_rest_nach_e4_nur_mit_gesamt_form_aus_dem_leistungspfad(self, geraet):
        """N2-4 (Zweig 1, Gerät mit Kühl-Zähler, Rest-Form ≠ 0): Heizen 1,0 in h0 und h1 (getragen), Heizen 1,0 in h5 (nicht
        getragen), ohne Betriebsart 0,5 in h10; Zähler 10,0.
        (1) Gesamt-Form aus dem Leistungspfad ⇒ E4: h10 bekommt nur ihre 0,5, 7,5 stehen ohne Stunde.
        (2) Kühl-Zähler 2,0 ohne eigene Form, Heizen 1,0 in h0 (getragen) und h5 (nicht getragen), ohne Betriebsart 3,0 in
            h10 und h11, Zähler 6,0 ⇒ Faktor 6/7; die Rest-Stunden (zusammen 36/7) sind auf die Restmenge gekürzt
            (Σ Stunden = «nicht aufgeteilt»).
        (3) Gesamt-Form aus dem Zähler (0,5 in h10 und h11) ⇒ der Rest ganz verteilt, nichts ohne Stunde, obwohl die
            Modus-Stunden nicht voll getragen sind."""
        from backend.core.berechnungen.modus_split import ModusStunde, falte_modus_split_tag
        from backend.core.berechnungen.tages_stapel import (
            StundenFormen, beitraege_des_tages, verteile_tages_stapel_auf_stunden,
        )

        def zweig1(stunden, tag, kuehlen=0.0, gesamt=None):
            split = falte_modus_split_tag(stunden, tages_kwh=tag)
            b = beitraege_des_tages({"7": {"betriebsart_strom_kuehlen_kwh": kuehlen}}, {"7": tag}, {"7": split}, geraet,
                                    DATUM)
            f = StundenFormen(modus_stunden_je_inv={"7": stunden}, gesamt_je_inv={"7": gesamt} if gesamt else {})
            return b[0], verteile_tages_stapel_auf_stunden(b, f)

        basis = [ModusStunde(kwh=1.0, modus=HEIZEN, stunde=h) for h in (0, 1)] + [
            ModusStunde(kwh=1.0, modus=HEIZEN, stunde=5, getragen=False)]
        b1, v1 = zweig1(basis + [ModusStunde(kwh=0.5, modus=None, stunde=10)], 10.0)
        assert b1.nicht_aufgeteilt_kwh == pytest.approx(8.0)
        assert v1.stunden[10].nicht_aufgeteilt_kwh == pytest.approx(0.5) and v1.ohne_stundenform_kwh == pytest.approx(7.5)
        b2, v2 = zweig1([ModusStunde(kwh=1.0, modus=HEIZEN, stunde=0),
                         ModusStunde(kwh=1.0, modus=HEIZEN, stunde=5, getragen=False)] + [
            ModusStunde(kwh=3.0, modus=None, stunde=h) for h in (10, 11)], 6.0, kuehlen=2.0)
        rest2 = [s.nicht_aufgeteilt_kwh for s in v2.stunden]
        assert 0 < b2.nicht_aufgeteilt_kwh < 6.0 * 6 / 7 and sum(rest2) == pytest.approx(b2.nicht_aufgeteilt_kwh)
        assert rest2[10] == pytest.approx(rest2[11])
        gesamt = [0.5 if h in (10, 11) else None for h in range(24)]
        b3, v3 = zweig1(basis + [ModusStunde(kwh=0.5, modus=None, stunde=10)], 10.0, gesamt=gesamt)
        assert sum(s.nicht_aufgeteilt_kwh for s in v3.stunden) == pytest.approx(b3.nicht_aufgeteilt_kwh)
        assert v3.ohne_stundenform_kwh == 0.0 and v3.stunden[11].nicht_aufgeteilt_kwh > 0.5

    def test_voll_zaehlt_stunden_ohne_betriebsart_nicht(self, geraet):
        """N2-4: «voll getragen» fragt nur Stunden mit Betriebsart — eine Stunde ohne Betriebsart und ohne Wert macht den Tag
        nicht unvoll. Heizen 1,0 in h0 und h1, ohne Betriebsart 0,5 in h10 und ohne Wert in h11, Zähler 5,0 ⇒ Faktor 2:
        Heizen 4,0, der Rest 1,0 ganz auf h10, nichts ohne Stunde (ein unvoller Tag ließe h10 bei 0,5 und 0,5 ohne Stunde)."""
        from backend.core.berechnungen.modus_split import ModusStunde

        stunden = [ModusStunde(kwh=1.0, modus=HEIZEN, stunde=h) for h in (0, 1)] + [
            ModusStunde(kwh=0.5, modus=None, stunde=10), ModusStunde(kwh=None, modus=None, stunde=11)]
        v = _stunden_nach_e4(stunden, 5.0, geraet)
        assert v.stunden[0].heizen_kwh == pytest.approx(2.0)
        assert v.stunden[10].nicht_aufgeteilt_kwh == pytest.approx(1.0) and v.ohne_stundenform_kwh == 0.0
