"""
EEDC Datenbank Setup

SQLite Datenbank mit SQLAlchemy 2.0 (async).
"""

import logging

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event, text

from backend.core.config import settings

logger = logging.getLogger(__name__)


# Async Engine erstellen
engine = create_async_engine(
    settings.database_url,
    echo=settings.log_level == "debug",  # SQL Logging nur im Debug-Modus
    future=True,
)


# SQLite PRAGMAs: Foreign Keys (CASCADE DELETE), WAL (concurrent reads + 1 writer)
# und busy_timeout (zweiter Writer wartet statt sofort "database is locked").
# busy_timeout 30s als Safety-Net: die Backfill-Loops in `energie_profil/backfill.py`
# committen seit #291 pro Tag, aber bei sehr großen Cloud-Imports oder vielen
# parallelen Anlagen-Aggregaten bleibt etwas Schutz nötig (Vorher 10s reichten
# bei kingcap1 nicht).
@event.listens_for(engine.sync_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Aktiviert SQLite Foreign Keys, WAL-Journal und Busy-Timeout."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()

# Session Factory
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# HA-Bauform S5 E-S5-1c (S5-R7c ii): das Merken der Kanal-Stundentage je Prozess hört an den Sitzungen mit — neue,
# geänderte, gelöschte Anlage/Investition/Kanal/KanalQuelle verwerfen die gemerkten Tage der Anlage
# (``services/kanal/merken.py``; angemeldet an ``sqlalchemy.orm.Session``, also auch an dieser Fabrik).
from backend.services.kanal import merken as _kanal_merken  # noqa: E402

_kanal_merken.anmelden()


# Base Class für alle Models
class Base(DeclarativeBase):
    """Basis-Klasse für alle SQLAlchemy Models."""
    pass


# v3.15.2: Anlagen mit mindestens dieser Anzahl Tagen TagesZusammenfassung
# gelten als "Bestand" und überspringen den Auto-Vollbackfill beim ersten
# Monatsabschluss nach Upgrade. Schwelle bewusst niedrig, damit auch frische
# Installationen mit ein paar Wochen Datenbestand nicht überraschend einen
# Multi-Jahres-Backfill auslösen.
VOLLBACKFILL_BESTAND_SCHWELLE_TAGE = 30


def _migrate_investitionen_parameter_keys_v325(connection) -> None:
    """
    v3.25.0 Migration: Drift zwischen Form/Wizard-Keys und Backend-Read-Keys auflösen.

    Hintergrund: Inventur in v3.25.0 hat 7 Drift-Bugs aufgedeckt — Backend-Lese-Code
    las Schlüssel, die Form/Wizard nie geschrieben haben. Mehrere Pfade (E-Auto V2H,
    E-Auto Fahrleistung, Speicher Arbitrage, Wallbox Leistung) waren dadurch effektiv
    tot. Diese Migration schreibt alle alten Keys auf den neuen Kanon um, damit
    auch historische DB-Inhalte (HA-Import, manueller JSON-Edit) konsistent sind.

    Idempotent: läuft beim ersten Mal echt, danach No-Op.
    """
    import json
    from sqlalchemy import text as _text

    # Pro Investitions-Typ: alter Key → neuer Key
    KEY_MAPPING_BY_TYP = {
        'e-auto': {
            'nutzt_v2h': 'v2h_faehig',
            'km_jahr': 'jahresfahrleistung_km',
            'pv_anteil_prozent': 'pv_ladeanteil_prozent',
            'benzin_verbrauch_liter_100km': 'vergleich_verbrauch_l_100km',
        },
        'speicher': {
            'nutzt_arbitrage': 'arbitrage_faehig',
        },
        'wallbox': {
            'leistung_kw': 'max_ladeleistung_kw',
            'ladeleistung_kw': 'max_ladeleistung_kw',  # community_service-Drift
        },
        'wechselrichter': {
            'leistung_ac_kw': 'max_leistung_kw',  # nur im toten parameter_schema
        },
    }

    rows = connection.execute(_text(
        "SELECT id, typ, parameter FROM investitionen WHERE parameter IS NOT NULL"
    )).fetchall()

    for inv_id, typ, parameter_raw in rows:
        if not parameter_raw:
            continue
        try:
            params = json.loads(parameter_raw) if isinstance(parameter_raw, str) else dict(parameter_raw)
        except (TypeError, ValueError):
            continue

        if not isinstance(params, dict):
            continue

        changed = False
        mapping = KEY_MAPPING_BY_TYP.get(typ, {})
        for alt_key, neu_key in mapping.items():
            if alt_key in params:
                # Wenn neu_key bereits gesetzt → alten Key einfach löschen,
                # neuen Wert nicht überschreiben (User hat Form-Wert geschrieben).
                if neu_key not in params or params[neu_key] in (None, '', 0, False):
                    params[neu_key] = params[alt_key]
                del params[alt_key]
                changed = True

        # Bug #8: getrennte_strommessung String 'true'/'false' → echter Boolean
        if typ == 'waermepumpe':
            gs = params.get('getrennte_strommessung')
            if isinstance(gs, str):
                params['getrennte_strommessung'] = (gs == 'true')
                changed = True

        if changed:
            connection.execute(
                _text("UPDATE investitionen SET parameter = :p WHERE id = :id"),
                {'p': json.dumps(params), 'id': inv_id},
            )


def _migrate_speicher_laedt_aus_netz_backfill(connection) -> None:
    """
    Etappe A (Issue #264): `laedt_aus_netz` als eigener Erfassungs-Schalter.

    `arbitrage_faehig=true` impliziert Netzladung — Bestands-Anlagen mit
    aktivem Arbitrage-Flag bekommen `laedt_aus_netz=true` gesetzt, damit das
    Eingabefeld `ladung_netz_kwh` weiter sichtbar bleibt (Bedingung wechselt
    von `arbitrage_faehig` auf `laedt_aus_netz`).

    Idempotent: läuft beim ersten Mal echt, danach No-Op.
    """
    import json
    from sqlalchemy import text as _text

    rows = connection.execute(_text(
        "SELECT id, parameter FROM investitionen "
        "WHERE typ = 'speicher' AND parameter IS NOT NULL"
    )).fetchall()

    for inv_id, parameter_raw in rows:
        if not parameter_raw:
            continue
        try:
            params = json.loads(parameter_raw) if isinstance(parameter_raw, str) else dict(parameter_raw)
        except (TypeError, ValueError):
            continue

        if not isinstance(params, dict):
            continue

        if not params.get('arbitrage_faehig'):
            continue
        if params.get('laedt_aus_netz') is True:
            continue  # bereits gesetzt — No-Op

        params['laedt_aus_netz'] = True
        connection.execute(
            _text("UPDATE investitionen SET parameter = :p WHERE id = :id"),
            {'p': json.dumps(params), 'id': inv_id},
        )


def _migrate_eauto_fahrzeugart_backfill(connection) -> None:
    """E-16/E-19 Satz 4 (Stufe 2a «E-Mobilität abschließen», 15.12.2026): bestehende Plug-in-Hybride bekommen ihre Fahrzeugart.

    Die Regel steht in ``eauto_wirtschaftlichkeit.fahrzeugart_aus_altbestand`` (dieselbe für POST/PUT ``/investitionen``):
    ein E-Auto mit gepflegtem ``eigener_verbrauch_l_100km`` (> 0) und **ohne** Schlüssel ``fahrzeugart`` bekommt
    ``fahrzeugart = "plug_in_hybrid"`` und ``km_bestaetigt_ab = "offen"``: seine bisherigen Kilometer stammen vom
    Gesamt-Kilometerstand und zählen nicht, bis der Anwender die Kilometer-Zuordnung ändert, leert oder bestätigt
    (``investition_parameter.km_des_monats``). Nichts wird gelöscht — der gepflegte Verbrauch bleibt im JSON.

    Idempotent: steht ``fahrzeugart`` schon (auch eine Wahl des Anwenders), bleibt die Zeile unberührt.
    """
    import json
    from sqlalchemy import text as _text

    from backend.services.eauto_wirtschaftlichkeit import fahrzeugart_aus_altbestand

    rows = connection.execute(_text(
        "SELECT id, parameter FROM investitionen WHERE typ = 'e-auto' AND parameter IS NOT NULL"
    )).fetchall()
    for inv_id, parameter_raw in rows:
        try:
            params = json.loads(parameter_raw) if isinstance(parameter_raw, str) else dict(parameter_raw)
        except (TypeError, ValueError):
            continue
        neu = fahrzeugart_aus_altbestand(params)  # die eine Regel, auch für POST/PUT /investitionen
        if neu is None:
            continue
        connection.execute(
            _text("UPDATE investitionen SET parameter = :p WHERE id = :id"),
            {'p': json.dumps(neu), 'id': inv_id},
        )


def _migrate_monatsdaten_sonderkosten_zu_positionen(connection) -> None:
    """
    G19-1: Basis-Sonderkosten → strukturierte `sonstige_positionen` (Anlage-Ebene).

    Alt-`sonderkosten_euro > 0` wird als EINE Ausgabe-Position „… (migriert)"
    materialisiert — gleiche Mechanik wie der IMD-Legacy-Fallback in
    `utils/sonstige_positionen.get_sonstige_positionen`. Die Legacy-Spalten
    bleiben unangetastet lesbar (deprecated, [[feedback_legacy_felder]]).

    Additiv + idempotent: füllt nur Zeilen, deren `sonstige_positionen` noch
    NULL ist (deckt auch Restores von Alt-Backups nach dem ersten Lauf ab).
    Kein HTTP, kein Blocking ([[feedback_migration_startup_kein_http]]).
    """
    import json
    from sqlalchemy import text as _text

    from backend.utils.sonstige_positionen import _safe_float

    rows = connection.execute(_text(
        "SELECT id, sonderkosten_euro, sonderkosten_beschreibung FROM monatsdaten "
        "WHERE sonstige_positionen IS NULL "
        "AND sonderkosten_euro IS NOT NULL AND sonderkosten_euro > 0"
    )).fetchall()

    for md_id, euro, beschreibung in rows:
        # SQLite ist dynamisch typisiert und wertet TEXT > 0 als wahr — ein
        # korrupter String-Wert in der Spalte erreicht diese Schleife. Die
        # Migration läuft im ungeschützten Boot-Pfad (run_migrations): ein
        # nackter float()-Wurf hieße Add-on-Restart-Schleife (v3.45.8-Klasse).
        # Daher _safe_float (rettet '150,00'); Unrettbares überspringen —
        # die Zeile bleibt über den Legacy-Fallback des Helpers lesbar.
        betrag = _safe_float(euro)
        if betrag is None or betrag <= 0:
            logger.warning(
                "G19-1-Migration: monatsdaten.id=%s sonderkosten_euro=%r "
                "nicht numerisch — übersprungen",
                md_id, euro,
            )
            continue
        bezeichnung = (beschreibung or "").strip() or "Sonderkosten"
        position = [{
            "bezeichnung": f"{bezeichnung} (migriert)",
            "betrag": round(betrag, 2),
            "typ": "ausgabe",
        }]
        connection.execute(
            _text("UPDATE monatsdaten SET sonstige_positionen = :p WHERE id = :id"),
            {"p": json.dumps(position, ensure_ascii=False), "id": md_id},
        )


def _parse_iso_datum(wert):
    """`date` aus einem DB-Wert (ISO-String oder bereits `date`); None bei Murks."""
    from datetime import date as _d, datetime as _dt
    if wert is None or isinstance(wert, _d) and not isinstance(wert, _dt):
        return wert
    if isinstance(wert, _dt):
        return wert.date()
    try:
        return _d.fromisoformat(str(wert)[:10])
    except ValueError:
        return None


def _pv_quelle_aktiv_im_monat(aktiv, anschaffung, stilllegung, jahr, monat) -> bool:
    """Roh-SQL-Variante von `Investition.ist_aktiv_im_monat` (models/investition.py:145)."""
    from calendar import monthrange
    from datetime import date as _d
    if aktiv is not None and not aktiv:
        return False
    start, end = _d(jahr, monat, 1), _d(jahr, monat, monthrange(jahr, monat)[1])
    a, s = _parse_iso_datum(anschaffung), _parse_iso_datum(stilllegung)
    if a and a > end:
        return False
    if s and s < start:
        return False
    return True


def _migrate_pv_erzeugung_aggregat_clear(connection) -> None:
    """kWp-Verteilung-Etappe: `monatsdaten.pv_erzeugung_kwh` als rein manuelles
    Aggregat etablieren (Invariante, [[project_kwp_verteilung_aggregator]]).

    Geleert wird ausschließlich, was **ohne Verlust weg kann**: eine Auto-Summe
    des alten Form-Pfads (MonatsdatenForm vor `ba0d8d9d`). Zwei Bedingungen,
    beide nötig:

    1. **Signatur.** Der Feldwert entspricht (Rundungstoleranz) der Summe der
       Pro-Quellen-Werte dieses Monats — genau das schrieb die alte Auto-Summe.
       Weicht er ab, ist es ein gepflegtes Aggregat und bleibt stehen.
    2. **Redundanz.** JEDE im Monat aktive PV-Quelle (pv-module +
       balkonkraftwerk) hat einen eigenen Wert. Nur dann ist die Information
       nach dem Leeren noch vollständig vorhanden; sonst wäre das Feld die
       letzte Quelle und der Monat stünde danach auf `fehlt`.

    A16/N44 — warum das Kriterium geschärft wurde: vorher genügte, dass für den
    Monat IRGENDEINE pv-module/balkonkraftwerk-IMD einen Wert hat (`break` beim
    ersten Treffer). Wer ein echtes Gesamt-Aggregat pflegt UND ein
    Balkonkraftwerk mit eigenem Sensor hat, verlor damit das Aggregat für jeden
    Monat mit BKW-Daten — die Dachflächen standen anschließend auf `fehlt`.
    Der Docstring versprach dabei das Gegenteil („Feldwerte OHNE Pro-Modul-Werte
    bleiben erhalten, z. B. JayJayX #651"); genau dieser Nutzer war der Fall,
    der zerstört wurde.

    Die alte Auto-Summe umfasste `pv-module` + `wechselrichter` +
    `balkonkraftwerk` + `sonstiges`/Erzeuger (Git: MonatsdatenForm vor
    `ba0d8d9d`, Zeilen 352-375). Verglichen wird hier bewusst nur gegen die
    Quellen, deren Werte auch GELESEN werden (pv-module + balkonkraftwerk):
    Wechselrichter- und BHKW-Werte fließen in keinen PV-Lesepfad, eine Summe,
    die sie enthält, ist deshalb nicht redundant und bleibt stehen. Das ist die
    sichere Richtung — Stehenlassen ist korrigierbar, Löschen nicht.

    KEINE rückwirkende Reparatur: bereits geleerte Monate stellt diese Migration
    nicht wieder her (Projekt-Doktrin — Historien-Korrekturen laufen als
    Daten-Checker-Aktion, nie als Start-Migration). Der Daten-Checker
    (`_check_pv_erzeugung`) weist solche Monate als Fehler aus und nennt den
    Weg; der Wert selbst ist nicht rekonstruierbar, weil die frühere Migration
    als rohes SQL ohne `write_with_provenance` lief (kein `old_value`).

    Idempotent: nach dem Leeren ist die Zeile NULL und taucht in der Auswahl
    nicht mehr auf; bleibende Zeilen erfüllen die Bedingungen weiterhin nicht.
    """
    import json
    from sqlalchemy import text as _text

    md_rows = connection.execute(_text(
        "SELECT id, anlage_id, jahr, monat, pv_erzeugung_kwh FROM monatsdaten "
        "WHERE pv_erzeugung_kwh IS NOT NULL"
    )).fetchall()
    if not md_rows:
        return

    def _wert(typ, vd_raw):
        """Gelesener Pro-Quellen-Wert (None = nicht erfasst) — Keys wie `imd_typ_beitrag`."""
        if not vd_raw:
            return None
        try:
            vd = json.loads(vd_raw) if isinstance(vd_raw, str) else dict(vd_raw)
        except (TypeError, ValueError):
            return None
        if not isinstance(vd, dict):
            return None
        wert = vd.get("pv_erzeugung_kwh")
        if wert is None and typ == "balkonkraftwerk":
            wert = vd.get("erzeugung_kwh")  # Legacy-Key wie get_pv_erzeugung_kwh
        try:
            return float(wert) if wert is not None else None
        except (TypeError, ValueError):
            return None

    for md_id, anlage_id, jahr, monat, feldwert in md_rows:
        quellen = connection.execute(_text(
            "SELECT i.typ, i.aktiv, i.anschaffungsdatum, i.stilllegungsdatum, "
            "       imd.verbrauch_daten "
            "FROM investitionen i "
            "LEFT JOIN investition_monatsdaten imd "
            "  ON imd.investition_id = i.id AND imd.jahr = :j AND imd.monat = :m "
            "WHERE i.anlage_id = :aid AND i.typ IN ('pv-module', 'balkonkraftwerk')"
        ), {"aid": anlage_id, "j": jahr, "m": monat}).fetchall()

        # ⚠ **N-266, Handarbeit-Stelle 2 von 2 — und sie braucht keine Änderung.**
        # Diese Query bildet dieselbe Menge `{pv-module, balkonkraftwerk}` wie die
        # Σ-Lesestellen, aber in reinem SQL: ein Selektor im Python-Layer erreicht
        # sie nie. Sie ist trotzdem ungefährlich, weil sie nichts **liest**,
        # sondern nur eine Redundanz **prüft**: hängen Module unter einem BKW und
        # sind beide Werte gepflegt, ist `summe` doppelt so groß wie der
        # Feldwert, die Toleranzprüfung darunter schlägt fehl und das Feld bleibt
        # stehen. Das ist genau die sichere Richtung, die der Docstring als
        # Doktrin nennt — Stehenlassen ist korrigierbar, Löschen nicht. Am Code
        # geprüft und ausdrücklich als No-op geführt, nicht als übersehene Stelle.
        werte = [
            _wert(typ, vd_raw)
            for typ, aktiv, anschaffung, stilllegung, vd_raw in quellen
            if _pv_quelle_aktiv_im_monat(aktiv, anschaffung, stilllegung, jahr, monat)
        ]
        # Keine aktive Quelle oder eine ohne eigenen Wert → das Feld ist (auch)
        # Träger von Information, die sonst nirgends steht. Stehen lassen.
        if not werte or any(w is None for w in werte):
            continue

        summe = sum(werte)
        # Toleranz gegen Rundung beim Speichern (0,1er-Schritte je Quelle);
        # relativer Anteil fängt sehr große Summen ab.
        if abs((feldwert or 0) - summe) > max(0.5, abs(summe) * 0.0005):
            continue

        connection.execute(
            _text("UPDATE monatsdaten SET pv_erzeugung_kwh = NULL WHERE id = :id"),
            {"id": md_id},
        )


def _migrate_pvgis_eine_aktive_prognose(connection) -> None:
    """Invariante „genau eine aktive PVGIS-Prognose je Anlage" herstellen (P5/A17).

    **Warum überhaupt Bestandsdaten betroffen sind:** der JSON-Backup-Import
    (`import_export/json_operations.py`, mit 4.3.7 entfernt) setzte `ist_aktiv` je importierter
    Prognose auf `pvgis_data.get("ist_aktiv", True)` — bei einem Backup, in dem
    das Feld fehlt, wurden damit ALLE Prognosen der Anlage aktiv. Ein solcher
    Zustand ließ danach den Daten-Checker und die Social-Karte mit HTTP 500
    antworten und verdoppelte den SOLL-PV-Wert im Monatsbericht.

    **Was hier passiert:** je Anlage bleibt die **zuletzt abgerufene** aktive
    Prognose aktiv (`abgerufen_am DESC`, bei Gleichstand die höhere `id` — genau
    die Reihenfolge, die der Auswahl-SoT `services/prognose_auswahl.py` liest,
    damit Bereinigung und Lesepfad dieselbe Zeile wählen). Alle weiteren aktiven
    werden **deaktiviert**.

    **Was hier NICHT passiert:** nichts wird gelöscht (A16/N44 — eine Migration,
    die Daten entfernt, ist nicht korrigierbar). `ist_aktiv = 0` ist über
    „Prognose aktivieren" jederzeit rückholbar, die Prognose selbst bleibt in
    der Historie stehen. Kein HTTP, kein externer Abruf, keine Rückrechnung
    ([[feedback_migration_startup_kein_http]]).

    Idempotent: nach dem Durchlauf hat jede Anlage höchstens eine aktive
    Prognose, die Auswahl unten findet dann keine Anlage mehr.
    """
    from sqlalchemy import text as _text

    mehrfach = connection.execute(_text(
        "SELECT anlage_id FROM pvgis_prognosen WHERE ist_aktiv = 1 "
        "GROUP BY anlage_id HAVING COUNT(*) > 1"
    )).fetchall()
    if not mehrfach:
        return

    for (anlage_id,) in mehrfach:
        behalten = connection.execute(_text(
            "SELECT id FROM pvgis_prognosen WHERE anlage_id = :aid AND ist_aktiv = 1 "
            "ORDER BY abgerufen_am DESC, id DESC LIMIT 1"
        ), {"aid": anlage_id}).scalar()
        connection.execute(_text(
            "UPDATE pvgis_prognosen SET ist_aktiv = 0 "
            "WHERE anlage_id = :aid AND ist_aktiv = 1 AND id != :behalten"
        ), {"aid": anlage_id, "behalten": behalten})
        logger.info(
            "PVGIS-Invariante hergestellt: Anlage %s hatte mehrere aktive Prognosen, "
            "Prognose %s bleibt aktiv (zuletzt abgerufene), die übrigen wurden "
            "deaktiviert (nicht gelöscht).",
            anlage_id, behalten,
        )


def _migrate_pvgis_index_eine_aktive(connection) -> None:
    """Partiellen Unique-Index auf „eine aktive Prognose je Anlage" nachrüsten.

    Für Bestands-Datenbanken; frische DBs bekommen ihn über `create_all` aus
    `PVGISPrognose.__table_args__`. Läuft NACH der Bereinigung oben — auf
    verletzten Daten würde `CREATE UNIQUE INDEX` scheitern.

    **Nicht blockierend:** ein Fehlschlag wird geloggt und verschluckt, statt den
    Start zu verhindern. Der Index ist die Ursachenbehebung, die Absicherung im
    Lesepfad steht unabhängig davon (`services/prognose_auswahl.py` führt überall
    `LIMIT 1` mit). Eine App, die wegen eines Index nicht mehr startet, wäre der
    schlechtere Zustand als eine, die eine Warnung schreibt.
    """
    from sqlalchemy import text as _text
    from backend.models.pvgis_prognose import INDEX_EINE_AKTIVE_PROGNOSE

    try:
        connection.execute(_text(
            f"CREATE UNIQUE INDEX IF NOT EXISTS {INDEX_EINE_AKTIVE_PROGNOSE} "
            "ON pvgis_prognosen (anlage_id) WHERE ist_aktiv = 1"
        ))
    except Exception as exc:  # pragma: no cover — nur bei weiterhin verletzten Daten
        logger.warning(
            "Unique-Index für „eine aktive PVGIS-Prognose je Anlage“ konnte nicht "
            "angelegt werden (%s). Die Lesepfade bleiben über den Auswahl-SoT "
            "deterministisch; die Invariante ist aber nicht DB-seitig erzwungen.",
            exc,
        )


_DEAD_STRATEGIEN = {"kwp_verteilung", "ev_quote", "cop_berechnung", "manuell"}


def _migrate_sensor_mapping_strategien_clear(connection) -> None:
    """Datenchecker-Achse A1 (v3.39.0): Dead-Strategie-Werte im
    `anlagen.sensor_mapping`-JSON auf `keine` umschreiben.

    Das `StrategieTyp`-Enum wurde auf `sensor` + `keine` reduziert
    (`api/routes/sensor_mapping.py`). Die früheren Werte
    `kwp_verteilung`/`ev_quote`/`cop_berechnung`/`manuell` waren Dead Code —
    nur `sensor` wird in den Aggregatoren ausgewertet, der Rest lieferte nie
    Daten. **HARD-PRECONDITION:** `FeldMapping.strategie` ist Pydantic-
    validiert; gespeicherte Mappings mit einem Dead-Wert scheitern beim
    nächsten Save-Parse, sobald das reduzierte Enum live ist. Diese Migration
    muss vorher laufen.

    Idempotent: nach dem ersten Lauf existiert kein Dead-Wert mehr → No-Op.
    Verschachtelung: `basis.<feld>` und `investitionen.<id>.felder.<feld>`
    tragen `{strategie, ...}`-Dicts; `live`/`live_invert` sind String-/Bool-
    Maps und werden übersprungen.
    """
    import json
    from sqlalchemy import text as _text

    rows = connection.execute(_text(
        "SELECT id, sensor_mapping FROM anlagen WHERE sensor_mapping IS NOT NULL"
    )).fetchall()
    if not rows:
        return

    def _rewrite_feld(feld) -> bool:
        """True wenn ein Dead-Wert auf `keine` umgeschrieben wurde."""
        if isinstance(feld, dict) and feld.get("strategie") in _DEAD_STRATEGIEN:
            feld["strategie"] = "keine"
            return True
        return False

    for anlage_id, mapping_raw in rows:
        if not mapping_raw:
            continue
        try:
            mapping = json.loads(mapping_raw) if isinstance(mapping_raw, str) else dict(mapping_raw)
        except (TypeError, ValueError):
            continue
        if not isinstance(mapping, dict):
            continue

        changed = False

        for feld in (mapping.get("basis") or {}).values():
            changed |= _rewrite_feld(feld)

        for inv_data in (mapping.get("investitionen") or {}).values():
            if isinstance(inv_data, dict):
                for feld in (inv_data.get("felder") or {}).values():
                    changed |= _rewrite_feld(feld)

        if changed:
            connection.execute(
                _text("UPDATE anlagen SET sensor_mapping = :m WHERE id = :id"),
                {"m": json.dumps(mapping), "id": anlage_id},
            )


def _migrate_connector_field_inv_map_backfill(connection) -> None:
    """Fall B (#300): vor v3.39.0 angelegte `connector_config` hat keine
    `field_inv_map`. Der automatische Energy-Poll (`e4471ca2`/v3.39.0) publisht
    PV dann nur aufs Fallback-Topic `pv_gesamt_kwh` und Speicher/Wallbox gar
    nicht — die Werte aktualisieren sich nicht automatisch, nur der manuelle
    `/fetch` füllt sie. Diese Migration leitet die `field_inv_map` einmalig aus
    den Investitionen der Anlage ab — gleiche Typ-Regeln wie der
    `/connectors/mapping`-Endpoint, aber NUR bei eindeutiger Zuordnung (genau
    eine aktive Investition des passenden Typs). Mehrdeutige Kategorien bleiben
    offen, der Nutzer ordnet sie im UI zu (kein erfundener Default).

    Idempotent: bestehende nicht-leere `field_inv_map` → No-Op. Konnte nichts
    abgeleitet werden, bleibt das Feld absent und ein späterer Boot versucht es
    erneut (z. B. nachdem die passende Investition angelegt wurde).
    [[project_connector_mqtt_energie]]
    """
    import json
    from sqlalchemy import text as _text

    # Spiegelt _KATEGORIE_TYPEN aus api/routes/connector.py
    KATEGORIE_TYPEN = {
        "pv": {"pv-module", "balkonkraftwerk"},
        "speicher": {"speicher"},
        "wallbox": {"wallbox"},
    }

    rows = connection.execute(_text(
        "SELECT id, connector_config FROM anlagen WHERE connector_config IS NOT NULL"
    )).fetchall()
    if not rows:
        return

    for anlage_id, cfg_raw in rows:
        if not cfg_raw:
            continue
        try:
            cfg = json.loads(cfg_raw) if isinstance(cfg_raw, str) else dict(cfg_raw)
        except (TypeError, ValueError):
            continue
        if not isinstance(cfg, dict):
            continue
        # Nur konfigurierte Connectoren ohne (sinnvolle) Zuordnung
        if not cfg.get("connector_id") or not cfg.get("host"):
            continue
        if cfg.get("field_inv_map"):  # bereits gesetzt (nicht-leer) → No-Op
            continue

        # Aktive Investitionen der Anlage (aktiv != False) nach Typ
        inv_rows = connection.execute(_text(
            "SELECT id, typ FROM investitionen "
            "WHERE anlage_id = :aid AND (aktiv IS NULL OR aktiv != 0)"
        ), {"aid": anlage_id}).fetchall()

        derived: dict[str, int] = {}
        for kategorie, typen in KATEGORIE_TYPEN.items():
            matches = [inv_id for inv_id, typ in inv_rows if typ in typen]
            if len(matches) == 1:  # nur Eindeutiges automatisch zuordnen
                derived[kategorie] = matches[0]

        if not derived:
            continue

        cfg["field_inv_map"] = derived
        connection.execute(
            _text("UPDATE anlagen SET connector_config = :c WHERE id = :id"),
            {"c": json.dumps(cfg), "id": anlage_id},
        )


def _migrate_verbrauch_daten_keys_v326(connection) -> None:
    """
    v3.25.8 Migration: Drift-Pairs in verbrauch_daten-JSON konsolidieren.

    Hintergrund: Drift-Audit Bündel G hat 27+ Stellen identifiziert mit
    Mustern wie `data.get("a", 0) or data.get("b", 0)` für historisch
    umbenannte Felder. Beide Keys konnten parallel in derselben Row stehen.
    Diese Migration zieht den Legacy-Wert auf den kanonischen Key, falls
    dieser fehlt — danach lesen die zentralen Reader-Helper aus
    field_definitions.py konsistent.

    Konsolidierte Pairs (Legacy → Kanon):
      erzeugung_kwh        → pv_erzeugung_kwh        (PV-Modul, BKW)
      heizung_kwh          → heizenergie_kwh         (WP)
      verbrauch_kwh        → ladung_kwh              (Wallbox)
      speicher_ladung_netz_kwh → ladung_netz_kwh     (Speicher Arbitrage)

    Achtung: `verbrauch_kwh` ist bei Sonstiges-Investitionen ein eigenes
    legitimes Feld (Verbraucher-Kategorie). Diese Migration prüft daher den
    Investitions-Typ; bei Sonstiges bleibt `verbrauch_kwh` unangetastet.

    ⛔ **Und beim E-Auto ebenfalls — seit N-555 (Konzept Heimladung/Fahrverbrauch,
    Regel 5).** Hier stand bis 25.09.2026 `'e-auto': {'verbrauch_kwh': 'ladung_kwh'}`.
    Am E-Auto ist „Verbrauch" der **Fahrverbrauch** (Registry-Hinweis: „der reine
    Fahrverbrauch"), keine Ladung. Weil diese Funktion bei **jedem** Start läuft (kein
    `_apply_once`), buchte sie jeden neu erfassten Fahrverbrauch beim nächsten Start in
    eine Heimladung um und löschte ihn — auch über eine gepflegte Ladung von 0 hinweg
    (`in (None, '', 0)` unten). Die Spur räumt einmalig
    `services/migrations/migrate_eauto_fahrverbrauch_rueckbenennung.py`. Für die übrigen
    Paare gibt es keinen Befund; sie bleiben.

    Idempotent: läuft beim ersten Mal echt, danach No-Op.
    """
    import json
    from sqlalchemy import text as _text

    # Pro Investitions-Typ: Legacy-Key → Kanon-Key
    KEY_MAPPING_BY_TYP = {
        'pv-module': {
            'erzeugung_kwh': 'pv_erzeugung_kwh',
        },
        'balkonkraftwerk': {
            'erzeugung_kwh': 'pv_erzeugung_kwh',
        },
        'waermepumpe': {
            'heizung_kwh': 'heizenergie_kwh',
        },
        # 'e-auto': absichtlich nicht mehr (N-555, Regel 5) — `verbrauch_kwh` ist
        # dort der Fahrverbrauch, keine Ladung. Begründung im Docstring.
        'wallbox': {
            'verbrauch_kwh': 'ladung_kwh',
        },
        'speicher': {
            'speicher_ladung_netz_kwh': 'ladung_netz_kwh',
        },
        # 'sonstiges': absichtlich nicht — verbrauch_kwh ist dort der kanon. Key
    }

    # Investitionen mit Typ joinen
    rows = connection.execute(_text(
        "SELECT imd.id, i.typ, imd.verbrauch_daten "
        "FROM investition_monatsdaten imd "
        "JOIN investitionen i ON i.id = imd.investition_id "
        "WHERE imd.verbrauch_daten IS NOT NULL"
    )).fetchall()

    for imd_id, typ, daten_raw in rows:
        if not daten_raw:
            continue
        try:
            data = json.loads(daten_raw) if isinstance(daten_raw, str) else dict(daten_raw)
        except (TypeError, ValueError):
            continue

        if not isinstance(data, dict):
            continue

        changed = False
        mapping = KEY_MAPPING_BY_TYP.get(typ, {})
        for legacy_key, kanon_key in mapping.items():
            if legacy_key in data:
                # Wenn Kanon-Key bereits gesetzt → Legacy einfach löschen,
                # neuen Wert nicht überschreiben.
                if kanon_key not in data or data[kanon_key] in (None, '', 0):
                    data[kanon_key] = data[legacy_key]
                del data[legacy_key]
                changed = True

        if changed:
            connection.execute(
                _text("UPDATE investition_monatsdaten SET verbrauch_daten = :d WHERE id = :id"),
                {'d': json.dumps(data), 'id': imd_id},
            )


def _migrate_kanal_quelle_verworfen_ts(connection) -> None:
    """HA-Bauform S3, E-S3-5: Marke «verworfen am» an ``kanal_quelle`` (``KanalQuelle.verworfen_ts``, Unix-Sekunden).

    Die Werkbank-Operation «Werte vor dem Sensorbeginn verwerfen» löscht die Kanalzeilen der älteren Quellen vor dem
    gewählten Zeitpunkt; die ``kanal_quelle``-Zeilen bleiben als Herkunft stehen und tragen hier, wann verworfen wurde.
    Nullable, ohne Default — ``NULL`` heißt «nie verworfen». Eine frische Installation bekommt die Spalte über
    ``create_all`` (die Tabelle gibt es vor ihm nicht); eine Installation mit Kanälen (seit v4.1.3) hier. Idempotent.
    Eigene Funktion statt eines Blocks in ``_run_migrations`` (Bauplan S3 §8: die Baseline-Funktion wächst nicht).
    """
    from sqlalchemy import inspect as _inspect
    from sqlalchemy import text as _text

    inspector = _inspect(connection)
    if 'kanal_quelle' not in inspector.get_table_names():
        return
    if 'verworfen_ts' in {col['name'] for col in inspector.get_columns('kanal_quelle')}:
        return
    connection.execute(_text('ALTER TABLE kanal_quelle ADD COLUMN verworfen_ts INTEGER'))


def _migrate_kanal_quelle_teilung(connection) -> None:
    """Ein Sensor je Feld, Nachtrag 2t-N: Merkmal «Fortsetzung einer Teilung» an ``kanal_quelle`` (``KanalQuelle.teilung``) —
    die Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen» setzt es an der Quelle ab ``t``; es geht mit der Zeile
    (gelöscht, kopiert, im Diagnose-Paket). ``NOT NULL DEFAULT 0``: eine bestehende Zeile ist keine Fortsetzung einer Teilung
    (das Vorhaben ist unveröffentlicht, es gibt keine Vermerke zu übernehmen). Muster ``_migrate_kanal_quelle_verworfen_ts``;
    idempotent."""
    from sqlalchemy import inspect as _inspect
    from sqlalchemy import text as _text

    inspector = _inspect(connection)
    if 'kanal_quelle' not in inspector.get_table_names():
        return
    if 'teilung' in {col['name'] for col in inspector.get_columns('kanal_quelle')}:
        return
    connection.execute(_text('ALTER TABLE kanal_quelle ADD COLUMN teilung BOOLEAN NOT NULL DEFAULT 0'))


def _migrate_zuordnung_wechsel_rand(connection) -> None:
    """Sensorwechsel U2 a1 (Rechenweg F1): Spalten ``ansatz``, ``stand_alt_ende``, ``stand_neu_null`` an
    ``zuordnung_wechsel`` — die Rand-Werte eines Wechsels «bleiben» zwischen zwei Sensoren. Nullable, ohne Default: eine
    Bestandszeile trägt ``NULL`` und liest wörtlich wie vorher. Eine frische Installation bekommt die Spalten über
    ``create_all``. Jede Spalte einzeln geprüft, idempotent; Muster ``_migrate_mqtt_live_snapshot_min_max``.
    Sensorwechsel U3-K (B5): dazu ``eingetragen_ts`` (wann eedc die Zeile eingetragen hat; Bestandszeilen ``NULL``)."""
    from sqlalchemy import inspect as _inspect
    from sqlalchemy import text as _text

    inspector = _inspect(connection)
    if 'zuordnung_wechsel' not in inspector.get_table_names():
        return
    da = {col['name'] for col in inspector.get_columns('zuordnung_wechsel')}
    for name, typ in (('ansatz', 'VARCHAR(20)'), ('stand_alt_ende', 'FLOAT'), ('stand_neu_null', 'FLOAT'),
                      ('eingetragen_ts', 'DATETIME')):
        if name not in da:
            connection.execute(_text(f'ALTER TABLE zuordnung_wechsel ADD COLUMN {name} {typ}'))


def _migrate_mqtt_live_snapshot_ts_unix(connection) -> None:
    """HA-Bauform §9, E-SG-8 (Standalone-Gleichstand S1): Spalte ``ts_unix`` an ``mqtt_live_snapshots``.

    Unix-Sekunden des Snapshots — die Stundenverdichtung der MQTT-Mitschrift rechnet nur damit, weil
    ``timestamp`` naive Ortszeit ohne ``fold`` ist. Nullable, ohne Default: Bestandszeilen tragen ``NULL`` und
    werden nicht verdichtet (nicht rückwirkend, E-SG-7). Eine frische Installation bekommt die Spalte über
    ``create_all``. Idempotent; eigene Funktion nach dem Muster ``_migrate_kanal_quelle_verworfen_ts``.
    """
    from sqlalchemy import inspect as _inspect
    from sqlalchemy import text as _text

    inspector = _inspect(connection)
    if 'mqtt_live_snapshots' not in inspector.get_table_names():
        return
    if 'ts_unix' in {col['name'] for col in inspector.get_columns('mqtt_live_snapshots')}:
        return
    connection.execute(_text('ALTER TABLE mqtt_live_snapshots ADD COLUMN ts_unix INTEGER'))


def _migrate_mqtt_live_snapshot_min_max(connection) -> None:
    """HA-Bauform §9, G3 (Standalone-Gleichstand S2): Spalten ``min``/``max`` an ``mqtt_live_snapshots``.

    Extrema des 5-Minuten-Fensters neben dem zeitgewichteten Mittel (``value_w``). Nullable, ohne Default:
    Bestandszeilen tragen ``NULL``. Jede Spalte wird einzeln geprüft (eine Installation mit ``ts_unix`` aus S1
    bekommt beide nach). Eine frische Installation bekommt sie über ``create_all``. Idempotent; Muster
    ``_migrate_mqtt_live_snapshot_ts_unix``.
    """
    from sqlalchemy import inspect as _inspect
    from sqlalchemy import text as _text

    inspector = _inspect(connection)
    if 'mqtt_live_snapshots' not in inspector.get_table_names():
        return
    vorhanden = {col['name'] for col in inspector.get_columns('mqtt_live_snapshots')}
    for spalte in ('min', 'max'):
        if spalte not in vorhanden:
            connection.execute(_text(f'ALTER TABLE mqtt_live_snapshots ADD COLUMN "{spalte}" FLOAT'))


# ── Die Leiter von `run_migrations` (RF-40): ein Schritt je Tabellen-Block, Inhalt wortgleich aus `_run_migrations`.
# Alle Schritte bekommen den EINEN Inspector der Leiter und holen sich keinen eigenen: SQLAlchemy cacht
# `get_table_names()`/`get_columns()` je Inspector (gemessen 3.11.2026, SQLAlchemy 2.0.54 — nach CREATE TABLE/ALTER
# TABLE liefert derselbe Inspector den Stand des ersten Aufrufs). Ein eigener Inspector je Schritt sähe die Spalten
# der Schritte davor und wäre eine Verhaltensänderung; die Reihenfolge der Aufrufe steht in `_run_migrations`.


def _migrate_anlagen_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``anlagen``: fehlende Spalten, die Bestands-UPDATEs neu angelegter Spalten und die zwei
    JSON-Bereinigungen, die im Tabellen-Block hängen (Aufrufe und Reihenfolge wie bisher)."""
    if 'anlagen' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('anlagen')}
    new_columns = [
        ('ha_sensor_pv_erzeugung', 'VARCHAR(255)'),
        ('ha_sensor_einspeisung', 'VARCHAR(255)'),
        ('ha_sensor_netzbezug', 'VARCHAR(255)'),
        ('ha_sensor_batterie_ladung', 'VARCHAR(255)'),
        ('ha_sensor_batterie_entladung', 'VARCHAR(255)'),
        ('wechselrichter_hersteller', 'VARCHAR(50)'),
        # v1.0.0-beta.6: Versorger-Stammdaten
        ('mastr_id', 'VARCHAR(20)'),
        ('versorger_daten', 'JSON'),
        # v1.0.0-beta.10: Wetterdaten-Provider
        ('wetter_provider', 'VARCHAR(30)'),
        # v1.1.0: Sensor-Mapping für HA-Integration
        ('sensor_mapping', 'JSON'),
        # v2.0.3: Community-Sharing Hash
        ('community_hash', 'VARCHAR(64)'),
        # v4.3.5 (N-833): selbst vergebene, noch unbestätigte Community-Kennung
        ('community_hash_ausstehend', 'VARCHAR(64)'),
        # v2.3.0: Land-Auswahl für DACH-Unterstützung
        ('standort_land', 'VARCHAR(5)'),
        # Horizont-Profil für PVGIS
        ('horizont_daten', 'JSON'),
        # Steuerliche Behandlung (Kleinunternehmerregelung)
        ('steuerliche_behandlung', "VARCHAR(30) DEFAULT 'keine_ust'"),
        ('ust_satz_prozent', 'FLOAT DEFAULT 19.0'),
        # v2.6.0: Connector-Konfiguration für direkte Geräteverbindung
        ('connector_config', 'JSON'),
        # v3.5.0: Wettermodell für Solar-Prognose (Kaskade mit Fallback)
        ('wetter_modell', "VARCHAR(50) DEFAULT 'auto'"),
        # v3.5.0: Community Auto-Share nach Monatsabschluss
        ('community_auto_share', 'BOOLEAN DEFAULT 0'),
        # v3.5.0: Netz-Puffer für Energiefluss-Farbwechsel (Watt)
        ('netz_puffer_w', 'INTEGER DEFAULT 100'),
        ('vollbackfill_durchgefuehrt', 'BOOLEAN DEFAULT 0'),
        # v3.17: Prognose-Basis (openmeteo, solcast, sfml) — DEPRECATED, durch prognose_quelle ersetzt
        ('prognose_basis', "VARCHAR(30) DEFAULT 'openmeteo'"),
        # v3.30: Prognosequelle pro Anlage (eedc, solcast, sfml)
        ('prognose_quelle', "VARCHAR(30) DEFAULT 'eedc'"),
        # §51 EEG Negativpreis-Abzug pro Anlage (manueller Schalter, Default aus)
        ('unterliegt_eeg_51', 'BOOLEAN DEFAULT 0'),
        # v3.43: Günstig-Schwelle der Börsenpreis-Sensoren (% unter Ø ohne 3 Peaks)
        ('guenstig_schwelle_prozent', 'FLOAT DEFAULT 10.0'),
    ]
    newly_added = set()
    for col_name, col_type in new_columns:
        if col_name not in existing_columns:
            connection.execute(text(f'ALTER TABLE anlagen ADD COLUMN {col_name} {col_type}'))
            newly_added.add(col_name)

    # Bestandsdaten-Heuristik: Anlagen mit substanzieller Energieprofil-Historie
    # sollen den Auto-Vollbackfill NICHT erneut auslösen. Nur beim erstmaligen
    # Anlegen der Spalte einmalig markieren.
    if 'vollbackfill_durchgefuehrt' in newly_added and 'tages_zusammenfassung' in inspector.get_table_names():
        connection.execute(text(f"""
                    UPDATE anlagen SET vollbackfill_durchgefuehrt = 1
                    WHERE id IN (
                        SELECT anlage_id FROM tages_zusammenfassung
                        GROUP BY anlage_id HAVING COUNT(*) > {VOLLBACKFILL_BESTAND_SCHWELLE_TAGE}
                    )
                """))

    # v3.30: prognose_basis → prognose_quelle migrieren
    if 'prognose_quelle' in newly_added:
        # openmeteo → eedc (Default), solcast → solcast (pur)
        connection.execute(text("""
                    UPDATE anlagen SET prognose_quelle = CASE
                        WHEN prognose_basis = 'solcast' THEN 'solcast'
                        ELSE 'eedc'
                    END
                    WHERE prognose_quelle IS NULL OR prognose_quelle = 'eedc'
                """))

    # Datenchecker-Achse A1 (v3.39.0): Dead-Strategie-Werte im
    # sensor_mapping-JSON auf `keine` umschreiben — Hard-Precondition
    # vor der StrategieTyp-Enum-Reduktion (Pydantic-validiert).
    # Idempotent. [[project_datenchecker_konsistenz]]
    _migrate_sensor_mapping_strategien_clear(connection)

    # Fall B (#300): vor v3.39.0 angelegte connector_config ohne
    # field_inv_map nachrüsten — der automatische Energy-Poll publisht
    # sonst PV nur aufs Fallback-Topic und Speicher/Wallbox gar nicht.
    # Leitet die Zuordnung eindeutig aus den Investitionen ab. Idempotent.
    # [[project_connector_mqtt_energie]]
    _migrate_connector_field_inv_map_backfill(connection)


def _migrate_monatsdaten_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``monatsdaten``: fehlende Spalten, danach die Sonderkosten-Materialisierung (G19-1)."""
    if 'monatsdaten' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('monatsdaten')}
    new_columns = [
        ('durchschnittstemperatur', 'FLOAT'),
        ('sonderkosten_euro', 'FLOAT'),
        ('sonderkosten_beschreibung', 'VARCHAR(500)'),
        ('notizen', 'VARCHAR(1000)'),
        ('netzbezug_durchschnittspreis_cent', 'FLOAT'),
        # v3.1.0: Energiebilanz-Analyse
        ('ueberschuss_kwh', 'FLOAT'),
        ('defizit_kwh', 'FLOAT'),
        ('batterie_vollzyklen', 'FLOAT'),
        ('performance_ratio', 'FLOAT'),
        ('peak_netzbezug_kw', 'FLOAT'),
        # v3.17.0: Kraftstoffpreis aus EU Oil Bulletin
        ('kraftstoffpreis_euro', 'FLOAT'),
        # v3.21.0: Alter Energiepreis (Gas/Öl) pro Monat für WP-Alternativvergleich
        ('gaspreis_cent_kwh', 'FLOAT'),
        # G19-1: Strukturierte sonstige Erträge & Ausgaben (Anlage-Ebene)
        ('sonstige_positionen', 'JSON'),
        # #392: variable Einspeisevergütung — der Satz des Monats
        ('einspeise_durchschnittspreis_cent', 'FLOAT'),
    ]
    for col_name, col_type in new_columns:
        if col_name not in existing_columns:
            connection.execute(text(f'ALTER TABLE monatsdaten ADD COLUMN {col_name} {col_type}'))

    # G19-1: Alt-Sonderkosten als Ausgabe-Position materialisieren
    # (idempotent — füllt nur Zeilen mit sonstige_positionen IS NULL).
    _migrate_monatsdaten_sonderkosten_zu_positionen(connection)


