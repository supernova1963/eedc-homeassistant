"""Vollbackup — bereitstellen und herunterladen (Bauplan «Vollbackup» 7.12.2026, Stufe S1), prüfen und Vorschau (Stufe S2),
bestätigen und Ergebnis (Stufe S3: das Zurückspielen selbst läuft beim nächsten Start, ``services/vollbackup/auftrag.py``), einzelne
Teile zurückholen und die gesicherten Zuordnungen anzeigen (Stufe S4, ``services/vollbackup/teile.py``).

**Seit S6 (Oberfläche) immer eingehängt** — der Bau-Schalter B-8 ist entfallen. Die Datei enthält die Zugangsdaten (Entscheid
Gernot 7.12.2026); ``GET /bereitstellen`` und ``GET /sicherung/bereitstellen`` (eine der drei Sicherungen vor dem Zurückspielen,
S6) stehen deshalb unter der Einstellungs-Sperre, wenn eine PIN gesetzt ist (``core/sperre.py::LESEND_GESPERRT``) — Herunterladen
nur mit der Marke daraus. ``POST /pruefen`` und ``POST /bestaetigen`` schreiben und stehen ohnehin darunter. Kein Zugangswert steht
je in einer Antwort.
"""

import logging
from typing import Optional, Union

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()


def _umfang(anlage: str) -> Union[int, str]:
    from backend.services.vollbackup.ablage import ALLE

    if anlage == ALLE:
        return ALLE
    if anlage.isascii() and anlage.isdigit():         # «²» ist für isdigit eine Ziffer, für int nicht (Nachmessung S1 Nr. 10)
        return int(anlage)
    raise HTTPException(status_code=422, detail="anlage: Nummer der Anlage oder «alle»")


@router.get("/bereitstellen")
async def vollbackup_bereitstellen(anlage: str = Query(..., description="Nummer der Anlage oder `alle`")):
    """
    Vollbackup einer Anlage oder aller Anlagen bereitstellen — nur lesend. Baut die ZIP-Datei in die Ablage und antwortet
    mit Marke, Dateiname, Größe, `gueltig_s`, Zeilen, Dateien, `sicherungen_ausgelassen` und `hinweis` (der Satz für die
    Oberfläche: die Datei enthält Kennwörter); bei gesetzter PIN nur entsperrt; heruntergeladen wird mit `GET /herunterladen?anlage=…&marke=…`. Scheitert ein Teil, gibt es
    keine Datei (500 mit Grund).
    """
    from backend.services.diagnose_paket.bereinigung import bereinige_log
    from backend.services.vollbackup.sichern import bereitstellen

    umfang = _umfang(anlage)
    try:
        return await bereitstellen(umfang)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:  # noqa: BLE001 — V-5: keine Datei, Grund im Fehlertext
        logger.warning("Vollbackup %s: %s", anlage, type(e).__name__, exc_info=True)
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {bereinige_log(str(e))}")


@router.get("/sicherung/bereitstellen")
async def vollbackup_sicherung_bereitstellen(name: str = Query(..., description="Name aus `GET /ergebnis` → `sicherungen`")):
    """
    Eine der letzten drei Sicherungen vor dem Zurückspielen (``services/vollbackup/sicherheit.py``) zum Herunterladen bereitstellen —
    nur lesend; Antwort wie `GET /bereitstellen` (Marke, Dateiname, Größe, `gueltig_s`, `hinweis`), heruntergeladen wird mit
    `GET /herunterladen?anlage=sicherung&marke=…`. Bei gesetzter PIN nur entsperrt. Unbekannter Name ⇒ 404.
    """
    from backend.services.vollbackup import sicherheit

    try:
        return await sicherheit.bereitstellen(name)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


def _schluessel(anlage: str) -> Union[int, str]:
    """Schlüssel der Ablage beim Herunterladen: Nummer, «alle» oder «sicherung» (S6)."""
    from backend.services.vollbackup.sicherheit import SICHERUNG

    return SICHERUNG if anlage == SICHERUNG else _umfang(anlage)


