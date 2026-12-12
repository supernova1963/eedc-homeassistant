"""Daten-Checker — ein Horizontprofil aus einer Datei, die eedc vor 4.4.0 eingelesen hat (``horizontprofil_alte_datei``; N-872).

Bis 12.12.2026 verwarf der Upload Richtungen unter 0° und danach alle Richtungen: die Höhen wurden nach Richtung sortiert und
als gleichmäßig ab Nord verteilt gespeichert. Aus der Horizont-Ausgabe von PVGIS (Achse 0 = Süd) blieben 25 von 49 Punkten
(Süd über West bis Nord), von PVGIS als volles Rund ab Nord gelesen; ungleich verteilte Dateien verloren ihre Richtungen. Die
Richtungen sind nicht wiederherstellbar — der Befund (WARNING, Sprung «Horizontprofil öffnen» in *Einstellungen →
Solarprognose*) nennt den Weg: Datei neu hochladen oder das Profil löschen bzw. von PVGIS abrufen. Nicht quittierbar; er
verschwindet, sobald das Profil neu hochgeladen, abgerufen oder gelöscht ist.

**Erkennungsregel** (``horizont_profil.alte_upload_gestalt``): seit 12.12.2026 speichert eedc nur 48 oder 360 Werte; die
alten Abrufe tragen 49 Werte mit gleichem erstem und letztem Punkt. Jede andere Länge stammt aus einem alten Upload. Ein alter
Upload, der zufällig 48 oder 360 Werte hat (oder 49 mit gleichem erstem und letztem Wert), wird nicht erkannt — eine Datei in
genau diesem gleichmäßigen Raster ab Nord war auch vorher richtig gelesen. Getroffen wird auch ein alter Upload, der richtig
gelesen war (eine gleichmäßig ab Nord verteilte Datei mit anderer Punktzahl); neu hochladen ändert für ihn nichts an der Rechnung.
"""

from __future__ import annotations

from backend.models.anlage import Anlage
from backend.services.horizont_profil import alte_upload_gestalt

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_block


class HorizontprofilChecks:
    def _check_horizontprofil_alte_datei(self, anlage: Anlage) -> list[CheckErgebnis]:
        werte = anlage.horizont_daten
        if not alte_upload_gestalt(werte):
            return []
        return [CheckErgebnis(
            kategorie=CheckKategorie.STAMMDATEN, schwere=CheckSeverity.WARNING.value, code="horizontprofil_alte_datei",
            meldung="Das hochgeladene Horizontprofil ist vielleicht in falschen Richtungen gespeichert",
            details=(f"Das Horizontprofil dieser Anlage ({len(werte)} Punkte) stammt aus einer Datei, die eedc vor Version "
                     "4.4.0 eingelesen hat. Damals wurden die Richtungen der Datei verworfen; bei der Horizont-Ausgabe von "
                     "PVGIS und bei ungleich verteilten Richtungen liegen die Höhen deshalb in anderen Himmelsrichtungen, und "
                     "die PVGIS-Prognose rechnet damit. Lade die Datei neu hoch oder lösche das Profil, danach die "
                     "PVGIS-Prognose neu abrufen."),
            ziel=ziel_block("stammdaten", "solarprognose"),
            werte={"punkte": len(werte)},
        )]