def _migrate_pvgis_prognosen_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``pvgis_prognosen``: fehlende Spalten, danach Bereinigung und Index «eine aktive» (A17/P5)."""
    if 'pvgis_prognosen' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('pvgis_prognosen')}
    new_columns = [
        ('gesamt_leistung_kwp', 'FLOAT'),
        ('module_monatswerte', 'JSON'),
        ('horizont_verwendet', 'BOOLEAN DEFAULT 0'),
        # v4.0.11 (#363): Strahlungsdatensatz der Zahl. Bewusst ohne
        # DEFAULT — NULL bedeutet „vor der Umstellung geschrieben, also
        # aus PVGIS v5_2/SARAH2" und ist der Auslöser, der eine Anlage
        # ohne Stammdaten-Änderung einmalig nachziehen lässt.
        ('raddatabase', 'VARCHAR(50)'),
    ]
    for col_name, col_type in new_columns:
        if col_name not in existing_columns:
            connection.execute(text(f'ALTER TABLE pvgis_prognosen ADD COLUMN {col_name} {col_type}'))

    # A17/P5: Invariante „genau eine aktive Prognose je Anlage".
    # Reihenfolge ist zwingend — erst bereinigen, dann der Index, sonst
    # scheitert `CREATE UNIQUE INDEX` auf Bestandsdaten. Beides idempotent,
    # beides ohne Löschen (deaktivieren ≠ entfernen) und nicht blockierend.
    _migrate_pvgis_eine_aktive_prognose(connection)
    _migrate_pvgis_index_eine_aktive(connection)


def _migrate_investitionen_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``investitionen``: fehlende Spalten, danach die vier Daten-Migrationen des Tabellen-Blocks."""
    if 'investitionen' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('investitionen')}
    new_columns = [
        ('leistung_kwp', 'FLOAT'),
        ('ausrichtung', 'VARCHAR(50)'),
        ('neigung_grad', 'FLOAT'),
        ('ha_entity_id', 'VARCHAR(255)'),
        # v3.14.0: Stilllegungsdatum (Issue #123) — historische Aggregate
        # blenden Investitionen nicht mehr rückwirkend aus
        ('stilllegungsdatum', 'DATE'),
        # #284: Graue Herstellungs-Last (CO2) — optionales Override für die
        # CO2-Amortisation; leer = Default-Richtwert nach Typ/Größe.
        ('graue_last_kg', 'FLOAT'),
    ]
    for col_name, col_type in new_columns:
        if col_name not in existing_columns:
            connection.execute(text(f'ALTER TABLE investitionen ADD COLUMN {col_name} {col_type}'))

    # v3.25.0: Investitions-Parameter-Key-Vereinheitlichung (siehe
    # docs/archive/INVENTUR-INVESTITIONS-PARAMETER.md). 7 Drift-Bugs zwischen Form/Wizard
    # und Backend-Reads sind in v3.25.0 gefixt — bestehende Anlagen können historisch
    # aber alte Keys gespeichert haben (typischerweise nicht, weil Form/Wizard-Schreibseite
    # immer kanonisch war, aber HA-Import o. ä. Schreib-Pfade können zu Drift geführt haben).
    # Diese Migration schreibt alte Keys auf neue Kanon-Keys um. Idempotent.
    _migrate_investitionen_parameter_keys_v325(connection)

    # v3.25.8: verbrauch_daten-JSON Legacy-Keys auf Kanon-Keys umschreiben
    # (Drift-Audit Bündel G — `pv_erzeugung_kwh`/`erzeugung_kwh`,
    # `heizenergie_kwh`/`heizung_kwh`, `ladung_kwh`/`verbrauch_kwh`,
    # `ladung_netz_kwh`/`speicher_ladung_netz_kwh`). Idempotent.
    _migrate_verbrauch_daten_keys_v326(connection)

    # Etappe A (Issue #264): `laedt_aus_netz` als eigener Erfassungs-
    # Schalter. Backfill: arbitrage_faehig=true ⇒ laedt_aus_netz=true.
    _migrate_speicher_laedt_aus_netz_backfill(connection)

    # E-16/E-19 Satz 4 (15.12.2026): bestehende Plug-in-Hybride (gepflegter Eigenverbrauch) bekommen ihre
    # Fahrzeugart, ihre bisherigen Kilometer zählen bis zur Bestätigung nicht. Idempotent.
    _migrate_eauto_fahrzeugart_backfill(connection)

    # kWp-Verteilung-Etappe (#289/#651): pv_erzeugung_kwh ist ein rein
    # manuelles Aggregat — Auto-Summen mit Pro-Modul-Werten im Monat
    # leeren, Read-time-Verteilung übernimmt. Idempotent.
    _migrate_pv_erzeugung_aggregat_clear(connection)


