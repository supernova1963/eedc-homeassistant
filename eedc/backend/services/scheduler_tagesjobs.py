"""EEDC Scheduler — Tages- und Abruf-Jobs: Wetter-Archiv-Nachzug, Korrekturprofil, Connector-Tagesabruf,
PVGIS-Aktualität, Kraftstoffpreis samt Startlauf, Wetter-Lückenschluss.

Reiner Umzug aus `services/scheduler.py` (C1 «Prognose-Darstellung» Sitzung 1, 10.12.2026): Code 1:1 übernommen, kein
Verhaltenswechsel. Registriert werden die Jobs weiter in `EEDCScheduler.start`; `scheduler.py` importiert die Namen
wieder (`scheduler.<job>` bleibt gültig). Der Logger heißt wie dort, damit jede Protokollzeile wortgleich bleibt.
"""

import logging

from backend.services.activity_service import log_activity

logger = logging.getLogger("backend.services.scheduler")


async def energie_profil_archiv_nachzug_job() -> None:
    """Zieht den Wetter-Grenztag aus dem Archiv nach (täglich um 02:20, N-388).

    Details, Messung und der Grund für den Vorflug stehen im Modul-Docstring
    von ``services/energie_profil/archiv_nachzug.py``.
    """
    try:
        from backend.services.energie_profil.archiv_nachzug import (
            archiv_grenztag,
            archiv_nachzug_all,
        )

        datum = archiv_grenztag()
        results = await archiv_nachzug_all()
        ok = sum(1 for r in results.values() if r["status"] == "ok")
        uebersprungen = sum(
            1 for r in results.values() if r["status"] == "uebersprungen"
        )
        # Zweiter Schritt (N-388, Nachtrag 05.09.): Wetterzeile der über-
        # sprungenen Grenztage und — einmal je Anlage — der Altbestand.
        from backend.services.energie_profil.archiv_nachzug import wetter_nachzug_all
        wetter = await wetter_nachzug_all(results)
        altbestand = sum(
            (e.get("altbestand") or {}).get("tage", 0) for e in wetter.values()
        )
        nachgeholt = sum(
            1 for e in wetter.values() if (e.get("grenztag") or {}).get("status") == "ok"
        )
        logger.info(
            "Wetter-Archiv-Nachzug %s: %d/%d Anlagen nachgezogen, %d übersprungen"
            " (%d davon per Wetterzeile nachgeholt), Altbestand %d Tage",
            datum, ok, len(results), uebersprungen, nachgeholt, altbestand,
        )
        await log_activity(
            kategorie="scheduler",
            aktion="Wetter-Archiv-Nachzug",
            erfolg=True,
            details=(
                f"{datum}: {ok}/{len(results)} Anlagen nachgezogen"
                + (f", {uebersprungen} übersprungen" if uebersprungen else "")
                + (f", {nachgeholt} per Wetterzeile nachgeholt" if nachgeholt else "")
                + (f", Altbestand: {altbestand} Tage berichtigt" if altbestand else "")
            ),
        )
    except Exception as e:
        logger.warning(
            "Wetter-Archiv-Nachzug fehlgeschlagen: %s: %s", type(e).__name__, e
        )
        await log_activity(
            kategorie="scheduler",
            aktion="Wetter-Archiv-Nachzug fehlgeschlagen",
            erfolg=False,
            details=f"{type(e).__name__}: {e}",
        )


