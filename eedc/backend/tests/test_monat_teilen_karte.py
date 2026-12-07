"""Monatskarte — der Zeilen-Plan, das Bild und die Route ``GET /api/monat-teilen/{id}/bild`` (Bauplan «Monatstext und
Monatskarte» 6.12.2026, Abschnitte 5, 6, 10).

Der Plan wird mit fester Zeichenbreite geprüft (12 px je Zeichen, ``mass``), das Bild nur an Maßen, Modus und Farben an
Punkten, deren Lage der Plan liefert — kein Pixelvergleich ganzer Bilder über Schriftversionen. Keine eigene Testwelt: die
Inhalte entstehen über ``baue_inhalt`` aus gebauten Monats-Antworten, die Route an der leichten ``db``-Welt der Schwester.

Schwestern: ``test_monat_teilen_inhalt.py`` (Regeln, aus denen der Inhalt entsteht) · ``test_monat_teilen_route.py`` (Text-Route,
``_seed``) · ``test_aktueller_monat_datenquellen_prioritaet.py`` (die Monats-Antwort).
"""

from __future__ import annotations

import io
from datetime import date

import pytest
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import delete

from backend.api.routes import monat_teilen as route
from backend.models import Monatsdaten
from backend.services.monat_teilen import karte
from backend.services.monat_teilen.farben import ROLLEN_FARBEN, THEMEN
from backend.services.monat_teilen.inhalt import GeraeteZeile, Kennzahl, MonatsInhalt
from backend.tests.test_monat_teilen_route import JAHR, MONAT, _ohne_aussenquellen, _seed

ZEICHEN = 12


def _mass(text: str, schnitt: str, groesse: int) -> float:
    return len(text) * ZEICHEN


def _kennzahlen(n: int) -> tuple[Kennzahl, ...]:
    rollen = ["pv", "direktverbrauch", "eigenverbrauch", "autarkie", "ertrag_je_kwp", "einspeisung", "netzbezug"]
    return tuple(Kennzahl(r, f"Titel {r}", f"{100 + i}", "kWh") for i, r in enumerate(rollen[:n]))


def _inhalt(**abw) -> MonatsInhalt:
    felder = dict(monat_titel="Oktober 2026", kwp="12,3", region="Nordrhein-Westfalen", kennzahlen=_kennzahlen(7),
                  community="Ertrag je kWp in der Community: Ø 72 kWh/kWp aus 312 Anlagen",
                  geraete=tuple(GeraeteZeile(f"Gerät {i}", ("1 kWh",), 1) for i in range(3)), euro=None, hinweis=True)
    felder.update(abw)
    return MonatsInhalt(**felder)


def _texte(plan: karte.KartenPlan) -> list[str]:
    return [e.text for e in plan.elemente if isinstance(e, karte.Text)]


def _kacheln(plan: karte.KartenPlan) -> list[karte.Flaeche]:
    return [e for e in plan.elemente if isinstance(e, karte.Flaeche) and e.ton == "tile"]