def _migrate_strompreise_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``strompreise``: fehlende Spalten."""
    if 'strompreise' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('strompreise')}
    if 'verwendung' not in existing_columns:
        connection.execute(text("ALTER TABLE strompreise ADD COLUMN verwendung VARCHAR(30) DEFAULT 'allgemein'"))
    # G19-1 K3 (R19-3): jährliche Zähler-/Messstellengebühr (Ausweis-only)
    if 'zaehlergebuehr_euro_jahr' not in existing_columns:
        connection.execute(text("ALTER TABLE strompreise ADD COLUMN zaehlergebuehr_euro_jahr FLOAT"))
    # #392: Häkchen „Einspeisevergütung wechselt monatlich"
    if 'einspeisung_variabel' not in existing_columns:
        connection.execute(text("ALTER TABLE strompreise ADD COLUMN einspeisung_variabel BOOLEAN NOT NULL DEFAULT 0"))


def _migrate_mqtt_gateway_mappings_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``mqtt_gateway_mappings``: fehlende Spalte ``preset_id``."""
    if 'mqtt_gateway_mappings' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('mqtt_gateway_mappings')}
    if 'preset_id' not in existing_columns:
        connection.execute(text('ALTER TABLE mqtt_gateway_mappings ADD COLUMN preset_id VARCHAR(50)'))


