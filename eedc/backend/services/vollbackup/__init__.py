"""Vollbackup — alle Daten einer oder aller Anlagen als ZIP, mit den Zugangsdaten (Entscheid Gernot 7.12.2026; Bauplan «Vollbackup», Fassung 2, 7.12.2026).

Stand S1 (Sichern): ``sichern`` (eine Lese-Transaktion, Spalten nur aus dem Register, Profil Backup in
``services/diagnose_paket/register.py``) · ``ablage`` (die Ablage des Diagnose-Pakets im Namensraum «vollbackup»). S2 (Prüfen und
Vorschau): ``pruefen`` · ``buehne`` · ``vorschau``. S3 (Zurückschreiben des Ganzen beim Start): ``auftrag`` (Bestätigen, Start-Schritt
in ``core/database.py::init_db``, Ergebnis) · ``rueckspiel`` (die Transaktion) · ``sicherheit`` (Sicherheits-Backup). Die Routen
(``api/routes/vollbackup.py``) hängen bis S6 nur mit ``EEDC_VOLLBACKUP_BAU=1`` in der App (B-8). Kein Import hier.
"""
