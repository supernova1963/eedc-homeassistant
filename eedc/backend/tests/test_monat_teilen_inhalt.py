"""Monatstext — Regeln an gebauten Monats-Antworten (Bauplan «Monatstext und Monatskarte» 6.12.2026, Abschnitte 2–3, 10).

Keine Testwelt: jede Probe baut eine ``AktuellerMonatResponse`` aus den Zahlen der gemessenen Antworten
(``~/.claude/plans/messung-2026-12-06/monatstext/antworten/``; nur Zahlen, Gerätenamen erfunden). Gegenproben im selben Test.

Schwestern: ``test_monat_teilen_route.py`` (Route, Community-Abruf, Vorhalte-Speicher) ·
``test_aktueller_monat_datenquellen_prioritaet.py`` (die Monats-Antwort, aus der der Text entsteht).
"""

from __future__ import annotations

from datetime import date, datetime

from backend.api.routes.aktueller_monat.schemas import AktuellerMonatResponse, DatenquelleInfo, SonstigesGeraet
from backend.core.regionen import region_name
from backend.core.zahlenformat import fmt_zahl
from backend.services.monat_teilen import CommunityWert, Schalter, als_text, angebote, baue_inhalt, verfuegbar_grund
from backend.services.waerme_klima_block import WpGeraetZeile

NACH_OKTOBER = date(2026, 12, 6)


def _grund(antwort, heute, *, abgeschlossen: bool = True):
    """``verfuegbar_grund`` mit gespeichertem Monatsabschluss — die Regel-Proben unten betreffen abgeschlossene Monate."""
    return verfuegbar_grund(antwort, heute, abgeschlossen=abgeschlossen)


def _antwort(jahr: int = 2026, monat: int = 10, monat_name: str = "Oktober", **felder) -> AktuellerMonatResponse:
    return AktuellerMonatResponse(anlage_id=1, anlage_name="Probe", jahr=jahr, monat=monat, monat_name=monat_name,
                                  aktualisiert_um="", quellen={}, **felder)


def _oktober(**abweichend) -> AktuellerMonatResponse:
    """Oktober 2026 der Produktiv-Kopie (Zahlen aus ``prod_1_2026_10.json``), kWp wie die Summe der Module."""
    felder = dict(
        pv_erzeugung_kwh=1046.5, direktverbrauch_kwh=294.6, eigenverbrauch_kwh=554.4, autarkie_prozent=80.4,
        spez_ertrag=85.1, spez_ertrag_nenner_kwp=12.32, einspeisung_kwh=451.8, netzbezug_kwh=135.5,
        hat_speicher=True, speicher_ladung_kwh=300.1, speicher_vollzyklen=20.3, speicher_wirkungsgrad_prozent=84.0,
        speicher_wirkungsgrad_quelle="soc_korrigiert", emob_ladung_kwh=242.9, emob_ladung_pv_kwh=176.3,
        emob_km=992.0, emob_verbrauch_100km=20.4, emob_verbrauch_quelle="gemessen", ergebnis_euro=242.89,
        komponenten_geraete={"speicher": ["Speicher A"], "wallbox": ["Wallbox A"], "e-auto": ["Auto A"]},
    )
    felder.update(abweichend)
    return _antwort(**felder)


OKTOBER_TEXT = """Monatsbilanz PV-Anlage – Oktober 2026
12,3 kWp · Nordrhein-Westfalen

PV-Erzeugung: 1.047 kWh
Direktverbrauch: 295 kWh
Eigenverbrauch: 554 kWh
Autarkie: 80 %
Ertrag je kWp: 85 kWh/kWp
Einspeisung: 452 kWh
Netzbezug: 136 kWh
Ertrag je kWp in der Community: Ø 72 kWh/kWp aus 312 Anlagen

Speicher: 300 kWh geladen · 20,3 Vollzyklen · 84 % Wirkungsgrad
Wallbox: 243 kWh geladen · 73 % davon PV
E-Auto: 992 km gefahren · 20,4 kWh/100 km

Erstellt mit eedc – Energie Effizienz Data Center"""


def _text(antwort, *, region="Nordrhein-Westfalen", wert=CommunityWert(72.4, 312), **schalter) -> str:
    return als_text(baue_inhalt(antwort, region=region, community=wert, schalter=Schalter(**schalter)))