@router.get("/herunterladen")
async def vollbackup_herunterladen(
    anlage: str = Query(..., description="Nummer der Anlage, `alle` oder `sicherung` — wie beim Bereitstellen"),
    marke: str = Query("", description="Marke aus `…/bereitstellen`"),
    pruefen: bool = Query(False, description="nur prüfen: 200 `{ausgeliefert}` gültig, 404 sonst"),
):
    """
    Das bereitgestellte Vollbackup herunterladen (`application/zip`, Anhang). Marke falsch, abgelaufen (15 Minuten) oder
    ersetzt ⇒ 404. Wie das Diagnose-Paket: die Marke gilt mehrfach bis zum Ablauf, die Datei bleibt beim Herunterladen
    stehen, `pruefen=1` nennt die Zahl der vollständigen Auslieferungen.
    """
    from backend.api.routes.daten_checker import _DateiMitAbschluss
    from backend.services.vollbackup import ablage

    schluessel = _schluessel(anlage)
    eintrag = ablage.gueltig(schluessel, marke)
    if eintrag is None:
        raise HTTPException(status_code=404, detail="Vollbackup nicht (mehr) bereit")
    if pruefen:
        return {"ausgeliefert": eintrag.ausgeliefert}
    return _DateiMitAbschluss(
        eintrag.pfad, media_type="application/zip", filename=eintrag.dateiname,
        bei_abschluss=lambda: ablage.zaehle_auslieferung(schluessel, eintrag.marke),
    )


# ─── S2 · Prüfen und Vorschau (schreibt nichts in die Datenbank der Installation) ───────────────────────────────────

@router.post("/pruefen")
async def vollbackup_pruefen(datei: UploadFile = File(..., description="Vollbackup-Datei (.zip)")):
    """
    Eine Vollbackup-Datei hochladen und prüfen: die Datei wird in Stücken auf eine eigene Bühne geschrieben (nie ganz in den
    Speicher), Kopf, Prüfsummen, Format, Migrationsstand und Zeitzone werden geprüft und die Daten in eine eigene SQLite-Datei
    geladen. Die Datenbank dieser Installation bleibt unverändert. Antwort `{status: "bereit", kennung, …}` oder
    `{status: "abgelehnt", gruende: [{code, text}]}`; die Vorschau liefert danach `GET /vorschau/{kennung}`.
    """
    from backend.services.vollbackup import buehne

    try:
        return await buehne.hochladen_und_pruefen(datei.read, groesse=datei.size)
    finally:
        await datei.close()


@router.get("/vorschau/{kennung}")
async def vollbackup_vorschau(kennung: str):
    """
    Vorschau einer geprüften Bühne gegen diese Installation — nur lesend: Lage (leer, ersetzen, weitere Anlagen), Ablehnungen
    (Nummern, Zeitzone, Migrationsstand), Abgleich mit Home Assistant, die Zeit seit dem Backup je Feld mit Nachfrage-Pflicht,
    Monate ohne Monatsabschluss, die Listen beim Ersetzen, Zugänge und Zwilling. Alle Texte in `text`.
    """
    from backend.services.vollbackup import buehne, vorschau

    try:
        return await vorschau.vorschau(kennung)
    except buehne.BuehneNichtGefunden:
        raise HTTPException(status_code=404, detail="Vorschau nicht (mehr) vorhanden — lade die Datei erneut hoch.")


# ─── S3 · Bestätigen und Ergebnis ───────────────────────────────────────────────────────────────────────────────────

class _Bestaetigung(BaseModel):
    kennung: str
    bestaetigt: list[str] = []


@router.post("/bestaetigen")
async def vollbackup_bestaetigen(antrag: _Bestaetigung):
    """
    Das Zurückspielen einer geprüften Bühne bestätigen: die Vorschau wird gegen den heutigen Stand wiederholt (möglich, jede
    verlangte Bestätigung in `bestaetigt` — `andere_anlage`, `nachfrage_pflicht` —, Platz), dann entsteht der Auftrag und eedc
    startet neu; die Übernahme läuft beim Start. Antwort `{status: "neustart", auftrag, bestaetigt, text}` oder `abgelehnt` /
    `bestaetigung_fehlt` (mit `gruende`). Der Neustart geht nach der Antwort hinaus; lehnt der Supervisor ihn ab, steht danach in
    `GET /ergebnis` das Ergebnis `zurueckgezogen` dieses Auftrags. Schreibend: unter der Einstellungs-Sperre, wenn eine PIN
    gesetzt ist.
    """
    from backend.services.vollbackup import auftrag, buehne

    try:
        return await auftrag.bestaetigen(antrag.kennung, antrag.bestaetigt)
    except buehne.BuehneNichtGefunden:
        raise HTTPException(status_code=404, detail="Vorschau nicht (mehr) vorhanden — lade die Datei erneut hoch.")


