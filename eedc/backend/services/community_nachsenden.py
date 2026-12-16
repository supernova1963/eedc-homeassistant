"""Einmaliges Senden des Community-Datensatzes beim ersten Start nach einem Update.

**Regel (Fachregel C-6, docs/FACHREGELN.md, Gernot 16.12.2026).** Wer das Teilen eingeschaltet hat, wird nicht mehr
gefragt: eedc sendet den ganzen Datensatz bei jedem Monatsabschluss (``monatsabschluss/wizard.py``, eigener Weg) und
einmal beim ersten Start nach jedem Update (dieser Lauf). Einen nächtlichen oder zeitgesteuerten Versand gibt es nicht.
Ohne eingeschaltetes Teilen sendet eedc nichts von selbst; diese Anlagen sehen je Version Hinweis und Knopf «Jetzt
übertragen» (:func:`nachsende_status`), bis sie in dieser Version übertragen haben.

- Der Lauf hängt an der Versionsnummer (``core/config.py::APP_VERSION``). Der Marker in ``Settings`` unter
  ``community_nachsende_lauf`` trägt die Version im Feld ``stand``; ein Marker mit anderem Stand heißt «noch nicht
  gelaufen».
- Er startet nur, wenn ``APP_VERSION`` eine reine Release-Nummer ``X.Y.Z`` ist. Ein Stand mit Zusatz (``-rc1``, ``dev``,
  ``+…``) sendet nicht und setzt keinen Marker — so tragen Lab-Kandidaten ihre Version (``lab-rc.sh`` setzt
  ``<BASE>-rc<N>``). ``main.py`` startet ihn nicht bei ``EEDC_DISABLE_SCHEDULER=true``.
- **Grenze Entwicklungsstand:** ein Entwicklungsstand startet mit der Release-Nummer aus dem Repo; er sendet nur, wenn
  seine Datenbank eine Anlage mit eingeschaltetem Teilen und bestätigter Kennung trägt und der Marker dieser Version
  fehlt. Wer eine Kopie einer geteilten Anlage startet, setzt ``EEDC_DISABLE_SCHEDULER=true``.
- Gesendet wird nur für Anlagen mit ``community_auto_share`` und bestätigter Kennung (``community_hash``; eine nur
  ausstehende Kennung zählt nicht, N-833), über ``services/community_senden.py`` — die Demo-Anlage nie.
- Ein Fehlschlag setzt keinen Marker; der nächste Start versucht es erneut. Ein Start von eedc scheitert daran nie.

Geschichte: der Lauf entstand mit v4.0.22 (#387 Schritt 3), um den PVGIS-Maßstab vor der Umstellung der Rangliste am
01.09.2026 einzusammeln, und hing an einer von Hand gepflegten Zeichenkette ``SCHEMA_STAND``, die drei Läufe auslöste
(#387, F-73, Feldpaar «Ladung je 100 km»). Seit C-6 löst jedes Update ihn aus; alte Zeichenketten im Marker gelten als
anderer Stand.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core import config
from backend.models import Anlage
from backend.models.settings import Settings

logger = logging.getLogger(__name__)

#: Key im Settings-Store.
NACHSENDE_SETTINGS_KEY = "community_nachsende_lauf"

_RELEASE_NUMMER = re.compile(r"\d+\.\d+\.\d+")


def aktueller_stand() -> str:
    """Der Stand, den Lauf und Hinweis tragen: die Versionsnummer dieses eedc (zur Laufzeit gelesen)."""
    return config.APP_VERSION


def ist_release_stand(version: str) -> bool:
    """Eine reine Release-Nummer ``X.Y.Z`` — ohne Zusatz wie ``-rc1``, ``dev`` oder ``+…``."""
    return bool(_RELEASE_NUMMER.fullmatch(version or ""))


async def _marker(db: AsyncSession) -> Optional[dict]:
    result = await db.execute(
        select(Settings).where(Settings.key == NACHSENDE_SETTINGS_KEY)
    )
    eintrag = result.scalar_one_or_none()
    return eintrag.value if eintrag and isinstance(eintrag.value, dict) else None


async def ist_erledigt(db: AsyncSession) -> bool:
    """Lief der automatische Lauf für diese Version schon?

    ⚠ Prüft ``lauf_erledigt``, **nicht** nur den Stand: seit
    :func:`merke_gesendet` denselben Eintrag auch beim manuellen Teilen
    fortschreibt, würde ein einziger Knopfdruck sonst den automatischen Lauf
    für alle übrigen Anlagen abschalten.
    """
    marker = await _marker(db)
    return bool(
        marker
        and marker.get("stand") == aktueller_stand()
        and marker.get("lauf_erledigt")
    )


async def _erledigte_anlagen(db: AsyncSession) -> set[int]:
    """Anlagen, die in dieser Version bereits gesendet haben.

    Nötig, weil der Hinweis für Anlagen **ohne** Auto-Share sonst stehen bliebe,
    nachdem ihr Besitzer den Knopf gedrückt hat: der globale Marker sagt nur,
    dass der *automatische* Lauf durch ist, nicht wer manuell geteilt hat.
    """
    marker = await _marker(db)
    if not marker or marker.get("stand") != aktueller_stand():
        return set()
    return {int(x) for x in marker.get("anlagen", []) if isinstance(x, (int, str))}


async def merke_gesendet(db: AsyncSession, anlage_id: int) -> None:
    """Hält fest, dass diese Anlage in dieser Version gesendet hat.

    Wird sowohl vom automatischen Lauf als auch vom Teilen-Knopf aufgerufen —
    beide erzeugen denselben Voll-Submit, also zählt beides gleich.
    """
    stand = aktueller_stand()
    result = await db.execute(
        select(Settings).where(Settings.key == NACHSENDE_SETTINGS_KEY)
    )
    vorhanden = result.scalar_one_or_none()
    alt = vorhanden.value if vorhanden and isinstance(vorhanden.value, dict) else {}
    anlagen = set(alt.get("anlagen", [])) if alt.get("stand") == stand else set()
    anlagen.add(anlage_id)
    wert = {
        "stand": stand,
        "anlagen": sorted(anlagen),
        "lauf_erledigt": bool(alt.get("lauf_erledigt")) if alt.get("stand") == stand else False,
    }
    if vorhanden:
        vorhanden.value = wert
    else:
        db.add(Settings(key=NACHSENDE_SETTINGS_KEY, value=wert))
    await db.commit()


async def nachsende_status(db: AsyncSession) -> dict:
    """Was die Oberfläche wissen muss, um Hinweis und Knopf zu zeigen.

    Returns:
        ``{"erledigt": bool, "offen": [{"anlage_id", "anlagenname"}]}`` —
        ``offen`` sind Anlagen, die geteilt haben, aber **nicht** automatisch
        senden und in dieser Version noch nicht übertragen haben. Genau ihnen
        gehört der Hinweis.
    """
    erledigt = await ist_erledigt(db)
    schon_gesendet = await _erledigte_anlagen(db)
    result = await db.execute(
        select(Anlage).where(
            Anlage.community_hash.isnot(None),
            Anlage.community_auto_share.is_(False),
        )
    )
    from backend.services.community_senden import ist_demo_anlage

    # N-833: die Demo-Anlage wird nie gesendet — der Hinweis «einmal übertragen»
    # liefe bei ihr ins Leere.
    offen = [
        {"anlage_id": a.id, "anlagenname": a.anlagenname}
        for a in result.scalars().all()
        if a.id not in schon_gesendet and not await ist_demo_anlage(db, a.id)
    ]
    return {"erledigt": erledigt, "offen": offen}


async def fuehre_nachsende_lauf_aus(db: AsyncSession) -> dict:
    """Sendet den Datensatz aller Auto-Share-Anlagen einmal je Version.

    Returns:
        ``{"gesendet": int, "fehlgeschlagen": int, "uebersprungen": bool}``.
        ``uebersprungen`` heißt: für diese Version lief es schon, oder die
        Version ist keine reine Release-Nummer (dann ohne Marker).
    """
    stand = aktueller_stand()
    if not ist_release_stand(stand):
        logger.info("Community-Nachsendung: Stand %s ist keine Release-Nummer — kein Lauf", stand)
        return {"gesendet": 0, "fehlgeschlagen": 0, "uebersprungen": True}
    if await ist_erledigt(db):
        return {"gesendet": 0, "fehlgeschlagen": 0, "uebersprungen": True}

    from backend.services.community_senden import sende_datensatz
    from backend.services.community_service import prepare_community_data

    result = await db.execute(
        select(Anlage).where(
            Anlage.community_hash.isnot(None),
            Anlage.community_auto_share.is_(True),
        )
    )
    anlagen = list(result.scalars().all())

    gesendet = 0
    fehlgeschlagen = 0
    for anlage in anlagen:
        try:
            daten = await prepare_community_data(db, anlage.id)
            if not daten or not daten.get("monatswerte"):
                continue
            # N-833: mit Kennung; die Kennung der Antwort wird übernommen. `None` =
            # Demo-Anlage, nie gesendet — kein Fehlschlag, der den Marker aufhielte.
            antwort = await sende_datensatz(db, anlage.id, daten, timeout=20.0)
            if antwort is None:
                continue
            if antwort.status_code == 200:
                gesendet += 1
                await merke_gesendet(db, anlage.id)
                try:
                    hinweise = antwort.json().get("hinweise") or []
                except ValueError:
                    hinweise = []
                if hinweise:
                    # N-523: übersprungene Monate im Klartext ins Log — die
                    # Nachsendung hat keine Oberfläche, der Log ist ihr Kanal.
                    logger.warning(
                        "Community-Nachsendung für Anlage %s mit Hinweisen: %s",
                        anlage.id, "; ".join(str(h) for h in hinweise),
                    )
                logger.info(
                    "Community-Nachsendung für Anlage %s erfolgreich", anlage.id
                )
            else:
                fehlgeschlagen += 1
                logger.warning(
                    "Community-Nachsendung HTTP %s: %s",
                    antwort.status_code, antwort.text[:200],
                )
        except Exception as e:  # noqa: BLE001 — ein Start darf daran nicht scheitern
            fehlgeschlagen += 1
            logger.warning(
                "Community-Nachsendung für Anlage %s fehlgeschlagen: %s: %s",
                anlage.id, type(e).__name__, e,
            )

    # Der Marker wird nur gesetzt, wenn nichts fehlgeschlagen ist — sonst
    # versucht es der nächste Start erneut. Ein Bestand ohne Auto-Share-Anlagen
    # gilt als erledigt (es gibt nichts zu senden).
    if fehlgeschlagen == 0:
        eintrag = await db.execute(
            select(Settings).where(Settings.key == NACHSENDE_SETTINGS_KEY)
        )
        vorhanden = eintrag.scalar_one_or_none()
        alt = vorhanden.value if vorhanden and isinstance(vorhanden.value, dict) else {}
        anlagen = sorted(set(alt.get("anlagen", []))) if alt.get("stand") == stand else []
        wert = {"stand": stand, "anlagen": anlagen, "lauf_erledigt": True}
        if vorhanden:
            vorhanden.value = wert
        else:
            db.add(Settings(key=NACHSENDE_SETTINGS_KEY, value=wert))
        await db.commit()

    return {
        "gesendet": gesendet,
        "fehlgeschlagen": fehlgeschlagen,
        "uebersprungen": False,
    }