def _migrate_tages_zusammenfassung_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``tages_zusammenfassung``: fehlende Spalten (rein additiv)."""
    if 'tages_zusammenfassung' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('tages_zusammenfassung')}
    if 'komponenten_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN komponenten_kwh JSON'))
    # N-384: GTI-Tagessumme — der NENNER der Performance Ratio. Rein additiv,
    # Bestandszeilen bleiben NULL („nicht erhoben", keine 0). Ohne diese Spalte
    # war die Kennzahl für niemanden nachrechenbar; angezeigt wurde daneben die
    # horizontale Globalstrahlung, die nicht in ihrer Formel steht.
    if 'gti_summe_wh_m2' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN gti_summe_wh_m2 FLOAT'))
    # v3.3.0: PV-Prognose für Lernfaktor
    if 'pv_prognose_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN pv_prognose_kwh FLOAT'))
    # v3.4.1: SFML-Tagesprognose für Prognose-Vergleich
    if 'sfml_prognose_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN sfml_prognose_kwh FLOAT'))
    # v3.16.0: Börsenpreis-Tagesaggregation
    if 'boersenpreis_avg_cent' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN boersenpreis_avg_cent FLOAT'))
    if 'boersenpreis_min_cent' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN boersenpreis_min_cent FLOAT'))
    if 'negative_preis_stunden' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN negative_preis_stunden INTEGER'))
    if 'einspeisung_neg_preis_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN einspeisung_neg_preis_kwh FLOAT'))
    # Kraftstoffpreis (EU Weekly Oil Bulletin, €/L)
    if 'kraftstoffpreis_euro' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN kraftstoffpreis_euro FLOAT'))
    # v3.17.0: Solcast PV-Prognose (p50, p10, p90)
    if 'solcast_prognose_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN solcast_prognose_kwh FLOAT'))
    if 'solcast_p10_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN solcast_p10_kwh FLOAT'))
    if 'solcast_p90_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN solcast_p90_kwh FLOAT'))
    # Day-Ahead Stundenprofil-Snapshot (24 Werte JSON, vor Sonnenaufgang gefroren)
    if 'pv_prognose_stundenprofil' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN pv_prognose_stundenprofil JSON'))
    if 'solcast_prognose_stundenprofil' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN solcast_prognose_stundenprofil JSON'))
    # Tracking #110 „A": SFML/Tom-HA echtes Stundenprofil (Backward-Slots)
    if 'sfml_prognose_stundenprofil' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN sfml_prognose_stundenprofil JSON'))
    # v3.24.0 (Issue #136): WP-Starts und andere Counter pro Komponente
    if 'komponenten_starts' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN komponenten_starts JSON'))
    # Prognose-Kanon §6: konvergenz-gefrorener Genauigkeits-Endwert
    # (rollt mit, bis OM für den Tag konvergiert; dann via _final_at fix).
    if 'pv_prognose_final_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN pv_prognose_final_kwh FLOAT'))
    if 'pv_prognose_final_at' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN pv_prognose_final_at VARCHAR(40)'))
    # N-782: Abendstand der eedc-Prognose (Kanon) fürs Genauigkeits-Tracking.
    # Rückwärts leer (NULL = «nicht erhoben»), kein Backfill: der Kanon-Tageswert
    # rollt, ein früherer Abendstand ist nirgends aufgezeichnet.
    if 'pv_prognose_eedc_final_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN pv_prognose_eedc_final_kwh FLOAT'))
    # Päckchen CC: Stand «Mittag» je Quelle (first-write ab 12:00) und die Kaskaden-Reihe des Korrektur-Wächters.
    # Rückwärts leer (NULL = «nicht erhoben»), kein Backfill.
    for _spalte, _typ in (
        ('pv_prognose_eedc_mittag_kwh', 'FLOAT'), ('pv_prognose_om_mittag_kwh', 'FLOAT'),
        ('solcast_mittag_kwh', 'FLOAT'), ('sfml_mittag_kwh', 'FLOAT'),
        ('pv_prognose_kaskade_stundenprofil', 'JSON'),
    ):
        if _spalte not in existing_columns:
            connection.execute(text(f'ALTER TABLE tages_zusammenfassung ADD COLUMN {_spalte} {_typ}'))
    # N-141 Weg (c): abgeleiteter PV-/Netz-Anteil der Heimladung.
    # Rein additiv — Bestandszeilen bleiben NULL, und NULL heißt
    # „keine Aussage". Damit gibt es KEINE rückwirkende Änderung an
    # historischen Werten (Rahmenbedingung 5, Gernot 2026-08-08).
    if 'emob_ladung_pv_abgeleitet_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN emob_ladung_pv_abgeleitet_kwh FLOAT'))
    if 'emob_ladung_netz_abgeleitet_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN emob_ladung_netz_abgeleitet_kwh FLOAT'))
    # N-569-Ergänzung: davon aus dem Speicher (Teilmenge des PV-Anteils). Additiv,
    # Bestand bleibt NULL = keine Aussage.
    if 'emob_ladung_speicher_abgeleitet_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN emob_ladung_speicher_abgeleitet_kwh FLOAT'))
    # N-547: das Lern-SOLL des Korrekturprofils (rohe, GEKAPPTE, aber
    # unkorrigierte OpenMeteo-Reihe) — getrennt von der Vorhersage
    # `pv_prognose_stundenprofil`, gegen die bis 22.09.2026 gelernt
    # wurde (zirkulär: Faktoren konvergierten auf √r statt r).
    # ⛔ RÜCKWÄRTS LEER, kein Backfill: Bestandszeilen tragen die
    # korrigierte Reihe, eine Rückrechnung wäre geraten. Die Bins
    # behalten dafür ihren alten Faktor, bis das Gate ihrer Stufe mit
    # NEUEN Datenpunkten erreicht ist (Korrekturprofil-Aggregator).
    if 'lern_soll_stundenprofil_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN lern_soll_stundenprofil_kwh JSON'))
    if 'lern_soll_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN lern_soll_kwh FLOAT'))
    # Zählerlücken wie HA (R4/R9): `verworfen` ist Markierung UND
    # Regelmarke. Rein additiv, kein Backfill — Altbestand behält NULL
    # und rechnet damit weiter nach N-92, bis er neu aggregiert wird
    # (E6/E7; der Daten-Checker nennt die Tage). Kein Start-Rewrite.
    if 'verworfen' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN verworfen JSON'))
    # N-567: Nachtrag nach Nullstunden (nur benannt, zählt wie in HA). Rein additiv,
    # kein Backfill — Bestandstage bekommen ihn mit der nächsten Neuaggregation.
    if 'nachtrag' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_zusammenfassung ADD COLUMN nachtrag JSON'))


def _migrate_korrekturprofile_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``korrekturprofile``: Übergangs-Marker N-547."""
    if 'korrekturprofile' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('korrekturprofile')}
    if 'lern_basis_pro_bin' not in existing_columns:
        connection.execute(text('ALTER TABLE korrekturprofile ADD COLUMN lern_basis_pro_bin JSON'))
    if 'lern_umstellung_am' not in existing_columns:
        connection.execute(text('ALTER TABLE korrekturprofile ADD COLUMN lern_umstellung_am DATE'))