def test_oktober_wortlaut_und_schalter():
    a = _oktober()
    assert _grund(a, NACH_OKTOBER) is None
    assert _text(a) == OKTOBER_TEXT
    # Bundesland aus: Kopfzeile 2 nur die kWp
    assert _text(a, bundesland=False).split("\n")[1] == "12,3 kWp"
    # ohne kWp, ohne Region: die Kopfzeile 2 entfällt ganz, die Leerzeile bleibt genau eine
    assert _text(_oktober(spez_ertrag_nenner_kwp=None), bundesland=False).startswith(
        "Monatsbilanz PV-Anlage – Oktober 2026\n\nPV-Erzeugung")
    assert _text(_oktober(spez_ertrag_nenner_kwp=None)).split("\n")[1] == "Nordrhein-Westfalen"
    # Community aus bzw. keine Antwort: die Zeile fehlt
    assert "Community" not in _text(a, community=False)
    assert "Community" not in _text(a, wert=None)
    assert _text(a, wert=CommunityWert(70.0, 1)).count("aus 1 Anlage\n") == 1
    # Hinweis aus: letzte Zeile und Leerzeile davor fehlen
    assert _text(a, hinweis=False) == OKTOBER_TEXT.rsplit("\n\n", 1)[0]
    # Euro an: nach dem Geräteblock, vor dem Hinweis
    mit_euro = _text(a, euro=True)
    assert mit_euro.endswith("E-Auto: 992 km gefahren · 20,4 kWh/100 km\n\nMonatsergebnis: 242,89 €\n\n"
                             "Erstellt mit eedc – Energie Effizienz Data Center")
    assert _text(_oktober(ergebnis_euro=-12.34), euro=True, hinweis=False).endswith("\n\nMonatsergebnis: -12,34 €")
    assert angebote(a, region="Nordrhein-Westfalen", teilnehmer=True).euro is True
    # Gegenprobe: ein fehlender Posten ⇒ keine Euro-Zeile, Schalter nicht angeboten
    ohne = _oktober(fehlende_posten=["E-Mobilität-Ersparnis"])
    assert "Monatsergebnis" not in _text(ohne, euro=True)
    wirkt = angebote(ohne, region=None, teilnehmer=False)
    assert (wirkt.bundesland, wirkt.community, wirkt.euro) == (False, False, False)


def _wp(name: str, **felder) -> WpGeraetZeile:
    return WpGeraetZeile(investition_id=1, name=name, **felder)


def test_ohne_speicher_drei_waermepumpen():
    """Zahlen lab Anlage 3, August 2026 (``lab_3_2026_8.json``)."""
    geraete = [
        _wp("WP Nord", jaz=3.76, jaz_heizen_grund="kein Heizbetrieb in diesem Zeitraum",
            jaz_warmwasser_grund="Wärme nicht je Funktion gemessen", achsen=["heizen", "warmwasser"]),
        _wp("WP Süd", jaz=3.53, jaz_heizen_grund="kein Heizbetrieb in diesem Zeitraum", jaz_warmwasser=3.53,
            jaz_kuehlen=3.0, achsen=["heizen", "warmwasser"]),
        _wp("WP Wasser", jaz=3.53, jaz_warmwasser=3.53, achsen=["warmwasser"]),
    ]
    a = _antwort(jahr=2026, monat=8, monat_name="August", pv_erzeugung_kwh=928.9, direktverbrauch_kwh=465.4,
                 eigenverbrauch_kwh=465.4, autarkie_prozent=100.0, spez_ertrag=116.1, spez_ertrag_nenner_kwp=8.0,
                 einspeisung_kwh=463.5, netzbezug_kwh=0.0, hat_speicher=False, wp_geraete=geraete,
                 komponenten_geraete={"waermepumpe": ["WP Nord", "WP Süd", "WP Wasser"]})
    text = _text(a, region="Hessen", wert=None, hinweis=False)
    assert text == (
        "Monatsbilanz PV-Anlage – August 2026\n8,0 kWp · Hessen\n\n"
        "PV-Erzeugung: 929 kWh\nEigenverbrauch: 465 kWh\nAutarkie: 100 %\nErtrag je kWp: 116 kWh/kWp\n"
        "Einspeisung: 464 kWh\nNetzbezug: 0 kWh\n\n"
        "Wärmepumpe WP Nord: Arbeitszahl 3,76\n"
        "Wärmepumpe WP Süd: Arbeitszahl 3,53 · Warmwasser 3,53 · Kühlen 3,00\n"
        "Wärmepumpe WP Wasser: Arbeitszahl 3,53"
    )
    # Gegenprobe Speicher: mit hat_speicher steht der Direktverbrauch da
    assert "Direktverbrauch: 465 kWh" in _text(a.model_copy(update={"hat_speicher": True}))
    # Gegenprobe M11: zwei Achsen ⇒ Warmwasser bleibt; eine Wärmepumpe ⇒ Titel ohne Namen; Heizen mit Wert und ohne Grund
    eine = _antwort(pv_erzeugung_kwh=1.0, einspeisung_kwh=1.0, netzbezug_kwh=1.0,
                    wp_geraete=[_wp("WP Wasser", jaz=3.53, jaz_heizen=3.8, jaz_warmwasser=3.53,
                                    achsen=["heizen", "warmwasser"])],
                    komponenten_geraete={"waermepumpe": ["WP Wasser"]})
    assert "Wärmepumpe: Arbeitszahl 3,53 · Heizen 3,80 · Warmwasser 3,53" in _text(eine)
    # ohne Gesamt-Arbeitszahl keine Zeile (lab Anlage 1, 8/2026)
    ohne_jaz = eine.model_copy(update={"wp_geraete": [_wp("WP", jaz=None, jaz_grund="kein Stromverbrauch erfasst")]})
    assert "Wärmepumpe" not in _text(ohne_jaz)


