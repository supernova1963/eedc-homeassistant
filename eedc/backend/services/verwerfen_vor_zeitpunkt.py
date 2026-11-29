"""Werkbank-Operation «Werte eines Felds vor einem Zeitpunkt verwerfen» (Fund-Päckchen H, H1; Entscheide des Masters 23.11.2026
zu NG4 a–e — Anlass: «Gefahrene km» vor dem richtigen Sensor, Befund ``ha_zaehlerstand_springt`` Fall «Summe beginnt neu», Weg 2).

**Regel — die Operation wirkt, als wäre die Quelle des Felds erst ab ``t`` zugeordnet.** Für EIN zugeordnetes Feld (Zähler- bzw.
Stand-Kanal ``basis:<feld>`` / ``inv:<id>:<feld>``) und einen frei gewählten Zeitpunkt ``t`` (volle Stunde, nicht in der Zukunft):

* **Quelle bei ``t`` teilen** (``kanal/verwerfen.teile_quelle``): die bei ``t`` geltende ``kanal_quelle`` bekommt eine zweite
  Zeile derselben Entity ab ``t``; alle Quellen vor ``t`` tragen die Marke ``verworfen_ts``. Kein neues Schema. Mehrere Quellen vor
  ``t``: alle gleich (die bestehende Form der Werkbank).
* **Eine Bedeutung der Marke:** eine verworfene Quelle kommt nicht zurück — das Nachfüllen holt unter der ersten unmarkierten
  Quelle nach ihr nichts (``nachfuellen._untergrenze``), der Konsistenzlauf übergeht markierte Abschnitte (``nachfuellen.abschnitte``),
  der Stundenlauf schreibt ab seiner letzten Zeile fort, die Nachfüll-Marke des Kanals bleibt.
* **Die Teile der Lösch-Antwort** des Sensorwechsel-Dialogs (``feld_loeschen.loesche_vor`` mit ``teilen``, derselbe Baustein):
  Kanal-Zeilen vor ``t``, Zählerstände und MQTT-Rohstände des Schlüssels vor ``t``, der Feld-Schlüssel in Stunden- und Tageszeilen
  bis zum Bestandstag von ``t`` in **allen** Monaten, die abgeleiteten Kanäle dieses Felds; die verzeichneten Wechsel wie die
  Werkbank-Form (bis zum Ende der ersten Stunde ab ``t``). Danach im Hintergrund der bestehende Lauf (``korrektur_lauf``, Art
  ``loeschen``, ohne Nachfüllen aus Home Assistant): abgeleitete Kanäle neu, betroffene Tage neu — ohne Abruf, Wetter und Preise
  wie vorher (``korrektur_lauf._ein_tag``, derselbe Neu-Aufbau wie «Tag neu aggregieren»). **Gespeicherte Monatswerte bleiben**
  (die Vorschau nennt die Monate).
* **Tag des Zeitpunkts (Entscheid Gernot 24.11.2026, Weg 1 — das Verhalten bleibt, die Vorschau sagt es; seit Abschnitt 2p,
  P8 b, nur, wenn das Feld dort vor ``t`` etwas trug — ``feld_loeschen.tage_neu``):** der Kalendertag von
  ``t`` verliert mit der Zeile vor ``t`` seine Kanal-Deckung (auch bei 00:00 — der Anker fehlt) und wird für ALLE Felder aus dem
  Bestand neu gebildet; Werte anderer Felder können sich dort ändern (gemessen: Lab Anl. 9 ``inv:68`` 7,8 → 7,2 kWh, Lab Anl. 6
  Erzeugung 316,8 → 737,28 kWh, Produktiv-Kopie Netzbezug 0,139 → 0,138). An den übrigen neu gebildeten Tagen ändert sich, was
  dort auch «Tag neu aggregieren» ändert (Produktiv-Kopie: 01.11.2024 Wallbox 0,0 → «—», Speicher-Wirkungsgrad 02.–09.11.2024).
  Bei ``t`` = 23:00 bildet der Lauf den Kalendertag nur, wenn seine Tageszeile das Feld trägt (``bis_tag`` ist dann der Folgetag).
* **Nicht freigegeben (Matrix H1, Zelle ohne eindeutige Antwort):** ein Feld, das Home Assistant führt und das der Neu-Aufbau
  eines Tages vor ``t`` direkt aus der HA-Statistik in Stunden- und Tageszeilen schreibt, weil der Tag für seine Gruppe keine
  Kanal-Deckung hat (``mengen_weiche``: der Schlüssel bliebe in der Tageszeile) — dort käme der Wert mit jedem «Tag neu
  aggregieren» zurück. Die Vorschau nennt die Tage und führt nicht aus (``ha_bestandstage``).

Schwesterdateien: ``services/feld_loeschen.py`` (Baustein), ``services/kanal/verwerfen.py`` (Kanal-Schicht),
``services/verwerfen_vor_quellbeginn.py`` (Bestand-Bausteine, die bestehende Werkbank-Form), ``services/kanal/nachfuellen.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.zahlenformat import fmt_zahl
from backend.models.anlage import Anlage
from backend.services import verwerfen_vor_quellbeginn as vq
from backend.services.kanal import verwerfen as kv

OPERATION = "verwerfen_vor_zeitpunkt"
LABEL = "Werte eines Felds vor einem Zeitpunkt verwerfen"
QUELLE_HA, QUELLE_MQTT, QUELLE_ANDERE = "ha", "mqtt", "andere"


def uhr() -> datetime:
    """Die Uhr der Operation (Proben setzen sie)."""
    return datetime.now()


@dataclass(frozen=True)
class LageZ:
    """Alles, was Vorschau und Ausführung über EINEN Plan wissen."""

    anlage: Anlage
    key: str
    label: str
    t: int
    kanal: kv.KanalVorschau
    ziele: vq.BestandZiele
    bestand: vq.BestandZaehlung
    staende: int
    rohstaende: int
    monate: tuple[tuple[int, int], ...]
    quelle: str
    bilanz: bool
    #: Tage vor ``t``, an denen ein Neu-Aufbau das Feld aus der HA-Statistik in den Bestand schriebe (nicht freigegeben).
    ha_bestandstage: tuple[date, ...] = ()
    #: Verzeichnete Sensorwechsel, die mit verworfen werden (``feld_loeschen.zaehle_wechsel``, dieselbe Auswahl wie das Löschen).
    wechsel: int = 0
    #: Bildet der Lauf den Kalendertag von ``t`` neu? Nur, wenn das Feld dort vor ``t`` etwas trug (Abschnitt 2p, P8 b), bei
    #: ``t`` = 23:00 nur mit Feld in dessen Tageszeile (``feld_loeschen.tage_neu``).
    tag_neu: bool = True
    #: Abschnitt 2r (H54 = A): der Kanal verliert Zeilen vor ``t`` und führt Zeilen ab ``t`` — seiner ersten Zeile ab ``t`` fehlt
    #: danach der Stand davor, die erste Stunde ab ``t`` zählt nicht mit (``_erste_stunde_fehlt``).
    erste_stunde_fehlt: bool = False

    @property
    def bis_tag(self) -> date:
        return kv.tag_der_stunde(self.t)

    @property
    def nichts_zu_tun(self) -> bool:
        return not (self.kanal.zeilen or self.staende or self.rohstaende or self.bestand.tage or self.bestand.abschluss_tage
                    or self.wechsel)


def _zeitpunkt(params: dict[str, Any]) -> int:
    if not params.get("zeitpunkt"):
        raise ValueError("Verwerfen braucht params.zeitpunkt (JJJJ-MM-TTTHH:MM, volle Stunde)")
    t = kv.zeitpunkt_aus_text(str(params["zeitpunkt"]))
    if t > int(uhr().replace(minute=0, second=0, microsecond=0).timestamp()):
        raise ValueError("Der Zeitpunkt liegt in der Zukunft — verworfen werden nur Werte, die eedc schon hat")
    return t


async def _staende(db: AsyncSession, anlage_id: int, key: str, t: int) -> tuple[int, int]:
    """Zählerstände und MQTT-Rohstände des Schlüssels vor ``t`` (gezählt, nicht gelöscht)."""
    from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot
    from backend.models.sensor_snapshot import SensorSnapshot
    from backend.services.snapshot.keys import _sensor_key_to_mqtt_key

    bis = datetime.fromtimestamp(t)
    zs = (await db.execute(select(func.count()).select_from(SensorSnapshot).where(and_(
        SensorSnapshot.anlage_id == anlage_id, SensorSnapshot.sensor_key == key, SensorSnapshot.zeitpunkt < bis)))).scalar_one()
    mk = _sensor_key_to_mqtt_key(key)
    rs = 0 if not mk else (await db.execute(select(func.count()).select_from(MqttEnergySnapshot).where(and_(
        MqttEnergySnapshot.anlage_id == anlage_id, MqttEnergySnapshot.energy_key == mk,
        MqttEnergySnapshot.timestamp < bis)))).scalar_one()
    return int(zs), int(rs)


async def _quelle(db: AsyncSession, anlage: Anlage, key: str, quellen: list) -> str:
    """``ha``: das Feld ist heute einer HA-Entity zugeordnet (der Neu-Aufbau eines Bestandstags liest dann aus HA);
    ``mqtt``: die jüngste Quelle ist eine MQTT-Mitschrift; sonst ``andere``."""
    from backend.models.kanal import FAMILIE_MITSCHRIFT
    from backend.services.kanal import schreiber as sch
    from backend.services.kanal.nachfuellen import STAENDE_HA_PRAEFIX

    k = await sch._kontext(db, anlage, uhr().replace(minute=0, second=0, microsecond=0))
    if k.counter_map.get(key):
        return QUELLE_HA
    letzte = quellen[-1] if quellen else None
    if (letzte is not None and letzte.familie == FAMILIE_MITSCHRIFT and letzte.statistic_id
            and not letzte.statistic_id.startswith(STAENDE_HA_PRAEFIX)):
        return QUELLE_MQTT
    return QUELLE_ANDERE


async def _pruefe_vor_t1(db: AsyncSession, anlage: Anlage, key: str, quellen: list, t: int) -> None:
    """E1 (a): für ein HA-Feld nur Werte vor T1 — dem Beginn der Spiegel-Quelle des zugeordneten Sensors im Kanal (nach dem
    Einzug bzw. dem Nachfüllen seine erste Statistik-Stunde); sonst ``ValueError`` mit dem Lösungsweg in Home Assistant."""
    from backend.models.kanal import FAMILIE_SPIEGEL
    from backend.services.kanal import schreiber as sch

    eid = (await sch._kontext(db, anlage, uhr().replace(minute=0, second=0, microsecond=0))).counter_map.get(key)
    t1 = min((q.gueltig_ab for q in quellen if q.familie == FAMILIE_SPIEGEL and q.statistic_id == eid
              and q.verworfen_ts is None), default=None)
    if t1 is not None and t > t1:
        raise ValueError(SATZ_IN_DER_STATISTIK.format(eid=eid, t1=vq._zeit(t1)))


def _bleibt_im_bestand(weiche, ziele: vq.BestandZiele) -> bool:
    """Schriebe ``aggregate_day`` an diesem Tag einen Bestand-Schlüssel des Felds (Weiche ohne Wirkung auf ihn)? Die Geräte-
    Schlüssel der Weiche (Wärmepumpe, Sonstiges) zählen nicht: sie hängen am Tageswert des Kanals, und den hat ein
    verworfenes Feld nicht mehr."""
    from backend.services.kanal.bilanz_leser import ist_bilanz_schluessel

    def leer(k: str) -> bool:
        if weiche.praefixe and str(k).startswith(weiche.praefixe):
            return True
        return weiche.bilanz_ziele is not None and ist_bilanz_schluessel(k, weiche.bilanz_ziele)

    if ziele.spalte and ziele.spalte not in weiche.tep_spalten:
        return True
    return any(not leer(k) for k in ziele.tz_keys)


async def _ha_bestandstage(db: AsyncSession, anlage: Anlage, ziele: vq.BestandZiele, kanal_v: kv.KanalVorschau,
                           bestand: vq.BestandZaehlung, bis_tag: date, key: str = "") -> tuple[date, ...]:
    """Die Tage bis ``bis_tag``, an denen ein Neu-Aufbau das Feld aus der HA-Statistik in den Bestand schriebe
    (``mengen_weiche`` des Tages, eine Stelle mit ``aggregate_day``). Nur für Felder mit Bestand-Schlüssel."""
    from backend.services.energie_profil.mengen_weiche import mengen_weiche

    if not (ziele.spalte or ziele.tz_keys):
        return ()
    tage = set(bestand.tage) | set(bestand.abschluss_tage) | {bis_tag}
    tage |= {d for d in kanal_v.tage} | {d + timedelta(days=1) for d in kanal_v.tage}
    out = []
    for d in sorted(x for x in tage if x <= bis_tag):
        if _bleibt_im_bestand(await mengen_weiche(db, anlage, d), ziele):
            out.append(d)
    erster = await _erster_tag_des_ladezaehlers(db, anlage.id, key)
    if erster is not None and erster <= bis_tag and erster not in out:
        out.append(erster)
    return tuple(sorted(out))


async def _erster_tag_des_ladezaehlers(db: AsyncSession, anlage_id: int, key: str) -> Optional[date]:
    """Nachtrag N10 (Matrix H1 unverändert): der Tag, an dem die Statistik des Ladezählers einer Wallbox bzw. eines E-Autos
    bestätigt beginnt. Bis N10 lag dieser Tag für die E-Mob-Gruppe im Bestand (der abgeleitete PV-Anteil begann dort ohne
    Anfang); seit N10 beginnt der Anteil mit seinem Ladezähler (``kanal/lesen._abgeleitet_beginn_sql``) und der Tag ist ein
    Kanal-Tag. Er bleibt gesperrt wie bisher — ein Neu-Aufbau am ersten Tag der Statistik schriebe den Wert wieder aus Home
    Assistant. Für andere Felder ``None``."""
    from backend.services.kanal.bilanz_adapter import _regel_schluessel, leer_fuer_regeln

    if not str(key).endswith(":ladung_kwh") or key not in await _regel_schluessel(db, anlage_id):
        return None
    leer = await leer_fuer_regeln(db, anlage_id)
    b = leer.beginn.get(key)
    # Entscheid Master H-N10-5: der Tag des bestätigten Beginns bleibt gesperrt, ob der abgeleitete Anteil dort beginnt oder
    # nicht (am Weltbeginn ohne früheren Wert des E-Autos entsteht er erst, wenn ein Gerät ihn braucht — H-2).
    return None if b is None else datetime.fromtimestamp(b).date()


async def lage(db: AsyncSession, anlage_id: int, params: dict[str, Any]) -> LageZ:
    """Eingaben prüfen und zählen (kein Schreiben)."""
    from backend.services.feld_loeschen import gespeicherte_monate, zaehle_wechsel
    from backend.services.kanal.bilanz_quellenwahl import bilanz_benoetigte_kanaele

    key = params.get("kanal")
    if not key or not isinstance(key, str):
        raise ValueError("Verwerfen braucht params.kanal (das zugeordnete Feld, z. B. basis:einspeisung)")
    t = _zeitpunkt(params)
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one_or_none()
    if anlage is None:
        raise LookupError(f"Anlage {anlage_id} nicht gefunden")
    quellen, kanal_v = await _kanal_lage(db, anlage, key, t)
    ziele = await vq.bestand_ziele(db, anlage, key, nur_eigene=True, t=t)   # Abschnitt 2p (P1): nur, was allein dieses Feld trägt
    bis_tag = kv.tag_der_stunde(t)
    bestand = await vq.zaehle_bestand(db, anlage_id, ziele, bis_tag, frozenset())
    staende, roh = await _staende(db, anlage_id, key, t)
    quelle = await _quelle(db, anlage, key, quellen)
    if quelle == QUELLE_HA:
        await _pruefe_vor_t1(db, anlage, key, quellen, t)
    erster = kanal_v.erste_ts if kanal_v.erste_ts is not None else (quellen[0].gueltig_ab if quellen else None)
    monate = await gespeicherte_monate(db, anlage_id, datetime.fromtimestamp(erster) if erster is not None else None,
                                       datetime.fromtimestamp(t))
    bilanz = key in await bilanz_benoetigte_kanaele(db, anlage_id, bis_tag)
    ha_tage = await _ha_bestandstage(db, anlage, ziele, kanal_v, bestand, bis_tag, key) if quelle == QUELLE_HA else ()
    wechsel = await zaehle_wechsel(db, anlage_id, key, bis=datetime.fromtimestamp(t + 3600),
                                   gleiche_quelle_bis=datetime.fromtimestamp(t))
    return LageZ(anlage, key, vq.feld_label(key, await vq._investitionen(db, anlage_id)), t, kanal_v, ziele, bestand,
                 staende, roh, tuple(monate), quelle, bilanz, ha_tage, wechsel, await _tag_neu(db, anlage_id, key, ziele, t),
                 await _erste_stunde_fehlt(db, kanal_v, anlage_id))


async def _erste_stunde_fehlt(db: AsyncSession, kanal_v: kv.KanalVorschau, anlage_id: int) -> bool:
    """Abschnitt 2r (H54 = A, gemessen): zählt die erste Stunde ab ``t`` danach nicht mit? Ja, wenn der Kanal Zeilen vor ``t``
    verliert und Zeilen ab ``t`` führt — die erste Zeile ab ``t`` hat dann keinen Stand davor (die Quellen davor bleiben als
    verworfene Herkunft stehen, ``lesen._ha_beginn_sql``/``_mqtt_beginn_sql`` nehmen sie nicht als Beginn einer Statistik;
    gemessen: MQTT-Netzbezug 23 von 24 bzw. 18 von 19 Stunden, Wallbox mit behaltenen Werten 23 von 24 bzw. 18 von 19). Ohne
    Kanalzeilen vor ``t`` bildet eedc den Tag aus den Zählerständen, und der Stand bei ``t`` bleibt — die erste Stunde zählt
    (gemessen: Tageszeilen-Tag, 18 von 18 Stunden). **Teil 2t (Q3):** teilt die Werkbank die Quelle bei ``t`` (dieselbe Entity
    läuft weiter) und hat der Kanal eine Zeile bei ``t``, bleibt der Stand bei ``t`` im verschobenen ``offset`` gespeichert
    (``kanal/lesen._teilung_sql``) — dann zählt die erste Stunde mit, und der Satz entfällt."""
    from backend.models.kanal import KanalQuelle, KanalStatistik

    if not kanal_v.zeilen or not kanal_v.kanal_id:
        return False
    erste = (await db.execute(select(KanalStatistik.start_ts).where(and_(
        KanalStatistik.kanal_id == kanal_v.kanal_id, KanalStatistik.start_ts >= kanal_v.t))
        .order_by(KanalStatistik.start_ts).limit(1))).scalar_one_or_none()
    if erste is None:
        return False
    from backend.models.kanal import ART_STAND, Kanal
    from backend.models.sensor_snapshot import SensorSnapshot

    if (await db.execute(select(Kanal.art).where(Kanal.id == kanal_v.kanal_id))).scalar_one_or_none() == ART_STAND:
        # Teil 2t (Q4): ein Stand-Feld zählt seinen Tag ab dem Stand bei ``t`` (das Löschen nimmt nur Stände davor).
        return (await db.execute(select(SensorSnapshot.id).where(and_(
            SensorSnapshot.anlage_id == anlage_id, SensorSnapshot.sensor_key == kanal_v.key, SensorSnapshot.zeitpunkt == datetime.fromtimestamp(kanal_v.t)))
            .limit(1))).first() is None
    davor =(await db.execute(select(KanalQuelle).where(and_(
        KanalQuelle.kanal_id == kanal_v.kanal_id, KanalQuelle.gueltig_ab <= kanal_v.t))
        .order_by(KanalQuelle.gueltig_ab.desc()).limit(1))).scalar_one_or_none()
    geteilt = (davor is not None and davor.gueltig_ab < kanal_v.t and davor.verworfen_ts is None
               and davor.statistic_id is not None)
    return not (geteilt and int(erste) == kanal_v.t and await kv.anker_vor(db, kanal_v.kanal_id, kanal_v.t))


async def _kanal_lage(db: AsyncSession, anlage: Anlage, key: str, t: int) -> tuple[list, kv.KanalVorschau]:
    """Quellen und Kanal-Vorschau des Felds. Abschnitt 2j (Befund «Feld auf „Keine" mit gespeicherten Werten»): ein Feld, das
    ohne Zeile «Keine» auf «Keine» steht und keinen Kanal hat (nur Zählerstände — Lab: «PV gesamt» aus der Live-Mitschrift),
    läuft mit einer leeren Kanal-Vorschau; gelöscht werden dann seine Zählerstände und MQTT-Rohwerte vor ``t``. Jedes andere
    Feld ohne Kanal bleibt ein ``LookupError`` wie bisher."""
    from backend.services.zuordnung_wechsel.keine import bestand_felder

    try:
        kanal, quellen = await kv.lade_kanal(db, anlage.id, key)
    except LookupError:
        if key not in await bestand_felder(db, anlage):
            raise
        leer = kv.QuelleInfo(t, None, "", None, None)
        return [], kv.KanalVorschau(kanal_id=0, key=key, t=t, aeltere=(), juengste=leer, zeilen=0, erste_ts=None,
                                    letzte_ts=None, tage=(), tag_von_t=kv.kalendertag_der_stunde(t),
                                    tag_von_t_bestand=kv.tag_der_stunde(t))
    return quellen, await kv.vorschau(db, kanal, quellen, t)


async def _tag_neu(db: AsyncSession, anlage_id: int, key: str, ziele: vq.BestandZiele, t: int) -> bool:
    """Bildet der Lauf den Kalendertag von ``t`` neu? Dieselbe Liste wie ``feld_loeschen.loesche_vor`` (``tage_neu``): die
    Tage, deren Tageszeile einen Schlüssel allein dieses Felds trägt, und der Bestandstag von ``t`` nur, wenn das Feld dort
    vor ``t`` etwas trug (Abschnitt 2p, P8 b)."""
    from backend.services.feld_loeschen import tage_neu

    return datetime.fromtimestamp(t).date() in set(await tage_neu(db, anlage_id, key, ziele, t))


# ── Vorschau ────────────────────────────────────────────────────────────────

#: Teil 3 (Entscheid Gernot 24.11.2026, Option A): die übrigen Felder bleiben nur, soweit der Neu-Aufbau sie nicht ändert —
#: gemessen an der Produktiv-Kopie (01.11.2024 Wallbox 0,0 → «—», Speicher-Wirkungsgrad 02.–09.11.2024, Performance Ratio).
SATZ_BLEIBT = ("Gespeichert bleiben: Wetter, Börsen- und Kraftstoffpreise, Prognosen und die gespeicherten Monatswerte. An den "
               "übrigen neu gebildeten Tagen ändert der Neu-Aufbau an den anderen Feldern nur, was dort auch «Tag neu "
               "aggregieren» ändern würde.")
SATZ_BILANZ = ("Das Feld gehört zur Energiebilanz: vor dem Zeitpunkt zeigt es «—» wie ein nicht zugeordnetes Feld. Was eedc aus "
               "ihm rechnet (etwa Eigenverbrauch, Hausverbrauch, Überschuss), ändert sich an denselben Tagen mit.")
SATZ_HA = ("Home Assistant behält seine Statistik. eedc holt die Zeit vor dem Zeitpunkt für dieses Feld nicht wieder — auch "
           "nicht mit «Aus Home Assistant neu übernehmen» oder «Tag neu aggregieren».")
SATZ_MQTT = "Die Quelle ist MQTT: die verworfenen Werte sind nicht wiederholbar — keine Quelle holt sie zurück."
#: Abschnitt 2r (H54 = A, Wortlaut des Masters 26.11.2026): nur, wo es zutrifft (``LageZ.erste_stunde_fehlt``).
SATZ_ERSTE_STUNDE = "Die erste Stunde ab diesem Zeitpunkt zählt nicht mit, weil ihr der Zählerstand davor fehlt."
#: Teil 3 (Entscheid Gernot 24.11.2026, Weg 1): für jede Quelle und jedes Feld, auch bei 00:00 — der Tag verliert mit der Zeile
#: vor ``t`` die Kanal-Deckung und wird für alle Felder aus dem Bestand neu gebildet.
SATZ_TAG = ("Den Tag des Zeitpunkts ({tag}) bildet eedc für alle Felder neu — aus der Statistik von Home Assistant bzw. den "
            "gespeicherten Zählerständen; Werte anderer Felder können sich an diesem Tag ändern.")
#: Halt 2 (a), Entscheid Master 23.11.2026: ein HA-Feld mit Tageswert zeigt am Tag des Zeitpunkts den ganzen Tag aus der
#: HA-Statistik (der Neu-Aufbau schreibt den Tageswert aus HA).
SATZ_TAG_VON_T = "Dieses Feld zeigt dort den ganzen Tag, wie Home Assistant ihn führt — auch die Stunden vor {uhrzeit} Uhr."
#: «Ein Sensor je Feld», E1 (a): innerhalb der Statistik des zugeordneten HA-Sensors verwirft eedc nichts.
SATZ_IN_DER_STATISTIK = ("Home Assistant führt für {eid} Statistik seit {t1}. Ab dann zeigt eedc, was Home Assistant führt — "
                         "Werte innerhalb dieser Statistik verwirft eedc nicht. Lösungsweg: in Home Assistant die Statistik "
                         "berichtigen (Einstellungen → Werkzeuge → Statistik; in älteren Home-Assistant-Versionen: "
                         "Entwicklerwerkzeuge → Statistik) oder einen Template-Helfer anlegen, der erst ab dem "
                         "gewünschten Zeitpunkt zählt, und ihn diesem Feld zuordnen. Verwerfen lassen sich hier nur Werte vor "
                         "{t1}.")
SATZ_MONAT = "Für {monate} ist ein Monatswert gespeichert. Er bleibt, wie er ist."
SATZ_MONATE = "Für {monate} sind Monatswerte gespeichert. Sie bleiben, wie sie sind."
SATZ_MONATE_WEG = ("Soll ein Monat zu den verbliebenen Werten passen, ändere ihn unter Einstellungen → «Daten» → «Monatsdaten» von "
                   "Hand; ein geleertes Feld löscht den gespeicherten Wert.")
SATZ_NICHT_FREI = ("Für dieses Feld ist das Verwerfen hier nicht möglich: an {n} ({spanne}) schriebe jeder Neu-Aufbau des "
                   "Tages den Wert dieses Felds wieder aus der Statistik von Home Assistant. Bleibt der Wert falsch, "
                   "berichtige ihn in Home Assistant (Einstellungen → Werkzeuge → Statistik) und übernimm ihn danach mit "
                   "«Aus Home Assistant neu übernehmen».")


def _anzahl(n: int, eins: str, mehr: str) -> str:
    return f"{fmt_zahl(n)} {eins if n == 1 else mehr}"


def _was_weg(la: LageZ) -> str:
    teile = []
    if la.kanal.zeilen:
        teile.append(f"{_anzahl(la.kanal.zeilen, 'Stundenzeile', 'Stundenzeilen')} des Kanals "
                     f"({vq._spanne(list(la.kanal.tage))})")
    if la.staende:
        teile.append(_anzahl(la.staende, "Zählerstand", "Zählerstände"))
    if la.rohstaende:
        teile.append(_anzahl(la.rohstaende, "MQTT-Rohwert", "MQTT-Rohwerte"))
    tage = sorted(la.bestand.tage | la.bestand.abschluss_tage)
    if tage:
        teile.append(f"die Stunden- und Tageswerte dieses Felds an {_anzahl(len(tage), 'Tag', 'Tagen')} ({vq._spanne(tage)}), "
                     "auch in Monaten mit Monatsabschluss")
    if la.wechsel:
        teile.append(f"{_anzahl(la.wechsel, 'verzeichneter Sensorwechsel', 'verzeichnete Sensorwechsel')} dieses Felds bis "
                     "zur ersten Stunde ab dem Zeitpunkt")
    satz = "Gelöscht werden nur Daten dieses Felds vor dem Zeitpunkt: " + "; ".join(teile) + "."
    geteilt = vq.satz_geteilt(la.ziele, la.bestand)     # 2p (P1), 2r (H53): gemeinsame Tageswerte
    return f"{satz} {geteilt}" if geteilt else satz


def klartext(la: LageZ) -> list[str]:
    zeit = vq._zeit(la.t)
    if la.nichts_zu_tun:
        return [f"Nichts zu verwerfen — vor {zeit} führt eedc keine Werte von «{la.label}»."]
    s = [f"Verworfen werden die Werte von «{la.label}» vor {zeit}. Danach verhält sich das Feld, als wäre seine "
         "Quelle erst ab diesem Zeitpunkt zugeordnet." + (f" {SATZ_ERSTE_STUNDE}" if la.erste_stunde_fehlt else ""),
         _was_weg(la)]
    if la.ha_bestandstage:
        return s + [_nicht_frei(la)]
    if la.bilanz:
        s.append(SATZ_BILANZ)
    s.append(_tag_von_t(la))
    s.append(SATZ_BLEIBT)
    if la.monate:
        s.append((SATZ_MONAT if len(la.monate) == 1 else SATZ_MONATE).format(monate=vq._monate_text(list(la.monate))))
        s.append(SATZ_MONATE_WEG)
    s.append(SATZ_HA if la.quelle == QUELLE_HA else SATZ_MQTT if la.quelle == QUELLE_MQTT else "")
    s.append("Danach bildet eedc die betroffenen Tage im Hintergrund neu.")
    from backend.services.feld_loeschen import SATZ_ENDGUELTIG

    s.append(SATZ_ENDGUELTIG)
    return [x for x in s if x]


def _tag_von_t(la: LageZ) -> str:
    """Der Satz «Tag von t» für jede Quelle (entfällt nur, wenn der Lauf den Kalendertag von ``t`` nicht neu bildet), dazu für
    ein Feld aus Home Assistant mit Tageswert und einen Zeitpunkt nach Mitternacht der Zusatz «ganzer Tag wie HA»."""
    z = datetime.fromtimestamp(la.t)
    if not la.tag_neu:
        return ""
    satz = SATZ_TAG.format(tag=vq._spanne([z.date()]))
    if la.quelle != QUELLE_HA or not la.ziele.tz_keys or z.hour == 0:
        return satz
    return satz + " " + SATZ_TAG_VON_T.format(uhrzeit=z.strftime("%H:%M"))


def geschaetzt(la: LageZ) -> dict[str, int]:
    """Die Chips der Vorschau. ``tage_mit_werten`` (Teil 3, 4c): Tage, an denen das Feld vor ``t`` Werte hat — Kanal-Tage und
    Tage mit gespeichertem Wert (dieselben Mengen wie die Spannen in ``_was_weg``); die Werkbank-Form «Werte vor dem
    Sensorbeginn verwerfen» zählt mit ``bestand_tage`` weiter nur den gespeicherten Bestand."""
    return {"kanalzeilen": la.kanal.zeilen, "zaehlerstaende": la.staende, "mqtt_rohwerte": la.rohstaende,
            "tage_mit_werten": len(set(la.kanal.tage) | la.bestand.tage | la.bestand.abschluss_tage),
            "monate_gespeichert": len(la.monate)}


def vorschau_daten(la: LageZ) -> dict[str, Any]:
    out: dict[str, Any] = {
        "kanal": la.key, "label": la.label, "zeitpunkt": kv.text_aus_zeitpunkt(la.t), "quelle": la.quelle,
        "bilanz": la.bilanz, "monate": [f"{j}-{m:02d}" for j, m in la.monate],
        "ha_bestandstage": [d.isoformat() for d in la.ha_bestandstage],
    }
    if la.nichts_zu_tun:
        out["nichts_zu_tun"] = klartext(la)[0]
    return out


def _nicht_frei(la: LageZ) -> str:
    return SATZ_NICHT_FREI.format(n=_anzahl(len(la.ha_bestandstage), "Tag", "Tagen"),
                                  spanne=vq._spanne(list(la.ha_bestandstage)))


async def plan(db: AsyncSession, anlage_id: Optional[int], params: dict[str, Any]):
    """Vorschau ohne Schreiben. Eine nicht freigegebene Lage (``ha_bestandstage``) ist ein ``ValueError`` mit dem Satz."""
    if anlage_id is None:
        raise ValueError("Verwerfen braucht anlage_id")
    la = await lage(db, anlage_id, params)
    if la.ha_bestandstage and not la.nichts_zu_tun:
        raise ValueError(_nicht_frei(la))
    return geschaetzt(la), klartext(la), vorschau_daten(la)


# ── Ausführung ──────────────────────────────────────────────────────────────


async def fuehre_aus(db: AsyncSession, anlage_id: int, params: dict[str, Any]) -> dict[str, Any]:
    """Zählt frisch, löscht in EINER Sitzung (ein Commit) und startet danach den Lauf (abgeleitete Kanäle, Tage)."""
    from backend.core.database import get_session
    from backend.services import feld_loeschen
    from backend.services.zuordnung_wechsel import korrektur_lauf
    from backend.services.zuordnung_wechsel.korrektur import sitzungen_wie

    la = await lage(db, anlage_id, params)
    if la.nichts_zu_tun:
        raise ValueError(f"Nichts zu tun: {klartext(la)[0]}")
    if la.ha_bestandstage:
        raise ValueError(_nicht_frei(la))
    jetzt = uhr().replace(microsecond=0)
    g = await feld_loeschen.loesche_vor(db, la.anlage, la.key, datetime.fromtimestamp(la.t), auch_abschluss=True,
                                        zum_platzhalter=False, jetzt=jetzt, teilen=True)
    lauf = await feld_loeschen.lauf_anlegen(db, anlage_id, g, mit_ha=False, jetzt=jetzt)
    summary = {"kanal": la.key, "zeitpunkt": kv.text_aus_zeitpunkt(la.t), "kanalzeilen_geloescht": g.kanalzeilen,
               "quellen_markiert": g.quellen, "quelle_geteilt": g.geteilt, "zaehlerstaende_geloescht": g.staende,
               "mqtt_rohwerte_geloescht": g.rohstaende, "wechsel_geloescht": g.wechsel,
               "abgeleitet_verworfen": g.abgeleitet_verworfen, **g.bestand, "tage_neu": len(g.tage), "lauf": lauf,
               "meldung": (f"«{la.label}» vor {vq._zeit(la.t)} verworfen: {fmt_zahl(g.kanalzeilen)} Kanalzeilen, "
                           f"{fmt_zahl(g.staende + g.rohstaende)} Zählerstände; "
                           f"{_anzahl(len(g.tage), 'Tag wird', 'Tage werden')} im Hintergrund neu gebildet.")}
    await db.commit()
    korrektur_lauf.starten(lauf, sitzungen=sitzungen_wie(db, get_session))
    return summary


# ── Auswahl (lesende Route) ─────────────────────────────────────────────────


async def auswahl(db: AsyncSession, anlage_id: int) -> list[dict[str, Any]]:
    """Alle Zähler- und Stand-Kanäle zugeordneter Felder mit ihren Quellen; vorbelegt ist der Beginn der jüngsten Quelle."""
    invs = await vq._investitionen(db, anlage_id)
    out = []
    for kanal, quellen in await kv.kanaele_mit_quellen(db, anlage_id):
        if not quellen:
            continue
        teile = kanal.key.split(":")
        inv = invs.get(int(teile[1])) if teile[0] == "inv" else None
        out.append({
            "key": kanal.key, "label": vq.feld_label(kanal.key, invs),
            "investition_id": inv.id if inv is not None else None, "typ": inv.typ if inv is not None else None,
            "quellen": [{"gueltig_ab": kv.text_aus_zeitpunkt(q.gueltig_ab), "familie": q.familie,
                         "statistic_id": q.statistic_id,
                         "verworfen_am": kv.text_aus_zeitpunkt(q.verworfen_ts) if q.verworfen_ts is not None else None}
                        for q in quellen],
            "vorbelegung": kv.text_aus_zeitpunkt(quellen[-1].gueltig_ab),
        })
    return out + await _bestand_ohne_kanal(db, anlage_id, {e["key"] for e in out}, invs)


async def _bestand_ohne_kanal(db: AsyncSession, anlage_id: int, mit_kanal: set, invs: dict) -> list[dict[str, Any]]:
    """Abschnitt 2j: dazu jedes Feld, das ohne Zeile «Keine» auf «Keine» steht und ohne Kanal Zählerstände trägt (``_kanal_lage``);
    vorbelegt ist die volle Stunde jetzt — verworfen wird alles davor."""
    from backend.models.sensor_snapshot import SensorSnapshot
    from backend.services.zuordnung_wechsel.keine import bestand_felder

    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one_or_none()
    keys = [k for k in (await bestand_felder(db, anlage) if anlage is not None else []) if k not in mit_kanal]
    if not keys:
        return []
    mit_staenden = set((await db.execute(select(SensorSnapshot.sensor_key).where(and_(
        SensorSnapshot.anlage_id == anlage_id, SensorSnapshot.sensor_key.in_(keys))).distinct())).scalars().all())
    jetzt = int(uhr().replace(minute=0, second=0, microsecond=0).timestamp())
    out = []
    for key in (k for k in keys if k in mit_staenden):
        teile = key.split(":")
        inv = invs.get(int(teile[1])) if teile[0] == "inv" else None
        out.append({"key": key, "label": vq.feld_label(key, invs), "investition_id": inv.id if inv is not None else None,
                    "typ": inv.typ if inv is not None else None, "quellen": [], "vorbelegung": kv.text_aus_zeitpunkt(jetzt)})
    return out