async def korrekturprofil_aggregation_job() -> None:
    """Aggregiert das Korrekturprofil pro Anlage (täglich um 02:30).

    Iteriert über alle Anlagen mit Koordinaten und ruft den Aggregator auf.
    Idempotent — bestehende Profile werden überschrieben, der Live-Cache via
    Lookup-Service automatisch invalidiert.
    """
    try:
        from sqlalchemy import select

        from backend.core.database import get_session
        from backend.models.anlage import Anlage
        from backend.services.korrekturprofil_aggregator import (
            aggregiere_korrekturprofil_anlage,
        )

        ok = 0
        skipped = 0
        async with get_session() as db:
            anlagen_result = await db.execute(
                select(Anlage).where(
                    Anlage.latitude.isnot(None),
                    Anlage.longitude.isnot(None),
                )
            )
            anlagen = list(anlagen_result.scalars().all())
            for anlage in anlagen:
                try:
                    res = await aggregiere_korrekturprofil_anlage(anlage, db)
                    if res.get("status") == "ok":
                        ok += 1
                    else:
                        skipped += 1
                except Exception as ex:
                    logger.warning(
                        "Korrekturprofil-Aggregation Anlage %s fehlgeschlagen: %s: %s",
                        anlage.id,
                        type(ex).__name__,
                        ex,
                    )
        logger.info(
            "Korrekturprofil-Aggregation: %d ok, %d übersprungen", ok, skipped
        )
        await log_activity(
            kategorie="scheduler",
            aktion="Korrekturprofil-Aggregation",
            erfolg=True,
            details=f"{ok} ok, {skipped} übersprungen",
        )
    except Exception as e:
        logger.warning(
            "Korrekturprofil-Aggregation fehlgeschlagen: %s: %s",
            type(e).__name__,
            e,
        )
        await log_activity(
            kategorie="scheduler",
            aktion="Korrekturprofil-Aggregation fehlgeschlagen",
            erfolg=False,
            details=f"{type(e).__name__}: {e}",
        )


async def connector_daily_poll_job() -> None:
    """Täglicher Connector-Poll (#300): Zählerstände aller Connector-Anlagen.

    Liest einmal täglich (03:30) die kumulativen kWh-Zählerstände über den
    gemeinsamen Fetch-Pfad (`fetch_and_store_snapshot` — gleiche Logik wie
    der manuelle „Aktuelle Daten anfordern"-Endpoint) und speichert sie als
    Snapshot. Läuft unabhängig vom MQTT-Inbound.

    Damit füllen sich Monatsabschluss-Vorschlag und /connectors/monatswerte
    (beide rechnen die Monats-Differenz read-seitig aus den Snapshots) auch
    ohne MQTT-Setup. Koexistenz mit der Connector-MQTT-Bridge ist harmlos:
    die Bridge publisht nur auf MQTT-Topics und schreibt keine
    meter_snapshots; zusätzliche Snapshots ändern die Monats-Differenz nicht
    (sie nutzt die Randwerte des Monats).
    """
    try:
        from sqlalchemy import select
        from backend.core.database import get_session
        from backend.models.anlage import Anlage
        from backend.services.connectors.fetch_service import (
            fetch_and_store_snapshot,
            hat_geraete_connector,
        )

        ok = 0
        fehler = 0
        fehler_beispiele: list[str] = []

        async with get_session() as db:
            result = await db.execute(select(Anlage))
            anlagen = result.scalars().all()

            for anlage in anlagen:
                if not hat_geraete_connector(anlage.connector_config):
                    continue
                try:
                    await fetch_and_store_snapshot(anlage)
                    ok += 1
                except Exception as e:
                    # Lesefehler ist im Service bereits als Activity geloggt —
                    # hier nur zählen, damit eine Anlage die Schleife nicht abbricht.
                    fehler += 1
                    if len(fehler_beispiele) < 3:
                        fehler_beispiele.append(
                            f"Anlage {anlage.id}: {type(e).__name__}: {e}"
                        )

        if ok or fehler:
            fehl = f", {fehler} fehlgeschlagen" if fehler else ""
            grund = f" — z. B. {'; '.join(fehler_beispiele)}" if fehler_beispiele else ""
            logger.info(f"Connector-Tagesabruf: {ok} Anlagen ok{fehl}{grund}")
            await log_activity(
                kategorie="scheduler",
                aktion="Connector-Tagesabruf",
                erfolg=fehler == 0,
                details=f"{ok} Anlagen ok{fehl}{grund}",
            )
    except Exception as e:
        logger.warning(f"Connector-Tagesabruf fehlgeschlagen: {type(e).__name__}: {e}")
        await log_activity(
            kategorie="scheduler",
            aktion="Connector-Tagesabruf fehlgeschlagen",
            erfolg=False,
            details=f"{type(e).__name__}: {e}",
        )


