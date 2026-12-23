"""Welcher Vorschlag des Monatsabschlusses als Vorgabewert ins leere Feld kommt (N-843).

Entscheid Gernot 7.12.2026 («Weg 1»): «Wichtig ist mir an sich nur, dass der Benutzer diesen ‹nicht gemessenen Vorschlag›
bewusst akzeptieren muss.» Ein Vorschlag, der keine Messung dieses Monats und keine reine Rechnung aus Messungen dieses
Monats ist, steht nicht mehr als Wert im Feld: das Feld bleibt leer, zeigt ihn als Vorschlag, und übernommen wird er durch
Auswählen unter «andere Quelle». Gilt für alle Felder, auch Preise, in «Monat einfügen», «Erfassen» und «Bearbeiten».

**Der eine Ort:** die Tabelle :data:`VORGABE_IM_FELD`. Das Backend setzt das Kennzeichen ``vorgabe`` an jeden Vorschlag
(``api/routes/monatsabschluss/_shared.py::_vorschlag_to_response``); der Client liest es nur
(``frontend/src/lib/erfassungZustand.ts::istVorgabe``). Ein Fall wird mit einer Zeile umgestellt. Die Quelle allein reicht
nicht — ``berechnung`` trägt Messungs-Rechnungen und Schätzungen; deshalb nennt jeder ``berechnung``-Vorschlag seine
Rechnung (``Vorschlag.rechnung``, Konstanten ``RECHNUNG_*``). Ein Schlüssel, der hier fehlt, gilt als nicht gemessen
(nur zur Auswahl) — eine neue Quelle wird erst Vorgabe, wenn sie hier steht.

Drei Grenzfälle hat Gernot am 7.12.2026 entschieden: der zerlegte Connector-Gesamtwert (``local_connector:zerlegt``) und
der Kraftstoffpreis aus der Monatsreihe (``berechnung:kraftstoff_reihe``) bleiben Vorgabewert; der Momentanpreis
(``ha_sensor``) steht nur zur Auswahl.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from backend.services.vorschlag_service import Vorschlag

#: Kennungen der Rechnung an einem Vorschlag der Quelle ``berechnung``.
RECHNUNG_KM_TACHOSTAND = "km_tachostand"            # km = Tachostand Ende − Anfang
RECHNUNG_WP_STROM_SUMME = "wp_strom_summe"          # WP-Gesamtstrom = Heizen + Warmwasser
RECHNUNG_WAERME_JAZ = "waerme_jaz"                  # Wärme = Strom × JAZ (Schätzung)
RECHNUNG_STROMPREIS_STUNDEN = "strompreis_stunden"  # Ø-Strompreis aus den Stundenpreisen des Monats
RECHNUNG_TARIFWECHSEL_TAGE = "tarifwechsel_tage"    # Ø-Strompreis im Monat mit Tarifwechsel, nach Tagen gewichtet (N-887)
RECHNUNG_KRAFTSTOFF_REIHE = "kraftstoff_reihe"      # Kraftstoffpreis aus der Monatsreihe
RECHNUNG_LADEPREIS_BELASTBAR = "ladepreis_belastbar"  # Speicher-Ladepreis aus dyn. Tarif/Börsenpreis
RECHNUNG_LADEPREIS_DUENN = "ladepreis_duenn"        # Speicher-Ladepreis auf dünner Basis

#: ``True`` = Vorgabewert im Feld (Messung dieses Monats oder reine Rechnung aus Messungen dieses Monats);
#: ``False`` = nur zur Auswahl unter «andere Quelle». Schlüssel: Quelle, bei ``berechnung`` ``berechnung:<rechnung>``,
#: beim zerlegten Connector-Gesamtwert ``local_connector:zerlegt``.
VORGABE_IM_FELD: dict[str, bool] = {
    "zaehlerstand": True,
    "ha_statistics": True,           # auch die gemessene 0 («0 — kein Zuwachs»)
    "mqtt_inbound": True,            # auch die gemessene 0
    "local_connector": True,
    "local_connector:zerlegt": True,   # nach kWp/Kapazität zerlegt, Marke kwp_anteil/kapazitaet_anteil (Gernot 7.12.: Vorgabe)
    "gespeichert": True,
    f"berechnung:{RECHNUNG_KM_TACHOSTAND}": True,
    f"berechnung:{RECHNUNG_WP_STROM_SUMME}": True,
    f"berechnung:{RECHNUNG_STROMPREIS_STUNDEN}": True,
    f"berechnung:{RECHNUNG_KRAFTSTOFF_REIHE}": True,   # Gernot 7.12.: Vorgabe
    f"berechnung:{RECHNUNG_LADEPREIS_BELASTBAR}": True,
    "vormonat": False,
    "vorjahr": False,
    "durchschnitt": False,
    "parameter": False,              # Jahresfahrleistung ÷ 12
    f"berechnung:{RECHNUNG_WAERME_JAZ}": False,
    f"berechnung:{RECHNUNG_LADEPREIS_DUENN}": False,
    f"berechnung:{RECHNUNG_TARIFWECHSEL_TAGE}": False,   # Gernot 23.12.2026 (#455): anbieten, nicht vorausfüllen
    "ha_sensor": False,              # Momentanpreis, kein Monatsmittel (Gernot 7.12.: nur zur Auswahl)
    "gespeichert_teil": False,       # gespeicherte Werte erst ab einem Tag im Monat
}


def vorgabe_schluessel(v: "Vorschlag") -> str:
    """Der Schlüssel des Vorschlags in :data:`VORGABE_IM_FELD`."""
    quelle = getattr(v.quelle, "value", v.quelle)
    if quelle == "berechnung":
        return f"berechnung:{v.rechnung}"
    if quelle == "local_connector" and v.abgeleitet:
        return "local_connector:zerlegt"
    return quelle


def ist_vorgabe(v: "Vorschlag") -> bool:
    """Kommt der Vorschlag als Vorgabewert ins leere Feld? Ein unbekannter Schlüssel: nein (nur zur Auswahl)."""
    return VORGABE_IM_FELD.get(vorgabe_schluessel(v), False)