def _migrate_tages_energie_profil_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``tages_energie_profil``: fehlende Spalten; v3.6.9 löscht beim ersten Mal die Altdaten."""
    if 'tages_energie_profil' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('tages_energie_profil')}
    if 'waermepumpe_kw' not in existing_columns:
        # Altdaten löschen (einmalig, nur wenn neue Spalten noch nicht existieren)
        connection.execute(text('DELETE FROM tages_energie_profil'))
        connection.execute(text('DELETE FROM tages_zusammenfassung'))
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN waermepumpe_kw FLOAT'))
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN wallbox_kw FLOAT'))
    # v3.12.3: Per-Komponenten-Aufschlüsselung für Vollbackfill
    if 'komponenten' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN komponenten JSON'))
    # v3.16.0: Stündlicher Strompreis (Sensor + Börsenpreis getrennt)
    if 'strompreis_cent' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN strompreis_cent FLOAT'))
    if 'boersenpreis_cent' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN boersenpreis_cent FLOAT'))
    # v3.24.0 (Issue #136): WP-Kompressor-Starts pro Stunde
    if 'wp_starts_anzahl' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN wp_starts_anzahl INTEGER'))
    # Issue #238: WP-Betriebsstunden pro Stunde (analog Kompressor-Starts)
    if 'wp_betriebsstunden' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN wp_betriebsstunden FLOAT'))
    # N-239: Ladestand je Speicher-Investition. Rein **additiv** — kein
    # Backfill, keine Neuberechnung beim Start. Altbestand behält `NULL`
    # und damit die Ein-Gerät-Zahl in `soc_prozent`; sichtbar gemacht
    # wird das vom Daten-Checker, repariert auf Knopfdruck über die
    # bestehende Neu-Aggregation. Ein stiller Massen-Rewrite beim Start
    # wäre der „große Heiler-Knopf", den dieses Projekt ausschließt.
    if 'soc_je_speicher' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN soc_je_speicher JSON'))
    # #263 K-2: Betriebsmodus je Wärmepumpe/Klimaanlage in dieser Stunde.
    # Dieselbe Bauform und dieselbe Zurückhaltung wie eine Zeile darüber:
    # rein **additiv**, kein Backfill, keine Neuberechnung beim Start.
    # Hier ist der Verzicht sogar zwingend statt nur vorsichtig — der
    # Modus lässt sich gar nicht nachtragen: `/history/period` liest den
    # recorder (Default-Purge 10 Tage), und Long-Term-Statistics gibt es
    # nur für numerische Sensoren mit `state_class`. Ein `climate`-
    # Zustand hat keine. Wer den Sensor heute zuordnet, bekommt die
    # Aufteilung ab heute; Altbestand bleibt `NULL` = „nicht hingesehen".
    if 'betriebsmodus_je_wp' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN betriebsmodus_je_wp JSON'))
    # Zählerlücken wie HA (R2): Spanne je Achse, nur für n > 1.
    # Additiv, Altbestand NULL (= jede Achse trägt ihre Stunde).
    if 'spannen' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN spannen JSON'))
    # v3.26.0: Stündliches Wetter (Bewölkung, Niederschlag, WMO-Code)
    # für Wetter-Stratifizierung und Korrekturprofil — siehe KONZEPT-KORREKTURPROFIL.md
    if 'bewoelkung_prozent' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN bewoelkung_prozent FLOAT'))
    if 'niederschlag_mm' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN niederschlag_mm FLOAT'))
    if 'wetter_code' not in existing_columns:
        connection.execute(text('ALTER TABLE tages_energie_profil ADD COLUMN wetter_code INTEGER'))


def _migrate_emob_ladebloecke_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``emob_ladebloecke``: fehlende Spalte ``speicher_kwh``."""
    if 'emob_ladebloecke' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('emob_ladebloecke')}
    if 'speicher_kwh' not in existing_columns:
        connection.execute(text('ALTER TABLE emob_ladebloecke ADD COLUMN speicher_kwh FLOAT'))


