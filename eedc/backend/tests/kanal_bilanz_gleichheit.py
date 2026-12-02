"""Baustein der Gleichheitsprobe „Adapter der Bilanz-Gruppe == heutiger Leser" (HA-Bauform E4a, Teil 1, Auftrag
Punkt 4). Die Proben stehen in ``test_kanal_bilanz_gleichheit.py`` (kein ``test``-Präfix hier, dieselbe Regel wie
``kanal_symmetrie.py``).

**Datenstände** je Form beider Abnahme-Matrizen (``pv_achse_matrix`` 23 Formen, ``achsen_matrix`` 10 Formen):

* ``HA`` — HA-Langzeitstatistik im echten Recorder-Schema, Spiegel nachgefüllt (``nachfuellen_spiegel``), Tage
  über den echten ``aggregate_day`` (01.06.–03.07.), wie ``test_kanal_symmetrie.py``.
* ``MQTT`` — eine reine MQTT-Anlage (Zuordnung leer, wie ``test_kanal_bestand_unberuehrt.py``): Rohstände in
  ``mqtt_energy_snapshots``, daraus die eigene Summe (``schreibe_eigene_summe``, Lauf täglich 21:05 und am Ende),
  die Stundenstände in ``sensor_snapshots`` so, wie ``snapshot_anlage`` sie aus denselben Rohständen schreibt (der
  Stand nächst der vollen Stunde), Tage über den echten ``aggregate_day`` ohne HA (Snapshot-Pfad). Die Rohstände
  liegen je Stunde um ``H:59`` und tragen den Stand am Ende der Stunde; ein Zähler ohne Nachtzeilen (F08) meldet in
  den Stunden, in denen er schläft, nichts — wie im HA-Datenstand.
  Mit ``eigene_summe_aus="sensor_snapshots"`` (HA-Bauform S3, E-S3-4) entsteht die eigene Summe statt aus den Rohständen
  aus den Stundenständen über das Nachfüllen (``kanal/nachfuellen.nachfuellen_eigene_summe``) — derselbe Seed,
  dieselben Tage; die Art bleibt ``MQTT``.

**Was verglichen wird** (je Tag und Monat des Datenstands, Feld für Feld):

* Tag: ``komponenten_kwh`` je Schlüssel, die #406-Marken, die Regelmarke ``verworfen`` und die ``TagesBilanz`` des
  Lesers (Mengen, Gesamtverbrauch, Eigenverbrauch, Quoten, Erfasst-Marken) — Bestand = Tageszeile + Stundenzeilen
  über ``bilanz_aus_stundenrows`` wie ``tage_werte.py``.
* Monat: jedes Feld von ``TagesMonatsSumme`` (``lade_monats_summen_aus_tagen``) außer der E-Mob-Aufteilung.
* Kalendermonat je Sensor (nur HA): jedes Feld von ``SensorMonatswert`` (``get_monatswerte`` — ohne Deckel wie jeder
  Aufrufer seit S4-R-5; seit HA-Bauform S5 E-S5-4 kennt der Monatsleser keinen Deckel mehr, ``monatswert_deckel.py``
  ist gestrichen).

**Toleranz.** ``komponenten_kwh`` beidseits ``round(v, 2)`` — 0,005 kWh (halbe Stufe, wie im Symmetrie-Wächter).
Bilanz und Monat entstehen beidseits aus auf 3 Stellen gerundeten Stundenwerten — 1e-6. Fassung (b) gegen (a): (b)
rundet keine Stunde; 24 Stunden × 0,0005 = 0,012 kWh je Tag, je Monat × Tage (``TOL_B_TAG``/``TOL_B_MONAT``).
"""

from __future__ import annotations

import shutil
import tempfile
import time as _zeit
from collections import Counter
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Callable, Optional

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm.attributes import flag_modified

from backend.core.berechnungen.tagesbilanz import bilanz_aus_stundenrows
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.mqtt_energy_snapshot import MqttEnergySnapshot
from backend.models.sensor_snapshot import SensorSnapshot
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.services.kanal.bilanz_quellenwahl import bilanz_quellenwahl_monate, bilanz_quellenwahl_tag
from backend.services.kanal.quellenwahl import QUELLE_KANAL
from backend.services.kanal.bilanz_adapter import (
    FASSUNG_WIE_BESTAND,
    FASSUNG_WIE_HA,
    monats_summen_aus_kanaelen,
    sensor_monatswerte_aus_kanaelen,
    tage_aus_kanaelen,
)
from backend.tests import achsen_matrix as am
from backend.tests import pv_achse_matrix as mx

TAGE = mx.TAGE_JUNI + mx.TAGE_JULI
MONATE = ((mx.JAHR, mx.JUNI), (mx.JAHR, mx.JULI))
JETZT_TS = int(mx.JETZT.timestamp())

TOL_KOMP = 0.005 + 1e-9
TOL = 1e-6
TOL_B_TAG = 0.012 + 1e-9
TOL_B_MONAT = 0.012 * 31 + 1e-9

BILANZ_FELDER = ("erzeugung_kwh", "einspeisung_kwh", "netzbezug_kwh", "speicher_ladung_kwh", "speicher_entladung_kwh",
                 "gesamtverbrauch_kwh", "eigenverbrauch_kwh", "autarkie_prozent", "ev_quote_prozent")
