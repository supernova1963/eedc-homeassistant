"""
Daten-Checker — MQTT-Sensoren gelöschter Anlagen (`MqttExportChecks`, 4.12.2026).

War der Broker beim Löschen einer Anlage nicht erreichbar, oder wurde sie gelöscht, bevor «Anlage löschen» ihre Sensoren
mitnahm, stehen ihre MQTT-Sensoren weiter in Home Assistant — mit dem letzten Wert, ohne Anlage in eedc, und der Knopf
«Sensoren entfernen» geht nicht mehr. Der Befund (INFO, Aktion «MQTT-Sensoren gelöschter Anlagen entfernen») gehört keiner
Anlage und steht bei jeder gleich.

⛔ **Kein Broker im Prüflauf.** Der Erzeuger liest nur die Ablage des Nacht-Laufs (``services/mqtt_export_reste.py::lesen``,
zwei Abfragen): die Erkennung lauscht 1,5 s am Broker, an einem stummen Host 5 s (gemessen 4.12.2026) — das darf den
Checker nicht verlangsamen. Ohne eingerichteten Export oder bei zuletzt nicht erreichbarem Broker gibt es keine Zeile.

N-837 (5.12.2026): hängen mehrere eedc-Installationen am selben Broker, meldet jede die Anlagen-Nummern der anderen. Der
Befund nennt deshalb je Nummer den Gerätenamen aus der Discovery und sagt, dass die Nummer auch einer anderen Installation
gehören kann — der Knopf nähme deren Sensoren samt gespeichertem Monatsabschluss vom Broker. Der Anwender entscheidet.
"""

from __future__ import annotations

from datetime import datetime

from backend.models.anlage import Anlage

from .kategorien import Aktion, CheckErgebnis, CheckKategorie, CheckSeverity


def _stand(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return "unbekannt"


def _zeile(eintrag: dict) -> str:
    from backend.services.mqtt_export_reste import nummer_mit_geraet

    nummer, z = nummer_mit_geraet(eintrag), eintrag.get("sensoren")
    if z is None:
        return (f"{nummer}: beim Löschen war der Broker nicht erreichbar — wie viele Sensoren es sind, zählt eedc in der "
                "nächsten Nacht.")
    return f"{nummer}: {z} {'Sensor' if z == 1 else 'Sensoren'}."


class MqttExportChecks:
    async def _check_mqtt_export_reste(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.services.mqtt_export_reste import lesen, nummer_mit_geraet

        reste = await lesen(self.db)
        if not reste:
            return []
        nummern = [a["nummer"] for a in reste]
        gezaehlt = [a["sensoren"] for a in reste if a.get("sensoren") is not None]
        stand = _stand(max(a.get("stand") or "" for a in reste))
        anzahl = len(nummern)
        meldung = (f"Home Assistant führt MQTT-Sensoren von eedc unter {anzahl} "
                   f"{'Anlagen-Nummer, zu der' if anzahl == 1 else 'Anlagen-Nummern, zu denen'} es in dieser "
                   f"eedc-Installation keine Anlage gibt: {', '.join(nummer_mit_geraet(a) for a in reste)} — Stand {stand}.")
        details = ("Meist gehören sie zu einer gelöschten Anlage: dann zeigen sie ihren letzten Wert, und «Sensoren "
                   "entfernen» bei der Anlage geht nicht mehr, weil es die Anlage nicht mehr gibt. Die Nummer kann aber auch "
                   "einer anderen eedc-Installation am selben Broker gehören – dann werden ihre Sensoren laufend "
                   "aktualisiert, und der Knopf entfernt sie samt ihrem gespeicherten Monatsabschluss. Der Gerätename in "
                   "Klammern zeigt, zu welcher Anlage die Sensoren gehören.\n\n" + "\n".join(_zeile(a) for a in reste))
        return [CheckErgebnis(
            kategorie=CheckKategorie.MQTT_EXPORT_RESTE, schwere=CheckSeverity.INFO, code="mqtt_export_reste",
            meldung=meldung, details=details, action=Aktion("mqtt_reste_entfernen", {}),
            werte={"nummern": nummern, "sensoren": sum(gezaehlt) if gezaehlt else None},
        )]
