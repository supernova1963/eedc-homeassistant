"""Daten-Checker — der HA-Vergleichswert eines Tages aus der Quelle, aus der der Tageswert entstand (Fix 4.3.3, F1).

**Die eine Stelle**, an der die Daten-Checker-Prüfungen gegen Home Assistant ihren Tageswert lesen
(``lts_aggregator.get_komponenten_tageskwh_lts``): «Abweichung zu Home Assistant» beide Achsen samt Folgetag
(``quellen.py``, ``drift_kalendertag.py``), «Tage ohne Werte trotz zugeordnetem Zähler» (``tage.py``) und
«Batterie-Vorzeichen in der Historie» (``speicher.py``).

Anlass (Produktiv-Anlage 24.11.2026): ein Feld hat seit einem Sensortausch zwei Quellen im HA-Spiegel
(``kanal_quelle``: bis 18.10.2026 der alte Zähler, danach der neue mit eigener, abweichender Geschichte). An einem Tag, den
eedc aus dem Spiegel zeigt (Kanal-Tag der Gruppe), zeigt eedc die Quelle, die damals galt; der Vergleich las Home Assistant
aber mit der **heutigen** Zuordnung — und meldete «weicht ab» bzw. «Tag ohne Werte», die kein Knopf beseitigen kann.

Regel:

* **Kanal-Tag der Gruppe** (``kanal_stunden.kanal_gruppen_der_tage``): je Feld liest jede Stunde die Entität der Quelle,
  die laut ``kanal_quelle`` für diese Stunde galt — über denselben Weg wie ein verzeichneter Wechsel
  (``zuordnung_wechsel.anwenden.entitaet_je_slot``, ``lts_tagestabelle(wechsel=…)``): jede Stunde ist das Delta EINER Entität,
  in ihrer eigenen Einheit gelesen (``get_hourly_slots_for_day`` rechnet je Entität in kWh um). Der Tag des Wechsels zählt
  damit stückweise je Quelle.
* **Bestandstag der Gruppe**: die heutige Zuordnung wie bisher (dort hat der Bestandsweg mit ihr geschrieben).
* Ein Feld mit verzeichnetem Wechsel (``zuordnung_wechsel``) behält dessen Weg — die Spiegel-Quellen ergänzen nur Felder
  ohne verzeichneten Wechsel.
* Führt Home Assistant die damalige Quelle an diesem Tag nicht (Lücke über den ganzen Tag) oder kam sie nicht aus HA (MQTT),
  liest der Tag dieses Feld **nicht** (kein Vergleich, kein Rückfall auf den heutigen Sensor); die übrigen Felder des Tages
  liest ein zweiter Zugriff mit der heutigen Zuordnung.

Ohne Feld mit Quellenwechsel im Spiegel ist jeder Aufruf wörtlich der alte (``get_komponenten_tageskwh_lts`` mit
``wechsel_kwargs``) — eine DB-Abfrage je Prüfung.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

#: Ein Zeitpunkt nach jeder Stunde, die der Checker liest: die jüngste Spiegel-Quelle gilt bis dahin (``quelle_am`` liefert
#: sonst «heute» = die heutige Zuordnung).
_ENDE = datetime(9999, 1, 1)
_SLOTS = range(24)


@dataclass
class HaVergleich:
    """Der HA-Leser einer Prüfung (einmal je Prüfung gebaut, ``lade_ha_vergleich``)."""

    db: object
    anlage: object
    wechsel_kw: dict
    #: ``{Kanal-Schlüssel: [Wechsel, …]}`` aus den Spiegel-Quellen — nur Felder mit mehr als einer Quelle.
    spiegel_wechsel: dict = field(default_factory=dict)
    kanal_gruppen: dict = field(default_factory=dict)
    _geladen: set = field(default_factory=set)

    async def tag(self, investitionen_by_id: dict, datum: date, **kw) -> dict:
        """``get_komponenten_tageskwh_lts`` des Tages mit der Quelle, aus der der Tageswert entstand (Kopf des Moduls)."""
        from backend.services.snapshot import lts_aggregator as lts

        zusatz, betroffen = await self._zusatz(investitionen_by_id, datum) if self.spiegel_wechsel else ({}, set())
        if not zusatz:
            return await lts.get_komponenten_tageskwh_lts(self.anlage, investitionen_by_id, datum, **self.wechsel_kw, **kw)
        wechsel = {**(self.wechsel_kw.get("wechsel") or {}), **zusatz}
        erg = await lts.get_komponenten_tageskwh_lts(self.anlage, investitionen_by_id, datum, wechsel=wechsel, **kw)
        if erg:
            return erg
        rest = await lts.get_komponenten_tageskwh_lts(self.anlage, investitionen_by_id, datum, **self.wechsel_kw, **kw)
        return _ohne(rest, betroffen)

    async def _zusatz(self, investitionen_by_id: dict, datum: date) -> tuple[dict, set]:
        """Die Spiegel-Wechsel der Felder, deren Gruppe an ``datum`` aus dem Spiegel liest und deren Quelle an diesem Tag
        nicht die heutige ist — und die Ziel-Schlüssel dieser Felder."""
        from backend.services.energie_profil.kanal_stunden import gruppen_der_schluessel
        from backend.services.snapshot.lts_aggregator import _lts_eintraege
        from backend.services.zuordnung_wechsel.anwenden import entitaet_je_slot

        gruppen = await self._gruppen(datum)
        if not gruppen:
            return {}, set()
        verzeichnet = self.wechsel_kw.get("wechsel") or {}
        zusatz: dict = {}
        betroffen: set = set()
        for e in _lts_eintraege(self.anlage, investitionen_by_id, datum):
            liste = self.spiegel_wechsel.get(e.sensor_key)
            if not liste or e.sensor_key in verzeichnet or gruppen_der_schluessel([e.target_key])[-1] not in gruppen:
                continue
            if entitaet_je_slot(liste, e.schluessel, datum, _SLOTS) == {}:
                continue                                    # an diesem Tag galt die heutige Quelle
            zusatz[e.sensor_key] = liste
            betroffen.add(e.target_key)
        return zusatz, betroffen

    async def _gruppen(self, datum: date) -> tuple:
        if datum not in self._geladen:
            from backend.services.energie_profil.kanal_stunden import kanal_gruppen_der_tage

            self.kanal_gruppen.update(await kanal_gruppen_der_tage(self.db, self.anlage.id, datum, datum))
            self._geladen.add(datum)
        return self.kanal_gruppen.get(datum, ())

    async def vorladen(self, von: date, bis: date) -> None:
        """Die Kanal-Gruppen eines Bereichs in EINEM Lesezugriff (nur mit Quellenwechsel im Spiegel)."""
        if not self.spiegel_wechsel or von > bis:
            return
        from backend.services.energie_profil.kanal_stunden import kanal_gruppen_der_tage

        self.kanal_gruppen.update(await kanal_gruppen_der_tage(self.db, self.anlage.id, von, bis))
        self._geladen.update(von + timedelta(days=i) for i in range((bis - von).days + 1))


def _ohne(tag: dict, schluessel: set) -> dict:
    """Der Tag ohne die Ziel-Schlüssel, deren damalige Quelle HA an diesem Tag nicht führt (nicht gelesen ≠ 0, #311)."""
    from backend.services.snapshot.lts_aggregator import KomponentenTag

    if not tag:
        return tag
    return KomponentenTag({k: v for k, v in tag.items() if k not in schluessel},
                          erste_stunde={k: v for k, v in getattr(tag, "erste_stunde", {}).items() if k not in schluessel})


def _beschreibung(familie: str, statistic_id: Optional[str], verworfen_ts: Optional[int] = None) -> dict:
    """Die Quelle für ``quelle_am``: eine Spiegel-Quelle mit Sensor ⇒ HA; eine **verworfene** Quelle (Werkbank «Werte eines
    Felds vor einem Zeitpunkt verwerfen» bzw. «… vor dem Sensorbeginn verwerfen», ``verworfen_ts`` gesetzt) ⇒ «keine» — ihre
    Zeit hat eedc bewusst geleert, sie wird nicht mit Home Assistant verglichen; sonst MQTT (nicht aus HA)."""
    from backend.models.kanal import FAMILIE_SPIEGEL
    from backend.services.zuordnung_wechsel.quelle import ART_HA, ART_KEINE, ART_MQTT

    if verworfen_ts is not None:
        return {"art": ART_KEINE}
    if familie == FAMILIE_SPIEGEL and statistic_id:
        return {"art": ART_HA, "entity_id": statistic_id}
    return {"art": ART_MQTT}


def spiegel_wechsel_aus_quellen(quellen: dict[str, list[tuple]]) -> dict:
    """``{Kanal-Schlüssel: [(gueltig_ab, familie, statistic_id[, verworfen_ts]), …]}`` → ``{Kanal-Schlüssel: [Wechsel, …]}`` für
    ``quelle_am`` (ohne Spiegel-Platzhalter ohne Sensor): je Quellgrenze ein Wechsel, dazu einer am Ende (die jüngste Quelle
    gilt bis heute, auch wenn die heutige Zuordnung schon woanders hinzeigt). Eine verworfene Quelle mit Sensor (Werkbank) ist
    «keine Quelle» (``_beschreibung``): ein Tag mit verworfener Zeit vergleicht dieses Feld nicht — auch der Tag des Zeitpunkts
    (benannte Grenze; die übrigen Felder des Tages werden verglichen). Die Quelle mit ``gueltig_ab`` G gilt ab der Stunde, die um G beginnt — der Slot mit
    dem Stand um G (Stunde G − 1 h … G) gehört noch der Vorquelle, daher ``ab_ts`` = G + 1 h."""
    from backend.models.kanal import FAMILIE_SPIEGEL
    from backend.services.zuordnung_wechsel.zeitpunkt import Wechsel

    aus: dict = {}
    for key, liste in quellen.items():
        # Nachtrag (Option A, Master 24.11.): ein Spiegel-Platzhalter ohne Sensor («Daten vor der Änderung löschen» setzt
        # `statistic_id` NULL) ist keine Quelle — seine Zeit hat eedc gelöscht, der Tag zeigt nur den Sensor der nächsten
        # Quelle, und genau den liest dann auch der Vergleich (HA führt ihn vor seinem Beginn nicht).
        liste = sorted((tuple(q) + (None,))[:4] for q in liste if not (q[1] == FAMILIE_SPIEGEL and not q[2]))
        if len(liste) < 2:
            continue
        wechsel = [Wechsel(key, datetime.fromtimestamp(ab) + timedelta(hours=1), _beschreibung(*vorher[1:]),
                           _beschreibung(fam, sid, verworfen))
                   for vorher, (ab, fam, sid, verworfen) in zip(liste, liste[1:])]
        wechsel.append(Wechsel(key, _ENDE, _beschreibung(*liste[-1][1:]), None))
        aus[key] = wechsel
    return aus


async def lade_ha_vergleich(db, anlage, von: Optional[date] = None, bis: Optional[date] = None) -> HaVergleich:
    """Der HA-Leser einer Prüfung: verzeichnete Wechsel (``wechsel_kwargs``) und die Spiegel-Quellen der Felder mit
    Quellenwechsel (Kanäle der Art ``sum``); mit ``von``/``bis`` die Kanal-Gruppen des Bereichs vorgeladen."""
    from backend.services.snapshot import lts_aggregator as lts

    vergleich = HaVergleich(db=db, anlage=anlage, wechsel_kw=await lts.wechsel_kwargs(db, anlage.id))
    vergleich.spiegel_wechsel = spiegel_wechsel_aus_quellen(await _spiegel_quellen(db, anlage.id))
    if von is not None and bis is not None:
        await vergleich.vorladen(von, bis)
    return vergleich


async def _spiegel_quellen(db, anlage_id: int) -> dict:
    """Die Quellen je Kanal der Art ``sum`` einer Anlage (``{Schlüssel: [(gueltig_ab, familie, statistic_id), …]}``); ohne
    Sitzung (Proben mit gestellter Datenbank) ``{}``."""
    from sqlalchemy import select
    from sqlalchemy.exc import OperationalError

    from backend.models.kanal import ART_SUM, Kanal, KanalQuelle

    if not isinstance(getattr(db, "info", None), dict):
        return {}
    try:
        rows = (await db.execute(
            select(Kanal.key, KanalQuelle.gueltig_ab, KanalQuelle.familie, KanalQuelle.statistic_id,
                   KanalQuelle.verworfen_ts)
            .join(KanalQuelle, KanalQuelle.kanal_id == Kanal.id)
            .where(Kanal.anlage_id == anlage_id, Kanal.art == ART_SUM)
        )).all()
    except OperationalError as e:  # Teil-Schema einer Probe ohne Kanal-Tabellen
        if "no such table" not in str(e):
            raise
        return {}
    aus: dict = {}
    for key, ab, fam, sid, verworfen in rows:
        aus.setdefault(key, []).append((int(ab), fam, sid, verworfen))
    return aus
