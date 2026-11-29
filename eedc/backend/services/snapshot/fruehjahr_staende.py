"""«Ein Sensor je Feld», Teil 2t (Punkt 5) — **die gespeicherten Stände der Frühjahrsnacht neu aus Home Assistant lesen.**

**Anlass (Nachmessung 5, Q6; gemessen Teil 2t):** bis Abschnitt 2q las ``ha_statistics_service.get_value_at`` den Stand zur
vollen Stunde ``z`` aus der Periode, die um die Wanduhr ``z − 1 h`` beginnt. In der Frühjahrsnacht gibt es die Wanduhr 02:00
nicht; für ``z`` = 03:00 lag der Beginn dann bei 03:00, und der gespeicherte Stand «03:00» trägt den Stand von 04:00
(Nachbau ``basis:netzbezug`` 29.03.2026: 3 054,061 = Stand 04:00, richtig 3 053,531). Seit 2q liest ``_periode_vor`` auf der
Unix-Zeit — neue Stände stimmen, die gespeicherten bleiben, wie sie sind. Die Herbstnacht bleibt nach H56 A.

**Der Weg (vorhanden):** der Schreiber der Stunde ``snapshot/writer.snapshot_anlage`` mit ``nur_schluessel`` — derselbe Weg wie
``zuordnung_wechsel.korrektur.fuelle_staende``. Er überschreibt einen Stand nur, wo heute die zugeordnete Entität gilt und Home
Assistant für sie einen Wert führt (``get_value_at`` ≠ ``None``); vor einem verzeichneten Wechsel (behaltene Werte, vor T1) füllt
er nur fehlende Zeilen und lässt vorhandene stehen; MQTT-Felder schreibt er nur, wo keine Zeile steht. Ein gespeicherter Stand,
den Home Assistant nicht (mehr) führt, bleibt stehen (kein Löschen).

**Bauform wie der Einzug beim Update** (``zuordnung_wechsel/einzug_update.py``): eine Start-Migration (``core/database.py``,
``_apply_once``, Name ``NAME``) legt **ohne Home Assistant** je Anlage mit solchen Ständen einen Lauf (``korrektur_lauf``, Art
``ART``, ohne Feld und ohne Tage) an; gelesen wird erst, wenn Home Assistant erreichbar ist (Stundenlauf
``korrektur_lauf.offene_anstossen``, nach dem Start ``fortsetzen_nach_dem_start``). Nicht erreichbar ⇒ der Lauf bleibt offen.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

NAME = "ein_sensor_je_feld_fruehjahr_staende"
#: Art des Laufs und seines Nachlaufs (``korrektur_lauf``, Zustand ``fuellen``).
ART = "fruehjahr_staende"


def _unix(z: datetime) -> float:
    from backend.services.ha_statistics_service import _unix as u

    return u(z)


def nachtzeitpunkte(von: date, bis: date) -> list[datetime]:
    """Die vollen Stunden der Tage ``von`` … ``bis`` (Prozesszone), deren Stand der Leser bis 2q aus der falschen Periode las:
    an einem Tag mit 23 Stunden (Frühjahr) jede Stunde ``z`` mit ``unix(z) − 3600 ≠ unix(z − 1 h)`` (Wanduhr)."""
    out: list[datetime] = []
    d = von
    while d <= bis:
        null = datetime.combine(d, datetime.min.time())
        if _unix(null + timedelta(days=1)) - _unix(null) == 23 * 3600:
            out += [z for z in (null + timedelta(hours=h) for h in range(24))
                    if _unix(z) - 3600 != _unix(z - timedelta(hours=1))]
        d += timedelta(days=1)
    return out


async def punkte_der_anlage(db: AsyncSession, anlage_id: int) -> list[list]:
    """``[[zeitpunkt iso, [schluessel …]], …]`` — die gespeicherten Stände der Anlage an den Nachtzeitpunkten."""
    from sqlalchemy import func

    from backend.models.sensor_snapshot import SensorSnapshot

    lo, hi = (await db.execute(select(func.min(SensorSnapshot.zeitpunkt), func.max(SensorSnapshot.zeitpunkt)).where(
        SensorSnapshot.anlage_id == anlage_id))).one()
    if lo is None:
        return []
    out = []
    for z in nachtzeitpunkte(lo.date(), hi.date()):
        keys = sorted((await db.execute(select(SensorSnapshot.sensor_key).where(and_(
            SensorSnapshot.anlage_id == anlage_id, SensorSnapshot.zeitpunkt >= z - timedelta(minutes=5),
            SensorSnapshot.zeitpunkt <= z + timedelta(minutes=5))).distinct())).scalars().all())
        if keys:
            out.append([z.isoformat(), keys])
    return out


def _uhr(iso: str) -> str:
    """Abschnitt 4a (H47): ein gespeicherter Zeitpunkt (``JJJJ-MM-TT HH:MM…``) in Anwender-Form ``TT.MM.JJJJ HH:MM``."""
    from datetime import datetime as _dt

    return _dt.fromisoformat(str(iso)[:16].replace(" ", "T")).strftime("%d.%m.%Y %H:%M")


async def migriere(session: AsyncSession) -> dict[str, Any]:
    """Die Start-Migration: je Anlage mit Ständen an einem Nachtzeitpunkt einen Lauf anlegen (ohne Home Assistant), eine
    Protokoll-Zeile je Anlage. Commit macht ``_apply_once``."""
    import uuid

    from backend.models.anlage import Anlage
    from backend.services.activity_service import log_activity
    from backend.services.zuordnung_wechsel import korrektur_lauf

    laeufe = 0
    for anlage_id in (await session.execute(select(Anlage.id).order_by(Anlage.id))).scalars().all():
        punkte = await punkte_der_anlage(session, anlage_id)
        if not punkte:
            continue
        await korrektur_lauf.anlegen(session, uuid.uuid4().hex[:12], anlage_id, "", [],
                                     fuellen={"art": ART, "punkte": punkte, "erledigt": False}, art=ART)
        laeufe += 1
        await log_activity(kategorie="sensorwechsel", aktion="Stände der Frühjahrsnacht werden neu gelesen",
                           details=f"{len(punkte)} Zeitpunkte ({', '.join(_uhr(p[0]) for p in punkte)}) — eedc liest die "
                                   "gespeicherten Zählerstände dort neu aus Home Assistant, sobald es erreichbar ist",
                           anlage_id=anlage_id, db=session)
    logger.info("Stände der Frühjahrsnacht: %d Läufe angelegt", laeufe)
    return {"laeufe": laeufe}


def ist_nachlauf(f: Any) -> bool:
    return isinstance(f, dict) and f.get("art") == ART


async def nachlauf(sitzungen, anlage_id: int, f: dict, *, ha_svc=None) -> dict[str, int]:
    """Die Stände an den Nachtzeitpunkten neu lesen (``snapshot_anlage`` mit ``nur_schluessel``). Home Assistant nicht
    erreichbar ⇒ ``KorrekturNichtStartbar`` (der Lauf bleibt offen); nicht eingerichtet ⇒ nichts zu lesen, fertig."""
    from backend.models.anlage import Anlage
    from backend.services.kanal import merken
    from backend.services.snapshot.writer import snapshot_anlage
    from backend.services.zuordnung_wechsel.korrektur import ha_dienst

    svc = ha_dienst(ha_svc)
    n = 0
    if svc is not None:
        for zp, keys in f.get("punkte") or []:
            async with sitzungen() as db:
                anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one()
                n += await snapshot_anlage(db, anlage, zeitpunkt=datetime.fromisoformat(zp), nur_schluessel=frozenset(keys),
                                           ha_svc=svc)
    merken.invalidiere(anlage_id)
    return {"staende_neu": n}