def _migrate_sensor_snapshots_quelle(connection, inspector) -> None:
    """Leiter-Schritt ``sensor_snapshots``: Spalte ``quelle`` samt UPDATE-Sicherheitsnetz."""
    if 'sensor_snapshots' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('sensor_snapshots')}
    if 'quelle' not in existing_columns:
        connection.execute(text(
            "ALTER TABLE sensor_snapshots ADD COLUMN quelle VARCHAR(20) NOT NULL DEFAULT 'unknown'"
        ))
        # Idempotenz-Sicherheitsnetz: bestehende Zeilen explizit auf 'unknown'
        # setzen, falls die DEFAULT-Klausel auf älteren SQLite-Versionen nicht
        # rückwirkend wirkt.
        connection.execute(text(
            "UPDATE sensor_snapshots SET quelle = 'unknown' WHERE quelle IS NULL"
        ))


def _migrate_source_provenance_spalten(connection, inspector) -> None:
    """Leiter-Schritt Etappe 3d P1: ``source_provenance`` an vier Tabellen samt UPDATE-Sicherheitsnetz."""
    for tbl in ('monatsdaten', 'investition_monatsdaten',
                'tages_zusammenfassung', 'tages_energie_profil'):
        if tbl in inspector.get_table_names():
            existing = {col['name'] for col in inspector.get_columns(tbl)}
            if 'source_provenance' not in existing:
                connection.execute(text(
                    f"ALTER TABLE {tbl} ADD COLUMN source_provenance JSON "
                    "NOT NULL DEFAULT '{}'"
                ))
                # Idempotenz-Sicherheitsnetz für ältere SQLite-Versionen,
                # bei denen DEFAULT '{}' beim ALTER nicht rückwirkend wirkt.
                connection.execute(text(
                    f"UPDATE {tbl} SET source_provenance = '{{}}' "
                    "WHERE source_provenance IS NULL"
                ))


def _migrate_source_hash_spalten(connection, inspector) -> None:
    """Leiter-Schritt Etappe 3d P1: ``source_hash`` an ``monatsdaten`` und ``investition_monatsdaten``."""
    for tbl in ('monatsdaten', 'investition_monatsdaten'):
        if tbl in inspector.get_table_names():
            existing = {col['name'] for col in inspector.get_columns(tbl)}
            if 'source_hash' not in existing:
                connection.execute(text(
                    f"ALTER TABLE {tbl} ADD COLUMN source_hash VARCHAR(80)"
                ))


def _migrate_geprueft_gegen_spalten(connection, inspector) -> None:
    """Leiter-Schritt v4.0.6: ``geprueft_gegen`` an zwei Tabellen samt UPDATE-Sicherheitsnetz."""
    for tbl in ('monatsdaten', 'investition_monatsdaten'):
        if tbl in inspector.get_table_names():
            existing = {col['name'] for col in inspector.get_columns(tbl)}
            if 'geprueft_gegen' not in existing:
                connection.execute(text(
                    f"ALTER TABLE {tbl} ADD COLUMN geprueft_gegen JSON "
                    "NOT NULL DEFAULT '{}'"
                ))
                # Sicherheitsnetz für ältere SQLite-Versionen, bei denen
                # DEFAULT '{}' beim ALTER nicht rückwirkend wirkt.
                connection.execute(text(
                    f"UPDATE {tbl} SET geprueft_gegen = '{{}}' "
                    "WHERE geprueft_gegen IS NULL"
                ))


def _migrate_infothek_eintraege_spalten(connection, inspector) -> None:
    """Leiter-Schritt ``infothek_eintraege``: fehlende Spalten."""
    if 'infothek_eintraege' not in inspector.get_table_names():
        return
    existing_columns = {col['name'] for col in inspector.get_columns('infothek_eintraege')}
    if 'ansprechpartner_id' not in existing_columns:
        connection.execute(text('ALTER TABLE infothek_eintraege ADD COLUMN ansprechpartner_id INTEGER REFERENCES infothek_eintraege(id) ON DELETE SET NULL'))
    # v3.15.2: Flag für Anlagendokumentation
    if 'in_anlagendoku' not in existing_columns:
        connection.execute(text('ALTER TABLE infothek_eintraege ADD COLUMN in_anlagendoku BOOLEAN DEFAULT 1'))