def test_geschaetzt_entfaellt():
    """Entscheid 6: Wirkungsgrad ohne Ladestand und Verbrauch aus der Ladung sind geschätzt (lab Anlage 1, 8/2026)."""
    a = _oktober(speicher_ladung_kwh=248.6, speicher_vollzyklen=14.8, speicher_wirkungsgrad_prozent=76.2,
                 speicher_wirkungsgrad_quelle="roh-unkorrigiert", emob_km=169.0, emob_verbrauch_100km=20.1,
                 emob_verbrauch_quelle="ladung")
    text = _text(a)
    assert "Speicher: 249 kWh geladen · 14,8 Vollzyklen\n" in text
    assert "E-Auto: 169 km gefahren\n" in text
    # Gegenprobe: gemessen ⇒ die Teile stehen da (auch über das lange Fenster)
    for quelle in ("soc_korrigiert", "fenster_lang"):
        assert "· 76 % Wirkungsgrad" in _text(a.model_copy(update={"speicher_wirkungsgrad_quelle": quelle}))
    assert "E-Auto: 169 km gefahren · 20,1 kWh/100 km" in _text(a.model_copy(update={"emob_verbrauch_quelle": "gemessen"}))


def test_mehrere_geraete_bkw_laden_zu_hause():
    """Entscheid 4/5/G-3: eine Zeile je Typ mit Summe und Gerätezahl; ohne Wallbox «Laden zu Hause» (zählt 1)."""
    from backend.services.monat_teilen.geraete import geraete_zeilen

    a = _oktober(bkw_erzeugung_kwh=45.0, bkw_eigenverbrauch_kwh=36.0,
                 komponenten_geraete={"speicher": ["S1", "S2"], "e-auto": ["A1", "A2"], "balkonkraftwerk": ["B"]})
    zeilen = geraete_zeilen(a)
    assert [(z.titel, z.geraete) for z in zeilen] == [
        ("Speicher (2 Geräte)", 2), ("Balkonkraftwerk", 1), ("Laden zu Hause", 1), ("E-Auto (2 Geräte)", 2)]
    text = _text(a)
    assert "Speicher (2 Geräte): 300 kWh geladen · 20,3 Vollzyklen · 84 % Wirkungsgrad" in text
    assert "Balkonkraftwerk: 45 kWh erzeugt · 80 % selbst verbraucht" in text
    assert "Laden zu Hause: 243 kWh geladen · 73 % davon PV" in text
    assert "E-Auto (2 Geräte): 992 km gefahren" in text
    # Gegenprobe: ein Gerät ⇒ ohne Klammer; zwei Wallboxen ⇒ «Wallbox (2 Geräte)»
    einzeln = _oktober(komponenten_geraete={"speicher": ["S1"], "wallbox": ["W1", "W2"], "e-auto": ["A1"]})
    assert [(z.titel, z.geraete) for z in geraete_zeilen(einzeln)] == [
        ("Speicher", 1), ("Wallbox (2 Geräte)", 2), ("E-Auto", 1)]
    # eine gemessene 0 ist ein Wert (Zeile bleibt)
    assert "Speicher: 0 kWh geladen" in _text(_oktober(speicher_ladung_kwh=0.0))


