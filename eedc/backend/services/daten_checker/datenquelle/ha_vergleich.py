"""Daten-Checker — der HA-Vergleichswert eines Tages: je Feld nur der zugeordnete Sensor («Ein Sensor je Feld», L5).

**Die eine Stelle**, an der die Daten-Checker-Prüfungen gegen Home Assistant ihren Tageswert lesen
(``lts_aggregator.get_komponenten_tageskwh_lts``): «Abweichung zu Home Assistant» beide Achsen samt Folgetag
(``quellen.py``, nur Schlüssel aus der Tageszeile — «Ein Sensor je Feld» C1), «Tage ohne Werte trotz zugeordnetem Zähler» (``tage.py``), «Batterie-Vorzeichen
in der Historie» (``speicher.py``) und der leere Tag in *Cockpit → Tag* (``energie_profil/tag_status.py``).

Regel (Konzept ``konzept-ein-sensor-je-feld-2026-11-24.md`` §3 L5, Abschnitt 4 des Bau-Auftrags):

* Je Feld liest der Vergleich **den zugeordneten Sensor** — an jedem Tag, Kanal-Tag wie Bestandstag. eedc zeigt ab dem Beginn
  seiner Statistik (T1) dessen Werte; ein früherer Sensor wird nie mehr gelesen (M2, M3).
* **Eingefrorene Zeit:** an einem Tag, an dem das Feld behaltene Werte aus der Zeit vor T1 trägt (Zeile «Quelle gewechselt»
  der Art ``eingefroren``, ``snapshot/eingefroren.eingefrorene_slots``) — auch am Tag von T1 selbst —, wird **dieses Feld**
  nicht verglichen; die übrigen Felder des Tages schon. Sonst entstünde ein Dauerbefund («28,6 → 15,4»), den kein Knopf
  beseitigt (Konzept §6 Nr. 8).
* **Verworfene Zeit:** Tage, deren Werte eedc für das Feld bewusst geleert hat (Marke ``verworfen_ts`` an einer Quelle des
  Kanals, Werkbank), werden für das Feld nicht verglichen — eedc zeigt dort absichtlich nichts.
* **Feld auf «Keine»** (H44 = a): am Tag der Grenze einer Wallbox auf «Keine» zählt das E-Auto nur in den Stunden, die für
  es zählen (``TabellenEintrag.zaehlt_in``, wie die Sicht) — die Grenzen gehen an die HA-Tagestabelle.
* **Gehaltener Tag** (Vermerk an Abschnitt 4, Auftrag Zeile 278–282): bildet der Tagesweg einen Tag wegen behaltener Werte nicht
  neu (``snapshot/gehaltene_tage``, Auskunft ``tage_mit_behaltenen_werten``), wird an diesem Tag **kein** Feld verglichen —
  jeder Knopf dort ließe den Tag, wie er ist (M1).
* **Offener Einzug:** solange der Lauf, der die Werte des zugeordneten Sensors übernimmt, für ein Feld noch offen ist
  (``korrektur_lauf`` Art ``einzug``), nennt der Vergleich das Feld an keinem Tag.

Ein ausgenommenes Feld fehlt im Ergebnis des Tages (nicht gelesen ≠ 0, #311); trägt ein Ziel-Schlüssel mehrere Felder, fehlt der
ganze Schlüssel. Ohne Zeile, Marke und offenen Einzug ist jeder Aufruf wörtlich der alte (``get_komponenten_tageskwh_lts`` mit
``wechsel_kwargs``).

Bis «Ein Sensor je Feld» las der Vergleich an einem Kanal-Tag «den Sensor, der am Tag galt» (Fix 4.3.3, F1, Commits
``0282b9740``/``8805a62d7``) — seit L5 gilt für jeden Tag der zugeordnete Sensor; Platzhalter ohne Sensor und verworfene Zeit
bleiben ohne Vergleich.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional


@dataclass
class HaVergleich:
    """Der HA-Leser einer Prüfung (einmal je Prüfung gebaut, ``lade_ha_vergleich``)."""

    db: object
    anlage: object
    wechsel_kw: dict
    #: ``{Kanal-Schlüssel: [Wechsel, …]}`` der Felder mit einer gültigen Zeile der Art ``eingefroren``.
    eingefroren: dict = field(default_factory=dict)
    #: ``{Kanal-Schlüssel: [(von, bis), …]}`` — die Tage (je inklusive) mit verworfener Zeit des Felds.
    verworfen: dict = field(default_factory=dict)
    #: Kanal-Schlüssel mit offenem Einzug-Lauf.
    einzug_offen: frozenset = frozenset()
    #: ``{Tag: [(Kanal-Schlüssel, Grund, behaltener Wert)]}`` — vom Tagesweg gehaltene Tage (``snapshot/gehaltene_tage``).
    gehalten: dict = field(default_factory=dict)
    _haelt: dict = field(default_factory=dict)
    #: H44 = (a): die Felder auf «Keine» mit «bleiben» (``feld_bis_grenze.grenzen``) — an die HA-Tagestabelle durchgereicht.
    grenzen: dict = field(default_factory=dict)

    async def tag(self, investitionen_by_id: dict, datum: date, **kw) -> dict:
        """``get_komponenten_tageskwh_lts`` des Tages mit dem zugeordneten Sensor, ohne die ausgenommenen Felder (Kopf)."""
        from backend.services.snapshot import lts_aggregator as lts

        if await self.tag_gehalten(datum):
            return lts.KomponentenTag({})       # gehaltener Tag: kein Feld wird verglichen (Kopf, «Gehaltener Tag»)

        # H44 = (a): das E-Auto am Tag der Grenze nur in seinen Stunden; ohne Feld auf «Keine» bleibt der Aufruf wörtlich der alte.
        # C1 («Ein Sensor je Feld»): dieselben Argumente wie der Schreiber (``aggregate_day``: Mischform MQTT neben HA,
        # gelöschte E-Auto-Felder) — verglichen wird mit dem, was ein Neu-Aufbau schriebe.
        tag_kw = await lts.tag_kwargs(self.db, self.anlage.id, datum) if isinstance(getattr(self.db, "info", None), dict) else {}
        erg = await lts.get_komponenten_tageskwh_lts(self.anlage, investitionen_by_id, datum, **self.wechsel_kw,
                                                     **{**({"grenzen": self.grenzen} if self.grenzen else {}), **tag_kw}, **kw)
        aus = self.ausgenommen(investitionen_by_id, datum)
        return _ohne(erg, aus) if aus else erg

    async def tag_gehalten(self, datum: date) -> bool:
        """Hält der Tagesweg ``datum`` heute noch wegen behaltener Werte (Vermerk, gegen den heutigen Stand geprüft)?"""
        if datum not in self.gehalten:
            return False
        if datum not in self._haelt:
            from backend.services.daten_checker.datenquelle.behalten import _haelt_noch

            self._haelt[datum] = False
            for key, grund, wert in self.gehalten[datum]:
                if await _haelt_noch(self.db, self.anlage, key, datum, grund, wert):
                    self._haelt[datum] = True
                    break
        return self._haelt[datum]

    def ausgenommen(self, investitionen_by_id: dict, datum: date) -> set[str]:
        """Die Ziel-Schlüssel des Tages, deren Feld an ``datum`` nicht verglichen wird (eingefroren, verworfen, Einzug offen)."""
        if not (self.eingefroren or self.verworfen or self.einzug_offen):
            return set()
        from backend.services.snapshot.lts_aggregator import _lts_eintraege

        return {e.target_key for e in _lts_eintraege(self.anlage, investitionen_by_id, datum)
                if self.feld_ausgenommen(e.sensor_key, datum)}

    def feld_ausgenommen(self, sensor_key: str, datum: date) -> bool:
        from backend.services.snapshot.eingefroren import eingefrorene_slots

        if sensor_key in self.einzug_offen:
            return True
        if any(von <= datum <= bis for von, bis in self.verworfen.get(sensor_key, ())):
            return True
        return bool(eingefrorene_slots(self.eingefroren.get(sensor_key), datum))


def _ohne(tag: dict, schluessel: set) -> dict:
    """Der Tag ohne die Ziel-Schlüssel der ausgenommenen Felder (nicht gelesen ≠ 0, #311)."""
    from backend.services.snapshot.lts_aggregator import KomponentenTag

    if not tag:
        return tag
    return KomponentenTag({k: v for k, v in tag.items() if k not in schluessel},
                          erste_stunde={k: v for k, v in getattr(tag, "erste_stunde", {}).items() if k not in schluessel})


def verworfene_tage(quellen: list[tuple]) -> list[tuple[date, date]]:
    """Aus den Quellen eines Kanals ``[(gueltig_ab, verworfen_ts), …]`` die Tagesbereiche verworfener Zeit: eine Quelle mit Marke
    ist von ihrem ``gueltig_ab`` bis zur Marke (höchstens bis zur nächsten Quelle) geleert. Gezählt wird jeder Kalendertag,
    den diese Zeit berührt — auch der Tag der Marke (dort ist ein Teil des Tags geleert)."""
    liste = sorted(quellen)
    out = []
    for i, (ab, verworfen) in enumerate(liste):
        if verworfen is None:
            continue
        ende = min(int(verworfen), liste[i + 1][0]) if i + 1 < len(liste) else int(verworfen)
        if ende > int(ab):
            out.append((datetime.fromtimestamp(int(ab)).date(), datetime.fromtimestamp(ende - 1).date()))
    return out


async def lade_ha_vergleich(db, anlage, von: Optional[date] = None, bis: Optional[date] = None) -> HaVergleich:
    """Der HA-Leser einer Prüfung: verzeichnete Wechsel (``wechsel_kwargs``), die Zeilen der Art ``eingefroren``, die verworfene
    Zeit je Kanal und die Felder mit offenem Einzug. ``von``/``bis`` bleiben für die Aufrufer (nichts vorzuladen)."""
    from backend.services.snapshot import lts_aggregator as lts

    vergleich = HaVergleich(db=db, anlage=anlage, wechsel_kw=await lts.wechsel_kwargs(db, anlage.id))
    if not isinstance(getattr(db, "info", None), dict):     # Proben mit gestellter Datenbank
        return vergleich
    from backend.services.snapshot.eingefroren import schluessel_mit_zeile
    from backend.services.snapshot.feld_bis_grenze import grenzen

    vergleich.eingefroren = await schluessel_mit_zeile(db, anlage.id)
    vergleich.grenzen = await grenzen(db, anlage.id)
    vergleich.verworfen = await _verworfen(db, anlage.id)
    vergleich.einzug_offen = await _einzug_offen(db, anlage.id)
    vergleich.gehalten = await _gehaltene_tage(db, anlage.id, vergleich.eingefroren)
    return vergleich


async def _gehaltene_tage(db, anlage_id: int, eingefroren: dict) -> dict:
    """``{Tag: [(Kanal-Schlüssel, Grund, Wert)]}`` der vermerkten gehaltenen Tage von Feldern, die noch behaltene Werte haben."""
    from backend.services.snapshot import gehaltene_tage

    out: dict = {}
    for key, tage in (await gehaltene_tage.lade(db, anlage_id)).items():
        if key in eingefroren:
            for d, (grund, wert) in tage.items():
                out.setdefault(d, []).append((key, grund, wert))
    return out


async def _verworfen(db, anlage_id: int) -> dict:
    """``{Kanal-Schlüssel: [(von, bis), …]}`` der Kanäle der Art ``sum`` mit einer Marke ``verworfen_ts`` (ohne den Platzhalter
    nach «löschen»)."""
    from sqlalchemy import select
    from sqlalchemy.exc import OperationalError

    from backend.models.kanal import ART_SUM, Kanal, KanalQuelle

    try:
        rows = (await db.execute(
            select(Kanal.key, KanalQuelle.gueltig_ab, KanalQuelle.verworfen_ts, KanalQuelle.familie, KanalQuelle.statistic_id)
            .join(KanalQuelle, KanalQuelle.kanal_id == Kanal.id)
            .where(Kanal.anlage_id == anlage_id, Kanal.art == ART_SUM)
        )).all()
    except OperationalError as e:  # Teil-Schema einer Probe ohne Kanal-Tabellen
        if "no such table" not in str(e):
            raise
        return {}
    from backend.models.kanal import FAMILIE_SPIEGEL

    je: dict = {}
    for key, ab, verworfen, familie, sid in rows:
        # Der Platzhalter nach «Daten vor der Änderung löschen» (Spiegel ohne Sensor) ist keine verworfene Zeit: dort zeigt eedc
        # den zugeordneten Sensor ab seinem Beginn, wie Home Assistant (Regel aus ``8805a62d7``, Platzhalter-Teil).
        je.setdefault(key, []).append((int(ab), None if familie == FAMILIE_SPIEGEL and not sid else verworfen))
    return {k: t for k, q in je.items() if any(v is not None for _a, v in q) and (t := verworfene_tage(q))}


async def _einzug_offen(db, anlage_id: int) -> frozenset:
    """Die Kanal-Schlüssel der Anlage mit einem offenen Lauf der Art ``einzug``."""
    from backend.services.zuordnung_wechsel.korrektur_lauf import ART_EINZUG, laufende_der_anlage

    return frozenset(lf["sensor_key"] for lf in await laufende_der_anlage(db, anlage_id)
                     if lf.get("art") == ART_EINZUG and lf.get("sensor_key"))
