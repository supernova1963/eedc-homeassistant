"""«Ein Sensor je Feld», K1 «Keine» (Abschnitt 2h) — **die eine Regel der Auswahl mit Datum**.

Ein Feld, das mit «Bisherige Werte bleiben» auf «Keine» gestellt wurde, trägt eine gültige Zeile «Quelle gewechselt» mit
``vorher`` Art ``eingefroren`` und ``nachher`` Art ``keine`` (``zuordnung_wechsel/keine.py``); ihr ``ab_ts`` ist **die
Grenze**. Ein solches Feld **bleibt bis zur Grenze in der Auswahl der Felder** — wie eine Investition bis zu ihrem
Stilllegungsdatum (``Investition.ist_aktiv_an``), nur je Feld. «Vor der Grenze» heißt für einen Tag: mindestens ein Slot des
Tags ist eingefroren (``eingefroren.eingefrorene_slots`` — dieselbe Regel wie der Tagesweg); für ein Fenster ``[von, bis)``
der Kanal-Leser: ``von`` liegt vor der Grenze (``bilanz_adapter.BewusstLeer``).

**Wie:** ``mapping_am_tag`` gibt die Zuordnung **des Tags** — für jedes solche Feld vor seiner Grenze steht es darin, als
hätte es einen Zähler (klassischer Eintrag mit Platzhalter statt Entität, ``quellen``-Eintrag ``eingefroren``). Die
Entscheidungen in ``snapshot/keys.py`` lesen den Eintrag ``eingefroren`` als «Zähler, aber nur das Gespeicherte»
(``feld_hat_zaehler`` ja; ``resolve_energy_ha_eid`` gibt den Schlüssel selbst, ``eingefroren.trenne`` liest ihn aus Kanal bzw.
Ständen; ``resolve_energy_snapshot_eid`` ohne Entität, ``reader.get_snapshot`` heilt ihn nicht). Die Auswahl selbst bleibt
unverändert: ``_lts_eintraege``, ``_snapshot_eintraege`` (und damit ``bilanz_adapter.zaehler_eintraege``), die Wallbox-Regel
(``wallbox_deckt_ladung_ab`` sieht die Wallbox bis zur Grenze mit Zähler) und ``erwartete_komponenten_keys`` lesen dieses
Mapping statt ``anlage.sensor_mapping``. Ohne solches Feld ist das Mapping dasselbe Objekt (bitgleich wie vorher).

**Nach der Grenze (Abschnitt 2i, Regel-Null):** das Feld bleibt in der Auswahl und zählt als 0 — sein Zähler «steht»
(``null_spannen``): die Lese-Schichten geben jeden Stand ab der Grenze als den letzten gespeicherten Stand davor
(``kanal/regel_null.py``, ``reader.get_snapshot``), also Zuwachs 0 je Stunde, Tag, Monat; jede Summe und Ableitung rechnet mit
dieser 0 wie mit jedem gemessenen Zuwachs. Gespeichert wird dafür nichts. Die Spanne endet mit einem späteren Wechsel; die
Stilllegung der Investition nimmt das Feld wie jede Investition aus der Auswahl (``aktiv_am_tag``).
Felder, die ohne Zeile auf «Keine» stehen (Bestand), berührt die Regel nicht.

**Tag der Grenze, stundengenau (Abschnitt 2l, Entscheid H29/H31; Gernot: «ab dem Wechsel zählt der E-Auto-Zähler»):** in der
E-Mob-Kategorie gehört jede Stunde, in der die Wallbox nach der Regel-Null steht, dem E-Auto — und jede andere der Wallbox
(``zaehlt_das_eauto``). So zählt jede Stunde des Tags genau einmal: kein Vormittag doppelt, keine Ladung verloren. Die Regel
hängt an der Stunde, ab der die Wallbox wirklich 0 zählt (Stand um die Grenze = Stand eine Stunde davor, ``regel_null.raender``),
nicht am Wortlaut der Prüf-Antwort. Ein Tag, den eine Spanne nur teilweise trifft (``art_des_tags`` = ``t``), trägt die
Spannen am Eintrag des Felds (``SPANNEN``); die Wallbox-Regel gibt dann ``bis_grenze`` mit diesen Spannen
(``komponenten_beitraege.wallbox_deckung``). Nur die Kategorie liest das E-Auto so — sein eigener Zähler zeigt überall, was
Home Assistant führt. Die Spanne hat zwei Enden: auch nach einer späteren Zuordnung eines Sensors B behalten die Tage der
Spanne ihre Auswahl (Wallbox ohne Sensor ⇒ der E-Auto-Zähler zählt), und am Tag, an dem B beginnt, zählt das E-Auto bis zur
ersten Stunde von B.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from backend.core.field_definitions import HEIMLADE_FELDER

#: Die Entität des klassischen Eintrags eines Felds vor seiner Grenze — kein Sensor; kein Leser fragt Home Assistant nach ihr
#: (``keys.resolve_energy_*`` ersetzen sie wegen des ``quellen``-Eintrags ``eingefroren``).
PLATZHALTER = "eingefroren:"
#: Abschnitt 2i: der Platzhalter eines Tags ganz nach der Grenze — das Feld steht in der Auswahl nur für seine Regel-Null
#: (Zuwachs 0); einen Sensor hat es dort nicht. Die Wallbox-Regel liest ihn als «Wallbox ohne Sensor» (``ohne_sensor``).
PLATZHALTER_NULL = "regel_null:"
#: Abschnitt 2l: der Eintrag eines Felds an einem Tag, den eine Spanne der Regel-Null nur teilweise trifft, trägt sie hier
#: (``[[Grenze, Ende|None], …]``) — gelesen nur von der Wallbox-Regel (``komponenten_beitraege.wallbox_deckung``).
SPANNEN = "keine_spannen"
_STUNDE = 3600


def ist_keine_zeile(w) -> bool:
    """Eine gültige Zeile «Keine» mit «bleiben»: ``vorher`` Art ``eingefroren``, ``nachher`` Art ``keine``."""
    from backend.services.zuordnung_wechsel.quelle import ART_EINGEFROREN, ART_KEINE

    return (w.aufgehoben_durch is None and (w.vorher or {}).get("art") == ART_EINGEFROREN
            and (w.nachher or {}).get("art") == ART_KEINE)


def grenzen_aus(wechsel: Optional[dict]) -> dict[str, list]:
    """Aus ``zeitpunkt.lade_wechsel``: die Schlüssel mit einer gültigen Zeile «Keine» mit «bleiben» und ihre Zeilen."""
    return {k: liste for k, liste in (wechsel or {}).items() if any(ist_keine_zeile(w) for w in liste)}


class Grenzen(dict):
    """``grenzen_aus`` aus der Datenbank (``grenzen``) — dazu je Ladezähler einer Wallbox der **bestätigte** Beginn seiner
    Quelle (``wallbox_beginn``: ``{sensor_key: Unix-Zeit der ersten Stunde}``, Nachtrag N10; nur für den Tag des Beginns,
    ``mapping_am_tag`` → ``wallbox_vor_erstem_wert``)."""

    wallbox_beginn: dict = {}


async def grenzen(db, anlage_id: int) -> dict[str, list]:
    """``grenzen_aus`` mit dem Laden der Zeilen (je Sitzung gemerkt, ``lade_wechsel``) und dem bestätigten Beginn jedes
    Wallbox-Ladezählers (``wallbox_beginn``, Nachtrag N10)."""
    from backend.services.zuordnung_wechsel.zeitpunkt import lade_wechsel

    g = Grenzen(grenzen_aus(await lade_wechsel(db, anlage_id)))
    g.wallbox_beginn = await wallbox_beginn(db, anlage_id)
    return g


async def wallbox_beginn(db, anlage_id: int) -> dict[str, int]:
    """**Nachtrag N10 (Konzept Fassung 2 §3 Nr. 2; löst Regel B aus N9 ab):** je Wallbox-Ladezähler (``inv:<id>:ladung_kwh``)
    der **bestätigte** Beginn seiner Quelle — dieselbe Antwort wie R-D1 (``kanal/bilanz_adapter.BewusstLeer.beginn``: HA-Statistik
    über die Nachfüll-Marke, MQTT der erste Stand der ersten Quelle). Ein Ladezähler ohne bestätigten Beginn fehlt (im Zweifel
    gilt die Regel nicht). Die Tage ganz davor nimmt die Menge der leeren Felder (``geloeschte_eauto_felder``); hier zählt nur
    der Tag des Beginns, stundengenau; bei MQTT ab der Stunde nach dem ersten Stand (sie trägt keinen Zuwachs, ``lesen.
    _mqtt_beginn_sql``) — so zählt jede Stunde genau einmal. Keine eigene Abfrage: ``bewusst_leer`` und die Regel-Felder sind im Lade-Kontext
    gemerkt."""
    from backend.services.kanal.bilanz_adapter import _regel_schluessel, leer_fuer_regeln

    if not isinstance(getattr(db, "info", None), dict):
        return {}                         # keine Sitzung (Attrappe): wie ``lade_wechsel``
    regel = await _regel_schluessel(db, anlage_id)
    stunde = [k for k, (s, _g) in regel.items() if s]
    if not stunde:
        return {}
    leer = await leer_fuer_regeln(db, anlage_id)
    eauto = await eauto_erster_wert(db, anlage_id, leer.erste)
    # Die erste Stunde mit Zuwachs: bei HA die erste Zeile (Anfangsstand 0), bei MQTT die Stunde nach dem ersten Stand. Nur, wenn
    # ein E-Auto davor Werte führt (Entscheid Master H-N10-5): sonst zählt die Wallbox ab ihrer ersten Stunde, wie in HA.
    return {k: int(leer.beginn[k]) + (_STUNDE if k in leer.ab_erstem_stand else 0) for k in stunde
            if k in leer.beginn and eauto is not None and eauto < leer.beginn[k]}


async def eauto_erster_wert(db, anlage_id: int, erste: dict, weitere: Optional[dict] = None) -> Optional[int]:
    """N10 (Regel 1 am Tag des Beginns): der früheste erste Wert eines Auswahl-Felds eines E-Autos der Anlage (``erste``: je
    Kanal-Schlüssel die erste Zeile, ``bilanz_adapter.BewusstLeer.erste``; ``weitere``: z. B. der Beginn der HA-Statistik je
    Schlüssel im Tagesweg) — nur vor ihm kann das E-Auto am Tag des Beginns einer Wallbox zählen."""
    from sqlalchemy import and_, select

    from backend.models.investition import Investition
    from backend.services.kanal.lade_kontext import sitzung_gemerkt

    async def _laden() -> tuple:
        return tuple((await db.execute(select(Investition.id).where(and_(
            Investition.anlage_id == anlage_id, Investition.typ == "e-auto")))).scalars().all())
    autos = await sitzung_gemerkt(db, ("eautos", anlage_id), _laden)
    werte = [q[k] for q in (erste, weitere or {}) for i in autos for f in EAUTO_AUSWAHL_FELDER
             if (k := f"inv:{i}:{f}") in q and q[k] is not None]
    return int(min(werte)) if werte else None


def grenze_ts(liste) -> Optional[int]:
    """Die Grenze eines Felds als Unix-Zeit: ``ab_ts`` seiner jüngsten gültigen Zeile «Keine» mit «bleiben»."""
    ab = max((w.ab_ts for w in liste or () if ist_keine_zeile(w)), default=None)
    return None if ab is None else int(ab.timestamp())


def null_spannen(liste) -> list[tuple[int, Optional[int]]]:
    """**Die Regel-Null (Abschnitt 2i):** je gültiger Zeile «Keine» mit «bleiben» die Spanne ``[Grenze, ab_ts der nächsten
    gültigen Zeile)`` als Unix-Zeit (``None`` = offen). Ein Stand, dessen Zeitpunkt in der Spanne liegt, ist der letzte
    gespeicherte Stand vor der Grenze — **der Zähler steht**, jeder Zuwachs ist 0. Gelesen wird die Regel von den beiden
    Lese-Schichten (``kanal/regel_null.py`` für den Kanal, ``snapshot/reader.get_snapshot`` für die Stände); geschrieben wird
    nichts. Ein späterer Wechsel (Einzug eines Sensors) beendet die Spanne an seinem ``ab_ts`` — Abschnitt 2m (M1): auch eine
    jüngere Zeile mit demselben ``ab_ts`` (B beginnt in der Stunde des Wechsels auf «Keine»; die Spanne ist dann leer)."""
    return _spannen(liste, eauto=False)


def eauto_spannen(liste) -> list[tuple[int, Optional[int]]]:
    """**Abschnitt 2n (H36 = a):** die Spannen der Regel-Null in der Form, in der das E-Auto in der Kategorie zählt
    (``zaehlt_das_eauto``: Stunden ``[g − 1 h, e − 1 h)``) — **das E-Auto zählt ab der Stunde, bis zu der die Wallbox wirklich
    zählt.** Das ist ``g − 1 h``, außer die Zeile «Keine» nennt eine frühere (``keine.ZAEHLT_BIS``: die Kanalzeile der letzten
    vollen Stunde fehlte beim Wechsel; Herbstnacht, Wechsel in der ersten 02:xx-Stunde) — dann beginnt die Spanne eine Stunde
    nach ihr. So zählt jede Stunde des Tags genau einmal. Ohne Vermerk dieselben Spannen wie ``null_spannen``."""
    return _spannen(liste, eauto=True)


def _spannen(liste, *, eauto: bool) -> list[tuple[int, Optional[int]]]:
    from backend.services.zuordnung_wechsel.keine import ZAEHLT_BIS

    gueltig = sorted((w for w in liste or () if w.aufgehoben_durch is None), key=lambda w: (w.ab_ts, w.id or 0))
    out: list[tuple[int, Optional[int]]] = []
    for i, w in enumerate(gueltig):
        if ist_keine_zeile(w):
            g = int(w.ab_ts.timestamp())
            bis = (w.nachher or {}).get(ZAEHLT_BIS) if eauto else None
            nach = next((x.ab_ts for x in gueltig[i + 1:] if x.ab_ts >= w.ab_ts), None)
            out.append((g if bis is None else min(g, int(bis) + _STUNDE), None if nach is None else int(nach.timestamp())))
    return out


def anfang_nach_spanne(liste, ab: int):
    """**Abschnitt 2m (M11):** für die Mitschrift aus MQTT-Rohständen (``kanal/schreiber._eigene_summe``) — liegt ``ab`` (die
    erste noch nicht geschriebene Stunde, Unix-Zeit) vor dem Ende einer beendeten Spanne der Regel-Null, der Zeitpunkt des
    Wechsels, der sie beendet (``erklaert_ts`` seiner Zeile): **der erste Stand danach ist der neue Anfang**. MQTT hat keine
    Historie — die Rohstände aus der Zeit auf «Keine» zählen nicht, nichts wird verteilt oder geschätzt; die Zeit auf «Keine»
    bleibt 0. Sonst ``None``."""
    gueltig = sorted((w for w in liste or () if w.aufgehoben_durch is None), key=lambda w: (w.ab_ts, w.id or 0))
    out = None
    for i, w in enumerate(gueltig):
        if ist_keine_zeile(w):
            nach = next((x for x in gueltig[i + 1:] if x.ab_ts >= w.ab_ts), None)
            if nach is not None and ab < int(nach.ab_ts.timestamp()):
                t = nach.erklaert_ts or nach.ab_ts
                out = t if out is None else max(out, t)
    return out


def in_spanne(spannen, ts: int) -> Optional[int]:
    """Die Grenze der Spanne, in der der Stand-Zeitpunkt ``ts`` liegt, sonst ``None``."""
    return next((g for g, e in spannen if g <= ts and (e is None or ts < e)), None)


def _stand_punkte(datum: date, n: int = 24) -> list[int]:
    """Die Stand-Zeitpunkte ``datum`` + ``h`` Stunden (Wanduhr, wie ``eingefroren.eingefrorene_slots``), ``h`` < ``n``."""
    from datetime import datetime, timedelta

    null = datetime.combine(datum, datetime.min.time())
    return [int((null + timedelta(hours=h)).timestamp()) for h in range(n)]


def slots_der_spannen(spannen, datum: date) -> frozenset[int]:
    """Die Slots des Tags (Slot ``h`` = Stand um ``datum`` + ``h`` Stunden), deren Stand in einer der ``spannen`` liegt."""
    if not spannen:
        return frozenset()
    return frozenset(h for h, t in enumerate(_stand_punkte(datum)) if in_spanne(spannen, t) is not None)


def null_slots(liste, datum: date) -> frozenset[int]:
    """Die Slots des Tags, deren Stand in einer Spanne der Regel-Null liegt (``slots_der_spannen``)."""
    return slots_der_spannen(null_spannen(liste), datum)


def zaehlt_das_eauto(spannen, stand_ts: int) -> bool:
    """**Die Regel des Tags der Grenze (Abschnitt 2l):** in der E-Mob-Kategorie gehört die Stunde, die mit dem Stand um
    ``stand_ts`` endet, dem E-Auto, wenn dieser Stand in einer Spanne der Regel-Null der Wallbox liegt (dort steht die
    Wallbox, Zuwachs 0) — jede andere Stunde der Wallbox. Gilt für Slots (Stand am Ende der Stunde), Kanal-Stunden
    (``stunde_des_eautos``) und Fenster (``eauto_fenster``) gleich."""
    return in_spanne(spannen, int(stand_ts)) is not None


def stunde_des_eautos(spannen, beginn_ts: int) -> bool:
    """``zaehlt_das_eauto`` für die Stunde, die um ``beginn_ts`` beginnt."""
    return zaehlt_das_eauto(spannen, int(beginn_ts) + _STUNDE)


def eauto_fenster(spannen, von: int, bis: int) -> list[tuple[int, int]]:
    """Die Teilfenster ``[a, b)`` (Stand-Zeitpunkte) eines Lese-Fensters ``[von, bis)``, über die das E-Auto in der Kategorie
    zählt (``zaehlt_das_eauto``): Zuwachs = Stand(b) − Stand(a). Die Spanne ``[g, e)`` gibt die Stunden ``[g − 1 h, e − 1 h)``."""
    out = []
    for g, e in spannen or ():
        a, b = max(von, g - _STUNDE), (bis if e is None else min(bis, e - _STUNDE))
        if a < b:
            out.append((a, b))
    return out


def art_des_tags(spannen, datum: date) -> str:
    """Wie eine Spanne den Tag trifft — über die 25 Stand-Zeitpunkte 00:00 … 24:00 (Slot-Tag und Kalendertag zugleich):
    ``n`` jeder Stand liegt in einer Spanne, ``t`` nur ein Teil (Tag der Grenze bzw. des Endes), ``-`` keiner."""
    drin = [in_spanne(spannen, t) is not None for t in _stand_punkte(datum, 25)] if spannen else [False]
    return "n" if all(drin) else "t" if any(drin) else "-"


def spannen_am_eintrag(cfg) -> tuple:
    """Die Spannen, die ``mapping_am_tag`` an einem Tag ``t`` an den Eintrag eines Felds hängt (sonst ``()``)."""
    return tuple(tuple(x) for x in (cfg.get(SPANNEN) or ())) if isinstance(cfg, dict) else ()


def vor_der_grenze(liste, datum: date) -> bool:
    """Steht das Feld an diesem Tag in der Auswahl? — mindestens ein Slot ist eingefroren (vor der Grenze, dieselbe Regel wie
    der Tagesweg, ``eingefroren.eingefrorene_slots``) oder liegt nach der Grenze in der Regel-Null (Abschnitt 2i: das Feld
    zählt dort als 0, ``null_slots``)."""
    from backend.services.snapshot.eingefroren import eingefrorene_slots

    return bool(eingefrorene_slots(liste, datum)) or bool(null_slots(liste, datum))


def ohne_sensor(cfg) -> bool:
    """Abschnitt 2i, Wallbox-Regel: der klassische Eintrag eines Tags ganz nach der Grenze (``PLATZHALTER_NULL``) — das Feld
    zählt 0, aber es hat an diesem Tag keinen Sensor (Entscheid Gernot 25.11.2026: ab dem Wechsel gilt «Wallbox ohne Sensor ⇒
    der E-Auto-Zähler zählt»)."""
    return isinstance(cfg, dict) and str(cfg.get("sensor_id") or "").startswith(PLATZHALTER_NULL)


def tag_art(grenzen_je_key: Optional[dict], datum: date, leer: frozenset = frozenset()) -> tuple:
    """Woran die Auswahl eines Tags außer den aktiven Geräten hängt: je Feld mit Zeile «Keine» ``e`` (Tag mit eingefrorenen
    Slots), ``n`` (ganz nach der Grenze) oder ``-``; je Wallbox-Ladezähler mit bestätigtem Beginn die Art des Tags (Tag des
    Beginns ``t``); die am Tag leeren Felder ``leer`` (``geloeschte_eauto_felder``, Nachtrag N10 — ohne sie gälte die Auswahl
    eines Tags davor für die Tage danach) — für Leser, die die Auswahl je Gerätesatz merken (Laufzeit). Ohne solches ``()``."""
    from backend.services.snapshot.eingefroren import eingefrorene_slots

    wb = tuple(sorted((k, "b", art_des_tags(wallbox_spanne(ts), datum))
                      for k, ts in (getattr(grenzen_je_key, "wallbox_beginn", None) or {}).items()))
    return tuple(sorted((k, "e" if eingefrorene_slots(liste, datum) else "n" if null_slots(liste, datum) else "-",
                         art_des_tags(null_spannen(liste), datum)) for k, liste in (grenzen_je_key or {}).items())) + wb + (
        (("leer", tuple(sorted(leer))),) if leer else ())


def ohne_regel_null(mapping: dict) -> dict:
    """Die Zuordnung des Tags ohne die Felder, die an diesem Tag nur ihre Regel-Null tragen (``PLATZHALTER_NULL``) — für die
    Frage «welcher gemessene Wert ist versprochen?» (Daten-Checker «Tageswerte fehlen», Abschnitt 2i): ein solches Feld
    zählt 0 nach Regel, nichts fehlt; die Wallbox gilt dort als ohne Sensor."""
    invs = mapping.get("investitionen") or {}
    treffer = [(i, f) for i, d in invs.items() for f, cfg in ((d or {}).get("felder") or {}).items() if ohne_sensor(cfg)]
    basis = [k for k, cfg in (mapping.get("basis") or {}).items() if ohne_sensor(cfg)]
    if not treffer and not basis:
        return mapping
    aus = dict(mapping)
    aus["basis"] = {k: v for k, v in (mapping.get("basis") or {}).items() if k not in basis}
    aus["investitionen"] = {i: {**d, "felder": {f: c for f, c in (d.get("felder") or {}).items() if (i, f) not in treffer}}
                            for i, d in invs.items()}
    return aus


async def mapping_des_tags(db, anlage, datum: date, *, vor_beginn: bool = True, tagesweg: bool = False) -> dict:
    """``mapping_am_tag`` mit dem Laden der Zeilen — für Leser, die die Zuordnung eines Tags brauchen (Wallbox-Regel).
    ``vor_beginn=False``: ohne die Felder vor dem Beginn ihrer Quelle (``geloeschte_eauto_felder``) — die Zuordnung von heute
    der Prüfungen (Abdeckungs-Check, MQTT-Topic-Erwartung, Nachtrag N10). ``tagesweg=True``: die Menge des Tagesweges aus Home
    Assistant (``bilanz_adapter.leere_felder_tagesweg``) — für Sichten, die sagen, was ein Neuaufbau liest (Werkbank-Vorschau)."""
    from backend.services.kanal.bilanz_adapter import geloeschte_eauto_felder, leere_felder_tagesweg

    leer = (await leere_felder_tagesweg(db, anlage, datum) if tagesweg and vor_beginn
            else await geloeschte_eauto_felder(db, anlage.id, datum, vor_beginn=vor_beginn))
    return ohne_geloeschte(mapping_am_tag(anlage.sensor_mapping or {}, await grenzen(db, anlage.id), datum), leer)


#: Teil 2s (H59 = B): die Felder, nach deren Quelle die Heimladung eines E-Autos gewählt wird
#: (``komponenten_beitraege.eauto_heimlade_felder_nach_quelle``).
EAUTO_AUSWAHL_FELDER = ("ladung_netz_kwh", "ladung_pv_kwh", "ladung_kwh", "verbrauch_kwh")


def ohne_geloeschte(mapping: dict, geloescht: frozenset[str]) -> dict:
    """**Teil 2s (H59 = B), Nachtrag N10:** die Zuordnung des Tags (``mapping_am_tag``) ohne die Felder, die an diesem Tag leer
    sind — Werte gelöscht oder vor dem bestätigten Beginn ihrer Quelle (``kanal/bilanz_adapter.geloeschte_eauto_felder``): das
    Gerät zählt wie ohne sie. Ohne solches Feld dasselbe Objekt."""
    return _ohne_felder(mapping, geloescht) if geloescht else mapping


def _ohne_felder(mapping: dict, keys: frozenset[str]) -> dict:
    """Die Zuordnung mit den Feldern ``keys`` (``inv:<id>:<feld>``) **wie «Keine»** (Nachtrag N10): klassischer Eintrag entfernt
    und ``quellen``-Eintrag ``keine`` — nur so zählt auch ein Feld aus MQTT oder dem Connector nicht (``keys.feld_hat_zaehler``).
    Ein Feld ohne Eintrag und ein Feld mit Platzhalter der Regel «Keine» bleiben, wie sie sind. Kopie entlang des Pfads; ohne Treffer dasselbe Objekt."""
    from backend.services.snapshot.keys import QUELLE_KEINE_ENERGY

    invs = dict(mapping.get("investitionen") or {})
    quellen = mapping.get("quellen") if isinstance(mapping.get("quellen"), dict) else {}
    neu_quellen, getroffen = dict(quellen), False
    for key in keys:
        _i, inv_id, feld = key.split(":")
        inv = invs.get(inv_id)
        fid = f"inv_energy_{inv_id}_{feld}"
        cfg = (inv.get("felder") or {}).get(feld) if isinstance(inv, dict) else None
        if isinstance(cfg, dict) and str(cfg.get("sensor_id") or "").startswith((PLATZHALTER, PLATZHALTER_NULL)):
            continue        # Regel «Keine» (Abschnitt 2h/2i): der Eintrag des Tags bleibt, wie er ist
        if isinstance(inv, dict) and feld in (inv.get("felder") or {}):
            invs[inv_id] = {**inv, "felder": {f: c for f, c in inv["felder"].items() if f != feld}}
            getroffen = True
        elif not (isinstance(quellen.get(fid), dict) and quellen[fid].get("quelle") not in (None, QUELLE_KEINE_ENERGY)):
            continue
        neu_quellen[fid] = {"quelle": QUELLE_KEINE_ENERGY}
        getroffen = True
    if not getroffen:
        return mapping
    return {**mapping, "investitionen": invs, "quellen": neu_quellen}


def _mit_platzhalter(mapping: dict, key: str, platzhalter: str = PLATZHALTER) -> None:
    """Den klassischen Eintrag des Felds in ``mapping`` (eine Kopie entlang des Pfads) auf «Zähler mit Platzhalter»."""
    teile = key.split(":")
    eintrag = {"strategie": "sensor", "sensor_id": platzhalter + key}
    if teile[0] == "basis" and len(teile) == 2:
        mapping["basis"] = {**(mapping.get("basis") or {}), teile[1]: eintrag}
    elif teile[0] == "inv" and len(teile) == 3:
        invs = dict(mapping.get("investitionen") or {})
        inv = dict(invs.get(teile[1]) or {})
        inv["felder"] = {**(inv.get("felder") or {}), teile[2]: eintrag}
        invs[teile[1]] = inv
        mapping["investitionen"] = invs


def mapping_am_tag(sensor_mapping: Optional[dict], grenzen_je_key: Optional[dict], datum: date) -> dict:
    """Die Zuordnung des Tags (Modul-Docstring): jedes Feld, das heute auf «Keine» steht, eine gültige Zeile «Keine» mit
    «bleiben» trägt und dessen Grenze nach dem Beginn des Tags liegt, steht mit einem Zähler darin. Abschnitt 2l: an einem
    Tag, den eine Spanne nur teilweise trifft, trägt der Eintrag die Spannen (``SPANNEN``); ein Feld mit einer Zeile «Keine»,
    dem später ein Sensor zugeordnet wurde, steht an den Tagen ganz in der Spanne wie vor der Zuordnung (Platzhalter der
    Regel-Null) und trägt am Tag ihres Endes die Spannen. Ohne solches Feld dasselbe Objekt. (Gelöschte Felder nimmt danach
    ``ohne_geloeschte`` heraus, Teil 2s.)"""
    from backend.services.snapshot.keys import QUELLE_EINGEFROREN_ENERGY, _energy_field_id_to_sensor_key

    mapping = sensor_mapping or {}
    beginn = getattr(grenzen_je_key, "wallbox_beginn", None) or {}
    if not grenzen_je_key:
        return wallbox_vor_erstem_wert(mapping, beginn, datum)
    quellen = mapping.get("quellen") if isinstance(mapping.get("quellen"), dict) else {}
    fid_je_key = {_energy_field_id_to_sensor_key(fid): fid for fid in quellen if isinstance(fid, str)}
    keine = quellen_keine(quellen)
    treffer = {fid: key for fid, key in keine.items()
               if key in grenzen_je_key and vor_der_grenze(grenzen_je_key[key], datum)}
    keine = set(keine.values())
    art = {key: art_des_tags(null_spannen(liste), datum) for key, liste in grenzen_je_key.items()}
    spaeter = {key for key in grenzen_je_key if key not in keine and art[key] != "-"}    # M3: Sensor nach «Keine»
    if not treffer and not spaeter:
        return wallbox_vor_erstem_wert(mapping, beginn, datum)
    from backend.services.snapshot.eingefroren import eingefrorene_slots

    aus = dict(mapping)
    neu_quellen = {fid: {"quelle": QUELLE_EINGEFROREN_ENERGY} for fid in treffer}
    for key in spaeter:
        if art[key] == "n" and fid_je_key.get(key):
            neu_quellen[fid_je_key[key]] = {"quelle": QUELLE_EINGEFROREN_ENERGY}
    aus["quellen"] = {**quellen, **neu_quellen}
    for key in treffer.values():
        _mit_platzhalter(aus, key, PLATZHALTER if eingefrorene_slots(grenzen_je_key[key], datum) else PLATZHALTER_NULL)
    for key in spaeter:
        if art[key] == "n":
            _mit_platzhalter(aus, key, PLATZHALTER_NULL)
    for key in {*treffer.values(), *spaeter}:
        sp = eauto_spannen(grenzen_je_key[key])        # Abschnitt 2n (H36): gelesen nur von der Wallbox-Regel
        if art[key] == "t" or art_des_tags(sp, datum) == "t":
            _mit_spannen(aus, key, sp)
    return wallbox_vor_erstem_wert(aus, beginn, datum)


def wallbox_spanne(beginn: int) -> list[tuple[int, Optional[int]]]:
    """Der Tag des Beginns eines Wallbox-Ladezählers als Spanne in der Form der Regel-Null (``eauto_spannen``): das E-Auto
    zählt in der Kategorie die Stunden vor der ersten Stunde der Wallbox (``[−∞, beginn)``, Spannen-Ende ``beginn + 1 h``)."""
    return [(0, int(beginn) + _STUNDE)]


def wallbox_vor_erstem_wert(mapping: dict, beginn: dict, datum: date) -> dict:
    """**Nachtrag N10, Regel 1 am Tag des Beginns (stundengenau, Abschnitt 2l):** am Tag des bestätigten Beginns ihres
    Ladezählers (``wallbox_beginn``) trägt der Eintrag der Wallbox die Spanne bis zu ihrer ersten Stunde (``SPANNEN`` ⇒
    ``bis_grenze``: das E-Auto zählt bis dahin, die Wallbox ab dort) — derselbe Mechanismus wie eine Wallbox nach «Keine», der
    später ein Sensor zugeordnet wird (M3). Die Tage ganz davor nimmt die Menge der leeren Felder
    (``kanal/bilanz_adapter.geloeschte_eauto_felder``: die Wallbox steht dort wie «Keine»). Ein Eintrag mit Platzhalter (Regel
    «Keine») bleibt, wie er ist. Ohne solchen Tag dasselbe Objekt."""
    aus = None
    for key, ts in (beginn or {}).items():
        sp = wallbox_spanne(ts)
        _i, inv_id, feld = key.split(":")
        if art_des_tags(sp, datum) != "t" or not _mit_quelle(mapping, inv_id, feld, f"inv_energy_{inv_id}_{feld}"):
            continue
        aus = dict(mapping) if aus is None else aus
        cfg = (((aus.get("investitionen") or {}).get(inv_id) or {}).get("felder") or {}).get(feld)
        _mit_spannen(aus, key, [*spannen_am_eintrag(cfg), *sp])
    return mapping if aus is None else aus


def _mit_quelle(mapping: dict, inv_id: str, feld: str, fid: str) -> bool:
    """Hat das Feld an diesem Tag eine eigene Quelle — einen Sensor aus Home Assistant oder MQTT (``quellen``) —, und keinen
    Platzhalter der Regel «Keine»?"""
    cfg = (((mapping.get("investitionen") or {}).get(inv_id) or {}).get("felder") or {}).get(feld)
    if isinstance(cfg, dict) and str(cfg.get("sensor_id") or "").startswith((PLATZHALTER, PLATZHALTER_NULL)):
        return False
    if isinstance(cfg, dict) and cfg.get("strategie") == "sensor" and cfg.get("sensor_id"):
        return True
    q = (mapping.get("quellen") or {}).get(fid) if isinstance(mapping.get("quellen"), dict) else None
    from backend.services.snapshot.keys import QUELLE_MQTT_ENERGY

    return isinstance(q, dict) and q.get("quelle") in QUELLE_MQTT_ENERGY


def quellen_keine(quellen: dict) -> dict[str, str]:
    """``{fid: sensor_key}`` der ``quellen``-Einträge, die heute auf «Keine» stehen."""
    from backend.services.snapshot.keys import QUELLE_KEINE_ENERGY, _energy_field_id_to_sensor_key

    return {fid: _energy_field_id_to_sensor_key(fid) for fid, e in (quellen or {}).items()
            if isinstance(fid, str) and isinstance(e, dict) and e.get("quelle") == QUELLE_KEINE_ENERGY}


def _mit_spannen(mapping: dict, key: str, spannen) -> None:
    """Den klassischen Eintrag des Felds in ``mapping`` (Kopie entlang des Pfads) um die Spannen ergänzen (``SPANNEN``)."""
    teile = key.split(":")
    wert = [[g, e] for g, e in spannen]
    if teile[0] == "basis" and len(teile) == 2:
        basis = dict(mapping.get("basis") or {})
        basis[teile[1]] = {**(basis.get(teile[1]) or {}), SPANNEN: wert}
        mapping["basis"] = basis
    elif teile[0] == "inv" and len(teile) == 3:
        invs = dict(mapping.get("investitionen") or {})
        inv = dict(invs.get(teile[1]) or {})
        felder = dict(inv.get("felder") or {})
        felder[teile[2]] = {**(felder.get(teile[2]) or {}), SPANNEN: wert}
        inv["felder"] = felder
        invs[teile[1]] = inv
        mapping["investitionen"] = invs


#: Abschnitt 2q (H50 = A, Master 26.11.2026): die Gerätetypen, deren Feld einen ganzen Zeitraum nach seiner eigenen Grenze
#: als «ohne Sensor» gilt (``felder_bis_grenze`` mit ``zeitraum``) — wie die Wallbox an einem Tag ganz nach der Grenze
#: (``ohne_sensor``): das E-Auto hat dort keine eigene Messung, der Rest der Wallbox geht an es (Regel 2).
TYPEN_OHNE_SENSOR_IM_ZEITRAUM = frozenset({"e-auto"})


def ganz_in_regel_null(liste, von_ts: int, bis_ts: int) -> bool:
    """Liegt der ganze Zeitraum ``[von_ts, bis_ts)`` in EINER Spanne der Regel-Null des Felds (nach seiner Grenze, vor einem
    späteren Wechsel)? Dann zählt das Feld dort nichts und hat keinen Sensor."""
    return any(g <= von_ts and (e is None or e >= bis_ts) for g, e in null_spannen(liste))


#: Teil 2s (Q1): die Felder, die schon im Monat ihres Wechsels als «ohne Sensor» gelten können — die Heimlade-Felder des E-Autos
#: (``core/field_definitions.HEIMLADE_FELDER["e-auto"]``), seine eigene Messung im Monat.
LADE_FELDER_TEILWEISE = frozenset(HEIMLADE_FELDER["e-auto"])


def schneidet_regel_null(liste, von_ts: int, bis_ts: int) -> bool:
    """Trifft eine (nicht leere) Spanne der Regel-Null des Felds den Zeitraum ``[von_ts, bis_ts)`` — ganz oder teilweise?"""
    return any(g < bis_ts and (e is None or (e > von_ts and e > g)) for g, e in null_spannen(liste))


def ohne_sensor_im_zeitraum(grenzen_je_key: Optional[dict], zeitraum: tuple[int, int],
                            typ_je_inv: Optional[dict], *, teilweise: bool = False) -> frozenset[str]:
    """**Die Regel H50 (Abschnitt 2q, Master 26.11.2026):** die Felder eines Geräts der Typen
    ``TYPEN_OHNE_SENSOR_IM_ZEITRAUM`` (``typ_je_inv``: ``{"<inv_id>": typ}``), die den ganzen ``zeitraum`` (Unix-Zeit
    ``[von, bis)``) nach ihrer eigenen Grenze stehen (``ganz_in_regel_null``) — sie gelten dort als «ohne Sensor», wie die
    Wallbox an einem Tag ganz nach ihrer Grenze (``ohne_sensor``). Leser: der Monat (``kanal/geraete_leser.ohne_sensor_im_monat``
    für ``_bedarf`` der Monatsfenster und ``aktueller_monat/quellen_leser._keine_felder``).

    ``teilweise`` (Teil 2s, Q1 — «der Monat ist die Summe der Tage»): schon eine Spanne, die den Zeitraum nur trifft
    (``schneidet_regel_null``, der Monat des Wechsels auf «Keine»), macht das Feld dort «ohne Sensor». Der Aufrufer setzt es nur,
    wenn im Zeitraum eine private Wallbox misst — dann bekommt das Auto den Rest der Wallbox, wie es die Tage zählen. Nur die
    Heimlade-Felder (``LADE_FELDER_TEILWEISE``, die eigene Messung des Autos); Kilometer und Fahrverbrauch tragen ihre Werte bis
    zum Wechsel weiter."""
    out = set()
    for key, liste in (grenzen_je_key or {}).items():
        teile = key.split(":")
        if len(teile) != 3 or (typ_je_inv or {}).get(teile[1]) not in TYPEN_OHNE_SENSOR_IM_ZEITRAUM:
            continue
        if ganz_in_regel_null(liste, *zeitraum) or (
                teilweise and teile[2] in LADE_FELDER_TEILWEISE and schneidet_regel_null(liste, *zeitraum)):
            out.add(key)
    return frozenset(out)


def felder_bis_grenze(sensor_mapping: Optional[dict], grenzen_je_key: Optional[dict]) -> dict[str, int]:
    """Die Felder, die heute auf «Keine» stehen und eine gültige Zeile «Keine» mit «bleiben» tragen: ``{key: Grenze}``
    (Unix-Zeit). Leser: die Kanal-Gruppen (``abgeleitet.verfuegbarkeit`` — das Feld hat einen Zähler; ``BewusstLeer`` — ab
    der Grenze ist es nicht benötigt) und der Monat (``aktueller_monat/quellen_leser._keine_felder``, dort ohne die Felder,
    die im Monat als «ohne Sensor» gelten — ``kanal/geraete_leser.ohne_sensor_im_monat``)."""
    from backend.services.snapshot.keys import QUELLE_KEINE_ENERGY, quellen_aus_mapping

    if not grenzen_je_key:
        return {}
    quellen = quellen_aus_mapping(sensor_mapping or {})
    out: dict[str, int] = {}
    for key, liste in grenzen_je_key.items():
        g = grenze_ts(liste)
        if g is not None and (quellen.get(key) or (None, None))[0] == QUELLE_KEINE_ENERGY:
            out[key] = g
    return out
