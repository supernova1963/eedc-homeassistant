"""N-843 (Entscheid Gernot 7.12.2026, «Weg 1»): nur ein Vorschlag aus einer Messung dieses Monats oder einer reinen Rechnung
aus Messungen dieses Monats kommt als Vorgabewert ins leere Feld des Monatsformulars; jeder andere steht dort nur zur
Auswahl. Die Einteilung steht an einem Ort (``services/vorschlag_vorgabe.py::VORGABE_IM_FELD``), die Antwort trägt sie als
``vorgabe`` (``_vorschlag_to_response``), der Client liest nur. Ohne Datenbank, ohne Welt."""

from __future__ import annotations

import pytest

from backend.api.routes.monatsabschluss._shared import _vorschlag_to_response
from backend.services import vorschlag_vorgabe as vv
from backend.services.vorschlag_service import Vorschlag, VorschlagQuelle as Q


def _v(quelle, rechnung=None, abgeleitet=None) -> Vorschlag:
    return Vorschlag(wert=1.0, quelle=quelle, konfidenz=50, beschreibung="", rechnung=rechnung, abgeleitet=abgeleitet)


@pytest.mark.parametrize("v, vorgabe", [
    (_v(Q.ZAEHLERSTAND), True), (_v(Q.HA_STATISTICS), True), (_v(Q.MQTT_INBOUND), True), (_v(Q.GESPEICHERT), True),
    (_v(Q.LOCAL_CONNECTOR), True), (_v(Q.LOCAL_CONNECTOR, abgeleitet="kwp_anteil"), True),
    (_v(Q.BERECHNUNG, vv.RECHNUNG_KM_TACHOSTAND), True), (_v(Q.BERECHNUNG, vv.RECHNUNG_WP_STROM_SUMME), True),
    (_v(Q.BERECHNUNG, vv.RECHNUNG_STROMPREIS_STUNDEN), True), (_v(Q.BERECHNUNG, vv.RECHNUNG_KRAFTSTOFF_REIHE), True),
    (_v(Q.BERECHNUNG, vv.RECHNUNG_LADEPREIS_BELASTBAR), True),
    (_v(Q.VORMONAT), False), (_v(Q.VORJAHR), False), (_v(Q.DURCHSCHNITT), False), (_v(Q.PARAMETER), False),
    (_v(Q.BERECHNUNG, vv.RECHNUNG_WAERME_JAZ, "jaz_vorschlag"), False), (_v(Q.BERECHNUNG, vv.RECHNUNG_LADEPREIS_DUENN), False),
    (_v(Q.HA_SENSOR), False), (_v(Q.GESPEICHERT_TEIL), False), (_v(Q.BERECHNUNG, vv.RECHNUNG_TARIFWECHSEL_TAGE), False),
    # Gegenprobe: eine Rechnung ohne Kennung und eine unbekannte Quelle sind keine Vorgabe — die Quelle allein reicht nicht
    (_v(Q.BERECHNUNG), False), (_v(Q.CRON_SNAPSHOT), False),
], ids=lambda x: x if isinstance(x, bool) else vv.vorgabe_schluessel(x))
def test_einteilung_und_antwort(v, vorgabe):
    assert vv.ist_vorgabe(v) is vorgabe
    assert _vorschlag_to_response(v).vorgabe is vorgabe
