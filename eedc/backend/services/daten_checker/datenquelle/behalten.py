"""Daten-Checker — Felder mit **behaltenen Werten** («Ein Sensor je Feld», L6; Bau-Auftrag Abschnitt 4a, 27.11.2026).

Wechselt ein Feld auf einen Sensor in Home Assistant und bleiben die Werte von davor (Dialog «Bisherige Werte bleiben» bzw. der
Einzug beim Update), gilt ab dem Beginn der Statistik des zugeordneten Sensors (T1) dieser Sensor; die Werte davor behält eedc
(Zeile «Quelle gewechselt» der Art ``eingefroren``). Vier Zeilen sagen, was daraus folgt — je Feld eine, ohne Kennungen:

* ``quelle_gewechselt`` (Auskunft, dauerhaft): bis T1 die frühere Quelle, ab T1 der Sensor; der Übergang ist gewollt. Führt
  Home Assistant für den Sensor inzwischen ältere Statistik als T1, sagt die Zeile es (Konzept §6 Nr. 6: die Zeit davor bleibt,
  bis die behaltenen Werte gelöscht werden). Lösungsweg «behaltene Werte löschen» (L8).
* ``quelle_gewechselt_doppelt`` (Warnung, Sprung in die Reparatur-Werkbank): der frühere Sensor des Felds ist heute einem
  zweiten Feld der Anlage zugeordnet, und eedc übernimmt dort seine Werte schon vor T1 — dieselbe Menge zählt in beiden
  Feldern (L6 «Warn-Form»). Lösungsweg: die behaltenen Werte des ersten Felds löschen, oder in Home Assistant ein
  Template-Helfer für das zweite Feld.
* ``tage_mit_behaltenen_werten`` (Auskunft): Tage, die der Tagesweg wegen der behaltenen Werte eines Felds nicht neu bildet
  (Rückhalt H19, Sperre H20; Vermerk ``snapshot/gehaltene_tage.py``, gegen den heutigen Stand geprüft) — Feld, Tage (höchstens
  31 genannt), Grund, Lösungsweg.
* ``feld_wartet_auf_statistik`` (Warnung, Sprung): der Lauf, der die Werte des zugeordneten Sensors übernimmt, wartet, weil
  Home Assistant für ihn keine Langzeitstatistik führt — solange bildet eedc die Tage der Anlage nicht neu. Lösungsweg an der
  Quelle (Sensor in Home Assistant richten, anderen Sensor zuordnen oder «Keine»).

**Nachtrag N6 (P1, Abnahme Produktiv-Kopie F2):** übernimmt eedc die Werte des zugeordneten Sensors für ein Feld, für das es vor
dessen Statistikbeginn keine Werte hat (keine Zeile, ``zuordnung_wechsel/uebernahme.py``), nennt ``quelle_gewechselt`` das Feld
ebenso — seit wann der Sensor gilt, wie viele Tage neu gebildet wurden, und dass es keine behaltenen Werte gibt.

Ein Feld auf «Keine» mit behaltenen Werten bekommt keine dieser Zeilen (L6 nennt den Übergang auf einen Sensor; «Keine» sagt
der Dialog). Schwesterdateien: ``geloescht.py`` (Auskunft nach «löschen»), ``keine_bestand.py``.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select

from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from backend.services.daten_checker.ziele import ziel_datenquelle_schluessel, ziel_werkbank

#: Höchstens so viele Tage nennt die Zeile «Tage mit behaltenen Werten» (Bau-Auftrag Abschnitt 4: 31 je Zeile).
TAGE_MAX = 31

SATZ_QUELLE_MELDUNG = "{name}: Quelle gewechselt am {t1} Uhr"
SATZ_QUELLE = ("Die Werte dieses Felds bis {t1} Uhr stammen aus {frueher}, ab {t1} Uhr aus dem Sensor {eid} in Home Assistant. "
               "Der Übergang ist gewollt: eedc hat die Werte von davor behalten und vergleicht sie nicht mit Home Assistant.")
SATZ_AELTER = ("Home Assistant führt für {eid} inzwischen Statistik seit {seit} Uhr. Die Zeit davor zeigt eedc weiter mit den "
               "behaltenen Werten; die ältere Statistik übernimmt eedc erst, wenn die behaltenen Werte gelöscht werden.")
SATZ_UEBERNAHME_MELDUNG = "{name}: Quelle gewechselt, der Sensor gilt seit {t1} Uhr"
SATZ_UEBERNAHME = ("Am {am} hat eedc für dieses Feld die Werte des Sensors {eid} aus Home Assistant übernommen: sie gelten ab "
                   "{t1} Uhr, dem Beginn seiner Statistik; {tage} hat eedc mit ihnen neu gebildet. Aus der Zeit davor hatte "
                   "eedc für dieses Feld keine Werte — es gibt keine behaltenen Werte, und nichts ist zu tun. Weicht ein "
                   "gespeicherter Monatswert danach ab, nennt ihn der Daten-Checker eigens.")
SATZ_DOPPELT_MELDUNG = "{name}: dieselben Werte zählen auch in {anderes}"
SATZ_DOPPELT = ("Die behaltenen Werte dieses Felds bis {t1} Uhr stammen vom Sensor {eid}. Derselbe Sensor ist heute {anderes} "
                "zugeordnet, und eedc übernimmt dort seine Werte seit {seit} Uhr — von {seit} bis {t1} Uhr zählt dieselbe "
                "Menge damit in beiden Feldern.")
SATZ_TAGE_MELDUNG_1 = "{name}: der {tag} wird nicht neu gebildet"
SATZ_TAGE_MELDUNG = "{name}: {n} Tage werden nicht neu gebildet"
SATZ_TAGE = ("An diesen Tagen trägt das Feld behaltene Werte aus der Zeit vor dem zugeordneten Sensor, und eedc bildet den Tag "
             "deshalb nicht neu: {tage}.")
SATZ_TAGE_WEITERE = " und {n} weitere bis zum {letzter}"
SATZ_GRUND_OHNE_STUNDEN = "Für die Zeit vor dem Wechsel hat eedc dort nur den Tageswert des Felds, keine Stundenwerte."
SATZ_GRUND_ANDERER_WERT = ("Aus den gespeicherten Stundenwerten ergäbe sich dort ein anderer Tageswert als der behaltene; "
                           "behaltene Werte bleiben, wie sie sind.")
SATZ_TAGE_FOLGE = ("An diesen Tagen zeigen auch die übrigen Felder, was gespeichert ist — ein Feld, das inzwischen einen anderen "
                   "Sensor hat, dort also noch die Werte des früheren. Die Summe eines Monats kann deshalb vom Vorschlag aus "
                   "Home Assistant abweichen.")
SATZ_WARTET_MELDUNG = "{name}: eedc wartet auf die Statistik von {eid}"
SATZ_WARTET = ("Home Assistant führt für {eid} keine Langzeitstatistik. Solange übernimmt eedc für dieses Feld keine Werte, und "
               "die Tage dieser Anlage werden noch nicht mit den neuen Sensoren neu gebildet — sie zeigen bis dahin, was "
               "gespeichert ist.")


@dataclass(frozen=True)
class Behalten:
    """Ein Feld mit behaltenen Werten: T1, der zugeordnete Sensor und die Quelle davor (``vorher.frueher`` der Zeile)."""

    sensor_key: str
    t1: datetime
    eid: str
    frueher: Optional[dict]


def _uhr(t: datetime) -> str:
    return t.strftime("%d.%m.%Y %H:%M")


def frueher_text(frueher: Optional[dict]) -> str:
    """Die Quelle vor T1 in Anwender-Sprache (ohne Kennung außer dem Namen eines Sensors)."""
    f = frueher or {}
    if f.get("art") == "ha" and f.get("entity_id"):
        return f"dem Sensor {f['entity_id']}"
    if str(f.get("kennung") or "").startswith("sensor_snapshots:"):
        return "eedcs eigener Mitschrift der Zählerstände"
    if f.get("art") == "mqtt":
        return "einer MQTT-Quelle"
    return "einer früheren Quelle"


def felder_mit_behaltenen_werten(zeilen: dict) -> list[Behalten]:
    """Je Feld die jüngste gültige Zeile der Art ``eingefroren`` mit einem Sensor in Home Assistant danach."""
    from backend.services.snapshot.eingefroren import _ist_eingefroren

    out = []
    for key, liste in sorted(zeilen.items()):
        gueltig = [w for w in liste if w.aufgehoben_durch is None and _ist_eingefroren(w.vorher)]
        if not gueltig:
            continue
        z = max(gueltig, key=lambda w: (w.ab_ts, w.id or 0))
        if (z.nachher or {}).get("art") != "ha" or not (z.nachher or {}).get("entity_id"):
            continue
        out.append(Behalten(key, z.ab_ts - timedelta(hours=1), z.nachher["entity_id"], (z.vorher or {}).get("frueher")))
    return out


def tage_text(tage: list[date]) -> str:
    """Die Tage als Liste (``TT.MM.``, höchstens ``TAGE_MAX``; der Rest als Zahl mit dem letzten Tag)."""
    genannt = ", ".join(d.strftime("%d.%m.%Y") for d in tage[:TAGE_MAX])
    if len(tage) > TAGE_MAX:
        genannt += SATZ_TAGE_WEITERE.format(n=len(tage) - TAGE_MAX, letzter=tage[-1].strftime("%d.%m.%Y"))
    return genannt


class BehalteneWerteChecks:
    """Die vier Zeilen zu Feldern mit behaltenen Werten (Kopf des Moduls)."""

    async def _check_behaltene_werte(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.models.investition import Investition
        from backend.services.daten_checker.datenquelle.geloescht import feld_name
        from backend.services.snapshot.eingefroren import schluessel_mit_zeile

        from backend.services.zuordnung_wechsel.uebernahme import uebernahmen

        zeilen = await schluessel_mit_zeile(self.db, anlage.id)
        wartend = await self._wartende_felder(anlage.id)
        ohne_davor = {k: u for k, u in (await uebernahmen(self.db, anlage.id)).items() if k not in zeilen}
        if not zeilen and not wartend and not ohne_davor:
            return []
        invs = {str(i.id): i for i in (await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()}
        felder = felder_mit_behaltenen_werten(zeilen)
        out = [await self._quelle_gewechselt(feld_name(invs, b.sensor_key), b) for b in felder]
        out += await self._doppelt(anlage, felder, invs)
        out += await self._gehaltene_tage(anlage, zeilen, invs)
        out += [await self._uebernommen(anlage, feld_name(invs, k), u) for k, u in sorted(ohne_davor.items())]
        out += [CheckErgebnis(
            kategorie=CheckKategorie.BEHALTENE_WERTE.value, schwere=CheckSeverity.WARNING,
            meldung=SATZ_WARTET_MELDUNG.format(name=feld_name(invs, key), eid=eid), details=SATZ_WARTET.format(eid=eid),
            investition_id=_inv(key), code="feld_wartet_auf_statistik", ziel=ziel_datenquelle_schluessel(key),
            werte={"schluessel": key, "sensor": eid}) for key, eid in wartend]
        return out

    async def _quelle_gewechselt(self, name: str, b: Optional[Behalten], u=None) -> CheckErgebnis:
        """Die Zeile «Quelle gewechselt» — mit behaltenen Werten (``b``, Zeile des Einzugs) oder, Nachtrag N6 (P1), für eine Übernahme
        ohne Werte davor (``u``, ``zuordnung_wechsel/uebernahme.Uebernahme`` mit dem Sensor): dieselbe Zeile, ein eigener Satz."""
        if u is not None:
            tage = "1 Tag" if u.tage == 1 else f"{u.tage} Tage"
            key, t1, eid, frueher, seit = u.sensor_key, u.t1, u.eid, None, None
            meldung = SATZ_UEBERNAHME_MELDUNG.format(name=name, t1=_uhr(t1))
            teile = [SATZ_UEBERNAHME.format(am=u.eingetragen.strftime("%d.%m.%Y"), eid=eid, t1=_uhr(t1), tage=tage)]
        else:
            key, t1, eid, frueher = b.sensor_key, b.t1, b.eid, b.frueher
            meldung = SATZ_QUELLE_MELDUNG.format(name=name, t1=_uhr(t1))
            teile = [SATZ_QUELLE.format(t1=_uhr(t1), frueher=frueher_text(frueher), eid=eid)]
            seit = await _ha_seit(eid, t1)
            if seit is not None and seit < t1:
                teile.append(SATZ_AELTER.format(eid=eid, seit=_uhr(seit)))
        return CheckErgebnis(
            kategorie=CheckKategorie.BEHALTENE_WERTE.value, schwere=CheckSeverity.INFO,
            meldung=meldung, details=" ".join(teile), investition_id=_inv(key), code="quelle_gewechselt",
            werte={"schluessel": key, "t1": t1.isoformat(timespec="minutes"), "sensor": eid, "frueher": frueher,
                   "ha_seit": None if seit is None else seit.isoformat(timespec="minutes"),
                   **({"ohne_werte_davor": True, "tage_neu": u.tage} if u is not None else {})})

    async def _uebernommen(self, anlage: Anlage, name: str, u) -> CheckErgebnis:
        """N6 (P1): der Sensor aus der Spur, sonst (Spur aus einem Lauf eines älteren Stands) der heute zugeordnete."""
        from dataclasses import replace

        from backend.services.zuordnung_wechsel.quelle import ART_HA, lade_wirksame_quellen

        if not u.eid:
            q = (await lade_wirksame_quellen(self.db, anlage)).get(u.sensor_key) or {}
            u = replace(u, eid=q.get("entity_id") if q.get("art") == ART_HA and q.get("entity_id") else "—")
        return await self._quelle_gewechselt(name, None, u)

    async def _doppelt(self, anlage: Anlage, felder: list[Behalten], invs: dict) -> list[CheckErgebnis]:
        """L6 «Warn-Form»: der frühere Sensor eines Felds ist einem zweiten Feld zugeordnet, das seine Werte vor T1 trägt."""
        from backend.models.kanal import FAMILIE_SPIEGEL, Kanal, KanalQuelle
        from backend.services.daten_checker.datenquelle.geloescht import feld_name
        from backend.services.zuordnung_wechsel.quelle import ART_HA, lade_wirksame_quellen

        kandidaten = [b for b in felder if (b.frueher or {}).get("art") == "ha" and (b.frueher or {}).get("entity_id")]
        if not kandidaten:
            return []
        wq = await lade_wirksame_quellen(self.db, anlage)
        out = []
        for b in kandidaten:
            q = b.frueher["entity_id"]
            for key, quelle in sorted(wq.items()):
                if key == b.sensor_key or quelle.get("art") != ART_HA or quelle.get("entity_id") != q:
                    continue
                ab = (await self.db.execute(select(KanalQuelle.gueltig_ab).join(Kanal, Kanal.id == KanalQuelle.kanal_id).where(
                    Kanal.anlage_id == anlage.id, Kanal.key == key, KanalQuelle.familie == FAMILIE_SPIEGEL,
                    KanalQuelle.statistic_id == q).order_by(KanalQuelle.gueltig_ab).limit(1))).scalar()
                if ab is None or datetime.fromtimestamp(int(ab)) >= b.t1:
                    continue
                seit, anderes = datetime.fromtimestamp(int(ab)), f"«{feld_name(invs, key)}»"
                out.append(CheckErgebnis(
                    kategorie=CheckKategorie.BEHALTENE_WERTE.value, schwere=CheckSeverity.WARNING,
                    meldung=SATZ_DOPPELT_MELDUNG.format(name=feld_name(invs, b.sensor_key), anderes=anderes),
                    details=SATZ_DOPPELT.format(t1=_uhr(b.t1), eid=q, anderes=anderes, seit=_uhr(seit)),
                    investition_id=_inv(b.sensor_key), code="quelle_gewechselt_doppelt", ziel=ziel_werkbank(),
                    werte={"schluessel": b.sensor_key, "anderes_feld": key, "sensor": q,
                           "von": seit.isoformat(timespec="minutes"), "bis": b.t1.isoformat(timespec="minutes")}))
        return out

    async def _gehaltene_tage(self, anlage: Anlage, zeilen: dict, invs: dict) -> list[CheckErgebnis]:
        """Die vermerkten gehaltenen Tage, die heute noch gehalten würden — je Feld eine Zeile."""
        from backend.services.daten_checker.datenquelle.geloescht import feld_name
        from backend.services.snapshot import gehaltene_tage

        vermerkt = await gehaltene_tage.lade(self.db, anlage.id)
        out = []
        for key, tage in sorted(vermerkt.items()):
            if key not in zeilen:
                continue                                    # behaltene Werte gelöscht: nichts hält den Tag mehr
            gilt = {d: g for d, (g, wert) in sorted(tage.items()) if await _haelt_noch(self.db, anlage, key, d, g, wert)}
            if not gilt:
                continue
            liste = sorted(gilt)
            name = feld_name(invs, key)
            meldung = (SATZ_TAGE_MELDUNG_1.format(name=name, tag=liste[0].strftime("%d.%m.%Y")) if len(liste) == 1
                       else SATZ_TAGE_MELDUNG.format(name=name, n=len(liste)))
            gruende = set(gilt.values())
            teile = [SATZ_TAGE.format(tage=tage_text(liste))]
            if gehaltene_tage.GRUND_OHNE_STUNDEN in gruende:
                teile.append(SATZ_GRUND_OHNE_STUNDEN)
            if gehaltene_tage.GRUND_ANDERER_WERT in gruende:
                teile.append(SATZ_GRUND_ANDERER_WERT)
            teile.append(SATZ_TAGE_FOLGE)
            out.append(CheckErgebnis(
                kategorie=CheckKategorie.BEHALTENE_WERTE.value, schwere=CheckSeverity.INFO, meldung=meldung,
                details=" ".join(teile), investition_id=_inv(key), code="tage_mit_behaltenen_werten",
                werte={"schluessel": key, "tage": [d.isoformat() for d in liste], "gruende": sorted(gruende)}))
        return out

    async def _wartende_felder(self, anlage_id: int) -> list[tuple[str, str]]:
        """Felder, deren Lauf auf die Langzeitstatistik ihres Sensors wartet: ``[(Kanal-Schlüssel, Sensor)]``."""
        from backend.models.settings import Settings
        from backend.services.zuordnung_wechsel.einzug import SATZ_OHNE_STATISTIK
        from backend.services.zuordnung_wechsel.korrektur_lauf import ART_EINZUG, LAEUFT, PRAEFIX

        kopf, _, fuss = SATZ_OHNE_STATISTIK.partition("{eid}")
        out = []
        for row in (await self.db.execute(select(Settings).where(Settings.key.like(PRAEFIX + "%")))).scalars().all():
            z = row.value if isinstance(row.value, dict) else {}
            if z.get("status") != LAEUFT or z.get("anlage_id") != anlage_id or z.get("art") != ART_EINZUG:
                continue
            for f in z.get("fehler") or ():
                grund = str((f or {}).get("grund") or "")
                if kopf in grund and fuss[:20] in grund:
                    eid = grund.split(kopf, 1)[1].split(fuss[:20], 1)[0].strip()
                    out.append((z.get("sensor_key"), eid))
                    break
        return sorted(out)


async def _ha_seit(eid: str, t1: datetime) -> Optional[datetime]:
    """Ab wann Home Assistant ``eid`` heute führt (erste Stunde vor ``t1``, sonst ``None``; ohne Home Assistant ``None``)."""
    from backend.services.ha_statistics_service import get_ha_statistics_service
    from backend.services.ha_statistik_rand import erste_zeile

    svc = get_ha_statistics_service()
    if not svc.is_available:
        return None
    try:
        erste = await asyncio.to_thread(erste_zeile, svc, eid, t1.timestamp() - 3600)
    except Exception:  # noqa: BLE001 — ohne Antwort keine Angabe
        return None
    return None if erste is None else datetime.fromtimestamp(int(round(erste["start_ts"])))


async def _haelt_noch(db, anlage, key: str, datum: date, grund: str, wert: Optional[float]) -> bool:
    """Würde der Tagesweg den vermerkten Tag heute noch halten? Rückhalt: ``ohne_gespeichertes`` nennt das Feld noch;
    Sperre: der ganze Tag liegt vor T1 und die Tageszeile trägt noch den behaltenen Wert."""
    from backend.services.snapshot import eingefroren as E
    from backend.services.snapshot.gehaltene_tage import GRUND_OHNE_STUNDEN

    if grund == GRUND_OHNE_STUNDEN:
        return key in await E.ohne_gespeichertes(db, anlage.id, datum, anlage)
    liste = (await E.schluessel_mit_zeile(db, anlage.id)).get(key)
    if E.eingefrorene_slots(liste, datum) != frozenset(range(24)) or wert is None:
        return False
    g = await E._gespeichert(db, anlage, anlage.id, datum)
    jetzt = None if g is None else E._wert_des_felds(g[0], g[1], g[2], key)
    return jetzt is not None and round(float(jetzt), 2) == round(float(wert), 2)


def _inv(key: str) -> Optional[int]:
    """Die Investition eines Kanal-Schlüssels ``inv:<id>:<feld>`` (sonst ``None``)."""
    teile = key.split(":")
    return int(teile[1]) if len(teile) == 3 and teile[0] == "inv" and teile[1].isdigit() else None


__all__ = ["BehalteneWerteChecks", "felder_mit_behaltenen_werten",
           "frueher_text", "tage_text"]