async def pvgis_aktualitaet_job() -> None:
    """Zieht die Solarprognose nach, wenn sie nicht mehr zur Anlage passt (#363).

    Ausgelöst wird ausschließlich durch eine ABWEICHUNG (Nennleistung,
    Ausrichtung, Neigung, Standort, Horizontprofil, Strahlungsdatensatz) —
    bewusst nicht durch das Alter der Prognose: PVGIS rechnet auf einem festen
    Klimamittel, ein turnusmäßiger Abruf liefert dieselbe Zahl. Die Regel steht
    als SoT in `services/pvgis_aktualitaet.py`, dort auch die Messung.

    Die eingestellten Systemverluste werden übernommen, nicht auf den Default
    zurückgesetzt. Die alte Prognose bleibt als inaktive Zeile in der Historie
    und ist über die Einstellungs-Seite wieder aktivierbar — ein Neuabruf
    verwirft nichts.

    Läuft täglich statt beim Start: ein blockierender HTTP-Aufruf im Startpfad
    hat das Add-on schon einmal in eine Neustart-Schleife gebracht (v3.45.7).
    """
    try:
        from backend.api.routes.pvgis import speichere_pvgis_prognose
        from backend.core.database import get_session
        from backend.models.anlage import Anlage
        from backend.services.pvgis_aktualitaet import pruefe_prognose
        from sqlalchemy import select

        async with get_session() as db:
            anlagen = (await db.execute(select(Anlage))).scalars().all()

            for anlage in anlagen:
                try:
                    abweichung = await pruefe_prognose(db, anlage.id)
                    if abweichung is None:
                        continue

                    await speichere_pvgis_prognose(
                        anlage_id=anlage.id,
                        system_losses=abweichung.system_losses,
                        db=db,
                    )
                    await db.commit()

                    # Eine automatisch geänderte SOLL-Zahl muss nachvollziehbar
                    # bleiben — der Grund steht im Aktivitätsprotokoll, nicht nur
                    # im Log (#363).
                    await log_activity(
                        kategorie="scheduler",
                        aktion="Solarprognose aktualisiert",
                        erfolg=True,
                        details=f"Anlage {anlage.id}: {abweichung.text}",
                        db=db,
                    )
                    logger.info(
                        "PVGIS-Aktualität: Anlage %d neu abgerufen (%s)",
                        anlage.id, abweichung.text,
                    )
                except Exception as e:
                    # Ein nicht erreichbares PVGIS darf den Lauf nicht abbrechen:
                    # die bestehende Prognose bleibt gültig, der nächste Tag
                    # versucht es erneut.
                    logger.warning(
                        "PVGIS-Aktualität Anlage %d: %s: %s",
                        anlage.id, type(e).__name__, e,
                    )
    except Exception as e:
        logger.warning("PVGIS-Aktualitäts-Job fehlgeschlagen: %s: %s", type(e).__name__, e)


async def kraftstoffpreis_job() -> None:
    """
    Aktualisiert Kraftstoffpreise für alle Anlagen aus EU Oil Bulletin.

    Wöchentlich: Lädt aktuelle XLSX, befüllt fehlende Tage in TagesZusammenfassung
    und fehlende Monate in Monatsdaten (Monatsdurchschnitt).
    """
    try:
        from backend.core.database import get_session
        from backend.models.anlage import Anlage
        from backend.services.kraftstoff_preis_service import (
            backfill_kraftstoffpreise,
            backfill_monatsdaten_kraftstoffpreise,
        )
        from sqlalchemy import select

        async with get_session() as db:
            result = await db.execute(select(Anlage))
            anlagen = result.scalars().all()

            gesamt_tage = 0
            gesamt_monate = 0
            for anlage in anlagen:
                land = anlage.standort_land or "DE"
                try:
                    info_t = await backfill_kraftstoffpreise(anlage.id, land, db)
                    gesamt_tage += info_t.get("aktualisiert", 0)
                    info_m = await backfill_monatsdaten_kraftstoffpreise(anlage.id, land, db)
                    gesamt_monate += info_m.get("aktualisiert", 0)
                except Exception as e:
                    logger.warning("Kraftstoffpreis-Backfill Anlage %d: %s", anlage.id, e)

            if gesamt_tage > 0 or gesamt_monate > 0:
                await log_activity(
                    kategorie="scheduler",
                    aktion="Kraftstoffpreis-Update",
                    erfolg=True,
                    details=f"{gesamt_tage} Tage + {gesamt_monate} Monate für {len(anlagen)} Anlagen",
                    db=db,
                )
                logger.info("Kraftstoffpreis-Job: %d Tage, %d Monate aktualisiert",
                            gesamt_tage, gesamt_monate)
    except Exception as e:
        logger.warning("Kraftstoffpreis-Job fehlgeschlagen: %s: %s", type(e).__name__, e)