def _migrate_infothek_investition_junction(connection, inspector) -> None:
    """Leiter-Schritt v3.15.2: Junction ``infothek_investition`` anlegen und die 1:1-Verknüpfungen übertragen."""
    table_names = inspector.get_table_names()
    if 'infothek_investition' not in table_names and 'infothek_eintraege' in table_names:
        # Junction Table manuell erstellen (vor create_all, damit Datenmigration sofort läuft)
        connection.execute(text("""
                CREATE TABLE infothek_investition (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    infothek_eintrag_id INTEGER NOT NULL REFERENCES infothek_eintraege(id) ON DELETE CASCADE,
                    investition_id INTEGER NOT NULL REFERENCES investitionen(id) ON DELETE CASCADE,
                    UNIQUE(infothek_eintrag_id, investition_id)
                )
            """))
        # Bestehende 1:1-Verknüpfungen übertragen
        connection.execute(text("""
                INSERT OR IGNORE INTO infothek_investition (infothek_eintrag_id, investition_id)
                SELECT id, investition_id FROM infothek_eintraege WHERE investition_id IS NOT NULL
            """))


async def run_migrations(conn):
    """
    Führt einfache Migrationen durch.

    SQLite unterstützt keine nativen ALTER TABLE ADD COLUMN,
    daher prüfen wir ob Spalten existieren und fügen sie hinzu.

    Form (RF-40, 3.11.2026): ``_run_migrations`` ist eine **Aufrufliste in Ausführungsreihenfolge** — je
    Tabellen-Block der Leiter ein Schritt ``_migrate_<tabelle>_<zweck>(connection, inspector)`` (Modulfunktionen
    oberhalb), dahinter die drei Schritte, die schon eigene Funktionen waren. **Reihenfolge ist Vertrag** — neue
    Schritte ans Ende, nie einsortieren; ein Schritt, der Daten umschreibt, bleibt ein eigener Schritt. Gate:
    ``test_migrations_round_trip.py`` und der Schema-Dump (``docs/DEVELOPMENT.md`` → Golden Master).
    """
    from sqlalchemy import inspect

    def _run_migrations(connection):
        # Reihenfolge ist Vertrag — neue Schritte ans Ende, nie einsortieren.
        inspector = inspect(connection)

        # v0.8.0+: Neue Spalten zur anlagen Tabelle
        _migrate_anlagen_spalten(connection, inspector)

        # v1.1.0: Neue Spalten zur monatsdaten Tabelle
        _migrate_monatsdaten_spalten(connection, inspector)

        # v2.3.2: Neue Spalten zur pvgis_prognosen Tabelle (per-Modul-Daten + gesamt kWp)
        _migrate_pvgis_prognosen_spalten(connection, inspector)

        # v0.9.5+: Neue Spalten zur investitionen Tabelle (PV-Module spezifisch)
        _migrate_investitionen_spalten(connection, inspector)

        # Spezialtarife: verwendung-Feld für Strompreise
        _migrate_strompreise_spalten(connection, inspector)

        # v3.5.0: Preset-ID für MQTT-Gateway-Mappings
        _migrate_mqtt_gateway_mappings_spalten(connection, inspector)

        # v3.2.0: Per-Komponenten kWh in TagesZusammenfassung
        _migrate_tages_zusammenfassung_spalten(connection, inspector)

        # N-547: Übergangs-Marker am Korrekturprofil. `lern_basis_pro_bin` sagt
        # je Bin, ob sein Faktor schon gegen das neue Lern-SOLL gelernt ist
        # („neu") oder noch der zirkulär gelernte Bestand ist („alt");
        # `lern_umstellung_am` trägt den Beginn der 365-Tage-Keep-Regel.
        # NULL bei Bestandszeilen — der Aggregator liest das als „alt" bzw.
        # setzt das Datum beim ersten Lauf.
        _migrate_korrekturprofile_spalten(connection, inspector)

        # v3.6.9: Energieprofil-Revision — vorzeichenbasierte Aggregation, WP/Wallbox separat
        # Altdaten werden gelöscht (fehlerhafte kategorie-basierte Aggregation),
        # neue Spalten waermepumpe_kw und wallbox_kw werden ergänzt.
        _migrate_tages_energie_profil_spalten(connection, inspector)

        # Etappe 3c P1 (KONZEPT-ENERGIEPROFIL-3C.md): Source-Marker auf SensorSnapshot.
        # Diagnostiziert Schreib-Pfad pro Snapshot — Voraussetzung für 3d-Schablone.
        # N-555 Stufe 3 / N-569: `emob_ladebloecke` entsteht per `create_all`; eine
        # Entwicklungs-DB, die die Tabelle vor der Spalte `speicher_kwh` bekam, holt sie nach.
        _migrate_emob_ladebloecke_spalten(connection, inspector)

        _migrate_sensor_snapshots_quelle(connection, inspector)

        # Etappe 3d P1 (KONZEPT-DATENPIPELINE.md Sektion 3.2 + 6.1):
        # source_provenance JSON-Spalte auf 4 Aggregat-Tabellen für Per-Feld-Provenance,
        # source_hash TEXT-Spalte auf monatsdaten + investition_monatsdaten für
        # Idempotenz-Detection bei Cloud-/CSV-Re-Imports (P2-Lieferung).
        # Helper write_with_provenance() liest/schreibt diese Spalten erst ab P3.
        _migrate_source_provenance_spalten(connection, inspector)
        _migrate_source_hash_spalten(connection, inspector)

        # v4.0.6 (PN 90128): geprueft_gegen JSON-Spalte — je Feld die bewusst
        # behaltene Situation {"sensor": …, "wert": …}. Leeres Dict für
        # Bestandsdaten heißt schlicht „nichts bestätigt", es geht nichts verloren.
        _migrate_geprueft_gegen_spalten(connection, inspector)

        # v3.5.0: Infothek — Ansprechpartner-Verknüpfung
        _migrate_infothek_eintraege_spalten(connection, inspector)

        # v3.15.2: Infothek N:M Verknüpfung mit Investitionen (Junction Table)
        # Tabelle wird von create_all erstellt (SQLAlchemy Model), hier nur Datenmigration
        _migrate_infothek_investition_junction(connection, inspector)

        # HA-Bauform S3, E-S3-5: `kanal_quelle.verworfen_ts` (Marke «verworfen am» der Werkbank).
        _migrate_kanal_quelle_verworfen_ts(connection)
        # Ein Sensor je Feld 2t-N: `kanal_quelle.teilung` (Fortsetzung einer Teilung der Werkbank).
        _migrate_kanal_quelle_teilung(connection)

        # HA-Bauform §9, E-SG-8: `mqtt_live_snapshots.ts_unix` (Zeitachse der MQTT-Mitschrift).
        _migrate_mqtt_live_snapshot_ts_unix(connection)
        _migrate_mqtt_live_snapshot_min_max(connection)

        # Sensorwechsel U2 a1 (F1): Rand-Werte an `zuordnung_wechsel` (ansatz, stand_alt_ende, stand_neu_null);
        # U3-K (B5): `eingetragen_ts`.
        _migrate_zuordnung_wechsel_rand(connection)

    await conn.run_sync(_run_migrations)