def test_sonstiges_drei_kategorien():
    """§9.2-Kategorien; Gerät ohne Werte ⇒ keine Zeile; ein Gerät heißt wie sein Block im Cockpit (G-2)."""
    erz = SonstigesGeraet(bezeichnung="BHKW", kategorie="erzeuger", erzeugung_kwh=120.0)
    verb = SonstigesGeraet(bezeichnung="Pool", kategorie="verbraucher", verbrauch_kwh=80.0, bezug_pv_kwh=32.0,
                           bezug_netz_kwh=48.0)
    abg = SonstigesGeraet(bezeichnung="Mieter", kategorie="abgabe", abgabe_kwh=30.0)
    leer = SonstigesGeraet(bezeichnung="Gaszähler", kategorie="verbraucher")
    mehrere = _oktober(sonstiges_geraete=[erz, verb, abg, leer],
                       komponenten_geraete={"sonstiges": ["BHKW", "Pool", "Mieter", "Gaszähler"]})
    text = _text(mehrere)
    assert ("BHKW: 120 kWh erzeugt\nPool: 80 kWh verbraucht · 40 % aus PV\nMieter: 30 kWh an Dritte abgegeben\n\n"
            in text)
    assert "Gaszähler" not in text
    for geraet, titel in ((erz, "Sonstiges – Erzeuger"), (verb, "Sonstiges – Verbraucher"),
                          (abg, "Sonstiges – Abgabe an Dritte")):
        einzeln = _oktober(sonstiges_geraete=[geraet], komponenten_geraete={"sonstiges": [geraet.bezeichnung]})
        assert f"\n{titel}: " in _text(einzeln)
        assert geraet.bezeichnung not in _text(einzeln)