async def wetter_luecken_job() -> None:
    """Füllt fehlende Monats-Wetterwerte aller Anlagen — nur Lücken.

    Gernots Freigabe-Bedingung für das Paket „Die Wetterreihe geradeziehen":
    *„nur wenn sichergestellt ist, dass zukünftig kein Monat ohne diese Daten
    entstehen kann."* Ohne ihn stünde ein Monat, dessen Vormonats-Vorbelegung
    weggefallen ist, ohne Klick leer da.

    ⛔ **Er überschreibt nichts.** Das Umlegen einer ganzen Reihe bleibt die
    angeordnete Aktion in der Reparatur-Werkbank (``WETTER_BACKFILL``).

    ⛔ **Er schreibt nie ein langjähriges Mittel.** Liefert kein messendes
    Archiv, bleibt die Lücke und der Daten-Checker nennt sie — ein
    PVGIS-TMY-Wert machte ein schwaches Jahr unsichtbar.
    """
    try:
        from backend.core.database import get_session
        from backend.models.anlage import Anlage
        from backend.services.wetter.luecken import schliesse_wetter_luecken
        from sqlalchemy import select

        async with get_session() as db:
            anlagen = (await db.execute(select(Anlage))).scalars().all()

            gefuellt = 0
            monate = 0
            offen = 0
            for anlage in anlagen:
                try:
                    r = await schliesse_wetter_luecken(db, anlage)
                    # N14: je Anlage committen — sonst hielte die Sitzung die
                    # Schreibsperre über die Abrufe der nächsten Anlage.
                    await db.commit()
                    gefuellt += r.felder_gefuellt
                    monate += r.monate_gefuellt
                    offen += len(r.ohne_messende_quelle)
                except Exception as e:
                    logger.warning(
                        "Wetter-Lückenschluss Anlage %d: %s: %s",
                        anlage.id, type(e).__name__, e,
                    )
            if gefuellt or monate:
                await db.commit()
                await log_activity(
                    kategorie="scheduler",
                    aktion="Wetterwerte-Lückenschluss",
                    erfolg=True,
                    details=(
                        f"{monate} Monat(e), {gefuellt} Feld(er) für "
                        f"{len(anlagen)} Anlagen"
                        + (f"; {offen} Monat(e) ohne messende Quelle" if offen else "")
                    ),
                    db=db,
                )
                logger.info(
                    "Wetter-Lückenschluss: %d Monate, %d Felder gefüllt", monate, gefuellt
                )
    except Exception as e:
        logger.warning("Wetter-Lückenschluss fehlgeschlagen: %s: %s", type(e).__name__, e)


async def kraftstoffpreis_startup_recovery() -> None:
    """Holt beim Start einen verpassten Kraftstoffpreis-Lauf nach.

    **Warum es das braucht (Discussion #394, gruaGit, 2026-08-23):** Der
    Cron-Trigger hat keine Misfire-Recovery. Läuft die Box um 06:00 nicht —
    Update, Neustart, abgeschaltete Nacht —, fällt der Lauf ersatzlos aus, und
    eine Monatszeile ohne Marktpreis bleibt bis zum nächsten Morgen leer. Beim
    Wochen-Takt davor war das eine Woche. Derselbe Grund wie bei
    ``sensor_snapshot_startup_recovery``, nur eine Zeitebene höher.

    **Bewusst NICHT im ``start_scheduler()``-Zweig aufgerufen** (main.py): ohne
    APScheduler gibt es überhaupt keinen Cron, dann ist der Startlauf der
    einzige Weg. Dieselbe Begründung wie beim Community-Nachsenden.

    Kostet ohne offene Zeilen keinen einzigen Request — beide Backfills zählen
    erst und laden dann.
    """
    import asyncio

    try:
        await asyncio.sleep(90)  # dem Start nicht in die Quere kommen
        await kraftstoffpreis_job()
    except Exception as e:
        logger.debug("Kraftstoffpreis-Startlauf fehlgeschlagen: %s: %s", type(e).__name__, e)