BILANZ_MARKEN = ("pv_erfasst", "einspeisung_erfasst", "netzbezug_erfasst", "verbrauch_erfasst")
MONAT_FELDER = ("einspeisung_kwh", "netzbezug_kwh", "pv_module_kwh", "bkw_kwh", "speicher_ladung_kwh",
                "speicher_entladung_kwh")
MONAT_MARKEN = ("einspeisung_erfasst", "netzbezug_erfasst", "tage", "erster_tag", "letzter_tag")
MONAT_JE_GERAET = ("bkw_gemessen_je_inv", "bkw_je_inv")
#: Felder der Monatssumme, die NICHT zur Bilanz-Gruppe gehören (E-Mob-Aufteilung, U5/E4c) — gezählt, nie verglichen.
MONAT_NICHT_GRUPPE = ("emob_ladung_pv_abgeleitet_kwh", "emob_ladung_netz_abgeleitet_kwh",
                      "emob_ladung_speicher_abgeleitet_kwh")
SENSOR_FELDER = ("start_wert", "end_wert", "differenz", "verworfen_kwh", "intervalle")


# ── Datenstände ─────────────────────────────────────────────────────────────


def _form(matrix: str, fid: str):
    return am.MATRIX_FORMEN[fid] if matrix == "achsen" else mx.MATRIX_FORMEN[fid]


def _pvform(matrix: str, form):
    return form.pvform if matrix == "achsen" else form


def _reihen_je_key(matrix: str, form, ids: dict[str, int]) -> dict[str, tuple[Callable, Callable]]:
    """``{sensor_key: (Rate, ohne_Zeile)}`` aller Zähler der Form, ohne Zählersprung (der steht nur in HAs ``sum``)."""
    pf = _pvform(matrix, form)
    basis = am.basis_reihen(form, mit_sprung=False) if matrix == "achsen" else {}
    out: dict[str, tuple[Callable, Callable]] = {}
    for sid, (fn, ohne, key) in mx._reihen(pf).items():
        sk = key if key.startswith("basis:") else f"inv:{ids[key]}:pv_erzeugung_kwh"
        out[sk] = (basis.get(sid, fn), ohne)
    if matrix == "achsen":
        for g in form.geraete:
            for feld, fn in g.felder.items():
                out[f"inv:{ids[g.name]}:{feld}"] = (fn, lambda _t: False)
    return out


def _mqtt_key(sensor_key: str) -> str:
    from backend.services.snapshot.keys import _BASIS_SENSOR_KEYS

    if sensor_key.startswith("basis:"):
        return _BASIS_SENSOR_KEYS[sensor_key]
    _inv, inv_id, feld = sensor_key.split(":", 2)
    return f"inv/{inv_id}/{feld}"


async def _seed_mqtt(db: AsyncSession, matrix: str, form, aid: int, ids: dict[str, int]) -> None:
    mqtt, snaps = [], []
    for sk, (fn, ohne) in _reihen_je_key(matrix, form, ids).items():
        mk, stand, t = _mqtt_key(sk), 1000.0, mx.REIHE_VON
        while t <= mx.REIHE_BIS:
            if not ohne(t - timedelta(hours=1)):
                snaps.append({"anlage_id": aid, "sensor_key": sk, "zeitpunkt": t, "wert_kwh": round(stand, 4),
                              "quelle": "mqtt_inbound"})
            if t < mx.REIHE_BIS:
                stand += fn(t)
                if not ohne(t):
                    mqtt.append({"anlage_id": aid, "energy_key": mk, "timestamp": t + timedelta(minutes=59),
                                 "value_kwh": round(stand, 4)})
            t += timedelta(hours=1)
    await db.execute(insert(MqttEnergySnapshot), mqtt)
    await db.execute(insert(SensorSnapshot), snaps)
    await db.commit()


@dataclass
class Datenstand:
    matrix: str
    fid: str
    art: str            # "HA" | "MQTT"
    db: AsyncSession
    aid: int
    ids: dict[str, int]
    svc: Any = None
    #: Nur MQTT: die Zuordnung der Form vor dem Leeren (HA-Bauform S4, E-S4-3: Gleichheit «auch mit HA-Schlüsseln»).
    zuordnung: Optional[dict] = None


def ablage_geteilter_welten() -> str:
    """Ablage der geteilten Datenstände (``teilen=True``): ein Ordner je Lauf, angelegt von ``conftest.py`` im Hauptprozess
    (``EEDC_KANAL_WELTEN``) und von den xdist-Arbeitern geerbt; ohne ihn je Prozess."""
    import os

    return os.environ.get("EEDC_KANAL_WELTEN") or os.path.join(tempfile.gettempdir(), f"eedc-kanal-welten-p{os.getpid()}")