def test_plan_raster_ueberlauf_umbruch():
    # Raster: 6 Kacheln ⇒ 3 Zeilen, alle halbe Breite; jede Kennzahl und jede Gerätezeile steht wörtlich im Plan
    plan = karte.plane_karte(_inhalt(), _mass)
    assert plan.raster_zeilen == 3
    raster = _kacheln(plan)[1:]
    assert len(raster) == 6 and {round(k.x1 - k.x0) for k in raster} == {karte.RASTER_SPALTE}
    texte = _texte(plan)
    assert all(k.wert in texte and k.titel in texte for k in _inhalt().kennzahlen)
    assert {"Gerät 0", "Gerät 1", "Gerät 2", "1 kWh"} <= set(texte)
    assert "energy.raunet.eu" in texte and "MONATSBILANZ PV-ANLAGE" in texte and "12,3 kWp" in texte
    # ungerade Zahl (ohne Speicher: 5 Raster-Kacheln) ⇒ die erste nimmt die volle Breite, dann zwei Zeilen zu zwei
    plan = karte.plane_karte(_inhalt(kennzahlen=_kennzahlen(1) + _kennzahlen(7)[2:]), _mass)
    breiten = [round(k.x1 - k.x0) for k in _kacheln(plan)[1:]]
    assert plan.raster_zeilen == 3 and breiten == [karte.INHALT_BREITE] + [karte.RASTER_SPALTE] * 4

    # Überlauf: sieben einzeilige Gerätezeilen mit Community ⇒ vier gezeichnet, «+ n weitere Geräte» zählt Geräte
    sieben = tuple(GeraeteZeile(f"Gerät {i}", ("1 kWh",), 2 if i == 6 else 1) for i in range(7))
    plan = karte.plane_karte(_inhalt(geraete=sieben), _mass)
    assert (plan.geraete_gezeigt, plan.weitere_geraete) == (4, 4)
    assert "+ 4 weitere Geräte" in _texte(plan) and "Gerät 4" not in _texte(plan)
    # Mockup-Gegenrechnung (Bauplan 6.3, Halt-Punkt 7): mit Community passen fünf einzeilige Zeilen, ohne Community sieben
    assert karte.plane_karte(_inhalt(geraete=sieben[:5]), _mass).geraete_gezeigt == 5
    plan = karte.plane_karte(_inhalt(geraete=sieben, community=None), _mass)
    assert (plan.geraete_gezeigt, plan.weitere_geraete) == (7, 0)
    assert not [t for t in _texte(plan) if t.startswith("+ ")] and "energy.raunet.eu" not in _texte(plan)
    assert karte.weitere_text(1) == "+ 1 weiteres Gerät" and karte.weitere_text(3) == "+ 3 weitere Geräte"

    # Umbruch (Entscheid Master 6.12.2026): gefüllt, so wenige Zeilen wie möglich; «(2 Geräte)» bleibt zusammen, der
    # Gedankenstrich am Wort davor; Zeilenhöhe ×2
    z = karte.setze_zeile(GeraeteZeile("Balkonkraftwerk (2 Geräte)", ("45 kWh erzeugt",), 2), _mass)
    assert z.titel == ("Balkonkraftwerk", "(2 Geräte)") and z.hoehe == 2 * karte.GERAET_ZEILE
    z = karte.setze_zeile(GeraeteZeile("Wärmepumpe Nibe S1255 Erdwärme", ("Arbeitszahl 3,76",), 1), _mass)
    assert z.titel == ("Wärmepumpe Nibe", "S1255 Erdwärme")   # Gegenprobe zur alten Regel «erstes Wort allein»
    z = karte.setze_zeile(GeraeteZeile("Sonstiges – Abgabe an Dritte", ("30 kWh an Dritte abgegeben",), 1), _mass)
    assert z.titel == ("Sonstiges – Abgabe", "an Dritte")
    # ein Wort breiter als die Spalte sprengt die Karte nicht: nach Zeichen geteilt, keine Zeile über 240 px
    assert karte.setze_zeile(GeraeteZeile("A" * 25, ("x",), 1), _mass).titel == ("A" * 20, "A" * 5)
    assert karte.setze_zeile(GeraeteZeile("Wärmepumpe " + "X" * 25, ("x",), 1), _mass).titel == (
        "Wärmepumpe", "X" * 20, "X" * 5)
    # mit echter Schrift (DejaVu fett 24): «Speicher (2 Geräte)» zweizeilig wie im Mockup; beim langen Namen sind drei Zeilen
    # das Minimum («Wärmepumpe Nibe» 258 px und «Nibe S1255 Erdwärme» 300 px passen nicht in 240); das überbreite Wort
    # bleibt in der Spalte
    echt = karte.lade_schriften().mass
    assert karte.setze_zeile(GeraeteZeile("Speicher (2 Geräte)", ("x",), 2), echt).titel == ("Speicher", "(2 Geräte)")
    assert karte.setze_zeile(GeraeteZeile("Wärmepumpe Nibe S1255 Erdwärme", ("x",), 1), echt).titel == (
        "Wärmepumpe", "Nibe S1255", "Erdwärme")
    assert karte.setze_zeile(GeraeteZeile("Wärmepumpe Keller Nord", ("x",), 1), echt).titel == (
        "Wärmepumpe", "Keller Nord")
    lang = karte.setze_zeile(GeraeteZeile("Wärmepumpenaußeneinheitsgehäuseheizung", ("x",), 1), echt).titel
    assert len(lang) > 1 and "".join(lang) == "Wärmepumpenaußeneinheitsgehäuseheizung"
    assert all(echt(t, karte.FETT, karte.GERAET_GROESSE) <= karte.TITEL_SPALTE for t in lang)
    # Wertzeile: Teile füllen bis 692 px (57 Zeichen), dann neue Zeile ohne führenden Punkt
    teile = ("Arbeitszahl 3,76", "Heizen 3,80", "Warmwasser 3,53", "Kühlen 3,00")
    z = karte.setze_zeile(GeraeteZeile("Wärmepumpe", teile, 1), _mass)
    assert z.werte == ("Arbeitszahl 3,76 · Heizen 3,80 · Warmwasser 3,53", "Kühlen 3,00")
    assert z.hoehe == 2 * karte.GERAET_ZEILE
    # Gegenprobe: was passt, bleibt eine Zeile
    assert karte.setze_zeile(GeraeteZeile("Speicher", teile[:2], 1), _mass).hoehe == karte.GERAET_ZEILE

    # Fuß: nebeneinander (Hinweis rechtsbündig), zu breit ⇒ untereinander und linksbündig
    plan = karte.plane_karte(_inhalt(euro="242,89 €"), _mass)
    hinweis = next(e for e in plan.elemente if isinstance(e, karte.Text) and e.text.startswith("Erstellt mit"))
    assert plan.fuss_gestapelt is False and hinweis.x > karte.RAND_SEITE
    plan = karte.plane_karte(_inhalt(euro="-1.234.567.890,12 €"), _mass)
    hinweis = next(e for e in plan.elemente if isinstance(e, karte.Text) and e.text.startswith("Erstellt mit"))
    assert plan.fuss_gestapelt is True and hinweis.x == karte.RAND_SEITE
    # alles aus: kein Fuß, keine Region — die kWp bleibt
    plan = karte.plane_karte(_inhalt(region=None, community=None, hinweis=False), _mass)
    assert not [t for t in _texte(plan) if "Erstellt" in t or "Nordrhein" in t] and "12,3 kWp" in _texte(plan)