async def _run_data_migrations() -> None:
    """Idempotente asynchrone Daten-Migrationen.

    Im Gegensatz zu `_run_migrations` (sync, SQLite-DDL) brauchen wir hier
    Snapshot-Reads + Aggregator-Aufrufe, also einen Async-Session-Pfad.
    Idempotenz über `migrations`-Tabelle: pro `name` läuft die Migration
    genau einmal pro Installation.
    """
    from datetime import datetime as _dt
    from sqlalchemy import text as _text

    async with async_session_maker() as session:
        await session.execute(_text(
            "CREATE TABLE IF NOT EXISTS migrations ("
            "  name VARCHAR(100) PRIMARY KEY,"
            "  applied_at TEXT NOT NULL"
            ")"
        ))
        await session.commit()

        async def _apply_once(name: str, fn) -> None:
            already = await session.execute(
                _text("SELECT 1 FROM migrations WHERE name = :n"), {"n": name}
            )
            if already.scalar_one_or_none():
                return
            try:
                await fn(session)
            except Exception as e:
                logger.error(f"Daten-Migration {name} fehlgeschlagen: {type(e).__name__}: {e}")
                await session.rollback()
                return
            await session.execute(
                _text("INSERT INTO migrations (name, applied_at) VALUES (:n, :t)"),
                {"n": name, "t": _dt.now().isoformat()},
            )
            await session.commit()

        # Etappe 3c P2: Counter-Stundenwerte auf Backward umrechnen
        from backend.services.snapshot.migrate import migrate_3c_p2_counter_backward
        await _apply_once("etappe_3c_p2_counter_hourly_backward", migrate_3c_p2_counter_backward)

        # Etappe 3d P3: Initial-source_provenance für Bestandsdaten
        from backend.services.provenance_migrate import (
            migrate_3d_p3_initial_provenance_legacy_unknown,
        )
        await _apply_once(
            "etappe_3d_p3_initial_provenance_legacy_unknown",
            migrate_3d_p3_initial_provenance_legacy_unknown,
        )

        # N-738: Formular-Neuanlagen seit 09.05.2026 (N-735) bekommen ihren `manual:form`-Stempel der Netzfelder nach;
        # Zeilen des alten Monatsabschluss-Assistenten bleiben unberührt. MUSS nach der Initial-Provenance laufen
        # (sonst sähe sie Altzeilen ohne Stempel als Formularzeilen).
        from backend.services.provenance_migrate import migrate_n738_formular_neuanlage_nachstempeln
        await _apply_once(
            "n735_formular_neuanlage_nachstempeln",
            migrate_n738_formular_neuanlage_nachstempeln,
        )

        # Etappe 4 (v3.31.0): reset vollbackfill_durchgefuehrt für Anlagen
        # mit HA-Integration, damit der nächste Monatsabschluss einen
        # Auto-Vollbackfill aus HA-LTS auslöst und alte Mix-Source-Aggregate
        # durch saubere LTS-Werte ersetzt werden.
        from backend.services.etappe_4_migrate import (
            migrate_etappe_4_reset_vollbackfill,
        )
        await _apply_once(
            "etappe_4_v3_31_0_reset_vollbackfill_for_ha_lts_switch",
            migrate_etappe_4_reset_vollbackfill,
        )

        # v3.33.0 (Issue #290): Historische LTS-komponenten_kwh-Drift
        # bereinigen. MUSS nach dem Helper-basierten Aggregator-Fix
        # (Schritt 1–3) laufen, sonst reaggregiert sie mit dem alten Bug.
        from backend.services.migrations.migrate_v3_33_0_lts_komponenten_kwh import (
            migrate_lts_komponenten_kwh_bug,
        )
        await _apply_once(
            "v3_33_0_lts_komponenten_kwh_bereinigung",
            migrate_lts_komponenten_kwh_bug,
        )

        # Phase 2a Etappe 4 (#262 u. a.): E-Mob-Heimladung in den kanonischen
        # Wallbox-Slot konsolidieren, damit der strukturelle Read (Etappe 2)
        # un-migrierte Dual-Daten nicht unterzählt. MUSS mit der Read-/Write-
        # Umstellung (Etappe 2+3) zusammen ausgeliefert werden.
        from backend.services.migrations.migrate_emob_canonical_source import (
            migrate_emob_canonical_source,
        )
        await _apply_once(
            "phase_2a_emob_canonical_source",
            migrate_emob_canonical_source,
        )

        # N-555 Stufe 1, Regel 5: herkunftslose E-Auto-`ladung_kwh` sind Umbuchungen
        # der Startroutine (`_migrate_verbrauch_daten_keys_v326`, bis 25.09.2026) —
        # zurück in den Fahrverbrauch bzw. entfernt. Grenze 09.05.2026 (Stempel
        # `legacy:unknown`) im Modul-Docstring. MUSS nach der Initial-Provenance laufen,
        # sonst sähe sie Zeilen ohne jeden Stempel als Umbuchung.
        from backend.services.migrations.migrate_eauto_fahrverbrauch_rueckbenennung import (
            migrate_eauto_fahrverbrauch_rueckbenennung,
        )
        await _apply_once(
            "n555_eauto_fahrverbrauch_rueckbenennung",
            migrate_eauto_fahrverbrauch_rueckbenennung,
        )

        # Datenquellen-V4 B8: effektive Quelle jedes Feldes explizit machen
        # (§2h HA-first, konservativ Inbound). Additiv/idempotent, kein HTTP →
        # Fundament für den keine-Default-Flip (B8-2).
        from backend.services.migrations.migrate_datenquellen_materialisieren import (
            materialisiere_datenquellen,
        )
        await _apply_once(
            "datenquellen_v4_b8_materialisieren",
            materialisiere_datenquellen,
        )

        # Datenquellen-V4: Vorzeichen-Umkehr vereinheitlichen — Legacy live_invert
        # + quellen[].invertieren + Gateway-Transform-Invert in EINEN quellen-
        # unabhängigen Store `sensor_mapping.invertieren`. Additiv/idempotent, kein HTTP.
        from backend.services.migrations.migrate_invert_vereinheitlichen import (
            migrate_invert_vereinheitlichen,
        )
        await _apply_once(
            "datenquellen_v4_invert_vereinheitlichen",
            migrate_invert_vereinheitlichen,
        )

        # Datenquellen-V4 B7-5c: Import-/Export-Richtung explizit festschreiben,
        # BEVOR der neue Default greift (HA vorhanden → Import aus). Ohne diesen
        # Schritt verstummte ein Bestands-Add-on, das heute per ENV-Flag über MQTT
        # importiert, still. Additiv/idempotent, kein HTTP.
        from backend.services.migrations.migrate_mqtt_richtungen import (
            migriere_mqtt_richtungen,
        )
        await _apply_once(
            "datenquellen_v4_b7_5c_mqtt_richtungen",
            migriere_mqtt_richtungen,
        )

        # Datenquellen-V4: HA-Zuordnungen, die ab v4.0.0 NUR im `quellen`-Store
        # gelandet sind, in `basis`/`investitionen` nachziehen. Ohne sie bleiben
        # in der Fläche zugeordnete Sensoren für alle Aufzähl-Leser unsichtbar
        # (Daten-Checker „Kein Basis-Zähler", Cockpit/Tag/Monat leer — Forum
        # #89667/36–41). Additiv, kein HTTP.
        from backend.services.migrations.migrate_quellen_ins_mapping import (
            migriere_quellen_ins_mapping,
        )
        await _apply_once(
            "datenquellen_v4_quellen_ins_mapping",
            migriere_quellen_ins_mapping,
        )

        # N-780 (Päckchen U): Inbound-Stempel an Energie-Feldern ohne Leser (B8/Pass 1) auf „Keine" — der Wert wurde nie
        # gelesen; Gateway- und HA-Zuordnungen bleiben. Idempotent, kein HTTP.
        from backend.services.migrations.migrate_ohne_leser_inbound_stempel import (
            ohne_leser_inbound_stempel_auf_keine,
        )
        await _apply_once(
            "n780_ohne_leser_inbound_stempel_auf_keine",
            ohne_leser_inbound_stempel_auf_keine,
        )

        # Fund-Päckchen H (H2): abgeleiteter Heimlade-Kanal ab dem ersten markierten Erfassungs-Stillstand neu (der
        # Stundenlauf schreibt mit der Regel aus Nachtrag G). Lokal, kein HTTP.
        from backend.services.migrations.migrate_heimladung_stillstand import NAME as _H2, heimladung_ab_stillstand_neu
        await _apply_once(_H2, heimladung_ab_stillstand_neu)

        # «Ein Sensor je Feld» L9: je Feld mit früherer Quelle einen Lauf «einzug» anlegen — ohne Home Assistant; T1 liest
        # erst der Lauf (Stundenlauf, Fortsetzen nach dem Start). Lokal, kein HTTP.
        from backend.services.zuordnung_wechsel.einzug_update import NAME as _L9, migriere as einzug_beim_update
        await _apply_once(_L9, einzug_beim_update)

        # «Ein Sensor je Feld», Teil 2t (Punkt 5): die gespeicherten Stände der Frühjahrsnacht (Stand «03:00» trug bis 2q den
        # Stand von 04:00) — je Anlage einen Lauf anlegen, ohne Home Assistant; gelesen wird, sobald es erreichbar ist.
        from backend.services.snapshot.fruehjahr_staende import NAME as _FN, migriere as fruehjahr_staende_neu
        await _apply_once(_FN, fruehjahr_staende_neu)

        # Nachtrag N2 (H63 = A): Kanal-Tage, die ein Gerät mit Beginn in der Vergangenheit bzw. eine Zuordnung zu Bestandstagen
        # umgelegt hat, neu bilden — je Anlage mit Kanal-Tagen einen Lauf anlegen; gebildet wird, sobald alles bereit ist.
        from backend.services.kanal.umgelegte_tage import NAME as _UN, migriere as umgelegte_tage_neu
        await _apply_once(_UN, umgelegte_tage_neu)

        # N-835: die gespeicherten eedc-Mittagsstände (alte Regel «IST + Rest ab der Uhr», zu niedrig) einmalig leeren —
        # «nicht erhoben» wie ein Tag ohne Mittagslauf; die übrigen Mittag-Spalten bleiben. Lokal, kein HTTP.
        from backend.services.migrations.migrate_n835_eedc_mittag import NAME as _N835, migriere as eedc_mittag_leeren
        await _apply_once(_N835, eedc_mittag_leeren)

        # N-853: die gespeicherten Korrekturprofile der Anlagen mit einem Gerät «Sonstiges» (Erzeuger) mit Erzeugungszähler
        # einmalig leeren — sie lernten das BHKW als PV mit; der Lauf um 02:30 lernt neu, ohne Übergangsregel. Lokal, kein HTTP.
        from backend.services.migrations.migrate_n853_korrekturprofil_leeren import NAME as _N853, migriere as kp_leeren
        await _apply_once(_N853, kp_leeren)

        # N-545: Die Sensor-Definitionen eines NEUEN Pakets starten bei einer
        # BESTANDSinstallation abgewaehlt (Entscheid Gernot 22.09.2026). Kein
        # `_apply_once` — der Name einer Migration gilt einmal je Installation,
        # dieser Schritt muss aber JEDES kuenftige Paket sehen; seine Idempotenz
        # traegt er selbst im `sensor_paket_stand`. MUSS nach
        # `migriere_mqtt_richtungen` laufen: der schreibt fuer Bestands-Add-ons
        # erst den expliziten `mqtt_export.enabled` — eines der drei Merkmale, an
        # denen dieser Schritt Bestand von Neuinstallation unterscheidet.
        # DB-only, kein HTTP, kein MQTT.
        try:
            from backend.services.migrations.migrate_sensor_paket_abwahl import (
                neue_sensoren_bei_bestand_abwaehlen,
            )
            await neue_sensoren_bei_bestand_abwaehlen(session)
        except Exception as e:
            logger.error(
                "Sensor-Paket-Abwahl (N-545) fehlgeschlagen: %s: %s", type(e).__name__, e
            )
            await session.rollback()

        # HINWEIS (v3.45.8): Die in v3.45.7 hier registrierte Migration
        # `batterie_kw_entladung_positiv` wurde ENTFERNT. Sie reaggregierte beim
        # Start ALLE historischen Tage über externe HTTP-Calls (HA-History +
        # awattar + open-meteo) und blockierte damit den App-Start so lange, dass
        # der Supervisor den Add-on-Start abbrach → Neustart-Schleife. Der
        # Code-Fix (batterie_kw_spalte + komponenten_beitraege) bleibt aktiv, d.h.
        # NEUE Aggregationen sind korrekt; Alt-Tage heilen sich beim nächsten
        # regulären Reaggregieren bzw. via „Tag neu berechnen". Eine sichere,
        # nicht-blockierende Historien-Korrektur kann separat nachgezogen werden.


async def init_db():
    """
    Initialisiert die Datenbank.

    Erstellt alle Tabellen falls sie nicht existieren.
    Wird beim App-Start aufgerufen.
    """
    # Importiere alle Models damit sie registriert werden
    from backend.models import anlage, monatsdaten, investition, strompreis, settings as settings_model, pvgis_prognose, activity_log, mqtt_energy_snapshot, mqtt_live_snapshot, tages_energie_profil, mqtt_gateway_mapping, infothek, api_cache, sensor_snapshot, data_provenance_log
    # N-555 Stufe 3: `emob_ladebloecke` — neue Tabelle, `create_all` legt sie idempotent an
    # (erzeugt nur Fehlendes; kein ALTER nötig, weil es sie vorher nicht gab).
    from backend.models import emob_ladeblock  # noqa: F401
    # HA-Bauform E1: `kanal` · `kanal_quelle` · `kanal_statistik` — neue Tabellen, gleiche Mechanik.
    # E2: dazu `kanal_nachfuellung` (Marke je Kanal und Entity) im selben Modul.
    from backend.models import kanal  # noqa: F401
    # Sensorwechsel mit Grund (B-1): `zuordnung_wechsel` — neue Tabelle, gleiche Mechanik.
    from backend.models import zuordnung_wechsel  # noqa: F401
    # «App: Prognose-Seiten» C2 (K2-1): `prognose_staende` — neue Tabelle, gleiche Mechanik.
    from backend.models import prognose_stand  # noqa: F401

    # Vollbackup (B-1): ein bestätigtes Zurückspielen vor dem Schema-Lauf übernehmen; ohne Auftrag ohne Wirkung.
    from backend.services.vollbackup.auftrag import beim_start as _vollbackup_beim_start
    await _vollbackup_beim_start()

    async with engine.begin() as conn:
        # Migrationen ausführen
        await run_migrations(conn)
        # Erstelle alle Tabellen
        await conn.run_sync(Base.metadata.create_all)

    # Asynchrone Daten-Migrationen (idempotent über migrations-Tabelle)
    await _run_data_migrations()

    # N-883: die höchsten je vergebenen Nummern (Anlage, Komponente) heben — bei jedem Start, auch nach einem
    # Zurückspielen; ohne DDL, idempotent. Ein Fehler hält den Start nicht auf (dann gilt die bisherige Ablage).
    from backend.core.nummernvergabe import ablage_heben
    try:
        async with engine.begin() as conn:
            await conn.run_sync(ablage_heben)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"N-883 Nummern-Ablage nicht gehoben: {type(e).__name__}: {e}")


async def get_db() -> AsyncSession:
    """
    Dependency für FastAPI Endpoints.

    Liefert eine Datenbank-Session und schließt sie nach dem Request.

    Verwendung:
        @app.get("/example")
        async def example(db: AsyncSession = Depends(get_db)):
            ...

    Yields:
        AsyncSession: Datenbank-Session
    """
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


from contextlib import asynccontextmanager

@asynccontextmanager
async def get_session():
    """
    Context Manager für Datenbank-Session.

    Verwendung außerhalb von FastAPI Dependencies.

    Verwendung:
        async with get_session() as session:
            result = await session.execute(...)

    Yields:
        AsyncSession: Datenbank-Session
    """
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
