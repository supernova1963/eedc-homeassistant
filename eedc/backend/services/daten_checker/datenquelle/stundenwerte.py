"""Daten-Checker — **die bei eedc gespeicherten Stundenwerte eines Felds gegen die Statistik in Home Assistant** («Ein Sensor
je Feld», Abschnitt 4b, C1; Konzept `konzept-knoepfe-und-quellen-geschichte-2026-11-24.md` §3 B2 mit W4).

An einem Tag, an dem ein Wert aus den gespeicherten Stundenwerten kommt (die Weiche des Schreibers,
``energie_profil/mengen_weiche_bereich``), zeigt eedc genau diese Stunden. Die Frage, die der Knopf beantwortet, ist dort
nicht «Tageswert = Home Assistant?», sondern **«gespeichert = Home Assistant?»** — je Feld mit derselben lesenden Prüfung, die
der nächtliche Abgleich fährt (``kanal/konsistenz.pruefe_abschnitt_lesend``: Zeilenzahl, Vorsumme, letzte Zeile, Halbierung
bis zur ersten abweichenden Stunde). Die Prüfung über den Tageswert (``quellen.py``) vergleicht diese Schlüssel nicht mehr.

* **Abweichung, die der Abgleich übernimmt** ⇒ ``stundenwerte_weichen_von_ha_ab`` mit dem Knopf «Aus Home Assistant neu
  übernehmen» (derselbe Abgleich schreibend, danach der Tag der ersten Abweichung neu aufgebaut).
* **Was der Abgleich nicht übernimmt** (Schutz, ``konsistenz``/``nachfuellen.neu_spiegeln``: er wirft keine Historie weg) ⇒
  Auskunft ``stundenwerte_ha_fuehrt_teil_nicht`` ohne Knopf: Home Assistant kennt den Sensor nicht mehr · der Sensor führt
  keine Summe · Home Assistant hat keine Zeilen (im ganzen Abschnitt oder in einem Block von 31 Tagen ab der Abweichung) ·
  Home Assistant hält den Anfang nicht mehr (die älteren Stunden bleiben; eine Abweichung danach übernimmt der Knopf) ·
  Home Assistant hat unterwegs nicht geantwortet.

Ausgenommen (M2, M3): behaltene Werte aus der Zeit vor dem zugeordneten Sensor sind keine gespeicherten Stunden aus Home
Assistant (die Quellen vor T1 zählen nicht als Abschnitt, ``nachfuellen.abschnitte``) · ein Feld, dessen Übernahme noch läuft
(Lauf «einzug») · eine Abweichung, deren erste Stunde auf einem Tag liegt, den eedc wegen behaltener Werte nicht neu bildet.

Schwesterdateien: ``quellen.py`` (Tageswerte gegen einen Neu-Aufbau), ``neu_aufbau.py`` (Tagesliste).
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import (
    CheckErgebnis,
    CheckKategorie,
    CheckSeverity,
    aktion_spiegel_abgleich_tag,
)

logger = logging.getLogger(__name__)

#: Die Auskunft je Schutzfall: ``(Meldung nach dem Feld, Satz)``; ``{s}`` = Sensor, ``{t}`` = Zeit.
_SCHUTZ = {
    "ha_kennt_sensor_nicht": ("Home Assistant kennt {s} nicht mehr",
                              "Home Assistant führt für {s} keine Statistik mehr (Sensor umbenannt oder entfernt?)."),
    "ohne_summe": ("{s} führt in Home Assistant keine Summe",
                   "Die Statistik von {s} hat in Home Assistant keine Summe (Zustandsklasse ohne Zählerstand)."),
    "ha_ohne_zeilen": ("Home Assistant führt für {s} einen Teil der Stunden nicht mehr",
                       "Für einen Teil der Zeit, die eedc gespeichert hat, führt Home Assistant für {s} keine Stunden mehr "
                       "(dort gelöscht?)."),
    "gekuerzt": ("Home Assistant führt {s} erst ab {t} Uhr",
                 "Home Assistant führt die Statistik von {s} erst ab {t} Uhr; eedc hat ältere Stunden gespeichert."),
    "fehler": ("Vergleich mit Home Assistant für {s} nicht möglich",
               "Home Assistant hat während des Vergleichs nicht geantwortet. Der Daten-Checker versucht es beim nächsten "
               "Prüflauf erneut."),
}
_SCHUTZ_FOLGE = (" eedc behält die gespeicherten Stundenwerte — es löscht keine Werte, die die Quelle nicht mehr führt — und "
                 "zeigt sie weiter. Zu tun ist nichts, solange die Werte stimmen.")


def _zeit(ts: int) -> str:
    return datetime.fromtimestamp(int(ts)).strftime("%d.%m.%Y %H:%M")


async def _uebernimmt(db, ha_svc, kanal, ab, erste: int) -> bool:
    """Übernimmt der Abgleich (``nachfuellen.neu_spiegeln``) die Abweichung ab ``erste``? Er liest blockweise
    (``BLOCK_STUNDEN``) und lässt einen Block ohne Zeilen in Home Assistant stehen — trägt eedc dort gespeicherte Stunden,
    bleibt die Abweichung."""
    from sqlalchemy import and_, func, select

    from backend.models.kanal import FAMILIE_SPIEGEL, KanalStatistik
    from backend.services.kanal.nachfuellen import BLOCK_STUNDEN

    def _zahl_eedc(a: int, b: int):
        return select(func.count()).select_from(KanalStatistik).where(and_(
            KanalStatistik.kanal_id == kanal.id, KanalStatistik.familie == FAMILIE_SPIEGEL,
            KanalStatistik.start_ts > a, KanalStatistik.start_ts <= b))

    oben = (await db.execute(select(func.max(KanalStatistik.start_ts)).where(and_(
        KanalStatistik.kanal_id == kanal.id, KanalStatistik.familie == FAMILIE_SPIEGEL)))).scalar_one_or_none()
    if oben is None:
        return True
    ende_ab = int(oben) if ab.bis is None else min(int(oben), int(ab.bis) - 1)
    cursor = max(int(erste), int(ab.von)) - 1
    while cursor < ende_ab:
        ende = min(ende_ab, cursor + BLOCK_STUNDEN * 3600)
        kz = await asyncio.to_thread(ha_svc.get_stundenzeilen_kennzahlen, ab.eid, cursor, ende)
        if not (kz or {}).get("anzahl") and (await db.execute(_zahl_eedc(cursor, ende))).scalar_one():
            return False
        cursor = ende
    return True


class StundenwerteChecks:
    """Prüfung: gespeicherte Stundenwerte je Feld gegen die Statistik in Home Assistant."""

    async def _check_stundenwerte_gegen_ha(self, anlage: Anlage) -> list[CheckErgebnis]:
        from sqlalchemy import and_, select

        from backend.models.kanal import ART_STAND, ART_SUM, Kanal, KanalQuelle
        from backend.services.ha_statistics_service import get_ha_statistics_service
        from backend.services.kanal.nachfuellen import abschnitte

        ha_svc = get_ha_statistics_service()
        if not ha_svc.is_available or not isinstance(getattr(self.db, "info", None), dict):
            return []
        kanaele = list((await self.db.execute(select(Kanal).where(and_(
            Kanal.anlage_id == anlage.id, Kanal.art.in_([ART_SUM, ART_STAND]))).order_by(Kanal.key))).scalars().all())
        if not kanaele:
            return []
        from backend.services.daten_checker.datenquelle.ha_vergleich import _einzug_offen

        offen = await _einzug_offen(self.db, anlage.id)
        ergebnisse: list[CheckErgebnis] = []
        for kanal in kanaele:
            if kanal.key in offen:
                continue
            quellen = list((await self.db.execute(select(KanalQuelle).where(KanalQuelle.kanal_id == kanal.id))).scalars())
            for ab in abschnitte(quellen):
                e = await self._stundenwerte_abschnitt(anlage, kanal, ab, ha_svc)
                ergebnisse.extend(e)
                if any(x.code == "stundenwerte_weichen_von_ha_ab" for x in e):
                    break      # je Feld die erste Abweichung — der Knopf holt alles danach
        return ergebnisse

    async def _stundenwerte_abschnitt(self, anlage, kanal, ab, ha_svc) -> list[CheckErgebnis]:
        """Die Zeilen eines Abschnitts: Auskunft je Schutzfall, Befund mit Knopf bei übernehmbarer Abweichung."""
        from backend.services.kanal.konsistenz import pruefe_abschnitt_lesend
        from backend.services.snapshot.eingefroren import feld_namen

        @asynccontextmanager
        async def _sitzung():
            yield self.db

        feld = await feld_namen(self.db, anlage.id, [kanal.key])
        try:
            bef = await pruefe_abschnitt_lesend(_sitzung, kanal, ab, ha_svc)
        except Exception as e:  # noqa: BLE001 — Lesefehler: Auskunft, kein Knopf
            logger.debug("Stundenwerte-Check %s (Anlage %s): %s: %s", kanal.key, anlage.id, type(e).__name__, e)
            return [self._stundenwerte_auskunft(anlage, kanal, feld, ab.eid, "fehler")]
        if bef is None:
            return []
        if bef.grund:
            return [self._stundenwerte_auskunft(anlage, kanal, feld, ab.eid, bef.grund)]
        out: list[CheckErgebnis] = []
        if bef.gekuerzt:
            out.append(self._stundenwerte_auskunft(anlage, kanal, feld, ab.eid, "gekuerzt", bef.gekuerzt["ha_erste_ts"]))
        if bef.fehler is not None:
            return out + [self._stundenwerte_auskunft(anlage, kanal, feld, ab.eid, "fehler")]
        if bef.erste_abweichung is None:
            return out
        tag = datetime.fromtimestamp(int(bef.erste_abweichung)).date()
        from backend.services.daten_checker.datenquelle.neu_aufbau import gehaltene_tage

        if tag in await gehaltene_tage(self.db, anlage, [tag]):
            return out      # der Tag bleibt wegen behaltener Werte — kein Befund, kein Knopf über ihn (M2, M3)
        if not await _uebernimmt(self.db, ha_svc, kanal, ab, bef.erste_abweichung):
            return out + [self._stundenwerte_auskunft(anlage, kanal, feld, ab.eid, "ha_ohne_zeilen")]
        return out + [self._stundenwerte_befund(anlage, kanal, feld, ab.eid, int(bef.erste_abweichung))]

    @staticmethod
    def _stundenwerte_befund(anlage, kanal, feld: str, eid: str, erste: int) -> CheckErgebnis:
        tag = datetime.fromtimestamp(erste).date()
        return CheckErgebnis(
            kategorie=CheckKategorie.DATENQUELLE_DRIFT.value, schwere=CheckSeverity.INFO.value,
            meldung=f"{feld}: gespeicherte Stundenwerte weichen ab {_zeit(erste)} Uhr von Home Assistant ab",
            details=(
                f"Für dieses Feld zeigt eedc die Stundenwerte, die es aus der Statistik von {eid} in Home Assistant "
                f"gespeichert hat. Ab {_zeit(erste)} Uhr stimmen sie nicht mehr mit dem überein, was Home Assistant heute "
                "führt — zum Beispiel, weil dort eine Summe angepasst wurde oder Stunden nachgereicht wurden. „Aus Home "
                f"Assistant neu übernehmen“ holt die Statistik ab dieser Stunde neu und baut den {tag:%d.%m.%Y} neu auf; "
                "Tag, Monat und Jahr zeigen danach, was Home Assistant zeigt. Ohne Knopf gleicht eedc das in der Nacht von "
                "selbst ab."
            ),
            action=aktion_spiegel_abgleich_tag(anlage.id, tag),
            code="stundenwerte_weichen_von_ha_ab",
            werte={"feld": kanal.key, "sensor": eid, "ab": datetime.fromtimestamp(erste).isoformat(timespec="minutes")},
        )

    @staticmethod
    def _stundenwerte_auskunft(anlage, kanal, feld: str, eid: str, fall: str, ts: Optional[int] = None) -> CheckErgebnis:
        kurz, satz = _SCHUTZ[fall]
        t = _zeit(ts) if ts is not None else ""
        return CheckErgebnis(
            kategorie=CheckKategorie.DATENQUELLE_DRIFT.value, schwere=CheckSeverity.INFO.value,
            meldung=f"{feld}: " + kurz.format(s=eid, t=t),
            details=satz.format(s=eid, t=t) + ("" if fall == "fehler" else _SCHUTZ_FOLGE),
            code="stundenwerte_ha_fuehrt_teil_nicht",
            werte={"feld": kanal.key, "sensor": eid, "fall": fall},
        )


__all__ = ["StundenwerteChecks"]