@asynccontextmanager
async def _geteilt(matrix: str, fid: str, art: str, eigene_summe_aus: str):
    """Ein Datenstand je (Matrix, Form, Art, Weg der eigenen Summe) und Lauf (Test-Index Stufe 3, Phase B): der erste Test baut
    ihn wie ``datenstand`` und legt die Datei ab (Dateisperre, über die xdist-Arbeiter hinweg wie ``_messung`` der Matrizen);
    **jeder** Test — auch der bauende — öffnet eine eigene Kopie mit frischer Sitzung und frisch gesäter HA-Attrappe. Der Seed ist
    fest, die Welt also für alle Tests dieselbe; ein Test, der die Datenbank ändert, ändert nur seine Kopie."""
    import fcntl
    import json
    import os

    ordner = ablage_geteilter_welten()
    os.makedirs(ordner, exist_ok=True)
    name = f"{matrix}-{fid}-{art}-{eigene_summe_aus}"
    vorlage, kopf = os.path.join(ordner, name + ".db"), os.path.join(ordner, name + ".json")
    with open(os.path.join(ordner, name + ".lock"), "w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX)
        try:
            if not os.path.exists(kopf):
                async with datenstand(matrix, fid, art, eigene_summe_aus=eigene_summe_aus, _ablage=vorlage) as ds:
                    daten = {"aid": ds.aid, "ids": ds.ids, "zuordnung": ds.zuordnung}
                with open(kopf + ".neu", "w") as f:
                    json.dump(daten, f)
                os.replace(kopf + ".neu", kopf)
            with open(kopf) as f:
                daten = json.load(f)
        finally:
            fcntl.flock(sperre, fcntl.LOCK_UN)
    verz = tempfile.mkdtemp(prefix="eedc-kanal-bilanz-")
    try:
        shutil.copyfile(vorlage, f"{verz}/x.db")
        engine, db = await mx._oeffne_db(f"{verz}/x.db")
        try:
            form = _form(matrix, fid)
            svc = (am.seed_ha(form) if matrix == "achsen" else mx.seed_ha(form)) if art == "HA" else mx._ha_aus()
            yield Datenstand(matrix, fid, art, db, daten["aid"], daten["ids"], svc, daten["zuordnung"])
        finally:
            await db.close()
            await engine.dispose()
    finally:
        shutil.rmtree(verz, ignore_errors=True)


@asynccontextmanager
async def datenstand(matrix: str, fid: str, art: str, *, ha_abweichung: Optional[dict] = None,
                     eigene_summe_aus: str = "mqtt", teilen: bool = False, _ablage: Optional[str] = None):
    """Seed → Kanäle → Tageszeilen; ``yield Datenstand``. ``teilen=True`` (nur ohne ``ha_abweichung``): derselbe Datenstand aus
    der Ablage des Laufs (``_geteilt``) — nur für Proben, die vor dem Bau nichts ersetzen. ``_ablage``: nach dem Bau die
    Datei dorthin kopieren (intern für ``_geteilt``). Die Tageszeilen schreibt der **Bestands-Algorithmus** (HA-Bauform S5b,
    E-S5-3: ``aggregiere_tage(ohne_weiche=True)`` — wie ein Tag, der vor S5b geschrieben wurde; die Gleichheitsproben
    vergleichen die Kanäle mit ihm). Den Schreiber wie im Produkt nimmt ``neu_aggregieren``. Wegwerf-Datei je Lauf. ``ha_abweichung`` (nur PV-Matrix,
    HA): ``{sensor_id: (Rate | None, ohne_Zeile | None)}`` wie ``pv_achse_matrix.seed_ha``. ``eigene_summe_aus`` (nur
    MQTT): ``"mqtt"`` (Stundenlauf über die Rohstände) oder ``"sensor_snapshots"`` (Nachfüllen über die Stundenstände)."""
    from backend.services.kanal.nachfuellen import nachfuellen_eigene_summe, nachfuellen_spiegel

    if teilen and ha_abweichung is None:
        async with _geteilt(matrix, fid, art, eigene_summe_aus) as ds:
            yield ds
        return
    verz = tempfile.mkdtemp(prefix="eedc-kanal-bilanz-")
    try:
        engine, db = await mx._neue_db(f"{verz}/x.db")
        macher = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        @asynccontextmanager
        async def sitzungen():
            async with macher() as s:
                yield s
                await s.commit()

        try:
            form = _form(matrix, fid)
            pf = _pvform(matrix, form)
            if art == "HA":
                svc = am.seed_ha(form) if matrix == "achsen" else mx.seed_ha(form, abweichung=ha_abweichung)
                aid, ids = await (am.seed_anlage(db, form) if matrix == "achsen" else mx.seed_anlage(db, form))
                umgebung = am.umgebung(form, svc) if matrix == "achsen" else mx._umgebung(svc)
                with umgebung:
                    erg = await nachfuellen_spiegel(sitzungen, aid, jetzt=mx.JETZT, ha_svc=svc)
                    assert erg.fehler == 0 and erg.zeilen > 0
                    await mx.baue_abgeleitete(sitzungen, aid)     # E4c: der abgeleitete Kanal wie im Produkt
                    await mx.aggregiere_tage(db, pf, aid, TAGE, ohne_weiche=True)  # Bestand für die Gleichheit (S5b)
                    await mx.baue_abgeleitete(sitzungen, aid)     # E4d: Strom je Betriebsart aus der Mitschrift
            else:
                svc = mx._ha_aus()
                aid, ids = await (am.seed_anlage(db, form) if matrix == "achsen" else mx.seed_anlage(db, form))
                anlage = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
                zuordnung = dict(anlage.sensor_mapping or {})
                anlage.sensor_mapping = {"basis": {}, "investitionen": {}}
                flag_modified(anlage, "sensor_mapping")
                await db.commit()
                await _seed_mqtt(db, matrix, form, aid, ids)
                umgebung = am.umgebung(form, svc) if matrix == "achsen" else mx._umgebung(svc)
                with umgebung:
                    if eigene_summe_aus == "sensor_snapshots":
                        erg = await nachfuellen_eigene_summe(sitzungen, aid, jetzt=mx.JETZT)
                        assert erg.fehler == 0 and erg.zeilen > 0, erg
                    else:
                        await _eigene_summe_tageslauf(db, anlage)
                    await mx.baue_abgeleitete(sitzungen, aid)     # E4c: aus der eigenen Summe, wie im Stundenlauf
                    await mx.aggregiere_tage(db, pf, aid, TAGE, ohne_weiche=True)  # Bestand für die Gleichheit (S5b)
                    await mx.baue_abgeleitete(sitzungen, aid)     # E4d: Strom je Betriebsart aus der Mitschrift
            if _ablage is not None:                       # für ``_geteilt``: die fertige Datei ablegen
                import os

                await db.commit()
                await db.close()
                await engine.dispose()
                shutil.copyfile(f"{verz}/x.db", _ablage + ".neu")
                os.replace(_ablage + ".neu", _ablage)
            yield Datenstand(matrix, fid, art, db, aid, ids, svc, zuordnung if art != "HA" else None)
        finally:
            await db.close()
            await engine.dispose()
    finally:
        shutil.rmtree(verz, ignore_errors=True)


async def neu_aggregieren(ds: Datenstand, tage=TAGE) -> None:
    """HA-Bauform S5 (E-S5-3, §10h 3): die Tage des Datenstands neu aggregieren — in derselben Umgebung wie beim Aufbau.
    Seit S5b schreibt ``aggregate_day`` an einem Kanal-Tag keine Mengen; eine Gegenprobe «derselbe Tag ohne Kanalzeilen»
    lässt den Tag seine Kanal-Deckung verlieren und aggregiert ihn danach neu — wie der Schreiber im Betrieb: die nächste
    Aggregation schreibt wieder Mengen (Bestandstag)."""
    from backend.services.kanal import merken

    merken.invalidiere(ds.aid)
    form = _form(ds.matrix, ds.fid)
    umgebung = am.umgebung(form, ds.svc) if ds.matrix == "achsen" else mx._umgebung(ds.svc)
    with umgebung:
        await mx.aggregiere_tage(ds.db, _pvform(ds.matrix, form), ds.aid, tage)


async def _eigene_summe_tageslauf(db: AsyncSession, anlage) -> None:
    """Der Stundenlauf über die Rohstände: erster Lauf, dann täglich 21:05, am Ende 04.07. 00:05."""
    from backend.services.kanal.schreiber import schreibe_eigene_summe

    laeufe = [mx.REIHE_VON + timedelta(hours=1, minutes=5)]
    tag = mx.REIHE_VON.date()
    while tag < mx.REIHE_BIS.date():
        laeufe.append(datetime.combine(tag, datetime.min.time()) + timedelta(hours=21, minutes=5))
        tag += timedelta(days=1)
    laeufe.append(mx.REIHE_BIS + timedelta(minutes=5))
    for zp in laeufe:
        await schreibe_eigene_summe(db, anlage, zp)
        await db.commit()


# ── Bestand (die heutigen Leser) ────────────────────────────────────────────


@dataclass
class BestandTag:
    komponenten_kwh: dict
    pv_marken: dict
    verworfen: Optional[dict]
    bilanz: Any


async def bestand_tage(db: AsyncSession, aid: int) -> dict[date, BestandTag]:
    tz = {z.datum: z for z in (await db.execute(
        select(TagesZusammenfassung).where(TagesZusammenfassung.anlage_id == aid))).scalars().all()}
    tep: dict[date, list] = {}
    for r in (await db.execute(select(TagesEnergieProfil).where(TagesEnergieProfil.anlage_id == aid)
                               .order_by(TagesEnergieProfil.datum, TagesEnergieProfil.stunde))).scalars().all():
        tep.setdefault(r.datum, []).append(r)
    out = {}
    for d in sorted(set(tz) | set(tep)):
        z = tz.get(d)
        prov = (z.source_provenance or {}) if z else {}
        marken = {k.split(".", 1)[1]: v["abgeleitet"] for k, v in prov.items()
                  if k.startswith("komponenten_kwh.") and isinstance(v, dict) and v.get("abgeleitet")}
        out[d] = BestandTag(dict((z.komponenten_kwh or {}) if z else {}), marken, z.verworfen if z else None,
                            bilanz_aus_stundenrows(tep.get(d, []), verworfen=z.verworfen if z else None))
    return out


async def bestand_monate(db: AsyncSession, aid: int) -> dict:
    """Der heutige Leser des **Bestands**: die Faltung der gespeicherten Tages- und Stundenzeilen. Seit S5b (E-S5-3, H-1 → B)
    nimmt `lade_monats_summen_aus_tagen` Kanal-Tage aus der Lesestelle — für die Gleichheit «Kanal = Bestand» hier
    ausdrücklich ohne sie (die Bestandsseite ist die gespeicherte Zeile, `aggregiere_tage(ohne_weiche=True)`). Seit Nachtrag
    2t-N (H62 = A) auch ohne die Naht (`kanal/tagesnaht.py`): sie nimmt Slot 0 eines Bestandstags nach einem Kanal-Tag heraus,
    weil der Kanal-Tag die Stunde zählt — hier zählt ihn keiner (alle Tage aus der gespeicherten Zeile)."""
    from unittest.mock import patch

    from backend.services.energie_profil import monats_aus_tagen
    from backend.services.kanal import tagesnaht

    async def _keine(*_a, **_k):
        return {}

    with patch.object(monats_aus_tagen, "_kanal_tage_der_monate", _keine), patch.object(tagesnaht, "_kanal_tage_um", _keine):
        return await monats_aus_tagen.lade_monats_summen_aus_tagen(db, aid, von=MONATE[0], bis=MONATE[-1])


async def zaehler_sensoren(db: AsyncSession, aid: int) -> list[str]:
    """Die HA-Entities der Zuordnung (Basis und Investitionen), ohne Doppel."""
    anlage = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
    m = anlage.sensor_mapping or {}
    sids = [c["sensor_id"] for c in (m.get("basis") or {}).values() if isinstance(c, dict) and c.get("sensor_id")]
    for inv in (m.get("investitionen") or {}).values():
        sids += [c["sensor_id"] for c in ((inv or {}).get("felder") or {}).values()
                 if isinstance(c, dict) and c.get("sensor_id")]
    return list(dict.fromkeys(sids))


# ── Vergleich ───────────────────────────────────────────────────────────────


@dataclass
class Bericht:
    verglichen: Counter = field(default_factory=Counter)     # je Ebene (tag/monat/sensor) Zahl der Feldvergleiche
    abweichungen: list[tuple] = field(default_factory=list)  # (ebene, wann, feld, soll, ist)
    klassen: Counter = field(default_factory=Counter)
    werte: dict = field(default_factory=dict)                 # benannte Ist-Werte (M03-Sprungtage …)
    #: je Tag/Monat die Quellenwahl der Bilanz-Gruppe: ``kanal`` oder ``bestand:<Grund je Kanal>``.
    wahl: dict = field(default_factory=dict)


def _gleich(a, b, tol) -> bool:
    if isinstance(a, dict) or isinstance(b, dict):
        if not isinstance(a, dict) or not isinstance(b, dict) or set(a) != set(b):
            return False
        return all(_gleich(a[k], b[k], tol) for k in a)
    if a is None or b is None or isinstance(a, (bool, str, date)) or isinstance(b, (bool, str, date)):
        return a == b
    return abs(float(a) - float(b)) <= tol


def _vergleiche(b: Bericht, ebene: str, wann, feld: str, soll, ist, tol) -> bool:
    b.verglichen[ebene] += 1
    if _gleich(soll, ist, tol):
        return True
    b.abweichungen.append((ebene, wann, feld, soll, ist))
    return False


def vergleiche_tag(b: Bericht, ebene: str, d: date, soll_komp: dict, soll_marken: dict, soll_verworfen,
                   soll_bilanz, ist, *, tol_komp=TOL_KOMP, tol=TOL, mit_verworfen=True) -> None:
    for k in sorted(set(soll_komp) | set(ist.komponenten_kwh)):
        _vergleiche(b, ebene, d, f"komponenten_kwh.{k}", soll_komp.get(k), ist.komponenten_kwh.get(k), tol_komp)
    _vergleiche(b, ebene, d, "pv_marken", soll_marken, ist.pv_marken, 0)
    if mit_verworfen:
        _vergleiche(b, ebene, d, "verworfen", soll_verworfen, ist.verworfen, 0)
    for f in BILANZ_FELDER:
        _vergleiche(b, ebene, d, f, getattr(soll_bilanz, f), getattr(ist.bilanz, f), tol)
    for f in BILANZ_MARKEN:
        _vergleiche(b, ebene, d, f, getattr(soll_bilanz, f), getattr(ist.bilanz, f), 0)


def vergleiche_monat(b: Bericht, ebene: str, m, soll, ist, *, tol=TOL, mit_belegdichte=True) -> None:
    for f in MONAT_FELDER:
        _vergleiche(b, ebene, m, f, getattr(soll, f), getattr(ist, f), tol)
    for f in MONAT_MARKEN if mit_belegdichte else MONAT_MARKEN[:2]:
        _vergleiche(b, ebene, m, f, getattr(soll, f), getattr(ist, f), 0)
    for f in MONAT_JE_GERAET:
        s, i = getattr(soll, f), getattr(ist, f)
        for k in sorted(set(s) | set(i)):
            _vergleiche(b, ebene, m, f"{f}.{k}", s.get(k), i.get(k), tol)
    for f in MONAT_NICHT_GRUPPE:
        b.klassen["monat_nicht_bilanz_gruppe"] += 1


async def probe(ds: Datenstand) -> tuple[Bericht, Bericht]:
    """(a) gegen den Bestand und (b) gegen (a) — je ein Bericht."""
    db, aid = ds.db, ds.aid
    ba, bb = Bericht(), Bericht()
    bestand = await bestand_tage(db, aid)
    ka = await tage_aus_kanaelen(db, aid, TAGE[0], TAGE[-1], fassung=FASSUNG_WIE_BESTAND, jetzt=JETZT_TS)
    kb = await tage_aus_kanaelen(db, aid, TAGE[0], TAGE[-1], fassung=FASSUNG_WIE_HA, jetzt=JETZT_TS)
    for d in TAGE:
        w = await bilanz_quellenwahl_tag(db, aid, d, jetzt=JETZT_TS)
        bb.wahl[d] = w.quelle if w.quelle == QUELLE_KANAL else "bestand:" + ",".join(
            f"{k}={g}" for k, g in sorted(w.gruende.items()))
        s = bestand.get(d)
        if s is None or d not in ka:
            ba.abweichungen.append(("tag", d, "vorhanden", s is not None, d in ka))
            continue
        vergleiche_tag(ba, "tag", d, s.komponenten_kwh, s.pv_marken, s.verworfen, s.bilanz, ka[d])
        if w.quelle != QUELLE_KANAL:
            bb.klassen["tag_quellenwahl_bestand"] += 1   # Teil 2 nimmt dort den Bestand — (b) gilt nicht
            continue
        if d not in kb:
            bb.abweichungen.append(("tag", d, "vorhanden", True, False))
            continue
        vergleiche_tag(bb, "tag", d, ka[d].komponenten_kwh, ka[d].pv_marken, None, ka[d].bilanz, kb[d],
                       tol_komp=TOL_B_TAG, tol=TOL_B_TAG, mit_verworfen=False)
        bb.klassen["b_ohne_regelmarke"] += 1   # (b) verwirft nichts: `verworfen` ist dort immer {}
    bm = await bestand_monate(db, aid)
    ma = await monats_summen_aus_kanaelen(db, aid, von=MONATE[0], bis=MONATE[-1], fassung=FASSUNG_WIE_BESTAND,
                                          jetzt=JETZT_TS)
    mb = await monats_summen_aus_kanaelen(db, aid, von=MONATE[0], bis=MONATE[-1], fassung=FASSUNG_WIE_HA,
                                          jetzt=JETZT_TS)
    wm = await bilanz_quellenwahl_monate(db, aid, MONATE[0], MONATE[-1], jetzt=JETZT_TS)
    for m in MONATE:
        bb.wahl[m] = wm[m].quelle if wm[m].quelle == QUELLE_KANAL else "bestand:" + ",".join(
            f"{k}={g}" for k, g in sorted(wm[m].gruende.items()))
        if m not in bm or m not in ma or m not in mb:
            ba.abweichungen.append(("monat", m, "vorhanden", m in bm, (m in ma, m in mb)))
            continue
        vergleiche_monat(ba, "monat", m, bm[m], ma[m])
        if wm[m].quelle != QUELLE_KANAL:
            bb.klassen["monat_quellenwahl_bestand"] += 1
            continue
        vergleiche_monat(bb, "monat", m, ma[m], mb[m], tol=TOL_B_MONAT, mit_belegdichte=False)
    if ds.art == "HA":
        sids = await zaehler_sensoren(db, aid)
        for jahr, monat in MONATE:
            soll = {w.sensor_id: w for w in ds.svc.get_monatswerte(sids, jahr, monat).sensoren}
            ia = {w.sensor_id: w for w in (await sensor_monatswerte_aus_kanaelen(
                db, aid, sids, jahr, monat, fassung=FASSUNG_WIE_BESTAND, jetzt=JETZT_TS)).sensoren}
            ib = {w.sensor_id: w for w in (await sensor_monatswerte_aus_kanaelen(
                db, aid, sids, jahr, monat, fassung=FASSUNG_WIE_HA, jetzt=JETZT_TS)).sensoren}
            for sid in sorted(set(soll) | set(ia)):
                if sid not in soll or sid not in ia:
                    ba.abweichungen.append(("sensor", (jahr, monat), sid, sid in soll, sid in ia))
                    continue
                for f in SENSOR_FELDER:
                    _vergleiche(ba, "sensor", (jahr, monat), f"{sid}.{f}", getattr(soll[sid], f),
                                getattr(ia[sid], f), 0)
                if sid not in ib:
                    # (b) nennt nur bei voller Abdeckung einen Wert — sonst bleibt der HA-Leser (Teil 2).
                    bb.klassen["sensor_kanal_deckt_nicht"] += 1
                    bb.werte.setdefault("sensor_kanal_deckt_nicht", []).append(((jahr, monat), sid))
                    continue
                for f in ("start_wert", "end_wert", "differenz"):
                    _vergleiche(bb, "sensor", (jahr, monat), f"{sid}.{f}", getattr(ia[sid], f),
                                getattr(ib[sid], f), 0.01 + 1e-9)
                # (b) verwirft nichts und zählt keine Zeilenpaare — benannt, nicht verglichen.
                bb.klassen["b_sensor_ohne_verworfen_nachtrag_intervalle"] += 1
    return ba, bb


# ── E4a-2: Kanal-Leser (Weg 2) gegen die eingefrorene Referenz und gegen heute ──────────────────────────────────
#
# **Referenz** ``fixtures/kanal_w2_referenz.json``: die Werte der Probe-Funktion ``plans/ha-bauform-werkzeug/probe-weg2/
# weg2.py`` (W2-1…3, gemessen 06.10.2026, Werkzeug ``scratchpad/e4a2/w2_referenz.py``) je Form und Datenstand — nur die
# Bilanz-Gruppe, nur Tage/Monate mit Quellenwahl ``kanal``; je Tag ``[komponenten, Marken, Erzeugung, Einspeisung,
# Netzbezug, Eigenverbrauch]``, gleiche Tage zusammengefasst; je Monat die sechs Mengen von ``MONAT_FELDER``. Die
# Probe-Funktion ist nicht Produktcode — die Referenz ist eine unabhängige Rechnung derselben Regel.
#
# **Klassen gegen heute** (Fassung (a) = heutiger Leser): jede Abweichung des Kanal-Lesers von (a) gehört zu einer
# benannten Klasse; ihre Zahl je Datenstand ist eingefroren (``test_kanal_bilanz_gleichheit.W2_KLASSEN``). Eine neue
# Klasse oder eine andere Zahl ⇒ rot.

import json as _json
from pathlib import Path as _Path

W2_REFERENZ = _json.loads((_Path(__file__).parent / "fixtures" / "kanal_w2_referenz.json").read_text(encoding="utf-8"))
W2_TOL = 0.0015       # die Referenz trägt drei Nachkommastellen (Schlüssel zwei)
W2_TOL_KOMP = 0.005 + 1e-9
#: Die Formen mit Modul-Kindern unter einem BKW (W2-R2: die Kinder sind dessen Lücke; F09c: alle Kinder messen —
#: heute trägt das BKW einen Schlüssel 0, unter W2 keinen).
BKW_KINDER_FORMEN = {"F09a-G", "F09a-oG", "F09b-G", "F09b-oG", "F09c-G", "F09c-oG", "F10"}
_TAG_BILANZ = ("erzeugung_kwh", "einspeisung_kwh", "netzbezug_kwh", "eigenverbrauch_kwh", "gesamtverbrauch_kwh",
               "autarkie_prozent", "ev_quote_prozent")


def _namen_alle(ds) -> dict[str, str]:
    out = {}
    for name, inv_id in ds.ids.items():
        for p in ("pv_", "bkw_", "batterie_", "sonstige_"):
            out[f"{p}{inv_id}"] = f"{p}{name}"
    return out


def w2_klasse(ds, ebene: str, wann, feld: str) -> str:
    """Die benannte Klasse einer Abweichung Kanal-Leser gegen heute (Fassung (a))."""
    if ds.fid == "M03" and ds.art == "HA" and (ebene == "monat" or wann in (date(2026, 6, 15), date(2026, 7, 2))):
        return "N-586"
    if ds.fid in BKW_KINDER_FORMEN and (feld.startswith("komp.") or feld in (
            "pv_module_kwh", "bkw_kwh", "marken") or feld.startswith(("bkw_je_inv", "bkw_gemessen_je_inv"))):
        return "BKW-Kinder"
    if ebene == "monat" and wann == (2026, 7):
        return "Teiltag"
    return "neu"


#: HA-Bauform S4 E-S4-1: die Kategorie der Zähler je Monatsfeld (für die Randstunde des Monats, ``rand_monat``).
_FELD_KATEGORIE = {"einspeisung_kwh": "einspeisung", "netzbezug_kwh": "netzbezug", "speicher_ladung_kwh": "ladung_batterie",
                   "speicher_entladung_kwh": "entladung_batterie", "pv_module_kwh": "pv", "bkw_kwh": "pv"}


async def _change(db, kanaele: dict, key: str, ts: int) -> float:
    """HAs ``change`` der Kanalzeile ``start_ts = ts`` (0 ohne Zeile) — über die Lese-Schicht auf genau dieser Stunde."""
    from backend.services.kanal.lesen import stunden_stapel

    k = kanaele.get(key)
    if k is None:
        return 0.0
    st = (await stunden_stapel(db, [k], ts, ts + 3600, jetzt=JETZT_TS)).get(key)
    w = [x for x in (st.werte if st else []) if x.start_ts == ts and x.change is not None]
    return float(w[0].change) if w else 0.0


async def rand_monat(ds, monat: tuple[int, int]) -> dict[str, float]:
    """S4-R-3d: die Randstunde des Monats je Monatsfeld — Kalendermonat − Tagesfenster-Monat =
    ``change(letzter Tag 23:00) − change(letzter Tag des Vormonats 23:00)``; im laufenden Monat endet beides am Soll-Ende
    des Stundenlaufs (erster Term entfällt). Je Feld ``Σ`` über die Zähler seiner Kategorie (Betrag der Mengen; PV nach
    Gerätetyp Modul/Balkonkraftwerk), Zählerauswahl wie der Tagespfad (``zaehler_eintraege`` des Monatsersten)."""
    from backend.services.kanal.bilanz_adapter import zaehler_eintraege
    from backend.services.kanal.lesen import kanaele_laden, soll_ende

    db, aid = ds.db, ds.aid
    j, m = monat
    erster = date(j, m, 1)
    letzter = (date(j + 1, 1, 1) if m == 12 else date(j, m + 1, 1)) - timedelta(days=1)
    anlage = (await db.execute(select(Anlage).where(Anlage.id == aid))).scalar_one()
    invs = {str(i.id): i for i in (await db.execute(select(Investition).where(Investition.anlage_id == aid)))
            .scalars().all() if i.ist_aktiv_an(erster)}
    eintraege = await zaehler_eintraege(db, anlage, invs, erster)
    kanaele = await kanaele_laden(db, aid, {e.schluessel for e in eintraege})
    ende_ts = int(datetime.combine(letzter, datetime.min.time()).replace(hour=23).timestamp())
    vor_ts = int(datetime.combine(erster - timedelta(days=1), datetime.min.time()).replace(hour=23).timestamp())
    laufend = ende_ts + 3600 > soll_ende(JETZT_TS)
    out = {f: 0.0 for f in _FELD_KATEGORIE}
    for e in eintraege:
        for feld, kat in _FELD_KATEGORIE.items():
            if e.kategorie != kat:
                continue
            if kat == "pv":
                typ = getattr(invs.get(e.sensor_key.split(":", 2)[1]) if e.sensor_key.startswith("inv:") else None,
                              "typ", None)
                if (feld == "bkw_kwh") != (typ == "balkonkraftwerk"):
                    continue
            rand = (0.0 if laufend else await _change(db, kanaele, e.schluessel, ende_ts)) - await _change(
                db, kanaele, e.schluessel, vor_ts)
            out[feld] += rand
    return out


async def probe_w2(ds) -> tuple[list, Counter, Counter]:
    """(Abweichungen von der Referenz, Klassen gegen heute, Zahl der Vergleiche)."""
    from backend.services.kanal import bilanz_leser as bl

    db, aid = ds.db, ds.aid
    nm = _namen_alle(ds)
    ref = W2_REFERENZ[f"{ds.art}-{ds.matrix}-{ds.fid}"]
    ref_tage = {f"2026-{t}": werte for tage, werte in ref["tage"] for t in tage}
    tb = await bl.tage_bilanz(db, aid, TAGE[0], TAGE[-1], jetzt=JETZT_TS)
    mb = await bl.monate_bilanz(db, aid, MONATE[0], MONATE[-1], jetzt=JETZT_TS)
    ka = await tage_aus_kanaelen(db, aid, TAGE[0], TAGE[-1], fassung=FASSUNG_WIE_BESTAND, jetzt=JETZT_TS)
    ma = await monats_summen_aus_kanaelen(db, aid, von=MONATE[0], bis=MONATE[-1], fassung=FASSUNG_WIE_BESTAND,
                                          jetzt=JETZT_TS)
    abw: list = []
    klassen: Counter = Counter()
    n: Counter = Counter()

    def _v(ebene, wann, feld, soll, ist, tol, gegen):
        n[gegen] += 1
        if _gleich(soll, ist, tol):
            return
        if gegen == "referenz":
            abw.append((ebene, wann, feld, soll, ist))
        else:
            klassen[w2_klasse(ds, ebene, wann, feld)] += 1

    kanal_tage = {d for d, kz in tb.items() if kz.wahl.quelle == QUELLE_KANAL}
    assert {d.isoformat() for d in kanal_tage} == set(ref_tage), "Kanal-Tage weichen von der Referenz ab"
    for d in sorted(kanal_tage):
        k = bl.als_kanaltag(d, tb[d].komposition)
        ziele = {e.ziel for e in tb[d].komposition.mit_wert}
        komp, marken, erz, einsp, netz, ev = ref_tage[d.isoformat()]
        ist_komp = {nm.get(x, x): v for x, v in k.komponenten_kwh.items()}
        _v("tag", d, "komp", komp, ist_komp, W2_TOL_KOMP, "referenz")
        _v("tag", d, "marken", marken or {}, {nm.get(x, x): v for x, v in k.pv_marken.items()}, 0, "referenz")
        for feld, soll in zip(("erzeugung_kwh", "einspeisung_kwh", "netzbezug_kwh", "eigenverbrauch_kwh"),
                              (erz, einsp, netz, ev)):
            _v("tag", d, feld, soll, getattr(k.bilanz, feld), W2_TOL, "referenz")
        a = ka.get(d)
        if a is None:
            continue
        a_komp = {x: v for x, v in a.komponenten_kwh.items() if bl.ist_bilanz_schluessel(x, ziele)}
        for key in sorted(set(a_komp) | set(k.komponenten_kwh)):
            _v("tag", d, f"komp.{nm.get(key, key)}", a_komp.get(key), k.komponenten_kwh.get(key), TOL_KOMP, "heute")
        _v("tag", d, "marken", a.pv_marken, k.pv_marken, 0, "heute")
        for feld in _TAG_BILANZ:
            _v("tag", d, feld, getattr(a.bilanz, feld), getattr(k.bilanz, feld), TOL_B_TAG, "heute")
    for m, kz in mb.items():
        if kz.wahl.quelle != QUELLE_KANAL:
            continue
        w = bl.als_monatssumme(*m, kz.komposition, jetzt=JETZT_TS)
        r = ref["monate"].get(f"{m[0]}-{m[1]:02d}")
        _v("monat", m, "vorhanden", True, r is not None, 0, "referenz")
        # HA-Bauform S4 E-S4-1: die Referenz (06.10.) rechnet den Tagesfenster-Monat; der Kanal-Leser den Kalendermonat —
        # verglichen wird gegen Referenz + Randstunde des Monats (S4-R-3d, ``rand_monat``), nicht angepasst.
        rand = await rand_monat(ds, m)
        for i, feld in enumerate(MONAT_FELDER):
            if r is not None:
                _v("monat", m, feld, round(r[i] + rand.get(feld, 0.0), 6), getattr(w, feld), W2_TOL, "referenz")
            if m in ma:
                _v("monat", m, feld, getattr(ma[m], feld), getattr(w, feld), TOL_B_MONAT, "heute")
        if m in ma:
            for feld in MONAT_JE_GERAET:       # bkw_je_inv, bkw_gemessen_je_inv — je Gerät, wie die Probe Weg 2
                a_je, w_je = getattr(ma[m], feld), getattr(w, feld)
                for key in sorted(set(a_je) | set(w_je)):
                    _v("monat", m, f"{feld}.{key}", a_je.get(key), w_je.get(key), TOL_B_MONAT, "heute")
    return abw, klassen, n