def test_bild_hell_dunkel():
    """Echte Schrift: PNG 1080 × 1350 RGB; Hintergrund je Thema, Farbpunkte PV und Netzbezug in beiden Themen gleich."""
    inhalt = _inhalt()
    punkte = {e.rolle: e for e in karte.plane_karte(inhalt, karte.lade_schriften().mass).elemente
              if isinstance(e, karte.Punkt)}
    assert set(punkte) == set(ROLLEN_FARBEN)

    def _rgb(hex_: str) -> tuple[int, int, int]:
        return tuple(int(hex_[i:i + 2], 16) for i in (1, 3, 5))

    bilder = {}
    for thema in ("hell", "dunkel"):
        bild = Image.open(io.BytesIO(karte.zeichne_karte(inhalt, thema)))
        assert (bild.format, bild.size, bild.mode) == ("PNG", (1080, 1350), "RGB")
        assert bild.getpixel((10, 10)) == _rgb(THEMEN[thema]["bg"])
        for rolle in ("pv", "netzbezug"):
            p = punkte[rolle]
            assert bild.getpixel((round(p.mitte_x), round(p.mitte_y))) == _rgb(ROLLEN_FARBEN[rolle][1]), (thema, rolle)
        bilder[thema] = bild
    # Gegenprobe: die Kachelfläche wechselt mit dem Thema
    kachel = _kacheln(karte.plane_karte(inhalt, karte.lade_schriften().mass))[0]
    mitte = (round(kachel.x1) - 60, round(kachel.y0) + 40)
    assert bilder["hell"].getpixel(mitte) == _rgb(THEMEN["hell"]["tile"])
    assert bilder["dunkel"].getpixel(mitte) == _rgb(THEMEN["dunkel"]["tile"])


async def test_schrift_fehlt_und_bild_route(db, monkeypatch):
    _ohne_aussenquellen(monkeypatch)
    monkeypatch.setattr(route, "_heute", lambda: date(2026, 12, 6))
    anlage_id = await _seed(db)

    async def _bild(**parameter):
        return await route.get_monatskarte(anlage_id, jahr=JAHR, monat=MONAT, db=db, **parameter)

    antwort = await _bild(thema="dunkel", euro=True)
    assert antwort.status_code == 200 and antwort.media_type == "image/png"
    assert antwort.headers["content-disposition"] == 'attachment; filename="eedc-monatskarte-2026-04-dunkel.png"'
    assert antwort.headers["cache-control"] == "no-store"
    assert Image.open(io.BytesIO(antwort.body)).size == (1080, 1350)

    # Schrift fehlt ⇒ SchriftFehlt, die Route antwortet 503 mit dem Wortlaut — nie ein Bild mit Ersatzzeichen
    monkeypatch.setattr(karte, "SCHRIFT_PFAD_FETT", "/gibt/es/nicht/DejaVuSans-Bold.ttf")
    with pytest.raises(karte.SchriftFehlt):
        karte.lade_schriften()
    with pytest.raises(HTTPException) as fehler:
        await _bild()
    assert fehler.value.status_code == 503
    assert fehler.value.detail == ("Das Bild braucht die Schrift DejaVu Sans, sie fehlt auf diesem System. "
                                   "Den Monatstext kannst du trotzdem kopieren.")

    # Gegenprobe: kein Monatstext ⇒ kein Bild, 409 mit dem Grund (der Grund geht der Schrift vor); fehlende Anlage 404
    monkeypatch.setattr(route, "_heute", lambda: date(JAHR, MONAT, 30))
    with pytest.raises(HTTPException) as fehler:
        await _bild()
    assert fehler.value.status_code == 409
    assert fehler.value.detail == "Der Monat läuft noch. Den Monatstext gibt es ab dem ersten Tag des Folgemonats."
    with pytest.raises(HTTPException) as fehler:
        await route.get_monatskarte(9999, jahr=JAHR, monat=MONAT, db=db)
    assert fehler.value.status_code == 404
    # Gegenprobe Monatsabschluss (Entscheid 7.12.2026): ohne gespeicherte Monatszeile 409 mit demselben Grund wie der Text
    monkeypatch.setattr(route, "_heute", lambda: date(2026, 12, 6))
    await db.execute(delete(Monatsdaten).where(Monatsdaten.anlage_id == anlage_id))
    await db.commit()
    with pytest.raises(HTTPException) as fehler:
        await _bild()
    assert fehler.value.status_code == 409
    assert fehler.value.detail.startswith("Für diesen Monat gibt es keinen Monatsabschluss.")