@router.get("/ergebnis")
async def vollbackup_ergebnis():
    """
    Ergebnis des letzten Zurückspielens und `gestartet_am` des antwortenden Prozesses — die Oberfläche wartet nach dem
    Bestätigen, bis diese Startzeit jünger ist als `bestaetigt`. `auftrag_offen`: ein Auftrag wartet noch auf den Neustart.
    `sicherungen`: die letzten drei Sicherungen vor dem Zurückspielen (Name, Größe, `text`; S6). `teil_neustart_abgelehnt`:
    der Neustart nach dem Teil `einstellungen` wurde abgelehnt (`kennung` aus dessen Antwort, `text`), sonst `null`.
    """
    from backend.services.vollbackup import auftrag

    return auftrag.ergebnis()


# ─── S4 · Teile und Zuordnungen ─────────────────────────────────────────────────────────────────────────────────────

class _Teil(BaseModel):
    kennung: str
    anlage_id: Optional[int] = None
    monate: Optional[list[str]] = None


def _teil_bekannt(teil: str) -> None:
    from backend.services.vollbackup.teile import TEILE

    if teil not in TEILE:
        raise HTTPException(status_code=404, detail="Diesen Teil gibt es nicht.")


@router.get("/teil/{teil}/{kennung}")
async def vollbackup_teil_vorschau(teil: str, kennung: str,
                                   anlage_id: Optional[int] = Query(None, description="Anlage des Vollbackups («alle»: Pflicht)"),
                                   monate: Optional[list[str]] = Query(None, description="nur Monatswerte: Auswahl «JJJJ-MM»")):
    """
    Vorschau eines Teils (`monatswerte`, `infothek`, `einstellungen`) einer geprüften Bühne — nur lesend: Ablehnungen, je Monat alt/neu je Feld bzw. je Infothek-Eintrag bzw. je Einstellung, was bleibt. Alle Texte in `text`.
    """
    from backend.services.vollbackup import buehne, teile

    _teil_bekannt(teil)
    try:
        return await teile.vorschau_teil(teil, kennung, anlage_id=anlage_id, monate=monate)
    except buehne.BuehneNichtGefunden:
        raise HTTPException(status_code=404, detail="Vorschau nicht (mehr) vorhanden — lade die Datei erneut hoch.")


@router.post("/teil/{teil}")
async def vollbackup_teil(teil: str, antrag: _Teil):
    """
    Einen Teil zurückholen, im laufenden Betrieb: vorher das Sicherheits-Backup, dann eine Transaktion; beim Teil
    `einstellungen` danach der Neustart. Antwort `{status: "zurueckgeholt" | "nichts_zu_tun" | "abgelehnt" | "gescheitert", …, text}`. Schreibend: unter der Einstellungs-Sperre, wenn eine PIN gesetzt ist.
    """
    from backend.services.vollbackup import buehne, teile

    _teil_bekannt(teil)
    try:
        return await teile.zurueckholen(teil, antrag.kennung, anlage_id=antrag.anlage_id, monate=antrag.monate)
    except buehne.BuehneNichtGefunden:
        raise HTTPException(status_code=404, detail="Vorschau nicht (mehr) vorhanden — lade die Datei erneut hoch.")


@router.get("/zuordnungen/{kennung}")
async def vollbackup_zuordnungen(kennung: str, anlage_id: Optional[int] = Query(None)):
    """
    Die Zuordnungen des Vollbackups je Feld gegen heute, mit Sprung zu *Einstellungen → Datenquellen* — schreibt nichts.
    """
    from backend.services.vollbackup import buehne, teile

    try:
        return await teile.zuordnungen(kennung, anlage_id=anlage_id)
    except buehne.BuehneNichtGefunden:
        raise HTTPException(status_code=404, detail="Vorschau nicht (mehr) vorhanden — lade die Datei erneut hoch.")