def test_verfuegbarkeit():
    """Abschnitt 3: Zukunft · laufend (auch am letzten Tag) · nicht abgeschlossen (Entscheid 7.12.) · Grundwerte · Teilwert (G-1)."""
    a = _oktober()
    assert _grund(a, date(2026, 9, 30)) == "Dieser Monat hat noch nicht begonnen."
    laufend = "Der Monat läuft noch. Den Monatstext gibt es ab dem ersten Tag des Folgemonats."
    assert _grund(a, date(2026, 10, 1)) == laufend
    # Ohne Monatsabschluss kein Text, auch wenn alle Werte da sind; der Grund nennt den Weg mit den Knopf-Texten.
    # Reihenfolge: Zukunft und «läuft noch» gehen vor, «nicht abgeschlossen» geht dem fehlenden Grundwert vor.
    offen = ("Für diesen Monat gibt es keinen Monatsabschluss. Hast du gemessene Werte dieses Monats, kannst du ihn "
             "unter Einstellungen → Daten → Monatsdaten nachholen: „Monat einfügen“ wählen, Jahr und Monat einstellen und mit "
             "„Monat erfassen & abschließen“ speichern. Steht der Monat dort als „offen“, geht es auch über „Erfassen“ in "
             "seiner Zeile.")
    assert _grund(a, NACH_OKTOBER, abgeschlossen=False) == offen
    assert _grund(a, date(2026, 10, 31), abgeschlossen=False) == laufend
    assert _grund(a, date(2026, 9, 1), abgeschlossen=False) == "Dieser Monat hat noch nicht begonnen."
    assert _grund(_oktober(pv_erzeugung_kwh=None), NACH_OKTOBER, abgeschlossen=False) == offen
    # letzter Tag des Monats: läuft noch (`monatsfenster` meldete dort «nicht angefangen»)
    assert _grund(a, date(2026, 10, 31)) == laufend
    assert _grund(a, date(2026, 11, 1)) is None
    assert _grund(_oktober(jahr=2025), date(2026, 1, 1)) is None
    # PV ohne Wert, mit und ohne Satz der Antwort
    ohne = _oktober(pv_erzeugung_kwh=None, netzbezug_kwh=None,
                    datenlage_gruende={"pv_erzeugung_kwh": "Der Zähler dieser Größe ist zugeordnet …"})
    assert _grund(ohne, NACH_OKTOBER) == (
        "Für den Monatstext brauchen PV-Erzeugung, Einspeisung und Netzbezug einen Wert.\n"
        "PV-Erzeugung: Der Zähler dieser Größe ist zugeordnet …\n"
        "Netzbezug: für diesen Monat liegt kein Wert vor.")
    # Gegenprobe: eine gemessene 0 ist ein Wert
    assert _grund(_oktober(pv_erzeugung_kwh=0.0, einspeisung_kwh=0.0), NACH_OKTOBER) is None
    # Teilwert: ein Hinweis der Antwort sperrt und geht in den Grund
    satz = "Der Netzbezug ist eine Teilsumme: Tageswerte gibt es dafür nur vom 26.10. bis 31.10. …"
    assert _grund(_oktober(hinweise=[satz]), NACH_OKTOBER) == (
        "Für den Monatstext müssen PV-Erzeugung, Einspeisung und Netzbezug den ganzen Monat decken.\n" + satz)
    # Gegenprobe: der Satz zum ausgefallenen Vorjahresvergleich betrifft keinen Grundwert — sperrt nicht, und neben einem
    # Teilwert-Satz steht er nicht im Grund (Wortlaut aus dem einen Ort in `vergleich.py`)
    from backend.api.routes.aktueller_monat.vergleich import vorjahr_nicht_berechenbar_satz

    vorjahr = vorjahr_nicht_berechenbar_satz(10, 2025)
    assert vorjahr == "Vorjahresvergleich für 10/2025 nicht berechenbar."
    assert _grund(_oktober(hinweise=[vorjahr]), NACH_OKTOBER) is None
    assert _grund(_oktober(hinweise=[vorjahr, satz]), NACH_OKTOBER) == (
        "Für den Monatstext müssen PV-Erzeugung, Einspeisung und Netzbezug den ganzen Monat decken.\n" + satz)
    # Teilwert: die Abdeckung eines Grundwerts deckt den Monat nicht
    def quelle(von, bis):
        return DatenquelleInfo(quelle="mqtt", konfidenz=91, abdeckung_von=von, abdeckung_bis=bis)
    teil = _oktober(feld_quellen={"netzbezug_kwh": quelle(datetime(2026, 10, 26), datetime(2026, 11, 1))})
    assert _grund(teil, NACH_OKTOBER) == (
        "Für den Monatstext müssen PV-Erzeugung, Einspeisung und Netzbezug den ganzen Monat decken.\n"
        "Netzbezug: Werte gibt es nur vom 26.10. bis 31.10.")
    # Gegenprobe: ganze Abdeckung [Monatsanfang, Folgemonatsanfang) bzw. eine nicht-Grundgröße sperren nicht
    ganz = quelle(datetime(2026, 10, 1), datetime(2026, 11, 1))
    assert _grund(_oktober(feld_quellen={g: ganz for g in ("pv_erzeugung_kwh", "einspeisung_kwh",
                                                                       "netzbezug_kwh")}), NACH_OKTOBER) is None
    # Connector-Form: Ende = letzter Zählerstand am Monatsletzten (Tagesabruf früh) ⇒ gedeckt; Tagesebene ohne den
    # Monatsletzten (Ende 31.10. 00:00) ⇒ Teilwert bis zum 30.10.
    connector = quelle(datetime(2026, 9, 30, 1, 30), datetime(2026, 10, 31, 1, 30))
    assert _grund(_oktober(feld_quellen={"netzbezug_kwh": connector}), NACH_OKTOBER) is None
    spaet = quelle(datetime(2026, 10, 26, 1, 30), datetime(2026, 10, 31, 1, 30))
    assert _grund(_oktober(feld_quellen={"netzbezug_kwh": spaet}), NACH_OKTOBER).endswith(
        "\nNetzbezug: Werte gibt es nur vom 26.10. bis 31.10.")
    ohne_letzten = quelle(datetime(2026, 10, 1), datetime(2026, 10, 31))
    assert _grund(_oktober(feld_quellen={"netzbezug_kwh": ohne_letzten}), NACH_OKTOBER).endswith(
        "\nNetzbezug: Werte gibt es nur vom 01.10. bis 30.10.")
    nebenbei = _oktober(feld_quellen={"emob_km": quelle(datetime(2026, 10, 26), datetime(2026, 11, 1))})
    assert _grund(nebenbei, NACH_OKTOBER) is None
    dezember = _antwort(jahr=2025, monat=12, monat_name="Dezember", pv_erzeugung_kwh=1.0, einspeisung_kwh=1.0,
                        netzbezug_kwh=1.0, feld_quellen={"pv_erzeugung_kwh": quelle(datetime(2025, 12, 1),
                                                                                    datetime(2026, 1, 1))})
    assert _grund(dezember, NACH_OKTOBER) is None


def test_zahlformat_und_regionen():
    assert fmt_zahl(1046.5, 0, halb_weg_von_null=True) == "1.047"
    assert fmt_zahl(134.5, 0, halb_weg_von_null=True) == "135"
    assert fmt_zahl(1.005, 2, halb_weg_von_null=True) == "1,00"  # Binärwert 1,00499… — wie der Browser
    assert fmt_zahl(-1242.5, 0, halb_weg_von_null=True) == "-1.243"
    # Gegenprobe: die Vorgabe der bestehenden Aufrufer bleibt halb-gerade
    assert fmt_zahl(1046.5, 0) == "1.046"
    assert region_name("NW") == "Nordrhein-Westfalen"
    assert [region_name(k) for k in ("AT", "CH", "IT")] == ["Österreich", "Schweiz", "Italien"]
    assert region_name(None) is None and region_name("DE") is None and region_name("XX") is None
