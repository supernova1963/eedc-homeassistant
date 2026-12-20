"""«Ein Sensor je Feld», Nachtrag N13, P3 — die Randstunde zählt jedes Gerät, für das der Kanal sie führt (Variante B,
Entscheid Master 30.11.2026 nach Gernots Einwand; Fund der Lab-Nachmessung rc52, Anlage 6, 18.11.2026).

An einem Bestandstag vor einem Kanal-Tag nimmt der Tag die Stunde D 23–24 aus dem Kanal dazu (``kanal/tagesnaht.py``, H62 = A).
Bis N13 zählte die Aufteilung (``/tage``, *Energieprofil → Monat* Kategorien, *Cockpit*) sie nur für Schlüssel, die die
Tageszeile trägt, der Kopf von *Energieprofil → Monat* (Summe der Stundentabelle, ``pv_kw``) dagegen ganz — ein Gerät, dessen
erste Stunde in Home Assistant die Randstunde ist, fehlte in der Aufteilung. Seit N13 zählt der Schlüssel mit dem Wert der
Randstunde in allen Sichten (``tagesnaht._plus_minus``, ``neue_schluessel``) — eedc zeigt, was Home Assistant führt. Ein Feld,
dessen Werte gelöscht sind («Daten vor der Änderung löschen»), trägt die Randstunde nicht und bleibt «—».

Welt der Probe N2 in test_ein_sensor_je_feld_2t.py: 31.10. Bestandstag vor dem Kanal-Tag 01.11., PV-Modul 1 (0,6 kWh/h), PV-Modul 3
(2,0), ein neues PV-Modul 5 (0,5) mit eigenem Kanal ab 31.10. 22:00. Stehende Uhr; läuft mit ``TZ=Europe/Berlin`` und
``TZ=Pacific/Auckland``. Schwesterdateien: test_ein_sensor_je_feld_2t.py, test_ein_sensor_je_feld_n11.py.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

import backend.tests.test_ein_sensor_je_feld_2t as T2
import backend.tests.welt_feld_keine as K
import backend.tests.welt_stundenlauf as P
from backend.tests.welt_stundenlauf import stehende_uhr  # noqa: F401

D31, N01 = date(2026, 10, 31), date(2026, 11, 1)


async def _sichten(w) -> dict:
    """Kopf und Aufteilung *Energieprofil → Monat* (Oktober), *Cockpit → Monat* (Oktober), Σ ``/tage`` (PV-Schlüssel) im
    Oktober, die PV-Schlüssel des 31.10. in ``/tage``, ``pv_5`` am 01.11. und ``/stunden`` (Σ ``pv_kw``) am 31.10."""
    from backend.api.routes.aktueller_monat import get_aktueller_monat
    from backend.api.routes.energie_profil.monat import get_monatsauswertung
    from backend.api.routes.energie_profil.serien import get_stundenwerte
    from backend.api.routes.energie_profil.tage import get_tages_zusammenfassungen
    from backend.services.kanal import merken

    P.frisch(w)
    merken.invalidiere(w.a.id)
    m = await get_monatsauswertung(w.a.id, 2026, 10, 10, w.db)
    cockpit = await get_aktueller_monat(w.a.id, 2026, 10, w.db)
    tage = await get_tages_zusammenfassungen(w.a.id, date(2026, 10, 1), N01, w.db)
    st = await get_stundenwerte(w.a.id, D31, w.db)
    await w.db.rollback()
    merken.invalidiere(w.a.id)

    def pv(t):
        return sum(v for k, v in (t.komponenten_kwh or {}).items() if k.startswith("pv_") and v is not None)

    je_tag = {t.datum: t for t in tage}
    return {"kopf": round(m.pv_kwh, 2), "aufteilung": next((k.kwh for k in m.kategorien if k.kategorie == "pv_module"), None),
            "cockpit_monat": round(cockpit.pv_erzeugung_kwh, 2),
            "tage_monat": round(sum(pv(t) for t in tage if t.datum <= D31), 2),
            "tag_31": {k: v for k, v in sorted((je_tag[D31].komponenten_kwh or {}).items()) if k.startswith("pv_")},
            "pv_5_am_01": (je_tag[N01].komponenten_kwh or {}).get("pv_5") if N01 in je_tag else None,
            "stunden_31": round(sum(z.pv_kw or 0.0 for z in st.stunden), 2)}


async def _tag_ohne_schluessel(w) -> None:
    """Lage Lab Anl. 6 (18.11.): die erste messbare Stunde des neuen Moduls ist die Randstunde — die Tageszeile des 31.10.
    trägt keinen Schlüssel ``pv_5``. Nachgestellt: die Stunde 22–23 des Moduls 5 (Slot 23) aus Tageszeile und Stundenzeile
    genommen; der Kanal führt die Randstunde 23–24 weiter (0,5)."""
    from sqlalchemy import text

    await w.db.execute(text("update tages_zusammenfassung set komponenten_kwh = json_remove(komponenten_kwh, '$.pv_5') "
                            "where anlage_id = :a and datum = :d"), {"a": w.a.id, "d": D31.isoformat()})
    await w.db.execute(text("update tages_energie_profil set pv_kw = round(pv_kw - 0.5, 3), "
                            "komponenten = json_remove(komponenten, '$.pv_5') where anlage_id = :a and datum = :d and stunde = 23"),
                       {"a": w.a.id, "d": D31.isoformat()})
    await w.db.commit()


async def _geloescht(w) -> None:
    """Gegenfall: PV-Modul 5 auf «Keine» mit «Daten vor der Änderung löschen» — seine Werte und Kanalzeilen sind gelöscht."""
    r = await K.setzen(w, "inv_energy_5_pv_erzeugung_kwh", {"quelle": "keine", "grund": "loeschen"})
    assert r.get("gespeichert") and [x["art"] for x in r["korrektur"]] == ["loeschen"], r


#: Soll je Lage: PV-Schlüssel des 31.10. in ``/tage`` und Σ ``pv_kw`` in ``/stunden`` (Kalendertag im Beginn-Raster; die
#: Stunde 30.10. 23–24 steht dort unter dem 30.10., die Tagesliste zählt sie dem 31.10. zu — BERECHNUNGEN, R5).
_SOLL = {"ohne_schluessel": ({"pv_1": 15.0, "pv_3": 50.0, "pv_5": 0.5}, 62.9),
         "mit_schluessel": ({"pv_1": 15.0, "pv_3": 50.0, "pv_5": 1.0}, 63.4)}


@pytest.mark.parametrize("lage", list(_SOLL))
async def test_n13_randstunde_zaehlt_jedes_geraet_das_der_kanal_fuehrt(db, monkeypatch, stehende_uhr, lage):  # noqa: F811
    """«ohne_schluessel» (``_tag_ohne_schluessel``, Lage Lab Anl. 6 18.11.): die Randstunde trägt ``pv_5`` = 0,5, die
    Tageszeile nicht ⇒ ``pv_5`` zählt am 31.10. mit 0,5 in jeder Sicht: Kopf = Σ ``/tage`` (325,5); die Aufteilung nach
    Kategorie zeigt seit Lauf 10 im Oktober keinen Balken (Regel B, Kommentar unten). Gegenfall «mit_schluessel» (Welt N2 unverändert): die Tageszeile trägt ``pv_5`` (22–23 Uhr) ⇒ 2 × 0,5 = 1,0, 326,0.
    Sprengsatz (Bericht N13, Kopie mit ``tagesnaht.py`` von d219a7cb5, Schlüssel-Regel) ⇒ «ohne_schluessel»: ``pv_5`` fehlt am
    31.10., Σ ``/tage`` 325,0 gegen Kopf 325,5 (die Aufteilung war bis Lauf 10 dieselbe Σ der Tageszeilen)."""
    w = await K.welt(db, monkeypatch)
    r = await T2._n2_neues_geraet(w, monkeypatch)
    assert r.get("gespeichert"), r
    P.UHR.stelle(K.WECHSEL + timedelta(hours=3))
    if lage == "ohne_schluessel":
        await _tag_ohne_schluessel(w)
    ist = await _sichten(w)
    print("N13 P3", lage, ist)
    tag_soll, stunden_soll = _SOLL[lage]
    assert (ist["tag_31"], ist["stunden_31"]) == (tag_soll, stunden_soll), ist
    assert ist["kopf"] == ist["tage_monat"], ist
    # Lauf 10 (Regel B): die Balken nach Kategorie kommen aus den Monats-Fakten. Der Oktober ist ein vergangener Monat ohne
    # Abschluss, die Tage (ab 27.10.) tragen ihn nicht (N7 Q1) und die fünfte Quelle gilt nicht
    # (``aktueller_monat._summen_der_tagesebene`` ⇒ ``None``) ⇒ kein Balken. Bis Lauf 10 war die Aufteilung die Σ der
    # Tageszeilen (= Kopf).
    assert ist["aufteilung"] is None, ist
    # *Cockpit → Monat* liest den Oktober aus dem Kanal; dort steht die Stunde 22–23 des Moduls 5, die die Nachstellung nur
    # dem Bestandstag genommen hat (+ 0,5). In der Lab-Lage führt der Kanal sie nicht (gemessen: Cockpit = Kopf).
    assert ist["cockpit_monat"] == round(ist["kopf"] + (0.5 if lage == "ohne_schluessel" else 0.0), 2), ist


async def test_n13_geloeschtes_feld_bleibt_in_allen_sichten_leer(db, monkeypatch, stehende_uhr):  # noqa: F811
    """Gegenfall: PV-Modul 5 mit «Daten vor der Änderung löschen» auf «Keine» (``_geloescht``) — seine Kanalzeilen sind
    gelöscht, die Randstunde des 31.10. trägt ``pv_5`` nicht ⇒ ``pv_5`` bleibt am 31.10. und 01.11. «—», Kopf = Σ ``/tage``
    (*Cockpit → Monat* zeigt in dieser Welt nach dem Löschen 325,0 gegen 460,2 — in d219a7cb5 ebenso, nicht Gegenstand von
    N13, Bericht; seit Lauf 10 steht die Aufteilung nach Kategorie bei der Kennzahl, 325,0). Gemessen (Bericht N13): nach dem Löschen hat der 31.10. keine Randstunde mehr (der Tag wird neu
    gebildet); auch mit Kanalzeilen, die das Löschen stehen lässt, und Lesern ohne die Bedingung «Quelle nicht verworfen» bleibt
    ``pv_5`` leer — der Schutz liegt im Neubilden, nicht in ``tagesnaht``; die Probe hält das Ergebnis fest."""
    import backend.services.kanal.tagesnaht as TN

    w = await K.welt(db, monkeypatch)
    r = await T2._n2_neues_geraet(w, monkeypatch)
    assert r.get("gespeichert"), r
    P.UHR.stelle(K.WECHSEL + timedelta(hours=3))
    await _geloescht(w)
    P.frisch(w)
    n = (await TN.naehte(w.db, w.a.id, [D31])).get(D31)
    rand = None if n is None or n.ende is None else n.ende.komponenten.get("pv_5")
    await w.db.rollback()
    ist = await _sichten(w)
    print("N13 P3 geloescht", rand, ist)
    assert rand is None, rand
    assert "pv_5" not in ist["tag_31"] and ist["pv_5_am_01"] is None, ist
    assert ist["kopf"] == ist["tage_monat"], ist
    # Lauf 10: nach dem Löschen gilt im Oktober die fünfte Quelle (``_summen_der_tagesebene`` trägt den Monat) — der Balken
    # kommt aus den Monats-Fakten und steht bei der Kennzahl daneben (*Cockpit → Monat* 325,0), nicht bei der Σ der
    # Tageszeilen (bis Lauf 10: Aufteilung = Kopf).
    assert ist["aufteilung"] == ist["cockpit_monat"], ist
